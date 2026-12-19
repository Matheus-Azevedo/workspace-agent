"""Abas de Configurações do editor. O domínio não abre socket."""

from __future__ import annotations

import json
import shutil
import subprocess
import threading
from datetime import datetime, timezone
from collections.abc import Callable
from pathlib import Path

from workspace_agent import mcp_servers, plugins, repos, rules
from workspace_agent import claude_spend
from workspace_agent.claude_keys import AdminConfirm, ClaudeConfirm
from workspace_agent.copy_store import (
    admin_key_of,
    accounts_lock,
    ensure_profile,
    key_file,
    provider_of,
    read_accounts,
    relogin,
    write_accounts,
    _write,
)
from workspace_agent.domain import is_extension
from workspace_agent.editor_shell import files_of
from workspace_agent.folders import Folders
from workspace_agent.gallery import icon_theme_paints
from workspace_agent.phone import Phone
from workspace_agent.spaces import list_spaces, space_dir
from workspace_agent.tunnel import Tunnel
from workspace_agent.worktrees import Worktrees

# A janela de um espaço: Detalhes no lugar de Conta; sem Pastas e sem App (ficam no Início).
SPACE_TABS = (
    "Detalhes",
    "Repositórios",
    "MCP e plugins",
    "Skills",
    "Temas",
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
RESERVED_NAME = "O nome workspace é reservado ao servidor interno. Escolha outro nome."
REFUSED_SOURCE = "Essa fonte de plugin não é aceita aqui."
BRING_MISSING = "Não foi possível ler o outro espaço."
RESERVED_SERVER = "workspace"
SKILL_LIMIT = 60000
# Na janela de um espaço, a conta e os diretórios não mudam: estas ações ficam no Início e no guia.
_SCOPE_ACTIONS = frozenset(
    {
        "activate",
        "selectFolder",
        "removeFolder",
        "pickFolder",
        "addAccount",
        "editAccount",
        "signOut",
        "erase",
        "clearKey",
        "install",
        "replaceSecret",
        "tunnelOn",
        "tunnelOff",
        "tunnelCheck",
        "tunnelInstall",
    }
)
SPACE_DESKTOP_COPY = "Grava de novo o lançador que abre este espaço."
RECREATE = "Recriar atalho deste espaço"
OTHER_ACCOUNT = "Essa chave é de outra conta. Para usar outra conta, crie outro espaço."
ASK_OTHER_NAME = "O nome dessa chave é diferente do da chave gravada. Confirme se é da mesma conta."
ASK_ORGANIZATION = (
    "A Anthropic não diz de qual organização é a chave. Use uma chave da mesma organização: "
    "os outros espaços desta conta passam a usá-la."
)
CLAUDE_REFUSED = "A Anthropic recusou essa chave. A chave anterior continua."
CLAUDE_OFFLINE = "Não foi possível conferir a chave na Anthropic. Nada foi gravado."
CONSOLE = "https://platform.claude.com/"
CONSOLE_NOTE = "O resto do consumo (créditos, teto mensal e limites) fica no Console da Anthropic."
NO_RUN_MONTH = "Nenhuma run Claude neste mês."
ADMIN_NOT_ADMIN = "Essa chave não é de administrador da organização."
ADMIN_OFFLINE = "Não foi possível conferir a chave Admin na Anthropic. Nada foi gravado."
ORG_NO_DATA = "Ainda sem dados do mês na Anthropic."
ORG_UNREAD = "Não foi possível ler o gasto da organização."
ADMIN_WARNING = "A chave Admin vê e muda a organização inteira na Anthropic. O workspace só a usa para ler o gasto do mês."
_MONTH_NAMES = (
    "janeiro", "fevereiro", "março", "abril", "maio", "junho",
    "julho", "agosto", "setembro", "outubro", "novembro", "dezembro",
)  # fmt: skip
ADD_REFUSED = "A conta não aceitou essa chave. Nada foi gravado."
KEY_OFFLINE = "Não foi possível conferir a chave na conta. Nada foi gravado."
KEY_REFUSED = "A conta não aceitou essa chave. A chave anterior continua."
NO_ACCOUNT = "Este espaço está sem conta. Escolha uma no Início."
# A frase de «Account & Usage» (D9): o que o app não tem, a extensão mostra. Detalhes e Contas usam a mesma.
EXTENSION_NOTE = (
    "Gasto, plano, uso da sessão (5 h) e semanal (7 dias) e o e-mail da conta ficam no painel da extensão, "
    "em Account & Usage → View details. O workspace não guarda chave nem credencial desta conta."
)
EXTENSION_OPEN_LABEL = "Abrir o painel do Claude"
# O aviso das abas MCP e plugins e Skills do espaço com extensão (D10).
EXTENSION_TABS_NOTICE = (
    "Neste espaço, a extensão do Claude usa a configuração da pasta da conta (~/.claude ou a pasta própria). "
    "MCP, plugins e skills do workspace não se aplicam."
)
# As ações que gravariam `mcp.json`, `plugins/` ou `skills.json`: o espaço com extensão as recusa.
_EXTENSION_REFUSED = frozenset(
    {
        "addServer",
        "toggleServer",
        "removeServer",
        "enterServer",
        "bring",
        "searchMarket",
        "addPlugin",
        "togglePlugin",
        "removePlugin",
        "toggleSkill",
        "toggleCursorRules",
        "addSkill",
    }
)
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


def claude_skills_root() -> Path:
    """`~/.claude/skills`, lido pelo workspace; o `CLAUDE_CONFIG_DIR` da run segue isolado (D15)."""
    return Path.home() / ".claude" / "skills"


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
        machine_root: Path | None = None,
        account: str | None = None,
        usage: Usage | None = None,
        files: Lister | None = None,
        worktrees: Trees | None = None,
        installed: tuple[dict[str, str], ...] = (),
        skill_roots: tuple[Path | None, Path | None, Path | None] | None = None,
        trees: Worktrees | None = None,
        claude_skills: Path | None = None,
    ) -> None:
        # `~/.claude/skills`; sem isto vale o `HOME` na hora da leitura.
        self.claude_skills = claude_skills
        # Raiz do espaço: MCP, plugins, repositórios, skills ligadas, worktrees e editor/.
        self.root = root
        # Raiz da máquina: contas, browser/ e pessoal/.
        self.machine_root = machine_root if machine_root is not None else root
        # A conta fixa do espaço. None só fora de um runtime (sem espaço): lê a do arquivo.
        self.account = account
        self.usage = usage
        self.files = files if files is not None else _list_dir
        self.worktrees = worktrees if worktrees is not None else (lambda _name: ())
        self.trees = trees if trees is not None else Worktrees(root)
        if skill_roots is not None and not installed:
            installed = discover_skills(*skill_roots)
        self.installed = installed
        self.extensions_dir = self.root / "editor" / "extensions"
        self.detail_id: str | None = None
        # Espaço com extensão: a frase do aviso de pasta errada, ou vazio (task 3.6, D5).
        self.extension_warning: Callable[[], str] | None = None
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
        self.fetch_claude_index: Callable[[], object] | None = None
        self.bring_notice = ""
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
        # O espaço desta janela (id, nome, cor) e o que o Início faz por ele: o lançador.
        self.space: dict[str, str] | None = None
        self.recreate_shortcut: Callable[[], str | None] | None = None
        # Confere a chave na conta (`GET /v1/me`). Sem ele, Trocar grava sem conferir: só fora do runtime.
        self.confirm: Callable[[str], object] | None = None
        # O mesmo para a chave da API da Anthropic (`GET /v1/models`); só a conta Claude usa.
        self.confirm_claude: ClaudeConfirm | None = None
        self.key_notice = ""
        self.key_ask = False
        # Chave Admin (D25): confere em `analytics/cost`; o gasto da organização lê por um `PeriodCache` de 15 min.
        self.confirm_admin: AdminConfirm | None = None
        self.org_cost: Callable[[str], dict[str, object] | None] | None = None
        self.admin_notice = ""

    def document(
        self,
        folders: Folders,
        phone: Phone,
        address: str | None,
        tunnel: Tunnel,
    ) -> dict[str, object]:
        """O documento de Configurações da janela de um espaço."""
        accounts = self._public_accounts()
        chosen = folders.catalog.chosen
        tree = {item.name: self.files(item.path) for item in folders.list()}
        woods = {item.name: self.worktrees(item.name) for item in folders.list()}
        theme = self._theme()
        preview = files_of(chosen or "", tree)
        toast = self.toast
        self.toast = None
        return self._space_document(accounts, theme, preview, toast)

    def _space_document(
        self,
        accounts: list[dict[str, object]],
        theme: dict[str, object],
        preview: tuple[str, ...],
        toast: dict[str, object] | None,
    ) -> dict[str, object]:
        """A janela de um espaço: Detalhes da conta do espaço, sem Pastas, sem App e sem lista de contas."""
        own = self._account()
        mine = [item for item in accounts if item["id"] == own]
        self.detail_id = own if mine else None
        detail = self._detail(mine) if mine else None
        extension = is_extension(self.provider)
        return {
            "extension": extension,
            "extensionNotice": EXTENSION_TABS_NOTICE if extension else "",
            "tabs": list(SPACE_TABS),
            "fixed": True,
            "space": dict(self.space) if self.space is not None else None,
            "detail": detail,
            "noAccount": not mine,
            "noAccountText": NO_ACCOUNT if not mine else "",
            "files": list(preview),
            "title": self.space["name"] if self.space is not None else "",
            "repositories": self._repositories(),
            "repoNotice": self.repo_notice,
            "mcp": [] if extension else self._mcp_public(),
            "mcpNotice": "" if extension else self.mcp_notice,
            "plugins": [] if extension else self._plugins_public(),
            "pluginNotice": self.plugin_notice,
            "market": {"query": self.market_query, "hits": list(self.market_hits), "label": self._market_label()},
            "others": self._other_spaces(),
            "bringNotice": self.bring_notice,
            "pending": self._pending(),
            "toast": toast,
            "skills": self._no_skills() if extension else self._skills_public(),
            "themes": theme,
            "icons": list(paint_icons(preview, str(theme["fileIcon"]))),
            "desktop": {"text": SPACE_DESKTOP_COPY, "button": RECREATE},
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
        if kind in _SCOPE_ACTIONS:
            return "fixed"
        if kind in _EXTENSION_REFUSED and is_extension(self.provider):
            return "extension"
        if kind == "recreateShortcut":
            return self._recreate_shortcut()
        if kind == "detail":
            self.detail_id = str(action.get("id") or "") or None
            return None
        if kind == "back":
            self.detail_id = None
            return None
        if kind == "relogin":
            account_id = str(action.get("id") or "")
            self.last_profile = relogin(self.machine_root, account_id)
            return None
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
        if kind == "bring":
            return self._bring(str(action.get("id") or ""))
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
        if kind == "toggleCursorRules":
            return self._toggle_cursor_rules()
        if kind == "addSkill":
            return self._add_skill(str(action.get("name") or ""))
        if kind == "replaceKey":
            return self._replace_key(
                str(action.get("id") or ""),
                str(action.get("key") or ""),
                action.get("confirmed") is True,
            )
        if kind == "setAdminKey":
            return self._set_admin_key(str(action.get("id") or ""), str(action.get("key") or ""))
        if kind == "removeAdminKey":
            return self._remove_admin_key(str(action.get("id") or ""))
        if kind == "theme":
            return self._set_theme(str(action.get("id") or ""))
        if kind == "fileIcon":
            return self._set_file_icon(str(action.get("name") or ""))
        if kind == "productIcon":
            return self._set_product_icon(str(action.get("name") or ""))
        return "unknown"

    def _recreate_shortcut(self) -> str | None:
        """Grava de novo o lançador deste espaço. O espaço e os dados dele não mudam."""
        if self.recreate_shortcut is None:
            return "unavailable"
        failure = self.recreate_shortcut()
        if failure:
            self._announce(failure, "Área de trabalho", True)
            return "failed"
        self._announce("O lançador deste espaço foi gravado de novo.", "Área de trabalho", False)
        return None

    def _replace_key(self, account_id: str, key: str, confirmed: bool) -> str | None:
        """Trocar renova a chave da mesma conta: confere a nova em `GET /v1/me` antes de gravar."""
        self.key_notice = ""
        self.key_ask = False
        cleaned = key.strip()
        if not cleaned:
            return "empty"
        if self._provider_of(account_id) == "claude":
            return self._replace_claude_key(account_id, cleaned, confirmed)
        if self.confirm is None:
            return self._set_key(account_id, cleaned)
        outcome = self.confirm(cleaned)
        kind = getattr(outcome, "kind", "")
        found = getattr(outcome, "account", None)
        if kind in {"rejected", "forbidden", "unconfirmed"}:
            self.key_notice = KEY_REFUSED
            self._announce(KEY_REFUSED, "Detalhes", True)
            return "rejected"
        if kind != "accepted" or found is None:
            self.key_notice = KEY_OFFLINE
            self._announce(KEY_OFFLINE, "Detalhes", True)
            return "offline"
        stored = next(
            (item for item in self._public_accounts() if item["id"] == account_id),
            None,
        )
        if stored is None:
            return "missing"
        new_mail = (getattr(found, "email", None) or "").strip().casefold()
        old_mail = str(stored.get("email") or "").strip().casefold()
        if new_mail and old_mail:
            if new_mail != old_mail:
                self.key_notice = OTHER_ACCOUNT
                self._announce(OTHER_ACCOUNT, "Detalhes", True)
                return "other_account"
        elif str(getattr(found, "name", "")).strip() != str(stored.get("name") or "").strip() and not confirmed:
            # Sem e-mail para comparar nos dois lados, o nome da chave decide; se diferir, a pessoa confirma.
            self.key_notice = ASK_OTHER_NAME
            self.key_ask = True
            return "confirm"
        return self._set_key(
            account_id,
            cleaned,
            name=str(getattr(found, "name", "")).strip() or None,
            email=(getattr(found, "email", None) or "").strip() or None,
        )

    def _replace_claude_key(self, account_id: str, key: str, confirmed: bool) -> str | None:
        """Trocar na conta Claude: confere a nova em `GET /v1/models` e pede a confirmação da organização.

        A Anthropic não devolve organização nem e-mail para chave comum: só a pessoa sabe se é a mesma.
        """
        if self.confirm_claude is None:
            self.key_notice = CLAUDE_OFFLINE
            return "offline"
        outcome = self.confirm_claude(key)
        kind = getattr(outcome, "kind", "")
        if kind in {"rejected", "forbidden"}:
            self.key_notice = CLAUDE_REFUSED
            self._announce(CLAUDE_REFUSED, "Detalhes", True)
            return "rejected"
        if kind != "accepted":
            self.key_notice = CLAUDE_OFFLINE
            self._announce(CLAUDE_OFFLINE, "Detalhes", True)
            return "offline"
        if not confirmed:
            self.key_notice = ASK_ORGANIZATION
            self.key_ask = True
            return "confirm"
        return self._set_key(account_id, key)

    def _set_admin_key(self, account_id: str, key: str) -> str | None:
        """Adicionar ou Trocar a chave Admin: confere antes e só grava se a Anthropic aceitar."""
        self.admin_notice = ""
        cleaned = key.strip()
        if not cleaned:
            return "empty"
        if self._provider_of(account_id) != "claude":
            return "unavailable"
        if self.confirm_admin is None:
            self.admin_notice = ADMIN_OFFLINE
            return "offline"
        outcome = self.confirm_admin(cleaned)
        kind = getattr(outcome, "kind", "")
        if kind == "rejected":
            self.admin_notice = ADMIN_NOT_ADMIN
            self._announce(ADMIN_NOT_ADMIN, "Detalhes", True)
            return "rejected"
        if kind != "accepted":
            self.admin_notice = ADMIN_OFFLINE
            self._announce(ADMIN_OFFLINE, "Detalhes", True)
            return "offline"
        if not self._store_admin_key(account_id, cleaned):
            return "missing"
        forget = getattr(self.org_cost, "forget", None)
        if callable(forget):
            forget(account_id)
        first = getattr(outcome, "cost", None)
        seed = getattr(self.org_cost, "seed", None)
        if callable(seed) and isinstance(first, dict):
            seed(account_id, first)
        return None

    def _remove_admin_key(self, account_id: str) -> str | None:
        """Retirar apaga só a chave Admin; a chave da run fica."""
        self.admin_notice = ""
        if self._provider_of(account_id) != "claude":
            return "unavailable"
        if not self._store_admin_key(account_id, None):
            return "missing"
        forget = getattr(self.org_cost, "forget", None)
        if callable(forget):
            forget(account_id)
        return None

    def _store_admin_key(self, account_id: str, key: str | None) -> bool:
        path = self._accounts_path()
        with accounts_lock(path):
            doc = read_accounts(path)
            raw = doc.get("accounts")
            accounts = [item for item in raw if isinstance(item, dict)] if isinstance(raw, list) else []
            target = next((item for item in accounts if item.get("id") == account_id), None)
            if target is None:
                return False
            if key:
                target["adminKey"] = key
            else:
                target.pop("adminKey", None)
            active = doc.get("active") if isinstance(doc.get("active"), str) else None
            write_accounts(path, accounts, active)
        return True

    def admin_key_of(self, account_id: str) -> str:
        """Só para a leitura do gasto da organização; nunca vai à tela, ao env da run nem a Logs."""
        return admin_key_of(self._accounts_path(), account_id)

    def _claude_detail(self, account_id: str) -> dict[str, object]:
        """As linhas de gasto da D10: runs da conta, organização (com chave Admin) e o Console."""
        now = datetime.now(timezone.utc)
        month = _MONTH_NAMES[now.month - 1]
        spent = claude_spend.month_of(self.machine_root, account_id, now)
        if spent is None:
            runs: dict[str, object] = {"label": f"Gasto das runs desta conta em {month}", "empty": True, "text": NO_RUN_MONTH}
        else:
            runs = {
                "label": f"Gasto das runs desta conta em {month}",
                "empty": False,
                "text": "",
                "cost": f"{_usd(spent.get('costUsd'))} (estimativa)",
                "tokens": _tokens_text(spent),
            }
        present = bool(self.admin_key_of(account_id))
        org: dict[str, object] | None = None
        if present:
            org = {"label": f"Gasto da organização em {month}", "loading": False, "text": "", "cost": "", "updated": ""}
            value = self.org_cost(account_id) if self.org_cost is not None else None
            if isinstance(value, dict) and value.get("loading") is True:
                org["loading"] = True
            elif not isinstance(value, dict):
                org["text"] = ORG_UNREAD
            elif value.get("empty") is True:
                org["text"] = ORG_NO_DATA
            else:
                org["cost"] = f"{_usd(value.get('usd'))} (antes dos créditos)"
                org["updated"] = _updated(value.get("refreshed"))
        return {
            "runs": runs,
            "org": org,
            "admin": {"present": present, "warning": ADMIN_WARNING, "notice": self.admin_notice},
            "console": {"text": CONSOLE_NOTE, "linkText": "platform.claude.com", "href": CONSOLE, "external": True, "filled": False},
        }

    def _provider_of(self, account_id: str) -> str:
        raw = read_accounts(self._accounts_path()).get("accounts")
        record = next(
            (item for item in raw if isinstance(item, dict) and item.get("id") == account_id),
            None,
        ) if isinstance(raw, list) else None
        return provider_of(record)

    def _announce(self, text: str, part: str, error: bool) -> None:
        self.toast = {"text": text, "error": error}
        self.note(text, part, error)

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
                    "provider": provider_of(item),
                    "active": item["id"] == active,
                    "plan": item.get("plan") if isinstance(item.get("plan"), str) else "",
                }
            )
        return rows

    def _detail(self, accounts: list[dict[str, object]]) -> dict[str, object] | None:
        target = self.detail_id or self._account()
        if target is None:
            return None
        account = next((item for item in accounts if item["id"] == target), None)
        if account is None:
            return None
        if is_extension(str(account["provider"])):
            # D9: sem chave, Trocar, Admin, gasto nem consumo. O que a conta tem fica no painel da extensão.
            warning = self.extension_warning() if self.extension_warning is not None else ""
            return {
                "id": account["id"],
                "initial": account["initial"],
                "name": account["name"],
                "provider": account["provider"],
                "fixed": True,
                "extension": {
                    "label": "Extensão do Claude",
                    "text": EXTENSION_NOTE,
                    "openLabel": EXTENSION_OPEN_LABEL,
                    "openAction": "openClaudePanel",
                    "warning": warning,
                },
            }
        # Conta Claude não tem consumo do Cursor: `usage` lê `api.cursor.com` e não roda para ela.
        claude = account["provider"] == "claude"
        period = self.usage(str(account["id"])) if self.usage is not None and not claude else None
        loading = isinstance(period, dict) and period.get("loading") is True
        if loading:
            period = None
        # O consumo da conta Claude é outra linha (task 2.4): aqui não há «consumo que não leu».
        unread = not loading and not isinstance(period, dict) and not claude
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
        extra = {"claude": self._claude_detail(str(account["id"]))} if claude else {}
        return {
            **extra,
            "id": account["id"],
            "initial": account["initial"],
            "name": account["name"],
            "email": account["email"],
            "plan": account["plan"],
            "provider": account["provider"],
            "usage": usage,
            "link": {
                "text": "Abrir a conta no Cursor",
                "href": DASHBOARD,
                "external": True,
                "filled": False,
            },
            "fixed": True,
            "keyVisible": False,
            "key": {
                "present": self._key_present(str(account["id"])),
                "visible": False,
                "replace": "Trocar",
            },
            "keyNotice": self.key_notice,
            "keyAsk": self.key_ask,
            "composer": composer_allowed(period if isinstance(period, dict) else None),
        }

    def _account(self) -> str | None:
        """A conta do espaço. Dentro de um runtime ela vem do `Scope` e não muda."""
        if self.account is not None:
            return self.account or None
        doc = read_accounts(self._accounts_path())
        active = doc.get("active")
        return active if isinstance(active, str) else None

    def _repo_clients(self) -> dict[str, str]:
        return {host: repos.client_id_of(self.root, host) for host, _label in _HOSTS}

    def _repositories(self) -> list[dict[str, object]]:
        return repos.rows(
            self.root / "repositorios.json",
            self._account(),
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
        active = self._account()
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
                if not opener(self.machine_root, active, page):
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
        active = self._account()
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
        self.last_profile = ensure_profile(self.machine_root, active)
        self._announce(f"{repos.label_of(host)} conectado como {user or 'conta sem nome'}.", "Repositórios", False)
        return None

    def _disconnect(self, conn_id: str, host: str) -> str | None:
        active = self._account()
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
        active = self._account()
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

    def _mine(self, item: dict[str, object], account: str | None = None) -> bool:
        """Dentro do espaço, tudo é do espaço; o campo `account` só recusa item de outra conta."""
        owner = item.get("account")
        expected = account if account is not None else self._account()
        return owner == expected or owner in {None, ""}

    def _mcp_public(self) -> list[dict[str, object]]:
        active = self._account()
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
        active = self._account()
        rows: list[dict[str, object]] = []
        for item in self._plugins():
            if not self._mine(item):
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
        for reader in (self.usage, self.org_cost):
            reading = getattr(reader, "loading", None)
            if self.detail_id is not None and callable(reading) and reading():
                return True
        active = self._account()
        if any(item.get("account") == active and item.get("state") == "checking" for item in self._servers()):
            return True
        return any(self._mine(item) and item.get("state") == "installing" for item in self._plugins())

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
        active = self._account()
        if not active:
            return "missing"
        if name == RESERVED_SERVER and self.provider == "claude":
            self.mcp_notice = RESERVED_NAME
            self._announce(RESERVED_NAME, "MCP", True)
            return "reserved"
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
        active = self._account()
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
        active = self._account()
        with self._mcp_lock:
            servers = self._servers()
            kept = [item for item in servers if not (item.get("account") == active and item.get("name") == name)]
            if len(kept) == len(servers):
                return "missing"
            self._store_mcp(kept, self._plugins())
        self._announce(f"Servidor {name} removido.", "MCP", False)
        return None

    def _enter(self, name: str = "") -> str | None:
        active = self._account()
        if not active:
            return "missing"
        self.last_profile = ensure_profile(self.machine_root, active)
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
                if opener is None or not opener(self.machine_root, active, page):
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
        claude = self.provider == "claude"
        if self._catalog is None:
            fetch = self.fetch_claude_index if claude else self.fetch_index
            if fetch is None:
                self._catalog = []
            else:
                try:
                    self._catalog = plugins.claude_catalog(fetch()) if claude else plugins.catalog(fetch())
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
        active = self._account()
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
            if self.provider == "claude":
                return self._install_claude(row, source, active)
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

    def _install_claude(self, row: dict[str, str], source: str, active: str | None) -> str | None:
        if row.get("provider") != "claude":
            self.plugin_notice = PLUGIN_FAILED
            self._announce(PLUGIN_FAILED, "Plugins", True)
            return "source"
        label = row.get("slug") or source
        if row.get("refused"):
            self.plugin_notice = REFUSED_SOURCE
            self._announce(f"O plugin {label}: {REFUSED_SOURCE}", "Plugins", True)
            return "source"
        return self._install_later(label, "marketplace", active, lambda: plugins.install_claude(self.root, row, self.git_run))

    def _install_later(self, label: str, origin: str, active: str | None, install: Callable[[], Path]) -> str | None:
        with self._mcp_lock:
            items = [item for item in self._plugins() if not (self._mine(item) and item.get("name") == label)]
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

    def _register_plugin(
        self,
        name: str,
        origin: str,
        folder: Path,
        active: str | None,
        source: str,
        *,
        enabled: bool = True,
    ) -> str | None:
        servers_found = plugins.plugin_servers(folder)
        with self._mcp_lock:
            items = [item for item in self._plugins() if not (self._mine(item) and item.get("name") == name)]
            items.append(
                {
                    "account": active,
                    "name": name,
                    "origin": origin,
                    "enabled": enabled,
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
        if active and enabled:
            for server_name in servers_found:
                self._check(server_name, active)
        return None

    @property
    def provider(self) -> str:
        found = (self.space or {}).get("provider")
        return found if isinstance(found, str) and found else "cursor"

    def _market_label(self) -> str:
        return plugins.CLAUDE_MARKETPLACE_LABEL if self.provider == "claude" else plugins.CURSOR_MARKETPLACE_LABEL

    def _other_spaces(self) -> list[dict[str, str]]:
        own = (self.space or {}).get("id")
        return [
            {"id": item.id, "name": item.name, "provider": item.provider}
            for item in list_spaces(self.machine_root)
            if item.id != own
        ]

    def _bring(self, space_id: str) -> str | None:
        """Copia os servidores à mão e os plugins de outro espaço. Lê a origem sem escrever nela."""
        active = self._account()
        known = {item["id"] for item in self._other_spaces()}
        if not active or space_id not in known:
            self.bring_notice = BRING_MISSING
            self._announce(BRING_MISSING, "MCP", True)
            return "missing"
        origin = space_dir(self.machine_root, space_id)
        document = _read_json(origin / "mcp.json")
        raw_servers = document.get("servers")
        raw_plugins = document.get("plugins")
        came = existed = refused = 0
        with self._mcp_lock:
            servers = self._servers()
            for item in raw_servers if isinstance(raw_servers, list) else []:
                record = _portable_server(item, active)
                if record is None:
                    continue
                if record["name"] == RESERVED_SERVER and self.provider == "claude":
                    # O mesmo nome reservado de `_add_server`: no espaço Claude `workspace` é o servidor interno.
                    refused += 1
                    continue
                if any(own.get("account") == active and own.get("name") == record["name"] for own in servers):
                    existed += 1
                    continue
                servers.append(record)
                came += 1
            self._store_mcp(servers, self._plugins())
        for item in raw_plugins if isinstance(raw_plugins, list) else []:
            if not isinstance(item, dict) or not isinstance(item.get("name"), str) or not item["name"]:
                continue
            if any(self._mine(own) and own.get("name") == item["name"] for own in self._plugins()):
                existed += 1
                continue
            if self._bring_plugin(item, origin, active):
                came += 1
        self.bring_notice = f"Vieram {came} e já existiam {existed}."
        announced = f"Trazido de outro espaço: {came} novos, {existed} já existiam."
        if refused:
            self.bring_notice += f" {refused} não veio: o nome {RESERVED_SERVER} é reservado ao servidor interno."
            announced += f" {refused} não veio (nome {RESERVED_SERVER} reservado)."
        self._announce(announced, "MCP", bool(refused))
        return None

    def _bring_plugin(self, item: dict[str, object], origin: Path, active: str) -> bool:
        name = str(item["name"])
        kind = str(item.get("origin") or "")
        path = str(item.get("path") or "")
        if not path:
            return False
        folder = Path(path)
        if kind == "machine":
            self._register_plugin(name, kind, folder, active, "", enabled=False)
            return True
        base = (origin / "plugins").resolve()
        resolved = folder.resolve()
        if not resolved.is_relative_to(base) or resolved == base or not resolved.is_dir():
            return False
        target = self.root / "plugins" / resolved.relative_to(base)
        if target.exists():
            return False
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(resolved, target, symlinks=True)
        self._register_plugin(name, kind, target, active, str(item.get("source") or ""), enabled=False)
        return True

    def _toggle_plugin(self, name: str) -> str | None:
        active = self._account()
        with self._mcp_lock:
            items = self._plugins()
            for item in items:
                if item.get("name") == name and self._mine(item):
                    item["enabled"] = item.get("enabled") is not True
                    self._store_mcp(self._servers(), items)
                    return None
        return "missing"

    def _remove_plugin(self, name: str) -> str | None:
        active = self._account()
        with self._mcp_lock:
            items = self._plugins()
            doomed = next((item for item in items if item.get("name") == name and self._mine(item)), None)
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
        return self.machine_root / "pessoal"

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
        document: dict[str, object] = {"disabled": sorted(disabled)}
        if not self.cursor_rules_on():
            document["cursorRules"] = False
        _write(self.root / "skills.json", document, False)

    def _skills_public(self) -> dict[str, object]:
        disabled = self._disabled()
        buckets: dict[str, list[dict[str, object]]] = {
            "editor": [],
            "agent": [],
            "personal": [],
        }
        plugins: dict[str, list[dict[str, object]]] = {}
        for item in self._machine_skills():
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
        first = (
            {"id": "claude", "label": "Claude", "items": buckets["editor"]}
            if self.provider == "claude"
            else {"id": "editor", "label": "Cursor", "items": buckets["editor"]}
        )
        return {
            "cursorRules": self.cursor_rules_on(),
            "provider": self.provider,
            "groups": [
                first,
                *plugin_groups,
                {"id": "agent", "label": "Agente", "items": buckets["agent"]},
                {"id": "personal", "label": "Suas", "items": buckets["personal"]},
            ],
            "personalEmpty": not personal,
            "emptyText": EMPTY_SKILLS,
            "add": "Adicionar skill",
        }

    def _no_skills(self) -> dict[str, object]:
        """Espaço com extensão: a aba Skills só mostra o aviso; nada é lido nem gravado."""
        return {
            "cursorRules": False,
            "provider": self.provider,
            "groups": [],
            "personalEmpty": True,
            "emptyText": "",
            "add": "",
        }

    def _machine_skills(self, provider: str | None = None) -> list[dict[str, str]]:
        """Os grupos da máquina pelo provedor: Cursor (`editor`) ou Claude (`~/.claude/skills`), mais Agente."""
        rows = [item for item in self.installed if (item.get("group") or "editor") != "editor"]
        if (provider or self.provider) == "claude":
            folder = self.claude_skills if self.claude_skills is not None else claude_skills_root()
            return [*_skills_under(folder, "editor"), *rows]
        return list(self.installed)

    def cursor_rules_on(self) -> bool:
        """O interruptor «Regras do Cursor na run Claude» (D18): ligado salvo `"cursorRules": false`."""
        return self._skills_doc().get("cursorRules") is not False

    def _plugin_skills(self) -> list[dict[str, str]]:
        rows: list[dict[str, str]] = []
        for item in self._plugins_on(self._account()):
            folder = Path(str(item["path"]))
            for skill in plugins.plugin_skills(folder) if folder.is_dir() else []:
                row = _skill_row(skill, str(item.get("name") or "plugin"))
                rows.append(row)
        return rows

    def run_skills(self, provider: str | None = None) -> list[dict[str, str]]:
        """As skills ligadas que a run pode ler: editor ou Claude (pelo provedor), plugins, agente e a pasta da pessoa."""
        disabled = self._disabled()
        rows: list[dict[str, str]] = []
        seen: set[str] = set()
        candidates = [
            *[
                {"name": str(i.get("name") or ""), "summary": str(i.get("summary") or ""), "path": str(i.get("path") or "")}
                for i in self._machine_skills(provider)
            ],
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

    def _rules_on(self) -> bool:
        return self.provider == "claude" and self.cursor_rules_on()

    def rules_append(self, roots: list[str]) -> str:
        """Ponto de ligação do `append` do prompt Claude (D18); vazio com o interruptor desligado ou no espaço Cursor."""
        return rules.append_text(roots) if self._rules_on() else ""

    def rules_for(self, roots: list[str]) -> list[dict[str, str]]:
        return rules.listed_rules(roots) if self._rules_on() else []

    def read_rule(self, roots: list[str], name: str) -> str | None:
        return rules.read_rule(roots, name) if self._rules_on() else None

    def _toggle_cursor_rules(self) -> str | None:
        """Liga ou desliga as regras do Cursor na run Claude; só vale no espaço Claude."""
        if self.provider != "claude":
            return "unknown"
        document = dict(self._skills_doc())
        if self.cursor_rules_on():
            document["cursorRules"] = False
        else:
            document.pop("cursorRules", None)
        _write(self.root / "skills.json", document, False)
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
        return bool(self._stored_key(account_id).strip())

    def _stored_key(self, account_id: str) -> str:
        doc = read_accounts(self._accounts_path())
        raw = doc.get("accounts")
        if not isinstance(raw, list):
            return ""
        for item in raw:
            if isinstance(item, dict) and item.get("id") == account_id:
                key = item.get("key")
                return key if isinstance(key, str) else ""
        return ""

    def key_of(self, account_id: str) -> str:
        """Só para a leitura do consumo, em `api.cursor.com`: conta de outro provedor devolve vazio."""
        if self._provider_of(account_id) != "cursor":
            return ""
        return self._stored_key(account_id)

    def _set_key(
        self,
        account_id: str,
        key: str,
        *,
        name: str | None = None,
        email: str | None = None,
    ) -> str | None:
        path = self._accounts_path()
        with accounts_lock(path):
            doc = read_accounts(path)
            raw = doc.get("accounts")
            accounts = [item for item in raw if isinstance(item, dict)] if isinstance(raw, list) else []
            found = False
            for item in accounts:
                if item.get("id") == account_id:
                    item["key"] = key
                    if name:
                        item["name"] = name
                    if email and not item.get("email"):
                        item["email"] = email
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
        return key_file(self.machine_root)

    def _profile_label(self) -> str | None:
        active = self._account()
        if not active:
            return None
        return f"browser/{active}"

    def secret_modes(self) -> dict[str, int | None]:
        return {
            "accounts": _mode(self._accounts_path()),
            "phone": _mode(self.machine_root / "phone-secret.json"),
            "repositories": _mode(self.root / "repositorios.json"),
            "mcp": _mode(self.root / "mcp.json"),
        }


def _portable_server(item: object, account: str) -> dict[str, object] | None:
    """O servidor à mão sem `secret`, `oauth` nem `Authorization`; chega desligado e, se tem endereço, pede Entrar."""
    if not isinstance(item, dict) or item.get("scope") not in {"computer", "address"}:
        return None
    name = item.get("name")
    if not isinstance(name, str) or not name:
        return None
    record: dict[str, object] = {
        "account": account,
        "name": name,
        "scope": item["scope"],
        "enabled": False,
        "tools": 0,
        "secret": "",
    }
    for field in ("command", "cwd", "url", "transport"):
        if isinstance(item.get(field), str) and item[field]:
            record[field] = item[field]
    if isinstance(item.get("args"), list):
        record["args"] = [str(arg) for arg in item["args"]]
    if isinstance(item.get("env"), dict):
        record["env"] = {str(k): str(v) for k, v in item["env"].items()}
    if isinstance(item.get("headers"), dict):
        record["headers"] = {
            str(k): str(v) for k, v in item["headers"].items() if str(k).strip().lower() != "authorization"
        }
    record["state"] = "login" if record.get("url") else "next"
    return record


def _list_dir(path: str) -> tuple[str, ...]:
    folder = Path(path)
    if not folder.is_dir():
        return ()
    try:
        names = [item.name for item in folder.iterdir() if not item.name.startswith(".")]
    except OSError:
        return ()
    return tuple(sorted(names))


def _usd(raw: object) -> str:
    """`12.34` vira «US$ 12,34»."""
    try:
        value = float(raw)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        value = 0.0
    return "US$ " + f"{value:.2f}".replace(".", ",")


def _count(raw: object) -> str:
    try:
        value = int(raw)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        value = 0
    if value >= 1_000_000:
        return f"{value / 1_000_000:.1f}".replace(".", ",").removesuffix(",0") + " mi"
    if value >= 1000:
        return f"{round(value / 1000)} mil"
    return str(value)


def _tokens_text(spent: dict[str, object]) -> str:
    cache = _int(spent.get("cacheRead")) + _int(spent.get("cacheWrite"))
    return f"{_count(spent.get('input'))} tokens de entrada · {_count(spent.get('output'))} de saída · {_count(cache)} de cache"


def _int(raw: object) -> int:
    return int(raw) if isinstance(raw, (int, float)) and not isinstance(raw, bool) else 0


def _updated(raw: object) -> str:
    """`2026-12-16T06:00:00Z` vira «Atualizado até 16 de dezembro, 06:00 UTC»."""
    if not isinstance(raw, str) or not raw:
        return ""
    try:
        moment = datetime.fromisoformat(raw.replace("Z", "+00:00")).astimezone(timezone.utc)
    except ValueError:
        return ""
    return f"Atualizado até {moment.day} de {_MONTH_NAMES[moment.month - 1]}, {moment:%H:%M} UTC"
