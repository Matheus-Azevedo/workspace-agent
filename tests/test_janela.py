"""Cenários da janela do editor. Sem rede e sem o binário do Code-OSS."""

import json
import os
import socket
from pathlib import Path

from workspace_agent.__main__ import editor_has_left, start, stop
from workspace_agent.copy_store import (
    adopted_key_path,
    data_home,
    ensure_profile,
    erase,
    persist_copy,
    put_account,
    relogin,
    servers_for_run,
    sign_out,
)
from workspace_agent.domain import Catalog, Folder, RunLine
from workspace_agent.editor_shell import (
    Chrome,
    apply_line,
    chat_mounted,
    checkout_marks,
    command_list,
    contract,
    files_of,
    host_of,
    line_label,
    on_close,
    on_maximize,
    on_minimize,
    on_reopen,
    open_search,
    show_pane,
    status_visible,
    title_field_px,
    title_visible,
    zoom_to,
)
from workspace_agent.folders import load_catalog, save_catalog
from workspace_agent.keys import read_platform_key, write_key

ROOT = Path(__file__).resolve().parents[1]
EXTENSION = ROOT / "editor-extension"


def _exchange(host: str, port: int, raw: bytes) -> tuple[int, str]:
    with socket.create_connection((host, port), timeout=2) as conn:
        conn.sendall(raw)
        data = b""
        while True:
            chunk = conn.recv(4096)
            if not chunk:
                break
            data += chunk
    head, _, body = data.partition(b"\r\n\r\n")
    status = int(head.split(b" ", 2)[1])
    return status, body.decode("utf-8")


def _up(tmp_path: Path, *, which=None, launch=None, profile: Path | None = None):
    calls: list[list[str]] = []

    def record(args: list[str]) -> object:
        calls.append(list(args))
        return None

    return calls, start(
        launch=launch or record,
        which=which or (lambda _name: None),
        profile_dir=profile if profile is not None else tmp_path / "editor",
        folders_path=tmp_path / "folders.json",
        pick=lambda: None,
        key_path=tmp_path / "accounts.json",
        phone_path=tmp_path / "phone-secret.json",
        home=("127.0.0.1", 0),
    )


def test_contract_matches_the_design() -> None:
    colors = contract()["colors"]
    assert isinstance(colors, dict)
    assert colors["editor"] == "#1E1E1E"
    assert colors["title"] == "#3C3C3C"
    assert colors["tree"] == "#252526"
    assert colors["text"] == "#CCCCCC"
    assert colors["code"] == "#D4D4D4"
    assert colors["selection"] == "#04395E"
    assert colors["status"] == "#007ACC"
    assert colors["keyword"] == "#569CD6"
    assert colors["function"] == "#DCDCAA"
    assert colors["border"] == "#454545"
    assert colors["rail"] == "#333333"
    assert contract()["problemsEmpty"] == "Nenhum problema foi detectado no workspace."


def test_phone_reads_memory_not_the_file(tmp_path: Path) -> None:
    _calls, running = _up(tmp_path)
    try:
        assert running.home is not None
        (tmp_path / "conversations.json").write_text(
            '{"conversations":[{"agentId":"MARCA-DISCO"}]}',
            encoding="utf-8",
        )
        running.runs.board.record("agente-memoria", "run-1", "finished", "pasta")
        secret = running.home.phone.secret or ""
        raw = (
            "GET /conversas HTTP/1.1\r\nHost: 127.0.0.1\r\n"
            f"Authorization: Bearer {secret}\r\nConnection: close\r\n\r\n"
        ).encode()
        status, body = _exchange(running.home.host, running.home.port, raw)
    finally:
        stop(running)

    assert status == 200
    assert "agente-memoria" in body
    assert "MARCA-DISCO" not in body


def test_root_is_not_the_chat(tmp_path: Path) -> None:
    _calls, running = _up(tmp_path)
    try:
        status, body = _exchange(
            running.listener.host,
            running.listener.port,
            b"GET / HTTP/1.1\r\nHost: 127.0.0.1\r\nConnection: close\r\n\r\n",
        )
    finally:
        stop(running)

    assert status == 200
    assert "workspace-agent" in body.lower()
    assert "data-thread" not in body
    assert "Pedir uma continuação" not in body


def test_launch_is_code_oss_without_the_marketplace(tmp_path: Path) -> None:
    def which(name: str) -> str | None:
        if name == "code-oss":
            return "/usr/bin/code-oss"
        return None

    calls, running = _up(tmp_path, which=which)
    try:
        args = calls[0]
        joined = " ".join(args)
        assert args[0] == "/usr/bin/code-oss"
        assert f"--user-data-dir={tmp_path / 'editor'}" in args
        assert any(arg.startswith("--extensionDevelopmentPath=") for arg in args)
        assert "--app=" not in joined
        assert "marketplace.visualstudio.com" not in joined
        assert "google-chrome" not in joined
        settings = json.loads((tmp_path / "editor" / "User" / "settings.json").read_text(encoding="utf-8"))
    finally:
        stop(running)

    assert settings["workbench.colorTheme"] == "Dark+"
    custom = settings["workbench.colorCustomizations"]["[Dark+]"]
    assert custom["statusBar.background"] == "#007ACC"
    assert custom["list.activeSelectionBackground"] == "#04395E"
    assert custom["activityBar.background"] == "#333333"
    assert custom["activityBarTop.background"] == "#333333"
    assert host_of("arquivos") == "workbench"
    assert host_of("terminal") == "workbench"
    manifest = json.loads((EXTENSION / "package.json").read_text(encoding="utf-8"))
    assert "customEditors" not in manifest["contributes"]
    assert "statusBarItems" not in manifest["contributes"]


def test_editor_exit_counts_as_closed(tmp_path: Path) -> None:
    class Gone:
        def poll(self) -> int:
            return 0

    class Alive:
        def poll(self) -> None:
            return None

    def which(name: str) -> str | None:
        return "/usr/bin/code-oss" if name == "code-oss" else None

    _calls, running = _up(tmp_path, which=which, launch=lambda _args: Gone())
    try:
        assert editor_has_left(running.editor) is True
        assert editor_has_left(Alive()) is False
        assert editor_has_left(None) is False
    finally:
        stop(running)

    assert (tmp_path / "editor").is_dir()


def test_pane_switch_keeps_the_chat() -> None:
    chrome = Chrome("pasta")
    chrome.pane = "terminal"
    show_pane(chrome, "configuracoes")
    assert chrome.pane == "configuracoes"
    assert chat_mounted(chrome) is True
    show_pane(chrome, "problemas")
    assert chrome.pane == "problemas"
    assert chat_mounted(chrome) is True


def test_rail_order_and_colors() -> None:
    data = contract()
    assert data["railPx"] == 48
    assert data["railColor"] == "#333333"
    assert data["panes"] == [
        "arquivos",
        "visualizador",
        "source-control",
        "terminal",
        "logs",
        "extensoes",
        "configuracoes",
    ]
    assert data["statusPx"] == 22
    assert data["statusColor"] == "#007ACC"
    manifest = json.loads((EXTENSION / "package.json").read_text(encoding="utf-8"))
    titles = [item["title"] for item in manifest["contributes"]["viewsContainers"]["activitybar"]]
    assert titles[-1] == "Configurações"
    assert data["extensionSections"] == ["Instaladas", "Recomendadas"]
    source = (EXTENSION / "extension.js").read_text(encoding="utf-8")
    page = (EXTENSION / "extensoes.html").read_text(encoding="utf-8")
    assert "INSTALADAS" in page
    assert "RECOMENDADAS" in page
    assert "Buscar extensões no Open VSX" in page
    assert "workbench.actions.view.problems" in source
    assert "workbench.action.gotoLine" in source
    assert "workbench.view.explorer" in source
    assert "workbench.action.terminal.focus" in source
    assert "loja-api" not in source
    assert "https://open-vsx.org" not in source
    assert "marketplace.visualstudio.com" not in source


def test_zoom_returns_to_one_and_stays_in_range() -> None:
    assert zoom_to(1.1, "0") == 1
    assert zoom_to(1, "+") == 1.1
    assert zoom_to(1, "-") == 0.9
    assert zoom_to(0.5, "-") == 0.5
    assert zoom_to(2, "+") == 2
    source = (EXTENSION / "extension.js").read_text(encoding="utf-8")
    assert "shell.zoomMin" in source
    assert "shell.zoomMax" in source


def test_status_checkout_line_and_commands() -> None:
    marks = checkout_marks(("main", "dev"), "main")
    assert marks == (("main", True), ("dev", False))
    chrome = Chrome()
    assert apply_line(chrome, "4:2") is True
    assert line_label(chrome) == "Ln 4, Col 2"
    assert command_list() == (
        "Arquivos",
        "Visualizador",
        "Source Control",
        "Terminal",
        "Logs",
        "Extensões",
        "Configurações",
        "Problemas",
        "Ir para a linha",
    )
    manifest = json.loads((EXTENSION / "package.json").read_text(encoding="utf-8"))
    titles = [item["title"] for item in manifest["contributes"]["commands"]]
    for name in command_list():
        assert name in titles


def test_search_keeps_the_title_height_and_lists_the_folder() -> None:
    chrome = Chrome("loja")
    open_search(chrome)
    assert chrome.search_open is True
    assert title_field_px() == 22
    tree = {"loja": ("health.ts", "app.ts"), "outra": ("estoque.ts",)}
    assert files_of("loja", tree) == ("health.ts", "app.ts")


def test_window_controls_keep_the_folder() -> None:
    chrome = Chrome("/tmp/projeto")
    chrome.zoom = 1.4
    on_minimize(chrome)
    assert chrome.minimized is True
    assert chrome.closed is False
    assert title_visible(chrome) is False
    assert status_visible(chrome) is False
    on_maximize(chrome)
    on_maximize(chrome)
    assert chrome.maximized is False
    assert chrome.zoom == 1.4
    on_close(chrome)
    assert chrome.closed is True
    on_reopen(chrome)
    assert chrome.folder == "/tmp/projeto"
    assert chrome.closed is False
    assert title_visible(chrome) is True


def test_chosen_folder_is_reopened(tmp_path: Path) -> None:
    folder = tmp_path / "app"
    folder.mkdir()
    path = tmp_path / "folders.json"
    save_catalog(path, Catalog((Folder("App", str(folder)),), str(folder)))
    loaded = load_catalog(path)
    assert loaded.chosen == str(folder)

    def which(name: str) -> str | None:
        return "/usr/bin/code-oss" if name == "code-oss" else None

    calls, running = _up(tmp_path, which=which)
    try:
        assert str(folder) in calls[0]
    finally:
        stop(running)


def test_copy_directory_follows_xdg(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "xdg"))
    root = data_home()
    assert root == tmp_path / "xdg" / "workspace-agent"
    persist_copy(root)
    assert (root / "editor").is_dir()
    assert (root / "repositorios.json").stat().st_mode & 0o777 == 0o600
    assert (root / "mcp.json").is_file()
    assert (root / "skills.json").is_file()
    assert (root / "model.json").is_file()
    assert (root / "conversations.json").is_file()
    assert "Cursor" not in root.parts
    assert ".cursor" not in root.parts
    assert ROOT not in root.parents


def test_two_browser_profiles_stay_apart(tmp_path: Path) -> None:
    path = tmp_path / "accounts.json"
    put_account(path, "pessoal", "Ana", None, "chave-pessoal-123456")
    put_account(path, "empresa", "Bia", None, "chave-empresa-123456", active=False)
    personal = tmp_path / "browser" / "pessoal"
    company = tmp_path / "browser" / "empresa"
    (personal / "Cookies").write_bytes(b"pessoal")
    (company / "Cookies").write_bytes(b"empresa")

    assert (personal / "Cookies").read_bytes() == b"pessoal"
    assert (company / "Cookies").read_bytes() == b"empresa"
    assert personal.stat().st_mode & 0o777 == 0o700
    assert company.stat().st_mode & 0o777 == 0o700
    assert tmp_path / "editor" not in personal.parents
    assert tmp_path / "editor" not in company.parents


def test_relogin_keeps_the_cookie(tmp_path: Path) -> None:
    profile = ensure_profile(tmp_path, "pessoal")
    cookie = profile / "Cookies"
    cookie.write_bytes(b"sessao")
    relogin(tmp_path, "pessoal")
    assert cookie.read_bytes() == b"sessao"
    assert profile.is_dir()


def test_sign_out_leaves_the_profile_and_the_records(tmp_path: Path) -> None:
    path = tmp_path / "accounts.json"
    put_account(path, "pessoal", "Ana", None, "chave-pessoal-123456")
    put_account(path, "empresa", "Bia", None, "chave-empresa-123456", active=False)
    (tmp_path / "browser" / "pessoal" / "Cookies").write_bytes(b"sessao")
    (tmp_path / "conversations.json").write_text(
        json.dumps({"conversations": [{"account": "pessoal", "agentId": "a"}]}),
        encoding="utf-8",
    )
    (tmp_path / "mcp.json").write_text(
        json.dumps({"servers": [{"account": "pessoal", "enabled": True}]}),
        encoding="utf-8",
    )
    (tmp_path / "repositorios.json").write_text(
        json.dumps({"tokens": [{"account": "pessoal", "token": "gh"}]}),
        encoding="utf-8",
    )

    sign_out(tmp_path, "pessoal")

    stored = json.loads(path.read_text(encoding="utf-8"))
    ids = [item["id"] for item in stored["accounts"]]
    assert "pessoal" not in ids
    assert "empresa" in ids
    assert (tmp_path / "browser" / "pessoal" / "Cookies").read_bytes() == b"sessao"
    assert "pessoal" in (tmp_path / "conversations.json").read_text(encoding="utf-8")
    assert "pessoal" in (tmp_path / "mcp.json").read_text(encoding="utf-8")
    assert "pessoal" in (tmp_path / "repositorios.json").read_text(encoding="utf-8")


def test_erase_removes_the_profile_and_the_account_data(tmp_path: Path) -> None:
    path = tmp_path / "accounts.json"
    put_account(path, "pessoal", "Ana", None, "chave-pessoal-123456")
    put_account(path, "empresa", "Bia", None, "chave-empresa-123456", active=False)
    (tmp_path / "browser" / "pessoal" / "Cookies").write_bytes(b"sessao")
    (tmp_path / "browser" / "empresa" / "Cookies").write_bytes(b"empresa")
    (tmp_path / "conversations.json").write_text(
        json.dumps(
            {
                "conversations": [
                    {"account": "pessoal", "agentId": "a"},
                    {"account": "empresa", "agentId": "b"},
                ]
            }
        ),
        encoding="utf-8",
    )
    (tmp_path / "mcp.json").write_text(
        json.dumps(
            {
                "servers": [
                    {"account": "pessoal", "enabled": True},
                    {"account": "empresa", "enabled": True},
                ]
            }
        ),
        encoding="utf-8",
    )
    (tmp_path / "repositorios.json").write_text(
        json.dumps(
            {
                "tokens": [
                    {"account": "pessoal", "token": "gh"},
                    {"account": "empresa", "token": "gl"},
                ]
            }
        ),
        encoding="utf-8",
    )

    erase(tmp_path, "pessoal")

    stored = json.loads(path.read_text(encoding="utf-8"))
    assert [item["id"] for item in stored["accounts"]] == ["empresa"]
    assert not (tmp_path / "browser" / "pessoal").exists()
    assert (tmp_path / "browser" / "empresa" / "Cookies").read_bytes() == b"empresa"
    talks = json.loads((tmp_path / "conversations.json").read_text(encoding="utf-8"))
    servers = json.loads((tmp_path / "mcp.json").read_text(encoding="utf-8"))
    tokens = json.loads((tmp_path / "repositorios.json").read_text(encoding="utf-8"))
    assert [item["account"] for item in talks["conversations"]] == ["empresa"]
    assert [item["account"] for item in servers["servers"]] == ["empresa"]
    assert [item["account"] for item in tokens["tokens"]] == ["empresa"]


def test_close_keeps_the_key_out_of_conversations(tmp_path: Path) -> None:
    key = "chave-da-conta-abcdef"
    path = tmp_path / "accounts.json"
    write_key(path, key, "Ana", None)
    _calls, running = _up(tmp_path)
    try:
        item = running.runs.board.record("agente-1", "run-1", "finished", "pasta")
        item.lines.append(RunLine("user", text=f"texto {key} fim"))
    finally:
        stop(running)

    stored = (tmp_path / "conversations.json").read_text(encoding="utf-8")
    assert key not in stored
    assert "agente-1" in stored
    assert path.stat().st_mode & 0o777 == 0o600
    assert (tmp_path / "editor").is_dir()
    assert not (tmp_path / "editor" / "conversations.json").exists()


def test_run_calls_only_the_enabled_servers_of_the_account() -> None:
    document = {
        "servers": [
            {"account": "pessoal", "enabled": True, "name": "um"},
            {"account": "pessoal", "enabled": False, "name": "dois"},
            {"account": "empresa", "enabled": True, "name": "tres"},
        ]
    }
    assert [item["name"] for item in servers_for_run(document, "pessoal")] == ["um"]


def test_legacy_key_file_moves_into_accounts(tmp_path: Path) -> None:
    legacy = tmp_path / "platform-key.json"
    legacy.write_text(
        json.dumps({"name": "Ana", "email": None, "key": "segredo-legado-123456"}) + "\n",
        encoding="utf-8",
    )
    os.chmod(legacy, 0o600)
    modern = adopted_key_path(tmp_path)
    assert modern.name == "accounts.json"
    assert not legacy.exists()
    assert read_platform_key(modern) == "segredo-legado-123456"
    assert modern.stat().st_mode & 0o777 == 0o600
