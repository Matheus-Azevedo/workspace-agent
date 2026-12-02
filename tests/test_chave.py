import json
import os
import socket
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import urlencode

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


def _post(host: str, port: int, path: str, form: dict[str, str]) -> str:
    payload = urlencode(form).encode()
    raw = (
        f"POST {path} HTTP/1.1\r\n"
        "Host: 127.0.0.1\r\n"
        "Content-Type: application/x-www-form-urlencoded\r\n"
        f"Content-Length: {len(payload)}\r\n"
        "Connection: close\r\n\r\n"
    ).encode() + payload
    return _request(host, port, raw)


def _up(tmp_path: Path, confirm):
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
        confirm=confirm,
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


def test_get_chave_without_key(tmp_path: Path) -> None:
    running = _up(tmp_path, lambda _secret: Confirmation("offline"))
    try:
        body = _get(running.listener.host, running.listener.port, "/chave").lower()
    finally:
        stop(running)

    assert "validar e gravar" in body
    assert "uma run local não começa" in body


def test_post_chave_accepted_hides_secret(tmp_path: Path) -> None:
    enviada = _enviada("uma-")
    running = _up(
        tmp_path,
        lambda _secret: Confirmation("accepted", Account("Ana", "ana@example.com")),
    )
    try:
        body = _post(
            running.listener.host,
            running.listener.port,
            "/chave",
            {"chave": enviada},
        )
    finally:
        stop(running)

    assert "Ana" in body
    assert "ana@example.com" in body
    assert enviada not in body
    stored = json.loads((tmp_path / "platform-key.json").read_text(encoding="utf-8"))
    assert stored["key"] == enviada
    assert (tmp_path / "platform-key.json").stat().st_mode & 0o777 == 0o600


def test_post_chave_accepted_without_email(tmp_path: Path) -> None:
    running = _up(tmp_path, lambda _secret: Confirmation("accepted", Account("Ana", None)))
    try:
        body = _post(
            running.listener.host,
            running.listener.port,
            "/chave",
            {"chave": _enviada("uma-")},
        )
    finally:
        stop(running)

    assert "Ana" in body
    assert "@" not in body


def test_post_empty_does_not_confirm(tmp_path: Path) -> None:
    def confirm(_secret: str) -> Confirmation:
        raise AssertionError("a conta foi chamada")

    running = _up(tmp_path, confirm)
    try:
        body = _post(running.listener.host, running.listener.port, "/chave", {"chave": "  "})
    finally:
        stop(running)

    assert "Informe a chave." in body
    assert not (tmp_path / "platform-key.json").exists()


def test_post_rejected_says_key_does_not_serve(tmp_path: Path) -> None:
    enviada = _enviada("uma-")
    running = _up(tmp_path, lambda _secret: Confirmation("rejected"))
    try:
        body = _post(
            running.listener.host,
            running.listener.port,
            "/chave",
            {"chave": enviada},
        )
    finally:
        stop(running)

    assert "Essa chave não serve." in body
    assert "Nada foi gravado." in body
    assert enviada not in body
    assert not (tmp_path / "platform-key.json").exists()


def test_post_forbidden_says_no_permission(tmp_path: Path) -> None:
    running = _up(tmp_path, lambda _secret: Confirmation("forbidden"))
    try:
        body = _post(
            running.listener.host,
            running.listener.port,
            "/chave",
            {"chave": _enviada("uma-")},
        )
    finally:
        stop(running)

    assert "Essa chave não tem permissão para agentes." in body
    assert not (tmp_path / "platform-key.json").exists()


def test_post_offline_keeps_previous_key(tmp_path: Path) -> None:
    mode = {"step": "save"}

    def confirm(_secret: str) -> Confirmation:
        if mode["step"] == "save":
            return Confirmation("accepted", Account("Ana", "ana@example.com"))
        return Confirmation("offline")

    running = _up(tmp_path, confirm)
    try:
        _post(
            running.listener.host,
            running.listener.port,
            "/chave",
            {"chave": _enviada("uma-")},
        )
        mode["step"] = "offline"
        body = _post(
            running.listener.host,
            running.listener.port,
            "/chave",
            {"chave": _enviada("nova-")},
        )
    finally:
        stop(running)

    assert "Ana" in body
    assert "Sem rede para confirmar a chave." in body


def test_replace_accepted(tmp_path: Path) -> None:
    mode = {"step": "save"}

    def confirm(_secret: str) -> Confirmation:
        if mode["step"] == "save":
            return Confirmation("accepted", Account("Ana", "ana@example.com"))
        return Confirmation("accepted", Account("Bia", "bia@example.com"))

    running = _up(tmp_path, confirm)
    try:
        host, port = running.listener.host, running.listener.port
        _post(host, port, "/chave", {"chave": _enviada("uma-")})
        dialog = _get(host, port, "/chave?acao=trocar")
        mode["step"] = "replace"
        body = _post(host, port, "/chave", {"chave": _enviada("nova-")})
    finally:
        stop(running)

    assert "Trocar a chave" in dialog
    assert "Bia" in body
    assert "Ana" not in body


def test_replace_rejected_keeps_old(tmp_path: Path) -> None:
    mode = {"step": "save"}

    def confirm(_secret: str) -> Confirmation:
        if mode["step"] == "save":
            return Confirmation("accepted", Account("Ana", "ana@example.com"))
        return Confirmation("rejected")

    running = _up(tmp_path, confirm)
    try:
        host, port = running.listener.host, running.listener.port
        _post(host, port, "/chave", {"chave": _enviada("uma-")})
        mode["step"] = "replace"
        body = _post(host, port, "/chave", {"chave": _enviada("nova-")})
    finally:
        stop(running)

    assert "Ana" in body
    assert "Essa chave não serve." in body


def test_delete_returns_to_empty(tmp_path: Path) -> None:
    running = _up(
        tmp_path,
        lambda _secret: Confirmation("accepted", Account("Ana", "ana@example.com")),
    )
    try:
        host, port = running.listener.host, running.listener.port
        _post(host, port, "/chave", {"chave": _enviada("uma-")})
        dialog = _get(host, port, "/chave?acao=apagar")
        body = _post(host, port, "/chave/apagar", {})
        allowed = running.listener.keys.gate.allows_local_run()
    finally:
        stop(running)

    assert "Apagar a chave?" in dialog
    assert "uma run local não começa" in body.lower()
    assert allowed is False
    assert not (tmp_path / "platform-key.json").exists()


def test_environment_variable_is_ignored(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    enviada = _enviada("amb-")
    monkeypatch.setenv("CURSOR_API_KEY", enviada)
    running = _up(tmp_path, lambda _secret: Confirmation("offline"))
    try:
        body = _get(running.listener.host, running.listener.port, "/chave")
    finally:
        stop(running)

    assert enviada not in body
    assert "uma run local não começa" in body.lower()
    assert not (tmp_path / "platform-key.json").exists()
    assert os.environ["CURSOR_API_KEY"] == enviada
