"""Cenários das abas de Configurações do editor. Sem rede."""

from conftest import space_args
import json
import os
from pathlib import Path

from workspace_agent.__main__ import start, stop
from workspace_agent.core.copy_store import existing_active_id, put_account, servers_for_run
from workspace_agent.core.domain import Catalog, Folder
from workspace_agent.space.editor_settings import EditorSettings
from workspace_agent.space.settings.accounts import composer_allowed
from workspace_agent.space.settings.texts import DESKTOP_COPY, UNREAD
from workspace_agent.space.settings.themes import paint_icons
from workspace_agent.accounts.keys import write_key
from workspace_agent.core.editor_shell import Chrome, chat_mounted, show_pane
from workspace_agent.core.folders import Folders
from workspace_agent.network.phone import Phone
from workspace_agent.network.tunnel import Tunnel
from conftest import with_credential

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


def test_root_is_not_the_product_screen(tmp_path: Path) -> None:
    write_key(tmp_path / "accounts.json", "crsr_nao-mostrar", "Ana", "ana@example.com")
    running = start(
        launch=lambda _args: None,
        which=lambda _name: None,
        profile_dir=tmp_path / "profile",
        **space_args(tmp_path, account=existing_active_id(tmp_path / "accounts.json")),
        pick=lambda: None,
        key_path=tmp_path / "accounts.json",
        phone_path=tmp_path / "phone-secret.json",
    )
    try:
        import socket

        def read(raw: bytes) -> str:
            with socket.create_connection((running.listener.host, running.listener.port), timeout=2) as conn:
                conn.sendall(with_credential(raw))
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
    assert json.loads(settings)["detail"]["name"] == "Ana"
    assert os.environ["WORKSPACE_AGENT_LISTENER"].startswith("http://127.0.0.1:")


# 2.13 — Configurações dentro da janela de um espaço (conta fixa, dados do espaço)


def _two_spaces(tmp_path: Path, **kwargs: object):
    """Dois espaços de duas contas, cada um com o seu quadro de Configurações (conta fixa)."""
    from test_espacos import _machine, _space
    from workspace_agent.core.spaces import space_dir

    machine = _machine(tmp_path)
    acme = _space(machine, "workspace-acme", "ana", "acme-direct")
    orion = _space(machine, "workspace-orion", "bia", "orion-api")

    def board(space) -> EditorSettings:
        found = EditorSettings(
            space_dir(machine, space.id),
            machine_root=machine,
            account=space.account,
            skill_roots=(None, None, None),
            **kwargs,  # type: ignore[arg-type]
        )
        found.space = {"id": space.id, "name": space.name, "color": space.color}
        return found

    return machine, acme, orion, board(acme), board(orion)


def _space_doc(machine: Path, board: EditorSettings) -> dict[str, object]:
    return board.document(
        Folders(Catalog(), machine / "folders.json"),
        Phone(machine / "phone-secret.json", "wsa_segredo-da-casa"),
        None,
        _tunnel(),
    )


def _act(machine: Path, board: EditorSettings, action: dict[str, object]) -> str | None:
    return board.apply(
        action,
        folders=Folders(Catalog(), machine / "folders.json"),
        phone=Phone(machine / "phone-secret.json", "wsa_segredo-da-casa"),
        tunnel=_tunnel(),
        pick=lambda: None,
    )


def test_config_detalhes(tmp_path: Path) -> None:
    from test_espacos import ANA_KEY

    usage = {"auto": 41, "other": 100, "onDemand": {"spent": "4", "limit": "20"}, "renews": "2 de fevereiro", "limited": True}
    machine, _acme, _orion, board, _other = _two_spaces(tmp_path, usage=lambda _account: usage)

    document = _space_doc(machine, board)

    assert document["fixed"] is True
    assert "accounts" not in document
    detail = document["detail"]
    assert isinstance(detail, dict)
    assert detail["usage"]["auto"] == 41 and detail["usage"]["other"] == 100
    assert detail["usage"]["renews"] == "2 de fevereiro"
    assert detail["link"]["href"] == "https://cursor.com/dashboard"
    assert "back" not in detail and "erase" not in detail["key"]
    assert ANA_KEY not in json.dumps(document)
    for hidden in ("Adicionar conta", "Sair", "Apagar"):
        assert hidden not in json.dumps(document, ensure_ascii=False)
    for action in ("addAccount", "signOut", "erase"):
        assert _act(machine, board, {"action": action, "id": "ana", "name": "x", "key": "k"}) == "fixed"


def test_config_consumo_ilegivel(tmp_path: Path) -> None:
    machine, _acme, _orion, board, _other = _two_spaces(tmp_path, usage=lambda _account: None)

    detail = _space_doc(machine, board)["detail"]

    assert isinstance(detail, dict)
    assert detail["usage"]["text"] == UNREAD
    assert detail["link"]["href"] == "https://cursor.com/dashboard"
    assert detail["composer"] is False


def test_config_github_de_cada_espaco(tmp_path: Path) -> None:
    from workspace_agent.accounts import repos
    from workspace_agent.core.spaces import space_dir

    machine, acme, orion, board_acme, board_orion = _two_spaces(tmp_path)

    _act(machine, board_acme, {"action": "connect", "host": "github", "token": "gh-acme"})
    _act(machine, board_orion, {"action": "connect", "host": "github", "token": "gh-orion"})

    own = repos.read_tokens(space_dir(machine, acme.id) / "repositorios.json")
    other = repos.read_tokens(space_dir(machine, orion.id) / "repositorios.json")
    assert [item["token"] for item in own] == ["gh-acme"]
    assert [item["token"] for item in other] == ["gh-orion"]
    view = json.dumps(_space_doc(machine, board_acme)["repositories"])
    assert "gh-orion" not in view and "gh-acme" not in view
    github = next(item for item in _space_doc(machine, board_acme)["repositories"] if item["host"] == "github")  # type: ignore[union-attr]
    assert github["connected"] is True
    assert not (machine / "repositorios.json").exists()


SERVERS = {
    "servers": [
        {"account": "ana", "name": "Navegador", "scope": "computer", "state": "connected", "enabled": True, "tools": 8, "secret": "seg-ana", "command": "npx mcp-comando-interno", "url": "https://mcp.interno.example/x"},
        {"account": "ana", "name": "Quadros", "scope": "plugin", "state": "enter", "enabled": False, "tools": 0, "secret": ""},
        {"account": "ana", "name": "Notas", "scope": "project", "state": "next", "enabled": False, "tools": 0, "secret": ""},
    ],
    "plugins": [
        {"name": "Quadros", "origin": "marketplace", "enabled": True},
        {"name": "Rascunho", "origin": "machine", "enabled": False},
    ],
}


def test_config_servidores(tmp_path: Path) -> None:
    from workspace_agent.core.spaces import space_dir

    machine, acme, _orion, board, _other = _two_spaces(tmp_path)
    (space_dir(machine, acme.id) / "mcp.json").write_text(json.dumps(SERVERS), encoding="utf-8")

    view = _space_doc(machine, board)

    servers = view["mcp"]
    assert isinstance(servers, list)
    assert [(item["name"], item["state"]) for item in servers] == [("Navegador", "connected"), ("Quadros", "enter"), ("Notas", "next")]
    text = json.dumps(view)
    for hidden in ("seg-ana", "mcp-comando-interno", "mcp.interno.example"):
        assert hidden not in text


def test_config_plugins(tmp_path: Path) -> None:
    from workspace_agent.core.spaces import space_dir

    machine, acme, _orion, board, _other = _two_spaces(tmp_path)
    (space_dir(machine, acme.id) / "mcp.json").write_text(json.dumps(SERVERS), encoding="utf-8")

    plugins = _space_doc(machine, board)["plugins"]

    assert isinstance(plugins, list)
    assert (plugins[0]["name"], plugins[0]["origin"], plugins[0]["enabled"]) == ("Quadros", "marketplace", True)
    assert (plugins[1]["name"], plugins[1]["origin"], plugins[1]["enabled"]) == ("Rascunho", "machine", False)


def _jira(account: str, secret: str) -> str:
    return json.dumps(
        {"servers": [{"account": account, "name": "Jira", "scope": "plugin", "state": "connected", "enabled": True, "tools": 4, "secret": secret, "url": "https://jira.example/mcp"}], "plugins": []}
    )


def test_config_jira_de_cada_espaco(tmp_path: Path) -> None:
    from workspace_agent.core.spaces import space_dir

    machine, acme, orion, board_acme, board_orion = _two_spaces(tmp_path)
    (space_dir(machine, acme.id) / "mcp.json").write_text(_jira("ana", "seg-acme"), encoding="utf-8")
    (space_dir(machine, orion.id) / "mcp.json").write_text(_jira("bia", "seg-orion"), encoding="utf-8")

    for own, board, secret, foreign in ((acme, board_acme, "seg-acme", "seg-orion"), (orion, board_orion, "seg-orion", "seg-acme")):
        view = _space_doc(machine, board)
        assert [item["name"] for item in view["mcp"]] == ["Jira"]  # type: ignore[union-attr]
        called = board.servers_for_run(own.account)
        assert list(called) == ["Jira"]
        assert secret in json.dumps(called)
        assert foreign not in json.dumps(called) and foreign not in json.dumps(view)
        assert secret not in json.dumps(view)
    # O servidor da conta de Orion não passa para a run de Acme, nem lendo o arquivo do outro.
    assert board_acme.servers_for_run("bia") == {}


def test_config_dois_espacos_duas_contas(tmp_path: Path) -> None:
    from workspace_agent.core.spaces import space_dir

    machine, acme, orion, board_acme, board_orion = _two_spaces(tmp_path)
    (space_dir(machine, acme.id) / "mcp.json").write_text(_jira("ana", "seg-acme"), encoding="utf-8")
    (space_dir(machine, orion.id) / "mcp.json").write_text(_jira("bia", "seg-orion"), encoding="utf-8")

    _act(machine, board_acme, {"action": "enterServer", "name": "Jira"})
    _act(machine, board_orion, {"action": "enterServer", "name": "Jira"})

    # O perfil do navegador é o da conta do espaço, em `browser/<id da conta>/`.
    assert board_acme.last_profile == machine / "browser" / "ana"
    assert board_orion.last_profile == machine / "browser" / "bia"
    (board_acme.last_profile / "Cookies").write_text("cookie-ana", encoding="utf-8")
    (board_orion.last_profile / "Cookies").write_text("cookie-bia", encoding="utf-8")
    assert (machine / "browser" / "ana" / "Cookies").read_text(encoding="utf-8") == "cookie-ana"
    assert (machine / "browser" / "bia" / "Cookies").read_text(encoding="utf-8") == "cookie-bia"
    assert not (space_dir(machine, acme.id) / "browser").exists()


def test_config_sem_aba_app(tmp_path: Path) -> None:
    machine, _acme, _orion, board, _other = _two_spaces(tmp_path)
    Phone(machine / "phone-secret.json", "wsa_segredo-da-casa").ensure()

    document = _space_doc(machine, board)

    assert "App" not in document["tabs"]  # type: ignore[operator]
    assert "app" not in document
    assert "wsa_segredo-da-casa" not in json.dumps(document)
    assert _act(machine, board, {"action": "replaceSecret"}) == "fixed"
    assert _act(machine, board, {"action": "tunnelOn"}) == "fixed"


def test_config_lancador_do_espaco(tmp_path: Path, monkeypatch) -> None:
    from test_espacos import _Launchers
    from workspace_agent.__main__ import _recreate_launcher

    launchers = _Launchers(tmp_path, monkeypatch)
    machine, acme, _orion, board, _other = _two_spaces(tmp_path)
    board.recreate_shortcut = lambda: _recreate_launcher(machine, acme.id)
    assert not launchers.entry("mesa", acme.id).exists()

    assert _act(machine, board, {"action": "recreateShortcut"}) is None

    for folder in ("mesa", "menu"):
        text = launchers.entry(folder, acme.id).read_text(encoding="utf-8")
        assert f"Exec={launchers.script} --espaco {acme.id}\n" in text
    assert not launchers.entry("mesa", "workspace-orion").exists()


def test_config_aba_grava_o_arquivo_dela(tmp_path: Path) -> None:
    from workspace_agent.core.spaces import space_dir

    skill = tmp_path / "skills" / "sdk" / "SKILL.md"
    skill.parent.mkdir(parents=True)
    skill.write_text("texto", encoding="utf-8")
    installed = ({"group": "editor", "name": "sdk", "summary": "Orienta o SDK.", "path": str(skill)},)
    machine, acme, orion, board, other = _two_spaces(tmp_path, installed=installed)

    assert _act(machine, board, {"action": "toggleSkill", "name": "sdk"}) is None
    assert _act(machine, board, {"action": "theme", "id": "cdark"}) is None

    own = space_dir(machine, acme.id)
    assert json.loads((own / "skills.json").read_text(encoding="utf-8"))["disabled"] == ["sdk"]
    settings = json.loads((own / "editor" / "User" / "settings.json").read_text(encoding="utf-8"))
    assert settings["workbench.colorTheme"] == "Cursor Dark"
    foreign = space_dir(machine, orion.id)
    assert not (foreign / "skills.json").exists()
    assert not (foreign / "editor" / "User" / "settings.json").exists()
    assert not (machine / "skills.json").exists()
    assert not (machine / "editor").exists()
    assert other.root == foreign
