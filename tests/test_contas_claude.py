"""O que sobra do provedor `claude`, descontinuado: conta e espaço legados e a cópia legada no topo do arquivo.

Sem rede; a chave é sempre de mentira.
"""

from __future__ import annotations

import json
from pathlib import Path

from workspace_agent.core.copy_store import account_of, account_key, provider_of, put_account, read_accounts
from workspace_agent.core.domain import Folder, Space
from workspace_agent.core.spaces import create_space, read_space, space_dir, write_space

CLAUDE_KEY = "sk-ant-api03-chave-de-mentira-123456"
CURSOR_KEY = "crsr_ana_chave_123456"


def _machine(tmp_path: Path) -> Path:
    machine = tmp_path / "maquina"
    machine.mkdir(parents=True, exist_ok=True)
    put_account(machine / "accounts.json", "ana", "Ana", None, CURSOR_KEY, active=True)
    return machine


def _lobby(machine: Path, **kwargs: object):
    from test_espacos import _lobby as lobby

    return lobby(machine, **kwargs)


def _folders(tmp_path: Path, *names: str):
    from test_espacos import _dirs

    return _dirs(tmp_path, *names)


def _legacy_space(machine: Path, tmp_path: Path, name: str = "pesquisa") -> Path:
    """O espaço `claude` como a versão anterior o gravou; `create_space` já não o cria."""
    folders = _folders(tmp_path, name)
    write_space(machine, Space(name, name.title(), "pessoal", folders, "#888888", "claude"), workspace=False)
    return space_dir(machine, name)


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
    from workspace_agent.accounts.keys import read_platform_key

    assert read_platform_key(path) is None
    assert account_of(path, "pessoal").provider == "claude"  # type: ignore[union-attr]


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


def test_apagar_conta_claude_legada_deixa_espaco(tmp_path: Path) -> None:
    machine = _machine(tmp_path)
    put_account(machine / "accounts.json", "pessoal", "pessoal", None, CLAUDE_KEY, active=False, provider="claude")
    folder = _legacy_space(machine, tmp_path)
    (folder / "conversations.json").write_text(json.dumps({"conversations": [{"agentId": "claude-1", "account": "pessoal"}]}), encoding="utf-8")
    (folder / "claude").mkdir()
    (folder / "claude" / "sessao.jsonl").write_text("{}\n", encoding="utf-8")
    space, error = create_space(machine, "Loja", "ana", _folders(tmp_path, "loja"))
    assert error is None and space is not None
    cursor_before = (space_dir(machine, "loja") / "espaco.json").read_bytes()
    lobby = _lobby(machine)

    asked = lobby.apply({"action": "eraseAccount", "id": "pessoal"})
    assert account_key(machine / "accounts.json", "pessoal") == CLAUDE_KEY and "confirm" in asked["notice"]["text"].lower()

    document = lobby.apply({"action": "eraseAccount", "id": "pessoal", "confirm": True})
    raw = (machine / "accounts.json").read_text(encoding="utf-8")
    assert "pessoal" not in {item["id"] for item in document["accounts"]}
    assert CLAUDE_KEY not in raw and '"pessoal"' not in raw
    row = next(item for item in document["spaces"] if item["id"] == "pesquisa")
    assert row["noAccount"] is True and row["account"] is None and row["choices"] == []
    assert (folder / "conversations.json").is_file() and (folder / "claude" / "sessao.jsonl").is_file()
    assert read_space(machine, "pesquisa").provider == "claude"  # type: ignore[union-attr]
    # A conta e o espaço do Cursor ficam como estavam.
    assert account_key(machine / "accounts.json", "ana") == CURSOR_KEY
    assert (space_dir(machine, "loja") / "espaco.json").read_bytes() == cursor_before
    loja = next(item for item in document["spaces"] if item["id"] == "loja")
    assert loja["noAccount"] is False
    assert CLAUDE_KEY not in json.dumps(document)


def test_apagar_espaco_claude_legado_remove_a_pasta_claude(tmp_path: Path) -> None:
    machine = _machine(tmp_path)
    put_account(machine / "accounts.json", "pessoal", "pessoal", None, CLAUDE_KEY, active=False, provider="claude")
    folder = _legacy_space(machine, tmp_path)
    (folder / "claude").mkdir()
    _lobby(machine, remove_launcher=lambda _id: None).apply({"action": "deleteSpace", "id": "pesquisa", "confirm": True})
    assert not folder.exists()
    assert account_key(machine / "accounts.json", "pessoal") == CLAUDE_KEY


def test_adicionar_conta_sem_login_claude_ai() -> None:
    root = Path(__file__).resolve().parents[1]
    for path in (root / "editor-extension" / "inicio.html", root / "docs" / "design" / "inicio.html"):
        page = path.read_text(encoding="utf-8")
        assert "Claude Code" not in page, path.name
        assert "claude.ai" not in page.lower(), path.name
        assert "Entrar com" not in page, path.name
        assert "Chave da plataforma" in page and "Nome da conta" in page, path.name
        assert '["claude", "Claude"]' not in page, path.name


# --- a cópia legada de nome, e-mail e chave no topo do arquivo --------------------------------------------


def test_topo_do_arquivo_sem_nome_com_conta_ativa_claude(tmp_path: Path) -> None:
    from workspace_agent.accounts.keys import load_gate, read_platform_key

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
    from workspace_agent.accounts.keys import write_key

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
    from workspace_agent.core.domain import KeyGate
    from workspace_agent.accounts.keys import PlatformKeys, load_gate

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
