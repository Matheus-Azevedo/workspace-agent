"""Regressão de `claude-extensao`: a conta de extensão nunca é lida como Cursor; o Cursor segue igual.

O `claude` legado (descontinuado) não abre nem cria espaço. `persist_copy` e `GET /comandos` fecham aqui, pelo Cursor.
"""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from workspace_agent.core.copy_store import existing_cursor_id, put_account, put_extension_account, read_accounts
from workspace_agent.core.domain import PROVIDERS, provider_from
from workspace_agent.machine.lobby import PROVIDER_LABELS
from workspace_agent.space.http import Listener

CURSOR_KEY = "crsr_ana_chave_123456"
CLAUDE_KEY = "sk-ant-api03-chave-de-mentira-123456"


def test_extensao_regressao_conta_de_extensao_nao_e_cursor(tmp_path: Path) -> None:
    from test_espacos import _board

    from workspace_agent.core.spaces import create_space
    from test_espacos import _dirs

    assert "claude-extension" in PROVIDERS
    assert provider_from("claude-extension") == "claude-extension"
    assert provider_from("outro") == "cursor"
    assert provider_from(None) == "cursor"

    path = tmp_path / "accounts.json"
    put_extension_account(path, "plano", "Plano", "contas-claude/plano", active=True)
    # Só conta de extensão: nenhum gravador legado do Cursor a reconhece.
    assert existing_cursor_id(path) is None
    document = read_accounts(path)
    assert document["active"] == "plano"
    assert document["name"] == "" and document["email"] is None and "key" not in document
    assert json.loads(path.read_text(encoding="utf-8"))["accounts"][0] == {
        "id": "plano",
        "name": "Plano",
        "provider": "claude-extension",
        "configDir": "contas-claude/plano",
    }
    # Com uma conta do Cursor ao lado, o legado continua achando só a dela, mesmo com a de extensão ativa.
    put_account(path, "ana", "Ana", None, CURSOR_KEY, active=False)
    assert existing_cursor_id(path) == "ana"
    # Nada do Cursor (nem o topo do arquivo) leva a chave da conta de extensão: ela não tem nenhuma.
    assert read_accounts(path).get("key") is None
    assert not (tmp_path / "browser" / "plano").exists()

    space, error = create_space(tmp_path, "Plano", "plano", _dirs(tmp_path, "plano"), provider="claude-extension")
    assert error is None and space is not None
    board = _board(tmp_path, space)
    assert board.key_of("plano") == ""
    assert board.key_of("ana") == CURSOR_KEY
    listener = SimpleNamespace(keys=SimpleNamespace(path=path, account="plano"))
    assert Listener._cursor_key(listener) is None  # type: ignore[arg-type]
    listener.keys.account = "ana"
    assert Listener._cursor_key(listener) == CURSOR_KEY  # type: ignore[arg-type]


def test_extensao_regressao_espaco_cursor_igual(tmp_path: Path) -> None:
    from test_espacos import _create
    from test_extensao_conta import _folders, _lobby, _machine

    machine = _machine(tmp_path)
    put_account(machine / "accounts.json", "ana", "Ana", None, CURSOR_KEY, active=True)
    adopted: list[str] = []
    lobby = _lobby(machine, adopt=lambda _machine, space, _bring: adopted.append(space.provider))
    _create(lobby, "Cursor", "ana", _folders(tmp_path, "cursor"))
    document = lobby.document()
    row = document["spaces"][0]  # type: ignore[index]
    assert row["provider"] == "cursor" and row["providerLabel"] == "Cursor"
    assert row["noAccount"] is False and row["account"]["extension"] is False
    assert adopted == ["cursor"]
    assert PROVIDER_LABELS["cursor"] == "Cursor"
    assert (machine / "browser" / "ana").is_dir()
    assert document["hasDefaultAccount"] is False


def test_extensao_regressao_conta_claude_legada_nao_cria_espaco(tmp_path: Path) -> None:
    from test_espacos import _create
    from test_extensao_conta import _folders, _lobby, _machine

    machine = _machine(tmp_path)
    put_account(machine / "accounts.json", "pessoal", "Pessoal", None, CLAUDE_KEY, active=True, provider="claude")
    adopted: list[str] = []
    lobby = _lobby(machine, adopt=lambda _machine, space, _bring: adopted.append(space.provider))
    refused = _create(lobby, "Claude", "pessoal", _folders(tmp_path, "claude"))
    assert refused["refused"] == "discontinued" and refused["spaces"] == []
    assert adopted == []
    # A conta legada segue com 0600 e a chave só nela.
    assert (machine / "accounts.json").stat().st_mode & 0o777 == 0o600


def _commands(app, folder: str) -> list[dict[str, str]]:
    from test_espacos import _phone

    status, body = _phone(app, "GET", f"/comandos?pasta={folder}")
    assert status == 200, body
    return json.loads(body)["commands"]


def test_extensao_regressao_espaco_cursor_persist_copy_e_comandos(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Task 5.1/5.2: o espaço Cursor segue com `Runs`, `GET /comandos` e os quatro arquivos de `persist_copy`."""
    from test_espacos import _close, _done_port, _machine, _open_space, _space
    from workspace_agent.agent.runs import Runs
    from workspace_agent.core.spaces import space_dir

    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    monkeypatch.setattr("workspace_agent.agent.commands.user_commands_dir", lambda: tmp_path / "sem-comandos")
    machine = _machine(tmp_path)
    space = _space(machine, "workspace-acme", "ana", "acme-direct")
    commands = Path(space.folders[0].path) / ".cursor" / "commands"
    commands.mkdir(parents=True)
    (commands / "deploy.md").write_text("Corpo de deploy.\n", encoding="utf-8")
    app = _open_space(machine, space, _done_port())
    try:
        assert isinstance(app.running.runs, Runs)
        assert app.running.listener.chat_runs is app.running.runs
        assert app.running.writer is not None
        assert "/deploy" in {item["name"] for item in _commands(app, "workspace-acme")}
    finally:
        _close(app)
    folder = space_dir(machine, space.id)
    for name in ("conversations.json", "mcp.json", "skills.json", "model.json"):
        assert (folder / name).is_file(), name
    settings = json.loads((folder / "editor" / "User" / "settings.json").read_text(encoding="utf-8"))
    assert not [key for key in settings if key.startswith("claudeCode.") or key == "workspaceAgent.rightHalf"]
