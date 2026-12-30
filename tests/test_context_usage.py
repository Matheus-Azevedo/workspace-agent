"""Cartão «Context Usage» com os números do SDK (`tokenDetails` / `GetPromptContextUsage`). Sem rede: SDK falso."""

from __future__ import annotations

import time
from types import SimpleNamespace

import pytest

import fake_sdk
from test_chat import _hold, _runs
from workspace_agent.agent.chat import context_usage
from workspace_agent.agent.run_types import RunRequest
from workspace_agent.agent.sdk_run import CONTEXT_METHODS, SdkPort, parse_prompt_context
from workspace_agent.core.domain import RunLine

# Os números do screenshot do Cursor.
_CATEGORIES = [
    {"id": "conversation", "label": "Conversation", "estimatedTokens": 2300},
    {"id": "system_prompt", "label": "System prompt", "estimatedTokens": 1900},
    {"id": "tool_definitions", "label": "Tool definitions", "estimatedTokens": 8100},
    {"id": "rules", "label": "Rules", "estimatedTokens": 511},
    {"id": "skills", "label": "Skills", "estimatedTokens": 7900},
    {"id": "mcp", "label": "MCP & dynamic tools", "estimatedTokens": 6300},
    {"id": "subagents", "label": "Subagent definitions", "estimatedTokens": 2200},
]
_DETAILS = {
    "tokenDetails": {
        "usedTokens": 29200,
        "maxTokens": "300000",
        "breakdown": {"totalUsedTokens": 29200, "maxTokens": 300000, "categories": _CATEGORIES},
    }
}
_LABELS = [
    "System prompt",
    "Tool definitions",
    "Rules",
    "Skills",
    "MCP & dynamic tools",
    "Subagent definitions",
    "Conversation",
]


def test_context_usage_com_real_sem_til_e_percentual_do_sdk() -> None:
    usage = context_usage([RunLine("user", text="oi")], "auto", [], skills_text="s" * 400, real=parse_prompt_context(_DETAILS))
    assert usage["approx"] is False
    assert [part["label"] for part in usage["parts"]] == _LABELS
    assert usage["parts"][0] == {"id": "system", "label": "System prompt", "color": "#979797", "tokens": 1900, "display": "1.9K"}
    assert usage["used"] == 29200 and usage["limit"] == 300000 and usage["percent"] == 10
    assert usage["usedDisplay"] == "29.2K" and usage["limitDisplay"] == "300K"


def test_context_usage_com_real_omite_linha_zerada() -> None:
    real = {"used": 10, "max": 100, "breakdown": {"system": 10, "rules": 0}}
    assert [part["id"] for part in context_usage([], "auto", [], real=real)["parts"]] == ["system"]


@pytest.mark.parametrize(
    "real",
    [
        {"used": None, "max": None, "breakdown": {"system": 1900}},
        {"used": 29200, "max": 0, "breakdown": {"system": 1900}},
    ],
)
def test_context_usage_breakdown_parcial_fica_estimativa(real: dict[str, object]) -> None:
    usage = context_usage([RunLine("user", text="u" * 40)], "auto", [], real=real)
    assert usage["approx"] is True and usage["usedDisplay"].startswith("~")
    assert [(part["label"], part["tokens"]) for part in usage["parts"]] == [("~System prompt", 1900), ("~Conversation", 10)]


def test_context_usage_used_sem_breakdown_fica_estimativa() -> None:
    real = parse_prompt_context({"tokenDetails": {"usedTokens": 500, "maxTokens": 1000}})
    usage = context_usage([RunLine("user", text="u" * 40)], "auto", [], real=real)
    assert usage["approx"] is True and usage["used"] == 10 and usage["limit"] is None


def test_parse_prompt_context_formatos() -> None:
    snake = {"used_tokens": 5, "max_tokens": 10, "parts": [{"id": "summarized_conversation", "tokens": 3}]}
    assert parse_prompt_context(snake) == {"used": 5, "max": 10, "breakdown": {"conversation": 3}}
    tree = {
        "tree": {
            "nodes": [
                {"id": "a", "categoryId": "mcp", "estimatedTokens": 7},
                {"id": "b", "parentId": "a", "categoryId": "mcp", "estimatedTokens": 7},
            ]
        }
    }
    assert parse_prompt_context(tree) == {"used": None, "max": None, "breakdown": {"mcp": 7}}
    # O gasto do turno e o resultado de uma ferramenta não são ocupação.
    assert parse_prompt_context({"type": "turn-ended", "usage": {"inputTokens": 9}}) is None
    assert parse_prompt_context({"result": {"usedTokens": 1, "maxTokens": 2}}) is None
    assert parse_prompt_context({}) is None


def _request() -> RunRequest:
    request = RunRequest("k", "/w", "oi")
    request.account = "pessoal"
    return request


@pytest.fixture
def held(monkeypatch: pytest.MonkeyPatch):
    """Uma porta real sobre o SDK falso, com uma run segurada (em curso)."""
    sdk = fake_sdk.install(monkeypatch)
    sdk.script(hold=True)
    port = SdkPort()
    try:
        yield sdk, port
    finally:
        for run in sdk.runs:
            run.release()
        port.close()


def test_porta_pede_o_contexto_da_run_em_curso_e_guarda(held) -> None:
    sdk, port = held
    opened = port.open(_request())
    sdk.prompt_context_script(opened.run_id, _DETAILS)
    assert port.prompt_context(opened.run_id)["used"] == 29200
    assert port.prompt_context(opened.run_id)["max"] == 300000
    # Dado recente: não pede de novo.
    assert sdk.unary_calls == [(CONTEXT_METHODS[0], opened.run_id)]


def test_porta_sem_o_rpc_devolve_none_e_nao_insiste(held) -> None:
    sdk, port = held
    opened = port.open(_request())
    assert port.prompt_context(opened.run_id) is None
    assert port.prompt_context(opened.run_id) is None
    assert [method for method, _run in sdk.unary_calls] == list(CONTEXT_METHODS)
    assert port.live(opened.agent_id)  # o erro do RPC não derruba a ponte


def test_porta_le_o_token_details_do_interaction_update(monkeypatch: pytest.MonkeyPatch) -> None:
    sdk = fake_sdk.install(monkeypatch)
    unknown = SimpleNamespace(type="token-details", update=_DETAILS)
    sdk.script(events=[fake_sdk.update(unknown)])
    port = SdkPort()
    try:
        opened = port.open(_request())
        until = time.monotonic() + 5
        while port.prompt_context(opened.run_id) is None and time.monotonic() < until:
            time.sleep(0.01)
        assert port.prompt_context(opened.run_id)["breakdown"]["subagents"] == 2200
    finally:
        port.close()


def test_editor_document_usa_o_numero_da_porta() -> None:
    runs, port = _runs()
    _hold(runs, "agent-1", "repo", "pessoal", "pedido")
    asked: list[str] = []
    port.prompt_context = lambda run_id: asked.append(run_id) or parse_prompt_context(_DETAILS)
    usage = runs.editor_document()["contextUsage"]
    assert asked == ["run-1"]
    assert usage["approx"] is False and usage["usedDisplay"] == "29.2K"
    # Depois de um resumo, o número da run é velho: volta a estimativa.
    runs.board.get("agent-1", "run-1").lines.append(RunLine("summary", text="resumo"))
    assert runs.editor_document()["contextUsage"]["approx"] is True
