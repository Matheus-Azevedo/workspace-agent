"""Cenários de `claude-extensao`, tasks 2.1 e 2.2: a conta e o espaço com a extensão do Claude.

Sem rede (qualquer `urlopen` falha o teste), sem SDK, `tmp_path` como raiz de dados e `HOME` de teste.
"""

from __future__ import annotations

import json
import os
import stat
from pathlib import Path

import pytest

from workspace_agent.core.copy_store import account_of, account_ready, account_record, put_account, read_accounts
from workspace_agent.core.domain import Folder
from workspace_agent.claude.extension_account import (
    config_dir_of,
    create_account_dir,
    has_default_account,
)
from workspace_agent.core.spaces import list_spaces, read_space, space_dir

CURSOR_KEY = "crsr_ana_chave_123456"
CLAUDE_KEY = "sk-ant-api03-chave-de-mentira-123456"


@pytest.fixture(autouse=True)
def _no_network(monkeypatch: pytest.MonkeyPatch) -> None:
    def refused(*_args: object, **_kwargs: object) -> object:
        raise AssertionError("nenhuma chamada de rede ao criar conta de extensão")

    monkeypatch.setattr("urllib.request.urlopen", refused)


def _machine(tmp_path: Path) -> Path:
    machine = tmp_path / "maquina"
    machine.mkdir(parents=True, exist_ok=True)
    return machine


def _home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    home = tmp_path / "home"
    (home / ".claude" / "projects").mkdir(parents=True)
    (home / ".claude" / "login.marcador").write_text("marcador", encoding="utf-8")
    monkeypatch.setenv("HOME", str(home))
    return home


def _failing_confirm(*_args: object) -> object:
    raise AssertionError("a conta de extensão não confere chave em lugar nenhum")


def _lobby(machine: Path, home: Path | None = None, **kwargs: object):
    from test_espacos import _lobby as lobby

    kwargs.setdefault("launcher", lambda _space: None)
    kwargs.setdefault("confirm", _failing_confirm)
    if home is not None:
        kwargs["home"] = home
    return lobby(machine, **kwargs)


def _add(lobby, name: str, kind: str = "own") -> dict[str, object]:
    return lobby.apply({"action": "addAccount", "provider": "claude-extension", "name": name, "configKind": kind})


def _folders(tmp_path: Path, *names: str) -> tuple[Folder, ...]:
    from test_espacos import _dirs

    return _dirs(tmp_path, *names)


def _snapshot(root: Path) -> dict[str, tuple[int, int]]:
    return {str(item): (item.stat().st_mtime_ns, item.stat().st_size) for item in root.rglob("*")}


def _record(machine: Path, account_id: str) -> dict[str, object]:
    record = account_record(machine / "accounts.json", account_id)
    assert record is not None
    return record


# 2.2 — método Extensão do Claude em Adicionar conta


def test_extensao_conta_no_novo_espaco(tmp_path: Path) -> None:
    """Conta de extensão no Novo espaço."""
    machine = _machine(tmp_path)
    lobby = _lobby(machine)
    answer = _add(lobby, "Plano", "own")
    account_id = str(answer["added"])
    assert answer["notice"]["kind"] == "ok"  # type: ignore[index]
    record = _record(machine, account_id)
    assert record == {
        "id": account_id,
        "name": "Plano",
        "provider": "claude-extension",
        "configDir": f"contas-claude/{account_id}",
    }
    for forbidden in ("key", "email", "adminKey", "label"):
        assert forbidden not in record
    # A conta aparece em Novo espaço (Escolher conta) como conta pronta, sem chave.
    assert [row["name"] for row in answer["accounts"]] == ["Plano"]  # type: ignore[union-attr]
    assert answer["accounts"][0]["extension"] is True  # type: ignore[index]
    assert answer["accounts"][0]["providerLabel"] == "Extensão do Claude"  # type: ignore[index]
    # O nome é o único campo pedido: nada de chave, e-mail ou senha chega ao arquivo.
    assert "sk-" not in (machine / "accounts.json").read_text(encoding="utf-8")


def test_extensao_conta_pasta_sob_a_raiz_de_dados(tmp_path: Path) -> None:
    """Pasta da conta sob a raiz de dados."""
    machine = _machine(tmp_path)
    lobby = _lobby(machine)
    account_id = str(_add(lobby, "Plano")["added"])
    folder = machine / "contas-claude" / account_id
    assert folder.is_dir()
    assert list(folder.iterdir()) == []
    assert stat.S_IMODE(folder.stat().st_mode) == 0o700
    assert folder.parent.parent == (machine / "accounts.json").parent
    assert not (machine / "espacos").exists()
    # Uma conta de extensão não ganha o perfil de navegador do Cursor.
    assert not (machine / "browser" / account_id).exists()


def test_extensao_conta_padrao(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Conta padrão."""
    machine = _machine(tmp_path)
    home = _home(tmp_path, monkeypatch)
    before = _snapshot(home)
    lobby = _lobby(machine, home)
    answer = _add(lobby, "Pessoal", "default")
    record = _record(machine, str(answer["added"]))
    assert record["configDir"] == "default"
    assert "key" not in record
    assert not (machine / "contas-claude").exists()
    assert _snapshot(home) == before
    assert answer["accounts"][0]["configKind"] == "default"  # type: ignore[index]


def test_extensao_conta_so_uma_padrao(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Só uma conta padrão."""
    machine = _machine(tmp_path)
    home = _home(tmp_path, monkeypatch)
    lobby = _lobby(machine, home)
    assert lobby.document()["hasDefaultAccount"] is False
    _add(lobby, "Pessoal", "default")
    assert lobby.document()["hasDefaultAccount"] is True
    refused = _add(lobby, "Outra", "default")
    assert refused["refused"] == "configKind"
    assert [item["name"] for item in read_accounts(machine / "accounts.json")["accounts"]] == ["Pessoal"]  # type: ignore[union-attr]
    own = _add(lobby, "Outra", "own")
    record = _record(machine, str(own["added"]))
    assert record["configDir"] == f"contas-claude/{own['added']}"
    assert (machine / "contas-claude" / str(own["added"])).is_dir()


def test_extensao_conta_exige_nome_e_escolha_valida(tmp_path: Path) -> None:
    machine = _machine(tmp_path)
    lobby = _lobby(machine)
    assert _add(lobby, "   ")["refused"] == "name"
    assert lobby.apply({"action": "addAccount", "provider": "claude-extension", "name": "X", "configKind": "outra"})["refused"] == "configKind"
    assert not (machine / "accounts.json").exists()
    assert not (machine / "contas-claude").exists()


def test_extensao_conta_id_nao_reaproveita_pasta_de_conta_apagada(tmp_path: Path) -> None:
    machine = _machine(tmp_path)
    lobby = _lobby(machine)
    first = str(_add(lobby, "Plano")["added"])
    (machine / "contas-claude" / first / "login.marcador").write_text("antigo", encoding="utf-8")
    lobby.apply({"action": "eraseAccount", "id": first, "confirm": True})
    second = str(_add(lobby, "Plano")["added"])
    assert second != first
    assert (machine / "contas-claude" / first / "login.marcador").read_text(encoding="utf-8") == "antigo"
    assert list((machine / "contas-claude" / second).iterdir()) == []


# 2.1 — pasta da conta resolvida sob a raiz de dados


def test_extensao_pasta_da_conta_recusa_saida_da_raiz(tmp_path: Path) -> None:
    machine = _machine(tmp_path)
    home = tmp_path / "home"
    base = {"provider": "claude-extension", "id": "x", "name": "X"}
    for bad in (
        "contas-claude/../x",
        "contas-claude/..",
        "contas-claude/a/b",
        "contas-claude/",
        "../fora",
        "/etc",
        "contas-claude/a\\b",
        "outra/x",
        "",
    ):
        assert config_dir_of(machine, {**base, "configDir": bad}, home) is None, bad
    assert config_dir_of(machine, {**base, "configDir": 3}, home) is None
    assert config_dir_of(machine, {"provider": "cursor", "configDir": "default"}, home) is None
    assert config_dir_of(machine, None, home) is None
    assert config_dir_of(machine, {**base, "configDir": "default"}, home) == home / ".claude"
    assert config_dir_of(machine, {**base, "configDir": "contas-claude/ok"}, home) == machine / "contas-claude" / "ok"


def test_extensao_pasta_da_conta_recusa_link_simbolico(tmp_path: Path) -> None:
    machine = _machine(tmp_path)
    outside = tmp_path / "fora"
    outside.mkdir()
    (machine / "contas-claude").mkdir()
    (machine / "contas-claude" / "preso").symlink_to(outside, target_is_directory=True)
    record = {"provider": "claude-extension", "id": "preso", "name": "P", "configDir": "contas-claude/preso"}
    assert config_dir_of(machine, record, tmp_path / "home") is None
    with pytest.raises((ValueError, FileExistsError)):
        create_account_dir(machine, "preso")
    assert list(outside.iterdir()) == []
    # A raiz `contas-claude` como link também é recusada.
    other = tmp_path / "outra"
    other.mkdir()
    (other / "contas-claude").symlink_to(outside, target_is_directory=True)
    assert config_dir_of(other, {**record, "configDir": "contas-claude/x"}, tmp_path / "home") is None
    with pytest.raises(ValueError):
        create_account_dir(other, "x")
    assert list(outside.iterdir()) == []


def test_extensao_pasta_da_conta_criada_so_sob_contas_claude(tmp_path: Path) -> None:
    machine = _machine(tmp_path)
    for bad in ("", ".", "..", "a/b", "a\\b"):
        with pytest.raises(ValueError):
            create_account_dir(machine, bad)
    assert not (machine / "contas-claude").exists() or list((machine / "contas-claude").iterdir()) == []
    folder = create_account_dir(machine, "plano")
    assert folder == machine / "contas-claude" / "plano"
    assert stat.S_IMODE(folder.stat().st_mode) == 0o700
    with pytest.raises(FileExistsError):
        create_account_dir(machine, "plano")


def test_extensao_has_default_account() -> None:
    accounts = [
        {"id": "a", "provider": "claude-extension", "configDir": "contas-claude/a"},
        {"id": "b", "provider": "claude", "key": CLAUDE_KEY},
        "lixo",
    ]
    assert has_default_account(accounts) is False
    assert has_default_account([*accounts, {"id": "c", "provider": "claude-extension", "configDir": "default"}]) is True
    # `configDir: default` numa conta de outro provedor não conta.
    assert has_default_account([{"id": "d", "provider": "cursor", "configDir": "default"}]) is False


# 2.1 — conta pronta sem chave


def test_extensao_conta_pronta_sem_chave(tmp_path: Path) -> None:
    machine = _machine(tmp_path)
    path = machine / "accounts.json"
    put_account(path, "ana", "Ana", None, CURSOR_KEY, active=True)
    put_account(path, "pessoal", "Pessoal", None, CLAUDE_KEY, active=False, provider="claude")
    put_account(path, "semchave", "Sem chave", None, "", active=False, provider="claude")
    lobby = _lobby(machine)
    extension = str(_add(lobby, "Plano")["added"])
    assert account_ready(account_record(path, extension)) is True
    assert account_ready(account_record(path, "ana")) is True
    assert account_ready(account_record(path, "pessoal")) is True
    assert account_ready(account_record(path, "semchave")) is False
    assert account_ready(None) is False
    ref = account_of(path, extension)
    assert ref is not None and ref.provider == "claude-extension" and ref.key is None
    assert ref.config_dir == f"contas-claude/{extension}"
    # A chave das outras contas continua só nelas; o arquivo não ganhou segredo na conta de extensão.
    assert CLAUDE_KEY not in json.dumps(_record(machine, extension))


def test_extensao_runtime_gate_conta_de_extensao_esta_pronta(tmp_path: Path) -> None:
    from workspace_agent.accounts.keys import load_gate

    machine = _machine(tmp_path)
    lobby = _lobby(machine)
    extension = str(_add(lobby, "Plano")["added"])
    gate = load_gate(machine / "accounts.json", extension)
    assert gate.record is not None and gate.record.name == "Plano" and gate.record.email is None
    assert load_gate(machine / "accounts.json", "apagada").record is None
    put_account(machine / "accounts.json", "ana", "Ana", None, CURSOR_KEY, active=False)
    assert load_gate(machine / "accounts.json", "ana").record is not None


# 2.1 — espaço com a extensão


def test_extensao_espaco_nasce_com_a_extensao(tmp_path: Path) -> None:
    """Espaço nasce com a extensão."""
    from test_espacos import _create

    machine = _machine(tmp_path)
    adopted: list[str] = []
    lobby = _lobby(machine, adopt=lambda _machine, space, _bring: adopted.append(space.id))
    account_id = str(_add(lobby, "Plano")["added"])
    answer = _create(lobby, "Plano", account_id, _folders(tmp_path, "plano"))
    assert answer["created"] == "plano"
    stored = read_space(machine, "plano")
    assert stored is not None and stored.provider == "claude-extension" and stored.account == account_id
    document = lobby.document()
    row = next(item for item in document["spaces"] if item["id"] == "plano")  # type: ignore[union-attr]
    assert row["noAccount"] is False
    assert row["account"]["name"] == "Plano"  # type: ignore[index]
    assert row["providerLabel"] == "Extensão do Claude"
    assert row["choices"] == []
    assert row["state"] == "closed"  # com Abrir: a conta está pronta
    folder = space_dir(machine, "plano")
    for absent in ("mcp.json", "skills.json", "conversations.json", "plugins"):
        assert not (folder / absent).exists(), absent
    # Decisão do code-spec: o espaço com extensão não roda a adoção de conversa do workspace.
    assert adopted == []


def test_extensao_espaco_cursor_ainda_adota(tmp_path: Path) -> None:
    from test_espacos import _create

    machine = _machine(tmp_path)
    put_account(machine / "accounts.json", "ana", "Ana", None, CURSOR_KEY, active=True)
    adopted: list[str] = []
    lobby = _lobby(machine, adopt=lambda _machine, space, _bring: adopted.append(space.id))
    _create(lobby, "Cursor", "ana", _folders(tmp_path, "cursor"))
    assert adopted == ["cursor"]


def test_extensao_espaco_mesma_conta_em_dois_espacos(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Mesma conta em dois espaços: uma pasta só, e a variável da janela é a mesma nos dois."""
    from workspace_agent.desktop.window import window_environment
    from test_espacos import _create

    machine = _machine(tmp_path)
    home = _home(tmp_path, monkeypatch)
    lobby = _lobby(machine, home)
    account_id = str(_add(lobby, "Empresa")["added"])
    _create(lobby, "Acme", account_id, _folders(tmp_path, "acme"))
    _create(lobby, "Orion", account_id, _folders(tmp_path, "orion"))
    spaces = {item.id: item for item in list_spaces(machine)}
    assert {item.account for item in spaces.values()} == {account_id}
    assert {item.provider for item in spaces.values()} == {"claude-extension"}
    resolved = {config_dir_of(machine, account_record(machine / "accounts.json", item.account), home) for item in spaces.values()}
    assert resolved == {machine / "contas-claude" / account_id}
    assert [item.name for item in (machine / "contas-claude").iterdir()] == [account_id]
    envs = [
        window_environment(listener_url="http://127.0.0.1:1", credential="c", space_id=item.id, config_dir=str(folder))
        for item in spaces.values()
        for folder in resolved
    ]
    assert {env["CLAUDE_CONFIG_DIR"] for env in envs} == {str(machine / "contas-claude" / account_id)}


def test_extensao_espaco_escolher_conta_do_mesmo_metodo(tmp_path: Path) -> None:
    """Escolher conta do mesmo método."""
    from test_espacos import _create

    machine = _machine(tmp_path)
    path = machine / "accounts.json"
    put_account(path, "ana", "Ana", None, CURSOR_KEY, active=True)
    put_account(path, "pessoal", "Pessoal", None, CLAUDE_KEY, active=False, provider="claude")
    lobby = _lobby(machine)
    plano = str(_add(lobby, "Plano")["added"])
    empresa = str(_add(lobby, "Empresa")["added"])
    _create(lobby, "Plano", plano, _folders(tmp_path, "plano"))
    lobby.apply({"action": "eraseAccount", "id": plano, "confirm": True})

    row = next(item for item in lobby.document()["spaces"] if item["id"] == "plano")  # type: ignore[union-attr]
    assert row["noAccount"] is True
    assert [choice["id"] for choice in row["choices"]] == [empresa]
    for other in ("ana", "pessoal"):
        refused = lobby.apply({"action": "chooseAccount", "id": "plano", "account": other})
        assert refused["refused"] == "wrong_provider"
    assert read_space(machine, "plano").account == plano  # type: ignore[union-attr]
    chosen = lobby.apply({"action": "chooseAccount", "id": "plano", "account": empresa})
    assert "passou a usar essa conta" in chosen["notice"]["text"]  # type: ignore[index]
    stored = read_space(machine, "plano")
    assert stored is not None and stored.account == empresa and stored.provider == "claude-extension"


def test_extensao_espaco_conta_de_outro_metodo_nao_vale_no_espaco_com_extensao(tmp_path: Path) -> None:
    from test_espacos import _create

    machine = _machine(tmp_path)
    put_account(machine / "accounts.json", "pessoal", "Pessoal", None, CLAUDE_KEY, active=True, provider="claude")
    lobby = _lobby(machine)
    # Conta sem chave de outro método não é «pronta»: o espaço não nasce com ela.
    put_account(machine / "accounts.json", "vazia", "Vazia", None, "", active=False, provider="claude")
    refused = _create(lobby, "Vazio", "vazia", _folders(tmp_path, "vazio"))
    assert refused["refused"] == "no_account"
    assert read_space(machine, "vazio") is None


# 6.2 — Contas no Início


def test_extensao_contas_sem_chave(tmp_path: Path) -> None:
    """Contas sem chave."""
    machine = _machine(tmp_path)
    lobby = _lobby(machine)
    account_id = str(_add(lobby, "Plano")["added"])
    row = next(item for item in lobby.document()["accounts"] if item["id"] == account_id)  # type: ignore[union-attr]
    assert row["providerLabel"] == "Extensão do Claude" and row["extension"] is True
    assert row["configKind"] == "own" and row["configLabel"] == "Pasta própria"
    assert "Account & Usage" in row["configNote"] and "não guarda chave" in row["configNote"]
    # Sem campo de chave, e-mail ou Trocar na linha; nada de segredo no documento.
    assert not {"key", "adminKey", "hasKey"} & set(row)
    assert "Plano" in row["name"] and row["email"] == ""
    page = (Path(__file__).resolve().parents[1] / "editor-extension" / "inicio.html").read_text(encoding="utf-8")
    assert "Trocar" not in page
    assert "item.configNote" in page and "item.extension" in page


def test_extensao_conta_convive_com_a_conta_descontinuada(tmp_path: Path) -> None:
    """A conta `claude` legada aparece como descontinuada ao lado das contas de extensão."""
    machine = _machine(tmp_path)
    put_account(machine / "accounts.json", "pessoal", "Pessoal", None, CLAUDE_KEY, active=True, provider="claude")
    lobby = _lobby(machine)
    _add(lobby, "Empresa")
    _add(lobby, "Plano")
    rows = lobby.document()["accounts"]
    assert len(rows) == 3  # type: ignore[arg-type]
    labels = {item["name"]: item["providerLabel"] for item in rows}  # type: ignore[union-attr]
    assert labels == {"Pessoal": "Claude (descontinuado)", "Empresa": "Extensão do Claude", "Plano": "Extensão do Claude"}
    flags = {item["name"]: item["extension"] for item in rows}  # type: ignore[union-attr]
    assert flags == {"Pessoal": False, "Empresa": True, "Plano": True}


# 2.2 — Apagar a conta de extensão


def test_extensao_apagar_a_conta_de_extensao(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Apagar a conta de extensão."""
    from test_espacos import _create

    machine = _machine(tmp_path)
    home = _home(tmp_path, monkeypatch)
    lobby = _lobby(machine, home)
    account_id = str(_add(lobby, "Empresa")["added"])
    _create(lobby, "Empresa", account_id, _folders(tmp_path, "empresa"))
    folder = machine / "contas-claude" / account_id
    (folder / "login.marcador").write_text("marcador", encoding="utf-8")
    before = _snapshot(folder)

    unconfirmed = lobby.apply({"action": "eraseAccount", "id": account_id})
    assert account_record(machine / "accounts.json", account_id) is not None
    assert unconfirmed["notice"]["kind"] == "leve"  # type: ignore[index]

    answer = lobby.apply({"action": "eraseAccount", "id": account_id, "confirm": True})
    assert account_record(machine / "accounts.json", account_id) is None
    row = next(item for item in answer["spaces"] if item["id"] == "empresa")  # type: ignore[union-attr]
    assert row["noAccount"] is True
    assert folder.is_dir()
    assert _snapshot(folder) == before
    assert f"contas-claude/{account_id}" in answer["notice"]["text"]  # type: ignore[index]
    assert "continuam" in answer["notice"]["text"]  # type: ignore[index]
    assert read_space(machine, "empresa") is not None  # type: ignore[union-attr]


def test_extensao_apagar_a_conta_padrao(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Apagar a conta padrão."""
    machine = _machine(tmp_path)
    home = _home(tmp_path, monkeypatch)
    lobby = _lobby(machine, home)
    account_id = str(_add(lobby, "Pessoal", "default")["added"])
    before = _snapshot(home)
    answer = lobby.apply({"action": "eraseAccount", "id": account_id, "confirm": True})
    assert account_record(machine / "accounts.json", account_id) is None
    assert _snapshot(home) == before
    assert (home / ".claude" / "login.marcador").read_text(encoding="utf-8") == "marcador"
    assert "~/.claude" in answer["notice"]["text"]  # type: ignore[index]
    assert lobby.document()["hasDefaultAccount"] is False
    assert not (machine / "contas-claude").exists()


def test_extensao_apagar_outras_contas_mantem_o_aviso_de_hoje(tmp_path: Path) -> None:
    machine = _machine(tmp_path)
    put_account(machine / "accounts.json", "ana", "Ana", None, CURSOR_KEY, active=True)
    put_account(machine / "accounts.json", "pessoal", "Pessoal", None, CLAUDE_KEY, active=False, provider="claude")
    lobby = _lobby(machine)
    cursor = lobby.apply({"action": "eraseAccount", "id": "ana", "confirm": True})
    assert cursor["notice"]["text"] == "A chave e o login do navegador desta conta saíram deste computador."  # type: ignore[index]
    claude = lobby.apply({"action": "eraseAccount", "id": "pessoal", "confirm": True})
    assert claude["notice"]["text"].startswith("A chave desta conta saiu deste computador.")  # type: ignore[index]
    assert not os.path.exists(machine / "contas-claude")


def test_extensao_inicio_oferece_o_metodo_como_padrao() -> None:
    page = (Path(__file__).resolve().parents[1] / "editor-extension" / "inicio.html").read_text(encoding="utf-8")
    assert 'const DEFAULT_METHOD = "claude-extension"' in page
    assert '["claude-extension", "Extensão do Claude"]' in page and '["claude", "Claude"]' not in page
    assert "Conta padrão da máquina (~/.claude)" in page and "Nova conta (pasta própria)" in page
    assert "doc.hasDefaultAccount" in page and 'id="config-kind"' in page
    assert "configKind" in page
    # Sem chave, e-mail nem login no formulário da extensão, e a diretriz de nome do provedor.
    assert "Claude Code" not in page and "claude.ai" not in page.lower()
