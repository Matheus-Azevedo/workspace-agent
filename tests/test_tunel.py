import json
import socket
import subprocess
import time
from collections.abc import Callable
from pathlib import Path

import pytest

from workspace_agent.__main__ import start, stop
from workspace_agent.domain import Catalog, KeyGate, Process
from workspace_agent.tunnel import (
    RELEASE,
    Link,
    Tunnel,
    cloudflared_command,
    install_cloudflared,
)

PUBLIC = "https://casa.trycloudflare.com"


class _Fake:
    def __init__(self, address: str | None) -> None:
        self.address = address
        self.calls: list[int] = []
        self.closed = 0
        self.on_drop: Callable[[], None] | None = None

    def open(self, port: int, on_drop: Callable[[], None]) -> Link:
        self.calls.append(port)
        self.on_drop = on_drop

        def close() -> None:
            self.closed += 1

        def alive() -> bool:
            return self.address is not None

        return Link(self.address, close, alive)

    def drop(self) -> None:
        assert self.on_drop is not None
        self.on_drop()


def _recorder():
    def launch(_args: list[str]) -> None:
        return None

    return launch


def _no_browser(_name: str) -> None:
    return None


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


def _get(host: str, port: int, path: str) -> tuple[int, str]:
    raw = f"GET {path} HTTP/1.1\r\nHost: 127.0.0.1\r\nConnection: close\r\n\r\n".encode()
    return _exchange(host, port, raw)


def _settings(running, action: dict | None = None) -> dict:
    host, port = running.listener.host, running.listener.port
    if action is None:
        status, body = _get(host, port, "/editor/configuracoes")
    else:
        payload = json.dumps(action).encode()
        raw = (
            f"POST /editor/configuracoes HTTP/1.1\r\nHost: 127.0.0.1\r\n"
            f"Content-Type: application/json\r\nContent-Length: {len(payload)}\r\nConnection: close\r\n\r\n"
        ).encode() + payload
        status, body = _exchange(host, port, raw)
    assert status == 200
    return json.loads(body)


def _settled(running) -> dict:
    """Como a aba: pergunta de novo enquanto `pending`."""
    for _ in range(100):
        doc = _settings(running)
        if not doc["pending"]:
            return doc
        time.sleep(0.05)
    raise AssertionError("a aba ficou pendente")


def _home_get(host: str, port: int, path: str, presented: str) -> tuple[int, str]:
    raw = (
        f"GET {path} HTTP/1.1\r\nHost: 127.0.0.1\r\n"
        f"Authorization: Bearer {presented}\r\nConnection: close\r\n\r\n"
    ).encode()
    return _exchange(host, port, raw)


def _up(
    tmp_path: Path,
    fake: _Fake,
    *,
    home: tuple[str, int] = ("127.0.0.1", 0),
    run_port: object | None = None,
    locate: object | None = None,
    install: object | None = None,
):
    return start(
        launch=_recorder(),
        which=_no_browser,
        profile_dir=tmp_path / "profile",
        folders_path=tmp_path / "folders.json",
        pick=lambda: None,
        key_path=tmp_path / "platform-key.json",
        phone_path=tmp_path / "phone-secret.json",
        home=home,
        lan=lambda: "10.1.2.3",
        open_tunnel=fake.open,
        run_port=run_port,
        locate=locate,
        install=install,
    )


def test_domain_does_not_receive_tunnel_address(monkeypatch: pytest.MonkeyPatch) -> None:
    def refuse_socket(*_args: object, **_kwargs: object) -> None:
        raise AssertionError("o domínio abriu um socket")

    monkeypatch.setattr(socket, "socket", refuse_socket)
    process = Process()
    catalog = Catalog()
    gate = KeyGate()
    fake = _Fake(PUBLIC)
    Tunnel(fake.open).connect(8765)

    for obj in (process, catalog, gate):
        assert "trycloudflare" not in repr(vars(obj))


def test_tunnel_on_targets_home_and_shows_https_url(tmp_path: Path) -> None:
    fake = _Fake(PUBLIC)
    running = _up(tmp_path, fake)
    try:
        assert running.home is not None
        app = _settings(running, {"action": "tunnelOn"})["app"]
        secret = running.listener.phone.secret or ""
        logs = json.dumps(running.listener.logs_document())
    finally:
        stop(running)

    assert fake.calls == [running.home.port]
    command = cloudflared_command(running.home.port)
    assert f"http://127.0.0.1:{running.home.port}" in command
    assert secret not in " ".join(command)
    assert app["tunnel"] == "on"
    assert app["tunnelAddress"] == PUBLIC
    assert app["tunnelDown"] is False
    assert PUBLIC not in logs


def test_tunnel_on_without_url_drops_address(tmp_path: Path) -> None:
    fake = _Fake(None)
    running = _up(tmp_path, fake)
    try:
        doc = _settings(running, {"action": "tunnelOn"})
    finally:
        stop(running)

    assert doc["app"]["tunnel"] == "off"
    assert doc["app"]["tunnelAddress"] == ""
    assert doc["app"]["tunnelDown"] is True
    assert doc["toast"] == {"text": "O túnel não ligou. O endereço de fora deixou de valer.", "error": True}


def test_tunnel_on_without_home_does_not_open(tmp_path: Path) -> None:
    fake = _Fake(PUBLIC)
    running = _up(tmp_path, fake, home=("192.0.2.1", 9))
    try:
        assert running.home is None
        app = _settings(running, {"action": "tunnelOn"})["app"]
    finally:
        stop(running)

    assert fake.calls == []
    assert app["tunnel"] == "off"
    assert app["tunnelDown"] is True


def test_drop_hides_url_and_keeps_home(tmp_path: Path) -> None:
    fake = _Fake(PUBLIC)
    running = _up(tmp_path, fake)
    try:
        assert running.home is not None
        _settings(running, {"action": "tunnelOn"})
        secret = running.listener.phone.secret or ""
        fake.drop()
        doc = _settings(running)
        home_status, home_body = _home_get(running.home.host, running.home.port, "/casa", secret)
        logs = json.dumps(running.listener.logs_document(), ensure_ascii=False)
    finally:
        stop(running)

    assert doc["app"]["tunnel"] == "off"
    assert doc["app"]["tunnelDown"] is True
    assert PUBLIC not in json.dumps(doc)
    assert "O caminho de fora caiu." in logs
    assert home_status == 204
    assert home_body == ""


def test_home_log_omits_public_url(tmp_path: Path) -> None:
    fake = _Fake(PUBLIC)
    running = _up(tmp_path, fake)
    try:
        assert running.home is not None
        _settings(running, {"action": "tunnelOn"})
        logged = "\n".join(running.home.log)
    finally:
        stop(running)

    assert PUBLIC not in logged


def test_app_tab_starts_off(tmp_path: Path) -> None:
    fake = _Fake(PUBLIC)
    running = _up(tmp_path, fake)
    try:
        app = _settings(running)["app"]
    finally:
        stop(running)

    assert fake.calls == []
    assert app["tunnel"] == "off"
    assert app["tunnelAddress"] == ""
    assert app["tunnelDown"] is False
    assert app["cloudflared"] == "unknown"


def test_stop_closes_tunnel_and_both_listeners(tmp_path: Path) -> None:
    class _RunPort:
        def __init__(self) -> None:
            self.closed = 0

        def close(self) -> None:
            self.closed += 1

    run_port = _RunPort()
    fake = _Fake(PUBLIC)
    running = _up(tmp_path, fake, run_port=run_port)
    assert running.home is not None
    _settings(running, {"action": "tunnelOn"})
    host, port = running.listener.host, running.listener.port
    home_host, home_port = running.home.host, running.home.port
    stop(running)

    assert fake.closed == 1
    assert run_port.closed == 1
    with pytest.raises(OSError):
        socket.create_connection((host, port), timeout=1)
    with pytest.raises(OSError):
        socket.create_connection((home_host, home_port), timeout=1)


class _Download:
    def __init__(self, payload: bytes) -> None:
        self.status = 200
        self._payload = payload

    def read(self) -> bytes:
        return self._payload

    def __enter__(self) -> "_Download":
        return self

    def __exit__(self, *_args: object) -> bool:
        return False


def test_check_finds_cloudflared_on_path(tmp_path: Path) -> None:
    running = _up(tmp_path, _Fake(PUBLIC), locate=lambda: "/opt/cloudflared")
    try:
        app = _settings(running, {"action": "tunnelCheck"})["app"]
    finally:
        stop(running)

    assert app["cloudflared"] == "present"
    assert "/opt/cloudflared" not in json.dumps(app)


def test_check_missing_offers_install_without_download(tmp_path: Path) -> None:
    calls: list[str] = []
    running = _up(
        tmp_path,
        _Fake(PUBLIC),
        locate=lambda: None,
        install=lambda: calls.append("download"),
    )
    try:
        app = _settings(running, {"action": "tunnelCheck"})["app"]
        again = _settings(running)["app"]
    finally:
        stop(running)

    assert app["cloudflared"] == "missing"
    assert app["cloudflaredAsk"] == "Instalar o cloudflared?"
    assert again["cloudflared"] == "missing"
    assert calls == []


def test_check_does_not_touch_domain(monkeypatch: pytest.MonkeyPatch) -> None:
    def refuse_socket(*_args: object, **_kwargs: object) -> None:
        raise AssertionError("o domínio abriu um socket")

    monkeypatch.setattr(socket, "socket", refuse_socket)
    process = Process()
    catalog = Catalog()
    gate = KeyGate()
    path = "/opt/cloudflared"
    Tunnel(lambda *_args: None, locate=lambda: path).check()

    assert path not in repr(process)
    assert path not in repr(catalog)
    assert path not in repr(gate)


def test_confirm_install_writes_executable(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    dest = tmp_path / "local" / "bin" / "cloudflared"
    seen: list[str] = []
    ran: list[object] = []
    monkeypatch.setattr(subprocess, "Popen", lambda *args, **_kwargs: ran.append(args))

    def urlopen(url: str, timeout: int = 0) -> _Download:
        seen.append(url)
        return _Download(b"elf-local")

    def install() -> str | None:
        return install_cloudflared(dest, machine="x86_64", urlopen=urlopen)

    def locate() -> str | None:
        return str(dest) if dest.is_file() else None

    running = _up(tmp_path, _Fake(PUBLIC), locate=locate, install=install)
    try:
        _settings(running, {"action": "tunnelCheck"})
        _settings(running, {"action": "tunnelInstall"})
        doc = _settled(running)
    finally:
        stop(running)

    arm: list[str] = []
    install_cloudflared(
        tmp_path / "arm" / "cloudflared",
        machine="aarch64",
        urlopen=lambda url, timeout=0: arm.append(url) or _Download(b"elf-arm"),
    )

    assert dest.read_bytes() == b"elf-local"
    assert dest.stat().st_mode & 0o111
    assert seen == [RELEASE + "amd64"]
    assert arm == [RELEASE + "arm64"]
    assert ran == []
    assert doc["app"]["cloudflared"] == "present"


def test_install_failure_leaves_no_binary(tmp_path: Path) -> None:
    dest = tmp_path / "local" / "bin" / "cloudflared"

    def urlopen(_url: str, timeout: int = 0) -> _Download:
        raise OSError("sem rede")

    def install() -> str | None:
        return install_cloudflared(dest, machine="x86_64", urlopen=urlopen)

    running = _up(tmp_path, _Fake(PUBLIC), locate=lambda: None, install=install)
    try:
        _settings(running, {"action": "tunnelCheck"})
        _settings(running, {"action": "tunnelInstall"})
        doc = _settled(running)
    finally:
        stop(running)

    assert not dest.exists()
    assert doc["app"]["cloudflared"] == "failed"


def test_install_unknown_arch_skips_download(tmp_path: Path) -> None:
    dest = tmp_path / "cloudflared"
    seen: list[str] = []

    def urlopen(url: str, timeout: int = 0) -> _Download:
        seen.append(url)
        raise AssertionError("download")

    def install() -> str | None:
        return install_cloudflared(dest, machine="i686", urlopen=urlopen)

    running = _up(tmp_path, _Fake(PUBLIC), locate=lambda: None, install=install)
    try:
        _settings(running, {"action": "tunnelCheck"})
        _settings(running, {"action": "tunnelInstall"})
        doc = _settled(running)
    finally:
        stop(running)

    assert seen == []
    assert not dest.exists()
    assert doc["app"]["cloudflared"] == "failed"
