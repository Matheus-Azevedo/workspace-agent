import json
import os
import socket
import urllib.error
import urllib.request
from pathlib import Path

import pytest

from workspace_agent.__main__ import start, stop
from workspace_agent.domain import KeyGate
from workspace_agent.keys import (
    Account,
    Confirmation,
    PlatformKeys,
    confirm_account,
    default_key_path,
    write_key,
)


def _recorder():
    calls: list[list[str]] = []

    def launch(args: list[str]) -> None:
        calls.append(list(args))

    return calls, launch


def _no_browser(_name: str) -> None:
    return None


def _enviada(prefix: str) -> str:
    return prefix + "".join(chr(97 + index) for index in range(8))


def _request(host: str, port: int, raw: bytes) -> str:
    with socket.create_connection((host, port), timeout=2) as conn:
        conn.sendall(raw)
        data = b""
        while True:
            chunk = conn.recv(4096)
            if not chunk:
                break
            data += chunk
    _head, _, body = data.partition(b"\r\n\r\n")
    return body.decode("utf-8")


def _get(host: str, port: int, path: str) -> str:
    raw = f"GET {path} HTTP/1.1\r\nHost: 127.0.0.1\r\nConnection: close\r\n\r\n".encode()
    return _request(host, port, raw)


def _up(tmp_path: Path):
    _calls, launch = _recorder()
    return start(
        launch=launch,
        which=_no_browser,
        profile_dir=tmp_path / "profile",
        folders_path=tmp_path / "folders.json",
        pick=lambda: None,
        key_path=tmp_path / "platform-key.json",
        phone_path=tmp_path / "phone-secret.json",
        home=("127.0.0.1", 0),
        list_models=lambda _secret: [],
    )


class _Body:
    def __init__(self, status: int, payload: bytes) -> None:
        self.status = status
        self._payload = payload

    def read(self) -> bytes:
        return self._payload

    def __enter__(self) -> "_Body":
        return self

    def __exit__(self, *_args: object) -> bool:
        return False


def test_domain_refuses_local_run_without_key(monkeypatch: pytest.MonkeyPatch) -> None:
    def refuse_socket(*_args: object, **_kwargs: object) -> None:
        raise AssertionError("o domínio abriu um socket")

    monkeypatch.setattr(socket, "socket", refuse_socket)
    gate = KeyGate()

    assert gate.allows_local_run() is False


def test_domain_allows_local_run_when_key_is_registered(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def refuse_socket(*_args: object, **_kwargs: object) -> None:
        raise AssertionError("o domínio abriu um socket")

    monkeypatch.setattr(socket, "socket", refuse_socket)
    gate = KeyGate()
    gate.remember("Ana", "ana@example.com")

    assert gate.allows_local_run() is True
    assert gate.record is not None
    assert "key" not in vars(gate.record)


def test_save_calls_confirm_before_remembering(tmp_path: Path) -> None:
    enviada = _enviada("uma-")
    seen: list[str] = []

    def confirm(secret: str) -> Confirmation:
        seen.append(secret)
        return Confirmation("accepted", Account("Ana", "ana@example.com"))

    keys = PlatformKeys(KeyGate(), tmp_path / "platform-key.json")
    assert keys.save(enviada, confirm) is None

    assert seen == [enviada]
    assert keys.gate.record is not None
    assert keys.gate.record.name == "Ana"
    assert keys.gate.record.email == "ana@example.com"
    assert "key" not in vars(keys.gate.record)


def test_rejected_confirm_does_not_store(tmp_path: Path) -> None:
    keys = PlatformKeys(KeyGate(), tmp_path / "platform-key.json")
    assert keys.save(_enviada("uma-"), lambda _secret: Confirmation("rejected")) == "rejected"
    assert keys.gate.record is None
    assert not keys.path.exists()


def test_forbidden_confirm_does_not_store(tmp_path: Path) -> None:
    keys = PlatformKeys(KeyGate(), tmp_path / "platform-key.json")
    result = keys.save(_enviada("uma-"), lambda _secret: Confirmation("forbidden"))
    assert result == "forbidden"
    assert keys.gate.record is None


def test_offline_confirm_keeps_previous(tmp_path: Path) -> None:
    keys = PlatformKeys(KeyGate(), tmp_path / "platform-key.json")
    keys.save(
        _enviada("uma-"),
        lambda _secret: Confirmation("accepted", Account("Ana", "ana@example.com")),
    )
    assert keys.save(_enviada("nova-"), lambda _secret: Confirmation("offline")) == "offline"
    assert keys.gate.record is not None
    assert keys.gate.record.name == "Ana"


def test_replace_keeps_old_until_accept(tmp_path: Path) -> None:
    keys = PlatformKeys(KeyGate(), tmp_path / "platform-key.json")
    keys.save(
        _enviada("uma-"),
        lambda _secret: Confirmation("accepted", Account("Ana", "ana@example.com")),
    )
    keys.save(_enviada("nova-"), lambda _secret: Confirmation("rejected"))
    assert keys.gate.record is not None
    assert keys.gate.record.name == "Ana"
    keys.save(
        _enviada("boa-"),
        lambda _secret: Confirmation("accepted", Account("Bia", None)),
    )
    assert keys.gate.record.name == "Bia"
    assert keys.gate.record.email is None


def test_delete_forgets_key(tmp_path: Path) -> None:
    path = tmp_path / "platform-key.json"
    keys = PlatformKeys(KeyGate(), path)
    keys.save(
        _enviada("uma-"),
        lambda _secret: Confirmation("accepted", Account("Ana", None)),
    )
    keys.delete()
    assert keys.gate.allows_local_run() is False
    assert not path.exists()


def test_file_is_user_only_and_outside_repo(tmp_path: Path) -> None:
    enviada = _enviada("uma-")
    path = tmp_path / "platform-key.json"
    write_key(path, enviada, "Ana", "ana@example.com")
    repo = Path(__file__).resolve().parents[1]

    assert (path.stat().st_mode & 0o777) == 0o600
    assert repo not in path.parents
    assert repo not in default_key_path().parents
    stored = json.loads(path.read_text(encoding="utf-8"))
    assert stored["name"] == "Ana"
    assert stored["key"] == enviada


def test_account_maps_status() -> None:
    enviada = _enviada("mapa-")

    def open_ok(request: urllib.request.Request, timeout: int) -> _Body:
        assert request.full_url == "https://api.cursor.com/v1/me"
        assert request.get_header("Authorization") == f"Bearer {enviada}"
        assert timeout == 10
        return _Body(200, b'{"apiKeyName":"Ana","userEmail":"ana@example.com"}')

    accepted = confirm_account(enviada, open_ok)
    assert accepted.kind == "accepted"
    assert accepted.account is not None
    assert accepted.account.name == "Ana"
    assert accepted.account.email == "ana@example.com"

    def open_without_email(_request: object, timeout: int) -> _Body:
        assert timeout == 10
        return _Body(200, b'{"apiKeyName":"Ana"}')

    without_email = confirm_account(enviada, open_without_email)
    assert without_email.account is not None
    assert without_email.account.email is None

    def open_without_name(_request: object, timeout: int) -> _Body:
        assert timeout == 10
        return _Body(200, b'{"userEmail":"ana@example.com"}')

    assert confirm_account(enviada, open_without_name).kind == "unconfirmed"

    def open_status(code: int):
        def _open(request: urllib.request.Request, timeout: int) -> _Body:
            assert timeout == 10
            raise urllib.error.HTTPError(request.full_url, code, "no", None, None)

        return _open

    assert confirm_account(enviada, open_status(401)).kind == "rejected"
    assert confirm_account(enviada, open_status(403)).kind == "forbidden"

    def open_offline(_request: object, timeout: int) -> _Body:
        assert timeout == 10
        raise urllib.error.URLError("sem")

    assert confirm_account(enviada, open_offline).kind == "offline"


def test_environment_variable_is_ignored(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    enviada = _enviada("amb-")
    monkeypatch.setenv("CURSOR_API_KEY", enviada)
    running = _up(tmp_path)
    try:
        body = _get(running.listener.host, running.listener.port, "/editor/configuracoes")
        allowed = running.listener.keys.gate.allows_local_run()
    finally:
        stop(running)

    assert enviada not in body
    assert json.loads(body)["accounts"] == []
    assert allowed is False
    assert not (tmp_path / "platform-key.json").exists()
    assert os.environ["CURSOR_API_KEY"] == enviada
