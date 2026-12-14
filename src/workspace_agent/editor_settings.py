"""Abas de Configurações do editor. O domínio não abre socket."""

from __future__ import annotations

import json
import subprocess
import threading
from collections.abc import Callable
from pathlib import Path

from workspace_agent import mcp_servers, plugins, repos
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
from workspace_agent.installer import ADMIN, ASK, STEPS, Installer
from workspace_agent.tunnel import Tunnel
from workspace_agent.worktrees import Worktrees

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
    "Verifica e instala o que este computador precisa para abrir o workspace-agent, "
    "e cria o atalho na área de trabalho e no menu de aplicações. Só faz o que falta."
)
INSTALL = "Instalar"
CLOUDFLARED_ASK = "Instalar o cloudflared?"
CLOUDFLARED_COPY = (
    "Baixa o binário oficial do cloudflared para ~/.local/bin. Ele não corre nesta instalação; "
    "só quando ligar o túnel."
)
FILE_ICONS = (
    "None",
    "Minimal (Cursor)",
    "Seti (Cursor)",
    "Material Icon Theme",
    "VSCode Icons",
)
THEMES = (("darkplus", "Dark+"), ("cdark", "Cursor Dark"), ("clight", "Cursor Light"))
_THEME_NAME = {"darkplus": "Dark+", "cdark": "Cursor Dark", "clight": "Cursor Light"}
_ICON_ID = {
    "None": "",
    "Minimal (Cursor)": "vs-minimal",
    "Seti (Cursor)": "vs-seti",
    "Material Icon Theme": "material-icon-theme",
    "VSCode Icons": "vscode-icons",
}
_HOSTS = repos.HOSTS
NO_BROWSER = "Nenhum navegador Chromium foi encontrado para entrar."
LOGIN_FAILED = "O login do servidor não começou."
REPO_LOGIN_FAILED = "O login no GitHub ou GitLab não começou."
NEED_COMMAND = "Informe o comando do servidor."
NEED_URL = "Informe o endereço do servidor."
DUPLICATE = "Já existe um servidor com esse nome nesta conta."
PLUGIN_FAILED = "O plugin não foi instalado."
NO_MANIFEST = "Essa pasta não tem .cursor-plugin/plugin.json."
MARKET_UNREAD = "Não leu o marketplace."
SKILL_LIMIT = 60000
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
        lines = head.splitlines()
        for index, line in enumerate(lines):
            if line.startswith("description:"):
                value = line.split(":", 1)[1].strip()
                if value[:1] in {">", "|"}:
                    block: list[str] = []
                    for follow in lines[index + 1 :]:
                        if follow.strip() and not follow[:1].isspace():
                            break
                        block.append(follow.strip())
                    value = " ".join(part for part in block if part)
                value = value.strip("\"'")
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
        trees: Worktrees | None = None,
    ) -> None:
        self.root = root
        self.usage = usage
        self.files = files if files is not None else _list_dir
        self.worktrees = worktrees if worktrees is not None else (lambda _name: ())
        self.trees = trees if trees is not None else Worktrees(root)
        if skill_roots is not None and not installed:
            installed = discover_skills(*skill_roots)
        self.installed = installed
        self.extensions_dir = self.root / "editor" / "extensions"
        self.detail_id: str | None = None
        self.last_profile: Path | None = None
        self.whoami: Callable[[str, str], str] | None = None
        self.list_repos: Callable[[str, str], list[dict[str, object]]] | None = None
        self.probe: Callable[[dict[str, object]], tuple[str, int]] | None = None
        self.probe_http: Callable[[str, dict[str, str]], tuple[str, int, str]] | None = None
        self.logins: mcp_servers.Logins | None = None
        self.repo_logins: repos.DeviceLogins | None = None
        self.open_url: Callable[[Path, str, str], bool] | None = None
        self.redirect = ""
        self.fetch_index: Callable[[], object] | None = None
        self.git_run: Callable[..., object] = subprocess.run
        self.background: Callable[[Callable[[], None]], None] = lambda work: threading.Thread(
            target=work, daemon=True
        ).start()
        self.note: Callable[[str, str, bool], None] = lambda _text, _part, _error: None
        self.repo_notice = ""
        self.mcp_notice = ""
        self.plugin_notice = ""
        self.toast: dict[str, object] | None = None
        self.opened_repos: dict[str, dict[str, object]] = {}
        self.entering_repo = ""
        self.market_query = ""
        self.market_hits: list[dict[str, str]] = []
        self._catalog: list[dict[str, str]] | None = None
        self._mcp_lock = threading.RLock()
        self._starting = 0
        self.installer: Installer | None = None
        self.cloudflared = ""

    def document(
        self,
        folders: Folders,
        phone: Phone,
        address: str | None,
        tunnel: Tunnel,
    ) -> dict[str, object]:
        accounts = self._public_accounts()
        chosen = folders.catalog.chosen
        tree = {item.name: self.files(item.path) for item in folders.list()}
        woods = {item.name: self.worktrees(item.name) for item in folders.list()}
        theme = self._theme()
        preview = files_of(chosen or "", tree)
        toast = self.toast
        self.toast = None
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
            "repoNotice": self.repo_notice,
            "mcp": self._mcp_public(),
            "mcpNotice": self.mcp_notice,
            "plugins": self._plugins_public(),
            "pluginNotice": self.plugin_notice,
            "market": {"query": self.market_query, "hits": list(self.market_hits)},
            "pending": self._pending(),
            "toast": toast,
            "skills": self._skills_public(),
            "themes": theme,
            "icons": list(paint_icons(preview, str(theme["fileIcon"]))),
            "app": {
                "address": address or "",
                "secret": phone.ensure(),
                "tunnel": "off" if tunnel.view().address is None else "on",
                "tunnelAddress": tunnel.view().address or "",
                "tunnelDown": tunnel.view().down,
                "cloudflared": self._cloudflared_state(tunnel),
                "cloudflaredAsk": CLOUDFLARED_ASK,
                "cloudflaredText": CLOUDFLARED_COPY,
                "keyVisible": False,
            },
            "desktop": self._desktop(),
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
        if kind == "editAccount":
            return self._edit(action)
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
        if kind == "enterRepo":
            return self._enter_repo(str(action.get("host") or ""))
        if kind == "saveRepoClient":
            return self._save_repo_client(str(action.get("host") or ""), str(action.get("clientId") or ""))
        if kind == "disconnect":
            return self._disconnect(str(action.get("id") or ""), str(action.get("host") or ""))
        if kind == "repos":
            return self._toggle_repos(str(action.get("id") or ""))
        if kind == "addServer":
            return self._add_server(action)
        if kind == "toggleServer":
            return self._toggle_server(str(action.get("name") or ""))
        if kind == "removeServer":
            return self._remove_server(str(action.get("name") or ""))
        if kind == "enterServer":
            return self._enter(str(action.get("name") or ""))
        if kind == "searchMarket":
            return self._search_market(str(action.get("text") or ""))
        if kind == "addPlugin":
            return self._add_plugin(action, pick)
        if kind == "togglePlugin":
            return self._toggle_plugin(str(action.get("name") or ""))
        if kind == "removePlugin":
            return self._remove_plugin(str(action.get("name") or ""))
        if kind == "toggleSkill":
            return self._toggle_skill(str(action.get("name") or ""))
        if kind == "addSkill":
            return self._add_skill(str(action.get("name") or ""))
        if kind == "replaceKey":
            return self._set_key(str(action.get("id") or ""), str(action.get("key") or ""))
        if kind == "clearKey":
            return self._set_key(str(action.get("id") or ""), "")
        if kind == "theme":
            return self._set_theme(str(action.get("id") or ""))
        if kind == "fileIcon":
            return self._set_file_icon(str(action.get("name") or ""))
        if kind == "productIcon":
            return self._set_product_icon(str(action.get("name") or ""))
        if kind == "replaceSecret":
            phone.replace()
            self.note("Segredo novo gerado. O anterior deixou de valer. O valor não entra neste log.", "Cabo e Wi-Fi", False)
            return None
        if kind == "install":
            return self._install()
        if kind == "tunnelOn":
            tunnel.connect(home_port)
            if tunnel.view().address:
                self.note("Túnel ligado. O endereço público não entra neste log.", "Túnel", False)
            else:
                self._announce("O túnel não ligou. O endereço de fora deixou de valer.", "Túnel", True)
            return None
        if kind == "tunnelOff":
            return self._tunnel_off(tunnel)
        if kind == "tunnelCheck":
            self.cloudflared = ""
            tunnel.check()
            found = tunnel.view().installed
            self.note(
                "O cloudflared está instalado." if found else "O cloudflared não está instalado. Nada foi baixado.",
                "Túnel",
                not found,
            )
            return None
        if kind == "tunnelInstall":
            return self._tunnel_install(tunnel)
        return "unknown"

    def _announce(self, text: str, part: str, error: bool) -> None:
        self.toast = {"text": text, "error": error}
        self.note(text, part, error)

    def _desktop(self) -> dict[str, object]:
        installer = self.installer
        return {
            "text": DESKTOP_COPY,
            "button": INSTALL,
            "ask": ASK,
            "admin": ADMIN,
            "steps": [{"id": key, "label": label, "admin": admin} for key, admin, label in STEPS],
            "install": installer.view() if installer is not None else {"state": "idle", "steps": [], "output": [], "result": "", "failedStep": ""},
        }

    def _install(self) -> str | None:
        installer = self.installer
        if installer is None:
            return "unavailable"
        if installer.start():
            self.note("Instalação começou: scripts/instalar --app.", "Área de trabalho", False)
        return None

    def _tunnel_off(self, tunnel: Tunnel) -> str | None:
        if tunnel.view().address is None:
            return None
        tunnel.disconnect()
        self._announce("Túnel desligado. A escuta da casa continua.", "Túnel", False)
        return None

    def _cloudflared_state(self, tunnel: Tunnel) -> str:
        if self.cloudflared in {"installing", "failed"}:
            return self.cloudflared
        installed = tunnel.view().installed
        if installed is None:
            return "unknown"
        return "present" if installed else "missing"

    def _tunnel_install(self, tunnel: Tunnel) -> str | None:
        """Só depois de Verificar dizer que falta. Corre fora da resposta da aba."""
        if self.cloudflared == "installing" or tunnel.view().installed is not False:
            return None
        self.cloudflared = "installing"

        def work() -> None:
            try:
                placed = tunnel.install()
            except Exception:
                placed = None
            if placed:
                tunnel.check()
                self.cloudflared = ""
                self._announce("O cloudflared foi gravado em ~/.local/bin e não correu nesta instalação.", "Túnel", False)
                return
            self.cloudflared = "failed"
            self._announce("Não foi possível instalar o cloudflared. Nada ficou no destino.", "Túnel", True)

        self.background(work)
        return None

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
        loading = isinstance(period, dict) and period.get("loading") is True
        if loading:
            period = None
        unread = not loading and not isinstance(period, dict)
        usage: dict[str, object] = {"unread": unread, "loading": loading, "text": UNREAD if unread else ""}
        if isinstance(period, dict):
            usage = {
                "unread": False,
                "loading": False,
                "text": "",
                "plan": period.get("plan") if isinstance(period.get("plan"), str) else "",
                "price": period.get("price") if isinstance(period.get("price"), str) else "",
                "autoLabel": period.get("autoLabel") if isinstance(period.get("autoLabel"), str) else "do Auto e Composer",
                "auto": period.get("auto"),
                "other": period.get("other"),
                "onDemand": period.get("onDemand"),
                "renews": period.get("renews") if isinstance(period.get("renews"), str) else "",
                "resets": period.get("resets") if isinstance(period.get("resets"), str) else "",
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
            "key": {
                "present": self._key_present(str(account["id"])),
                "visible": False,
                "replace": "Trocar",
                "erase": "Apagar",
            },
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

    def _edit(self, action: dict[str, object]) -> str | None:
        account_id = str(action.get("id") or "")
        name = str(action.get("name") or "").strip()
        if not account_id or not name:
            return "empty"
        path = self._accounts_path()
        doc = read_accounts(path)
        raw = doc.get("accounts")
        accounts = [item for item in raw if isinstance(item, dict)] if isinstance(raw, list) else []
        found = False
        for item in accounts:
            if item.get("id") != account_id:
                continue
            item["name"] = name
            if "email" in action:
                email = action.get("email")
                item["email"] = email.strip() if isinstance(email, str) else ""
            found = True
            break
        if not found:
            return "missing"
        active = doc.get("active") if isinstance(doc.get("active"), str) else None
        write_accounts(path, accounts, active)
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

    def _repo_clients(self) -> dict[str, str]:
        return {host: repos.client_id_of(self.root, host) for host, _label in _HOSTS}

    def _repositories(self) -> list[dict[str, object]]:
        return repos.rows(
            self.root / "repositorios.json",
            self._active_id(),
            self.opened_repos,
            clients=self._repo_clients(),
            entering=self.entering_repo,
        )

    def _save_repo_client(self, host: str, client_id: str) -> str | None:
        if host not in {item[0] for item in _HOSTS}:
            return "missing"
        repos.save_client(repos.clients_path(self.root), host, client_id)
        self.repo_notice = ""
        label = repos.label_of(host)
        self._announce(
            f"Client ID do {label} gravado." if client_id.strip() else f"Client ID do {label} removido.",
            "Repositórios",
            False,
        )
        return None

    def _enter_repo(self, host: str) -> str | None:
        active = self._active_id()
        if not active or host not in {item[0] for item in _HOSTS}:
            return "missing"
        client_id = repos.client_id_of(self.root, host)
        if not client_id:
            self.repo_notice = repos.NEED_CLIENT
            self._announce(repos.NEED_CLIENT, "Repositórios", True)
            return "need_client"
        if self.repo_logins is None or self.open_url is None:
            self.repo_notice = REPO_LOGIN_FAILED
            self._announce(REPO_LOGIN_FAILED, "Repositórios", True)
            return "missing"
        if self.entering_repo:
            return "pending"
        logins = self.repo_logins
        opener = self.open_url

        def work() -> None:
            try:
                try:
                    page = logins.start(host, client_id, active)
                except (repos.Offline, OSError):
                    self.repo_notice = repos.OFFLINE
                    self._announce(
                        f"{repos.label_of(host)} não respondeu. Nada foi gravado.",
                        "Repositórios",
                        True,
                    )
                    return
                except Exception:
                    self.repo_notice = REPO_LOGIN_FAILED
                    self._announce(REPO_LOGIN_FAILED, "Repositórios", True)
                    return
                if not opener(self.root, active, page):
                    logins.cancel(host)
                    self.repo_notice = NO_BROWSER
                    self._announce(NO_BROWSER, "Repositórios", True)
                    return
                self.repo_notice = repos.ENTERING
                self._announce(repos.ENTERING, "Repositórios", False)
                while True:
                    try:
                        done = logins.poll()
                    except OSError as exc:
                        text = str(exc) or repos.ENTER_FAILED
                        self.repo_notice = text
                        self._announce(text, "Repositórios", True)
                        return
                    except (repos.Offline, repos.TokenRefused):
                        self.repo_notice = repos.OFFLINE
                        self._announce(
                            f"{repos.label_of(host)} não respondeu. Nada foi gravado.",
                            "Repositórios",
                            True,
                        )
                        return
                    if done is None:
                        continue
                    account, done_host, token = done
                    if account == active:
                        self._connect(done_host, token)
                    return
            finally:
                self.entering_repo = ""
                self._starting -= 1

        self.repo_notice = ""
        self.entering_repo = host
        self._starting += 1
        self.background(work)
        return None

    def _connect(self, host: str, token: str) -> str | None:
        if host not in {item[0] for item in _HOSTS} or not token:
            return "empty"
        active = self._active_id()
        if not active:
            return "missing"
        user = ""
        if self.whoami is not None:
            try:
                user = self.whoami(host, token)
            except repos.TokenRefused:
                self.repo_notice = repos.REFUSED
                self._announce(f"{repos.label_of(host)} recusou o token. Nada foi gravado.", "Repositórios", True)
                return "refused"
            except repos.Offline:
                self.repo_notice = repos.OFFLINE
                self._announce(f"{repos.label_of(host)} não respondeu. Nada foi gravado.", "Repositórios", True)
                return "offline"
        repos.connect(self.root / "repositorios.json", active, host, token, user)
        self.repo_notice = ""
        self.last_profile = ensure_profile(self.root, active)
        self._announce(f"{repos.label_of(host)} conectado como {user or 'conta sem nome'}.", "Repositórios", False)
        return None

    def _disconnect(self, conn_id: str, host: str) -> str | None:
        active = self._active_id()
        if not active:
            return "missing"
        repos.disconnect(self.root / "repositorios.json", active, conn_id, host)
        self.opened_repos.pop(conn_id, None)
        self.repo_notice = ""
        return None

    def _toggle_repos(self, conn_id: str) -> str | None:
        if conn_id in self.opened_repos:
            self.opened_repos.pop(conn_id)
            return None
        active = self._active_id()
        found = repos.token_of(self.root / "repositorios.json", active or "", conn_id)
        if found is None:
            return "missing"
        if self.list_repos is None:
            self.opened_repos[conn_id] = {"items": [], "error": repos.UNREAD}
            return None
        try:
            items = self.list_repos(found[0], found[1])
        except (repos.TokenRefused, repos.Offline):
            self.opened_repos[conn_id] = {"items": [], "error": repos.UNREAD}
            return None
        self.opened_repos[conn_id] = {"items": items, "error": ""}
        return None

    def _servers(self) -> list[dict[str, object]]:
        raw = _read_json(self.root / "mcp.json").get("servers")
        return [item for item in raw if isinstance(item, dict)] if isinstance(raw, list) else []

    def _plugins(self) -> list[dict[str, object]]:
        raw = _read_json(self.root / "mcp.json").get("plugins")
        return [item for item in raw if isinstance(item, dict)] if isinstance(raw, list) else []

    def _store_mcp(self, servers: list[dict[str, object]], plugins: list[dict[str, object]]) -> None:
        document = {"servers": servers, "plugins": plugins}
        _write(self.root / "mcp.json", document, mcp_servers.is_private(document))

    def _mine(self, item: dict[str, object], active: str | None) -> bool:
        owner = item.get("account")
        return owner == active or owner in {None, ""}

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
                    "plugin": item.get("plugin") if isinstance(item.get("plugin"), str) else "",
                }
            )
        return rows

    def _plugins_public(self) -> list[dict[str, object]]:
        active = self._active_id()
        rows: list[dict[str, object]] = []
        for item in self._plugins():
            if not self._mine(item, active):
                continue
            path = Path(str(item["path"])) if isinstance(item.get("path"), str) and item.get("path") else None
            rows.append(
                {
                    "name": item.get("name"),
                    "origin": item.get("origin"),
                    "enabled": item.get("enabled") is True,
                    "state": item.get("state") if isinstance(item.get("state"), str) else "ready",
                    "skills": len(plugins.plugin_skills(path)) if path is not None and path.is_dir() else 0,
                    "servers": sum(
                        1
                        for server in self._servers()
                        if server.get("account") == active and server.get("plugin") == item.get("name")
                    ),
                }
            )
        return rows

    def _pending(self) -> bool:
        if self._starting or (self.logins is not None and self.logins.waiting()):
            return True
        if self.entering_repo or (self.repo_logins is not None and self.repo_logins.waiting()):
            return True
        if self.cloudflared == "installing" or (self.installer is not None and self.installer.running()):
            return True
        reading = getattr(self.usage, "loading", None)
        if self.detail_id is not None and callable(reading) and reading():
            return True
        active = self._active_id()
        if any(item.get("account") == active and item.get("state") == "checking" for item in self._servers()):
            return True
        return any(self._mine(item, active) and item.get("state") == "installing" for item in self._plugins())

    def _check(self, name: str, account: str) -> None:
        """Lê estado e ferramentas do servidor fora da resposta da aba."""
        probe = self.probe
        if probe is None:
            return
        with self._mcp_lock:
            servers = self._servers()
            target = next((item for item in servers if item.get("account") == account and item.get("name") == name), None)
            if target is None:
                return
            if isinstance(target.get("command"), str) and target["command"]:
                hardened = mcp_servers.harden_stdio(target)
                target["command"] = hardened.get("command", target["command"])
                target["args"] = hardened.get("args", target.get("args") or [])
                if isinstance(hardened.get("env"), dict):
                    target["env"] = hardened["env"]
            target["state"] = "checking"
            self._store_mcp(servers, self._plugins())
            snapshot = dict(target)

        def work() -> None:
            try:
                state, tools = probe(snapshot)
            except Exception:
                state, tools = "error", 0
            with self._mcp_lock:
                fresh = self._servers()
                for item in fresh:
                    if item.get("account") == account and item.get("name") == name:
                        item["state"] = state
                        item["tools"] = tools
                self._store_mcp(fresh, self._plugins())
            if state == "error":
                self._announce(f"O servidor {name} não respondeu.", "MCP", True)
            else:
                self._announce(f"Servidor {name}: {tools} ferramentas.", "MCP", False)

        self.background(work)

    def _add_server(self, action: dict[str, object]) -> str | None:
        name = str(action.get("name") or "").strip()
        form = str(action.get("form") or "")
        if not name or form not in {"computer", "address"}:
            return "empty"
        active = self._active_id()
        if not active:
            return "missing"
        record: dict[str, object] = {
            "account": active,
            "name": name,
            "scope": form,
            "state": "next",
            "enabled": True,
            "tools": 0,
            "secret": str(action.get("secret") or ""),
        }
        if form == "computer":
            command, args = mcp_servers.parse_command(str(action.get("command") or ""))
            if not command:
                self.mcp_notice = NEED_COMMAND
                self._announce(NEED_COMMAND, "MCP", True)
                return "empty"
            record.update({"command": command, "args": args, "env": mcp_servers.parse_pairs(str(action.get("env") or ""))})
            record.update(mcp_servers.harden_stdio(record))
        else:
            url = str(action.get("url") or "").strip()
            if not url.startswith(("https://", "http://")):
                self.mcp_notice = NEED_URL
                self._announce(NEED_URL, "MCP", True)
                return "empty"
            record.update({"url": url, "headers": mcp_servers.parse_pairs(str(action.get("headers") or ""), ":")})
        with self._mcp_lock:
            servers = self._servers()
            if any(item.get("account") == active and item.get("name") == name for item in servers):
                self.mcp_notice = DUPLICATE
                self._announce(DUPLICATE, "MCP", True)
                return "duplicate"
            servers.append(record)
            self._store_mcp(servers, self._plugins())
        self.mcp_notice = ""
        self._announce(f"Servidor {name} adicionado.", "MCP", False)
        self._check(name, active)
        return None

    def _toggle_server(self, name: str) -> str | None:
        active = self._active_id()
        with self._mcp_lock:
            servers = self._servers()
            target = next((item for item in servers if item.get("account") == active and item.get("name") == name), None)
            if target is None:
                return "missing"
            target["enabled"] = target.get("enabled") is not True
            if target["enabled"] and target.get("state") == "next" and self.probe is None:
                target["state"] = "connected"
            self._store_mcp(servers, self._plugins())
            enabled = target["enabled"]
        if enabled and active:
            self._check(name, active)
        return None

    def _remove_server(self, name: str) -> str | None:
        active = self._active_id()
        with self._mcp_lock:
            servers = self._servers()
            kept = [item for item in servers if not (item.get("account") == active and item.get("name") == name)]
            if len(kept) == len(servers):
                return "missing"
            self._store_mcp(kept, self._plugins())
        self._announce(f"Servidor {name} removido.", "MCP", False)
        return None

    def _enter(self, name: str = "") -> str | None:
        active = self._active_id()
        if not active:
            return "missing"
        self.last_profile = ensure_profile(self.root, active)
        target = next((item for item in self._servers() if item.get("account") == active and item.get("name") == name), None)
        url = target.get("url") if target is not None else None
        if not isinstance(url, str) or not url or self.logins is None or not self.redirect:
            return None
        logins = self.logins
        headers = dict(target.get("headers") or {}) if isinstance(target.get("headers"), dict) else {}
        probe_http = self.probe_http

        def work() -> None:
            try:
                www = ""
                if probe_http is not None:
                    try:
                        _state, _tools, www = probe_http(url, headers)
                    except Exception:
                        www = ""
                try:
                    page = logins.start(url, www, self.redirect, active, name)
                except Exception:
                    self.mcp_notice = LOGIN_FAILED
                    self._announce(f"O login do servidor {name} não começou.", "MCP", True)
                    return
                opener = self.open_url
                if opener is None or not opener(self.root, active, page):
                    self.mcp_notice = NO_BROWSER
                    self._announce(NO_BROWSER, "MCP", True)
            finally:
                self._starting -= 1

        self.mcp_notice = ""
        self._starting += 1
        self.background(work)
        return None

    def finish_login(self, state: str, code: str) -> bool:
        if self.logins is None:
            return False
        done = self.logins.finish(state, code)
        if done is None:
            self.mcp_notice = LOGIN_FAILED
            self._announce(LOGIN_FAILED, "MCP", True)
            return False
        account, name, access = done
        with self._mcp_lock:
            servers = self._servers()
            for item in servers:
                if item.get("account") == account and item.get("name") == name:
                    item.update(access)
            self._store_mcp(servers, self._plugins())
        self.mcp_notice = ""
        self._announce(f"Entrou no servidor {name}.", "MCP", False)
        self._check(name, account)
        return True

    def _search_market(self, text: str) -> str | None:
        self.market_query = text
        if self._catalog is None:
            if self.fetch_index is None:
                self._catalog = []
            else:
                try:
                    self._catalog = plugins.catalog(self.fetch_index())
                except Exception:
                    self.plugin_notice = MARKET_UNREAD
                    self._announce(MARKET_UNREAD, "Plugins", True)
                    self.market_hits = []
                    return "offline"
        self.plugin_notice = ""
        self.market_hits = plugins.search(self._catalog, text)
        return None

    def _add_plugin(self, action: dict[str, object], pick: Callable[[], str | None] | None = None) -> str | None:
        origin = str(action.get("origin") or "")
        if origin not in {"marketplace", "repository", "machine"}:
            return "empty"
        active = self._active_id()
        source = str(action.get("source") or "").strip()
        url = str(action.get("url") or "").strip()
        name = str(action.get("name") or "").strip()
        if origin == "machine" and not name and pick is not None:
            chosen = pick()
            if not chosen:
                return None
            folder = Path(chosen)
            if plugins.read_manifest(folder) is None:
                self.plugin_notice = NO_MANIFEST
                self._announce(NO_MANIFEST, "Plugins", True)
                return "manifest"
            return self._register_plugin(plugins.plugin_name(folder, folder.name), origin, folder, active, "")
        if origin == "marketplace" and source:
            row = plugins.lookup_market_row(self._catalog or [], source)
            if row is None:
                row = {
                    "source": source,
                    "gitUrl": str(action.get("gitUrl") or "").strip(),
                    "gitPath": str(action.get("gitPath") or "").strip(),
                    "name": source,
                }
            label = str(row.get("slug") or row.get("source") or source).strip() or source
            git_url = str(row.get("gitUrl") or "").strip()
            git_path = str(row.get("gitPath") or "").strip()
            return self._install_later(
                label,
                origin,
                active,
                lambda: plugins.install_marketplace(
                    self.root,
                    str(row.get("source") or source),
                    self.git_run,
                    git_url=git_url,
                    git_path=git_path,
                ),
            )
        if origin == "repository" and url:
            if plugins.repository_url(url) is None:
                self.plugin_notice = PLUGIN_FAILED
                self._announce(PLUGIN_FAILED, "Plugins", True)
                return "url"
            label = url.rstrip("/").rsplit("/", 1)[-1].removesuffix(".git")
            return self._install_later(label, origin, active, lambda: plugins.install_repository(self.root, url, self.git_run))
        if not name:
            return "empty"
        with self._mcp_lock:
            items = self._plugins()
            items.append({"name": name, "origin": origin, "enabled": True})
            self._store_mcp(self._servers(), items)
        return None

    def _install_later(self, label: str, origin: str, active: str | None, install: Callable[[], Path]) -> str | None:
        with self._mcp_lock:
            items = [item for item in self._plugins() if not (self._mine(item, active) and item.get("name") == label)]
            items.append({"account": active, "name": label, "origin": origin, "enabled": True, "state": "installing", "path": ""})
            self._store_mcp(self._servers(), items)
        self.plugin_notice = ""

        def work() -> None:
            try:
                folder = install()
            except Exception:
                with self._mcp_lock:
                    left = [item for item in self._plugins() if not (item.get("account") == active and item.get("name") == label)]
                    self._store_mcp(self._servers(), left)
                self.plugin_notice = PLUGIN_FAILED
                self._announce(f"O plugin {label} não foi instalado.", "Plugins", True)
                return
            with self._mcp_lock:
                left = [item for item in self._plugins() if not (item.get("account") == active and item.get("name") == label)]
                self._store_mcp(self._servers(), left)
            self._register_plugin(label, origin, folder, active, label)

        self.background(work)
        return None

    def _register_plugin(self, name: str, origin: str, folder: Path, active: str | None, source: str) -> str | None:
        servers_found = plugins.plugin_servers(folder)
        with self._mcp_lock:
            items = [item for item in self._plugins() if not (self._mine(item, active) and item.get("name") == name)]
            items.append(
                {
                    "account": active,
                    "name": name,
                    "origin": origin,
                    "enabled": True,
                    "state": "ready",
                    "path": str(folder),
                    "source": source,
                }
            )
            servers = [item for item in self._servers() if not (item.get("account") == active and item.get("plugin") == name)]
            for server_name, record in servers_found.items():
                if any(item.get("account") == active and item.get("name") == server_name for item in servers):
                    continue
                servers.append(
                    {
                        "account": active,
                        "name": server_name,
                        "scope": "plugin",
                        "plugin": name,
                        "state": "next",
                        "enabled": True,
                        "tools": 0,
                        "secret": "",
                        **record,
                    }
                )
            self._store_mcp(servers, items)
        self.plugin_notice = ""
        self._announce(f"Plugin {name} adicionado.", "Plugins", False)
        if active:
            for server_name in servers_found:
                self._check(server_name, active)
        return None

    def _toggle_plugin(self, name: str) -> str | None:
        active = self._active_id()
        with self._mcp_lock:
            items = self._plugins()
            for item in items:
                if item.get("name") == name and self._mine(item, active):
                    item["enabled"] = item.get("enabled") is not True
                    self._store_mcp(self._servers(), items)
                    return None
        return "missing"

    def _remove_plugin(self, name: str) -> str | None:
        active = self._active_id()
        with self._mcp_lock:
            items = self._plugins()
            doomed = next((item for item in items if item.get("name") == name and self._mine(item, active)), None)
            if doomed is None:
                return "missing"
            left = [item for item in items if item is not doomed]
            servers = [item for item in self._servers() if not (item.get("account") == active and item.get("plugin") == name)]
            self._store_mcp(servers, left)
        if doomed.get("origin") in {"marketplace", "repository"}:
            plugins.remove_copy(self.root, str(doomed.get("path") or ""))
        self._announce(f"Plugin {name} removido.", "Plugins", False)
        return None

    def _plugins_on(self, account: str | None) -> list[dict[str, object]]:
        return [
            item
            for item in self._plugins()
            if self._mine(item, account) and item.get("enabled") is True and isinstance(item.get("path"), str) and item.get("path")
        ]

    def servers_for_run(self, account: str) -> dict[str, dict[str, object]]:
        """O que a run da conta em uso recebe: só os servidores ligados dela."""
        document = _read_json(self.root / "mcp.json")
        names = {str(item.get("name")) for item in self._plugins_on(account)}
        return mcp_servers.run_servers(document, account, names)

    def _skills_doc(self) -> dict[str, object]:
        return _read_json(self.root / "skills.json")

    def _disabled(self) -> set[str]:
        raw = self._skills_doc().get("disabled")
        if not isinstance(raw, list):
            return set()
        return {item for item in raw if isinstance(item, str)}

    def personal_dir(self) -> Path:
        return self.root / "pessoal"

    def _personal(self) -> list[dict[str, str]]:
        folder = self.personal_dir()
        rows: list[dict[str, str]] = []
        if not folder.is_dir():
            return rows
        for skill in sorted(folder.glob("*/SKILL.md")):
            try:
                text = skill.read_text(encoding="utf-8")[:4000]
            except (OSError, UnicodeError):
                text = ""
            rows.append({"name": skill.parent.name, "summary": _skill_summary(text), "path": str(skill)})
        return rows

    def _write_skills(self, disabled: set[str]) -> None:
        _write(self.root / "skills.json", {"disabled": sorted(disabled)}, False)

    def _skills_public(self) -> dict[str, object]:
        disabled = self._disabled()
        buckets: dict[str, list[dict[str, object]]] = {
            "editor": [],
            "agent": [],
            "personal": [],
        }
        plugins: dict[str, list[dict[str, object]]] = {}
        for item in self.installed:
            group = item.get("group") or "editor"
            name = item.get("name") or ""
            row: dict[str, object] = {
                "name": name,
                "summary": item.get("summary") or "",
                "enabled": name not in disabled,
                "path": item.get("path") or "",
            }
            if group in buckets:
                buckets[group].append(row)
            else:
                plugins.setdefault("" if group == "plugin" else group, []).append(row)
        for item in self._plugin_skills():
            plugins.setdefault(item["group"], []).append(
                {
                    "name": item["name"],
                    "summary": item["summary"],
                    "enabled": item["name"] not in disabled,
                    "path": item["path"],
                }
            )
        personal = [
            {
                "name": item["name"],
                "summary": item["summary"],
                "enabled": item["name"] not in disabled,
                "path": item.get("path") or "",
            }
            for item in self._personal()
        ]
        buckets["personal"] = personal
        plugin_groups = [
            {
                "id": "plugin",
                "label": f"Plugin {source[:1].upper()}{source[1:]}".strip(),
                "items": rows,
            }
            for source, rows in plugins.items()
        ] or [{"id": "plugin", "label": "Plugin", "items": []}]
        return {
            "groups": [
                {"id": "editor", "label": "Cursor", "items": buckets["editor"]},
                *plugin_groups,
                {"id": "agent", "label": "Agente", "items": buckets["agent"]},
                {"id": "personal", "label": "Suas", "items": buckets["personal"]},
            ],
            "personalEmpty": not personal,
            "emptyText": EMPTY_SKILLS,
            "add": "Adicionar skill",
        }

    def _plugin_skills(self) -> list[dict[str, str]]:
        rows: list[dict[str, str]] = []
        for item in self._plugins_on(self._active_id()):
            folder = Path(str(item["path"]))
            for skill in plugins.plugin_skills(folder) if folder.is_dir() else []:
                row = _skill_row(skill, str(item.get("name") or "plugin"))
                rows.append(row)
        return rows

    def run_skills(self) -> list[dict[str, str]]:
        """As skills ligadas que a run pode ler: editor, plugins, agente e a pasta da pessoa."""
        disabled = self._disabled()
        rows: list[dict[str, str]] = []
        seen: set[str] = set()
        candidates = [
            *[{"name": str(i.get("name") or ""), "summary": str(i.get("summary") or ""), "path": str(i.get("path") or "")} for i in self.installed],
            *self._plugin_skills(),
            *self._personal(),
        ]
        for item in candidates:
            name = item["name"]
            if not name or name in disabled or name in seen or not item.get("path"):
                continue
            seen.add(name)
            rows.append({"name": name, "summary": item.get("summary") or "", "path": item["path"]})
        return rows

    def read_skill(self, name: str) -> str | None:
        for item in self.run_skills():
            if item["name"] == name:
                try:
                    return Path(item["path"]).read_text(encoding="utf-8")[:SKILL_LIMIT]
                except (OSError, UnicodeError):
                    return None
        return None

    def _toggle_skill(self, name: str) -> str | None:
        disabled = self._disabled()
        if name in disabled:
            disabled.remove(name)
        else:
            disabled.add(name)
        self._write_skills(disabled)
        return None

    def _add_skill(self, name: str) -> str | None:
        cleaned = name.strip()
        if not cleaned or "/" in cleaned or cleaned in {".", ".."}:
            return "empty"
        folder = self.personal_dir() / cleaned
        folder.mkdir(parents=True, exist_ok=True)
        skill = folder / "SKILL.md"
        if not skill.exists():
            skill.write_text(f"---\nname: {cleaned}\ndescription: \n---\n", encoding="utf-8")
        disabled = self._disabled()
        disabled.discard(cleaned)
        self._write_skills(disabled)
        return None

    def _key_present(self, account_id: str) -> bool:
        return bool(self.key_of(account_id).strip())

    def key_of(self, account_id: str) -> str:
        """Só para a leitura do consumo. A chave não entra no documento da aba."""
        doc = read_accounts(self._accounts_path())
        raw = doc.get("accounts")
        if not isinstance(raw, list):
            return ""
        for item in raw:
            if isinstance(item, dict) and item.get("id") == account_id:
                key = item.get("key")
                return key if isinstance(key, str) else ""
        return ""

    def _set_key(self, account_id: str, key: str) -> str | None:
        path = self._accounts_path()
        doc = read_accounts(path)
        raw = doc.get("accounts")
        accounts = [item for item in raw if isinstance(item, dict)] if isinstance(raw, list) else []
        found = False
        for item in accounts:
            if item.get("id") == account_id:
                item["key"] = key
                found = True
        if not found:
            return "missing"
        active = doc.get("active") if isinstance(doc.get("active"), str) else None
        write_accounts(path, accounts, active)
        forget = getattr(self.usage, "forget", None)
        if callable(forget):
            forget(account_id)
        return None

    def _settings_path(self) -> Path:
        return self.root / "editor" / "User" / "settings.json"

    def _theme(self) -> dict[str, object]:
        data = _read_json(self._settings_path())
        stored = data.get("workbench.colorTheme")
        if stored == "Default Dark+":
            stored = _THEME_NAME["darkplus"]
        current = "darkplus"
        for key, label in _THEME_NAME.items():
            if stored == label:
                current = key
        icon_stored = data.get("workbench.iconTheme")
        file_icon = "Material Icon Theme"
        if "workbench.iconTheme" in data and not icon_stored:
            file_icon = "None"
        for label, value in _ICON_ID.items():
            if value and icon_stored == value:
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
        self._merge_theme(**{"workbench.iconTheme": _ICON_ID[name] or None})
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
