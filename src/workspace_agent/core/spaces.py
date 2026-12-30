"""Espaços em disco: `espacos/<id>/espaco.json`, o `.code-workspace`, o lock e `runtime.json`."""

from __future__ import annotations

import fcntl
import json
import os
import secrets
import time
from collections.abc import Callable
from pathlib import Path

from workspace_agent.core.domain import DEFAULT_PROVIDER, Folder, Space, is_retired, provider_from, space_id_for, validate_space

SPACES = "espacos"
SPACE_FILE = "espaco.json"
LOCK_FILE = "espaco.lock"
RUNTIME_FILE = "runtime.json"
CREDENTIAL_PREFIX = "wsi_"

GUIDE_FILE = "guia.json"

IsDir = Callable[[str], bool]


def claude_phone_on(root: Path) -> bool:
    """«Claude pelo celular», ligado na página Celular do Início. Vale para a máquina e vem desligado."""
    try:
        found = json.loads((root / GUIDE_FILE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    return isinstance(found, dict) and found.get("claudeNoCelular") is True


class SpaceBusy(Exception):
    """Outro runtime já segura o lock deste espaço."""


class SpaceMissing(Exception):
    """Não há `espaco.json` com esse id."""


class SpaceRetired(Exception):
    """O espaço é de um provedor descontinuado: o runtime dele não sobe."""


def spaces_root(root: Path) -> Path:
    return root / SPACES


def space_dir(root: Path, space_id: str) -> Path:
    if not space_id or space_id in {".", ".."} or "/" in space_id or "\\" in space_id:
        raise ValueError("id")
    return spaces_root(root) / space_id


def _space_from(data: object, space_id: str) -> Space | None:
    if not isinstance(data, dict):
        return None
    name = data.get("name")
    raw = data.get("folders")
    if not isinstance(name, str) or not name.strip() or not isinstance(raw, list):
        return None
    folders: list[Folder] = []
    for item in raw:
        if isinstance(item, dict) and isinstance(item.get("name"), str) and isinstance(item.get("path"), str):
            folders.append(Folder(item["name"], item["path"]))
    if not folders:
        return None
    account = data.get("account") if isinstance(data.get("account"), str) else ""
    color = data.get("color") if isinstance(data.get("color"), str) else ""
    return Space(space_id, name.strip(), account, tuple(folders), color, provider_from(data.get("provider")))


def read_space(root: Path, space_id: str) -> Space | None:
    try:
        path = space_dir(root, space_id) / SPACE_FILE
    except ValueError:
        return None
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError):
        return None
    return _space_from(data, space_id)


def _created(root: Path, space_id: str) -> float:
    path = space_dir(root, space_id) / SPACE_FILE
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError):
        return 0.0
    value = data.get("created") if isinstance(data, dict) else None
    return float(value) if isinstance(value, (int, float)) else 0.0


def list_spaces(root: Path) -> list[Space]:
    """Os espaços na ordem em que foram criados."""
    folder = spaces_root(root)
    if not folder.is_dir():
        return []
    found: list[tuple[float, str, Space]] = []
    for entry in folder.iterdir():
        if not entry.is_dir():
            continue
        space = read_space(root, entry.name)
        if space is not None:
            found.append((_created(root, entry.name), entry.name, space))
    return [item[2] for item in sorted(found, key=lambda item: (item[0], item[1]))]


def _atomic(path: Path, raw: bytes, mode: int) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, mode)
    try:
        os.write(descriptor, raw)
        os.fsync(descriptor)
    finally:
        os.close(descriptor)
    os.chmod(temporary, mode)
    os.replace(temporary, path)


def write_space(root: Path, space: Space, created: float | None = None, *, workspace: bool = True) -> Path:
    folder = space_dir(root, space.id)
    stamp = created if created is not None else (_created(root, space.id) or time.time())
    payload = {
        "id": space.id,
        "name": space.name,
        "account": space.account,
        "provider": provider_from(space.provider),
        "folders": [{"name": item.name, "path": item.path} for item in space.folders],
        "color": space.color,
        "created": stamp,
    }
    _atomic(folder / SPACE_FILE, (json.dumps(payload, ensure_ascii=False, indent=2) + "\n").encode("utf-8"), 0o644)
    if workspace:
        write_workspace(root, space)
    return folder


def workspace_file(root: Path, space: Space) -> Path:
    stem = space.name.replace("/", "-").replace("\\", "-").strip() or space.id
    return space_dir(root, space.id) / f"{stem}.code-workspace"


def write_workspace(root: Path, space: Space) -> Path:
    """O `.code-workspace` que a janela do espaço abre, com um diretório por raiz."""
    path = workspace_file(root, space)
    for old in space_dir(root, space.id).glob("*.code-workspace"):
        if old != path:
            old.unlink(missing_ok=True)
    payload = {"folders": [{"name": item.name, "path": item.path} for item in space.folders]}
    _atomic(path, (json.dumps(payload, ensure_ascii=False, indent=2) + "\n").encode("utf-8"), 0o644)
    return path


def create_space(
    root: Path,
    name: str,
    account: str,
    folders: tuple[Folder, ...],
    *,
    color: str = "",
    provider: str = DEFAULT_PROVIDER,
    is_dir: IsDir = lambda path: Path(path).is_dir(),
) -> tuple[Space | None, str | None]:
    """Valida no domínio, confere os diretórios no disco e só então grava. O provedor é o da conta e fica fixo."""
    if is_retired(provider):
        return None, "discontinued"
    existing = list_spaces(root)
    error = validate_space(name, account, folders, tuple(item.name for item in existing))
    if error:
        return None, error
    if any(not is_dir(item.path) for item in folders):
        return None, "missing_path"
    taken = tuple(entry.name for entry in spaces_root(root).iterdir()) if spaces_root(root).is_dir() else ()
    space = Space(
        space_id_for(name, taken),
        name.strip(),
        account.strip(),
        tuple(Folder(item.name.strip(), item.path) for item in folders),
        color,
        provider_from(provider),
    )
    write_space(root, space)
    return space, None


def new_credential() -> str:
    return CREDENTIAL_PREFIX + secrets.token_urlsafe(24)


class SpaceLock:
    """`fcntl.flock` exclusivo em `espaco.lock`, segurado enquanto o runtime vive."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self._descriptor: int | None = None

    @property
    def held(self) -> bool:
        return self._descriptor is not None

    def acquire(self) -> bool:
        if self._descriptor is not None:
            return True
        self.path.parent.mkdir(parents=True, exist_ok=True)
        descriptor = os.open(self.path, os.O_RDWR | os.O_CREAT, 0o600)
        try:
            fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            os.close(descriptor)
            return False
        self._descriptor = descriptor
        return True

    def release(self) -> None:
        descriptor = self._descriptor
        if descriptor is None:
            return
        self._descriptor = None
        try:
            fcntl.flock(descriptor, fcntl.LOCK_UN)
        finally:
            os.close(descriptor)


def lock_is_free(path: Path) -> bool:
    probe = SpaceLock(path)
    if not probe.acquire():
        return False
    probe.release()
    return True


def write_runtime(path: Path, pid: int, port: int, credential: str, window: bool | None = None) -> None:
    """`window` falso: o guia subiu o runtime sem janela, só para atender o celular."""
    payload: dict[str, object] = {"pid": pid, "port": port, "url": f"http://127.0.0.1:{port}/", "credential": credential}
    if window is not None:
        payload["window"] = window
    _atomic(path, (json.dumps(payload, ensure_ascii=False) + "\n").encode("utf-8"), 0o600)


def read_runtime(path: Path) -> dict[str, object] | None:
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError):
        return None
    return data if isinstance(data, dict) else None


def remove_runtime(path: Path) -> None:
    path.unlink(missing_ok=True)
