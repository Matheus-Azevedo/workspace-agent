"""Diretório desta cópia. Contas, perfil do navegador e a gravação ao fechar."""

from __future__ import annotations

import json
import os
import shutil
from pathlib import Path

from workspace_agent.editor_shell import contract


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


def secrets_in(path: Path) -> tuple[str, ...]:
    doc = read_accounts(path)
    accounts = doc.get("accounts")
    if not isinstance(accounts, list):
        return ()
    found: list[str] = []
    for item in accounts:
        if not isinstance(item, dict):
            continue
        key = item.get("key")
        if isinstance(key, str) and key:
            found.append(key)
    return tuple(found)


def _write(path: Path, payload: dict[str, object], private: bool) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    raw = (json.dumps(payload, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    temporary = path.with_suffix(".json.tmp")
    if private:
        descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        try:
            os.write(descriptor, raw)
        finally:
            os.close(descriptor)
        os.chmod(temporary, 0o600)
        temporary.replace(path)
        os.chmod(path, 0o600)
        return
    temporary.write_bytes(raw)
    temporary.replace(path)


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
    payload: dict[str, object] = {
        "name": current.get("name") if current else "",
        "email": current.get("email") if current else None,
        "active": active,
        "accounts": accounts,
    }
    key = current.get("key") if current else None
    if isinstance(key, str) and key:
        payload["key"] = key
    private = any(isinstance(item.get("key"), str) and item.get("key") for item in accounts)
    _write(path, payload, private)
    for item in accounts:
        account_id = item.get("id")
        if isinstance(account_id, str) and account_id:
            ensure_profile(path.parent, account_id)


def put_account(
    path: Path,
    account_id: str,
    name: str,
    email: str | None,
    key: str,
    *,
    active: bool = True,
) -> None:
    doc = read_accounts(path)
    accounts = doc.get("accounts")
    kept = [item for item in accounts if isinstance(item, dict) and item.get("id") != account_id] if isinstance(accounts, list) else []
    kept.append({"id": account_id, "name": name, "email": email, "key": key})
    next_active: str | None = account_id if active else None
    if not active:
        current = doc.get("active")
        next_active = current if isinstance(current, str) else None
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
    doc = read_accounts(path)
    accounts = doc.get("accounts")
    kept = [item for item in accounts if isinstance(item, dict) and item.get("id") != account_id] if isinstance(accounts, list) else []
    active = doc.get("active")
    if not isinstance(active, str) or active == account_id or active not in {item.get("id") for item in kept}:
        first = kept[0].get("id") if kept else None
        active = first if isinstance(first, str) else None
    write_accounts(path, kept, active)


def _filter_file(path: Path, field: str, account_id: str, private: bool) -> None:
    if not path.is_file():
        return
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError):
        return
    if not isinstance(data, dict):
        return
    raw = data.get(field)
    if not isinstance(raw, list):
        return
    data[field] = [item for item in raw if not (isinstance(item, dict) and item.get("account") == account_id)]
    if field == "servers":
        private = _mcp_private(data)
    _write(path, data, private)


def erase(root: Path, account_id: str) -> None:
    sign_out(root, account_id)
    remove_profile(root, account_id)
    _filter_file(root / "conversations.json", "conversations", account_id, False)
    _filter_file(root / "mcp.json", "servers", account_id, False)
    _filter_file(root / "repositorios.json", "tokens", account_id, True)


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
    raw = document.get("servers")
    if not isinstance(raw, list):
        return False
    for item in raw:
        if isinstance(item, dict):
            secret = item.get("secret")
            if isinstance(secret, str) and secret:
                return True
    return False


def adopted_key_path(root: Path | None = None) -> Path:
    base = root if root is not None else data_home()
    modern = base / "accounts.json"
    legacy = base / "platform-key.json"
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


def ensure_editor_dir(editor: Path) -> None:
    user = editor / "User"
    user.mkdir(parents=True, exist_ok=True)
    settings = user / "settings.json"
    if settings.is_file():
        return
    colors = contract().get("colors")
    if not isinstance(colors, dict):
        colors = {}
    payload = {
        "workbench.colorTheme": "Default Dark+",
        "window.commandCenter": True,
        "workbench.colorCustomizations": {
            "editor.background": colors.get("editor"),
            "editor.foreground": colors.get("code"),
            "sideBar.background": colors.get("tree"),
            "list.activeSelectionBackground": colors.get("selection"),
            "titleBar.activeBackground": colors.get("title"),
            "statusBar.background": colors.get("status"),
            "statusBar.foreground": "#FFFFFF",
            "activityBar.background": colors.get("rail"),
            "activityBar.foreground": colors.get("mark"),
            "activityBar.activeBorder": colors.get("mark"),
        },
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


def _write_conversations(root: Path, runs: object | None, account_id: str | None, redactions: tuple[str, ...]) -> None:
    path = root / "conversations.json"
    listed = ()
    if runs is not None:
        board = getattr(runs, "board", None)
        if board is not None:
            listed = board.listed()
    if not listed:
        _ensure(path, {"conversations": []}, False)
        return
    conversations = []
    for item in listed:
        thread = []
        for line in item.lines:
            thread.append(
                {
                    "kind": line.kind,
                    "text": _redact(line.text, redactions),
                    "name": line.name,
                    "state": line.state,
                }
            )
        conversations.append(
            {
                "agentId": item.agent_id,
                "folder": item.folder,
                "account": account_id or "",
                "thread": thread,
            }
        )
    _write(path, {"conversations": conversations}, False)


def persist_copy(
    root: Path,
    runs: object | None = None,
    redactions: tuple[str, ...] = (),
    account_id: str | None = None,
) -> None:
    root.mkdir(parents=True, exist_ok=True)
    ensure_editor_dir(root / "editor")
    _ensure(root / "repositorios.json", {"tokens": []}, True)
    _ensure(root / "mcp.json", {"servers": []}, False)
    _ensure(root / "skills.json", {"enabled": []}, False)
    _ensure(root / "model.json", {"id": "auto"}, False)
    _write_conversations(root, runs, account_id, redactions)
    source = key_file(root)
    if source.is_file():
        doc = read_accounts(source)
        accounts = doc.get("accounts")
        if isinstance(accounts, list):
            for item in accounts:
                if isinstance(item, dict) and isinstance(item.get("id"), str):
                    ensure_profile(root, item["id"])
