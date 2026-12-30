from conftest import space_args
import json
import os
import socket
import urllib.error
import urllib.request
from pathlib import Path

import pytest

from workspace_agent.__main__ import start, stop
from workspace_agent.core.domain import KeyGate
from workspace_agent.accounts.keys import (
    Account,
    Confirmation,
    PlatformKeys,
    confirm_account,
    default_key_path,
    write_key,
)
from conftest import with_credential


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
        conn.sendall(with_credential(raw))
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
        **space_args(tmp_path),
        pick=lambda: None,
        key_path=tmp_path / "platform-key.json",
        phone_path=tmp_path / "phone-secret.json",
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
    assert json.loads(body)["detail"] is None
    assert allowed is False
    assert not (tmp_path / "platform-key.json").exists()
    assert os.environ["CURSOR_API_KEY"] == enviada


def test_chave_duas_gravacoes_juntas(tmp_path: Path, monkeypatch) -> None:
    """O Início adiciona contas enquanto um espaço troca a chave de outra: `accounts.json` tem as duas."""
    import threading
    import time

    from workspace_agent.core import copy_store
    from workspace_agent.space.settings import accounts as accounts_tab
    from workspace_agent.core.copy_store import put_account, read_accounts
    from workspace_agent.space.editor_settings import EditorSettings

    accounts = tmp_path / "accounts.json"
    put_account(accounts, "ana", "Ana", "ana@acme.example", "crsr_ana_inicial")
    original = copy_store.read_accounts

    def slow(path: Path) -> dict[str, object]:
        found = original(path)
        time.sleep(0.002)
        return found

    monkeypatch.setattr(copy_store, "read_accounts", slow)
    monkeypatch.setattr(accounts_tab, "read_accounts", slow)
    space = tmp_path / "espacos" / "workspace-acme"
    board = EditorSettings(space, machine_root=tmp_path, account="ana")
    start = threading.Barrier(2)

    def inicio() -> None:
        start.wait()
        for number in range(15):
            put_account(accounts, f"conta-{number}", f"Conta {number}", None, f"crsr_conta_{number}", active=False)

    def espaco() -> None:
        start.wait()
        for number in range(15):
            assert board.accounts._set_key("ana", f"crsr_ana_{number}") is None

    threads = [threading.Thread(target=inicio), threading.Thread(target=espaco)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=30)
    doc = read_accounts(accounts)
    by_id = {item["id"]: item for item in doc["accounts"]}
    assert {f"conta-{number}" for number in range(15)} <= set(by_id)
    assert by_id["ana"]["key"] == "crsr_ana_14"
    assert (tmp_path / "accounts.lock").is_file()
    assert oct(accounts.stat().st_mode & 0o777) == oct(0o600)


# `espacos`: a conta é fixa na janela, Trocar confere a chave e as contas ficam no Início (2.11).


def _fixed_board(machine: Path, space, confirm):
    from workspace_agent.space.editor_settings import EditorSettings
    from workspace_agent.core.spaces import space_dir

    board = EditorSettings(
        space_dir(machine, space.id),
        machine_root=machine,
        account=space.account,
        skill_roots=(None, None, None),
    )
    board.confirm = confirm
    board.space = {"id": space.id, "name": space.name, "color": space.color}
    return board


def _on(board, action: dict[str, object]) -> str | None:
    from test_espacos import _apply

    return _apply(board, action)


def _ana(machine: Path):
    from workspace_agent.core.copy_store import put_account

    put_account(machine / "accounts.json", "ana", "Chave antiga", "ana@acme.example", "crsr_ana_antiga_123456")


def test_chave_nova_aceita(tmp_path: Path) -> None:
    from workspace_agent.core.copy_store import account_key
    from test_espacos import _dirs, _space

    machine = tmp_path / "maquina"
    machine.mkdir()
    _ana(machine)
    acme = _space(machine, "workspace-acme", "ana", "acme-direct")
    loja = _space(machine, "workspace-loja", "ana", "loja-api")
    accepting = lambda _key: Confirmation("accepted", Account("Chave nova", "ANA@acme.example"))  # noqa: E731
    board = _fixed_board(machine, acme, accepting)
    other = _fixed_board(machine, loja, accepting)
    assert _on(board, {"action": "replaceKey", "id": "ana", "key": "crsr_ana_nova_654321"}) is None
    assert account_key(machine / "accounts.json", "ana") == "crsr_ana_nova_654321"
    assert other.key_of("ana") == "crsr_ana_nova_654321"
    assert (machine / "accounts.json").stat().st_mode & 0o777 == 0o600
    shown = board.accounts.detail(board.accounts.listed())
    assert shown is not None and shown["name"] == "Chave nova" and shown["keyNotice"] == ""
    assert "crsr_ana_nova_654321" not in json.dumps(board._space_document(board.accounts.listed(), {"fileIcon": "None"}, (), None))  # type: ignore[arg-type]


def test_chave_nova_recusada(tmp_path: Path) -> None:
    from workspace_agent.core.copy_store import account_key
    from workspace_agent.space.settings.texts import KEY_OFFLINE, KEY_REFUSED
    from test_espacos import _space

    machine = tmp_path / "maquina"
    machine.mkdir()
    _ana(machine)
    acme = _space(machine, "workspace-acme", "ana", "acme-direct")
    for kind, text in (("rejected", KEY_REFUSED), ("forbidden", KEY_REFUSED), ("offline", KEY_OFFLINE)):
        board = _fixed_board(machine, acme, lambda _key, kind=kind: Confirmation(kind))
        assert _on(board, {"action": "replaceKey", "id": "ana", "key": "crsr_ana_nova_654321"}) in {"rejected", "offline"}
        assert account_key(machine / "accounts.json", "ana") == "crsr_ana_antiga_123456"
        assert board.accounts.key_notice == text
        assert board.accounts.detail(board.accounts.listed())["keyNotice"] == text  # type: ignore[index]


def test_chave_chave_de_outra_conta(tmp_path: Path) -> None:
    from workspace_agent.core.copy_store import account_key, put_account
    from workspace_agent.space.settings.texts import ASK_OTHER_NAME, OTHER_ACCOUNT
    from test_espacos import _space

    machine = tmp_path / "maquina"
    machine.mkdir()
    _ana(machine)
    acme = _space(machine, "workspace-acme", "ana", "acme-direct")
    before = (machine / "accounts.json").read_text(encoding="utf-8")
    board = _fixed_board(machine, acme, lambda _key: Confirmation("accepted", Account("Chave nova", "bia@orion.example")))
    assert _on(board, {"action": "replaceKey", "id": "ana", "key": "crsr_bia_999999"}) == "other_account"
    assert (machine / "accounts.json").read_text(encoding="utf-8") == before
    assert board.accounts.key_notice == OTHER_ACCOUNT == "Essa chave é de outra conta. Para usar outra conta, crie outro espaço."
    # Sem e-mail dos dois lados, o nome da chave decide; se diferir, a pessoa confirma.
    put_account(machine / "accounts.json", "sem-mail", "Chave A", None, "crsr_sem_mail_123456", active=False)
    semail = _space(machine, "workspace-solto", "sem-mail", "solto")
    asking = _fixed_board(machine, semail, lambda _key: Confirmation("accepted", Account("Chave B", None)))
    assert _on(asking, {"action": "replaceKey", "id": "sem-mail", "key": "crsr_sem_mail_654321"}) == "confirm"
    assert asking.accounts.key_notice == ASK_OTHER_NAME and asking.accounts.key_ask is True
    assert account_key(machine / "accounts.json", "sem-mail") == "crsr_sem_mail_123456"
    assert _on(asking, {"action": "replaceKey", "id": "sem-mail", "key": "crsr_sem_mail_654321", "confirmed": True}) is None
    assert account_key(machine / "accounts.json", "sem-mail") == "crsr_sem_mail_654321"


def test_chave_apagar(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from workspace_agent.core.copy_store import account_key
    from test_espacos import _Launchers, _close, _create, _dirs, _done_port, _lobby, _local, _open_space, _phone
    from workspace_agent.core.spaces import read_space, space_dir

    _Launchers(tmp_path, monkeypatch)
    machine = tmp_path / "maquina"
    machine.mkdir()
    _ana(machine)
    lobby = _lobby(machine)
    _create(lobby, "workspace-acme", "ana", _dirs(machine, "acme-direct"))
    _create(lobby, "workspace-loja", "ana", _dirs(machine, "loja-api"))
    (space_dir(machine, "workspace-acme") / "conversations.json").write_text('{"conversations": []}', encoding="utf-8")
    (machine / "browser" / "ana").mkdir(parents=True, exist_ok=True)
    document = lobby.document()
    assert document["accounts"][0]["usedBy"] == ["workspace-acme", "workspace-loja"]  # type: ignore[index]
    unconfirmed = lobby.apply({"action": "eraseAccount", "id": "ana"})
    assert account_key(machine / "accounts.json", "ana") is not None
    assert unconfirmed["notice"]["kind"] == "leve"  # type: ignore[index]
    after = lobby.apply({"action": "eraseAccount", "id": "ana", "confirm": True})
    assert account_key(machine / "accounts.json", "ana") is None
    assert not (machine / "browser" / "ana").exists()
    assert [(item["name"], item["noAccount"]) for item in after["spaces"]] == [  # type: ignore[index]
        ("workspace-acme", True),
        ("workspace-loja", True),
    ]
    assert (space_dir(machine, "workspace-acme") / "conversations.json").is_file()
    assert read_space(machine, "workspace-acme") is not None
    # Uma run local nesse espaço não começa por falta de chave.
    port = _done_port()
    app = _open_space(machine, read_space(machine, "workspace-acme"), port)  # type: ignore[arg-type]
    try:
        status, _body = _phone(app, "POST", "/runs", {"folder": "workspace-acme", "prompt": "oi"})
        assert status == 409
        assert port.opened == []
        assert _local(app, "GET", "/editor/chat")[0] == 200
    finally:
        _close(app)


def test_chave_conta_nova_pelo_formulario(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from workspace_agent.core.copy_store import account_key
    from test_espacos import _Launchers, _accepting, _create, _dirs, _lobby

    _Launchers(tmp_path, monkeypatch)
    machine = tmp_path / "maquina"
    machine.mkdir()
    secret = "crsr_nova_chave_secreta_123456"
    lobby = _lobby(machine, confirm=_accepting("Bia", "bia@orion.example"))
    refused = _lobby(machine, confirm=lambda _key: Confirmation("rejected"))
    nothing = refused.apply({"action": "addAccount", "key": secret})
    assert nothing["refused"] == "key" and nothing["accounts"] == []
    assert not (machine / "accounts.json").exists()
    offline = _lobby(machine, confirm=lambda _key: Confirmation("offline")).apply({"action": "addAccount", "key": secret})
    assert offline["refused"] == "offline" and not (machine / "accounts.json").exists()
    document = lobby.apply({"action": "addAccount", "key": secret})
    added = str(document["added"])
    assert [item["id"] for item in document["accounts"]] == [added]  # type: ignore[index]
    assert document["accounts"][0]["email"] == "bia@orion.example"  # type: ignore[index]
    assert secret not in json.dumps(document)
    assert account_key(machine / "accounts.json", added) == secret
    created = _create(lobby, "workspace-orion", added, _dirs(machine, "orion-api"))
    assert created["created"] == "workspace-orion"
    again = lobby.apply({"action": "addAccount", "key": secret + "2"})
    assert again["added"] == added


def test_chave_sem_troca_na_janela(tmp_path: Path) -> None:
    from workspace_agent.core.copy_store import put_account
    from test_espacos import _space

    machine = tmp_path / "maquina"
    machine.mkdir()
    _ana(machine)
    put_account(machine / "accounts.json", "bia", "Bia", "bia@orion.example", "crsr_bia_123456", active=False)
    acme = _space(machine, "workspace-acme", "ana", "acme-direct")
    board = _fixed_board(machine, acme, lambda _key: Confirmation("offline"))
    document = board.document(
        *_arguments(machine),
    )
    assert document["fixed"] is True
    assert document["tabs"][0] == "Detalhes"
    assert "accounts" not in document
    detail = document["detail"]
    assert detail["id"] == "ana" and detail["email"] == "ana@acme.example"  # type: ignore[index]
    assert "back" not in detail and "erase" not in detail["key"]  # type: ignore[operator, index]
    assert "crsr_ana_antiga_123456" not in json.dumps(document)
    for action in ("activate", "addAccount", "editAccount", "signOut", "erase", "clearKey"):
        before = (machine / "accounts.json").read_text(encoding="utf-8")
        assert _on(board, {"action": action, "id": "bia", "name": "x", "key": "k"}) == "fixed"
        assert (machine / "accounts.json").read_text(encoding="utf-8") == before
    assert board.ctx.own_account() == "ana"


def _arguments(machine: Path):
    from workspace_agent.core.domain import Catalog
    from workspace_agent.core.folders import Folders
    from workspace_agent.network.phone import Phone
    from workspace_agent.network.tunnel import Tunnel

    return (
        Folders(Catalog(), machine / "folders.json"),
        Phone(machine / "phone-secret.json", "wsa_segredo"),
        None,
        Tunnel(lambda _port, _drop: None),  # type: ignore[arg-type, return-value]
    )
