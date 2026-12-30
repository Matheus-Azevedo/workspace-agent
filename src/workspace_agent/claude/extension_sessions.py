"""As sessões da extensão do Claude, lidas do disco só para o celular (D7, D8). Sem SDK, sem socket, sem segredo.

A extensão grava cada conversa em `<pasta da conta>/projects/<diretório codificado>/<id>.jsonl`. Este módulo só lê:
nunca escreve, nunca toma lock, nunca segue link simbólico e nunca sai da pasta da conta do espaço. O formato é o
da extensão e muda sem aviso (ela se atualiza sozinha), então tudo aqui é tolerante: o que não se reconhece é
pulado, e uma sessão da qual nada se reconhece continua na lista com uma frase fixa no fio.

Formato visto no spike 1.1 (`alteracoes.md`): uma linha JSON por registro; só `user` e `assistant` carregam a
conversa. O fio do celular leva só texto, pensamento e o nome com o estado da ferramenta. Entrada e saída de
ferramenta, anexos e imagens nunca entram, e todo texto passa por `scrub`.
"""

from __future__ import annotations

import errno
import json
import os
import re
import stat
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from pathlib import Path

from workspace_agent.core.domain import RunLine

UNRECOGNIZED = "Formato de sessão não reconhecido. Abra a conversa na extensão do Claude, no computador."
WRONG_FOLDER = "A extensão pode estar usando a pasta padrão do Claude, e não a desta conta."
REDACTED = "[oculto]"
MAX_BYTES = 20 * 1024 * 1024
MAX_SESSIONS = 200
MAX_TITLE = 120
MAX_TITLE_LINE = 16 * 1024
# Quanto do fim do arquivo se lê atrás do título: um registro com imagem pode ter centenas de KB.
TITLE_WINDOWS = (256 * 1024, 4 * 1024 * 1024)
# Um segredo conhecido mais curto que isto casaria com texto comum e esconderia a conversa toda.
MIN_SECRET = 8

_SESSION_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
_UNSAFE = re.compile(r"[^A-Za-z0-9]")

# Tipos de registro vistos no spike 1.1. Só `user` e `assistant` carregam conversa; os outros são metadado e
# são reconhecidos (o formato é o conhecido) mas não geram linha.
_CONVERSATION = {"user", "assistant"}
_METADATA = {
    "system",
    "attachment",
    "queue-operation",
    "last-prompt",
    "ai-title",
    "custom-title",
    "mode",
    "cost-state",
    "tools-used",
    "call-started",
    "session-owner",
    "api-request",
    "api-request-blob",
    "api-request-shape",
    "api-request-route",
    "file-history-snapshot",
    "file-history-delta",
    "pr-link",
    "atis-latch",
    "isolation-latch",
}
_KNOWN = _CONVERSATION | _METADATA
# `user` que não é fala da pessoa: resumo de compactação, nota interna da extensão.
_NOT_SPOKEN = ("isMeta", "isCompactSummary", "isVisibleInTranscriptOnly")

_PATTERNS = (
    re.compile(r"-----BEGIN [A-Z0-9 ]+-----.*?(?:-----END [A-Z0-9 ]+-----|\Z)", re.DOTALL),
    re.compile(r"sk-ant-[A-Za-z0-9_\-]+"),
    re.compile(r"\bBearer\s+[A-Za-z0-9._~+/=\-]{8,}", re.IGNORECASE),
    re.compile(r"github_pat_[A-Za-z0-9_]+"),
    re.compile(r"\bgh[pousr]_[A-Za-z0-9_]+"),
    re.compile(r"\bxox[A-Za-z]-[A-Za-z0-9\-]+"),
)


def encode_project_dir(path: str) -> str:
    """O nome da pasta de sessões de um diretório: cada caractere fora de `[A-Za-z0-9]` vira `-`, sem colapsar.

    Confirmado no spike 1.1 só para `/` e `-` (50 de 50 arquivos). Incerto: `.` e `_` (não apareceram nos
    caminhos lidos; a regra vale por padrão) e caminho longo, em que a extensão pode usar um hash que não se
    viu. Nesses casos a pasta não bate e a lista do espaço fica vazia, sem erro.
    """
    return _UNSAFE.sub("-", path)


def scrub(text: str, secrets: Iterable[str] = ()) -> str:
    """Troca por `[oculto]` os segredos conhecidos do processo e os padrões de credencial. Puro."""
    known = sorted({secret for secret in secrets if isinstance(secret, str) and len(secret) >= MIN_SECRET}, key=len, reverse=True)
    for secret in known:
        text = text.replace(secret, REDACTED)
    for pattern in _PATTERNS:
        text = pattern.sub(REDACTED, text)
    return text


def session_lines(records: Iterable[object], secrets: Iterable[str] = ()) -> list[RunLine]:
    """Converte registros já lidos em linhas do fio. Pura e tolerante.

    `records` traz o que cada linha do arquivo deu ao ser lida como JSON; o que não é registro (linha quebrada,
    valor que não é objeto) entra como está e é só contado. Campo desconhecido é ignorado; registro de tipo
    desconhecido, de subagente (`isSidechain`) ou de metadado é pulado. Se há registros e nenhum é reconhecido,
    o fio é só a frase `UNRECOGNIZED`. Sem registros, o fio é vazio.
    """
    secret_list = tuple(secrets)
    items = list(records)
    results = _tool_results(items)
    lines: list[RunLine] = []
    recognized = 0
    for record in items:
        if not _is_known(record):
            continue
        recognized += 1
        assert isinstance(record, dict)
        if record.get("isSidechain") is True:
            continue
        if record["type"] == "user":
            lines.extend(_user_lines(record, secret_list))
        elif record["type"] == "assistant":
            lines.extend(_assistant_lines(record, results, secret_list))
    if items and recognized == 0:
        return [RunLine("assistant", text=UNRECOGNIZED)]
    return lines


def _is_known(record: object) -> bool:
    if not isinstance(record, dict):
        return False
    kind = record.get("type")
    if kind not in _KNOWN:
        return False
    if kind in _CONVERSATION:
        message = record.get("message")
        return isinstance(message, dict) and isinstance(message.get("content"), str | list)
    return True


def _blocks(record: dict[str, object]) -> list[object]:
    message = record.get("message")
    content = message.get("content") if isinstance(message, dict) else None
    return content if isinstance(content, list) else []


def _tool_results(items: list[object]) -> dict[str, bool]:
    """`tool_use_id` -> o resultado veio com erro. Só o estado: o conteúdo do resultado nunca é guardado."""
    found: dict[str, bool] = {}
    for record in items:
        if not _is_known(record) or not isinstance(record, dict) or record["type"] != "user":
            continue
        for block in _blocks(record):
            if isinstance(block, dict) and block.get("type") == "tool_result":
                use_id = block.get("tool_use_id")
                if isinstance(use_id, str):
                    found[use_id] = block.get("is_error") is True
    return found


# O que o Claude grava no lugar da mensagem quando a pessoa para a run. Não foi ela que escreveu.
_INTERRUPTED = re.compile(r"^\[Request interrupted by user[^\]]*\]$")


def _user_lines(record: dict[str, object], secrets: tuple[str, ...]) -> list[RunLine]:
    if any(record.get(flag) is True for flag in _NOT_SPOKEN):
        return []
    message = record["message"]
    assert isinstance(message, dict)
    content = message["content"]
    if isinstance(content, str):
        parts = [content]
    else:
        parts = [
            block["text"]
            for block in content
            if isinstance(block, dict) and block.get("type") == "text" and isinstance(block.get("text"), str)
        ]
    text = "\n\n".join(part for part in parts if part.strip() and not _INTERRUPTED.match(part.strip()))
    return [RunLine("user", text=scrub(text, secrets))] if text.strip() else []


def _assistant_lines(record: dict[str, object], results: dict[str, bool], secrets: tuple[str, ...]) -> list[RunLine]:
    message = record["message"]
    assert isinstance(message, dict)
    content = message["content"]
    if isinstance(content, str):
        return [RunLine("assistant", text=scrub(content, secrets))] if content.strip() else []
    lines: list[RunLine] = []
    for block in content:
        if not isinstance(block, dict):
            continue
        kind = block.get("type")
        if kind == "text" and isinstance(block.get("text"), str) and block["text"].strip():
            lines.append(RunLine("assistant", text=scrub(block["text"], secrets)))
        elif kind == "thinking" and isinstance(block.get("thinking"), str) and block["thinking"].strip():
            lines.append(RunLine("thinking", text=scrub(block["thinking"], secrets)))
        elif kind == "tool_use" and isinstance(block.get("name"), str) and block["name"]:
            use_id = block.get("id")
            if isinstance(use_id, str) and use_id in results:
                state = "error" if results[use_id] else "completed"
            else:
                state = "running"
            # Só o nome e o estado: a entrada da ferramenta (`input`) nunca vai ao fio.
            lines.append(RunLine("tool", name=scrub(block["name"], secrets), state=state))
    return lines


# --- disco, só leitura ----------------------------------------------------------------------------------------


@dataclass(frozen=True)
class SessionRef:
    session_id: str
    modified: float
    size: int


Note = Callable[[str], None]


def _project_dirs(config_dir: Path, roots: Iterable[str | Path]) -> list[Path]:
    """As pastas de sessões dos diretórios do espaço, dentro de `<pasta da conta>/projects/`. Nunca outra.

    Pasta que não existe, é link simbólico ou resolve para fora de `projects/<codificado>/` da conta é
    descartada. A própria pasta da conta pode ser um link (é do usuário, como um `~/.claude` de dotfiles).
    """
    try:
        base = Path(os.path.realpath(config_dir))
    except OSError:
        return []
    found: list[Path] = []
    for root in roots:
        encoded = encode_project_dir(str(Path(root)))
        if not encoded:
            continue
        folder = config_dir / "projects" / encoded
        try:
            if not stat.S_ISDIR(os.lstat(folder).st_mode):
                continue
            if Path(os.path.realpath(folder)) != base / "projects" / encoded:
                continue
        except OSError:
            continue
        if folder not in found:
            found.append(folder)
    return found


def _open_regular(path: Path) -> int | None:
    """Abre só para leitura, sem seguir link; devolve `None` se não é arquivo comum. `OSError` se não abre."""
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_CLOEXEC", 0)
    try:
        if not stat.S_ISREG(os.lstat(path).st_mode):
            return None
    except FileNotFoundError:
        return None
    descriptor = os.open(path, flags)
    try:
        if not stat.S_ISREG(os.fstat(descriptor).st_mode):
            os.close(descriptor)
            return None
    except OSError:
        os.close(descriptor)
        raise
    return descriptor


def _reason(error: OSError) -> str:
    return errno.errorcode.get(error.errno or 0, "erro")


def _unreadable(note: Note | None, session_id: str, error: OSError) -> None:
    # Sem caminho nem conteúdo: só o id da sessão e o código do erro.
    if note is not None:
        note(f"Uma sessão da extensão do Claude não pôde ser lida ({session_id}, {_reason(error)}).")


def list_sessions(
    config_dir: Path,
    roots: Iterable[str | Path],
    limit: int = MAX_SESSIONS,
    note: Note | None = None,
) -> list[SessionRef]:
    """As sessões mais recentes dos diretórios do espaço, da pasta da conta, sem abrir o conteúdo.

    Só `*.jsonl` comuns no nível da pasta do projeto (as subpastas `<id>/subagents/` não são sessões). Link
    simbólico não entra. Arquivo que não abre sai da lista e vai a `note` sem caminho. Nunca levanta.
    """
    candidates: dict[str, SessionRef] = {}
    for folder in _project_dirs(config_dir, roots):
        try:
            entries = list(os.scandir(folder))
        except OSError:
            continue
        for entry in entries:
            name = entry.name
            if not name.endswith(".jsonl"):
                continue
            session_id = name[: -len(".jsonl")]
            if not _SESSION_ID.match(session_id):
                continue
            try:
                info = os.lstat(entry.path)
            except OSError:
                continue
            if not stat.S_ISREG(info.st_mode):
                continue
            ref = SessionRef(session_id, info.st_mtime, info.st_size)
            if session_id not in candidates or candidates[session_id].modified < ref.modified:
                candidates[session_id] = ref
    ordered = sorted(candidates.values(), key=lambda item: (item.modified, item.session_id), reverse=True)
    listed: list[SessionRef] = []
    for ref in ordered:
        if len(listed) >= limit:
            break
        if _readable(config_dir, roots, ref.session_id, note):
            listed.append(ref)
    return listed


def _readable(config_dir: Path, roots: Iterable[str | Path], session_id: str, note: Note | None) -> bool:
    for folder in _project_dirs(config_dir, roots):
        path = folder / f"{session_id}.jsonl"
        try:
            descriptor = _open_regular(path)
        except OSError as error:
            _unreadable(note, session_id, error)
            return False
        if descriptor is not None:
            os.close(descriptor)
            return True
    return False


def session_root(config_dir: Path, roots: Iterable[str | Path], session_id: str) -> str:
    """O diretório do espaço em que a sessão nasceu: é nele que o Claude a encontra de novo. Vazio se não há."""
    if not _SESSION_ID.match(session_id):
        return ""
    for root in roots:
        for folder in _project_dirs(config_dir, [root]):
            try:
                if stat.S_ISREG(os.lstat(folder / f"{session_id}.jsonl").st_mode):
                    return str(root)
            except OSError:
                continue
    return ""


def read_thread(
    config_dir: Path,
    roots: Iterable[str | Path],
    session_id: str,
    secrets: Iterable[str] = (),
    max_bytes: int = MAX_BYTES,
    note: Note | None = None,
) -> list[RunLine] | None:
    """O fio de uma sessão, ou `None` se ela não existe nos diretórios do espaço ou não abre.

    Lê no máximo os últimos `max_bytes` do arquivo, a partir de uma linha inteira, com `seek`. Linha que não é
    JSON é pulada. Nunca levanta por causa do conteúdo.
    """
    if not _SESSION_ID.match(session_id):
        return None
    roots = tuple(roots)
    for folder in _project_dirs(config_dir, roots):
        path = folder / f"{session_id}.jsonl"
        try:
            descriptor = _open_regular(path)
        except OSError as error:
            _unreadable(note, session_id, error)
            return None
        if descriptor is None:
            continue
        try:
            raw = _tail(descriptor, max_bytes)
        except OSError as error:
            _unreadable(note, session_id, error)
            return None
        finally:
            os.close(descriptor)
        return session_lines(_records(raw), secrets)
    return None


def session_title(config_dir: Path, roots: Iterable[str | Path], ref: SessionRef, secrets: Iterable[str] = ()) -> str:
    """O título que a extensão deu à sessão, ou vazio. Ela o regrava de tempos em tempos: basta o fim do arquivo.

    A conversa que o celular começou não tem título: vale a última mensagem da pessoa, como na lista da extensão.
    """
    for folder in _project_dirs(config_dir, roots):
        try:
            descriptor = _open_regular(folder / f"{ref.session_id}.jsonl")
        except OSError:
            continue
        if descriptor is None:
            continue
        try:
            prompt = ""
            for window in TITLE_WINDOWS:
                os.lseek(descriptor, 0, os.SEEK_SET)
                tail = _tail(descriptor, window)
                prompt = prompt or _last_prompt(tail)
                last = ref.size <= window or window == TITLE_WINDOWS[-1]
                found = _last_title(tail) or (prompt if last else "")
                if found or last:
                    return scrub(" ".join(found.split()), secrets)[:MAX_TITLE]
        except OSError:
            return ""
        finally:
            os.close(descriptor)
    return ""


# Quanto do começo do arquivo se lê atrás da origem: ela vem no primeiro registro da conversa.
ORIGIN_WINDOW = 256 * 1024
_PHONE_ORIGIN = re.compile(rb'"entrypoint":\s*"([^"]+)"')


def began_on_phone(config_dir: Path, roots: Iterable[str | Path], session_id: str) -> bool:
    """A conversa nasceu pelo celular (`sdk-cli`). A extensão só abre essas numa janela que tem a ponte."""
    for folder in _project_dirs(config_dir, roots):
        try:
            descriptor = _open_regular(folder / f"{session_id}.jsonl")
        except OSError:
            continue
        if descriptor is None:
            continue
        try:
            found = _PHONE_ORIGIN.search(os.read(descriptor, ORIGIN_WINDOW))
        except OSError:
            return False
        finally:
            os.close(descriptor)
        return found is not None and found[1] == b"sdk-cli"
    return False


def _last_prompt(raw: bytes) -> str:
    for line in reversed(raw.split(b"\n")):
        if b'"last-prompt"' not in line or len(line) > MAX_TITLE_LINE:
            continue
        try:
            record = json.loads(line)
        except ValueError:
            continue
        if isinstance(record, dict) and record.get("type") == "last-prompt" and isinstance(record.get("lastPrompt"), str):
            return str(record["lastPrompt"])
    return ""


def _last_title(raw: bytes) -> str:
    """O último título do trecho. O que a pessoa deu vence o que a extensão gerou."""
    generated = ""
    for line in reversed(raw.split(b"\n")):
        if b'-title"' not in line or len(line) > MAX_TITLE_LINE:
            continue
        try:
            record = json.loads(line)
        except ValueError:
            continue
        if not isinstance(record, dict):
            continue
        if record.get("type") == "custom-title" and isinstance(record.get("customTitle"), str):
            return str(record["customTitle"])
        if not generated and record.get("type") == "ai-title" and isinstance(record.get("aiTitle"), str):
            generated = str(record["aiTitle"])
    return generated


def open_sessions(config_dir: Path, proc: Path = Path("/proc"), ignore: Iterable[int] = ()) -> set[str]:
    """As sessões com um processo do Claude no ar agora, pelo registro que ele mantém em `sessions/<pid>.json`.

    O registro de um processo que caiu fica para trás: o pid tem de estar vivo e ter começado na hora anotada.
    `ignore` traz os processos que o próprio runtime abriu para o celular.
    """
    found: set[str] = set()
    skipped = {str(pid) for pid in ignore}
    try:
        entries = sorted((config_dir / "sessions").glob("*.json"))
    except OSError:
        return found
    for entry in entries:
        if not entry.stem.isdigit() or entry.stem in skipped:
            continue
        try:
            record = json.loads(entry.read_text(encoding="utf-8"))
            started = (proc / entry.stem / "stat").read_text(encoding="utf-8", errors="replace").rsplit(")", 1)[1].split()[19]
        except (OSError, ValueError, IndexError):
            continue
        if isinstance(record, dict) and str(record.get("procStart")) == started and isinstance(record.get("sessionId"), str):
            found.add(record["sessionId"])
    return found


def _tail(descriptor: int, max_bytes: int) -> bytes:
    size = os.fstat(descriptor).st_size
    if size <= max_bytes:
        return _read_all(descriptor, size)
    # Um byte a mais antes da janela mostra se ela já começa numa linha inteira.
    os.lseek(descriptor, size - max_bytes - 1, os.SEEK_SET)
    chunk = _read_all(descriptor, max_bytes + 1)
    if chunk[:1] == b"\n":
        return chunk[1:]
    cut = chunk.find(b"\n")
    return b"" if cut < 0 else chunk[cut + 1 :]


def _read_all(descriptor: int, count: int) -> bytes:
    parts: list[bytes] = []
    remaining = count
    while remaining > 0:
        piece = os.read(descriptor, min(remaining, 1024 * 1024))
        if not piece:
            break
        parts.append(piece)
        remaining -= len(piece)
    return b"".join(parts)


def _records(raw: bytes) -> list[object]:
    records: list[object] = []
    for line in raw.split(b"\n"):
        if not line.strip():
            continue
        try:
            records.append(json.loads(line))
        except ValueError:
            # Linha quebrada: conta como registro não reconhecido, sem derrubar o resto.
            records.append(None)
    return records


def default_folder_warning(home: Path, roots: Iterable[str | Path], since: float) -> str:
    """`WRONG_FOLDER` se o `~/.claude` padrão ganhou sessão deste espaço depois de `since`; senão vazio (D5).

    Só `os.scandir` e a data de modificação: nenhum arquivo é aberto nem lido. Vale para conta não padrão.
    """
    for folder in _project_dirs(home / ".claude", roots):
        try:
            with os.scandir(folder) as entries:
                for entry in entries:
                    if entry.name.endswith(".jsonl") and entry.stat(follow_symlinks=False).st_mtime > since:
                        return WRONG_FOLDER
        except OSError:
            continue
    return ""
