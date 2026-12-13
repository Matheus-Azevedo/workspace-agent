import json
import socket
from pathlib import Path

import pytest

from workspace_agent.__main__ import start, stop
from workspace_agent.domain import Catalog, KeyGate, Process
from workspace_agent.phone import Phone


def _recorder():
    calls: list[list[str]] = []

    def launch(args: list[str]) -> None:
        calls.append(list(args))

    return calls, launch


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


def _settings(host: str, port: int) -> dict:
    status, body = _get(host, port, "/editor/configuracoes")
    assert status == 200
    return json.loads(body)


def _home_get(host: str, port: int, path: str, presented: str | None = None) -> tuple[int, str]:
    header = f"Authorization: Bearer {presented}\r\n" if presented is not None else ""
    raw = f"GET {path} HTTP/1.1\r\nHost: 127.0.0.1\r\n{header}Connection: close\r\n\r\n".encode()
    return _exchange(host, port, raw)


def _up(tmp_path: Path, *, home: tuple[str, int] = ("127.0.0.1", 0), lan=None):
    _calls, launch = _recorder()
    return start(
        launch=launch,
        which=_no_browser,
        profile_dir=tmp_path / "profile",
        folders_path=tmp_path / "folders.json",
        pick=lambda: None,
        key_path=tmp_path / "platform-key.json",
        phone_path=tmp_path / "phone-secret.json",
        home=home,
        lan=lan if lan is not None else (lambda: "10.1.2.3"),
    )


def test_domain_does_not_receive_phone_secret(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    def refuse_socket(*_args: object, **_kwargs: object) -> None:
        raise AssertionError("o domínio abriu um socket")

    monkeypatch.setattr(socket, "socket", refuse_socket)
    process = Process()
    catalog = Catalog()
    gate = KeyGate()
    phone = Phone(tmp_path / "phone-secret.json")

    secret = phone.ensure()

    for obj in (process, catalog, gate):
        assert secret not in repr(vars(obj))


def test_secret_file_is_user_only(tmp_path: Path) -> None:
    path = tmp_path / "phone-secret.json"
    Phone(path).ensure()

    mode = path.stat().st_mode & 0o777
    assert mode == 0o600
    assert "src" not in path.parts


def test_home_rejects_missing_secret(tmp_path: Path) -> None:
    running = _up(tmp_path)
    try:
        assert running.home is not None
        secret = running.listener.phone.secret or ""
        status, body = _home_get(running.home.host, running.home.port, "/qualquer")
    finally:
        stop(running)

    assert status == 401
    assert "Pedido recusado." in body
    assert secret not in body


def test_home_rejects_wrong_secret(tmp_path: Path) -> None:
    running = _up(tmp_path)
    try:
        assert running.home is not None
        secret = running.listener.phone.secret or ""
        other = "valor-enviado-xx"
        status, body = _home_get(running.home.host, running.home.port, "/qualquer", other)
    finally:
        stop(running)

    assert status == 401
    assert other not in body
    assert secret not in body


def test_home_accepts_current_secret(tmp_path: Path) -> None:
    running = _up(tmp_path)
    try:
        assert running.home is not None
        secret = running.listener.phone.secret or ""
        status, body = _home_get(running.home.host, running.home.port, "/", secret)
    finally:
        stop(running)

    assert status == 204
    assert body == ""


def test_home_log_omits_secret(tmp_path: Path) -> None:
    running = _up(tmp_path)
    try:
        assert running.home is not None
        secret = running.listener.phone.secret or ""
        _home_get(running.home.host, running.home.port, "/casa", secret)
        line = running.home.log[-1]
    finally:
        stop(running)

    assert line == "GET /casa 204"
    assert secret not in line


def test_app_tab_without_home_has_no_address(tmp_path: Path) -> None:
    running = _up(tmp_path, home=("192.0.2.1", 9))
    try:
        assert running.home is None
        app = _settings(running.listener.host, running.listener.port)["app"]
    finally:
        stop(running)

    assert app["address"] == ""
    assert app["secret"].startswith("wsa_")


def test_stop_closes_home_listener(tmp_path: Path) -> None:
    running = _up(tmp_path)
    host, port = running.listener.host, running.listener.port
    assert running.home is not None
    home_host, home_port = running.home.host, running.home.port
    stop(running)

    with pytest.raises(OSError):
        socket.create_connection((host, port), timeout=1)
    with pytest.raises(OSError):
        socket.create_connection((home_host, home_port), timeout=1)


def test_app_tab_creates_user_only_secret(tmp_path: Path) -> None:
    path = tmp_path / "phone-secret.json"
    assert not path.exists()
    running = _up(tmp_path)
    try:
        app = _settings(running.listener.host, running.listener.port)["app"]
    finally:
        stop(running)

    assert app["secret"].startswith("wsa_")
    assert app["keyVisible"] is False
    assert path.is_file()
    assert path.stat().st_mode & 0o777 == 0o600
    page = (Path(__file__).resolve().parents[1] / "editor-extension" / "configuracoes.html").read_text(encoding="utf-8")
    assert "Segredo<input readonly" in page
    assert "Copiar segredo" in page


def test_app_tab_shows_home_address(tmp_path: Path) -> None:
    running = _up(tmp_path)
    try:
        assert running.home is not None
        app = _settings(running.listener.host, running.listener.port)["app"]
        expected = f"10.1.2.3:{running.home.port}"
    finally:
        stop(running)

    assert app["address"] == expected
