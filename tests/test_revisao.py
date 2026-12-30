"""Revisão da janela. Sem rede e sem a chave no documento."""

import json
import subprocess
from pathlib import Path

import pytest

from conftest import space_scope
from workspace_agent.agent.chat import thread_view
from workspace_agent.agent.runs import Runs
from workspace_agent.agent.worktrees import Worktrees
from workspace_agent.core.domain import Catalog, Folder, KeyGate, RunLine
from workspace_agent.core.folders import Folders
from workspace_agent.core.journal import Journal
from workspace_agent.desktop.window import default_code_oss
from workspace_agent.network.phone import Phone
from workspace_agent.network.tunnel import Tunnel
from workspace_agent.space.editor_settings import EditorSettings
from workspace_agent.space.http import _hide
from workspace_agent.tools.gallery import gallery_view, search_url

ROOT = Path(__file__).resolve().parents[1]
CODE = default_code_oss()
EXTENSION = ROOT / "editor-extension"
PAGE = (EXTENSION / "extensoes.html").read_text(encoding="utf-8")
CHAT = (EXTENSION / "chat.html").read_text(encoding="utf-8")
SETTINGS = (EXTENSION / "configuracoes.html").read_text(encoding="utf-8")
SOURCE = (EXTENSION / "extension.js").read_text(encoding="utf-8")


def _compiled(path: str) -> str:
    """O JavaScript compilado do fork. Num clone sem ele, o teste é pulado."""
    source = CODE / "out/vs/workbench" / path
    if not source.is_file():
        pytest.skip("sem o editor compilado")
    return source.read_text(encoding="utf-8")


class _Gallery:
    def __init__(self) -> None:
        self.urls: list[str] = []

    def get_json(self, url: str) -> dict[str, object]:
        self.urls.append(url)
        if "marketplace.visualstudio.com" in url:
            raise AssertionError(url)
        return {
            "extensions": [
                {
                    "namespace": "pkief",
                    "name": "material-icon-theme",
                    "displayName": "Material Icon Theme",
                    "description": "Pinta a árvore.",
                    "files": {"icon": "https://open-vsx.org/api/pkief/material-icon-theme/file/icon.png"},
                }
            ]
        }

    def get_bytes(self, url: str) -> bytes:
        self.urls.append(url)
        return b""


def _git(repo: Path) -> None:
    repo.mkdir()
    subprocess.run(["git", "init"], cwd=repo, check=True, capture_output=True)
    subprocess.run(["git", "config", "user.email", "a@b.c"], cwd=repo, check=True)
    subprocess.run(["git", "config", "user.name", "pessoa"], cwd=repo, check=True)
    (repo / "leia.txt").write_text("oi\n", encoding="utf-8")
    subprocess.run(["git", "add", "leia.txt"], cwd=repo, check=True)
    subprocess.run(["git", "commit", "-m", "inicio"], cwd=repo, check=True, capture_output=True)


def _setup(repo: Path) -> None:
    folder = repo / ".cursor"
    folder.mkdir()
    (folder / "worktrees.json").write_text(
        json.dumps(
            {
                "setup-worktree": ["echo generico > generico.txt"],
                "setup-worktree-unix": ["echo unix > unix.txt"],
                "setup-worktree-windows": ["echo win > win.txt"],
            }
        ),
        encoding="utf-8",
    )


def test_checkout_stays_out_of_the_main_folder_until_apply(tmp_path: Path) -> None:
    repo = tmp_path / "app"
    _git(repo)
    _setup(repo)
    other = tmp_path / "outra"
    _git(other)
    trees = Worktrees(tmp_path / "casa")
    opened = trees.ensure(str(repo))
    assert len(opened) == 1
    checkout = Path(opened[0]["path"])
    assert checkout.is_dir()
    assert repo.resolve() not in checkout.resolve().parents
    assert (repo / "leia.txt").read_text(encoding="utf-8") == "oi\n"
    assert not (repo / "novo.txt").exists()
    (checkout / "novo.txt").write_text("vindo\n", encoding="utf-8")
    assert not (repo / "novo.txt").exists()
    assert trees.apply_to_main(str(repo), str(checkout)) is True
    assert (repo / "novo.txt").read_text(encoding="utf-8") == "vindo\n"
    assert (checkout / "unix.txt").is_file()
    assert not (checkout / "win.txt").exists()
    assert trees.last_keys == ("setup-worktree", "setup-worktree-unix", "setup-worktree-windows")
    assert trees.rows(str(other)) == []
    assert trees.delete(str(repo), str(checkout)) is True
    assert not checkout.exists()
    assert (repo / "leia.txt").is_file()


def test_files_and_source_control_fill_the_half_and_files_open_in_the_viewer() -> None:
    shell_js = _compiled("contrib/workspaceAgent/browser/shell.contribution.js")
    manifest = json.loads((EXTENSION / "package.json").read_text(encoding="utf-8"))
    rail = [item["id"] for item in manifest["contributes"]["viewsContainers"]["activitybar"]]
    assert "wa-visualizador" in rail
    assert "wa-worktree" not in rail
    assert not (EXTENSION / "worktree.html").exists()
    assert "workbench.view.scm" in SOURCE
    assert "workbench.view.extension.wa-visualizador" in SOURCE
    assert 'const SCM = "workbench.view.scm"' in shell_js
    assert 'const VIEWER = "workbench.view.extension.wa-visualizador"' in shell_js
    assert "onWillOpenEditor" in shell_js
    assert "this.layout.setPartHidden(!viewer, Parts.EDITOR_PART)" in shell_js
    assert "this.layout.setPartHidden(false, Parts.SIDEBAR_PART)" in shell_js
    assert "markViewerRail" in shell_js
    assert "placeRail" in shell_js
    assert "position: fixed" in shell_js
    assert "justify-content: center" in shell_js
    assert 'workbench.activityBar.location", "top"' in shell_js
    assert "wa-viewer-rail" in shell_js
    assert "width: leftWidth, height: editor.height" in shell_js
    # placeRail reagenda se o editor ainda não tem largura
    assert "attempt" in shell_js
    assert "visibility: visible" in shell_js
    SIDEBAR_JS = (
        CODE / "out/vs/workbench/browser/parts/sidebar/sidebarPart.js"
    ).read_text(encoding="utf-8")
    assert "wa-viewer-rail" in SIDEBAR_JS
    assert "--wa-left-px" in SIDEBAR_JS
    PANE_JS = (
        CODE / "out/vs/workbench/browser/parts/paneCompositePart.js"
    ).read_text(encoding="utf-8")
    assert "wa-viewer-rail" in PANE_JS
    assert "widthForBar" in PANE_JS


def test_worktree_finds_git_in_subfolders(tmp_path: Path) -> None:
    parent = tmp_path / "projetos"
    parent.mkdir()
    first = parent / "loja-api"
    second = parent / "times" / "estoque"
    _git(first)
    second.parent.mkdir(parents=True)
    _git(second)
    trees = Worktrees(tmp_path / "casa")
    repos = trees.repos(str(parent))
    assert [item["relative"] for item in repos] == ["loja-api", "times/estoque"]
    assert trees.ambiguous(str(parent)) is True
    assert trees.open_for_chat(str(parent)) == ""
    checkout = trees.open_for_chat(str(parent), "loja-api")
    assert checkout
    assert Path(checkout).is_dir()
    assert first.resolve() not in Path(checkout).resolve().parents
    alone = tmp_path / "sozinho"
    alone.mkdir()
    nested = alone / "app"
    _git(nested)
    assert trees.ambiguous(str(alone)) is False
    opened = trees.ensure(str(alone))
    assert len(opened) == 1
    assert opened[0]["folder"] == str(nested)


def test_chat_commands_move_the_conversation_into_the_checkout(tmp_path: Path) -> None:
    repo = tmp_path / "app"
    _git(repo)
    trees = Worktrees(tmp_path / "casa")
    runs = Runs(
        space_scope(Folder("app", str(repo))),
        KeyGate(),
        lambda: None,
        lambda _path: True,
        object(),
    )
    runs.worktrees = trees

    class _Model:
        id = "composer-2"

    class _Auto:
        id = "auto"

    runs.read_models = lambda: [_Auto(), _Model()]
    view = runs.editor_act({"action": "send", "text": "/worktree"})
    assert "checkout" in view["threadHtml"]
    assert trees.rows(str(repo))
    main_before = (repo / "leia.txt").read_text(encoding="utf-8")
    runs.editor_act({"action": "send", "text": "/best-of-n"})
    assert len(trees.rows(str(repo))) >= 2
    runs.editor_act({"action": "send", "text": "/apply-worktree"})
    assert (repo / "leia.txt").read_text(encoding="utf-8") == main_before
    runs.editor_act({"action": "send", "text": "/delete-worktree"})
    assert "removido" in runs.editor_document()["threadHtml"]


def test_extension_icon_is_the_open_vsx_image(tmp_path: Path) -> None:
    client = _Gallery()
    shown = gallery_view(tmp_path / "extensions", client, {"action": "search", "query": "tema"})
    item = shown["recommended"][0]
    assert item["icon"] == "https://open-vsx.org/api/pkief/material-icon-theme/file/icon.png"
    assert item["icon"].startswith("https://open-vsx.org/")
    assert "marketplace.visualstudio.com" not in "".join(client.urls)
    assert search_url("tema") in client.urls
    assert "<img" in PAGE
    assert "escapeText(item.mark)" not in PAGE
    assert "Buscar extensões no Open VSX" in PAGE


def test_title_search_and_folder_path(tmp_path: Path) -> None:
    search_js = _compiled("contrib/search/browser/searchQuickAccess.contribution.js")
    title_js = _compiled("browser/parts/titlebar/windowTitle.js")
    shell_js = _compiled("contrib/workspaceAgent/browser/shell.contribution.js")
    folder = tmp_path / "app"
    folder.mkdir()
    from workspace_agent.core.domain import Space, scope_of

    assert scope_of(Space("app", "App", "ana", (Folder("app", str(folder)),))).main.path == str(folder)
    assert "Pesquisar arquivos por nome" in search_js
    assert "Search files by name" not in search_js
    decorations = title_js[title_js.find("getTitleDecorations") : title_js.find("updateProperties")]
    assert "isExtensionDevelopment" not in decorations
    assert 'chat.agentsControl.enabled", "hidden"' in shell_js


def test_shell_boots_with_cover_and_early_settings() -> None:
    shell_js = _compiled("contrib/workspaceAgent/browser/shell.contribution.js")
    assert "wa-booting" in shell_js
    assert "beginBootCover" in shell_js
    assert "endBootCover" in shell_js
    assert "applySettings" in shell_js
    assert "WorkbenchPhase.BlockRestore" in shell_js
    assert "setTimeout(() => this.arrange(), 300)" not in shell_js
    assert "wa-boot-spin" in shell_js
    assert "4.5vmin" in shell_js
    assert "html.wa-booting::after" in shell_js


def test_terminal_tab_stays_open_when_last_instance_closes() -> None:
    shell_js = _compiled("contrib/workspaceAgent/browser/shell.contribution.js")
    assert 'terminal.integrated.hideOnLastClosed", false' in shell_js
    assert "ensureTerminalAlive" in shell_js
    assert "onDidChangeInstances" in shell_js
    from workspace_agent.core.copy_store import WINDOW_SETTINGS

    assert WINDOW_SETTINGS["terminal.integrated.hideOnLastClosed"] is False


def test_native_extensions_view_is_hidden_for_open_vsx() -> None:
    shell_js = _compiled("contrib/workspaceAgent/browser/shell.contribution.js")
    assert 'const NATIVE_EXTENSIONS = "workbench.view.extensions"' in shell_js
    assert "hideNativeExtensions" in shell_js
    assert "workbench.view.extension.wa-extensoes" in shell_js
    assert "ViewContainerLocation.Panel" in shell_js


def test_rail_pins_respect_saved_order_and_flags() -> None:
    shell_js = _compiled("contrib/workspaceAgent/browser/shell.contribution.js")
    assert "coreInsertIndex" in shell_js
    # Não força mais todos os itens como pinned:true na montagem da lista.
    assert "pinned: true,\n      visible: true,\n      order: index" not in shell_js
    # O item gravado passa inteiro: ordem, oculto e o que ainda não foi registrado.
    assert "const rail = stored.filter(" in shell_js


def test_ctrl_plus_minus_use_workbench_ui_zoom() -> None:
    shell_js = _compiled("contrib/workspaceAgent/browser/shell.contribution.js")
    """Ctrl+/− devem seguir o Cursor/VS Code: zoom de UI, não redimensionar a janela."""
    assert "workspaceAgent.zoomIn" not in shell_js
    assert "positionWindow" not in shell_js
    assert "applyWindowZoom" not in shell_js
    actions = (
        CODE / "src/vs/workbench/electron-browser/actions/windowActions.ts"
    ).read_text(encoding="utf-8")
    assert "workbench.action.zoomIn" in actions
    assert "setZoomLevel" in actions
    assert "workspaceAgent.zoomIn" not in actions
    assert "getZoomLevel(getActiveWindow()) + 1" in actions


def test_logs_list_the_newest_first_without_secrets() -> None:
    journal = Journal()
    journal.record("abriu", part="Processo")
    journal.record("chave sk-1234567890 e https://exemplo.trycloudflare.com/tunel", part="Run")
    hidden = ["sk-1234567890", "https://exemplo.trycloudflare.com/tunel"]
    newest = journal.entries()[0]
    assert newest.text.startswith("chave")
    cleaned = _hide(newest.text, hidden)
    assert "sk-1234567890" not in cleaned
    assert "trycloudflare.com" not in cleaned
    assert "prompt" not in cleaned
    assert "/editor/logs" in (ROOT / "src/workspace_agent/space/http.py").read_text(encoding="utf-8")


def test_status_bar_is_blue_and_problems_open_on_the_left() -> None:
    theme_js = _compiled("common/theme.js")
    shell_js = _compiled("contrib/workspaceAgent/browser/shell.contribution.js")
    assert '"statusBar.noFolderBackground"' in theme_js
    start = theme_js.find("statusBar.noFolderBackground")
    assert "#007ACC" in theme_js[start : start + 120]
    assert "#68217A" not in theme_js[start : start + 120]
    assert "id === PROBLEMS" in shell_js
    assert "ViewContainerLocation.Sidebar" in shell_js
    shell = json.loads((EXTENSION / "shell.json").read_text(encoding="utf-8"))
    assert shell["statusPx"] == 22
    assert shell["statusColor"] == "#007ACC"


def test_modes_stay_closed_and_the_thread_shows_the_drawing_types() -> None:
    assert 'id="menu-modo" hidden' in CHAT
    assert "[hidden]" in CHAT
    assert "display: none !important" in CHAT
    assert "Edita arquivos e executa comandos." in CHAT
    assert "Planeja antes de alterar." in CHAT
    assert "Investiga com a execução." in CHAT
    assert "Responde sem editar." in CHAT
    assert 'id="modelo-home"' in CHAT
    assert 'id="modelo-panel"' in CHAT
    assert "width: calc(100% - 28px)" in CHAT
    view = thread_view(
        [
            RunLine("assistant", text="**pronto**"),
            RunLine("thinking", text="pensei"),
            RunLine("plan", text="plano", extra={"tasks": [{"text": "um", "state": "now"}]}),
            RunLine("question", text="qual?", extra={"options": ["a", "b"]}),
            RunLine("tool", name="read", text="leia.txt", state="completed"),
        ],
        "idle",
    )
    html = str(view["html"])
    assert "md" in html
    assert "think" in html
    assert "plano" in html
    assert "alternativa" in html
    assert "tool" in html
    assert "scrollbar-width: thin" in CHAT


def test_editor_bar_has_open_changes_without_the_collapse() -> None:
    shell_js = _compiled("contrib/workspaceAgent/browser/shell.contribution.js")
    assert "workspaceAgent.openChanges" in shell_js
    assert "Open Changes" in shell_js
    assert "workspaceAgent.toggleFilesTree" not in shell_js
    assert "workspaceAgent.filesTreeWidth" not in shell_js


def test_account_detail_has_the_key_block_without_the_key(tmp_path: Path) -> None:
    from workspace_agent.core.copy_store import put_account

    secret = "sk-conta-secreta-987654"
    put_account(tmp_path / "accounts.json", "ana", "Ana", "ana@example.com", secret)
    board = EditorSettings(tmp_path)
    board.accounts.detail_id = "ana"
    folders = Folders(Catalog(), tmp_path / "folders.json")
    phone = Phone(tmp_path / "phone.json")
    detail = board.document(folders, phone, None, Tunnel(lambda *_args: None))["detail"]
    assert isinstance(detail, dict)
    assert detail["key"]["visible"] is False
    assert detail["key"]["replace"] == "Trocar"
    assert "erase" not in detail["key"]
    assert secret not in json.dumps(detail)
    assert "Trocar" in SETTINGS
    assert "Apagar" in SETTINGS
    assert "Abrir a conta no Cursor" in SETTINGS


def test_personal_skill_is_created_and_disable_keeps_the_file(tmp_path: Path) -> None:
    board = EditorSettings(tmp_path, installed=())
    folders = Folders(Catalog(), tmp_path / "folders.json")
    phone = Phone(tmp_path / "phone.json")
    tunnel = Tunnel(lambda *_args: None)
    view = board.document(folders, phone, None, tunnel)["skills"]
    assert isinstance(view, dict)
    labels = [group["label"] for group in view["groups"]]
    assert labels == ["Cursor", "Plugin", "Agente", "Suas"]
    assert view["personalEmpty"] is True
    board.apply(
        {"action": "addSkill", "name": "minha"},
        folders=folders,
        phone=phone,
        tunnel=tunnel,
        pick=lambda: None,
    )
    skill = tmp_path / "pessoal" / "minha" / "SKILL.md"
    assert skill.is_file()
    board.apply(
        {"action": "toggleSkill", "name": "minha"},
        folders=folders,
        phone=phone,
        tunnel=tunnel,
        pick=lambda: None,
    )
    assert skill.is_file()
    added = board.document(folders, phone, None, tunnel)["skills"]
    assert isinstance(added, dict)
    personal = next(group for group in added["groups"] if group["id"] == "personal")
    assert personal["items"][0]["enabled"] is False


def test_skill_summary_reads_the_folded_description() -> None:
    from workspace_agent.space.settings.skills import _skill_summary

    text = "---\nname: automate\ndescription: >-\n  Cria automações.\n  Segunda linha.\n---\n"
    assert _skill_summary(text) == "Cria automações"
    assert _skill_summary("---\ndescription: |\n  Linha um\n---\n") == "Linha um"


def test_skills_start_on_and_group_by_plugin(tmp_path: Path) -> None:
    (tmp_path / "skills.json").write_text('{"enabled": []}', encoding="utf-8")
    installed = (
        {"group": "editor", "name": "sdk", "summary": "Orienta o SDK", "path": ""},
        {"group": "atlassian", "name": "triage-issue", "summary": "Tria", "path": ""},
        {"group": "agent", "name": "reverse", "summary": "Reverte", "path": ""},
    )
    board = EditorSettings(tmp_path, installed=installed)
    folders = Folders(Catalog(), tmp_path / "folders.json")
    view = board.document(folders, Phone(tmp_path / "phone.json"), None, Tunnel(lambda *_args: None))["skills"]
    assert isinstance(view, dict)
    assert [group["label"] for group in view["groups"]] == ["Cursor", "Plugin Atlassian", "Agente", "Suas"]
    assert all(item["enabled"] for group in view["groups"] for item in group["items"])


def test_window_settings_are_written_on_every_launch(tmp_path: Path) -> None:
    from workspace_agent.core.copy_store import WINDOW_SETTINGS, ensure_editor_dir

    settings = tmp_path / "User" / "settings.json"
    settings.parent.mkdir(parents=True)
    settings.write_text('{"workbench.iconTheme": "vs-seti"}', encoding="utf-8")
    ensure_editor_dir(tmp_path)
    saved = json.loads(settings.read_text(encoding="utf-8"))
    assert saved["workbench.iconTheme"] == "vs-seti"
    assert saved["workbench.navigationControl.enabled"] is False
    assert saved["workbench.layoutControl.enabled"] is False
    assert saved["chat.disableAIFeatures"] is True
    assert set(WINDOW_SETTINGS) <= set(saved)


def test_window_settings_keep_the_user_watcher_exclude(tmp_path: Path) -> None:
    from workspace_agent.core.copy_store import ensure_editor_dir

    settings = tmp_path / "User" / "settings.json"
    settings.parent.mkdir(parents=True)
    mine = {"**/dist/**": True, "**/node_modules/**": False}
    settings.write_text(json.dumps({"files.watcherExclude": mine}), encoding="utf-8")
    ensure_editor_dir(tmp_path)
    saved = json.loads(settings.read_text(encoding="utf-8"))
    assert saved["files.watcherExclude"] == {**mine, "**/.venv/**": True}


def test_shell_trims_titles_files_and_status_bar() -> None:
    shell_js = _compiled("contrib/workspaceAgent/browser/shell.contribution.js")
    assert "wa-untitled" in shell_js
    assert ".part.auxiliarybar > .title" in shell_js
    assert ".part.sidebar.wa-untitled > .title" in shell_js
    aux = (CODE / "out/vs/workbench/browser/parts/auxiliarybar/auxiliaryBarPart.js").read_text(encoding="utf-8")
    assert "titleHeight: () => 0" in aux
    assert '"outline"' in shell_js and '"timeline"' in shell_js
    for entry in ("status.host", "chat.statusBarEntry", "status.windowZoom", "status.notifications"):
        assert entry in shell_js
    assert "Pedido</label>" in CHAT and 'class="off"' in CHAT
    assert ".codehead" in CHAT


def test_cursor_themes_ship_with_the_extension() -> None:
    manifest = json.loads((EXTENSION / "package.json").read_text(encoding="utf-8"))
    themes = {item["label"]: item for item in manifest["contributes"]["themes"]}
    assert themes["Cursor Dark"]["uiTheme"] == "vs-dark"
    assert themes["Cursor Light"]["uiTheme"] == "vs"
    dark = json.loads((EXTENSION / themes["Cursor Dark"]["path"]).read_text(encoding="utf-8"))
    light = json.loads((EXTENSION / themes["Cursor Light"]["path"]).read_text(encoding="utf-8"))
    assert dark["colors"]["editor.background"] == "#191919"
    assert dark["colors"]["sideBar.background"] == "#141414"
    assert light["colors"]["editor.background"] == "#ffffff"
    assert light["colors"]["sideBar.background"] == "#fcfcfc"
    for theme in (dark, light):
        assert (EXTENSION / "themes" / theme["include"]).is_file()
    for page in ("chat.html", "configuracoes.html", "extensoes.html", "logs.html"):
        html = (EXTENSION / page).read_text(encoding="utf-8")
        assert 'body[data-vscode-theme-id="Cursor Light"]' in html
        assert 'body[data-vscode-theme-id="Cursor Dark"]' in html


def test_dark_plus_colors_are_scoped_and_the_old_name_moves(tmp_path: Path) -> None:
    from workspace_agent.core.copy_store import ensure_editor_dir

    settings = tmp_path / "User" / "settings.json"
    settings.parent.mkdir(parents=True)
    settings.write_text(
        json.dumps(
            {
                "workbench.colorTheme": "Default Dark+",
                "workbench.colorCustomizations": {"statusBar.background": "#007ACC", "minha.cor": "#123456"},
            }
        ),
        encoding="utf-8",
    )
    ensure_editor_dir(tmp_path)
    saved = json.loads(settings.read_text(encoding="utf-8"))
    custom = saved["workbench.colorCustomizations"]
    assert saved["workbench.colorTheme"] == "Dark+"
    assert "statusBar.background" not in custom
    assert custom["minha.cor"] == "#123456"
    assert custom["[Dark+]"]["statusBar.background"] == "#007ACC"
    assert custom["[Dark+]"]["sideBar.border"] == "#3C3C3C"


def test_theme_reads_the_old_name_and_none_clears_the_icons(tmp_path: Path) -> None:
    settings = tmp_path / "editor" / "User" / "settings.json"
    settings.parent.mkdir(parents=True)
    settings.write_text('{"workbench.colorTheme": "Default Dark+"}', encoding="utf-8")
    board = EditorSettings(tmp_path)
    folders = Folders(Catalog(), tmp_path / "folders.json")
    phone = Phone(tmp_path / "phone.json")
    tunnel = Tunnel(lambda *_args: None)
    theme = board.document(folders, phone, None, tunnel)["themes"]
    assert theme["current"] == "darkplus"
    assert theme["colorTheme"] == "Dark+"
    board.apply(
        {"action": "fileIcon", "name": "None"},
        folders=folders,
        phone=phone,
        tunnel=tunnel,
        pick=lambda: None,
    )
    saved = json.loads(settings.read_text(encoding="utf-8"))
    assert saved["workbench.iconTheme"] is None
    assert board.document(folders, phone, None, tunnel)["themes"]["fileIcon"] == "None"
    assert 'theme.fileIconId || null' in SOURCE


def test_packaged_icon_theme_comes_from_open_vsx(tmp_path: Path) -> None:
    from workspace_agent.space.http import Listener

    class Client:
        def __init__(self) -> None:
            self.urls: list[str] = []

        def get_json(self, url: str) -> dict[str, object]:
            self.urls.append(url)
            return {"files": {"download": "https://open-vsx.org/api/PKief/material-icon-theme/1/file/x.vsix"}}

        def get_bytes(self, url: str) -> bytes:
            self.urls.append(url)
            return b"PK-vsix"

    listener = Listener.__new__(Listener)
    listener.editor_settings = EditorSettings(tmp_path)
    listener.extensions_dir = listener.editor_settings.extensions_dir
    listener.gallery_client = Client()
    listener.journal = Journal()
    package = listener._icon_package({"action": "fileIcon", "name": "Material Icon Theme"})
    assert package.endswith("PKief.material-icon-theme.vsix")
    assert Path(package).read_bytes() == b"PK-vsix"
    assert all(url.startswith("https://open-vsx.org/") for url in listener.gallery_client.urls)
    assert listener._icon_package({"action": "fileIcon", "name": "Seti (Cursor)"}) == ""
    assert "workbench.extensions.installExtension" in SOURCE
    assert "workbench.extensions.uninstallExtension" in SOURCE


def test_usage_reads_the_period_like_the_cursor_dashboard() -> None:
    from datetime import datetime, timezone

    from workspace_agent.accounts.usage import read_period

    calls: list[tuple[str, str]] = []

    def post(path: str, token: str) -> dict[str, object]:
        calls.append((path, token))
        if path.endswith("exchange_user_api_key"):
            return {"accessToken": "tok"}
        if path.endswith("GetCurrentPeriodUsage"):
            return {
                "billingCycleStart": "1796240470000",
                "billingCycleEnd": "1798918870000",
                "planUsage": {"autoPercentUsed": 93.38, "apiPercentUsed": 100},
                "spendLimitUsage": {"individualLimit": 2000, "individualUsed": 716},
                "autoBucketModels": ["default", "grok-4.7"],
            }
        return {"planInfo": {"planName": "Pro", "price": "$20/mo", "billingCycleEnd": "1798918870000"}}

    shaped = read_period("crsr_x", post, today=datetime(2026, 12, 13, tzinfo=timezone.utc))
    assert shaped is not None
    assert calls[0] == ("/auth/exchange_user_api_key", "crsr_x")
    assert all(token == "tok" for _path, token in calls[1:])
    assert shaped["plan"] == "Pro" and shaped["price"] == "$20/mo"
    assert shaped["auto"] == 93 and shaped["other"] == 100
    assert shaped["autoLabel"] == "dos modelos Grok"
    assert shaped["renews"] == "2 de jan. de 2027"
    assert shaped["onDemand"] == {"spent": "7.16", "limit": "20.00", "period": "2 de dez. de 2026 – 13 de dez. de 2026"}
    assert "crsr_x" not in json.dumps(shaped)
    assert read_period("", post) is None


def test_usage_loads_in_the_background_and_the_detail_shows_it(tmp_path: Path) -> None:
    from workspace_agent.core.copy_store import put_account
    from workspace_agent.accounts.usage import PeriodCache

    put_account(tmp_path / "accounts.json", "ana", "Ana", "ana@example.com", "crsr_ana")
    queued: list = []
    board = EditorSettings(tmp_path)
    board.usage = PeriodCache(board.key_of, read=lambda key: {"auto": 50, "other": 10, "limited": True, "seen": key}, background=queued.append)
    board.accounts.detail_id = "ana"
    folders = Folders(Catalog(), tmp_path / "folders.json")
    phone = Phone(tmp_path / "phone.json")
    first = board.document(folders, phone, None, Tunnel(lambda *_args: None))
    assert first["detail"]["usage"]["loading"] is True
    assert first["pending"] is True
    queued.pop()()
    second = board.document(folders, phone, None, Tunnel(lambda *_args: None))
    assert second["detail"]["usage"]["auto"] == 50
    assert second["detail"]["usage"]["loading"] is False
    assert "crsr_ana" not in json.dumps(second)
    page = (EXTENSION / "configuracoes.html").read_text(encoding="utf-8")
    assert 'class="giro"' in page
    assert "Lendo o consumo da conta" in page
    assert "Uso sob demanda" in page and "Visão geral" in page


def test_saved_color_theme_wins_over_the_extension_under_development() -> None:
    service = _compiled("services/themes/browser/workbenchThemeService.js")
    start = service.find("const initializeColorTheme = async")
    block = service[start : service.find("const initializeFileIconTheme", start)]
    assert start >= 0
    assert "findThemeByExtensionLocation" not in block
    assert "this.settings.colorTheme" in block
