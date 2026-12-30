"""Diretório desta cópia. Contas e perfil do navegador na raiz da máquina; o resto na raiz do espaço."""

from __future__ import annotations

import fcntl
import hashlib
import json
import logging
import os
import re
import shutil
import threading
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from workspace_agent.core.domain import DEFAULT_PROVIDER, EXTENSION_PROVIDER, is_extension, provider_from
from workspace_agent.core.editor_shell import contract

_LOG = logging.getLogger(__name__)


def data_home() -> Path:
    base = os.environ.get("XDG_DATA_HOME")
    root = Path(base) if base else Path.home() / ".local" / "share"
    return root / "workspace-agent"


def read_accounts(path: Path) -> dict[str, object]:
    empty: dict[str, object] = {"active": None, "accounts": []}
    if not path.is_file():
        return empty
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError):
        return empty
    if not isinstance(data, dict):
        return empty
    raw = data.get("accounts")
    accounts: list[dict[str, object]] = []
    if isinstance(raw, list):
        for item in raw:
            if isinstance(item, dict) and isinstance(item.get("id"), str) and item.get("id"):
                accounts.append(item)
    elif isinstance(data.get("name"), str) and isinstance(data.get("key"), str) and data.get("key"):
        active = data.get("active")
        account_id = active if isinstance(active, str) and active else "legado"
        accounts.append(
            {
                "id": account_id,
                "name": data["name"],
                "email": data.get("email"),
                "key": data["key"],
            }
        )
        data = {**data, "active": account_id}
    data["accounts"] = accounts
    return data


ACCOUNTS_LOCK = "accounts.lock"
_held = threading.local()


@contextmanager
def accounts_lock(path: Path) -> Iterator[None]:
    """`fcntl.flock` em `accounts.lock` em volta do ler-alterar-gravar de `accounts.json`.

    O Início e o Trocar de cada espaço gravam o mesmo arquivo. Na mesma thread, o lock é reentrante.
    """
    lock_path = path.with_name(ACCOUNTS_LOCK)
    depth: dict[str, int] = getattr(_held, "depth", None) or {}
    _held.depth = depth
    key = str(lock_path)
    if depth.get(key):
        depth[key] += 1
        try:
            yield
        finally:
            depth[key] -= 1
        return
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    descriptor = os.open(lock_path, os.O_RDWR | os.O_CREAT, 0o600)
    try:
        fcntl.flock(descriptor, fcntl.LOCK_EX)
        depth[key] = 1
        try:
            yield
        finally:
            depth[key] = 0
            fcntl.flock(descriptor, fcntl.LOCK_UN)
    finally:
        os.close(descriptor)


def account_record(path: Path, account_id: str) -> dict[str, object] | None:
    if not account_id:
        return None
    accounts = read_accounts(path).get("accounts")
    if not isinstance(accounts, list):
        return None
    return next((item for item in accounts if isinstance(item, dict) and item.get("id") == account_id), None)


def account_key(path: Path, account_id: str) -> str | None:
    """A chave da conta do espaço, sem olhar a conta ativa do arquivo."""
    record = account_record(path, account_id)
    key = record.get("key") if record is not None else None
    return key if isinstance(key, str) and key.strip() else None


def provider_of(record: dict[str, object] | None) -> str:
    """O provedor da conta; conta sem o campo é do Cursor."""
    return provider_from(record.get("provider")) if record is not None else DEFAULT_PROVIDER


def account_ready(record: dict[str, object] | None) -> bool:
    """A conta está pronta para o espaço? A de extensão nunca guarda chave e está sempre pronta; as outras, com chave."""
    if record is None:
        return False
    if provider_of(record) == EXTENSION_PROVIDER:
        return True
    key = record.get("key")
    return isinstance(key, str) and key.strip() != ""


def _wants_profile(item: dict[str, object]) -> bool:
    """`browser/<id>/` é o login do navegador do Cursor: a conta de extensão não tem um e não ganha a pasta."""
    return provider_of(item) != EXTENSION_PROVIDER


@dataclass(frozen=True, repr=False)
class AccountRef:
    """Id, provedor e chave da conta de um espaço. A chave nunca sai no `repr`."""

    id: str
    provider: str
    key: str | None
    config_dir: str = ""

    def __repr__(self) -> str:
        return f"AccountRef(id={self.id!r}, provider={self.provider!r}, key={'***' if self.key else None})"


def account_of(path: Path, account_id: str) -> AccountRef | None:
    """A conta do espaço, sem olhar a conta ativa do arquivo. `None` se ela não está no arquivo."""
    record = account_record(path, account_id)
    if record is None:
        return None
    config_dir = record.get("configDir")
    return AccountRef(
        account_id,
        provider_of(record),
        account_key(path, account_id),
        config_dir if isinstance(config_dir, str) else "",
    )


def existing_active_id(path: Path) -> str | None:
    doc = read_accounts(path)
    accounts = doc.get("accounts")
    if not isinstance(accounts, list):
        return None
    ids = [item.get("id") for item in accounts if isinstance(item, dict)]
    active = doc.get("active")
    if isinstance(active, str) and active in ids:
        return active
    if len(ids) == 1 and isinstance(ids[0], str):
        return ids[0]
    return None


def existing_cursor_id(path: Path) -> str | None:
    """A conta do Cursor que os gravadores legados (`write_key`, `PlatformKeys.delete`) podem tocar.

    A ativa, se for do Cursor; senão a única conta do Cursor do arquivo. Conta Claude nunca é devolvida, e com mais de
    uma do Cursor e nenhuma ativa o legado não adivinha: devolve `None`.
    """
    doc = read_accounts(path)
    accounts = doc.get("accounts")
    if not isinstance(accounts, list):
        return None
    cursor = [
        item["id"]
        for item in accounts
        if isinstance(item, dict) and isinstance(item.get("id"), str) and provider_of(item) == DEFAULT_PROVIDER
    ]
    active = existing_active_id(path)
    if active in cursor:
        return active
    return cursor[0] if len(cursor) == 1 else None


def secrets_in(path: Path) -> tuple[str, ...]:
    doc = read_accounts(path)
    accounts = doc.get("accounts")
    if not isinstance(accounts, list):
        return ()
    found: list[str] = []
    for item in accounts:
        if not isinstance(item, dict):
            continue
        for field in ("key", "adminKey"):
            secret = item.get(field)
            if isinstance(secret, str) and secret:
                found.append(secret)
    return tuple(found)


def _encode(payload: dict[str, object]) -> bytes:
    return (json.dumps(payload, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


def _write(path: Path, payload: dict[str, object], private: bool) -> None:
    _write_bytes(path, _encode(payload), private)


def _write_bytes(path: Path, raw: bytes, private: bool) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".json.tmp")
    mode = 0o600 if private else 0o644
    descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, mode)
    try:
        os.write(descriptor, raw)
        # A troca só acontece com o conteúdo no disco: uma queda deixa o arquivo antigo ou o novo.
        os.fsync(descriptor)
    finally:
        os.close(descriptor)
    if private:
        os.chmod(temporary, 0o600)
    os.replace(temporary, path)
    if private:
        os.chmod(path, 0o600)


def _safe_id(account_id: str) -> str:
    if not account_id or account_id in {".", ".."} or "/" in account_id or "\\" in account_id:
        raise ValueError("id")
    return account_id


def ensure_profile(root: Path, account_id: str) -> Path:
    profile = root / "browser" / _safe_id(account_id)
    profile.mkdir(parents=True, mode=0o700, exist_ok=True)
    os.chmod(profile, 0o700)
    return profile


def remove_profile(root: Path, account_id: str) -> None:
    profile = root / "browser" / _safe_id(account_id)
    if profile.is_dir():
        shutil.rmtree(profile)


def write_accounts(path: Path, accounts: list[dict[str, object]], active: str | None) -> None:
    current = next((item for item in accounts if item.get("id") == active), None)
    # A cópia no topo (nome, e-mail e chave) é só para um leitor antigo do Cursor: nada de outro provedor vai para lá.
    # Nome sem chave no topo faria `load_gate(path, None)` achar que há chave.
    top = current if current is not None and provider_of(current) == DEFAULT_PROVIDER else None
    payload: dict[str, object] = {
        "name": top.get("name") if top else "",
        "email": top.get("email") if top else None,
        "active": active,
        "accounts": accounts,
    }
    key = top.get("key") if top else None
    if isinstance(key, str) and key:
        payload["key"] = key
    private = any(isinstance(item.get("key"), str) and item.get("key") for item in accounts)
    with accounts_lock(path):
        _write(path, payload, private)
    for item in accounts:
        account_id = item.get("id")
        if isinstance(account_id, str) and account_id and _wants_profile(item):
            ensure_profile(path.parent, account_id)


def put_account(
    path: Path,
    account_id: str,
    name: str,
    email: str | None,
    key: str,
    *,
    active: bool = True,
    provider: str = DEFAULT_PROVIDER,
) -> None:
    with accounts_lock(path):
        doc = read_accounts(path)
        accounts = doc.get("accounts")
        kept = [item for item in accounts if isinstance(item, dict) and item.get("id") != account_id] if isinstance(accounts, list) else []
        kept.append({"id": account_id, "name": name, "email": email, "key": key, "provider": provider_from(provider)})
        next_active: str | None = account_id if active else None
        if not active:
            current = doc.get("active")
            next_active = current if isinstance(current, str) else None
        ids = {item.get("id") for item in kept}
        if next_active not in ids:
            first = kept[0].get("id") if kept else None
            next_active = first if isinstance(first, str) else None
        write_accounts(path, kept, next_active)


def put_extension_account(path: Path, account_id: str, name: str, config_dir: str, *, active: bool = False) -> None:
    """Grava a conta de extensão: `{id, name, provider, configDir}`. Nunca `key`, `email`, `adminKey` nem `label`."""
    with accounts_lock(path):
        doc = read_accounts(path)
        accounts = doc.get("accounts")
        kept = [item for item in accounts if isinstance(item, dict) and item.get("id") != account_id] if isinstance(accounts, list) else []
        kept.append({"id": account_id, "name": name, "provider": EXTENSION_PROVIDER, "configDir": config_dir})
        current = doc.get("active")
        next_active: str | None = account_id if active else (current if isinstance(current, str) else None)
        ids = {item.get("id") for item in kept}
        if next_active not in ids:
            first = kept[0].get("id") if kept else None
            next_active = first if isinstance(first, str) else None
        write_accounts(path, kept, next_active)


def key_file(root: Path) -> Path:
    modern = root / "accounts.json"
    legacy = root / "platform-key.json"
    if modern.is_file() or not legacy.is_file():
        return modern
    return legacy


def sign_out(root: Path, account_id: str) -> None:
    path = key_file(root)
    with accounts_lock(path):
        doc = read_accounts(path)
        accounts = doc.get("accounts")
        kept = [item for item in accounts if isinstance(item, dict) and item.get("id") != account_id] if isinstance(accounts, list) else []
        active = doc.get("active")
        if not isinstance(active, str) or active == account_id or active not in {item.get("id") for item in kept}:
            first = kept[0].get("id") if kept else None
            active = first if isinstance(first, str) else None
        write_accounts(path, kept, active)


def rename_account(path: Path, account_id: str, name: str) -> str:
    """Troca só o nome de exibição: `renamed`, `same` (nada gravado) ou `missing`. E-mail, id e chave ficam."""
    with accounts_lock(path):
        doc = read_accounts(path)
        accounts = doc.get("accounts")
        items = [item for item in accounts if isinstance(item, dict)] if isinstance(accounts, list) else []
        target = next((item for item in items if item.get("id") == account_id), None)
        if target is None:
            return "missing"
        if target.get("name") == name:
            return "same"
        target["name"] = name
        active = doc.get("active")
        write_accounts(path, items, active if isinstance(active, str) else None)
        return "renamed"


def forget_account(root: Path, account_id: str) -> None:
    """Apagar a conta de um espaço: chave e `browser/<id>/` saem da raiz da máquina; os dados do espaço ficam."""
    sign_out(root, account_id)
    remove_profile(root, account_id)


def relogin(root: Path, account_id: str) -> None:
    ensure_profile(root, account_id)


def servers_for_run(document: dict[str, object], account_id: str) -> list[dict[str, object]]:
    raw = document.get("servers")
    if not isinstance(raw, list):
        return []
    picked: list[dict[str, object]] = []
    for item in raw:
        if not isinstance(item, dict):
            continue
        if item.get("account") != account_id or item.get("enabled") is not True:
            continue
        picked.append(item)
    return picked


def _mcp_private(document: dict[str, object]) -> bool:
    from workspace_agent.tools.mcp_servers import is_private

    return is_private(document)


def adopted_key_path(root: Path | None = None) -> Path:
    base = root if root is not None else data_home()
    modern = base / "accounts.json"
    legacy = base / "platform-key.json"
    if modern.is_file() or not legacy.is_file():
        return modern
    with accounts_lock(modern):
        if modern.is_file() or not legacy.is_file():
            return modern
        doc = read_accounts(legacy)
        accounts = doc.get("accounts")
        if not isinstance(accounts, list) or not accounts:
            return modern
        active = doc.get("active")
        if not isinstance(active, str):
            first = accounts[0].get("id") if isinstance(accounts[0], dict) else None
            active = first if isinstance(first, str) else None
        write_accounts(modern, [item for item in accounts if isinstance(item, dict)], active)
        legacy.unlink()
    return modern


# Sem isto a janela estoura o limite de inotify em pasta com muito `node_modules`.
WATCHER_EXCLUDE: dict[str, object] = {"**/node_modules/**": True, "**/.venv/**": True}

WINDOW_SETTINGS: dict[str, object] = {
    "files.watcherExclude": WATCHER_EXCLUDE,
    # A janela abre no modo de extensão, que não guarda cópia do que não foi salvo. Com a saída rápida desligada,
    # fechar com arquivo não salvo pergunta; ligada, o texto se perde sem aviso.
    "files.hotExit": "off",
    "window.commandCenter": True,
    "workbench.navigationControl.enabled": False,
    "workbench.layoutControl.enabled": False,
    "workbench.tips.enabled": False,
    "workbench.startupEditor": "none",
    "workbench.activityBar.location": "top",
    "chat.disableAIFeatures": True,
    "chat.agentsControl.enabled": "hidden",
    "terminal.integrated.hideOnLastClosed": False,
}


# O espaço com extensão (D4): a conversa é aba do editor num grupo travado na metade direita.
# `claudeCode.environmentVariables` fica de fora até o spike 1.2 pedir.
EXTENSION_SETTINGS: dict[str, object] = {
    "claudeCode.preferredLocation": "panel",
    "claudeCode.lockEditorGroups": True,
    "claudeCode.openSessionsInActiveGroup": False,
    "workbench.editor.dragToOpenWindow": False,
    "workspaceAgent.rightHalf": "claudeEditor",
}

# Configuração da extensão: o programa que ela chama no lugar do binário do Claude. O nome diz que a chave é nossa.
CLAUDE_WRAPPER = "claudeCode.claudeProcessWrapper"
CLAUDE_LAUNCHER = "ponte-do-claude"

DARK_PLUS = "Dark+"


def dark_plus_colors() -> dict[str, object]:
    colors = contract().get("colors")
    if not isinstance(colors, dict):
        colors = {}
    return {
        "editor.background": colors.get("editor"),
        "editor.foreground": colors.get("code"),
        "sideBar.background": colors.get("tree"),
        "sideBar.border": "#3C3C3C",
        "list.activeSelectionBackground": colors.get("selection"),
        "titleBar.activeBackground": colors.get("title"),
        "statusBar.background": colors.get("status"),
        "statusBar.noFolderBackground": colors.get("status"),
        "statusBar.debuggingBackground": colors.get("status"),
        "statusBar.foreground": "#FFFFFF",
        "statusBar.noFolderForeground": "#FFFFFF",
        "activityBar.background": colors.get("rail"),
        "activityBar.foreground": colors.get("mark"),
        "activityBar.activeBorder": colors.get("mark"),
        "activityBarTop.background": colors.get("rail"),
        "activityBarTop.foreground": colors.get("mark"),
        "activityBarTop.activeBorder": colors.get("mark"),
        "activityBarTop.inactiveForeground": "#FFFFFF99",
    }


TITLE_BAR = "titleBar.activeBackground"
# Os temas que a aba Temas oferece: a cor do espaço entra dentro do escopo de cada um.
THEME_SCOPES = (DARK_PLUS, "Cursor Dark", "Cursor Light")
# O Início é uma janela só com a página dele: sem faixa de ícones, sem barra de estado, sem busca.
LOBBY_SETTINGS: dict[str, object] = {
    "workbench.activityBar.location": "hidden",
    "workbench.statusBar.visible": False,
    "window.commandCenter": False,
    "workbench.editor.showTabs": "none",
    # Sem abas, os botões do editor (dividir, fechar, mais ações) iriam para a barra de título.
    "workbench.editor.editorActionsLocation": "hidden",
    "workbench.secondarySideBar.defaultVisibility": "hidden",
    "window.title": "Início — workspace-agent",
    # Vale enquanto não há janela gravada; depois disso quem maximiza é `_maximize_lobby`.
    "window.newWindowDimensions": "maximized",
}
# `WindowMode.Maximized` do Code-OSS e as duas entradas que a primeira janela pode restaurar.
WINDOW_MAXIMIZED = 0
WINDOW_STATES = ("lastActiveWindow", "lastPluginDevelopmentHostWindow")


def _scoped_colors(current: object, title_color: str = "", theme: str = "") -> dict[str, object]:
    """As cores do desenho valem só no Dark+; Cursor Dark e Cursor Light usam as do próprio tema.

    A cor do espaço (`title_color`) entra em `titleBar.activeBackground` dentro do escopo de cada tema
    da aba Temas e no do tema em uso (`theme`), que pode ser de uma extensão.
    Sem ela, o que já estava dentro do escopo é preservado.
    """
    raw = current if isinstance(current, dict) else {}
    plain = dark_plus_colors()
    kept = {key: value for key, value in raw.items() if key.startswith("[") or key not in plain}
    scope = kept.get(f"[{DARK_PLUS}]")
    kept[f"[{DARK_PLUS}]"] = {**plain, **(scope if isinstance(scope, dict) else {})}
    if title_color:
        for name in dict.fromkeys((*THEME_SCOPES, *([theme] if theme else []))):
            inner = kept.get(f"[{name}]")
            kept[f"[{name}]"] = {**(inner if isinstance(inner, dict) else {}), TITLE_BAR: title_color}
    return kept


_JSONC = re.compile(r'"(?:\\.|[^"\\])*"|//[^\n]*|/\*.*?\*/|,(?=(?:\s|//[^\n]*|/\*.*?\*/)*[}\]])', re.DOTALL)


def read_editor_settings(path: Path) -> dict[str, object] | None:
    """O `settings.json` do editor, que aceita comentário e vírgula sobrando. `None` quando não dá para ler.

    Quem recebe `None` não regrava: escrever por cima apagaria o tema e as outras escolhas da pessoa.
    """
    try:
        text = path.read_text(encoding="utf-8-sig")
    except FileNotFoundError:
        return {}
    except (OSError, UnicodeError):
        return None
    plain = _JSONC.sub(lambda found: found.group() if found.group().startswith('"') else " ", text)
    if not plain.strip():
        return {}
    try:
        data = json.loads(plain)
    except json.JSONDecodeError:
        return None
    return data if isinstance(data, dict) else None


def _maximize_lobby(user: Path) -> None:
    """O Início abre maximizado: o editor restaura o último modo gravado, então o modo muda antes de abrir.

    Só o modo muda; posição, tamanho, zoom e o resto do arquivo ficam. Arquivo ausente ou ilegível fica como está.
    """
    path = user / "globalStorage" / "storage.json"
    try:
        stored = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError):
        return
    windows = stored.get("windowsState") if isinstance(stored, dict) else None
    if not isinstance(windows, dict):
        return
    changed = False
    for name in WINDOW_STATES:
        entry = windows.get(name)
        state = entry.get("uiState") if isinstance(entry, dict) else None
        if isinstance(state, dict) and state.get("mode") != WINDOW_MAXIMIZED:
            state["mode"] = WINDOW_MAXIMIZED
            changed = True
    if changed:
        try:
            _write(path, stored, False)
        except OSError:
            return


def ensure_editor_dir(
    editor: Path,
    *,
    space_name: str = "",
    space_color: str = "",
    lobby: bool = False,
    extension: bool = False,
    claude_wrapper: str = "",
) -> None:
    """Prepara o `--user-data-dir`. Com o espaço: `window.title` com o nome e a cor na barra de título.

    Com `extension` (espaço do método «Extensão do Claude») soma as chaves da extensão; o resto do arquivo fica.
    `claude_wrapper` liga a ponte do celular; vazio, a chave sai, se foi este programa que a pôs.
    """
    user = editor / "User"
    user.mkdir(parents=True, exist_ok=True)
    (editor / "extensions").mkdir(parents=True, exist_ok=True)
    window: dict[str, object] = {**WINDOW_SETTINGS}
    if lobby:
        window.update(LOBBY_SETTINGS)
        _maximize_lobby(user)
    if extension:
        window.update(EXTENSION_SETTINGS)
        if claude_wrapper:
            window[CLAUDE_WRAPPER] = claude_wrapper
    if space_name.strip():
        window["window.title"] = space_name.strip()
    settings = user / "settings.json"
    if settings.is_file():
        current = read_editor_settings(settings)
        if current is None:
            return
        if current:
            merged = {**current, **window}
            ours = current.get(CLAUDE_WRAPPER)
            if not claude_wrapper and isinstance(ours, str) and Path(ours).name == CLAUDE_LAUNCHER:
                merged.pop(CLAUDE_WRAPPER)
            excluded = current.get("files.watcherExclude")
            if isinstance(excluded, dict):
                merged["files.watcherExclude"] = {**WATCHER_EXCLUDE, **excluded}
            if merged.get("workbench.colorTheme") == "Default Dark+":
                merged["workbench.colorTheme"] = DARK_PLUS
            merged["workbench.colorCustomizations"] = _scoped_colors(
                current.get("workbench.colorCustomizations"),
                space_color.strip(),
                str(merged.get("workbench.colorTheme") or ""),
            )
            if merged != current:
                _write(settings, merged, False)
            return
    payload = {
        **window,
        "workbench.colorTheme": DARK_PLUS,
        "workbench.colorCustomizations": _scoped_colors(None, space_color.strip()),
    }
    _write(settings, payload, False)


def _ensure(path: Path, payload: dict[str, object], private: bool) -> None:
    if path.is_file():
        return
    _write(path, payload, private)


def _redact(text: str, redactions: tuple[str, ...]) -> str:
    for secret in redactions:
        if secret:
            text = text.replace(secret, "")
    return text


_HIDDEN = {"key", "secret", "token", "api_key", "apiKey"}


# `conversations.json` é o índice (metadados, `threadFile`); o fio de cada conversa fica em `conversations/<nome>.json`.
# Registro com `thread` inline é o formato antigo, lido como sempre e convertido na primeira gravação.
CONVERSATIONS_DIR = "conversations"
_FILE_NAME = re.compile(r"^[A-Za-z0-9._-]{1,120}$")
_INDEX = "\0index"


def conversation_file(root: Path, agent_id: str) -> Path:
    """O arquivo do fio de uma conversa. Um `agentId` fora do padrão vira `x-<sha256>`: o nome nunca sai da pasta."""
    if _FILE_NAME.match(agent_id) and not agent_id.startswith("."):
        name = agent_id
    else:
        name = "x-" + hashlib.sha256(agent_id.encode("utf-8")).hexdigest()[:32]
    return root / CONVERSATIONS_DIR / f"{name}.json"


def _without_hidden(line: object) -> object:
    if not isinstance(line, dict):
        return line
    clean = {key: value for key, value in line.items() if key not in _HIDDEN}
    extra = clean.get("extra")
    if isinstance(extra, dict):
        clean["extra"] = {key: value for key, value in extra.items() if key not in _HIDDEN}
    return clean


def _read_thread(root: Path, agent_id: str) -> list[object] | None:
    """O fio do arquivo da conversa. Ausente: fio vazio (o agente do SDK guarda a memória dele).

    Corrompido (JSON inválido, bytes fora do UTF-8, de outro agente) vai para `<nome>.corrompido`, para a próxima
    gravação não apagar o resto. Erro de leitura passageiro (permissão, E/S): `None`, e a conversa fica fora desta
    subida com o arquivo intacto. O log leva só o tipo do erro, nunca o conteúdo.
    """
    target = conversation_file(root, agent_id)
    try:
        raw = target.read_bytes()
    except FileNotFoundError:
        _LOG.warning("Arquivo de uma conversa ausente; abre com o fio vazio.")
        return []
    except OSError as exc:
        _LOG.warning("Não leu o arquivo de uma conversa (%s); fica para a próxima subida.", type(exc).__name__)
        return None
    try:
        data = json.loads(raw.decode("utf-8"))
    except (UnicodeError, json.JSONDecodeError):
        data = None
    if not isinstance(data, dict) or data.get("agentId") != agent_id or not isinstance(data.get("thread"), list):
        _LOG.warning("Arquivo de uma conversa corrompido; guardado à parte.")
        try:
            os.replace(target, target.with_suffix(".corrompido"))
        except OSError:
            pass
        return []
    return [_without_hidden(line) for line in data["thread"]]


def read_conversations(path: Path, *, threads: bool = True) -> list[dict[str, object]]:
    """Os registros do índice. Com `threads`, o fio de cada conversa vem em `thread`, do arquivo dela ou inline.

    Quem só precisa dos metadados (o guia, o Início) passa `threads=False` e não abre os arquivos das conversas.
    """
    if not path.is_file():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError):
        return []
    if not isinstance(data, dict):
        return []
    raw = data.get("conversations")
    if not isinstance(raw, list):
        return []
    kept: list[dict[str, object]] = []
    for item in raw:
        if not isinstance(item, dict) or item.get("source") == "cursor":
            continue
        agent_id = item.get("agentId")
        if not isinstance(agent_id, str) or not agent_id:
            continue
        record = {key: value for key, value in item.items() if key not in _HIDDEN}
        if threads and "thread" not in record and "threadFile" in record:
            thread = _read_thread(path.parent, agent_id)
            if thread is None:
                # Fora do quadro, o gravador mantém o registro do índice como está e não toca o arquivo.
                continue
            record["thread"] = thread
        kept.append(record)
    return kept


def _line_record(line: object, redactions: tuple[str, ...]) -> dict[str, object]:
    extra = getattr(line, "extra", {}) or {}
    clean: dict[str, object] = {}
    if isinstance(extra, dict):
        for key, value in extra.items():
            if str(key) in _HIDDEN:
                continue
            if isinstance(value, str):
                clean[str(key)] = _redact(value, redactions)
            else:
                clean[str(key)] = value
    record: dict[str, object] = {
        "kind": line.kind,
        "text": _redact(line.text, redactions),
        "name": line.name,
        "state": line.state,
    }
    if line.state == "steer":
        record["mark"] = "Direcionamento"
    elif line.state == "queued":
        record["mark"] = "Na fila"
    if clean:
        record["extra"] = clean
    return record


def _index_record(item: object, account_id: str | None, redactions: tuple[str, ...]) -> dict[str, object]:
    params = [{"id": key, "value": value} for key, value in getattr(item, "model_params", ()) or ()]
    # O offset do stream só vale com a run em curso (terminal apaga). É lido antes do fio, que quem chama copia depois:
    # o offset gravado nunca passa das linhas gravadas. Opaco: vai como veio, sem comparar nem cortar.
    offset = getattr(item, "offset", None) if item.status == "running" else None
    return {
        "agentId": item.agent_id,
        "runId": item.run_id,
        "folder": item.folder,
        "account": item.account or account_id or "",
        "title": _redact(item.title, redactions),
        "open": item.tab_open,
        "mode": item.mode,
        "model": item.model_id,
        **({"modelParams": params} if params else {}),
        "status": item.status,
        "cwd": getattr(item, "cwd", "") or "",
        "dirs": list(getattr(item, "dirs", ()) or ()),
        **({"offset": offset} if isinstance(offset, str) and offset else {}),
    }


def _same_bytes(path: Path, raw: bytes) -> bool:
    try:
        return path.stat().st_size == len(raw) and path.read_bytes() == raw
    except OSError:
        return False


def rewrite_index(root: Path, records: list[dict[str, object]]) -> None:
    """Troca o índice das conversas. Só com o runtime do espaço parado, ou antes de ele ler as conversas."""
    _write_bytes(root / "conversations.json", _encode({"conversations": records}), False)


def _put_thread(
    root: Path, agent_id: str, lines: list[object], digests: dict[str, str] | None, written: set[str] | None = None
) -> bool:
    """Grava o arquivo de uma conversa (tmp, fsync, replace). Mesmos bytes: não toca o disco. `written` diz quem mudou."""
    target = conversation_file(root, agent_id)
    try:
        raw = _encode({"agentId": agent_id, "thread": lines})
        digest = hashlib.sha256(raw).hexdigest()
        if digests is not None and digests.get(agent_id) == digest and target.is_file():
            return True
        # Na primeira gravação da subida ainda não há hash guardado: vale o que está no disco.
        if not _same_bytes(target, raw):
            _write_bytes(target, raw, False)
            if written is not None:
                written.add(agent_id)
    except (OSError, ValueError) as exc:
        # Só o tipo e o errno: nunca o conteúdo da conversa.
        _LOG.warning("Não gravou uma conversa (%s, errno %s).", type(exc).__name__, getattr(exc, "errno", None))
        return False
    if digests is not None:
        digests[agent_id] = digest
    return True


def _write_conversations(
    root: Path,
    runs: object | None,
    account_id: str | None,
    redactions: tuple[str, ...],
    only: set[str] | None = None,
    digests: dict[str, str] | None = None,
) -> set[str]:
    """Grava os arquivos das conversas e, por último, o índice. Devolve as conversas cujo arquivo falhou.

    `only` limita às conversas marcadas (as outras ficam no índice como estão); `digests` guarda o hash dos bytes
    gravados, para não regravar o que não mudou. O índice nunca aponta para um arquivo que não foi gravado: a conversa
    nova cujo arquivo falhou fica fora dele nesta rodada. Falha do índice sobe (`OSError`), e a rodada inteira volta.
    """
    path = root / "conversations.json"
    listed = ()
    board = None
    if runs is not None:
        board = getattr(runs, "board", None)
        if board is not None:
            listed = tuple(item for item in board.listed() if not item.agent_id.startswith("draft-"))
    if not listed:
        _ensure(path, {"conversations": []}, False)
        return set()
    # Agentes que uma edição substituiu: o registro velho não volta do índice e o arquivo dele é apagado.
    retired = {agent for agent in (getattr(runs, "retired", None) or ()) if isinstance(agent, str)}
    previous = read_conversations(path, threads=False)
    if any("thread" in record for record in previous):
        # Formato antigo: a primeira gravação converte tudo.
        only = None
    order: list[str] = []
    by_id: dict[str, dict[str, object]] = {}
    for record in previous:
        agent = record.get("agentId")
        if isinstance(agent, str) and agent not in by_id and agent not in retired and not agent.startswith("draft-"):
            order.append(agent)
            by_id[agent] = record
    current = {item.agent_id: item for item in listed if item.agent_id not in retired}
    failed: set[str] = set()
    for agent in list(order):
        record = by_id[agent]
        if agent in current or not isinstance(record.get("thread"), list):
            continue
        # Conversa só no índice (fora do quadro), ainda inline: o fio vai para o arquivo.
        if _put_thread(root, agent, record["thread"], digests):  # type: ignore[arg-type]
            by_id[agent] = {
                **{key: value for key, value in record.items() if key != "thread"},
                "threadFile": conversation_file(root, agent).name,
            }
        else:
            failed.add(agent)
    for agent, item in current.items():
        old = by_id.get(agent)
        if only is not None and agent not in only and old is not None and "threadFile" in old:
            continue
        meta = _index_record(item, account_id, redactions)
        lines = list(board.thread(agent)) if board is not None else list(item.lines)
        written: set[str] = set()
        put = _put_thread(root, agent, [_line_record(line, redactions) for line in lines], digests, written)
        # A data é a da última mudança do fio. Abrir a aba ou regravar o mesmo fio não a muda.
        kept_date = old.get("updatedAt") if old is not None else None
        if agent in written:
            meta["updatedAt"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
        elif isinstance(kept_date, str):
            meta["updatedAt"] = kept_date
        if put:
            meta["threadFile"] = conversation_file(root, agent).name
        elif old is not None and "threadFile" in old:
            failed.add(agent)
            meta["threadFile"] = old["threadFile"]
            # O fio no disco é o antigo: o offset não pode passar dele.
            meta.pop("offset", None)
            if isinstance(old.get("offset"), str) and old["offset"] and meta["status"] == "running":
                meta["offset"] = old["offset"]
        else:
            # Arquivo novo que falhou: o índice segue com o registro antigo (inline) ou sem a conversa.
            failed.add(agent)
            continue
        if agent not in by_id:
            order.append(agent)
        by_id[agent] = meta
    raw = _encode({"conversations": [by_id[agent] for agent in order]})
    digest = hashlib.sha256(raw).hexdigest()
    if digests is None or digests.get(_INDEX) != digest or not path.is_file():
        _write_bytes(path, raw, False)
        if digests is not None:
            digests[_INDEX] = digest
    for agent in retired:
        try:
            conversation_file(root, agent).unlink(missing_ok=True)
        except OSError as exc:
            _LOG.warning("Não apagou o arquivo de uma conversa editada (%s).", type(exc).__name__)
        if digests is not None:
            digests.pop(agent, None)
    return failed


def write_conversations(
    root: Path,
    runs: object | None,
    account_id: str | None,
    redactions: tuple[str, ...],
    only: set[str] | None = None,
    digests: dict[str, str] | None = None,
) -> set[str]:
    """As conversas do espaço: um arquivo por conversa e o índice `conversations.json`, sem chave nem credencial."""
    return _write_conversations(root, runs, account_id, redactions, only, digests)


def persist_copy(
    root: Path,
    runs: object | None = None,
    redactions: tuple[str, ...] = (),
    account_id: str | None = None,
    machine_root: Path | None = None,
    provider: str = DEFAULT_PROVIDER,
) -> None:
    """`root` é a raiz do espaço; `machine_root`, a das contas e dos perfis.

    O espaço com extensão não tem `mcp.json`, `skills.json`, `model.json` nem `conversations.json`: as conversas
    são da extensão e as abas MCP e Skills não se aplicam a ele (D6, D10).
    """
    extension = is_extension(provider)
    root.mkdir(parents=True, exist_ok=True)
    ensure_editor_dir(root / "editor", extension=extension)
    _ensure(root / "repositorios.json", {"tokens": []}, True)
    if not extension:
        _ensure(root / "mcp.json", {"servers": []}, False)
        _ensure(root / "skills.json", {"disabled": []}, False)
        _ensure(root / "model.json", {"id": "auto"}, False)
        _write_conversations(root, runs, account_id, redactions)
    machine = machine_root if machine_root is not None else root
    source = key_file(machine)
    if source.is_file():
        doc = read_accounts(source)
        accounts = doc.get("accounts")
        if isinstance(accounts, list):
            for item in accounts:
                if isinstance(item, dict) and isinstance(item.get("id"), str) and _wants_profile(item):
                    ensure_profile(machine, item["id"])


class ConversationWriter:
    """Grava as conversas a cada mudança do fio: no máximo uma vez por segundo, no fim de cada run e ao fechar.

    O runtime é o único escritor dos arquivos do seu espaço (lock do espaço). A troca é atômica, com `fsync`.
    Com `write_some(lote)` (lote `None` = todas), grava só as conversas marcadas e devolve as que falharam, que
    continuam marcadas. A gravação roda na thread do gravador: `settled` só marca e acorda, nunca toca o disco.
    """

    def __init__(
        self,
        write: Callable[[], None],
        changes: object,
        *,
        interval: float = 1.0,
        clock: Callable[[], float] | None = None,
        write_some: Callable[[set[str] | None], set[str]] | None = None,
    ) -> None:
        import time

        self._write = write
        self._write_some = write_some
        self._changes = changes
        self.interval = interval
        self._clock = clock if clock is not None else time.monotonic
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._marked = threading.Event()
        self._urgent = threading.Event()
        # As conversas a gravar. `_everything`: uma mudança sem agente (`changes`), vale como todas. Lock só do conjunto,
        # nunca retido durante a cópia do fio nem a escrita.
        self._dirty: set[str] = set()
        self._everything = False
        self._dirty_lock = threading.Lock()
        self._thread: threading.Thread | None = None
        self._last = float("-inf")
        self.writes = 0

    def _take(self, agent: str | None, everything: bool) -> set[str] | None:
        with self._dirty_lock:
            if everything or self._everything:
                batch: set[str] | None = None
            else:
                batch = set(self._dirty)
                if agent:
                    batch.add(agent)
            self._dirty.clear()
            self._everything = False
        return batch

    def _rearm(self, batch: set[str] | None) -> None:
        with self._dirty_lock:
            if batch is None:
                self._everything = True
            else:
                self._dirty.update(batch)
        self._marked.set()

    def flush(self, agent: str | None = None) -> None:
        """Grava agora: tudo, ou o que está marcado mais `agent`. Nunca levanta por erro de disco.

        Se não gravou, rearma a gravação: o `_loop` tenta de novo na rodada seguinte, sem esperar outra mudança.
        """
        self._run(self._take(agent, agent is None))

    def _run(self, batch: set[str] | None) -> None:
        if batch is not None and not batch:
            return
        with self._lock:
            saved = False
            failed: set[str] = set()
            for _attempt in range(3):
                try:
                    if self._write_some is not None:
                        failed = set(self._write_some(batch) or ())
                    else:
                        self._write()
                    saved = True
                    break
                except RuntimeError:
                    # O fio mudou enquanto era copiado; a próxima volta pega o estado novo.
                    continue
                except (OSError, ValueError) as exc:
                    # Disco cheio, permissão, texto que o disco não codifica (`UnicodeEncodeError`): só o tipo e o
                    # errno vão ao log, nunca o conteúdo da conversa.
                    _LOG.warning(
                        "Não gravou conversations.json (%s, errno %s).", type(exc).__name__, getattr(exc, "errno", None)
                    )
                    break
            # `_last` anda também na falha: sem isso o `_loop` repetiria a cada 0,25 s. A próxima rodada tenta de novo.
            self._last = self._clock()
            if saved:
                self.writes += 1
                if failed:
                    self._rearm(failed)
            else:
                self._rearm(batch)

    def mark(self, agent: str | None = None) -> None:
        """O fio de `agent` mudou (sem agente: qualquer um): grava na próxima volta."""
        with self._dirty_lock:
            if agent:
                self._dirty.add(agent)
            else:
                self._everything = True
        self._marked.set()

    def settled(self, agent: str | None = None) -> None:
        """A run de `agent` terminou: grava já, na thread do gravador (quem avisa segura a trava do estado)."""
        self.mark(agent)
        self._urgent.set()

    def start(self) -> None:
        if self._thread is not None:
            return
        self._thread = threading.Thread(target=self._loop, name="workspace-agent-conversas", daemon=True)
        self._thread.start()

    def _loop(self) -> None:
        seen = int(getattr(self._changes, "count", 0))
        dirty = False
        while not self._stop.is_set():
            count = self._changes.wait(seen, 0.25)  # type: ignore[attr-defined]
            if count != seen:
                # A mudança não diz de que conversa é: todas são candidatas, e o hash dos bytes poupa as iguais.
                seen = count
                self.mark()
            if self._marked.is_set():
                self._marked.clear()
                dirty = True
            if not dirty:
                continue
            wait = self._last + self.interval - self._clock()
            if wait > 0 and not self._urgent.is_set():
                self._stop.wait(min(wait, 0.25))
                continue
            self._urgent.clear()
            dirty = False
            batch = self._take(None, False)
            try:
                self._run(batch)
            except Exception as exc:
                # Cinto: a thread de gravação não morre por nada que `flush` deixe passar.
                _LOG.warning("Gravação das conversas falhou (%s).", type(exc).__name__)
                self._last = self._clock()
                self._rearm(batch)

    def stop(self) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=5)
            self._thread = None
        self.flush()
