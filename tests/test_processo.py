from conftest import space_args
import socket

import pytest

from workspace_agent.__main__ import start, stop
from workspace_agent.core.domain import Process, mark_process_up
from workspace_agent.space.http import Listener
from conftest import with_credential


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
        **space_args(tmp_path),
        key_path=tmp_path / "platform-key.json",
        phone_path=tmp_path / "phone-secret.json",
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
        **space_args(tmp_path),
        key_path=tmp_path / "platform-key.json",
        phone_path=tmp_path / "phone-secret.json",
    )
    try:
        with socket.create_connection(
            (running.listener.host, running.listener.port), timeout=2
        ) as conn:
            conn.sendall(with_credential(b"GET / HTTP/1.1\r\nHost: 127.0.0.1\r\nConnection: close\r\n\r\n"))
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
        **space_args(tmp_path),
        key_path=tmp_path / "platform-key.json",
        phone_path=tmp_path / "phone-secret.json",
    )
    host, port = running.listener.host, running.listener.port
    stop(running)
    with pytest.raises(OSError):
        socket.create_connection((host, port), timeout=1)


def _space_runtime(tmp_path, port: object | None = None):
    from test_espacos import _done_port, _machine, _space

    machine = _machine(tmp_path)
    space = _space(machine, "workspace-acme", "ana", "acme-direct")
    _calls, launch = _recorder()
    running = start(
        space=space.id,
        data_root=machine,
        launch=launch,
        which=_no_browser,
        pick=lambda: None,
        run_port=port if port is not None else _done_port(),
    )
    return running, machine, space


def test_processo_endereco_da_janela(tmp_path) -> None:
    from workspace_agent.core.spaces import read_runtime, space_dir

    running, machine, space = _space_runtime(tmp_path)
    root = space_dir(machine, space.id)
    try:
        assert running.listener.host == "127.0.0.1"
        stored = read_runtime(root / "runtime.json")
        assert stored is not None
        assert stored["port"] == running.listener.port
        assert stored["url"] == f"http://127.0.0.1:{running.listener.port}/"
        assert stored["pid"] > 0
        assert stored["credential"] == running.credential
        assert (root / "runtime.json").stat().st_mode & 0o777 == 0o600
        notice = root / "editor" / "workspace-agent-listener.json"
        assert notice.stat().st_mode & 0o777 == 0o600
        assert not (machine / "runtime.json").exists()
    finally:
        stop(running)


def test_processo_runtime_encerrado(tmp_path, monkeypatch: pytest.MonkeyPatch) -> None:
    import fake_sdk
    from test_guia import _ask, _guide
    from workspace_agent.agent.sdk_run import SdkPort
    from workspace_agent.core.spaces import lock_is_free, space_dir

    sdk = fake_sdk.install(monkeypatch)
    port = SdkPort()
    running, machine, space = _space_runtime(tmp_path, port)
    root = space_dir(machine, space.id)
    guide = _guide(machine)
    try:
        try:
            status, _body = _ask(guide, "POST", "/runs", {"folder": "workspace-acme", "prompt": "abre o cliente"})
            assert status == 201
            client = sdk.clients[space.main.path]
            assert client.closed is False
            address = (running.listener.host, running.listener.port)
        finally:
            stop(running)
        with pytest.raises(OSError):
            socket.create_connection(address, timeout=1)
        assert client.closed is True
        assert port._loop is None
        assert running.process.running is False
        assert not (root / "runtime.json").exists()
        assert lock_is_free(root / "espaco.lock")
        # A escuta da casa é do guia: continua aceitando o segredo depois que o runtime encerra.
        status, body = _ask(guide, "GET", "/pastas")
        assert status == 200
        assert "workspace-acme" in body
        assert _ask(guide, "GET", "/pastas", secret="wsa_outro")[0] == 401
    finally:
        guide.stop()


def test_processo_guia_encerrado(tmp_path) -> None:
    from test_guia import TUNNEL_URL, _ask, _guide, _listening, _Opener
    from test_espacos import _machine

    machine = _machine(tmp_path)
    opener = _Opener()
    guide = _guide(machine, opener=opener)
    host, home_port = guide.home.host, guide.home.port
    control = guide.control.port
    try:
        assert guide.act({"action": "tunnelOn"})["tunnelAddress"] == TUNNEL_URL
        assert opener.ports == [home_port]
        assert _ask(guide, "GET", "/pastas")[0] == 200
    finally:
        guide.stop()
    assert not _listening(host, home_port)
    assert not _listening("127.0.0.1", control)
    # A ligação de saída (o cloudflared) foi fechada.
    assert opener.closed == [home_port]
    assert guide.tunnel.view().address is None


def test_launcher_opens_code_oss(tmp_path) -> None:
    calls, launch = _recorder()
    running = start(
        launch=launch,
        which=_code_oss,
        profile_dir=tmp_path,
        **space_args(tmp_path),
        key_path=tmp_path / "platform-key.json",
        phone_path=tmp_path / "phone-secret.json",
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
        **space_args(tmp_path),
        key_path=tmp_path / "platform-key.json",
        phone_path=tmp_path / "phone-secret.json",
    )
    try:
        assert calls == []
        assert running.window_open is False
        with socket.create_connection(
            (running.listener.host, running.listener.port), timeout=2
        ) as conn:
            conn.sendall(with_credential(b"GET / HTTP/1.1\r\nHost: 127.0.0.1\r\nConnection: close\r\n\r\n"))
            raw = conn.recv(64)
        assert _status_code(raw) == b"200"
    finally:
        stop(running)
