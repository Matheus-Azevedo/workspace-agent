"""Abas de Configurações do editor. O domínio não abre socket."""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path

from workspace_agent.copy_store import (
    ensure_profile,
    erase,
    key_file,
    put_account,
    read_accounts,
    relogin,
    sign_out,
    write_accounts,
    _write,
)
from workspace_agent.editor_shell import files_of
from workspace_agent.folders import Folders, save_catalog
from workspace_agent.gallery import icon_theme_paints
from workspace_agent.phone import Phone
from workspace_agent.shortcut import install_shortcut
from workspace_agent.tunnel import Tunnel

TABS = (
    "Conta",
    "Pastas",
    "Repositórios",
    "MCP e plugins",
    "Skills",
    "Temas",
    "App",
    "Área de trabalho",
)
DASHBOARD = "https://cursor.com/dashboard"
THEME_MARK = "#007FD4"
UNREAD = "Não leu o consumo."
EMPTY_SKILLS = "Nenhuma skill na sua pasta."
DESKTOP_COPY = (
    "Grava um lançador que abre esta cópia. Uma alteração no código vale no próximo clique."
)
FILE_ICONS = (
    "None",
    "Minimal (Cursor)",
    "Seti (Cursor)",
    "Material Icon Theme",
    "VSCode Icons",
)
THEMES = (("darkplus", "Dark+"), ("cdark", "Cursor Dark"), ("clight", "Cursor Light"))
_THEME_NAME = {"darkplus": "Default Dark+", "cdark": "Cursor Dark", "clight": "Cursor Light"}
_ICON_ID = {
    "None": "",
    "Minimal (Cursor)": "vs-minimal",
    "Seti (Cursor)": "vs-seti",
    "Material Icon Theme": "material-icon-theme",
    "VSCode Icons": "vscode-icons",
}
_HOSTS = (("github", "GitHub"), ("gitlab", "GitLab"))
Usage = Callable[[str], dict[str, object] | None]
Lister = Callable[[str], tuple[str, ...]]
Trees = Callable[[str], tuple[str, ...]]


def composer_allowed(period: dict[str, object] | None) -> bool:
    if not isinstance(period, dict) or period.get("limited") is not True:
        return False
    other = period.get("other")
    return isinstance(other, int) and other >= 100


def machine_skill_roots() -> tuple[Path, Path, Path]:
    home = Path.home()
    return (
        home / ".cursor" / "skills-cursor",
        home / ".cursor" / "plugins" / "cache",
        home / ".agents" / "skills",
    )


def _skill_summary(text: str) -> str:
    if text.startswith("---"):
        end = text.find("\n---", 3)
        head = text[3:end] if end != -1 else ""
        for line in head.splitlines():
            if line.startswith("description:"):
                value = line.split(":", 1)[1].strip().strip("\"'")
                sentence = value.split(".")[0].strip()
                return sentence or value
    for line in text.splitlines():
        cleaned = line.strip()
        if cleaned and not cleaned.startswith("#") and not cleaned.startswith("---"):
            return cleaned
    return ""


def discover_skills(
    editor: Path | None,
    plugins: Path | None,
    agent: Path | None,
) -> tuple[dict[str, str], ...]:
    found: list[dict[str, str]] = []
    found.extend(_skills_under(editor, "editor"))
    found.extend(_plugin_skills(plugins))
    found.extend(_skills_under(agent, "agent"))
    return tuple(found)


def _skills_under(folder: Path | None, group: str) -> list[dict[str, str]]:
    if folder is None or not folder.is_dir():
        return []
    rows: list[dict[str, str]] = []
    for skill in sorted(folder.rglob("SKILL.md")):
        if "v1" in skill.parts:
            continue
        rows.append(_skill_row(skill, group))
    return rows


def _plugin_skills(folder: Path | None) -> list[dict[str, str]]:
    if folder is None or not folder.is_dir():
        return []
    rows: list[dict[str, str]] = []
    for skill in sorted(folder.rglob("SKILL.md")):
        if "v1" in skill.parts or "skills" not in skill.parts:
            continue
        index = skill.parts.index("skills")
        group = skill.parts[index - 2] if index >= 2 else "plugin"
        rows.append(_skill_row(skill, group))
    return rows


def _skill_row(skill: Path, group: str) -> dict[str, str]:
    try:
        text = skill.read_text(encoding="utf-8")[:4000]
    except (OSError, UnicodeError):
        text = ""
    return {
        "group": group,
        "name": skill.parent.name,
        "summary": _skill_summary(text),
        "path": str(skill),
    }


def paint_icons(names: tuple[str, ...], file_icon: str) -> tuple[dict[str, object], ...]:
    show = file_icon != "None"
    painted: list[dict[str, object]] = []
    for name in names:
        folder = "." not in name
        icon = show and (folder or name.endswith(".ts"))
        painted.append({"name": name, "icon": icon})
    return tuple(painted)


def _initial(name: str) -> str:
    cleaned = name.strip()
    return cleaned[:1].upper() if cleaned else "?"


def _read_json(path: Path) -> dict[str, object]:
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError):
        return {}
    return data if isinstance(data, dict) else {}


def _mode(path: Path) -> int | None:
    if not path.is_file():
        return None
    return path.stat().st_mode & 0o777


class EditorSettings:
    def __init__(
        self,
        root: Path,
        *,
        usage: Usage | None = None,
        files: Lister | None = None,
        worktrees: Trees | None = None,
        installed: tuple[dict[str, str], ...] = (),
        skill_roots: tuple[Path | None, Path | None, Path | None] | None = None,
    ) -> None:
        self.root = root
        self.usage = usage
        self.files = files if files is not None else _list_dir
        self.worktrees = worktrees if worktrees is not None else (lambda _name: ())
        if skill_roots is not None and not installed:
            installed = discover_skills(*skill_roots)
        self.installed = installed
        self.extensions_dir = self.root / "editor" / "extensions"
        self.detail_id: str | None = None
        self.last_profile: Path | None = None

    def document(
        self,
        folders: Folders,
        phone: Phone,
        address: str | None,
        tunnel: Tunnel,
    ) -> dict[str, object]:
        accounts = self._public_accounts()
        chosen = folders.catalog.chosen
        chosen_folder = next((item for item in folders.list() if item.name == chosen), None)
        tree = {item.name: self.files(item.path) for item in folders.list()}
        woods = {item.name: self.worktrees(item.name) for item in folders.list()}
        theme = self._theme()
        preview = files_of(chosen or "", tree)
        return {
            "tabs": list(TABS),
            "accounts": accounts,
            "detail": self._detail(accounts),
            "folderActions": {"pick": "Escolher pasta", "remove": "Retirar"},
            "folders": [
                {"name": item.name, "path": item.path, "chosen": item.name == chosen}
                for item in folders.list()
            ],
            "files": list(preview),
            "worktrees": list(woods.get(chosen or "", ())),
            "title": chosen or "",
            "repositories": self._repositories(),
            "mcp": self._mcp_public(),
            "plugins": self._plugins_public(),
            "skills": self._skills_public(),
            "themes": theme,
            "icons": list(paint_icons(preview, str(theme["fileIcon"]))),
            "app": {
                "address": address or "",
                "secret": phone.ensure(),
                "tunnel": "off" if tunnel.view().address is None else "on",
                "keyVisible": False,
            },
            "desktop": {"text": DESKTOP_COPY, "button": "Criar atalho"},
            "profile": self._profile_label(),
        }

    def apply(
        self,
        action: dict[str, object],
        *,
        folders: Folders,
        phone: Phone,
        tunnel: Tunnel,
        pick: Callable[[], str | None],
        desktop: Path,
        script: Path,
        home_port: int | None = None,
    ) -> str | None:
        kind = action.get("action")
        if kind == "activate":
            return self._activate(str(action.get("id") or ""))
        if kind == "detail":
            self.detail_id = str(action.get("id") or "") or None
            return None
        if kind == "back":
            self.detail_id = None
            return None
        if kind == "addAccount":
            return self._add(action)
        if kind == "signOut":
            sign_out(self.root, str(action.get("id") or ""))
            self.detail_id = None
            return None
        if kind == "erase":
            erase(self.root, str(action.get("id") or ""))
            self.detail_id = None
            return None
        if kind == "relogin":
            account_id = str(action.get("id") or "")
            self.last_profile = relogin(self.root, account_id)
            return None
        if kind == "selectFolder":
            return self._select_folder(folders, str(action.get("name") or ""))
        if kind == "removeFolder":
            return folders.remove(str(action.get("name") or ""))
        if kind == "pickFolder":
            return self._pick_folder(folders, pick)
        if kind == "connect":
            return self._connect(str(action.get("host") or ""), str(action.get("token") or ""))
        if kind == "disconnect":
            return self._disconnect(str(action.get("host") or ""))
        if kind == "addServer":
            return self._add_server(action)
        if kind == "toggleServer":
            return self._toggle_server(str(action.get("name") or ""))
        if kind == "enterServer":
            return self._enter()
        if kind == "addPlugin":
            return self._add_plugin(action)
        if kind == "togglePlugin":
            return self._toggle_plugin(str(action.get("name") or ""))
        if kind == "toggleSkill":
            return self._toggle_skill(str(action.get("name") or ""))
        if kind == "addSkill":
            return self._add_skill(str(action.get("name") or ""))
        if kind == "theme":
            return self._set_theme(str(action.get("id") or ""))
        if kind == "fileIcon":
            return self._set_file_icon(str(action.get("name") or ""))
        if kind == "productIcon":
            return self._set_product_icon(str(action.get("name") or ""))
        if kind == "replaceSecret":
            phone.replace()
            return None
        if kind == "shortcut":
            return install_shortcut(desktop, script)
        if kind == "tunnelOn":
            tunnel.connect(home_port)
            return None
        if kind == "tunnelCheck":
            tunnel.check()
            return None
        return "unknown"

    def _public_accounts(self) -> list[dict[str, object]]:
        doc = read_accounts(self._accounts_path())
        raw = doc.get("accounts")
        active = doc.get("active")
        rows: list[dict[str, object]] = []
        if not isinstance(raw, list):
            return rows
        for item in raw:
            if not isinstance(item, dict) or not isinstance(item.get("id"), str):
                continue
            name = item.get("name") if isinstance(item.get("name"), str) else ""
            email = item.get("email") if isinstance(item.get("email"), str) else ""
            label = item.get("label") if isinstance(item.get("label"), str) else ""
            rows.append(
                {
                    "id": item["id"],
                    "name": name,
                    "email": email,
                    "label": label,
                    "initial": _initial(name),
                    "active": item["id"] == active,
                    "plan": item.get("plan") if isinstance(item.get("plan"), str) else "",
                }
            )
        return rows

    def _detail(self, accounts: list[dict[str, object]]) -> dict[str, object] | None:
        if self.detail_id is None:
            return None
        account = next((item for item in accounts if item["id"] == self.detail_id), None)
        if account is None:
            return None
        period = self.usage(str(account["id"])) if self.usage is not None else None
        unread = not isinstance(period, dict)
        usage: dict[str, object] = {"unread": unread, "text": UNREAD if unread else ""}
        if isinstance(period, dict):
            usage = {
                "unread": False,
                "text": "",
                "auto": period.get("auto"),
                "other": period.get("other"),
                "onDemand": period.get("onDemand"),
                "renews": period.get("renews") if isinstance(period.get("renews"), str) else "",
            }
        return {
            "id": account["id"],
            "initial": account["initial"],
            "name": account["name"],
            "email": account["email"],
            "plan": account["plan"],
            "usage": usage,
            "link": {
                "text": "Abrir a conta no Cursor",
                "href": DASHBOARD,
                "external": True,
                "filled": False,
            },
            "back": {"text": "Contas", "arrow": True, "filled": False},
            "keyVisible": False,
            "composer": composer_allowed(period if isinstance(period, dict) else None),
        }

    def _activate(self, account_id: str) -> str | None:
        path = self._accounts_path()
        doc = read_accounts(path)
        raw = doc.get("accounts")
        accounts = [item for item in raw if isinstance(item, dict)] if isinstance(raw, list) else []
        if account_id not in {item.get("id") for item in accounts}:
            return "missing"
        write_accounts(path, accounts, account_id)
        return None

    def _add(self, action: dict[str, object]) -> str | None:
        account_id = str(action.get("id") or "")
        name = str(action.get("name") or "")
        email = action.get("email")
        key = str(action.get("key") or "")
        if not account_id or not name or not key:
            return "empty"
        put_account(
            self._accounts_path(),
            account_id,
            name,
            email if isinstance(email, str) else None,
            key,
            active=True,
        )
        return None

    def _select_folder(self, folders: Folders, name: str) -> str | None:
        error = folders.catalog.select(name)
        if error:
            return error
        save_catalog(folders.path, folders.catalog)
        return None

    def _pick_folder(self, folders: Folders, pick: Callable[[], str | None]) -> str | None:
        chosen = folders.choose(pick)
        if not chosen:
            return None
        name = Path(chosen).name
        error = folders.register(name, chosen)
        if error:
            return error
        return self._select_folder(folders, name)

    def _active_id(self) -> str | None:
        doc = read_accounts(self._accounts_path())
        active = doc.get("active")
        return active if isinstance(active, str) else None

    def _repositories(self) -> list[dict[str, object]]:
        active = self._active_id()
        raw = _read_json(self.root / "repositorios.json").get("tokens")
        tokens = raw if isinstance(raw, list) else []
        rows: list[dict[str, object]] = []
        for host, label in _HOSTS:
            connected = any(
                isinstance(item, dict)
                and item.get("account") == active
                and item.get("host") == host
                and isinstance(item.get("token"), str)
                and item.get("token")
                for item in tokens
            )
            rows.append(
                {
                    "host": host,
                    "label": label,
                    "connected": connected,
                    "action": "Desconectar" if connected else "Conectar",
                    "keyVisible": False,
                }
            )
        return rows

    def _tokens(self) -> list[dict[str, object]]:
        raw = _read_json(self.root / "repositorios.json").get("tokens")
        return [item for item in raw if isinstance(item, dict)] if isinstance(raw, list) else []

    def _connect(self, host: str, token: str) -> str | None:
        if host not in {item[0] for item in _HOSTS} or not token:
            return "empty"
        active = self._active_id()
        if not active:
            return "missing"
        kept = [
            item
            for item in self._tokens()
            if not (item.get("account") == active and item.get("host") == host)
        ]
        kept.append({"account": active, "host": host, "token": token})
        _write(self.root / "repositorios.json", {"tokens": kept}, True)
        self.last_profile = ensure_profile(self.root, active)
        return None

    def _disconnect(self, host: str) -> str | None:
        active = self._active_id()
        kept = [
            item
            for item in self._tokens()
            if not (item.get("account") == active and item.get("host") == host)
        ]
        _write(self.root / "repositorios.json", {"tokens": kept}, True)
        return None

    def _servers(self) -> list[dict[str, object]]:
        raw = _read_json(self.root / "mcp.json").get("servers")
        return [item for item in raw if isinstance(item, dict)] if isinstance(raw, list) else []

    def _plugins(self) -> list[dict[str, object]]:
        raw = _read_json(self.root / "mcp.json").get("plugins")
        return [item for item in raw if isinstance(item, dict)] if isinstance(raw, list) else []

    def _store_mcp(self, servers: list[dict[str, object]], plugins: list[dict[str, object]]) -> None:
        private = any(isinstance(item.get("secret"), str) and item.get("secret") for item in servers)
        _write(self.root / "mcp.json", {"servers": servers, "plugins": plugins}, private)

    def _mcp_public(self) -> list[dict[str, object]]:
        active = self._active_id()
        rows: list[dict[str, object]] = []
        for item in self._servers():
            if item.get("account") != active:
                continue
            rows.append(
                {
                    "name": item.get("name"),
                    "scope": item.get("scope"),
                    "state": item.get("state"),
                    "tools": item.get("tools") if isinstance(item.get("tools"), int) else 0,
                    "enabled": item.get("enabled") is True,
                }
            )
        return rows

    def _plugins_public(self) -> list[dict[str, object]]:
        return [
            {
                "name": item.get("name"),
                "origin": item.get("origin"),
                "enabled": item.get("enabled") is True,
            }
            for item in self._plugins()
        ]

    def _add_server(self, action: dict[str, object]) -> str | None:
        name = str(action.get("name") or "").strip()
        form = str(action.get("form") or "")
        if not name or form not in {"computer", "address"}:
            return "empty"
        active = self._active_id()
        if not active:
            return "missing"
        servers = self._servers()
        if any(item.get("account") == active and item.get("name") == name for item in servers):
            return "duplicate"
        scope = "computer" if form == "computer" else "address"
        servers.append(
            {
                "account": active,
                "name": name,
                "scope": scope,
                "state": "next",
                "enabled": False,
                "tools": 0,
                "secret": str(action.get("secret") or ""),
            }
        )
        self._store_mcp(servers, self._plugins())
        return None

    def _toggle_server(self, name: str) -> str | None:
        active = self._active_id()
        servers = self._servers()
        for item in servers:
            if item.get("account") == active and item.get("name") == name:
                item["enabled"] = item.get("enabled") is not True
                if item["enabled"] and item.get("state") == "next":
                    item["state"] = "connected"
                self._store_mcp(servers, self._plugins())
                return None
        return "missing"

    def _enter(self) -> str | None:
        active = self._active_id()
        if not active:
            return "missing"
        self.last_profile = ensure_profile(self.root, active)
        return None

    def _add_plugin(self, action: dict[str, object]) -> str | None:
        name = str(action.get("name") or "").strip()
        origin = str(action.get("origin") or "")
        if not name or origin not in {"marketplace", "repository", "machine"}:
            return "empty"
        plugins = self._plugins()
        plugins.append({"name": name, "origin": origin, "enabled": True})
        self._store_mcp(self._servers(), plugins)
        return None

    def _toggle_plugin(self, name: str) -> str | None:
        plugins = self._plugins()
        for item in plugins:
            if item.get("name") == name:
                item["enabled"] = item.get("enabled") is not True
                self._store_mcp(self._servers(), plugins)
                return None
        return "missing"

    def _skills_doc(self) -> dict[str, object]:
        return _read_json(self.root / "skills.json")

    def _enabled(self) -> set[str]:
        raw = self._skills_doc().get("enabled")
        if not isinstance(raw, list):
            return set()
        return {item for item in raw if isinstance(item, str)}

    def _personal(self) -> list[dict[str, str]]:
        raw = self._skills_doc().get("personal")
        rows: list[dict[str, str]] = []
        if isinstance(raw, list):
            for item in raw:
                if isinstance(item, dict) and isinstance(item.get("name"), str):
                    summary = item.get("summary") if isinstance(item.get("summary"), str) else ""
                    rows.append({"name": item["name"], "summary": summary})
        return rows

    def _write_skills(self, enabled: set[str], personal: list[dict[str, str]]) -> None:
        _write(
            self.root / "skills.json",
            {"enabled": sorted(enabled), "personal": personal},
            False,
        )

    def _skills_public(self) -> dict[str, object]:
        enabled = self._enabled()
        buckets: dict[str, list[dict[str, object]]] = {}
        for item in self.installed:
            group = item.get("group") or "editor"
            name = item.get("name") or ""
            buckets.setdefault(group, []).append(
                {
                    "name": name,
                    "summary": item.get("summary") or "",
                    "enabled": name in enabled,
                    "path": item.get("path") or "",
                }
            )
        personal = [
            {
                "name": item["name"],
                "summary": item["summary"],
                "enabled": item["name"] in enabled,
                "path": "",
            }
            for item in self._personal()
        ]
        buckets["personal"] = personal
        plugin_ids = [
            key for key in buckets if key not in {"editor", "agent", "personal"}
        ]
        ordered = ["editor", *sorted(plugin_ids), "agent", "personal"]
        return {
            "groups": [{"id": key, "items": buckets.get(key, [])} for key in ordered],
            "personalEmpty": not personal,
            "emptyText": EMPTY_SKILLS,
            "add": "Adicionar skill",
        }

    def _toggle_skill(self, name: str) -> str | None:
        enabled = self._enabled()
        if name in enabled:
            enabled.remove(name)
        else:
            enabled.add(name)
        self._write_skills(enabled, self._personal())
        return None

    def _add_skill(self, name: str) -> str | None:
        cleaned = name.strip()
        if not cleaned:
            return "empty"
        personal = self._personal()
        personal.append({"name": cleaned, "summary": ""})
        enabled = self._enabled()
        enabled.add(cleaned)
        self._write_skills(enabled, personal)
        return None

    def _settings_path(self) -> Path:
        return self.root / "editor" / "User" / "settings.json"

    def _theme(self) -> dict[str, object]:
        data = _read_json(self._settings_path())
        stored = data.get("workbench.colorTheme")
        current = "darkplus"
        for key, label in _THEME_NAME.items():
            if stored == label:
                current = key
        icon_stored = data.get("workbench.iconTheme")
        file_icon = "Material Icon Theme"
        for label, value in _ICON_ID.items():
            if icon_stored == value:
                file_icon = label
        product = data.get("workbench.productIconTheme")
        product_icon = "Default" if product in {None, "", "Default"} else str(product)
        return {
            "current": current,
            "label": dict(THEMES)[current],
            "mark": THEME_MARK,
            "options": [{"id": key, "label": label} for key, label in THEMES],
            "fileIcon": file_icon,
            "fileIconId": _ICON_ID[file_icon],
            "fileIconPaints": icon_theme_paints(file_icon, self.extensions_dir),
            "colorTheme": _THEME_NAME[current],
            "fileIcons": list(FILE_ICONS),
            "productIcon": "Default" if product_icon == "Default" else product_icon,
            "productIcons": ["Default"],
        }

    def _merge_theme(self, **values: object) -> None:
        path = self._settings_path()
        data = _read_json(path)
        data.update(values)
        _write(path, data, False)

    def _set_theme(self, theme_id: str) -> str | None:
        label = _THEME_NAME.get(theme_id)
        if label is None:
            return "missing"
        self._merge_theme(**{"workbench.colorTheme": label})
        return None

    def _set_file_icon(self, name: str) -> str | None:
        if name not in _ICON_ID:
            return "missing"
        self._merge_theme(**{"workbench.iconTheme": _ICON_ID[name]})
        return None

    def _set_product_icon(self, name: str) -> str | None:
        if name != "Default":
            return "missing"
        self._merge_theme(**{"workbench.productIconTheme": "Default"})
        return None

    def _accounts_path(self) -> Path:
        return key_file(self.root)

    def _profile_label(self) -> str | None:
        active = self._active_id()
        if not active:
            return None
        return f"browser/{active}"

    def secret_modes(self) -> dict[str, int | None]:
        return {
            "accounts": _mode(self._accounts_path()),
            "phone": _mode(self.root / "phone-secret.json"),
            "repositories": _mode(self.root / "repositorios.json"),
            "mcp": _mode(self.root / "mcp.json"),
        }


def _list_dir(path: str) -> tuple[str, ...]:
    folder = Path(path)
    if not folder.is_dir():
        return ()
    try:
        names = [item.name for item in folder.iterdir() if not item.name.startswith(".")]
    except OSError:
        return ()
    return tuple(sorted(names))
