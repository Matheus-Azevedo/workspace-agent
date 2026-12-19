import json
from conftest import space_args
import socket
import tomllib
from pathlib import Path

import pytest

from workspace_agent.application import (
    BRIDGE_HOST,
    close_application,
    minimize,
    open_application,
)
from workspace_agent.editor_shell import contract
from workspace_agent.keys import write_key
from workspace_agent.sdk_run import RUNTIME, SDK_NAME
from workspace_agent.tunnel import cloudflared_command
from workspace_agent.window import EDITORS, default_extension_dir
from workspace_agent.__main__ import editor_has_left
from urllib.parse import urlparse

from conftest import phone_gateway, with_credential


class _Window:
    def __init__(self) -> None:
        self.code: int | None = None
        self.terminated = False

    def poll(self) -> int | None:
        return self.code

    def terminate(self) -> None:
        self.terminated = True
        self.code = 0


def _status(raw: bytes) -> int:
    line = raw.split(b"\r\n", 1)[0]
    return int(line.split(b" ")[1])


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
    return _status(head), body.decode("utf-8")


def _request(
    host: str,
    port: int,
    method: str,
    path: str,
    secret: str | None = None,
    payload: dict[str, str] | None = None,
) -> tuple[int, str]:
    body = b"" if payload is None else json.dumps(payload).encode("utf-8")
    header = f"Authorization: Bearer {secret}\r\n" if secret is not None else ""
    length = f"Content-Length: {len(body)}\r\n" if payload is not None else ""
    raw = (
        f"{method} {path} HTTP/1.1\r\nHost: 127.0.0.1\r\n{header}{length}"
        "Connection: close\r\n\r\n"
    ).encode() + body
    return _exchange(host, port, raw)


def _open(tmp_path: Path, *, joined: bool = False, port: object | None = None):
    root = tmp_path / "copia"
    folder = tmp_path / "repo"
    folder.mkdir()
    root.mkdir()
    (root / "folders.json").write_text(
        json.dumps({"folders": [{"name": "repo", "path": str(folder)}], "chosen": "repo"}),
        encoding="utf-8",
    )
    key = "crsr_plataforma_teste"
    write_key(root / "platform-key.json", key, "Ana", None)
    seen: list[int] = []
    calls: list[list[str]] = []
    windows: list[_Window] = []

    def launch(args: list[str]) -> _Window:
        calls.append(list(args))
        note = json.loads((root / "editor" / "workspace-agent-listener.json").read_text(encoding="utf-8"))
        # A escuta local já está no ar quando a janela abre: sem a credencial, 401.
        local = urlparse(note["url"])
        status, _body = _request("127.0.0.1", int(local.port), "GET", "/editor/chat", "wsi_outra")
        seen.append(status)
        window = _Window()
        windows.append(window)
        return window

    kwargs: dict[str, object] = {
        "launch": launch,
        "which": lambda name: "/usr/bin/code-oss" if name == "code-oss" else None,
        "profile_dir": root / "editor",
        "key_path": root / "platform-key.json",
        "phone_path": root / "phone-secret.json",
    }
    kwargs.update(space_args(root, path=folder, name="repo"))
    if port is not None:
        kwargs["run_port"] = port
    app = open_application(joined=joined, **kwargs)
    # O celular fala com as rotas deste runtime por uma escuta da casa de teste, como o guia faria.
    phone_gateway(app.running)
    return app, calls, seen, windows, key, folder


def test_open_brings_the_window_and_the_listener_up_together(tmp_path: Path) -> None:
    app, calls, seen, windows, _key, _folder = _open(tmp_path)
    try:
        assert seen == [401]
        assert calls and calls[0][0] == "/usr/bin/code-oss"
        assert "--wait" in calls[0]
        assert app.running.window_open is True
        assert app.running.process.running is True
        assert windows[0].poll() is None
        secret = app.running.home.phone.secret
        status, body = _request(app.running.home.host, app.running.home.port, "GET", "/pastas", secret)
        assert status == 200
        assert "repo" in body
    finally:
        close_application(app)


def test_joined_window_does_not_launch_another(tmp_path: Path) -> None:
    app, calls, _seen, _windows, _key, _folder = _open(tmp_path, joined=True)
    try:
        assert calls == []
        assert app.running.window_open is True
        secret = app.running.home.phone.secret
        status, _body = _request(app.running.home.host, app.running.home.port, "GET", "/conversas", secret)
        assert status == 200
    finally:
        close_application(app)


def test_run_stays_on_cursor_sdk_and_local_runtime(tmp_path: Path) -> None:
    class _Port:
        def __init__(self) -> None:
            self.opened: list[object] = []

        def open(self, request: object) -> object:
            self.opened.append(request)

            class _Opened:
                agent_id = "agent-local"
                run_id = "run-1"

            return _Opened()

        def close(self) -> None:
            return None

    port = _Port()
    app, _calls, _seen, _windows, key, folder = _open(tmp_path, port=port)
    try:
        secret = app.running.home.phone.secret
        status, body = _request(
            app.running.home.host,
            app.running.home.port,
            "POST",
            "/runs",
            secret,
            {"folder": "repo", "prompt": "um prompt"},
        )
        assert status == 201
        assert key not in body
        assert port.opened[0].cwd == str(folder)
        assert port.opened[0].cloud is None
        assert app.sdk == "cursor-sdk"
        assert app.sdk == SDK_NAME
        assert app.runtime == "local"
        assert app.runtime == RUNTIME
        project = tomllib.loads((Path(__file__).resolve().parents[1] / "pyproject.toml").read_text(encoding="utf-8"))
        dependencies = project["project"]["dependencies"]
        assert dependencies == ["cursor-sdk==1.5.3", "claude-agent-sdk==0.2.195"]
        extension = default_extension_dir()
        assert extension.name == "editor-extension"
        assert "code-oss" not in extension.parts
        assert EDITORS == ("code-oss",)
    finally:
        close_application(app)


def test_minimize_keeps_the_listener(tmp_path: Path) -> None:
    app, _calls, _seen, windows, _key, _folder = _open(tmp_path)
    try:
        minimize(app)
        assert app.minimized is True
        assert app.running.window_open is True
        assert app.running.process.running is True
        assert editor_has_left(windows[0]) is False
        assert windows[0].terminated is False
        secret = app.running.home.phone.secret
        status, _body = _request(app.running.home.host, app.running.home.port, "GET", "/pastas", secret)
        assert status == 200
    finally:
        close_application(app)


def test_close_saves_the_copy_and_stops_both(tmp_path: Path) -> None:
    app, _calls, _seen, windows, _key, _folder = _open(tmp_path)
    host, port = app.running.home.host, app.running.home.port
    root = tmp_path / "copia" / "espacos" / "repo"
    close_application(app)
    assert (root / "model.json").is_file()
    assert app.running.window_open is False
    assert app.running.process.running is False
    assert windows[0].terminated is True
    assert app.chrome.closed is True
    notes = " ".join(note.text for note in app.running.listener.journal.entries())
    assert "diretório desta cópia foi gravado" in notes
    with pytest.raises(OSError):
        socket.create_connection((host, port), timeout=1)
    close_application(app)


def test_phone_request_hides_the_platform_key(tmp_path: Path) -> None:
    app, _calls, _seen, _windows, key, _folder = _open(tmp_path)
    try:
        secret = app.running.home.phone.secret
        status, body = _request(app.running.home.host, app.running.home.port, "GET", "/pastas", secret)
        assert status == 200
        assert key not in body
        refused, refused_body = _request(app.running.home.host, app.running.home.port, "GET", "/pastas")
        assert refused == 401
        assert "Pedido recusado." in refused_body
        assert key not in refused_body
        assert secret not in refused_body
        _log_status, logs = _request(app.running.listener.host, app.running.listener.port, "GET", "/logs")
        assert key not in logs
        assert secret not in logs
        assert app.running.listener.host == BRIDGE_HOST
        assert app.bridge == "127.0.0.1"
        assert cloudflared_command(8765)[3] == "http://127.0.0.1:8765"
        phone_status, _phone_body = _request(
            app.running.home.host,
            app.running.home.port,
            "POST",
            "/aplicativo/fechar",
            secret,
        )
        assert phone_status == 204
        assert app.running.process.running is True
        still, _still_body = _request(app.running.home.host, app.running.home.port, "GET", "/pastas", secret)
        assert still == 200
    finally:
        close_application(app)


def test_loopback_close_asks_the_application_to_stop(tmp_path: Path) -> None:
    app, _calls, _seen, _windows, key, _folder = _open(tmp_path)
    try:
        asked: list[bool] = []
        app.running.listener.on_close = lambda: asked.append(True)
        status, body = _request(app.running.listener.host, app.running.listener.port, "POST", "/aplicativo/fechar")
        assert status == 204
        assert body == ""
        assert key not in body
        assert asked == [True]
        assert app.running.process.running is True
    finally:
        close_application(app)


# Modo espaço (`espacos`): o runtime sobe com `--espaco <id>`, os dados em `espacos/<id>/`.
# A escuta da casa é do guia (etapa 3): nos testes, um guia em 127.0.0.1, porta 0, encaminha ao runtime.


def _space_app(tmp_path: Path, *folders: str, port: object | None = None, launch: object | None = None):
    from test_espacos import _done_port, _machine, _open_space, _space

    machine = _machine(tmp_path)
    space = _space(machine, "workspace-neoron", "ana", *(folders or ("neoron-direct",)))
    app = _open_space(machine, space, port if port is not None else _done_port(), launch)  # type: ignore[arg-type]
    return app, machine, space


def test_aplicativo_abrir(tmp_path: Path) -> None:
    from test_espacos import _close, _phone, _done_port, _machine, _open_space, _space
    from workspace_agent.spaces import space_dir, workspace_file

    machine = _machine(tmp_path)
    space = _space(machine, "workspace-neoron", "ana", "neoron-direct", "neoron-core")
    root = space_dir(machine, space.id)
    calls: list[list[str]] = []
    seen: list[tuple[int, bool]] = []
    windows: list[_Window] = []

    def launch(args: list[str], **_kwargs: object) -> _Window:
        calls.append(list(args))
        note = json.loads((root / "editor" / "workspace-agent-listener.json").read_text(encoding="utf-8"))
        local = urlparse(note["url"])
        status, _body = _request("127.0.0.1", int(local.port), "GET", "/editor/chat", "wsi_outra")
        seen.append((status, (root / "runtime.json").is_file()))
        window = _Window()
        windows.append(window)
        return window

    from test_guia import _ask, _guide, _Spawns

    spawns = _Spawns(machine)
    guide = _guide(machine, spawns)
    app = _open_space(machine, space, _done_port(), launch)  # type: ignore[arg-type]
    try:
        # A escuta já está no ar e o `runtime.json` gravado antes de a janela abrir.
        assert seen == [(401, True)]
        assert len(calls) == 1
        assert "--wait" in calls[0]
        assert f"--user-data-dir={root / 'editor'}" in calls[0]
        assert str(workspace_file(machine, space)) in calls[0]
        assert app.running.window_open is True
        assert app.running.process.running is True
        assert app.running.scope.space_id == space.id
        assert windows[0].poll() is None
        status, body = _phone(app, "GET", "/pastas")
        assert status == 200
        assert json.loads(body)["folders"] == [{"name": "workspace-neoron", "path": space.main.path}]
        # O celular alcança esse espaço pelo guia, no runtime que está no ar.
        status, body = _ask(guide, "POST", "/runs", {"folder": "workspace-neoron", "prompt": "pelo guia"})
        assert status == 201
        assert json.loads(body)["agentId"] in [item.agent_id for item in app.running.runs.board.listed()]
        assert spawns.calls == []
    finally:
        _close(app)
        guide.stop()


def test_aplicativo_fechar(tmp_path: Path) -> None:
    from test_espacos import _Launches, _close
    from workspace_agent.spaces import lock_is_free, space_dir

    from test_guia import _ask, _guide

    launches = _Launches()
    app, machine, space = _space_app(tmp_path, launch=launches)
    guide = _guide(machine)
    root = space_dir(machine, space.id)
    listener = (app.running.listener.host, app.running.listener.port)
    home = (app.running.home.host, app.running.home.port)
    _close(app)
    for name in ("conversations.json", "mcp.json", "skills.json", "model.json", "repositorios.json"):
        assert (root / name).is_file(), name
    assert not (machine / "model.json").exists()
    assert (root / "editor").is_dir()
    assert app.running.window_open is False
    assert app.running.process.running is False
    assert launches.windows[0].terminated is True
    assert app.chrome.closed is True
    assert not (root / "runtime.json").exists()
    assert lock_is_free(root / "espaco.lock")
    notes = " ".join(note.text for note in app.running.listener.journal.entries())
    assert "diretório desta cópia foi gravado" in notes
    for address in (listener, home):
        with pytest.raises(OSError):
            socket.create_connection(address, timeout=1)
    _close(app)
    # O guia continua respondendo ao celular depois que o espaço fecha.
    try:
        status, body = _ask(guide, "GET", "/pastas")
        assert status == 200
        assert "workspace-neoron" in body
    finally:
        guide.stop()


def test_aplicativo_minimizar(tmp_path: Path) -> None:
    from test_espacos import _Launches, _close, _local, _phone

    from test_guia import _ask, _guide, _Spawns

    launches = _Launches()
    app, machine_root, _space_found = _space_app(tmp_path, launch=launches)
    spawns = _Spawns(machine_root)
    guide = _guide(machine_root, spawns)
    try:
        minimize(app)
        assert app.minimized is True
        assert app.running.window_open is True
        assert app.running.process.running is True
        assert editor_has_left(launches.windows[0]) is False
        assert launches.windows[0].terminated is False
        assert _local(app, "GET", "/editor/chat")[0] == 200
        status, body = _phone(app, "GET", "/pastas")
        assert status == 200
        assert "workspace-neoron" in body
        # O celular continua alcançando esse espaço pelo guia, sem subir outro runtime.
        status, body = _ask(guide, "GET", "/comandos?pasta=workspace-neoron")
        assert status == 200
        assert "commands" in json.loads(body)
        assert spawns.calls == []
    finally:
        _close(app)
        guide.stop()


def test_aplicativo_pedido_com_o_segredo(tmp_path: Path) -> None:
    from test_espacos import ANA_KEY, _close
    from test_guia import _ask, _guide, _SpacePort

    app, machine, _space_found = _space_app(tmp_path, port=_SpacePort("neoron"))
    guide = _guide(machine)
    try:
        answers = [
            _ask(guide, "GET", "/pastas"),
            _ask(guide, "POST", "/runs", {"folder": "workspace-neoron", "prompt": "um prompt"}),
            _ask(guide, "GET", "/conversas"),
            _ask(guide, "GET", "/runs/neoron-agent-1/neoron-run-1"),
        ]
        assert [status for status, _body in answers] == [200, 201, 200, 200]
        assert json.loads(answers[1][1]) == {"agentId": "neoron-agent-1", "runId": "neoron-run-1", "status": "running"}
        assert json.loads(answers[2][1])["conversations"][0]["folder"] == "workspace-neoron"
        for _status, body in answers:
            assert ANA_KEY not in body
    finally:
        _close(app)
        guide.stop()


def test_aplicativo_pedido_sem_o_segredo(tmp_path: Path) -> None:
    from test_espacos import _close
    from test_guia import _ask, _guide, _SpacePort

    port = _SpacePort("neoron")
    app, machine, _space_found = _space_app(tmp_path, port=port)
    guide = _guide(machine)
    try:
        for secret in (None, "wsa_outro", app.running.credential):
            status, body = _ask(guide, "POST", "/runs", {"folder": "workspace-neoron", "prompt": "x"}, secret=secret)
            assert status == 401
            assert body == "Pedido recusado."
            assert _ask(guide, "GET", "/pastas", secret=secret)[0] == 401
        assert port.opened == []
        assert list(app.running.runs.board.listed()) == []
    finally:
        _close(app)
        guide.stop()


def test_aplicativo_a_run_local(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    import fake_sdk
    from test_espacos import ANA_KEY, _close, _phone
    from workspace_agent.sdk_run import SdkPort

    sdk = fake_sdk.install(monkeypatch)
    port = SdkPort()
    app, _machine_root, space = _space_app(tmp_path, "neoron-direct", "neoron-core", port=port)
    main, other = space.folders
    try:
        status, body = _phone(app, "POST", "/runs", {"folder": "workspace-neoron", "prompt": "um prompt"})
        assert status == 201
        assert ANA_KEY not in body
        assert json.loads(body)["agentId"]
    finally:
        _close(app)
    assert len(sdk.local) == 1
    options = sdk.local[0].kwargs
    assert options["cwd"] == main.path
    assert options["dirs"] == [other.path]
    assert list(sdk.clients) == [main.path]
    assert sdk.clients[main.path].closed is True
    assert app.sdk == "cursor-sdk" == SDK_NAME
    assert app.runtime == "local" == RUNTIME
    project = tomllib.loads((Path(__file__).resolve().parents[1] / "pyproject.toml").read_text(encoding="utf-8"))
    assert project["project"]["dependencies"] == ["cursor-sdk==1.5.3", "claude-agent-sdk==0.2.195"]


def test_window_contract_stays_the_closed_design() -> None:
    data = contract()
    assert data["railPx"] == 48
    assert data["panes"] == [
        "arquivos",
        "visualizador",
        "source-control",
        "terminal",
        "logs",
        "extensoes",
        "configuracoes",
    ]
    source = (Path(__file__).resolve().parents[1] / "editor-extension" / "extension.js").read_text(encoding="utf-8")
    assert "WORKSPACE_AGENT_JOINED" in source
    assert "/aplicativo/fechar" in source
    assert "if (process.env.WORKSPACE_AGENT_LISTENER) return;" in source


def test_aplicativo_a_janela_do_espaco(tmp_path: Path) -> None:
    import json

    from workspace_agent.editor_settings import SPACE_TABS
    from test_espacos import _close, _done_port, _local, _machine, _open_space, _space

    manifest = json.loads((Path(__file__).resolve().parents[1] / "editor-extension" / "package.json").read_text(encoding="utf-8"))
    data = contract()
    assert data["railPx"] == 48
    assert data["panes"][-1] == "configuracoes"
    assert [item["title"] for item in manifest["contributes"]["viewsContainers"]["activitybar"]][-1] == "Configurações"
    machine = _machine(tmp_path)
    space = _space(machine, "workspace-neoron", "ana", "neoron-direct", "neoron-core")
    app = _open_space(machine, space, _done_port())
    try:
        status, body = _local(app, "GET", "/editor/configuracoes")
        assert status == 200
        tabs = json.loads(body)["tabs"]
    finally:
        _close(app)
    assert tabs == list(SPACE_TABS) == ["Detalhes", "Repositórios", "MCP e plugins", "Skills", "Temas", "Área de trabalho"]
    assert "Pastas" not in tabs and "App" not in tabs
