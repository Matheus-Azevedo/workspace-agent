import re
import socket
from collections.abc import Callable
from pathlib import Path

import pytest

from workspace_agent.__main__ import start, stop
from workspace_agent.domain import Catalog, KeyGate, Process
from workspace_agent.tunnel import Link, Tunnel, cloudflared_command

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


def _post(host: str, port: int, path: str) -> tuple[int, str]:
    raw = (
        f"POST {path} HTTP/1.1\r\nHost: 127.0.0.1\r\n"
        "Content-Length: 0\r\nConnection: close\r\n\r\n"
    ).encode()
    return _exchange(host, port, raw)


def _home_get(host: str, port: int, path: str, presented: str) -> tuple[int, str]:
    raw = (
        f"GET {path} HTTP/1.1\r\nHost: 127.0.0.1\r\n"
        f"Authorization: Bearer {presented}\r\nConnection: close\r\n\r\n"
    ).encode()
    return _exchange(host, port, raw)


def _field(body: str, field_id: str) -> str:
    match = re.search(rf'id="{field_id}"[^>]*value="([^"]*)"', body)
    assert match is not None
    return match.group(1)


def _up(tmp_path: Path, fake: _Fake, *, home: tuple[str, int] = ("127.0.0.1", 0), run_port: object | None = None):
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


def test_ligar_shows_home_target_and_https_url(tmp_path: Path) -> None:
    fake = _Fake(PUBLIC)
    running = _up(tmp_path, fake)
    try:
        assert running.home is not None
        status, body = _post(running.listener.host, running.listener.port, "/tunel/ligar")
        secret = running.listener.phone.secret or ""
    finally:
        stop(running)

    assert status == 200
    assert fake.calls == [running.home.port]
    command = cloudflared_command(running.home.port)
    assert f"http://127.0.0.1:{running.home.port}" in command
    assert secret not in " ".join(command)
    assert _field(body, "endereco") == PUBLIC
    assert "readonly" in body
    assert "O segredo é o mesmo da página Celular." in body
    assert "Copiar endereço" in body


def test_ligar_without_url_drops_address(tmp_path: Path) -> None:
    fake = _Fake(None)
    running = _up(tmp_path, fake)
    try:
        status, body = _post(running.listener.host, running.listener.port, "/tunel/ligar")
    finally:
        stop(running)

    assert status == 200
    assert "O endereço de fora deixou de valer." in body
    assert "https://" not in body
    assert "Ligar túnel" in body


def test_ligar_without_home_does_not_open(tmp_path: Path) -> None:
    fake = _Fake(PUBLIC)
    running = _up(tmp_path, fake, home=("192.0.2.1", 9))
    try:
        assert running.home is None
        status, body = _post(running.listener.host, running.listener.port, "/tunel/ligar")
    finally:
        stop(running)

    assert status == 200
    assert fake.calls == []
    assert "O endereço de fora deixou de valer." in body


def test_drop_hides_url_and_keeps_home(tmp_path: Path) -> None:
    fake = _Fake(PUBLIC)
    running = _up(tmp_path, fake)
    try:
        assert running.home is not None
        _post(running.listener.host, running.listener.port, "/tunel/ligar")
        secret = running.listener.phone.secret or ""
        fake.drop()
        status, body = _get(running.listener.host, running.listener.port, "/tunel")
        home_status, home_body = _home_get(running.home.host, running.home.port, "/casa", secret)
    finally:
        stop(running)

    assert status == 200
    assert "O caminho de fora caiu." in body
    assert "O endereço de fora deixou de valer." in body
    assert PUBLIC not in body
    assert home_status == 204
    assert home_body == ""


def test_home_log_omits_public_url(tmp_path: Path) -> None:
    fake = _Fake(PUBLIC)
    running = _up(tmp_path, fake)
    try:
        assert running.home is not None
        _post(running.listener.host, running.listener.port, "/tunel/ligar")
        logged = "\n".join(running.home.log)
    finally:
        stop(running)

    assert PUBLIC not in logged


def test_get_tunel_starts_off_without_secret(tmp_path: Path) -> None:
    fake = _Fake(PUBLIC)
    running = _up(tmp_path, fake)
    try:
        secret = running.listener.phone.secret or ""
        status, body = _get(running.listener.host, running.listener.port, "/tunel")
    finally:
        stop(running)

    assert status == 200
    assert "Ligar túnel" in body
    assert "https://" not in body
    assert "Em casa, o endereço da página Celular continua." in body
    assert secret not in body
    assert 'name="chave"' not in body
    assert 'type="password"' not in body


def test_ligar_button_is_marked_busy_on_submit(tmp_path: Path) -> None:
    running = _up(tmp_path, _Fake(PUBLIC))
    try:
        status, body = _get(running.listener.host, running.listener.port, "/tunel")
    finally:
        stop(running)

    assert status == 200
    assert "button.disabled = true" in body
    assert 'classList.add("busy")' in body


def test_desligar_dialog_keeps_url(tmp_path: Path) -> None:
    fake = _Fake(PUBLIC)
    running = _up(tmp_path, fake)
    try:
        _post(running.listener.host, running.listener.port, "/tunel/ligar")
        status, body = _get(running.listener.host, running.listener.port, "/tunel?acao=desligar")
        still_open = fake.closed
    finally:
        stop(running)

    assert status == 200
    assert "Desligar o túnel?" in body
    assert _field(body, "endereco") == PUBLIC
    assert still_open == 0


def test_cancel_desligar_keeps_url(tmp_path: Path) -> None:
    fake = _Fake(PUBLIC)
    running = _up(tmp_path, fake)
    try:
        _post(running.listener.host, running.listener.port, "/tunel/ligar")
        _get(running.listener.host, running.listener.port, "/tunel?acao=desligar")
        status, body = _get(running.listener.host, running.listener.port, "/tunel")
        still_open = fake.closed
    finally:
        stop(running)

    assert status == 200
    assert _field(body, "endereco") == PUBLIC
    assert still_open == 0


def test_confirm_desligar_closes_link_only(tmp_path: Path) -> None:
    fake = _Fake(PUBLIC)
    running = _up(tmp_path, fake)
    try:
        assert running.home is not None
        _post(running.listener.host, running.listener.port, "/tunel/ligar")
        secret = running.listener.phone.secret or ""
        status, body = _post(running.listener.host, running.listener.port, "/tunel/desligar")
        home_status, home_body = _home_get(running.home.host, running.home.port, "/casa", secret)
    finally:
        stop(running)

    assert status == 200
    assert fake.closed == 1
    assert PUBLIC not in body
    assert home_status == 204
    assert home_body == ""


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
    _post(running.listener.host, running.listener.port, "/tunel/ligar")
    host, port = running.listener.host, running.listener.port
    home_host, home_port = running.home.host, running.home.port
    stop(running)

    assert fake.closed == 1
    assert run_port.closed == 1
    with pytest.raises(OSError):
        socket.create_connection((host, port), timeout=1)
    with pytest.raises(OSError):
        socket.create_connection((home_host, home_port), timeout=1)
