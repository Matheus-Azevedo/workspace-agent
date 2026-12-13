import json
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
        conn.sendall(raw)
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
        status, _body = _request("127.0.0.1", int(note["homePort"]), "GET", "/pastas")
        seen.append(status)
        window = _Window()
        windows.append(window)
        return window

    kwargs: dict[str, object] = {
        "launch": launch,
        "which": lambda name: "/usr/bin/code-oss" if name == "code-oss" else None,
        "profile_dir": root / "editor",
        "folders_path": root / "folders.json",
        "key_path": root / "platform-key.json",
        "phone_path": root / "phone-secret.json",
        "home": ("127.0.0.1", 0),
    }
    if port is not None:
        kwargs["run_port"] = port
    app = open_application(joined=joined, **kwargs)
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
        assert dependencies == ["cursor-sdk==1.5.3"]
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
    root = tmp_path / "copia"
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
