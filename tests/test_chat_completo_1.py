"""Change `chat-completo`, Fase 1-A (tasks 1.2, 1.3 e 1.5): Context Usage só com o que se conta.

Sem rede e sem SDK de verdade. O espaço Cursor usa o SDK falso (`fake_sdk`).
"""

from __future__ import annotations

import inspect
import json
from pathlib import Path

import pytest

from test_chat import _Named, _hold, _runs
from test_espacos import _machine, _space
from workspace_agent.__main__ import start, stop
from workspace_agent.agent import chat
from workspace_agent.agent.chat import context_usage
from workspace_agent.agent.models import ModelOption, ModelParam, ModelValue
from workspace_agent.agent.sdk_run import _skill_description, skills_listing
from workspace_agent.core.domain import RunLine, Space

# Sem texto de fonte na estimativa (o `_runs` não tem `toolsText` nem `mcpText`), estas linhas não aparecem.
_OLD_IDS = {"system", "tools", "mcp", "subagents"}


def _ctx() -> ModelOption:
    """Modelo com o parâmetro `context` (200k ou 1m)."""
    return ModelOption(
        "ctx-model",
        "Ctx",
        (ModelParam("context", "Context", (ModelValue("200k", "200K"), ModelValue("1m", "1M"))),),
        {"context": "200k"},
    )


def _choose(runs, model_id: str, **params: str) -> None:
    runs._model_override = {"id": model_id, "params": [{"id": key, "value": value} for key, value in params.items()]}


def _usage_of(runs) -> dict:
    usage = runs.editor_document()["contextUsage"]
    assert usage is not None
    return usage


def _up(machine: Path, found: Space):
    """O runtime do espaço neste processo, sem janela."""
    return start(
        launch=lambda *_a, **_k: None,
        which=lambda _name: None,
        profile_dir=machine / "perfil",
        pick=lambda: None,
        phone_path=machine / "phone-secret.json",
        launch_window=False,
        space=found.id,
        data_root=machine,
        list_models=lambda _s: [],
    )


# -- 1.2 e 1.3: o que se conta e o limite ------------------------------------------------------


def test_context_usage_so_linhas_contaveis_com_limite() -> None:
    runs, _port = _runs()
    _hold(runs, "agent-1", "repo", "pessoal", "a" * 400)
    runs.read_models = lambda: [_ctx()]
    _choose(runs, "ctx-model")
    usage = _usage_of(runs)
    assert [part["id"] for part in usage["parts"]] == ["conversation"]
    part = usage["parts"][0]
    assert part["label"] == "~Conversation" and part["tokens"] == 100
    assert not _OLD_IDS & {item["id"] for item in usage["parts"]}
    assert usage["limit"] == 200000


def test_context_usage_percentual_sobre_o_parametro_context() -> None:
    runs, _port = _runs()
    _hold(runs, "agent-1", "repo", "pessoal", "a" * 80_000)
    runs.read_models = lambda: [_ctx()]
    _choose(runs, "ctx-model", context="200k")
    usage = _usage_of(runs)
    assert usage["used"] == 20_000 and usage["percent"] == 10 and usage["limitDisplay"] == "200K"
    _choose(runs, "ctx-model", context="1m")
    usage = _usage_of(runs)
    assert usage["percent"] == 2 and usage["limit"] == 1_000_000 and usage["limitDisplay"] == "1M"


def test_context_usage_sem_constantes_antigas() -> None:
    runs, _port = _runs()
    _hold(runs, "agent-1", "repo", "pessoal", "uma mensagem qualquer")
    usage = _usage_of(runs)
    ids = [part["id"] for part in usage["parts"]]
    assert set(ids) <= {"rules", "skills", "conversation"}
    assert sum(part["tokens"] for part in usage["parts"]) == usage["used"]
    source = inspect.getsource(chat.context_usage) + inspect.getsource(chat._context_limit)
    for constant in ("690", "4500", "1400", "7500", "256_000", "256000", "800"):
        assert constant not in source


def test_context_usage_linha_sem_fonte_some() -> None:
    runs, _port = _runs()
    _hold(runs, "agent-1", "repo", "pessoal", "pedido")
    runs.context_bits = lambda: {"skillsText": "", "rulesText": ""}
    ids = {part["id"] for part in _usage_of(runs)["parts"]}
    assert "rules" not in ids and "skills" not in ids
    runs.context_bits = lambda: {"skillsText": "", "rulesText": "x" * 40}
    rules = {part["id"]: part for part in _usage_of(runs)["parts"]}["rules"]
    assert rules["tokens"] == 10 and rules["label"] == "~Rules"
    # Ordem fixa das partes, a do cartão do Cursor.
    runs.context_bits = lambda: {"skillsText": "y" * 8, "rulesText": "x" * 8, "toolsText": "t" * 8, "mcpText": "m" * 8}
    assert [part["id"] for part in _usage_of(runs)["parts"]] == ["tools", "rules", "skills", "mcp", "conversation"]


def test_context_usage_summary_text_entra_em_conversation() -> None:
    lines = [RunLine("user", text="u" * 7)]
    usage = context_usage(lines, "auto", [], summary_text="r" * 20)
    assert [part["id"] for part in usage["parts"]] == ["conversation"]
    # 7 + 1 (quebra de linha) + 20 = 28 caracteres.
    assert usage["parts"][0]["tokens"] == 7 and usage["parts"][0]["label"] == "~Conversation"


def test_context_usage_sem_nenhuma_parte_devolve_none() -> None:
    assert context_usage([], "auto", []) is None
    assert context_usage([RunLine("status", text="erro", state="error")], "auto", []) is None


def test_context_usage_skills_pelo_texto_entregue(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    import fake_sdk

    fake_sdk.install(monkeypatch)
    machine = _machine(tmp_path)
    found = _space(machine, "Loja", "ana", "loja")
    body = tmp_path / "SKILL.md"
    body.write_text("CORPO-DA-SKILL " * 200, encoding="utf-8")
    skills = [
        {"name": "revisar", "summary": "Revisa o diff antes de commitar.", "path": str(body)},
        {"name": "sem-resumo", "summary": "", "path": str(body)},
    ]
    running = _up(machine, found)
    try:
        monkeypatch.setattr(running.listener.editor_settings, "run_skills", lambda provider=None: skills)
        bits = running.runs.context_bits()
        listing = skills_listing(skills)
        assert bits["skillsText"] == listing and "CORPO-DA-SKILL" not in bits["skillsText"]
        assert listing in _skill_description(skills)
        usage = context_usage([RunLine("user", text="oi")], "auto", [], skills_text=str(bits["skillsText"]))
        skills_part = {part["id"]: part for part in usage["parts"]}["skills"]
        assert skills_part["tokens"] == -(-len(listing) // 4)
    finally:
        stop(running)


def test_context_bits_rules_e_ferramentas(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """`.cursor/rules` do disco alimenta Rules; as definições das ferramentas próprias, Tool definitions."""
    import fake_sdk

    fake_sdk.install(monkeypatch)
    machine = _machine(tmp_path)
    found = _space(machine, "Loja", "ana", "loja")
    rules = Path(found.folders[0].path) / ".cursor" / "rules"
    rules.mkdir(parents=True)
    (rules / "estilo.mdc").write_text("sempre responder em português " * 50, encoding="utf-8")
    running = _up(machine, found)
    try:
        monkeypatch.setattr(
            running.listener.editor_settings,
            "servers_for_run",
            lambda _account: {"docs": {"command": "npx", "env": {"TOKEN": "segredo"}, "headers": {"A": "segredo"}}},
        )
        monkeypatch.setattr(
            running.listener.editor_settings,
            "run_skills",
            lambda provider=None: [{"name": "revisar", "summary": "Revisa o diff.", "path": "x"}],
        )
        bits = running.runs.context_bits()
        assert "sempre responder em português" in bits["rulesText"]
        assert "read_skill" in bits["toolsText"] and "ask_question" in bits["toolsText"]
        assert "Revisa o diff." not in bits["toolsText"]  # a listagem é a linha Skills
        assert "docs" in bits["mcpText"] and "segredo" not in bits["mcpText"]
    finally:
        stop(running)


def test_context_usage_primeira_mensagem_tudo_com_til() -> None:
    runs, _port = _runs()
    _hold(runs, "agent-1", "repo", "pessoal", "primeira mensagem")
    runs.context_bits = lambda: {"skillsText": "- a: b", "rulesText": "regra " * 5}
    usage = _usage_of(runs)
    assert usage["usedDisplay"].startswith("~") and usage["approx"] is True
    assert all(part["label"].startswith("~") for part in usage["parts"])
    assert not _OLD_IDS & {part["id"] for part in usage["parts"]}


def test_context_usage_conversation_ignora_linhas_de_status() -> None:
    lines = [RunLine("user", text="u" * 40), RunLine("status", text="e" * 400, state="error")]
    usage = context_usage(lines, "auto", [])
    assert {part["id"]: part for part in usage["parts"]}["conversation"]["tokens"] == 10


def test_context_usage_conversation_soma_mensagens_ferramentas_plano_e_pergunta() -> None:
    lines = [
        RunLine("user", text="a" * 8),
        RunLine("assistant", text="b" * 8),
        RunLine("thinking", text="c" * 8),
        RunLine("tool", text="d" * 8, name="read"),
        RunLine("plan", text="e" * 8, name="plan"),
        RunLine("question", text="f" * 8),
    ]
    usage = context_usage(lines, "auto", [])
    # 6 textos de 8 caracteres unidos por 5 quebras de linha: 53 caracteres.
    assert usage["parts"][0]["tokens"] == (53 + 3) // 4


def test_context_usage_modelo_sem_context_sem_percentual() -> None:
    runs, _port = _runs()
    _hold(runs, "agent-1", "repo", "pessoal", "uma conversa " * 50)
    runs.read_models = lambda: [_Named()]
    for choice in ("auto", "grok-4.7"):
        if choice == "auto":
            runs._model_override = None
        else:
            _choose(runs, choice, effort="medium")
        usage = _usage_of(runs)
        assert usage["percent"] is None and usage["limit"] is None and usage["limitDisplay"] is None
        assert usage["usedDisplay"].startswith("~") and usage["approx"] is True
        assert "256" not in json.dumps(usage)


def test_context_usage_modelo_passa_a_ter_context_mostra_percentual() -> None:
    runs, _port = _runs()
    _hold(runs, "agent-1", "repo", "pessoal", "a" * 4000)
    runs.read_models = lambda: [_Named()]
    _choose(runs, "grok-4.7", effort="medium")
    assert _usage_of(runs)["percent"] is None
    runs.read_models = lambda: [_ctx()]
    _choose(runs, "ctx-model")
    usage = _usage_of(runs)
    assert usage["limit"] == 200000 and isinstance(usage["percent"], int)


def test_context_limit_formatos_do_parametro() -> None:
    def limit(raw: str) -> int | None:
        model = ModelOption("m", "M", (ModelParam("context", "C", (ModelValue(raw, raw),)),), {"context": raw})
        return chat._context_limit({"id": "m", "params": []}, [model])

    assert limit("200k") == 200_000
    assert limit("1m") == 1_000_000
    assert limit("1,000") == 1000
    assert limit("131072") == 131_072
    assert limit("x") is None
    assert limit("kk") is None
    assert limit("0") is None
    assert chat._context_limit("auto", [_ctx()]) is None
    assert chat._context_limit({"id": "outro", "params": []}, [_ctx()]) is None
    assert chat._context_limit({"id": "ctx-model", "params": []}, []) is None
