"""Cenários de `claude-na-run`, tasks 6.1 e 6.2: modelos e chat pelo provedor do espaço.

SDK falso (`fake_claude`, `fake_sdk`), sem rede e sem o binário do Claude. Sem chamadas a api.anthropic.com.
"""

from __future__ import annotations

import json
from pathlib import Path

import fake_claude
import pytest
from fake_claude import done

from test_chat import _hold
from test_modelos import AUTO, COMPOSER, GPT_X, _model_guide, _models_of
from test_porta_claude import CLAUDE_KEY, _create, _finish, _machine, _space, _up
from workspace_agent.chat import NOTICE_LIMIT, model_rows
from workspace_agent.copy_store import put_account
from workspace_agent.domain import Folder, agent_is_of
from workspace_agent.models import ModelChoice, ModelOption, load_choice, read_model_list, save_choice, write_model_list
from workspace_agent.spaces import create_space, space_dir


@pytest.fixture
def sdk(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    return fake_claude.install(monkeypatch)


def _claude_models(*ids: str) -> list[ModelOption]:
    return [ModelOption(item, item.upper(), (), {}) for item in ids]


def _lister(*ids: str):
    seen: list[str] = []

    def listed(secret: str) -> list[ModelOption]:
        seen.append(secret)
        return _claude_models(*ids)

    listed.seen = seen  # type: ignore[attr-defined]
    return listed


# --- 6.1: lista, escolha e celular ------------------------------------------------------------------


def test_seletor_lista_claude(tmp_path: Path, sdk) -> None:
    machine = _machine(tmp_path)
    found = _space(machine, tmp_path, "claude")
    lister = _lister("claude-opus-4-5", "claude-sonnet-4-5")
    running = _up(machine, found, list_claude_models=lister, list_models=lambda _s: pytest.fail("Cursor não é lido"))
    try:
        document = running.runs.editor_document()
        assert document["provider"] == "claude" and document["modelsLabel"] == "Claude Agent"
        assert [row["id"] for row in document["models"]] == ["auto", "claude-opus-4-5", "claude-sonnet-4-5"]
        assert document["models"][0]["displayName"] == "Padrão" and document["models"][0]["on"] is True
        assert all(row["parameters"] == [] for row in document["models"])
        assert document["model"] == "Padrão"
        shown = json.dumps([document["models"], document["model"]], ensure_ascii=False)
        assert "Auto" not in shown and "Composer" not in shown
        assert "Claude Code" not in json.dumps(document, ensure_ascii=False)
        assert lister.seen == [CLAUDE_KEY]
        # A lista lida fica em `modelos.json`, para o guia unir sem subir o runtime.
        stored = json.loads((space_dir(machine, found.id) / "modelos.json").read_text(encoding="utf-8"))
        assert [item["id"] for item in stored["models"]] == ["claude-opus-4-5", "claude-sonnet-4-5"]
        assert CLAUDE_KEY not in json.dumps(stored)
    finally:
        from workspace_agent.__main__ import stop

        stop(running)


def test_escolha_do_cursor_copiada_nao_vale(tmp_path: Path, sdk) -> None:
    from workspace_agent.__main__ import stop

    machine = _machine(tmp_path)
    found = _space(machine, tmp_path, "claude")
    path = space_dir(machine, found.id) / "model.json"
    save_choice(path, ModelChoice("composer-2", ()))
    running = _up(machine, found, list_claude_models=_lister("claude-opus-4-5"))
    try:
        document = running.runs.editor_document()
        assert document["modelId"] == "auto" and document["model"] == "Padrão"
        status, agent, run = _create(running)
        assert status == 201 and _finish(running, agent, run) == "finished"
        assert sdk.clients[0].options.model is None
        # Escolher no espaço Claude grava a chave `claude` e deixa a escolha do Cursor no topo.
        running.runs.editor_act({"action": "model", "id": "claude-opus-4-5"})
        saved = json.loads(path.read_text(encoding="utf-8"))
        assert saved["id"] == "composer-2" and saved["claude"]["id"] == "claude-opus-4-5"
        assert load_choice(path, "claude").model_id == "claude-opus-4-5"
        assert load_choice(path).model_id == "composer-2"
    finally:
        stop(running)


def test_modelos_celular_lista_unida_com_claude(tmp_path: Path) -> None:
    from test_guia import _ask

    claude_option = ModelOption("claude-opus-4-5", "Claude Opus 4.5", (), {})
    machine, neoron, inova, spawns, guide = _model_guide(tmp_path)
    _models_of(machine, neoron.id, AUTO, COMPOSER, claude_option)
    _models_of(machine, inova.id, AUTO, COMPOSER, GPT_X)
    try:
        status, body = _ask(guide, "GET", "/modelos")
        assert status == 200
        payload = json.loads(body)
        assert [item["id"] for item in payload["models"]] == ["auto", "composer", "claude-opus-4-5", "gpt-x"]
        assert payload["models"][2]["parameters"] == []
        assert set(payload["models"][2]) == set(payload["models"][3])
        assert payload["choice"] == {"id": "auto", "params": []}
        assert _ask(guide, "POST", "/modelos", {"id": "claude-opus-4-5"})[0] == 200
        assert spawns.calls == []
    finally:
        spawns.close()
        guide.stop()


def test_modelos_celular_do_runtime_claude_mesma_forma(tmp_path: Path, sdk) -> None:
    from workspace_agent.__main__ import stop

    machine = _machine(tmp_path)
    found = _space(machine, tmp_path, "claude")
    running = _up(machine, found, list_claude_models=_lister("claude-opus-4-5"))
    try:
        status, body, _kind = running.listener.phone_routes.route("GET", "/modelos", b"")
        payload = json.loads(body)
        assert status == 200 and payload["failed"] is False
        assert payload["models"][0]["id"] == "claude-opus-4-5" and payload["models"][0]["parameters"] == []
        assert payload["choice"] == {"id": "auto", "params": []}
        assert CLAUDE_KEY not in body
        # A escolha Claude do espaço aparece em `choice`; a do Cursor no topo não.
        save_choice(space_dir(machine, found.id) / "model.json", ModelChoice("claude-opus-4-5", ()), "claude")
        again = json.loads(running.listener.phone_routes.route("GET", "/modelos", b"")[1])
        assert again["choice"]["id"] == "claude-opus-4-5"
    finally:
        stop(running)


def test_modelo_claude_em_espaco_cursor(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    import fake_sdk

    from workspace_agent.__main__ import stop

    fake_sdk.install(monkeypatch)
    machine = _machine(tmp_path)
    found = _space(machine, tmp_path, "cursor")
    running = _up(machine, found, list_models=lambda _s: [ModelOption("composer-2", "Composer 2", (), {})])
    try:
        routes = running.listener.phone_routes
        assert routes._phone_model({"id": "claude-opus-4-5"}) is None
        assert routes._phone_model({"id": "composer-2"}) is not None
        outcome = running.runs.create(found.name, "oi", phone_choice=routes._phone_model({"id": "claude-opus-4-5"}))
        assert outcome.status == 201
    finally:
        stop(running)


def test_modelo_do_celular_so_no_espaco_que_tem_o_modelo(tmp_path: Path, sdk) -> None:
    from workspace_agent.__main__ import stop

    machine = _machine(tmp_path)
    found = _space(machine, tmp_path, "claude")
    running = _up(machine, found, list_claude_models=_lister("claude-opus-4-5"))
    try:
        routes = running.listener.phone_routes
        assert routes._phone_model({"id": "composer-2"}) is None
        picked = routes._phone_model({"id": "claude-opus-4-5"})
        outcome = running.runs.create(found.name, "oi", phone_choice=picked)
        assert outcome.status == 201
        agent = json.loads(outcome.body)
        assert _finish(running, agent["agentId"], agent["runId"]) == "finished"
        assert sdk.clients[0].options.model == "claude-opus-4-5"
    finally:
        stop(running)


def test_set_model_sem_limite_no_espaco_claude(tmp_path: Path, sdk, monkeypatch: pytest.MonkeyPatch) -> None:
    from workspace_agent import runs as runs_module
    from workspace_agent.__main__ import stop

    machine = _machine(tmp_path)
    found = _space(machine, tmp_path, "claude")
    running = _up(machine, found, list_claude_models=_lister("claude-opus-4-5"))
    try:
        monkeypatch.setattr(runs_module, "decide_model", lambda *_a, **_k: pytest.fail("o limite é do Cursor"))
        running.runs.read_period = lambda: {"limited": True, "other": 100, "auto": 100}
        running.runs.editor_act({"action": "model", "id": "claude-opus-4-5"})
        assert running.runs.notice is None
        document = running.runs.editor_document()
        assert document["modelId"] == "claude-opus-4-5" and document["notice"] is None
        assert NOTICE_LIMIT not in json.dumps(document, ensure_ascii=False)
        saved = json.loads((space_dir(machine, found.id) / "model.json").read_text(encoding="utf-8"))
        assert saved["claude"]["id"] == "claude-opus-4-5"
        running.runs.editor_act({"action": "model", "id": "auto"})
        assert running.runs.editor_document()["modelId"] == "auto"
    finally:
        stop(running)


def test_espaco_cursor_igual_no_seletor(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Regressão: no espaço Cursor o seletor segue com Auto, Composer, parâmetros, limite e Context Usage."""
    import fake_sdk

    from workspace_agent.__main__ import stop

    fake_sdk.install(monkeypatch)
    machine = _machine(tmp_path)
    found = _space(machine, tmp_path, "cursor")
    listed = [ModelOption("composer-2", "Composer 2", (), {}), ModelOption("gpt-5", "GPT 5", (), {})]
    running = _up(machine, found, list_models=lambda _s: listed, list_claude_models=lambda _s: pytest.fail("Cursor não lê a lista Claude"))
    try:
        running.listener.models_now()
        document = running.runs.editor_document()
        assert document["provider"] == "cursor" and document["modelsLabel"] == ""
        assert document["models"][0]["displayName"] == "Auto" and document["model"] == "Auto"
        # Com uma mensagem do usuário há Context Usage; os modelos dessa lista não têm `context`: sem percentual.
        _hold(running.runs, "agent-1", "Loja", "ana", "um pedido")
        usage = running.runs.editor_document()["contextUsage"]
        assert isinstance(usage, dict) and usage["percent"] is None and usage["limit"] is None
        assert [row["id"] for row in document["models"]] == [row["id"] for row in model_rows(listed, None)]
        running.runs.read_period = lambda: {"limited": True, "other": 100, "auto": 0}
        running.runs.editor_act({"action": "model", "id": "gpt-5"})
        assert running.runs.notice == NOTICE_LIMIT
        assert not (space_dir(machine, found.id) / "model.json").read_text(encoding="utf-8").count("claude")
    finally:
        stop(running)


# --- 6.2: chat do espaço Claude ---------------------------------------------------------------------


def test_espaco_claude_mesmo_chat(tmp_path: Path, sdk) -> None:
    from workspace_agent.__main__ import stop

    machine = _machine(tmp_path)
    found = _space(machine, tmp_path, "claude")
    running = _up(machine, found, list_claude_models=_lister("claude-opus-4-5"))
    try:
        status, agent, run = _create(running, "primeira")
        assert status == 201 and agent.startswith("claude-") and _finish(running, agent, run) == "finished"
        document = running.runs.editor_document()
        assert [tab["id"] for tab in document["tabs"]] == [agent]
        assert document["focused"] == agent and document["history"] is not None
        assert document["notice"] is None
        # Sem Context Usage inventado: o documento não traz número e a página esconde o botão.
        assert document["contextUsage"] is None
        page = (Path(__file__).parent.parent / "editor-extension" / "chat.html").read_text(encoding="utf-8")
        assert 'provedor === "claude"' in page and "modelsLabel" in page
        assert "Claude Code" not in page
        assert "Claude Code" not in json.dumps(document, ensure_ascii=False)
    finally:
        stop(running)


def test_dois_espacos_mesmos_diretorios(tmp_path: Path, sdk, monkeypatch: pytest.MonkeyPatch) -> None:
    import fake_sdk

    from workspace_agent.__main__ import stop

    fake_sdk.install(monkeypatch)
    sdk = fake_claude.install(monkeypatch)
    machine = _machine(tmp_path)
    shared = tmp_path / "disco" / "loja"
    shared.mkdir(parents=True)
    cursor, error = create_space(machine, "Loja", "ana", (Folder("loja", str(shared)),), provider="cursor")
    assert error is None and cursor is not None
    claude, error = create_space(machine, "Loja Claude", "pessoal", (Folder("loja", str(shared)),), provider="claude")
    assert error is None and claude is not None
    first = _up(machine, cursor, list_models=lambda _s: [ModelOption("composer-2", "Composer 2", (), {})])
    second = _up(machine, claude, list_claude_models=_lister("claude-opus-4-5"))
    try:
        status_a, agent_a, run_a = _create(first, "do cursor")
        status_b, agent_b, run_b = _create(second, "do claude")
        assert status_a == 201 and status_b == 201
        assert agent_is_of("cursor", agent_a) and agent_is_of("claude", agent_b)
        _finish(first, agent_a, run_a)
        _finish(second, agent_b, run_b)
        ids_a = [tab["id"] for tab in first.runs.editor_document()["tabs"]]
        ids_b = [tab["id"] for tab in second.runs.editor_document()["tabs"]]
        assert ids_a == [agent_a] and ids_b == [agent_b]
        assert first.runs.provider == "cursor" and second.runs.provider == "claude"
        assert first.runs.editor_document()["provider"] == "cursor"
        assert second.runs.editor_document()["provider"] == "claude"
    finally:
        stop(second)
        stop(first)


# --- renovação da lista Claude do espaço ---------------------------------------------------------


def _reader(tmp_path: Path, keys: list[str | None], fetched: list[list[ModelOption] | None], clock: list[float]):
    from workspace_agent.__main__ import _claude_model_reader

    calls: list[str] = []

    def fetch(secret: str) -> list[ModelOption] | None:
        calls.append(secret)
        return fetched.pop(0) if fetched else None

    reader = _claude_model_reader(tmp_path / "modelos.json", lambda: keys[0], fetch, lambda: clock[0])
    return reader, calls


def _ids(listed: list[object]) -> list[str]:
    return [item.id for item in listed]  # type: ignore[attr-defined]


def test_lista_claude_nao_faz_rede_a_cada_desenho(tmp_path: Path) -> None:
    keys: list[str | None] = ["chave-a"]
    clock = [1000.0]
    reader, calls = _reader(tmp_path, keys, [[ModelOption("claude-a", "A", (), {})]], clock)

    assert _ids(reader()) == ["claude-a"]
    assert _ids(reader()) == ["claude-a"]
    assert len(calls) == 1


def test_lista_claude_renova_depois_de_24_horas(tmp_path: Path) -> None:
    keys: list[str | None] = ["chave-a"]
    clock = [1000.0]
    reader, calls = _reader(tmp_path, keys, [[ModelOption("claude-a", "A", (), {})], [ModelOption("claude-b", "B", (), {})]], clock)
    assert _ids(reader()) == ["claude-a"]

    clock[0] += 23 * 3600
    assert _ids(reader()) == ["claude-a"]
    clock[0] += 2 * 3600
    assert _ids(reader()) == ["claude-b"]
    assert len(calls) == 2
    assert _ids(read_model_list(tmp_path / "modelos.json") or []) == ["claude-b"]


def test_lista_claude_velha_fica_se_a_renovacao_falha(tmp_path: Path) -> None:
    keys: list[str | None] = ["chave-a"]
    clock = [1000.0]
    reader, calls = _reader(tmp_path, keys, [[ModelOption("claude-a", "A", (), {})]], clock)
    reader()

    clock[0] += 25 * 3600
    assert _ids(reader()) == ["claude-a"]
    assert _ids(reader()) == ["claude-a"]
    # A falha não se repete a cada desenho.
    assert len(calls) == 2


def test_lista_claude_do_arquivo_velho_e_lida_de_novo(tmp_path: Path) -> None:
    import os

    stored = tmp_path / "modelos.json"
    write_model_list(stored, [ModelOption("claude-velho", "Velho", (), {})])
    os.utime(stored, (1000.0, 1000.0))
    keys: list[str | None] = ["chave-a"]
    clock = [1000.0 + 30 * 3600]
    reader, calls = _reader(tmp_path, keys, [[ModelOption("claude-novo", "Novo", (), {})]], clock)

    assert _ids(reader()) == ["claude-novo"]
    assert len(calls) == 1


def test_lista_claude_some_ao_trocar_ou_retirar_a_chave(tmp_path: Path) -> None:
    keys: list[str | None] = ["chave-a"]
    clock = [1000.0]
    reader, calls = _reader(tmp_path, keys, [[ModelOption("claude-a", "A", (), {})], [ModelOption("claude-b", "B", (), {})]], clock)
    assert _ids(reader()) == ["claude-a"]
    assert (tmp_path / "modelos.json").is_file()

    keys[0] = "chave-b"
    assert _ids(reader()) == ["claude-b"]
    assert calls == ["chave-a", "chave-b"]

    keys[0] = None
    assert reader() == []
    assert not (tmp_path / "modelos.json").exists()
