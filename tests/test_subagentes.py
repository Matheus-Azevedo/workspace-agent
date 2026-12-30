"""Subagentes (ferramenta `task`) no fio: a linha, a mescla pelo `call` e o bloco no chat."""

from __future__ import annotations

import json
from types import SimpleNamespace

from workspace_agent.agent.chat import LineCache, step_phrase, thread_view
from workspace_agent.agent.transcript import absorb, render_line
from workspace_agent.agent.sdk_run import SUBAGENT_LIMIT, lines_from_message
from workspace_agent.core.domain import RunLine

ARGS = {
    "description": "Mapear a espera",
    "prompt": "Ache a espera do estoque.",
    "subagentType": {"kind": "explore"},
    "model": "composer-2.5",
}


def _message(status: str, args: object = ARGS, result: object = None, call: str = "c1") -> SimpleNamespace:
    return SimpleNamespace(type="tool_call", name="task", status=status, args=args, result=result, call_id=call)


def _done(**value: object) -> dict[str, object]:
    return {"status": "success", "value": {"isBackground": False, **value}}


def _line(message: SimpleNamespace) -> RunLine:
    [line] = lines_from_message(message)
    return line


def _html(lines: list[RunLine], status: str) -> str:
    return str(thread_view(lines, status, line_cache=None)["html"])


def test_linha_com_args_e_resultado() -> None:
    steps = [
        {"assistantMessage": {"text": "parcial"}},
        {"toolCall": {}},
        {"assistantMessage": {"text": "**relatório**"}},
        {"thinkingMessage": {"text": "fim"}},
    ]
    line = _line(_message("completed", result=_done(conversationSteps=steps, durationMs=42000, resultSuffix="sufixo")))
    assert (line.kind, line.name, line.state, line.text) == ("tool", "task", "completed", "Mapear a espera")
    assert line.extra == {
        "call": "c1",
        "agentType": "explore",
        "model": "composer-2.5",
        "prompt": "Ache a espera do estoque.",
        "report": "**relatório**",
        "ms": 42000,
        "background": False,
    }


def test_linha_relatorio_reserva_tipo_custom_erro_e_teto() -> None:
    typed = [{"type": "assistantMessage", "message": {"text": "do tipo TS"}}]
    assert _line(_message("completed", result=_done(conversationSteps=typed))).extra["report"] == "do tipo TS"
    args = {**ARGS, "subagentType": {"kind": "custom", "name": "revisor"}, "prompt": "x" * (SUBAGENT_LIMIT + 5)}
    line = _line(_message("completed", args, _done(resultSuffix="sufixo")))
    assert line.extra["report"] == "sufixo" and line.extra["agentType"] == "revisor"
    assert len(str(line.extra["prompt"])) == SUBAGENT_LIMIT
    failed = _line(_message("completed", result={"status": "error", "error": {"message": "caiu"}}))
    assert failed.state == "error" and failed.extra["error"] == "caiu"


def test_mescla_por_call_preserva_o_prompt() -> None:
    lines: list[RunLine] = []
    absorb(lines, _line(_message("running")))
    absorb(lines, _line(_message("completed", None, _done(resultSuffix="pronto"))))
    [line] = lines
    assert line.state == "completed" and line.text == "Mapear a espera"
    assert line.extra["prompt"] == ARGS["prompt"] and line.extra["report"] == "pronto"
    assert line.extra["agentType"] == "explore"


def test_celular_nao_leva_prompt_nem_relatorio() -> None:
    line = _line(_message("completed", result=_done(resultSuffix="segredo do relatório")))
    assert json.loads(render_line(line)) == {"kind": "tool", "name": "task", "state": "completed"}


def test_bloco_agrupado_com_escape() -> None:
    hostile = '<img src=x onerror="a()">'
    args = {"description": hostile, "prompt": hostile, "subagentType": {"kind": "custom", "name": hostile}, "model": hostile}
    lines = [
        RunLine("user", text="vai"),
        RunLine("tool", name="read", text="a.py", state="completed"),
        _line(_message("completed", args, _done(resultSuffix=hostile, durationMs=65000), call='c"1')),
        RunLine("thinking", text="entre os dois", extra={"ms": 1000}),
        _line(_message("running", call="c2")),
    ]
    out = _html(lines, "running")
    assert "<img" not in out and 'data-sub="c&quot;1"' in out and 'data-sub="c2:prompt"' in out
    assert out.count('<section class="subagentes">') == 1 and out.count('<details class="subagente ') == 2
    assert "2 subagentes<small>1 rodando</small>" in out
    assert "Concluído" in out and "Rodando" in out and '<i class="spin"></i>' in out and "1min 05s" in out
    # A caixa de ferramentas fica com o resto, e o subagente não entra nela.
    assert "Leu a.py</li>" in out and "Delegou" not in out


def test_um_so_sem_cabecalho_e_relatorio_em_markdown() -> None:
    out = _html([_line(_message("completed", result=_done(resultSuffix="**ok**")))], "finished")
    assert "subagentes-top" not in out and "<strong>ok</strong>" in out


def test_segundo_plano_e_erro() -> None:
    back = _line(_message("completed", result=_done(isBackground=True, durationMs=10)))
    failed = _line(_message("error", call="c2"))
    out = _html([back, failed], "finished")
    assert "Em segundo plano" in out and '<details class="subagente erro"' in out


def test_interrompido_sem_run_ativa_e_de_run_anterior() -> None:
    lines = [RunLine("user", text="vai"), _line(_message("running"))]
    stopped = _html(lines, "cancelled")
    assert "Interrompido" in stopped and 'class="spin"' not in stopped
    # Uma run nova não faz o subagente da anterior voltar a rodar.
    later = lines + [RunLine("status", state="cancelled"), RunLine("user", text="outra")]
    view = thread_view(later, "running", line_cache=None)
    assert "Interrompido" in str(view["html"]) and "Rodando" not in str(view["html"])
    assert not any(step["current"] for step in view["steps"])  # type: ignore[union-attr, index]


def test_cache_acompanha_estado_e_extra() -> None:
    cache = LineCache()
    lines = [RunLine("user", text="vai"), _line(_message("running"))]
    assert "Rodando" in str(thread_view(lines, "running", line_cache=cache)["html"])
    assert "Interrompido" in str(thread_view(lines, "finished", line_cache=cache)["html"])
    absorb(lines, _line(_message("completed", None, _done(resultSuffix="chegou"))))
    assert "chegou" in str(thread_view(lines, "finished", line_cache=cache)["html"])


def test_descricao_nao_vira_caminho() -> None:
    assert step_phrase("task", "Revisar/ajustar/api/rotas", True) == "Delegando Revisar/ajustar/api/rotas"
