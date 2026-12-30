"""Cenários da janela do editor. Sem rede e sem o binário do Code-OSS."""

import telas
from conftest import space_args
import json
import os
import socket
from pathlib import Path

from workspace_agent.__main__ import editor_has_left, start, stop
from workspace_agent.core.copy_store import (
    adopted_key_path,
    data_home,
    ensure_profile,
    persist_copy,
    put_account,
    relogin,
    servers_for_run,
    sign_out,
)
from workspace_agent.core.domain import Catalog, Folder, RunLine
from workspace_agent.core.editor_shell import (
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
from workspace_agent.accounts.keys import read_platform_key, write_key
from conftest import saved_text, with_credential

ROOT = Path(__file__).resolve().parents[1]
EXTENSION = ROOT / "editor-extension"


def _exchange(host: str, port: int, raw: bytes) -> tuple[int, str]:
    with socket.create_connection((host, port), timeout=2) as conn:
        conn.sendall(with_credential(raw))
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
        **space_args(tmp_path),
        pick=lambda: None,
        key_path=tmp_path / "accounts.json",
        phone_path=tmp_path / "phone-secret.json",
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
    from conftest import phone_gateway

    _calls, running = _up(tmp_path)
    phone_gateway(running)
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
    page = telas.page("extensoes")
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

    stored = saved_text(running.copy_root)
    assert key not in stored
    assert "agente-1" in stored
    assert path.stat().st_mode & 0o777 == 0o600
    assert not (tmp_path / "conversations.json").exists()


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


# Modo espaço (`espacos`): cada espaço com `espacos/<id>/` e a janela em `espacos/<id>/editor/`.

NODE_PROBE = """
const Module = require("module");
const path = require("path");
const spawned = [];
const load = Module._load;
// O `.venv` da cópia pode não existir (CI): só interessa o que a extensão mandaria subir.
const fs = require("fs");
const exists = fs.existsSync;
fs.existsSync = (file) => String(file).endsWith(path.join(".venv", "bin", "python")) || exists(file);
Module._load = function (request, parent, isMain) {
  if (request === "vscode") return {};
  if (request === "child_process") {
    return {
      spawn: (command, args, options) => {
        spawned.push({ command, args, joined: options.env.WORKSPACE_AGENT_JOINED });
        return { unref() {} };
      },
    };
  }
  return load.apply(this, arguments);
};
delete process.env.WORKSPACE_AGENT_LISTENER;
delete process.env.WORKSPACE_AGENT_ESPACO;
const extension = require(process.argv[1]);
const storage = path.join(process.argv[2], "User", "globalStorage", "workspace-agent.workspace-agent");
extension.rememberUserDataDir({ globalStorageUri: { fsPath: storage } });
extension.startRuntime();
process.stdout.write(JSON.stringify({ space: extension.spaceOfWindow(), file: extension.listenerFile(), spawned }));
"""


def _close_from_the_window(app) -> None:
    """Como `main`: a extensão posta `/aplicativo/fechar` com a credencial e o runtime fecha o espaço."""
    import threading

    from test_espacos import _close, _local

    asked = threading.Event()
    app.running.listener.on_close = asked.set
    assert _local(app, "POST", "/aplicativo/fechar")[0] == 204
    assert asked.wait(2)
    _close(app)


def test_janela_fechar_encerra_o_espaco(tmp_path: Path) -> None:
    from workspace_agent.core.spaces import lock_is_free, space_dir
    from test_espacos import _Launches, _done_port, _machine, _open_space, _space

    machine = _machine(tmp_path)
    space = _space(machine, "workspace-acme", "ana", "acme-direct")
    root = space_dir(machine, space.id)
    launches = _Launches()
    app = _open_space(machine, space, _done_port(), launches)
    address = (app.running.listener.host, app.running.listener.port)
    _close_from_the_window(app)
    for name in ("espaco.json", "conversations.json", "mcp.json", "skills.json", "model.json", "repositorios.json"):
        assert (root / name).is_file(), name
    assert (root / "editor" / "User" / "settings.json").is_file()
    assert not (machine / "editor").exists()
    assert not (machine / "conversations.json").exists()
    assert launches.windows[0].terminated is True
    assert app.running.process.running is False
    assert not (root / "runtime.json").exists()
    assert lock_is_free(root / "espaco.lock")
    try:
        socket.create_connection(address, timeout=1).close()
    except OSError:
        pass
    else:
        raise AssertionError("a escuta do espaço continuou aceitando conexão")


def test_janela_janela_aberta_sem_o_runtime(tmp_path: Path, monkeypatch) -> None:
    import shutil
    import subprocess

    import pytest

    from workspace_agent import __main__ as runtime
    from workspace_agent.core.spaces import read_runtime, space_dir
    from test_espacos import _Launches, _close, _done_port, _local, _machine, _open_space, _space

    machine = _machine(tmp_path)
    space = _space(machine, "workspace-acme", "ana", "acme-direct")
    root = space_dir(machine, space.id)

    # A extensão tira o espaço do `--user-data-dir` da janela e sobe o runtime dele, juntado à janela.
    source = (EXTENSION / "extension.js").read_text(encoding="utf-8")
    assert '["-m", "workspace_agent", "--espaco", space, "--joined"]' in source
    node = shutil.which("node")
    if node is not None:
        probe = subprocess.run(
            [node, "-e", NODE_PROBE, str(EXTENSION / "extension.js"), str(root / "editor")],
            capture_output=True,
            text=True,
            timeout=30,
            check=True,
        )
        seen = json.loads(probe.stdout)
        assert seen["space"] == space.id
        assert seen["file"] == str(root / "editor" / "workspace-agent-listener.json")
        assert len(seen["spawned"]) == 1
        assert seen["spawned"][0]["args"] == ["-m", "workspace_agent", "--espaco", space.id, "--joined"]
        assert seen["spawned"][0]["joined"] == "1"
    arguments = runtime.parse_arguments(["--espaco", space.id, "--joined"], env={})
    assert (arguments.space, arguments.joined, arguments.headless) == (space.id, True, False)
    headless = runtime.parse_arguments(["--espaco", space.id, "--sem-janela"], env={})
    assert (headless.space, headless.joined, headless.headless) == (space.id, False, True)

    # O runtime juntado não lança outra janela.
    launches = _Launches()
    app = _open_space(machine, space, _done_port(), launches, joined=True)
    try:
        assert launches.calls == []
        assert app.running.window_open is True
        assert read_runtime(root / "runtime.json")["port"] == app.running.listener.port  # type: ignore[index]
        assert _local(app, "GET", "/editor/chat")[0] == 200
        # Uma segunda subida pela janela, com o runtime no ar, sai sem janela e sem gravar.
        brought: list[str] = []
        monkeypatch.setattr(runtime, "data_home", lambda: machine)
        monkeypatch.setattr(runtime, "bring_to_front", lambda found: brought.append(found))
        with pytest.raises(SystemExit) as leaving:
            runtime.main(["--espaco", space.id, "--joined"])
        assert leaving.value.code == 0
        assert brought == []
        assert launches.calls == []
    finally:
        _close(app)


def test_janela_diretorio_desta_copia(tmp_path: Path, monkeypatch) -> None:
    from workspace_agent.core.spaces import space_dir
    from test_espacos import _Launches, _close, _done_port, _machine, _open_space, _plugin, _space

    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))
    machine = _machine(tmp_path)
    space = _space(machine, "workspace-acme", "ana", "acme-direct")
    root = space_dir(machine, space.id)
    launches = _Launches()
    app = _open_space(machine, space, _done_port(), launches)
    try:
        listener = app.running.listener
        settings = listener.editor_settings
        settings.probe = lambda _item: ("connected", 1)
        settings.probe_http = lambda *_args: ("connected", 1, "")
        settings.background = lambda work: work()
        listener.apply_settings({"action": "addServer", "name": "Jira", "form": "address", "url": "https://jira.example/mcp"})
        source = _plugin(tmp_path, "quadros", "desenhar-quadro")
        listener.pick = lambda: str(source)
        listener.apply_settings({"action": "addPlugin", "origin": "machine"})
        listener.apply_settings({"action": "toggleSkill", "name": "desenhar-quadro"})
        app.running.runs.save_model({"id": "composer-2"})
    finally:
        _close(app)
    stored = json.loads((root / "mcp.json").read_text(encoding="utf-8"))
    assert [item["name"] for item in stored["servers"]] == ["Jira"]
    assert [item["name"] for item in stored["plugins"]] == ["quadros"]
    assert json.loads((root / "skills.json").read_text(encoding="utf-8")) == {"disabled": ["desenhar-quadro"]}
    assert json.loads((root / "model.json").read_text(encoding="utf-8"))["id"] == "composer-2"
    assert (root / "conversations.json").is_file()
    assert (root / "repositorios.json").stat().st_mode & 0o777 == 0o600
    for name in ("mcp.json", "skills.json", "model.json", "conversations.json", "repositorios.json"):
        assert not (machine / name).exists(), name
    assert (machine / "accounts.json").stat().st_mode & 0o777 == 0o600
    assert (machine / "phone-secret.json").is_file()
    assert not (root / "accounts.json").exists()
    assert not (root / "phone-secret.json").exists()
    editor = root / "editor"
    assert f"--user-data-dir={editor}" in launches.calls[0]
    assert f"--extensions-dir={editor / 'extensions'}" in launches.calls[0]
    assert (editor / "User" / "settings.json").is_file()
    assert not (machine / "editor").exists()
    assert not (home / ".config" / "Cursor").exists()
    assert not (home / ".cursor").exists()


def test_janela_dois_espacos_da_mesma_conta(tmp_path: Path, monkeypatch) -> None:
    from workspace_agent.tools import mcp_servers
    from test_espacos import _board, _machine, _space

    machine = _machine(tmp_path)
    acme = _space(machine, "workspace-acme", "ana", "acme-direct")
    loja = _space(machine, "workspace-loja", "ana", "loja-api")
    opened: list[list[str]] = []
    monkeypatch.setattr(mcp_servers.subprocess, "Popen", lambda args, **_kwargs: opened.append(list(args)))
    browser = lambda name: "/usr/bin/chromium" if name == "chromium" else None  # noqa: E731
    first = _board(machine, acme)
    second = _board(machine, loja)
    assert mcp_servers.open_in_profile(first.machine_root, first.ctx.own_account(), "https://jira.example", browser)
    profile = machine / "browser" / "ana"
    assert f"--user-data-dir={profile}" in opened[0]
    (profile / "Cookies").write_bytes(b"sessao-do-jira")
    assert mcp_servers.open_in_profile(second.machine_root, second.ctx.own_account(), "https://jira.example", browser)
    assert f"--user-data-dir={profile}" in opened[1]
    assert (profile / "Cookies").read_bytes() == b"sessao-do-jira"
    assert first.accounts.profile_label() == second.accounts.profile_label() == "browser/ana"
    assert not any((machine / "espacos").rglob("Cookies"))


def test_janela_celular_nao_abre_o_arquivo(tmp_path: Path) -> None:
    from workspace_agent.core.spaces import space_dir
    from test_espacos import _close, _done_port, _machine, _open_space, _phone, _space

    machine = _machine(tmp_path)
    space = _space(machine, "workspace-acme", "ana", "acme-direct")
    root = space_dir(machine, space.id)
    app = _open_space(machine, space, _done_port())
    try:
        app.running.writer.stop()
        (root / "conversations.json").write_text('{"conversations":[{"agentId":"MARCA-DISCO"}]}', encoding="utf-8")
        app.running.runs.board.record("agente-memoria", "run-1", "finished", "workspace-acme")
        status, body = _phone(app, "GET", "/conversas")
    finally:
        _close(app)
    assert status == 200
    assert "agente-memoria" in body
    assert "MARCA-DISCO" not in body


def test_janela_chave_so_do_usuario(tmp_path: Path) -> None:
    from test_espacos import ANA_KEY, BIA_KEY, _close, _done_port, _machine, _open_space, _space

    machine = _machine(tmp_path)
    acme = _space(machine, "workspace-acme", "ana", "acme-direct")
    orion = _space(machine, "workspace-orion", "bia", "orion-api")
    first = _open_space(machine, acme, _done_port())
    second = _open_space(machine, orion, _done_port())
    try:
        for app, key in ((first, ANA_KEY), (second, BIA_KEY)):
            item = app.running.runs.board.record("agente-1", "run-1", "finished", app.running.scope.space_name)
            item.lines.append(RunLine("user", text=f"texto {key} fim"))
            app.running.runs.changes.bump()
    finally:
        _close(second)
        _close(first)
    assert (machine / "accounts.json").stat().st_mode & 0o777 == 0o600
    stored = list(machine.rglob("conversations.json"))
    assert len(stored) == 2
    for path in stored:
        text = path.read_text(encoding="utf-8")
        assert "agente-1" in text
        assert ANA_KEY not in text
        assert BIA_KEY not in text


# 2.10 — a barra e os controles da janela de um espaço


def test_janela_controles_da_janela(tmp_path: Path) -> None:
    from workspace_agent.application import minimize
    from workspace_agent.core.spaces import workspace_file
    from test_espacos import _Launches, _close, _done_port, _local, _machine, _open_space, _space

    machine = _machine(tmp_path)
    space = _space(machine, "workspace-acme", "ana", "acme-direct", "acme-core")
    launches = _Launches()
    app = _open_space(machine, space, _done_port(), launches)
    try:
        chrome = app.chrome
        chrome.zoom = 1.4
        minimize(app)
        assert chrome.minimized is True
        assert title_visible(chrome) is False
        assert status_visible(chrome) is False
        assert app.running.process.running is True
        assert _local(app, "GET", "/editor/chat")[0] == 200
        on_maximize(chrome)
        on_maximize(chrome)
        assert chrome.maximized is False
        assert chrome.zoom == 1.4
    finally:
        _close(app)
    # Fechar e abrir o espaço de novo: a janela volta com o `.code-workspace` e os diretórios dele.
    again = _Launches()
    reopened = _open_space(machine, space, _done_port(), again)
    try:
        assert again.calls[0][-1] == str(workspace_file(machine, space))
        workspace = json.loads(workspace_file(machine, space).read_text(encoding="utf-8"))
        assert [item["path"] for item in workspace["folders"]] == [item.path for item in space.folders]
    finally:
        _close(reopened)


def test_janela_abrir_nao_empurra_a_janela(tmp_path: Path) -> None:
    from test_espacos import _machine, _space

    machine = _machine(tmp_path)
    space = _space(machine, "workspace-acme", "ana", "acme-direct")
    chrome = Chrome(str(space.main.path))
    before = (title_field_px(), title_visible(chrome), status_visible(chrome))
    open_search(chrome)
    assert chrome.search_open is True
    assert (title_field_px(), title_visible(chrome), status_visible(chrome)) == before
    assert title_field_px() == 22
    assert contract()["fieldPx"] == 22


def test_janela_pesquisar_arquivo(tmp_path: Path) -> None:
    from workspace_agent.core.spaces import workspace_file
    from test_espacos import _machine, _space

    machine = _machine(tmp_path)
    space = _space(machine, "workspace-acme", "ana", "acme-direct", "acme-core")
    for folder, name in zip(space.folders, ("health.ts", "core.ts"), strict=True):
        (Path(folder.path) / name).write_text("x", encoding="utf-8")
    # O campo do centro é o da busca nativa do workbench: lista os diretórios do `.code-workspace`.
    workspace = json.loads(workspace_file(machine, space).read_text(encoding="utf-8"))
    assert [item["path"] for item in workspace["folders"]] == [item.path for item in space.folders]
    tree = {item.name: tuple(sorted(entry.name for entry in Path(item.path).iterdir())) for item in space.folders}
    assert files_of("acme-direct", tree) == ("health.ts",)
    assert files_of("acme-core", tree) == ("core.ts",)
    chrome = Chrome(str(space.main.path))
    open_search(chrome)
    assert chrome.search_open is True


def test_janela_comandos() -> None:
    assert command_list()[-2:] == ("Problemas", "Ir para a linha")
    manifest = json.loads((EXTENSION / "package.json").read_text(encoding="utf-8"))
    titles = [item["title"] for item in manifest["contributes"]["commands"]]
    for name in command_list():
        assert name in titles


# 2.3 — a extensão em dois modos: o Início e o espaço. `node` com o `vscode` falso.

MODES_PROBE = """
const Module = require("module");
const http = require("http");
const path = require("path");
const seen = { spawned: [], commands: [], providers: [], panels: [], items: [], registered: [], requests: [] };
function config() {
  return { inspect: () => undefined, update: () => undefined };
}
const vscode = {
  StatusBarAlignment: { Left: 1 },
  ViewColumn: { One: 1 },
  ConfigurationTarget: { Global: 1 },
  Uri: { file: (value) => ({ fsPath: value }), parse: (value) => value },
  Range: class {},
  env: { clipboard: {}, openExternal: () => {} },
  workspace: { getConfiguration: config, workspaceFolders: [], name: process.env.FAKE_WORKSPACE_NAME || "" },
  window: {
    registerWebviewViewProvider: (id, provider) => { seen.providers.push(id); seen.registered[id] = provider; return { dispose() {} }; },
    createWebviewPanel: (type, title) => {
      const panel = { type, title, webview: { cspSource: "origem", asWebviewUri: (uri) => uri.fsPath || String(uri), html: "", messages: [], postMessage(m) { this.messages.push(m); }, onDidReceiveMessage(fn) { panel.receive = fn; } } };
      seen.panels.push(panel);
      return panel;
    },
    createStatusBarItem: () => { const item = { text: "", shown: false, show() { this.shown = true; }, dispose() {} }; seen.items.push(item); return item; },
    showInformationMessage: () => undefined,
    showErrorMessage: () => undefined,
    showTextDocument: () => undefined,
  },
  commands: {
    registerCommand: () => ({ dispose() {} }),
    executeCommand: (name, ...args) => { seen.commands.push(name); return Promise.resolve(); },
  },
};
const load = Module._load;
Module._load = function (request, parent, isMain) {
  if (request === "vscode") return vscode;
  if (request === "child_process") {
    return { spawn: (command, args, options) => { seen.spawned.push({ args }); return { unref() {} }; } };
  }
  return load.apply(this, arguments);
};
const mode = process.argv[2];
const server = http.createServer((req, res) => {
  let body = "";
  req.on("data", (chunk) => (body += chunk));
  req.on("end", () => {
    seen.requests.push({ method: req.method, url: req.url, auth: req.headers.authorization || "" });
    res.setHeader("Content-Type", "application/json");
    if (req.url === "/espaco") res.end(JSON.stringify({ id: "workspace-acme", name: "workspace-acme" }));
    else if (req.url === "/inicio") res.end(JSON.stringify({ spaces: [], pages: ["Espaços", "Contas"] }));
    else if (req.url.startsWith("/editor/configuracoes")) res.end(JSON.stringify({ folders: [{ name: "a", path: "/tmp/a", chosen: true }], tabs: [] }));
    else res.end("{}");
  });
});
server.listen(0, "127.0.0.1", async () => {
  process.env.WORKSPACE_AGENT_LISTENER = "http://127.0.0.1:" + server.address().port + "/";
  process.env.WORKSPACE_AGENT_CREDENTIAL = "wsi_probe";
  if (mode === "lobby") process.env.WORKSPACE_AGENT_INICIO = "1";
  else if (mode === "space") process.env.WORKSPACE_AGENT_ESPACO = "workspace-acme";
  const extension = require(process.argv[1]);
  const storage = path.join(process.argv[3], "User", "globalStorage", "workspace-agent.workspace-agent");
  const context = { subscriptions: [], globalStorageUri: { fsPath: storage } };
  extension.activate(context);
  const settings = seen.registered["workspaceAgent.configuracoes"];
  if (settings) {
    const view = { visible: true, webview: { cspSource: "origem", asWebviewUri: (uri) => uri.fsPath || String(uri), options: {}, html: "", postMessage() {}, onDidReceiveMessage(fn) { view.receive = fn; } }, onDidDispose() {}, onDidChangeVisibility() {} };
    settings.resolveWebviewView(view);
    await view.receive({ action: "pickFolder" });
  }
  const panel = seen.panels[0];
  if (panel) await panel.receive({ action: "load" });
  await new Promise((resolve) => setTimeout(resolve, 300));
  process.stdout.write(JSON.stringify({
    lobby: extension.lobbyWindow(), space: extension.spaceOfWindow(),
    commands: seen.commands, providers: seen.providers, spawned: seen.spawned,
    panels: seen.panels.map((item) => ({ type: item.type, title: item.title, html: item.webview.html.length > 100, answered: item.webview.messages.length })),
    items: seen.items.map((item) => ({ text: item.text, shown: item.shown })),
    requests: seen.requests,
  }));
  server.close();
  process.exit(0);
});
"""


def _probe_modes(mode: str, editor: Path, **extra: str) -> dict:
    import shutil
    import subprocess

    node = shutil.which("node")
    if node is None:
        import pytest

        pytest.skip("sem node no PATH")
    env = {key: value for key, value in os.environ.items() if not key.startswith("WORKSPACE_AGENT_")}
    env.update(extra)
    done = subprocess.run(
        [node, "-e", MODES_PROBE, str(EXTENSION / "extension.js"), mode, str(editor)],
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
        env=env,
    )
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def test_janela_extensao_modo_inicio(tmp_path: Path) -> None:
    seen = _probe_modes("lobby", tmp_path / "inicio" / "editor")
    assert seen["lobby"] is True and seen["space"] == ""
    # Só o webview do Início: nada de chat, configurações, extensões nem logs.
    assert seen["providers"] == []
    assert [item["type"] for item in seen["panels"]] == ["workspaceAgent.inicio"]
    assert seen["panels"][0]["html"] is True
    assert seen["panels"][0]["answered"] == 1
    assert "workbench.action.closeSidebar" in seen["commands"]
    assert seen["items"] == []
    asked = [item for item in seen["requests"] if item["url"] == "/inicio"]
    assert asked and all(item["auth"] == "Bearer wsi_probe" for item in asked)
    # Sem escuta no ambiente (janela aberta pela lista de recentes), o Início sobe o próprio processo.
    import shutil
    import subprocess

    node = shutil.which("node")
    assert node is not None
    editor = tmp_path / "inicio" / "editor"
    probe = subprocess.run(
        [node, "-e", NODE_PROBE, str(EXTENSION / "extension.js"), str(editor)],
        capture_output=True,
        text=True,
        timeout=30,
        check=True,
    )
    started = json.loads(probe.stdout)
    assert started["space"] == ""
    assert started["file"] == str(editor / "workspace-agent-listener.json")
    assert [item["args"] for item in started["spawned"]] == [["-m", "workspace_agent", "--inicio", "--joined"]]


def test_janela_extensao_modo_espaco(tmp_path: Path) -> None:
    editor = tmp_path / "espacos" / "workspace-acme" / "editor"
    seen = _probe_modes("space", editor)
    assert seen["space"] == "workspace-acme" and seen["lobby"] is False
    assert "workspaceAgent.configuracoes" in seen["providers"]
    assert seen["panels"] == []
    # O nome do espaço na barra de estado, pedido à escuta com a credencial.
    assert any(item["text"] == "◉ workspace-acme" and item["shown"] for item in seen["items"])
    assert any(item["url"] == "/espaco" and item["auth"] == "Bearer wsi_probe" for item in seen["requests"])
    # A janela do espaço não troca de pasta: `pickFolder` não chama `vscode.openFolder`.
    assert "vscode.openFolder" not in seen["commands"]
    # Uma janela que não é de espaço nem o Início (a dos dados antigos) não troca de pasta e não sobe runtime.
    legacy = _probe_modes("legacy", tmp_path / "editor")
    assert legacy["space"] == "" and legacy["lobby"] is False
    assert "vscode.openFolder" not in legacy["commands"]
    assert legacy["items"] == [] and legacy["spawned"] == []
