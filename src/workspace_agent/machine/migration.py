"""Migração dos dados da versão anterior e adoção deles ao criar um espaço (D14).

Na primeira subida do guia sem `espacos/`, os arquivos antigos da raiz vão (rename, nunca cópia nem
apagar) para `migracao-<data>/`, junto com `indice.json`. Nenhum espaço nasce sozinho: ao criar um
espaço, `adopt` traz para ele as conversas do par (conta, diretório), os servidores MCP, os plugins e
os tokens da conta, o `editor/`, `model.json`, `skills.json` e as worktrees do diretório.

Ordem que impede perda: o índice é gravado antes de qualquer rename, e cada rename é atômico, então o
dado está sempre no disco, na raiz ou em `migracao-<data>/`. A adoção grava `pending` no índice antes
de copiar, cada passo é idempotente e o par só sai do índice na gravação final. Uma queda em qualquer
ponto é retomada pela próxima subida do guia (`migrate`) ou pela próxima adoção.

Em `root/`: `migracao.json` (marcador: pasta e estado) e `migracao.lock` (lock de arquivo).
"""

from __future__ import annotations

import copy
import fcntl
import json
import os
import shutil
import stat
import subprocess
from collections.abc import Callable, Iterator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import date as _date
from pathlib import Path

from workspace_agent.core.domain import Folder, Space
from workspace_agent.core.spaces import read_space, space_dir, spaces_root
from workspace_agent.agent.worktrees import digest_of

MARKER = "migracao.json"
LOCK = "migracao.lock"
INDEX = "indice.json"
PREFIX = "migracao-"
DISCARDING = ".descartando"

MOVED_FILES = (
    "folders.json",
    "conversations.json",
    "mcp.json",
    "model.json",
    "repositorios.json",
    "skills.json",
    "oauth-clients.json",
)
MOVED_DIRS = ("editor", "plugins", "worktrees")
MOVED_GLOBS = ("window-profile*",)
# Ficam na raiz da máquina: accounts.json, platform-key.json, browser/, pessoal/, phone-secret.json.

Checkpoint = Callable[[str], None]
GitRun = Callable[[Path, Path], None]  # (diretório principal, checkout)


def _noop(_name: str) -> None:
    return None


# ---------------------------------------------------------------------------
# índice (puro)


@dataclass(frozen=True)
class Legacy:
    """O que os arquivos antigos têm, já lido. Sem caminho de disco além dos que os dados trazem."""

    folders: tuple[tuple[str, str], ...] = ()
    conversations: tuple[dict[str, object], ...] = ()
    servers: tuple[dict[str, object], ...] = ()
    plugins: tuple[dict[str, object], ...] = ()
    tokens: tuple[dict[str, object], ...] = ()
    has_editor: bool = False
    has_model: bool = False
    has_skills: bool = False
    # (nome da pasta, caminho, digest) das worktrees que existem no disco.
    worktrees: tuple[tuple[str, str, str], ...] = ()


def _account_of(item: dict[str, object]) -> str:
    value = item.get("account")
    return value if isinstance(value, str) else ""


def _listed(item: object) -> bool:
    if not isinstance(item, dict) or item.get("source") == "cursor":
        return False
    agent = item.get("agentId")
    return isinstance(agent, str) and bool(agent) and not agent.startswith("draft-")


def pair_key(account: str, folder: str) -> tuple[str, str]:
    return (account, folder)


def build_index(legacy: Legacy, date: str) -> dict[str, object]:
    """O índice dos dados antigos. Pura: não lê nem grava, e nunca leva segredo (só contagens)."""
    paths = dict(legacy.folders)
    counts: dict[tuple[str, str], int] = {}
    for item in legacy.conversations:
        if not _listed(item):
            continue
        folder = item.get("folder")
        if not isinstance(folder, str):
            continue
        key = pair_key(_account_of(item), folder)
        counts[key] = counts.get(key, 0) + 1
    pairs = [
        {"account": key[0], "folder": key[1], "path": paths.get(key[1], ""), "conversations": number}
        for key, number in sorted(counts.items(), key=lambda entry: (entry[0][1], entry[0][0]))
    ]
    per_account: dict[str, dict[str, int]] = {}
    unassigned = {"servers": 0, "plugins": 0, "tokens": 0}
    for label, items in (("servers", legacy.servers), ("plugins", legacy.plugins), ("tokens", legacy.tokens)):
        for item in items:
            account = _account_of(item)
            if not account:
                unassigned[label] += 1
                continue
            per_account.setdefault(account, {"servers": 0, "plugins": 0, "tokens": 0})[label] += 1
    return {
        "version": 1,
        "date": date,
        "folders": [{"name": name, "path": path} for name, path in legacy.folders],
        "pairs": pairs,
        "accounts": [{"account": key, **per_account[key]} for key in sorted(per_account)],
        "unassigned": unassigned,
        "editor": {"present": legacy.has_editor, "adoptedBy": ""},
        "model": legacy.has_model,
        "skills": legacy.has_skills,
        "worktrees": [{"folder": name, "path": path, "digest": digest} for name, path, digest in legacy.worktrees],
        "conflicts": [],
        "pending": None,
    }


def _norm(path: str) -> str:
    return os.path.normpath(os.path.expanduser(path)) if path else ""


def folder_matches(pair: dict[str, object], folder: Folder) -> bool:
    """O diretório do espaço é a pasta do par: pelo caminho; sem caminho antigo, pelo nome."""
    path = pair.get("path")
    if isinstance(path, str) and path:
        return _norm(path) == _norm(folder.path)
    return pair.get("folder") == folder.name


def match_pairs(index: dict[str, object], account: str, folders: Sequence[Folder]) -> list[dict[str, object]]:
    """Os pares do índice que um espaço com essa conta e esses diretórios adota: o da conta e o sem conta."""
    raw = index.get("pairs")
    found: list[dict[str, object]] = []
    for pair in raw if isinstance(raw, list) else []:
        if not isinstance(pair, dict) or pair.get("account") not in {account, ""}:
            continue
        if any(folder_matches(pair, folder) for folder in folders):
            found.append(pair)
    return found


# ---------------------------------------------------------------------------
# disco


def _write_json(path: Path, payload: object, mode: int = 0o644) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    raw = (json.dumps(payload, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, mode)
    try:
        os.write(descriptor, raw)
        os.fsync(descriptor)
    finally:
        os.close(descriptor)
    os.chmod(temporary, mode)
    os.replace(temporary, path)


def _read_doc(path: Path) -> dict[str, object]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError):
        return {}
    return data if isinstance(data, dict) else {}


def _dicts(document: dict[str, object], key: str) -> list[dict[str, object]]:
    raw = document.get(key)
    return [item for item in raw if isinstance(item, dict)] if isinstance(raw, list) else []


@contextmanager
def _locked(root: Path) -> Iterator[None]:
    """Uma migração ou adoção por vez na máquina: a segunda espera e já encontra tudo pronto."""
    root.mkdir(parents=True, exist_ok=True)
    descriptor = os.open(root / LOCK, os.O_RDWR | os.O_CREAT, 0o600)
    try:
        fcntl.flock(descriptor, fcntl.LOCK_EX)
        yield
    finally:
        try:
            fcntl.flock(descriptor, fcntl.LOCK_UN)
        finally:
            os.close(descriptor)


def _marker(root: Path) -> dict[str, str] | None:
    data = _read_doc(root / MARKER)
    name, state = data.get("dir"), data.get("state")
    if not isinstance(name, str) or not name.startswith(PREFIX) or "/" in name or "\\" in name:
        return None
    if state not in {"moving", "ready", "discarded"}:
        return None
    return {"dir": name, "state": str(state)}


def _write_marker(root: Path, name: str, state: str) -> None:
    _write_json(root / MARKER, {"dir": name, "state": state})


def _candidates(root: Path) -> list[str]:
    names = [name for name in (*MOVED_FILES, *MOVED_DIRS) if os.path.lexists(root / name)]
    for pattern in MOVED_GLOBS:
        names.extend(sorted(entry.name for entry in root.glob(pattern)))
    return names


def read_legacy(root: Path) -> Legacy:
    """Lê os arquivos antigos da raiz. Só leitura."""
    folders: list[tuple[str, str]] = []
    for item in _dicts(_read_doc(root / "folders.json"), "folders"):
        name, path = item.get("name"), item.get("path")
        if isinstance(name, str) and isinstance(path, str):
            folders.append((name, path))
    mcp = _read_doc(root / "mcp.json")
    worktrees: list[tuple[str, str, str]] = []
    for name, path in folders:
        digest = digest_of(Path(path))
        if (root / "worktrees" / digest).is_dir():
            worktrees.append((name, path, digest))
    return Legacy(
        folders=tuple(folders),
        conversations=tuple(_dicts(_read_doc(root / "conversations.json"), "conversations")),
        servers=tuple(_dicts(mcp, "servers")),
        plugins=tuple(_dicts(mcp, "plugins")),
        tokens=tuple(_dicts(_read_doc(root / "repositorios.json"), "tokens")),
        has_editor=(root / "editor").is_dir(),
        has_model=(root / "model.json").is_file(),
        has_skills=(root / "skills.json").is_file(),
        worktrees=tuple(worktrees),
    )


def _cleanup_discards(root: Path) -> None:
    """Termina um «Descartar dados antigos» que caiu entre o rename e o rmtree."""
    for leftover in sorted(root.glob(PREFIX + "*" + DISCARDING)):
        name = leftover.name[: -len(DISCARDING)]
        shutil.rmtree(leftover, ignore_errors=True)
        marker = _marker(root)
        if marker is not None and marker["dir"] == name and marker["state"] != "discarded":
            _write_marker(root, name, "discarded")


def _finish_move(root: Path, marker: dict[str, str], checkpoint: Checkpoint) -> None:
    folder = root / marker["dir"]
    folder.mkdir(parents=True, exist_ok=True)
    index_path = folder / INDEX
    if not index_path.is_file():
        # Nada foi movido ainda: o índice sempre vem antes do primeiro rename.
        date = marker["dir"][len(PREFIX) :]
        _write_json(index_path, build_index(read_legacy(root), date))
        checkpoint("index")
    conflicts: list[str] = []
    for name in _candidates(root):
        target = folder / name
        if os.path.lexists(target):
            conflicts.append(name)  # nunca sobrescreve: o arquivo da raiz fica onde está
            continue
        os.rename(root / name, target)
        checkpoint(f"move:{name}")
    if conflicts:
        index = _read_doc(index_path)
        known = index.get("conflicts")
        merged = sorted({*(known if isinstance(known, list) else []), *conflicts})
        index["conflicts"] = merged
        _write_json(index_path, index)
    _write_marker(root, marker["dir"], "ready")
    checkpoint("ready")


def migrate(root: Path, *, date: str | None = None, checkpoint: Checkpoint = _noop) -> str:
    """Move os arquivos antigos na primeira subida e retoma o que uma queda deixou. Idempotente.

    Devolve `moved`, `resumed`, `skipped` (há `espacos/` ou já migrou) ou `none` (nada antigo).
    """
    with _locked(root):
        _cleanup_discards(root)
        marker = _marker(root)
        outcome = "skipped"
        if marker is None:
            if spaces_root(root).exists():
                return "skipped"
            if not (root / "folders.json").is_file() and not (root / "accounts.json").is_file():
                return "none"
            # Uma queda entre o mkdir e o marcador deixa uma pasta sem índice: reaproveita-a.
            unused = sorted(entry.name for entry in root.glob(PREFIX + "*") if entry.is_dir() and not entry.name.endswith(DISCARDING) and not (entry / INDEX).exists())
            name = unused[0] if unused else PREFIX + (date or _date.today().isoformat())
            (root / name).mkdir(parents=True, exist_ok=True)
            checkpoint("dir")
            _write_marker(root, name, "moving")
            checkpoint("marker")
            marker = {"dir": name, "state": "moving"}
            outcome = "moved"
        if marker["state"] == "moving":
            _finish_move(root, marker, checkpoint)
            if outcome != "moved":
                outcome = "resumed"
        if _resume_pending(root, checkpoint):
            outcome = "resumed"
        return outcome


# ---------------------------------------------------------------------------
# leitura para o Início


def _ready(root: Path) -> tuple[Path, dict[str, object]] | None:
    marker = _marker(root)
    if marker is None or marker["state"] != "ready":
        return None
    folder = root / marker["dir"]
    index = _read_doc(folder / INDEX)
    return (folder, index) if index else None


def previous_data(root: Path) -> dict[str, object] | None:
    """«Dados da versão anterior»: o índice, com `dir`. Nada quando não há migração ou foi descartada."""
    found = _ready(root)
    if found is None:
        return None
    folder, index = found
    return {**index, "dir": folder.name}


def bring_counts(root: Path, account: str) -> dict[str, int]:
    """Servidores, plugins e tokens que Novo espaço pode trazer para essa conta (inclui os sem conta)."""
    found = _ready(root)
    total = {"servers": 0, "plugins": 0, "tokens": 0}
    if found is None:
        return total
    _folder, index = found
    for entry in [*_dicts(index, "accounts"), {"account": "", **_unassigned(index)}]:
        if entry.get("account") in {account, ""}:
            for key in total:
                value = entry.get(key)
                total[key] += value if isinstance(value, int) else 0
    return total


def _unassigned(index: dict[str, object]) -> dict[str, int]:
    raw = index.get("unassigned")
    out = {"servers": 0, "plugins": 0, "tokens": 0}
    if isinstance(raw, dict):
        for key in out:
            value = raw.get(key)
            out[key] = value if isinstance(value, int) else 0
    return out


def leftovers(root: Path) -> list[dict[str, object]]:
    """O que ainda está em `migracao-<data>/`, para a confirmação de «Descartar dados antigos»."""
    found = _ready(root)
    if found is None:
        return []
    folder, index = found
    rows: list[dict[str, object]] = []
    for pair in _dicts(index, "pairs"):
        rows.append(
            {
                "kind": "conversations",
                "account": pair.get("account"),
                "folder": pair.get("folder"),
                "count": pair.get("conversations"),
            }
        )
    for entry in _dicts(index, "accounts"):
        rows.append({"kind": "account-data", **{key: entry.get(key) for key in ("account", "servers", "plugins", "tokens")}})
    loose = _unassigned(index)
    if any(loose.values()):
        rows.append({"kind": "account-data", "account": "", **loose})
    editor = index.get("editor")
    if isinstance(editor, dict) and editor.get("present") and (folder / "editor").is_dir():
        rows.append({"kind": "editor", "adoptedBy": editor.get("adoptedBy") or ""})
    for item in _dicts(index, "worktrees"):
        rows.append({"kind": "worktrees", "folder": item.get("folder"), "path": item.get("path")})
    for name in ("model", "skills"):
        if index.get(name) and (folder / f"{name}.json").is_file():
            rows.append({"kind": name})
    return rows


def discard(root: Path, *, checkpoint: Checkpoint = _noop) -> bool:
    """«Descartar dados antigos». Recusa enquanto uma adoção está pela metade. O rename vem antes do rmtree."""
    with _locked(root):
        _cleanup_discards(root)
        marker = _marker(root)
        if marker is None or marker["state"] != "ready":
            return False
        folder = root / marker["dir"]
        if _read_doc(folder / INDEX).get("pending"):
            return False
        if folder.exists():
            os.rename(folder, root / (marker["dir"] + DISCARDING))
        checkpoint("renamed")
        _write_marker(root, marker["dir"], "discarded")
        checkpoint("marker")
        shutil.rmtree(root / (marker["dir"] + DISCARDING), ignore_errors=True)
        return True


# ---------------------------------------------------------------------------
# adoção


@dataclass
class Adoption:
    conversations: int = 0
    servers: int = 0
    plugins: int = 0
    tokens: int = 0
    editor: str = ""  # `full` (o primeiro espaço), `settings` (os seguintes) ou vazio
    worktrees: int = 0
    pending: bool = False
    notes: list[str] = field(default_factory=list)


def _copy_file(source: Path, target: Path) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_name(target.name + ".tmp")
    shutil.copy2(source, temporary)
    os.replace(temporary, target)


def _merge_tree(source: Path, target: Path) -> None:
    """Copia o que falta em `target`, sem sobrescrever e sem levar socket nem lock. Idempotente."""
    for current, dirs, files in os.walk(source):
        base = Path(current)
        destination_dir = target / base.relative_to(source)
        destination_dir.mkdir(parents=True, exist_ok=True)
        for name in [*files, *(entry for entry in dirs if (base / entry).is_symlink())]:
            origin, destination = base / name, destination_dir / name
            if name == "code.lock" or os.path.lexists(destination):
                continue
            if origin.is_symlink():
                os.symlink(os.readlink(origin), destination)
            elif stat.S_ISREG(origin.stat().st_mode):
                _copy_file(origin, destination)


def _copy_dir_once(source: Path, target: Path) -> None:
    """Pasta inteira por `tmp` + rename: ou existe completa ou não existe."""
    if target.exists():
        return
    temporary = target.with_name(target.name + ".adotando")
    shutil.rmtree(temporary, ignore_errors=True)
    temporary.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(source, temporary, symlinks=True)
    os.rename(temporary, target)


def _rebase(value: object, changes: Sequence[tuple[str, str]]) -> object:
    if isinstance(value, str):
        for old, new in changes:
            if old and old in value:
                value = value.replace(old, new)
        return value
    if isinstance(value, list):
        return [_rebase(item, changes) for item in value]
    if isinstance(value, dict):
        return {key: _rebase(item, changes) for key, item in value.items()}
    return value


def _mine(item: dict[str, object], account: str) -> bool:
    return _account_of(item) in {account, ""}


def _adopt_conversations(
    mdir: Path, target: Path, space: Space, pairs: list[dict[str, object]], paths: dict[str, str]
) -> int:
    keys = {pair_key(str(pair.get("account") or ""), str(pair.get("folder") or "")) for pair in pairs}
    document = _read_doc(target)
    kept = _dicts(document, "conversations")
    known = {item.get("agentId") for item in kept}
    added = 0
    for item in _dicts(_read_doc(mdir / "conversations.json"), "conversations"):
        folder = item.get("folder")
        if not _listed(item) or not isinstance(folder, str) or pair_key(_account_of(item), folder) not in keys:
            continue
        if item.get("agentId") in known:
            continue
        record = copy.deepcopy(item)
        record["dir"] = folder
        record["folder"] = space.name
        record["account"] = space.account
        if not (isinstance(record.get("cwd"), str) and record["cwd"]):
            record["cwd"] = paths.get(folder, "")
        kept.append(record)
        known.add(item.get("agentId"))
        added += 1
    if added or not target.is_file():
        _write_json(target, {"conversations": kept})
    return added


def _adopt_account_data(root: Path, mdir: Path, target: Path, space: Space, counts: Adoption) -> None:
    from workspace_agent.tools.mcp_servers import is_private

    account = space.account
    changes: list[tuple[str, str]] = [(str(root / "plugins"), str(target / "plugins"))]
    old = _read_doc(mdir / "mcp.json")
    plugins_out: list[dict[str, object]] = []
    for item in _dicts(old, "plugins"):
        if not _mine(item, account):
            continue
        record = copy.deepcopy(item)
        record["account"] = account
        path = record.get("path")
        if isinstance(path, str) and path and Path(path).parent.name == "plugins" and (mdir / "plugins" / Path(path).name).is_dir():
            leaf = Path(path).name
            _copy_dir_once(mdir / "plugins" / leaf, target / "plugins" / leaf)
            changes.append((path, str(target / "plugins" / leaf)))
            record["path"] = str(target / "plugins" / leaf)
        plugins_out.append(record)
    servers_out = [
        {**_rebase(copy.deepcopy(item), changes), "account": account}  # type: ignore[dict-item]
        for item in _dicts(old, "servers")
        if _mine(item, account)
    ]
    current = _read_doc(target / "mcp.json")
    servers, plugins = _dicts(current, "servers"), _dicts(current, "plugins")
    have_servers = {(item.get("account"), item.get("name"), item.get("plugin") or "") for item in servers}
    have_plugins = {(item.get("account"), item.get("name")) for item in plugins}
    for item in servers_out:
        if (item.get("account"), item.get("name"), item.get("plugin") or "") not in have_servers:
            servers.append(item)
            counts.servers += 1
    for item in plugins_out:
        if (item.get("account"), item.get("name")) not in have_plugins:
            plugins.append(item)
            counts.plugins += 1
    document = {"servers": servers, "plugins": plugins}
    if counts.servers or counts.plugins or not (target / "mcp.json").is_file():
        _write_json(target / "mcp.json", document, 0o600 if is_private(document) else 0o644)
    tokens = _dicts(_read_doc(target / "repositorios.json"), "tokens")
    have_tokens = {(item.get("account"), item.get("host"), item.get("user") or "") for item in tokens}
    added = 0
    for item in _dicts(_read_doc(mdir / "repositorios.json"), "tokens"):
        record = {**item, "account": account}
        key = (account, record.get("host"), record.get("user") or "")
        if _mine(item, account) and key not in have_tokens:
            tokens.append(record)
            have_tokens.add(key)
            added += 1
    if added:
        _write_json(target / "repositorios.json", {"tokens": tokens}, 0o600)
        counts.tokens += added
    clients = _read_doc(mdir / "oauth-clients.json")
    if isinstance(clients.get("clients"), dict) and not (target / "oauth-clients.json").is_file():
        _write_json(target / "oauth-clients.json", clients, 0o600)


def _git_repair(main: Path, checkout: Path) -> None:
    """O git guarda o caminho antigo da checkout: `worktree repair`, em melhor esforço."""
    try:
        subprocess.run(
            ["git", "-C", str(main), "worktree", "repair", str(checkout)],
            check=False,
            capture_output=True,
            timeout=30,
        )
    except (OSError, subprocess.SubprocessError):
        pass


def _adopt_worktrees(mdir: Path, target: Path, space: Space, index: dict[str, object], git: GitRun | None) -> list[str]:
    """Move (rename) as worktrees do diretório para o primeiro espaço que o tem. Devolve os digests."""
    listed = {str(item.get("digest")) for item in _dicts(index, "worktrees")}
    done: list[str] = []
    for folder in space.folders:
        digest = digest_of(Path(folder.path))
        if digest not in listed:
            continue
        source, destination = mdir / "worktrees" / digest, target / "worktrees" / digest
        if source.is_dir() and not destination.exists():
            destination.parent.mkdir(parents=True, exist_ok=True)
            os.rename(source, destination)
        if destination.is_dir():
            done.append(digest)
            for checkout in sorted(entry for entry in destination.iterdir() if entry.is_dir()):
                (git if git is not None else _git_repair)(Path(folder.path), checkout)
    return done


def _execute(
    root: Path,
    mdir: Path,
    index: dict[str, object],
    plan: dict[str, object],
    git: GitRun | None,
    checkpoint: Checkpoint,
) -> Adoption:
    result = Adoption()
    space = read_space(root, str(plan.get("space") or ""))
    index_path = mdir / INDEX
    if space is None:
        # O espaço foi apagado antes da retomada: nada se perde, o par continua no índice.
        index["pending"] = None
        _write_json(index_path, index)
        return result
    target = space_dir(root, space.id)
    pairs = [pair for pair in plan.get("pairs", []) if isinstance(pair, dict)]  # type: ignore[union-attr]
    paths = {str(item.get("name")): str(item.get("path") or "") for item in _dicts(index, "folders")}
    result.conversations = _adopt_conversations(mdir, target / "conversations.json", space, pairs, paths)
    checkpoint("conversations")
    if plan.get("bring"):
        _adopt_account_data(root, mdir, target, space, result)
    checkpoint("account-data")
    for name in ("model.json", "skills.json"):
        if (mdir / name).is_file() and not (target / name).exists():
            _copy_file(mdir / name, target / name)
    checkpoint("model-skills")
    editor = index.get("editor")
    if isinstance(editor, dict) and editor.get("present") and (mdir / "editor").is_dir():
        if plan.get("editorFull"):
            _merge_tree(mdir / "editor", target / "editor")
            result.editor = "full"
        else:
            settings = mdir / "editor" / "User" / "settings.json"
            if settings.is_file() and not (target / "editor" / "User" / "settings.json").exists():
                _copy_file(settings, target / "editor" / "User" / "settings.json")
            if (mdir / "editor" / "extensions").is_dir():
                _merge_tree(mdir / "editor" / "extensions", target / "editor" / "extensions")
            result.editor = "settings"
    checkpoint("editor")
    moved = _adopt_worktrees(mdir, target, space, index, git)
    result.worktrees = len(moved)
    checkpoint("worktrees")
    taken = {pair_key(str(pair.get("account") or ""), str(pair.get("folder") or "")) for pair in pairs}
    index["pairs"] = [
        pair
        for pair in _dicts(index, "pairs")
        if pair_key(str(pair.get("account") or ""), str(pair.get("folder") or "")) not in taken
    ]
    index["worktrees"] = [item for item in _dicts(index, "worktrees") if str(item.get("digest")) not in moved]
    if plan.get("editorFull") and isinstance(editor, dict):
        editor["adoptedBy"] = space.id
    index["pending"] = None
    _write_json(index_path, index)
    checkpoint("index")
    return result


def _resume_pending(root: Path, checkpoint: Checkpoint, git: GitRun | None = None) -> bool:
    found = _ready(root)
    if found is None:
        return False
    mdir, index = found
    plan = index.get("pending")
    if not isinstance(plan, dict):
        return False
    _execute(root, mdir, index, plan, git, checkpoint)
    return True


def adopt(
    root: Path,
    space: Space,
    *,
    bring: bool = True,
    git: GitRun | None = None,
    checkpoint: Checkpoint = _noop,
) -> Adoption:
    """Traz para o espaço recém-criado o que é dele nos dados antigos. Sem migração, não faz nada.

    `bring` falso: não traz servidores, plugins nem tokens (a opção de Novo espaço).
    """
    with _locked(root):
        _cleanup_discards(root)
        marker = _marker(root)
        if marker is None or marker["state"] == "discarded":
            return Adoption()
        if marker["state"] == "moving":
            _finish_move(root, marker, checkpoint)
        _resume_pending(root, checkpoint, git)
        found = _ready(root)
        if found is None:
            return Adoption()
        mdir, index = found
        checkpoint("start")
        editor = index.get("editor")
        first_editor = isinstance(editor, dict) and bool(editor.get("present")) and not editor.get("adoptedBy")
        plan: dict[str, object] = {
            "space": space.id,
            "bring": bring,
            "editorFull": first_editor,
            "pairs": match_pairs(index, space.account, space.folders),
        }
        index["pending"] = plan
        _write_json(mdir / INDEX, index)
        checkpoint("pending")
        return _execute(root, mdir, index, plan, git, checkpoint)
