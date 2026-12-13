import socket

import pytest

from workspace_agent.__main__ import start, stop
from workspace_agent.domain import Process, mark_process_up
from workspace_agent.http import Listener


def _recorder():
    calls: list[list[str]] = []

    def launch(args: list[str]) -> None:
        calls.append(list(args))

    return calls, launch


def _no_browser(_name: str) -> None:
    return None


def _code_oss(name: str) -> str | None:
    if name == "code-oss":
        return "/usr/bin/code-oss"
    return None


def _status_code(raw: bytes) -> bytes:
    status = raw.split(b"\r\n", 1)[0]
    parts = status.split(b" ")
    return parts[1] if len(parts) > 1 else b""


def test_domain_up_opens_no_socket(monkeypatch: pytest.MonkeyPatch) -> None:
    def refuse_socket(*_args: object, **_kwargs: object) -> None:
        raise AssertionError("o domínio abriu um socket")

    monkeypatch.setattr(socket, "socket", refuse_socket)
    process = Process()
    mark_process_up(process)

    assert process.running is True


def test_listen_address_is_loopback(tmp_path) -> None:
    _calls, launch = _recorder()
    running = start(
        launch=launch,
        which=_no_browser,
        profile_dir=tmp_path,
        folders_path=tmp_path / "folders.json",
        key_path=tmp_path / "platform-key.json",
        phone_path=tmp_path / "phone-secret.json",
        home=("127.0.0.1", 0),
    )
    try:
        assert running.listener.host == "127.0.0.1"
        assert isinstance(running.listener, Listener)
    finally:
        stop(running)


def test_root_names_process_without_product_fields(tmp_path) -> None:
    _calls, launch = _recorder()
    running = start(
        launch=launch,
        which=_no_browser,
        profile_dir=tmp_path,
        folders_path=tmp_path / "folders.json",
        key_path=tmp_path / "platform-key.json",
        phone_path=tmp_path / "phone-secret.json",
        home=("127.0.0.1", 0),
    )
    try:
        with socket.create_connection(
            (running.listener.host, running.listener.port), timeout=2
        ) as conn:
            conn.sendall(b"GET / HTTP/1.1\r\nHost: 127.0.0.1\r\nConnection: close\r\n\r\n")
            raw = b""
            while True:
                chunk = conn.recv(4096)
                if not chunk:
                    break
                raw += chunk
    finally:
        stop(running)

    head, _, body = raw.partition(b"\r\n\r\n")
    text = body.decode("utf-8").lower()
    assert _status_code(head) == b"200"
    assert "workspace-agent" in text
    assert "a janela é o editor" in text
    assert "escolher pasta" not in text
    assert ">configurações</a>" not in text
    assert ">logs</a>" not in text
    for forbidden in (
        "api_key",
        "cursor_api_key",
        "prompt",
    ):
        assert forbidden not in text


def test_stop_closes_listener(tmp_path) -> None:
    _calls, launch = _recorder()
    running = start(
        launch=launch,
        which=_no_browser,
        profile_dir=tmp_path,
        folders_path=tmp_path / "folders.json",
        key_path=tmp_path / "platform-key.json",
        phone_path=tmp_path / "phone-secret.json",
        home=("127.0.0.1", 0),
    )
    host, port = running.listener.host, running.listener.port
    stop(running)
    with pytest.raises(OSError):
        socket.create_connection((host, port), timeout=1)


def test_launcher_opens_code_oss(tmp_path) -> None:
    calls, launch = _recorder()
    running = start(
        launch=launch,
        which=_code_oss,
        profile_dir=tmp_path,
        folders_path=tmp_path / "folders.json",
        key_path=tmp_path / "platform-key.json",
        phone_path=tmp_path / "phone-secret.json",
        home=("127.0.0.1", 0),
    )
    try:
        assert calls
        args = calls[0]
        assert args[0] == "/usr/bin/code-oss"
        assert f"--user-data-dir={tmp_path}" in args
        assert any(arg.startswith("--extensionDevelopmentPath=") and arg.endswith("editor-extension") for arg in args)
        assert not any(arg.startswith("--app=") for arg in args)
        assert running.window_open is True
    finally:
        stop(running)


def test_missing_browser_keeps_listener(tmp_path) -> None:
    calls, launch = _recorder()
    running = start(
        launch=launch,
        which=_no_browser,
        profile_dir=tmp_path,
        folders_path=tmp_path / "folders.json",
        key_path=tmp_path / "platform-key.json",
        phone_path=tmp_path / "phone-secret.json",
        home=("127.0.0.1", 0),
    )
    try:
        assert calls == []
        assert running.window_open is False
        with socket.create_connection(
            (running.listener.host, running.listener.port), timeout=2
        ) as conn:
            conn.sendall(b"GET / HTTP/1.1\r\nHost: 127.0.0.1\r\nConnection: close\r\n\r\n")
            raw = conn.recv(64)
        assert _status_code(raw) == b"200"
    finally:
        stop(running)
