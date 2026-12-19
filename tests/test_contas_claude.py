"""Cenários de `claude-na-run`, tasks 2.1 a 2.3: provedor da conta, conferência da chave Claude e contas no Início.

Sem rede: a conferência usa um `open_url` falso e a chave é sempre de mentira.
"""

from __future__ import annotations

import io
import json
import urllib.error
import urllib.request
from pathlib import Path

import pytest

from workspace_agent.claude_keys import confirm_claude_key
from workspace_agent.copy_store import account_of, account_key, provider_of, put_account, read_accounts
from workspace_agent.spaces import create_space, read_space, space_dir

CLAUDE_KEY = "sk-ant-api03-chave-de-mentira-123456"
OTHER_KEY = "sk-ant-api03-outra-chave-de-mentira-654321"
CURSOR_KEY = "crsr_ana_chave_123456"
MODELS = {
    "data": [
        {"type": "model", "id": "claude-sonnet-fake", "display_name": "Claude Sonnet Fake"},
        {"type": "model", "id": "claude-haiku-fake", "display_name": "Claude Haiku Fake"},
    ],
    "has_more": False,
}


class _Response:
    def __init__(self, status: int, body: object) -> None:
        self.status = status
        self._raw = json.dumps(body).encode("utf-8")

    def __enter__(self) -> "_Response":
        return self

    def __exit__(self, *_args: object) -> None:
        return None

    def read(self) -> bytes:
        return self._raw


class _Anthropic:
    """O `open_url` falso: responde 200, um código de erro ou falta de rede, e guarda os pedidos."""

    def __init__(self, status: int = 200, offline: bool = False) -> None:
        self.status = status
        self.offline = offline
        self.requests: list[urllib.request.Request] = []

    def __call__(self, request: urllib.request.Request, timeout: float = 0) -> _Response:
        self.requests.append(request)
        if self.offline:
            raise urllib.error.URLError("sem rede")
        if self.status != 200:
            raise urllib.error.HTTPError(request.full_url, self.status, "erro", {}, io.BytesIO(b"{}"))  # type: ignore[arg-type]
        return _Response(200, MODELS)

    def confirm(self):
        return lambda key: confirm_claude_key(key, open_url=self)


def _machine(tmp_path: Path) -> Path:
    machine = tmp_path / "maquina"
    machine.mkdir(parents=True, exist_ok=True)
    put_account(machine / "accounts.json", "ana", "Ana", None, CURSOR_KEY, active=True)
    return machine


def _lobby(machine: Path, anthropic: _Anthropic | None = None, **kwargs: object):
    from test_espacos import _lobby as lobby

    if anthropic is not None:
        kwargs["confirm_claude"] = anthropic.confirm()
    return lobby(machine, **kwargs)


def _add_claude(lobby, name: str = "pessoal", key: str = CLAUDE_KEY) -> dict[str, object]:
    return lobby.apply({"action": "addAccount", "provider": "claude", "name": name, "key": key})


def _accounts_raw(machine: Path) -> bytes:
    return (machine / "accounts.json").read_bytes()


# 2.1 — provedor da conta e do espaço


def test_conta_sem_provedor_e_cursor(tmp_path: Path) -> None:
    machine = tmp_path / "maquina"
    machine.mkdir()
    (machine / "accounts.json").write_text(
        json.dumps({"active": "ana", "accounts": [{"id": "ana", "name": "Ana", "email": None, "key": CURSOR_KEY}]}),
        encoding="utf-8",
    )
    assert provider_of(read_accounts(machine / "accounts.json")["accounts"][0]) == "cursor"
    found = account_of(machine / "accounts.json", "ana")
    assert found is not None and found.provider == "cursor" and found.key == CURSOR_KEY
    assert account_of(machine / "accounts.json", "outra") is None
    space, error = create_space(machine, "Loja", "ana", _folders(tmp_path, "loja"))
    assert error is None and space is not None
    document = _lobby(machine).apply({"action": "load"})
    row = document["spaces"][0]
    assert row["noAccount"] is False and row["provider"] == "cursor"
    assert document["accounts"][0]["provider"] == "cursor"
    assert "Claude" not in json.dumps(document["accounts"])


def test_account_of_nao_mostra_a_chave_no_repr(tmp_path: Path) -> None:
    machine = _machine(tmp_path)
    found = account_of(machine / "accounts.json", "ana")
    assert found is not None
    assert CURSOR_KEY not in repr(found) and CURSOR_KEY not in str(found)


def test_topo_sem_chave_com_conta_claude(tmp_path: Path) -> None:
    machine = _machine(tmp_path)
    path = machine / "accounts.json"
    assert json.loads(path.read_text(encoding="utf-8"))["key"] == CURSOR_KEY
    put_account(path, "pessoal", "pessoal", None, CLAUDE_KEY, active=True, provider="claude")
    top = json.loads(path.read_text(encoding="utf-8"))
    assert top["active"] == "pessoal"
    assert "key" not in top
    assert CLAUDE_KEY not in json.dumps({key: value for key, value in top.items() if key != "accounts"})
    # A chave Claude fica só na conta dela, e o arquivo segue 0600.
    assert account_key(path, "pessoal") == CLAUDE_KEY
    assert oct(path.stat().st_mode & 0o777) == oct(0o600)
    from workspace_agent.keys import read_platform_key

    assert read_platform_key(path) is None
    assert account_of(path, "pessoal").provider == "claude"  # type: ignore[union-attr]


def _folders(tmp_path: Path, *names: str):
    from test_espacos import _dirs

    return _dirs(tmp_path, *names)


def test_espaco_claude_sem_chave_do_cursor(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from test_espacos import _close, _done_port, _local, _open_space, _phone

    machine = _machine(tmp_path)
    put_account(machine / "accounts.json", "pessoal", "pessoal", None, CLAUDE_KEY, active=False, provider="claude")
    space, error = create_space(machine, "Pesquisa", "pessoal", _folders(tmp_path, "pesquisa"), provider="claude")
    assert error is None and space is not None
    seen: list[str] = []
    asked: list[str] = []

    def spy(request: urllib.request.Request, *_args: object, **_kwargs: object) -> object:
        seen.append(request.full_url + " " + " ".join(str(value) for value in request.header_items()))
        raise urllib.error.URLError("sem rede em teste")

    monkeypatch.setattr(urllib.request, "urlopen", spy)

    def list_models(key: str) -> list[object]:
        asked.append(key)
        return []

    port = _done_port()
    app = _open_space(machine, space, port, list_models=list_models)
    try:
        settings = app.running.listener
        document = settings.settings_document()
        detail = document["detail"]
        assert detail["provider"] == "claude"
        assert detail["usage"]["unread"] is False
        assert CLAUDE_KEY not in json.dumps(document)
        assert app.running.listener.models_now() == []
        # Task 6.1: o celular lê a lista Claude do espaço (aqui a rede falha: `failed`); nada vai ao Cursor.
        status, body = _phone(app, "GET", "/modelos")
        assert status == 200 and json.loads(body)["failed"] is True
        assert not [url for url in seen if "cursor.com" in url]
        assert _local(app, "GET", "/editor/chat")[0] == 200
        # Task 5.2: a run do espaço Claude lê a chave da conta do espaço; só o Cursor não a recebe.
        status, body = _phone(app, "POST", "/runs", {"folder": "Pesquisa", "prompt": "oi"})
        assert status == 201, body
    finally:
        _close(app)
    assert asked == []
    assert [item.api_key for item in port.opened] == [CLAUDE_KEY]
    assert not [item for item in seen if CLAUDE_KEY in item and "anthropic.com" not in item]
    assert not [item for item in seen if "cursor" in item]


def test_espaco_nasce_com_provedor(tmp_path: Path) -> None:
    machine = _machine(tmp_path)
    lobby = _lobby(machine, _Anthropic())
    assert _add_claude(lobby)["added"] == "pessoal"
    folders = _folders(tmp_path, "pesquisa", "loja")
    from test_espacos import _create

    created = _create(lobby, "Pesquisa", "pessoal", folders[:1])
    assert created["created"] == "pesquisa"
    stored = json.loads((space_dir(machine, "pesquisa") / "espaco.json").read_text(encoding="utf-8"))
    assert stored["account"] == "pessoal" and stored["provider"] == "claude"
    assert read_space(machine, "pesquisa").provider == "claude"  # type: ignore[union-attr]
    _create(lobby, "Loja", "ana", folders[1:])
    assert json.loads((space_dir(machine, "loja") / "espaco.json").read_text(encoding="utf-8"))["provider"] == "cursor"
    # Renomear e editar diretórios não mudam o provedor.
    lobby.apply({"action": "renameSpace", "id": "pesquisa", "name": "Pesquisa nova"})
    assert read_space(machine, "pesquisa").provider == "claude"  # type: ignore[union-attr]


def test_escolher_conta_mesmo_provedor(tmp_path: Path) -> None:
    from workspace_agent.copy_store import forget_account

    machine = _machine(tmp_path)
    put_account(machine / "accounts.json", "pessoal", "pessoal", None, CLAUDE_KEY, active=False, provider="claude")
    put_account(machine / "accounts.json", "trabalho", "trabalho", None, OTHER_KEY, active=False, provider="claude")
    put_account(machine / "accounts.json", "cursor-1", "Cursor 1", None, "crsr_outra_999999", active=False)
    space, error = create_space(machine, "Pesquisa", "pessoal", _folders(tmp_path, "pesquisa"), provider="claude")
    assert error is None and space is not None
    forget_account(machine, "pessoal")
    lobby = _lobby(machine)
    row = next(item for item in lobby.apply({"action": "load"})["spaces"] if item["id"] == "pesquisa")
    assert row["noAccount"] is True
    assert [item["id"] for item in row["choices"]] == ["trabalho"]
    refused = lobby.apply({"action": "chooseAccount", "id": "pesquisa", "account": "cursor-1"})
    assert refused["refused"] == "wrong_provider"
    assert read_space(machine, "pesquisa").account == "pessoal"  # type: ignore[union-attr]
    lobby.apply({"action": "chooseAccount", "id": "pesquisa", "account": "trabalho"})
    chosen = read_space(machine, "pesquisa")
    assert chosen is not None and chosen.account == "trabalho" and chosen.provider == "claude"


def test_espaco_migrado_e_cursor(tmp_path: Path) -> None:
    machine = _machine(tmp_path)
    space, _error = create_space(machine, "Antigo", "ana", _folders(tmp_path, "antigo"))
    assert space is not None
    path = space_dir(machine, "antigo") / "espaco.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    data.pop("provider")
    path.write_text(json.dumps(data), encoding="utf-8")
    assert read_space(machine, "antigo").provider == "cursor"  # type: ignore[union-attr]
    data["provider"] = "desconhecido"
    path.write_text(json.dumps(data), encoding="utf-8")
    assert read_space(machine, "antigo").provider == "cursor"  # type: ignore[union-attr]


# 2.2 — conferir a chave Claude antes de gravar


def test_chave_claude_aceita_grava(tmp_path: Path) -> None:
    machine = _machine(tmp_path)
    anthropic = _Anthropic()
    lobby = _lobby(machine, anthropic)
    document = _add_claude(lobby)
    assert document["added"] == "pessoal"
    stored = {item["id"]: item for item in read_accounts(machine / "accounts.json")["accounts"]}
    assert stored["pessoal"]["provider"] == "claude" and stored["pessoal"]["key"] == CLAUDE_KEY
    assert stored["pessoal"]["email"] is None
    row = next(item for item in document["accounts"] if item["id"] == "pessoal")
    assert row["providerLabel"] == "Claude"
    assert CLAUDE_KEY not in json.dumps(document)
    assert "Claude Code" not in json.dumps(document, ensure_ascii=False)
    assert oct((machine / "accounts.json").stat().st_mode & 0o777) == oct(0o600)
    assert (machine / "browser" / "pessoal").is_dir()
    assert (machine / "accounts.lock").is_file()
    # O pedido foi ao `GET /v1/models` da Anthropic, com a chave só no cabeçalho.
    request = anthropic.requests[0]
    assert request.get_method() == "GET"
    assert request.full_url.startswith("https://api.anthropic.com/v1/models")
    assert request.get_header("X-api-key") == CLAUDE_KEY
    assert request.get_header("Anthropic-version") == "2023-06-01"
    assert CLAUDE_KEY not in request.full_url


def test_chave_claude_aceita_traz_a_lista_de_modelos() -> None:
    outcome = confirm_claude_key(CLAUDE_KEY, open_url=_Anthropic())
    assert outcome.kind == "accepted"
    assert [(item.id, item.display_name) for item in outcome.models] == [
        ("claude-sonnet-fake", "Claude Sonnet Fake"),
        ("claude-haiku-fake", "Claude Haiku Fake"),
    ]


def test_chave_claude_recusada_nao_grava(tmp_path: Path) -> None:
    machine = _machine(tmp_path)
    before = _accounts_raw(machine)
    lobby = _lobby(machine, _Anthropic(status=401))
    document = _add_claude(lobby)
    assert _accounts_raw(machine) == before
    assert document["refused"] == "key" and "added" not in document
    assert "recusou" in document["notice"]["text"] and document["notice"]["kind"] == "falha"
    assert CLAUDE_KEY not in json.dumps(document)
    assert confirm_claude_key(CLAUDE_KEY, open_url=_Anthropic(status=401)).kind == "rejected"
    assert confirm_claude_key(CLAUDE_KEY, open_url=_Anthropic(status=403)).kind == "forbidden"
    forbidden = _add_claude(_lobby(machine, _Anthropic(status=403)))
    assert forbidden["refused"] == "key" and _accounts_raw(machine) == before


def test_chave_claude_sem_rede_nao_grava(tmp_path: Path) -> None:
    machine = _machine(tmp_path)
    before = _accounts_raw(machine)
    document = _add_claude(_lobby(machine, _Anthropic(offline=True)))
    assert _accounts_raw(machine) == before
    assert document["refused"] == "offline"
    assert "Não foi possível conferir a chave" in document["notice"]["text"]
    assert confirm_claude_key(CLAUDE_KEY, open_url=_Anthropic(offline=True)).kind == "offline"
    assert confirm_claude_key(CLAUDE_KEY, open_url=_Anthropic(status=500)).kind == "offline"
    assert not (machine / "browser" / "pessoal").exists()


def test_adicionar_claude_pede_nome_e_chave_antes_de_conferir(tmp_path: Path) -> None:
    machine = _machine(tmp_path)
    anthropic = _Anthropic()
    lobby = _lobby(machine, anthropic)
    assert _add_claude(lobby, name="")["refused"] == "name"
    assert _add_claude(lobby, key="")["refused"] == "key"
    assert lobby.apply({"action": "addAccount", "provider": "outro", "key": "x"})["refused"] == "provider"
    assert anthropic.requests == []
    # O provedor ausente segue sendo o Cursor, como na `espacos`.
    cursor = lobby.apply({"action": "addAccount", "key": CURSOR_KEY})
    assert cursor["added"] and anthropic.requests == []


def test_conta_claude_repetida_nao_sobrescreve_a_outra(tmp_path: Path) -> None:
    machine = _machine(tmp_path)
    lobby = _lobby(machine, _Anthropic())
    assert _add_claude(lobby)["added"] == "pessoal"
    second = _add_claude(lobby, key=OTHER_KEY)["added"]
    assert second != "pessoal"
    assert account_key(machine / "accounts.json", "pessoal") == CLAUDE_KEY
    assert account_key(machine / "accounts.json", second) == OTHER_KEY


# 2.3 — conta Claude em Contas, Novo espaço, Trocar e Apagar


def _claude_board(tmp_path: Path, anthropic: _Anthropic):
    from test_chave import _fixed_board

    machine = _machine(tmp_path)
    put_account(machine / "accounts.json", "pessoal", "pessoal", None, CLAUDE_KEY, active=False, provider="claude")
    space, error = create_space(machine, "Pesquisa", "pessoal", _folders(tmp_path, "pesquisa"), provider="claude")
    assert error is None and space is not None
    board = _fixed_board(machine, space, lambda _key: pytest.fail("a conta Claude não confere no Cursor"))
    board.confirm_claude = anthropic.confirm()
    return machine, board


def test_trocar_chave_claude_ruim_mantem_antiga(tmp_path: Path) -> None:
    from test_chave import _on

    machine, board = _claude_board(tmp_path, _Anthropic(status=401))
    before = _accounts_raw(machine)
    assert _on(board, {"action": "replaceKey", "id": "pessoal", "key": OTHER_KEY}) == "rejected"
    assert _on(board, {"action": "replaceKey", "id": "pessoal", "key": OTHER_KEY, "confirmed": True}) == "rejected"
    assert account_key(machine / "accounts.json", "pessoal") == CLAUDE_KEY
    assert _accounts_raw(machine) == before
    assert "recusou" in board.key_notice and board.key_ask is False
    board.confirm_claude = _Anthropic(offline=True).confirm()
    assert _on(board, {"action": "replaceKey", "id": "pessoal", "key": OTHER_KEY, "confirmed": True}) == "offline"
    assert account_key(machine / "accounts.json", "pessoal") == CLAUDE_KEY


def test_trocar_chave_claude_pede_confirmacao(tmp_path: Path) -> None:
    from test_chave import _on

    machine, board = _claude_board(tmp_path, _Anthropic())
    before = _accounts_raw(machine)
    assert _on(board, {"action": "replaceKey", "id": "pessoal", "key": OTHER_KEY}) == "confirm"
    assert board.key_ask is True
    assert "organização" in board.key_notice and "Use uma chave da mesma organização" in board.key_notice
    assert account_key(machine / "accounts.json", "pessoal") == CLAUDE_KEY
    assert _accounts_raw(machine) == before
    document = json.dumps(board._detail(board._public_accounts()))
    assert OTHER_KEY not in document and CLAUDE_KEY not in document
    assert _on(board, {"action": "replaceKey", "id": "pessoal", "key": OTHER_KEY, "confirmed": True}) is None
    assert account_key(machine / "accounts.json", "pessoal") == OTHER_KEY
    stored = account_of(machine / "accounts.json", "pessoal")
    assert stored is not None and stored.provider == "claude"
    top = json.loads((machine / "accounts.json").read_text(encoding="utf-8"))
    assert top.get("key") == CURSOR_KEY


def test_conta_claude_no_novo_espaco(tmp_path: Path) -> None:
    from test_espacos import _create

    machine = _machine(tmp_path)
    lobby = _lobby(machine, _Anthropic())
    document = _add_claude(lobby)
    assert document["added"] == "pessoal"
    assert [item["id"] for item in document["accounts"]] == ["ana", "pessoal"]
    created = _create(lobby, "Pesquisa", "pessoal", _folders(tmp_path, "pesquisa"))
    assert created["created"] == "pesquisa"
    space = read_space(machine, "pesquisa")
    assert space is not None and space.account == "pessoal" and space.provider == "claude"
    row = next(item for item in created["spaces"] if item["id"] == "pesquisa")
    assert row["provider"] == "claude" and row["providerLabel"] == "Claude"
    assert row["account"]["providerLabel"] == "Claude"


def test_apagar_conta_claude_deixa_espaco(tmp_path: Path) -> None:
    from test_espacos import _create

    machine = _machine(tmp_path)
    lobby = _lobby(machine, _Anthropic())
    _add_claude(lobby)
    _create(lobby, "Pesquisa", "pessoal", _folders(tmp_path, "pesquisa"))
    _create(lobby, "Loja", "ana", _folders(tmp_path, "loja"))
    folder = space_dir(machine, "pesquisa")
    (folder / "conversations.json").write_text(json.dumps({"conversations": [{"agentId": "claude-1", "account": "pessoal"}]}), encoding="utf-8")
    (folder / "claude").mkdir()
    (folder / "claude" / "sessao.jsonl").write_text("{}\n", encoding="utf-8")
    cursor_before = (space_dir(machine, "loja") / "espaco.json").read_bytes()
    assert (machine / "browser" / "pessoal").is_dir()

    asked = lobby.apply({"action": "eraseAccount", "id": "pessoal"})
    assert account_key(machine / "accounts.json", "pessoal") == CLAUDE_KEY and "confirm" in asked["notice"]["text"].lower()

    document = lobby.apply({"action": "eraseAccount", "id": "pessoal", "confirm": True})
    raw = _accounts_raw(machine).decode("utf-8")
    assert "pessoal" not in {item["id"] for item in document["accounts"]}
    assert CLAUDE_KEY not in raw and '"pessoal"' not in raw
    assert not (machine / "browser" / "pessoal").exists()
    row = next(item for item in document["spaces"] if item["id"] == "pesquisa")
    assert row["noAccount"] is True and row["account"] is None
    assert (folder / "conversations.json").is_file() and (folder / "claude" / "sessao.jsonl").is_file()
    assert read_space(machine, "pesquisa").provider == "claude"  # type: ignore[union-attr]
    # A conta e o espaço do Cursor ficam como estavam.
    assert account_key(machine / "accounts.json", "ana") == CURSOR_KEY
    assert (space_dir(machine, "loja") / "espaco.json").read_bytes() == cursor_before
    loja = next(item for item in document["spaces"] if item["id"] == "loja")
    assert loja["noAccount"] is False
    assert CLAUDE_KEY not in json.dumps(document)


def test_apagar_espaco_claude_remove_a_pasta_claude(tmp_path: Path) -> None:
    from test_espacos import _create

    machine = _machine(tmp_path)
    lobby = _lobby(machine, _Anthropic())
    _add_claude(lobby)
    _create(lobby, "Pesquisa", "pessoal", _folders(tmp_path, "pesquisa"))
    (space_dir(machine, "pesquisa") / "claude").mkdir()
    lobby.apply({"action": "deleteSpace", "id": "pesquisa", "confirm": True})
    assert not (space_dir(machine, "pesquisa") / "claude").exists()
    assert account_key(machine / "accounts.json", "pessoal") == CLAUDE_KEY


def test_adicionar_conta_sem_login_claude_ai() -> None:
    root = Path(__file__).resolve().parents[1]
    for path in (root / "editor-extension" / "inicio.html", root / "docs" / "design" / "inicio.html"):
        page = path.read_text(encoding="utf-8")
        assert "Claude Code" not in page, path.name
        assert "claude.ai" not in page.lower(), path.name
        assert "Entrar com" not in page, path.name
        assert "Chave da API" in page and "Nome da conta" in page, path.name
        assert 'id="provedor"' in page or "Provedor" in page, path.name
    page = (root / "editor-extension" / "inicio.html").read_text(encoding="utf-8")
    assert '["claude", "Claude"]' in page and 'id="provedor"' in page


# --- a cópia legada de nome, e-mail e chave no topo do arquivo --------------------------------------------


def test_topo_do_arquivo_sem_nome_com_conta_ativa_claude(tmp_path: Path) -> None:
    from workspace_agent.keys import load_gate, read_platform_key

    path = tmp_path / "accounts.json"
    put_account(path, "pessoal", "Ana", "ana@example.com", CLAUDE_KEY, provider="claude")

    stored = json.loads(path.read_text(encoding="utf-8"))
    assert "key" not in stored
    assert stored["name"] == "" and stored["email"] is None
    # Sem nome no topo, o leitor sem conta não acha que há chave, de acordo com `read_platform_key`.
    assert read_platform_key(path, None) is None
    assert load_gate(path, None).record is None
    assert load_gate(path, "pessoal").record is not None

    put_account(path, "cursor", "Bia", None, CURSOR_KEY)
    stored = json.loads(path.read_text(encoding="utf-8"))
    assert stored["name"] == "Bia" and stored["key"] == CURSOR_KEY
    assert load_gate(path, None).record is not None and read_platform_key(path, None) == CURSOR_KEY


def test_write_key_legado_nao_sobrescreve_conta_claude(tmp_path: Path) -> None:
    from workspace_agent.keys import write_key

    path = tmp_path / "accounts.json"
    put_account(path, "cursor", "Bia", None, CURSOR_KEY)
    put_account(path, "pessoal", "Ana", None, CLAUDE_KEY, provider="claude")
    assert read_accounts(path)["active"] == "pessoal"

    write_key(path, "crsr_nova_chave_654321", "Bia", None)

    doc = read_accounts(path)
    by_id = {item["id"]: item for item in doc["accounts"]}  # type: ignore[union-attr]
    assert by_id["pessoal"]["key"] == CLAUDE_KEY and by_id["pessoal"]["provider"] == "claude"
    # A chave nova foi para a conta do Cursor (a única), não para a Claude ativa.
    assert by_id["cursor"]["key"] == "crsr_nova_chave_654321"
    assert len(by_id) == 2

    # Só contas Claude no arquivo: a chave do Cursor entra como conta nova.
    only = tmp_path / "so-claude.json"
    put_account(only, "pessoal", "Ana", None, CLAUDE_KEY, provider="claude")
    write_key(only, CURSOR_KEY, "Bia", None)
    doc = read_accounts(only)
    kept = {item["id"]: item for item in doc["accounts"]}  # type: ignore[union-attr]
    assert kept["pessoal"]["key"] == CLAUDE_KEY and len(kept) == 2
    assert [item["key"] for item in kept.values() if item["id"] != "pessoal"] == [CURSOR_KEY]


def test_apagar_chave_legado_so_toca_conta_cursor(tmp_path: Path) -> None:
    from workspace_agent.domain import KeyGate
    from workspace_agent.keys import PlatformKeys, load_gate

    path = tmp_path / "accounts.json"
    put_account(path, "cursor", "Bia", None, CURSOR_KEY)
    put_account(path, "pessoal", "Ana", None, CLAUDE_KEY, provider="claude")

    PlatformKeys(load_gate(path, "cursor"), path).delete()

    assert account_key(path, "pessoal") == CLAUDE_KEY
    assert account_of(path, "cursor") is None
    assert read_accounts(path)["active"] == "pessoal"

    # Sem conta do Cursor, apagar não leva as contas Claude junto.
    PlatformKeys(KeyGate(), path).delete()
    assert account_key(path, "pessoal") == CLAUDE_KEY
