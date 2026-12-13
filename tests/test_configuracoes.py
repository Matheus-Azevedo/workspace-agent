"""Cenários das abas de Configurações do editor. Sem rede."""

import json
import os
from pathlib import Path

from workspace_agent.__main__ import start, stop
from workspace_agent.copy_store import put_account, servers_for_run
from workspace_agent.domain import Catalog, Folder
from workspace_agent.editor_settings import (
    DESKTOP_COPY,
    TABS,
    UNREAD,
    EditorSettings,
    composer_allowed,
    paint_icons,
)
from workspace_agent.editor_shell import Chrome, chat_mounted, show_pane
from workspace_agent.folders import Folders
from workspace_agent.keys import write_key
from workspace_agent.phone import Phone
from workspace_agent.tunnel import Tunnel

ROOT = Path(__file__).resolve().parents[1]
PAGE = (ROOT / "editor-extension" / "configuracoes.html").read_text(encoding="utf-8")


def _tunnel() -> Tunnel:
    return Tunnel(lambda _port, _drop: None)  # type: ignore[arg-type, return-value]


def _settings(
    tmp_path: Path,
    folders: tuple[Folder, ...] = (),
    chosen: str | None = None,
    *,
    usage=None,
    files=None,
    worktrees=None,
    installed: tuple[dict[str, str], ...] = (),
    skill_roots: tuple[Path | None, Path | None, Path | None] | None = None,
) -> tuple[EditorSettings, Folders, Phone]:
    board = EditorSettings(
        tmp_path,
        usage=usage,
        files=files,
        worktrees=worktrees,
        installed=installed,
        skill_roots=skill_roots,
    )
    catalog = Folders(Catalog(folders, chosen), tmp_path / "folders.json")
    phone = Phone(tmp_path / "phone-secret.json", "wsa_segredo-da-casa")
    return board, catalog, phone


def _doc(board: EditorSettings, folders: Folders, phone: Phone) -> dict[str, object]:
    return board.document(folders, phone, "192.168.0.20", _tunnel())


def test_editor_page_follows_the_tab_order() -> None:
    assert "Conta" in PAGE
    start = PAGE.index(">Conta<")
    order = [
        ">Conta<",
        ">Pastas<",
        ">Repositórios<",
        ">MCP e plugins<",
        ">Skills<",
        ">Temas<",
        ">App<",
        ">Área de trabalho<",
    ]
    positions = [PAGE.index(label) for label in order]
    assert positions == sorted(positions)
    assert start == positions[0]
    assert "https://cursor.com/dashboard" in PAGE
    assert "conta-voltar" in PAGE
    assert "background: transparent" in PAGE
    assert "#007fd4" in PAGE
    assert "Material Icon Theme" in PAGE
    assert "None" in PAGE
    assert DESKTOP_COPY in PAGE
    assert "marketplace.visualstudio.com" not in PAGE


def test_settings_pane_keeps_the_chat() -> None:
    chrome = Chrome("loja-api")
    show_pane(chrome, "configuracoes")
    assert chrome.pane == "configuracoes"
    assert chat_mounted(chrome) is True


def test_tabs_and_app_hide_the_platform_key(tmp_path: Path) -> None:
    write_key(tmp_path / "accounts.json", "crsr_segredo", "Ana", "ana@example.com")
    board, folders, phone = _settings(tmp_path)
    payload = json.dumps(_doc(board, folders, phone), ensure_ascii=False)
    assert list(TABS) == _doc(board, folders, phone)["tabs"]
    assert "crsr_segredo" not in payload
    app = _doc(board, folders, phone)["app"]
    assert isinstance(app, dict)
    assert app["address"] == "192.168.0.20"
    assert app["secret"] == "wsa_segredo-da-casa"
    assert app["tunnel"] == "off"
    assert app["keyVisible"] is False
    desktop = _doc(board, folders, phone)["desktop"]
    assert isinstance(desktop, dict)
    assert desktop["text"] == DESKTOP_COPY
    assert desktop["button"] == "Instalar"


def test_click_switches_the_account_without_leaving(tmp_path: Path) -> None:
    put_account(tmp_path / "accounts.json", "pessoal", "Ana", "ana@example.com", "crsr_pessoal")
    put_account(
        tmp_path / "accounts.json",
        "empresa",
        "Ana",
        "ana@empresa.example",
        "crsr_empresa",
        active=False,
    )
    board, folders, phone = _settings(tmp_path)
    assert board.apply({"action": "activate", "id": "empresa"}, folders=folders, phone=phone, tunnel=_tunnel(), pick=lambda: None) is None
    rows = _doc(board, folders, phone)["accounts"]
    assert isinstance(rows, list)
    active = {item["id"]: item["active"] for item in rows}
    assert active == {"pessoal": False, "empresa": True}
    assert "crsr_pessoal" not in json.dumps(rows)
    assert "crsr_empresa" not in json.dumps(rows)


def test_edit_account_renames_without_touching_the_key(tmp_path: Path) -> None:
    put_account(tmp_path / "accounts.json", "pessoal", "Ana", "ana@example.com", "crsr_pessoal")
    board, folders, phone = _settings(tmp_path)
    kwargs = dict(folders=folders, phone=phone, tunnel=_tunnel(), pick=lambda: None)
    board.apply({"action": "detail", "id": "pessoal"}, **kwargs)
    assert (
        board.apply(
            {"action": "editAccount", "id": "pessoal", "name": "Casa", "email": "casa@example.com"},
            **kwargs,
        )
        is None
    )
    detail = _doc(board, folders, phone)["detail"]
    assert isinstance(detail, dict)
    assert detail["name"] == "Casa"
    assert detail["email"] == "casa@example.com"
    assert board.key_of("pessoal") == "crsr_pessoal"
    assert "crsr_pessoal" not in json.dumps(detail)
    assert 'id="conta-editar-nome"' in PAGE
    assert "editAccount" in PAGE
    assert board.apply({"action": "editAccount", "id": "pessoal", "name": ""}, **kwargs) == "empty"
    assert board.apply({"action": "editAccount", "id": "sumiu", "name": "X"}, **kwargs) == "missing"


def test_details_hide_the_key_and_keep_the_link(tmp_path: Path) -> None:
    put_account(tmp_path / "accounts.json", "pessoal", "Ana", "ana@example.com", "crsr_pessoal")
    board, folders, phone = _settings(
        tmp_path,
        usage=lambda _account: {
            "auto": 41,
            "other": 100,
            "onDemand": {"spent": "4", "limit": "20"},
            "renews": "2 de fevereiro",
            "limited": True,
        },
    )
    board.apply(
        {"action": "detail", "id": "pessoal"},
        folders=folders,
        phone=phone,
        tunnel=_tunnel(),
        pick=lambda: None,
    )
    detail = _doc(board, folders, phone)["detail"]
    assert isinstance(detail, dict)
    assert detail["keyVisible"] is False
    assert detail["link"]["href"] == "https://cursor.com/dashboard"
    assert detail["link"]["filled"] is False
    assert detail["link"]["external"] is True
    assert detail["back"] == {"text": "Contas", "arrow": True, "filled": False}
    usage = detail["usage"]
    assert isinstance(usage, dict)
    assert usage["auto"] == 41
    assert usage["other"] == 100
    assert detail["composer"] is True
    assert "crsr_pessoal" not in json.dumps(detail)
    active = _doc(board, folders, phone)["accounts"]
    assert isinstance(active, list)
    assert active[0]["active"] is True
    board.apply(
        {"action": "back"},
        folders=folders,
        phone=phone,
        tunnel=_tunnel(),
        pick=lambda: None,
    )
    again = _doc(board, folders, phone)
    assert again["detail"] is None
    accounts = again["accounts"]
    assert isinstance(accounts, list)
    assert accounts[0]["active"] is True


def test_unreadable_usage_keeps_the_link_and_blocks_composer(tmp_path: Path) -> None:
    put_account(tmp_path / "accounts.json", "pessoal", "Ana", "ana@example.com", "crsr_pessoal")
    board, folders, phone = _settings(tmp_path, usage=lambda _account: None)
    board.apply(
        {"action": "detail", "id": "pessoal"},
        folders=folders,
        phone=phone,
        tunnel=_tunnel(),
        pick=lambda: None,
    )
    detail = _doc(board, folders, phone)["detail"]
    assert isinstance(detail, dict)
    usage = detail["usage"]
    assert isinstance(usage, dict)
    assert usage["text"] == UNREAD
    assert detail["link"]["href"] == "https://cursor.com/dashboard"
    assert detail["composer"] is False
    assert composer_allowed(None) is False
    assert composer_allowed({"other": 100}) is False


def test_chosen_folder_limits_files_and_worktrees(tmp_path: Path) -> None:
    first = tmp_path / "loja"
    second = tmp_path / "farmacia"
    first.mkdir()
    second.mkdir()
    trees = {
        "loja-api": ("health.ts", "app.ts"),
        "Farmácia digital": ("estoque.ts", "pedido.ts"),
    }
    woods = {
        "loja-api": ("loja-api", "loja-api-health"),
        "Farmácia digital": ("Farmácia digital", "farmacia-estoque"),
    }
    board, folders, phone = _settings(
        tmp_path,
        (Folder("loja-api", str(first)), Folder("Farmácia digital", str(second))),
        "loja-api",
        files=lambda path: trees["loja-api"] if path == str(first) else trees["Farmácia digital"],
        worktrees=lambda name: woods[name],
    )
    current = _doc(board, folders, phone)
    assert current["files"] == ["health.ts", "app.ts"]
    assert current["worktrees"] == ["loja-api", "loja-api-health"]
    assert current["title"] == "loja-api"
    board.apply(
        {"action": "selectFolder", "name": "Farmácia digital"},
        folders=folders,
        phone=phone,
        tunnel=_tunnel(),
        pick=lambda: None,
    )
    swapped = _doc(board, folders, phone)
    assert swapped["files"] == ["estoque.ts", "pedido.ts"]
    assert swapped["worktrees"] == ["Farmácia digital", "farmacia-estoque"]
    assert swapped["title"] == "Farmácia digital"
    assert json.loads((tmp_path / "folders.json").read_text(encoding="utf-8"))["chosen"] == "Farmácia digital"


def test_repositories_keep_a_token_per_account(tmp_path: Path) -> None:
    put_account(tmp_path / "accounts.json", "pessoal", "Ana", "ana@example.com", "crsr_pessoal")
    put_account(
        tmp_path / "accounts.json",
        "empresa",
        "Ana",
        "ana@empresa.example",
        "crsr_empresa",
        active=False,
    )
    board, folders, phone = _settings(tmp_path)
    kwargs = dict(folders=folders, phone=phone, tunnel=_tunnel(), pick=lambda: None)
    board.apply({"action": "connect", "host": "github", "token": "gh-pessoal"}, **kwargs)
    board.apply({"action": "activate", "id": "empresa"}, **kwargs)
    board.apply({"action": "connect", "host": "github", "token": "gh-empresa"}, **kwargs)
    board.apply({"action": "activate", "id": "pessoal"}, **kwargs)
    view = _doc(board, folders, phone)["repositories"]
    assert isinstance(view, list)
    github = next(item for item in view if item["host"] == "github")
    gitlab = next(item for item in view if item["host"] == "gitlab")
    assert github["connected"] is True
    assert github["action"] == "Desconectar"
    assert gitlab["connected"] is False
    assert gitlab["action"] == "Entrar"
    assert github["keyVisible"] is False
    stored = json.loads((tmp_path / "repositorios.json").read_text(encoding="utf-8"))
    assert {item["token"] for item in stored["tokens"]} == {"gh-pessoal", "gh-empresa"}
    assert "gh-empresa" not in json.dumps(view)
    assert board.last_profile == tmp_path / "browser" / "empresa"
    assert (tmp_path / "browser" / "pessoal").is_dir()
    assert (tmp_path / "repositorios.json").stat().st_mode & 0o777 == 0o600


def test_mcp_servers_follow_the_account_and_hide_the_secret(tmp_path: Path) -> None:
    put_account(tmp_path / "accounts.json", "pessoal", "Ana", "ana@example.com", "crsr_pessoal")
    put_account(
        tmp_path / "accounts.json",
        "empresa",
        "Ana",
        "ana@empresa.example",
        "crsr_empresa",
        active=False,
    )
    (tmp_path / "mcp.json").write_text(
        json.dumps(
            {
                "servers": [
                    {
                        "account": "pessoal",
                        "name": "Navegador",
                        "scope": "computer",
                        "state": "connected",
                        "enabled": True,
                        "tools": 8,
                        "secret": "seg-pessoal",
                    },
                    {
                        "account": "pessoal",
                        "name": "Quadros",
                        "scope": "plugin",
                        "state": "enter",
                        "enabled": False,
                        "tools": 0,
                        "secret": "",
                    },
                    {
                        "account": "pessoal",
                        "name": "Notas",
                        "scope": "project",
                        "state": "next",
                        "enabled": False,
                        "tools": 0,
                        "secret": "",
                    },
                    {
                        "account": "empresa",
                        "name": "Jira",
                        "scope": "plugin",
                        "state": "connected",
                        "enabled": True,
                        "tools": 4,
                        "secret": "seg-empresa",
                    },
                ],
                "plugins": [
                    {"name": "Quadros", "origin": "marketplace", "enabled": True},
                    {"name": "Rascunho", "origin": "machine", "enabled": False},
                ],
            }
        ),
        encoding="utf-8",
    )
    board, folders, phone = _settings(tmp_path)
    view = _doc(board, folders, phone)
    names = [item["name"] for item in view["mcp"]]  # type: ignore[index, union-attr]
    assert names == ["Navegador", "Quadros", "Notas"]
    assert "seg-pessoal" not in json.dumps(view)
    assert "seg-empresa" not in json.dumps(view)
    plugins = view["plugins"]
    assert isinstance(plugins, list)
    assert plugins[0]["origin"] == "marketplace" and plugins[0]["enabled"] is True
    assert plugins[1]["origin"] == "machine" and plugins[1]["enabled"] is False
    kwargs = dict(folders=folders, phone=phone, tunnel=_tunnel(), pick=lambda: None)
    board.apply({"action": "activate", "id": "empresa"}, **kwargs)
    company = _doc(board, folders, phone)["mcp"]
    assert isinstance(company, list)
    assert company[0]["name"] == "Jira"
    called = servers_for_run(json.loads((tmp_path / "mcp.json").read_text(encoding="utf-8")), "empresa")
    assert called[0]["name"] == "Jira"
    assert servers_for_run(json.loads((tmp_path / "mcp.json").read_text(encoding="utf-8")), "pessoal")[0]["name"] == "Navegador"
    board.apply({"action": "enterServer", "name": "Jira"}, **kwargs)
    assert board.last_profile == tmp_path / "browser" / "empresa"


def test_sign_out_keeps_the_profile_and_erase_removes_it(tmp_path: Path) -> None:
    put_account(tmp_path / "accounts.json", "pessoal", "Ana", "ana@example.com", "crsr_pessoal")
    put_account(
        tmp_path / "accounts.json",
        "empresa",
        "Ana",
        "ana@empresa.example",
        "crsr_empresa",
        active=False,
    )
    profile = tmp_path / "browser" / "pessoal"
    profile.mkdir(parents=True, exist_ok=True)
    (profile / "cookie").write_text("pessoal", encoding="utf-8")
    (tmp_path / "repositorios.json").write_text(
        json.dumps({"tokens": [{"account": "pessoal", "host": "gitlab", "token": "gl-pessoal"}]}),
        encoding="utf-8",
    )
    (tmp_path / "mcp.json").write_text(
        json.dumps(
            {
                "servers": [
                    {"account": "pessoal", "name": "Jira", "enabled": True, "secret": "a"},
                    {"account": "empresa", "name": "Jira", "enabled": True, "secret": "b"},
                ]
            }
        ),
        encoding="utf-8",
    )
    board, folders, phone = _settings(tmp_path)
    kwargs = dict(folders=folders, phone=phone, tunnel=_tunnel(), pick=lambda: None)
    board.apply({"action": "signOut", "id": "pessoal"}, **kwargs)
    stored = json.loads((tmp_path / "accounts.json").read_text(encoding="utf-8"))
    assert [item["id"] for item in stored["accounts"]] == ["empresa"]
    assert (tmp_path / "browser" / "pessoal" / "cookie").read_text(encoding="utf-8") == "pessoal"
    assert "gl-pessoal" in (tmp_path / "repositorios.json").read_text(encoding="utf-8")
    put_account(tmp_path / "accounts.json", "pessoal", "Ana", "ana@example.com", "crsr_pessoal", active=False)
    board.apply({"action": "erase", "id": "pessoal"}, **kwargs)
    assert not (tmp_path / "browser" / "pessoal").exists()
    left = json.loads((tmp_path / "mcp.json").read_text(encoding="utf-8"))
    assert left["servers"][0]["account"] == "empresa"
    tokens = json.loads((tmp_path / "repositorios.json").read_text(encoding="utf-8"))
    assert tokens["tokens"] == []


def test_relogin_keeps_the_same_profile(tmp_path: Path) -> None:
    put_account(tmp_path / "accounts.json", "pessoal", "Ana", "ana@example.com", "crsr_pessoal")
    profile = tmp_path / "browser" / "pessoal"
    profile.mkdir(parents=True, exist_ok=True)
    (profile / "cookie").write_text("sessao", encoding="utf-8")
    board, folders, phone = _settings(tmp_path)
    board.apply(
        {"action": "relogin", "id": "pessoal"},
        folders=folders,
        phone=phone,
        tunnel=_tunnel(),
        pick=lambda: None,
    )
    assert (profile / "cookie").read_text(encoding="utf-8") == "sessao"
    assert oct((profile.stat().st_mode & 0o777)) == oct(0o700)


def test_installed_skills_come_from_the_folders(tmp_path: Path) -> None:
    editor = tmp_path / "editor-skills" / "sdk"
    editor.mkdir(parents=True)
    (editor / "SKILL.md").write_text(
        "---\ndescription: Orienta o SDK.\n---\n# corpo\n",
        encoding="utf-8",
    )
    plugin = tmp_path / "plugins" / "atlassian" / "hash" / "skills" / "triage-issue"
    plugin.mkdir(parents=True)
    (plugin / "SKILL.md").write_text("---\ndescription: Tria a issue.\n---\n", encoding="utf-8")
    legacy = tmp_path / "plugins" / "atlassian" / "hash" / "skills" / "v1" / "triage-issue"
    legacy.mkdir(parents=True)
    (legacy / "SKILL.md").write_text("---\ndescription: Catalogo velho.\n---\n", encoding="utf-8")
    agent = tmp_path / "agent" / "reverse-engineer-anything"
    agent.mkdir(parents=True)
    (agent / "SKILL.md").write_text(
        "---\ndescription: Engenharia reversa.\n---\ntexto da skill\n",
        encoding="utf-8",
    )
    board, folders, phone = _settings(
        tmp_path,
        skill_roots=(tmp_path / "editor-skills", tmp_path / "plugins", tmp_path / "agent"),
    )
    view = _doc(board, folders, phone)["skills"]
    assert isinstance(view, dict)
    assert view["personalEmpty"] is True
    listed = {
        item["name"]: item["summary"]
        for group in view["groups"]
        for item in group["items"]
    }
    assert listed["sdk"] == "Orienta o SDK"
    assert listed["triage-issue"] == "Tria a issue"
    assert listed["reverse-engineer-anything"] == "Engenharia reversa"
    assert "Catalogo velho" not in listed.values()
    payload = json.dumps(view)
    assert "texto da skill" not in payload
    board.apply(
        {"action": "toggleSkill", "name": "sdk"},
        folders=folders,
        phone=phone,
        tunnel=_tunnel(),
        pick=lambda: None,
    )
    assert (editor / "SKILL.md").is_file()


def test_skill_toggle_keeps_the_file_and_personal_starts_empty(tmp_path: Path) -> None:
    skill = tmp_path / "skills" / "reverse" / "SKILL.md"
    skill.parent.mkdir(parents=True)
    skill.write_text("texto", encoding="utf-8")
    installed = (
        {"group": "editor", "name": "sdk", "summary": "Orienta o SDK.", "path": str(skill)},
        {"group": "plugin", "name": "triage-issue", "summary": "Tria a issue.", "path": str(skill)},
        {"group": "agent", "name": "reverse-engineer-anything", "summary": "Engenharia reversa.", "path": str(skill)},
    )
    board, folders, phone = _settings(tmp_path, installed=installed)
    view = _doc(board, folders, phone)["skills"]
    assert isinstance(view, dict)
    assert view["personalEmpty"] is True
    assert view["emptyText"] == "Nenhuma skill na sua pasta."
    assert view["add"] == "Adicionar skill"
    board.apply(
        {"action": "toggleSkill", "name": "sdk"},
        folders=folders,
        phone=phone,
        tunnel=_tunnel(),
        pick=lambda: None,
    )
    board.apply(
        {"action": "toggleSkill", "name": "sdk"},
        folders=folders,
        phone=phone,
        tunnel=_tunnel(),
        pick=lambda: None,
    )
    stored = json.loads((tmp_path / "skills.json").read_text(encoding="utf-8"))
    assert "texto" not in json.dumps(stored)
    assert skill.read_text(encoding="utf-8") == "texto"
    board.apply(
        {"action": "addSkill", "name": "minha"},
        folders=folders,
        phone=phone,
        tunnel=_tunnel(),
        pick=lambda: None,
    )
    added = _doc(board, folders, phone)["skills"]
    assert isinstance(added, dict)
    personal = next(group for group in added["groups"] if group["id"] == "personal")
    assert personal["items"][0]["name"] == "minha"


def test_file_icon_theme_paints_until_none(tmp_path: Path) -> None:
    names = ("src", "app.ts", "leiame.md")
    assert paint_icons(names, "Material Icon Theme") == (
        {"name": "src", "icon": True},
        {"name": "app.ts", "icon": True},
        {"name": "leiame.md", "icon": False},
    )
    assert all(item["icon"] is False for item in paint_icons(names, "None"))
    board, folders, phone = _settings(tmp_path)
    theme = _doc(board, folders, phone)["themes"]
    assert isinstance(theme, dict)
    assert theme["fileIcon"] == "Material Icon Theme"
    assert theme["fileIcons"] == [
        "None",
        "Minimal (Cursor)",
        "Seti (Cursor)",
        "Material Icon Theme",
        "VSCode Icons",
    ]
    assert theme["mark"] == "#007FD4"
    assert theme["current"] == "darkplus"
    assert theme["productIcon"] == "Default"
    board.apply(
        {"action": "fileIcon", "name": "Seti (Cursor)"},
        folders=folders,
        phone=phone,
        tunnel=_tunnel(),
        pick=lambda: None,
    )
    saved = json.loads((tmp_path / "editor" / "User" / "settings.json").read_text(encoding="utf-8"))
    assert saved["workbench.iconTheme"] == "vs-seti"
    assert "Seti (Cursor)" not in (tmp_path / "skills.json").read_text(encoding="utf-8") if (tmp_path / "skills.json").is_file() else True
    before = paint_icons(names, "Seti (Cursor)")
    board.apply(
        {"action": "productIcon", "name": "Default"},
        folders=folders,
        phone=phone,
        tunnel=_tunnel(),
        pick=lambda: None,
    )
    assert paint_icons(names, "Seti (Cursor)") == before
    board.apply(
        {"action": "fileIcon", "name": "None"},
        folders=folders,
        phone=phone,
        tunnel=_tunnel(),
        pick=lambda: None,
    )
    assert all(item["icon"] is False for item in paint_icons(names, "None"))


def test_each_tab_writes_its_file_with_a_private_secret(tmp_path: Path) -> None:
    put_account(tmp_path / "accounts.json", "pessoal", "Ana", "ana@example.com", "crsr_pessoal")
    board, folders, phone = _settings(tmp_path, (Folder("loja-api", str(tmp_path)),), None)
    kwargs = dict(folders=folders, phone=phone, tunnel=_tunnel(), pick=lambda: None)
    board.apply({"action": "activate", "id": "pessoal"}, **kwargs)
    board.apply({"action": "selectFolder", "name": "loja-api"}, **kwargs)
    phone.ensure()
    board.apply({"action": "replaceSecret"}, **kwargs)
    board.apply({"action": "toggleSkill", "name": "sdk"}, **kwargs)
    board.apply({"action": "theme", "id": "cdark"}, **kwargs)
    assert (tmp_path / "accounts.json").is_file()
    assert (tmp_path / "folders.json").is_file()
    assert (tmp_path / "phone-secret.json").is_file()
    assert (tmp_path / "skills.json").is_file()
    assert (tmp_path / "editor" / "User" / "settings.json").is_file()
    modes = board.secret_modes()
    assert modes["accounts"] == 0o600
    assert modes["phone"] == 0o600
    theme = json.loads((tmp_path / "editor" / "User" / "settings.json").read_text(encoding="utf-8"))
    assert theme["workbench.colorTheme"] == "Cursor Dark"
    assert "Cursor Dark" not in (tmp_path / "accounts.json").read_text(encoding="utf-8")


def test_root_is_not_the_product_screen(tmp_path: Path) -> None:
    write_key(tmp_path / "platform-key.json", "crsr_nao-mostrar", "Ana", "ana@example.com")
    running = start(
        launch=lambda _args: None,
        which=lambda _name: None,
        profile_dir=tmp_path / "profile",
        folders_path=tmp_path / "folders.json",
        pick=lambda: None,
        key_path=tmp_path / "platform-key.json",
        phone_path=tmp_path / "phone-secret.json",
        home=("127.0.0.1", 0),
    )
    try:
        import socket

        def read(raw: bytes) -> str:
            with socket.create_connection((running.listener.host, running.listener.port), timeout=2) as conn:
                conn.sendall(raw)
                data = b""
                while True:
                    chunk = conn.recv(4096)
                    if not chunk:
                        break
                    data += chunk
            _head, _, body = data.partition(b"\r\n\r\n")
            return body.decode("utf-8")

        root = read(b"GET / HTTP/1.1\r\nHost: 127.0.0.1\r\nConnection: close\r\n\r\n")
        settings = read(b"GET /editor/configuracoes HTTP/1.1\r\nHost: 127.0.0.1\r\nConnection: close\r\n\r\n")
    finally:
        stop(running)

    assert "A janela é o editor" in root
    assert ">Configurações</a>" not in root
    assert ">Logs</a>" not in root
    assert "crsr_nao-mostrar" not in settings
    assert json.loads(settings)["accounts"][0]["name"] == "Ana"
    assert os.environ["WORKSPACE_AGENT_LISTENER"].startswith("http://127.0.0.1:")
