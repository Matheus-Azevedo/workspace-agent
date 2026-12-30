"""Configurações da janela de um espaço. O domínio não abre socket."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from workspace_agent.agent.worktrees import Worktrees
from workspace_agent.core.copy_store import relogin
from workspace_agent.core.domain import is_extension
from workspace_agent.core.editor_shell import files_of
from workspace_agent.core.folders import Folders
from workspace_agent.network.phone import Phone
from workspace_agent.network.tunnel import Tunnel
from workspace_agent.space.settings.accounts import AccountTab
from workspace_agent.space.settings.claude import ClaudeTab
from workspace_agent.space.settings.context import Shelf, SpaceContext, Usage
from workspace_agent.space.settings.plugins import PluginsTab
from workspace_agent.space.settings.repositories import RepositoriesTab
from workspace_agent.space.settings.servers import ServersTab
from workspace_agent.space.settings.skills import SkillsTab, discover_skills
from workspace_agent.space.settings.texts import (
    EXTENSION_TABS_NOTICE,
    NO_ACCOUNT,
    RECREATE,
    SPACE_DESKTOP_COPY,
    SPACE_TABS,
    _EXTENSION_REFUSED,
    _SCOPE_ACTIONS,
)
from workspace_agent.space.settings.themes import ThemesTab, paint_icons
from workspace_agent.tools import plugins


Lister = Callable[[str], tuple[str, ...]]
Trees = Callable[[str], tuple[str, ...]]


def _mode(path: Path) -> int | None:
    if not path.is_file():
        return None
    return path.stat().st_mode & 0o777


def _list_dir(path: str) -> tuple[str, ...]:
    folder = Path(path)
    if not folder.is_dir():
        return ()
    try:
        names = [item.name for item in folder.iterdir() if not item.name.startswith(".")]
    except OSError:
        return ()
    return tuple(sorted(names))


class _Port:
    """Um atributo do contexto que o runtime lê ou liga pela própria `EditorSettings`."""

    def __set_name__(self, _owner: type, name: str) -> None:
        self.name = name

    def __get__(self, settings: EditorSettings | None, _owner: type) -> object:
        return self if settings is None else getattr(settings.ctx, self.name)

    def __set__(self, settings: EditorSettings, value: object) -> None:
        setattr(settings.ctx, self.name, value)


class EditorSettings:
    """Configurações de um espaço: monta o documento e entrega cada ação à aba dela."""

    root = _Port()
    machine_root = _Port()
    account = _Port()
    usage = _Port()
    extensions_dir = _Port()
    extension_warning = _Port()
    last_profile = _Port()
    whoami = _Port()
    list_repos = _Port()
    probe = _Port()
    probe_http = _Port()
    logins = _Port()
    repo_logins = _Port()
    open_url = _Port()
    redirect = _Port()
    fetch_index = _Port()
    git_run = _Port()
    background = _Port()
    note = _Port()
    space = _Port()
    recreate_shortcut = _Port()
    confirm = _Port()
    cli_logins = _Port()
    claude_run = _Port()

    def __init__(
        self,
        root: Path,
        *,
        machine_root: Path | None = None,
        account: str | None = None,
        usage: Usage | None = None,
        files: Lister | None = None,
        worktrees: Trees | None = None,
        installed: tuple[dict[str, str], ...] = (),
        skill_roots: tuple[Path | None, Path | None, Path | None] | None = None,
        trees: Worktrees | None = None,
    ) -> None:
        if skill_roots is not None and not installed:
            installed = discover_skills(*skill_roots)
        self.files = files if files is not None else _list_dir
        self.worktrees = worktrees if worktrees is not None else (lambda _name: ())
        self.trees = trees if trees is not None else Worktrees(root)
        self.ctx = SpaceContext(root, machine_root=machine_root, account=account, usage=usage)
        shelf = Shelf(self.ctx)
        self.shelf = shelf
        self.accounts = AccountTab(self.ctx)
        self.repositories = RepositoriesTab(self.ctx)
        self.servers = ServersTab(self.ctx, shelf)
        self.plugins = PluginsTab(self.ctx, shelf, self.servers)
        self.skills = SkillsTab(self.ctx, shelf, installed)
        self.themes = ThemesTab(self.ctx)
        self.claude = ClaudeTab(self.ctx)

    def document(
        self,
        folders: Folders,
        phone: Phone,
        address: str | None,
        tunnel: Tunnel,
    ) -> dict[str, object]:
        """O documento de Configurações da janela de um espaço."""
        accounts = self.accounts.listed()
        chosen = folders.catalog.chosen
        tree = {item.name: self.files(item.path) for item in folders.list()}
        woods = {item.name: self.worktrees(item.name) for item in folders.list()}
        theme = self.themes.current()
        preview = files_of(chosen or "", tree)
        toast = self.ctx.toast
        self.ctx.toast = None
        document = self._space_document(accounts, theme, preview, toast)
        if self.ctx.cli_logins is not None:
            document["machine"] = {"logins": self.ctx.cli_logins.listed(), "tools": self.ctx.cli_logins.tools()}
            document["pending"] = bool(document["pending"] or self.ctx.cli_logins.loading)
        document["pending"] = bool(document["pending"] or self.claude.claude_busy)
        if is_extension(self.ctx.provider):
            document["claude"] = self.claude.document(folders)
        # Pedidos de uma vez só: o texto da skill aberta e o terminal de login.
        document["draft"], self.claude.claude_draft = self.claude.claude_draft, None
        document["terminal"], self.ctx.terminal = self.ctx.terminal, None
        return document

    def _space_document(
        self,
        accounts: list[dict[str, object]],
        theme: dict[str, object],
        preview: tuple[str, ...],
        toast: dict[str, object] | None,
    ) -> dict[str, object]:
        """A janela de um espaço: Detalhes da conta do espaço, sem Pastas, sem App e sem lista de contas."""
        own = self.ctx.own_account()
        mine = [item for item in accounts if item["id"] == own]
        self.accounts.detail_id = own if mine else None
        detail = self.accounts.detail(mine) if mine else None
        extension = is_extension(self.ctx.provider)
        return {
            "extension": extension,
            "extensionNotice": EXTENSION_TABS_NOTICE if extension else "",
            "tabs": list(SPACE_TABS),
            "fixed": True,
            "space": dict(self.ctx.space) if self.ctx.space is not None else None,
            "detail": detail,
            "noAccount": not mine,
            "noAccountText": NO_ACCOUNT if not mine else "",
            "files": list(preview),
            "title": self.ctx.space["name"] if self.ctx.space is not None else "",
            "repositories": self.repositories.listed(),
            "repoNotice": self.repositories.repo_notice,
            "mcp": [] if extension else self.servers.listed(),
            "mcpNotice": "" if extension else self.servers.mcp_notice,
            "plugins": [] if extension else self.plugins.listed(),
            "pluginNotice": self.plugins.plugin_notice,
            "market": {"query": self.plugins.market_query, "hits": list(self.plugins.market_hits), "label": plugins.CURSOR_MARKETPLACE_LABEL},
            "others": self.plugins.other_spaces(),
            "bringNotice": self.plugins.bring_notice,
            "pending": self._pending(),
            "toast": toast,
            "skills": self.skills.none() if extension else self.skills.listed(),
            "themes": theme,
            "icons": list(paint_icons(preview, str(theme["fileIcon"]))),
            "desktop": {"text": SPACE_DESKTOP_COPY, "button": RECREATE},
            "profile": self.accounts.profile_label(),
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
        if kind in _SCOPE_ACTIONS:
            return "fixed"
        if kind in _EXTENSION_REFUSED and is_extension(self.ctx.provider):
            return "extension"
        if isinstance(kind, str) and kind.startswith("claude"):
            return self.claude.act(kind, action, folders) if is_extension(self.ctx.provider) else "unavailable"
        if kind in {"cliLogin", "cliLogout"} and self.ctx.cli_logins is None:
            return "unavailable"
        if kind == "cliLogin":
            return self.accounts.cli_login(str(action.get("tool") or ""), str(action.get("host") or "").strip())
        if kind == "cliLogout":
            tool, host = str(action.get("tool") or ""), str(action.get("host") or "")
            if self.ctx.cli_logins.logout(tool, host, str(action.get("user") or "")):
                return None
            self.ctx.announce(f"O {tool} não saiu de {host}.", "Repositórios", True)
            return "failed"
        if kind == "recreateShortcut":
            return self._recreate_shortcut()
        if kind == "detail":
            self.accounts.detail_id = str(action.get("id") or "") or None
            return None
        if kind == "back":
            self.accounts.detail_id = None
            return None
        if kind == "relogin":
            account_id = str(action.get("id") or "")
            self.ctx.last_profile = relogin(self.ctx.machine_root, account_id)
            return None
        if kind == "connect":
            return self.repositories.connect(str(action.get("host") or ""), str(action.get("token") or ""))
        if kind == "enterRepo":
            return self.repositories.enter(str(action.get("host") or ""))
        if kind == "saveRepoClient":
            return self.repositories.save_client(str(action.get("host") or ""), str(action.get("clientId") or ""))
        if kind == "disconnect":
            return self.repositories.disconnect(str(action.get("id") or ""), str(action.get("host") or ""))
        if kind == "repos":
            return self.repositories.toggle(str(action.get("id") or ""))
        if kind == "addServer":
            return self.servers.add(action)
        if kind == "toggleServer":
            return self.servers.toggle(str(action.get("name") or ""))
        if kind == "removeServer":
            return self.servers.remove(str(action.get("name") or ""))
        if kind == "enterServer":
            return self.servers.enter(str(action.get("name") or ""))
        if kind == "bring":
            return self.plugins.bring(str(action.get("id") or ""))
        if kind == "searchMarket":
            return self.plugins.search(str(action.get("text") or ""))
        if kind == "addPlugin":
            return self.plugins.add(action, pick)
        if kind == "togglePlugin":
            return self.plugins.toggle(str(action.get("name") or ""))
        if kind == "removePlugin":
            return self.plugins.remove(str(action.get("name") or ""))
        if kind == "toggleSkill":
            return self.skills.toggle(str(action.get("name") or ""))
        if kind == "addSkill":
            return self.skills.add(str(action.get("name") or ""))
        if kind == "replaceKey":
            return self.accounts.replace_key(
                str(action.get("id") or ""),
                str(action.get("key") or ""),
                action.get("confirmed") is True,
            )
        if kind == "theme":
            return self.themes.choose(str(action.get("id") or ""))
        if kind == "fileIcon":
            return self.themes.choose_file_icon(str(action.get("name") or ""))
        if kind == "productIcon":
            return self.themes.choose_product_icon(str(action.get("name") or ""))
        return "unknown"

    def _recreate_shortcut(self) -> str | None:
        """Grava de novo o lançador deste espaço. O espaço e os dados dele não mudam."""
        if self.ctx.recreate_shortcut is None:
            return "unavailable"
        failure = self.ctx.recreate_shortcut()
        if failure:
            self.ctx.announce(failure, "Área de trabalho", True)
            return "failed"
        self.ctx.announce("O lançador deste espaço foi gravado de novo.", "Área de trabalho", False)
        return None

    def _pending(self) -> bool:
        if self.ctx.starting or (self.ctx.logins is not None and self.ctx.logins.waiting()):
            return True
        if self.repositories.entering_repo or (self.ctx.repo_logins is not None and self.ctx.repo_logins.waiting()):
            return True
        reading = getattr(self.ctx.usage, "loading", None)
        if self.accounts.detail_id is not None and callable(reading) and reading():
            return True
        active = self.ctx.own_account()
        if any(item.get("account") == active and item.get("state") == "checking" for item in self.shelf.servers()):
            return True
        return any(self.shelf.mine(item) and item.get("state") == "installing" for item in self.shelf.plugins())

    def secret_modes(self) -> dict[str, int | None]:
        return {
            "accounts": _mode(self.ctx.accounts_path()),
            "phone": _mode(self.ctx.machine_root / "phone-secret.json"),
            "repositories": _mode(self.ctx.root / "repositorios.json"),
            "mcp": _mode(self.ctx.root / "mcp.json"),
        }

    # O que o runtime e a escuta pedem direto, fora de `apply`.
    def key_of(self, account_id: str) -> str:
        return self.accounts.key_of(account_id)

    def servers_for_run(self, account: str) -> dict[str, dict[str, object]]:
        return self.servers.for_run(account)

    def run_skills(self) -> list[dict[str, str]]:
        return self.skills.for_run()

    def read_skill(self, name: str) -> str | None:
        return self.skills.read(name)

    def finish_login(self, state: str, code: str) -> bool:
        return self.servers.finish_login(state, code)
