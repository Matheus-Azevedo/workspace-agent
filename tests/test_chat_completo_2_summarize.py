"""Change `chat-completo`, Fase 2-D (tasks 2.2, 2.3, 2.5 e o backend da 2.4): resumir a conversa local.

Sem rede e sem SDK de verdade. A porta de verdade (`SdkPort`) roda sobre o SDK falso (`fake_sdk`); os testes só de `Runs`
usam a porta em Python puro com `SummarizeMixin` (`fake_ports`), que o produto reconhece pela presença do método.
"""

from __future__ import annotations

import json
import logging
import math
import threading
import time
from collections.abc import Iterator
from pathlib import Path

import fake_sdk
import pytest
from fake_ports import SummarizeMixin, port_with

from conftest import space_scope
from test_chat import _hold, _runs
from test_chat_confiavel import KEY, PROMPT, WORKSPACE, _create, _settle
from test_run import _Port
from workspace_agent import sdk_run
from workspace_agent.claude_run import ClaudePort
from workspace_agent.copy_store import write_conversations
from workspace_agent.domain import Folder, KeyGate, KeyRecord, RunLine
from workspace_agent.runs import MESSAGES, SENDING, SUMMARY_RUNNING, Runs
from workspace_agent.sdk_run import SdkPort


@pytest.fixture
def stack(monkeypatch: pytest.MonkeyPatch) -> Iterator[tuple[fake_sdk.FakeSdk, SdkPort, Runs]]:
    sdk = fake_sdk.install(monkeypatch)
    port = SdkPort()
    runs = Runs(
        space_scope(Folder("repo", WORKSPACE), account="ana"),
        KeyGate(KeyRecord("Ana", None)),
        lambda: KEY,
        lambda _path: True,
        port,
        lambda: "auto",
    )
    try:
        yield sdk, port, runs
    finally:
        port.close()


def _with_summary(agent: str = "agent-1", text: str = "um fio", status: str = "finished"):
    """`Runs` com a porta em Python puro que TEM `summarize`, e uma conversa parada."""
    runs, _plain = _runs()
    port = port_with(_Port, SummarizeMixin)()
    runs.port = port
    item = _hold(runs, agent, "repo", "pessoal", text, status=status)
    return runs, port, item


def _kinds(runs: Runs, agent: str) -> list[str]:
    return [line.kind for line in runs.board.thread(agent)]


def _summaries(runs: Runs, agent: str) -> list[str]:
    return [line.text for line in runs.board.thread(agent) if line.kind == "summary"]


def _snapshot(runs: Runs, agent: str) -> list[tuple[str, str, str]]:
    return [(line.kind, line.state, line.text) for line in runs.board.thread(agent)]


# -- 2.2 e 2.3: o porto e a ação ------------------------------------------------------------------


def test_summarize_grava_a_linha_summary(stack, tmp_path: Path) -> None:
    sdk, _port, runs = stack
    agent, run = _create(runs)
    _settle(runs, agent, run)
    before = len(runs.board.listed())
    sdk.summarize_script(text="resumo X")
    outcome = runs.summarize(agent)
    assert outcome.status == 200 and json.loads(outcome.body) == {"summarized": True}
    assert _summaries(runs, agent) == ["resumo X"]
    # Sem mensagem do usuário nova, sem run nova no quadro e sem `send` extra no SDK.
    assert _kinds(runs, agent).count("user") == 1
    assert len(runs.board.listed()) == before
    assert runs.board.active(agent) is None
    assert sdk.agents[0].prompts == [PROMPT]
    assert [run_.id for run_ in sdk.runs if "-run-" in run_.id] == [run]
    assert [call[0] for call in sdk.clients[WORKSPACE].calls].count("summarize") == 1
    # A linha vai para `conversations.json` e volta no restore.
    write_conversations(tmp_path, runs, "ana", (KEY,))
    again, _plain = _runs("ana")
    again.restore(tmp_path / "conversations.json")
    assert _summaries(again, agent) == ["resumo X"]
    assert runs._inflight == set() and runs._summarizing == set()


def test_summarize_reabre_o_agente_salvo_depois_do_reinicio(stack, tmp_path: Path) -> None:
    sdk, port, runs = stack
    agent, run = _create(runs)
    _settle(runs, agent, run)
    write_conversations(tmp_path, runs, "ana", (KEY,))
    port.close()
    sdk.restart_process()
    # Processo novo: o agente não está vivo na porta, então o resumo o acorda (`resume`), sem enviar nada.
    fresh = SdkPort()
    again = Runs(
        space_scope(Folder("repo", WORKSPACE), account="ana"),
        KeyGate(KeyRecord("Ana", None)),
        lambda: KEY,
        lambda _path: True,
        fresh,
        lambda: "auto",
    )
    try:
        again.restore(tmp_path / "conversations.json")
        sdk.summarize_script(text="resumo depois do reinício")
        assert not fresh.live(agent)
        outcome = again.summarize(agent)
        assert outcome.status == 200, outcome.body
        assert _summaries(again, agent) == ["resumo depois do reinício"]
        assert fresh.live(agent)
        assert [call[0] for call in sdk.clients[WORKSPACE].calls] == ["resume", "summarize"]
        assert sdk.agents[0].prompts == [PROMPT]
    finally:
        fresh.close()


def test_summarize_agente_que_sumiu_do_sdk_vira_404(stack) -> None:
    sdk, _port, runs = stack
    sdk.strict_resume = True
    runs.board.hold(_conversation("agent-fantasma"))
    outcome = runs.summarize("agent-fantasma")
    assert outcome.status == 404 and outcome.body == "O agente salvo não foi encontrado."
    assert _summaries(runs, "agent-fantasma") == []


def _conversation(agent: str):
    from workspace_agent.domain import LocalRun

    item = LocalRun(agent, "run-1", "finished", "repo", "ana")
    item.cwd = WORKSPACE
    item.lines.append(RunLine("user", text="oi"))
    return item


def test_summarize_configuration_error_mensagem_propria(stack) -> None:
    sdk, _port, runs = stack
    agent, run = _create(runs)
    _settle(runs, agent, run)
    before = _snapshot(runs, agent)
    sdk.fail("summarize", fake_sdk.ConfigurationError("não vale SEGREDO"))
    outcome = runs.summarize(agent)
    assert outcome.status == 502 and outcome.body == MESSAGES["not_local"]
    assert "SEGREDO" not in outcome.body
    assert _snapshot(runs, agent) == before


def test_summarize_bad_request_mensagem_propria(stack) -> None:
    sdk, _port, runs = stack
    agent, run = _create(runs)
    _settle(runs, agent, run)
    before = _snapshot(runs, agent)
    sdk.fail("summarize", fake_sdk.BadRequestError("sem conversa SEGREDO"))
    outcome = runs.summarize(agent)
    assert outcome.status == 502 and outcome.body == MESSAGES["empty"]
    assert _snapshot(runs, agent) == before


def test_summarize_agente_de_nuvem_vira_mensagem_propria(stack) -> None:
    # O próprio SDK falso recusa o agente `bc-N` com `ConfigurationError`, sem injeção.
    sdk, _port, runs = stack
    sdk.cloud = True
    agent, run = _create(runs)
    assert agent.startswith("bc-")
    _settle(runs, agent, run)
    outcome = runs.summarize(agent)
    assert outcome.status == 502 and outcome.body == MESSAGES["not_local"]
    assert _summaries(runs, agent) == []


@pytest.mark.parametrize("script", [{"failed": True}, {"text": ""}])
def test_summarize_sem_texto_ou_com_falha_nao_grava_linha(stack, script: dict[str, object]) -> None:
    sdk, _port, runs = stack
    agent, run = _create(runs)
    _settle(runs, agent, run)
    before = _snapshot(runs, agent)
    sdk.summarize_script(**script)
    outcome = runs.summarize(agent)
    assert outcome.status == 502 and outcome.body == MESSAGES["no_summary"]
    assert _snapshot(runs, agent) == before


def test_summarize_prazo_nao_barra_o_cancelar(stack, monkeypatch: pytest.MonkeyPatch) -> None:
    sdk, _port, runs = stack
    monkeypatch.setitem(sdk_run.DEADLINES, "summarize", 0.3)
    first, first_run = _create(runs, "conversa A")
    _settle(runs, first, first_run)
    sdk.script(hold=True)
    second, second_run = _create(runs, "conversa B")
    sdk.hang("summarize")
    answers: dict[str, object] = {}

    def slow() -> None:
        answers["summarize"] = runs.summarize(first)

    thread = threading.Thread(target=slow)
    thread.start()
    assert sdk.hung_event("summarize").wait(2.0)
    started = time.monotonic()
    stopped = runs.cancel(second, second_run)
    quick = time.monotonic() - started
    thread.join(timeout=5)
    assert stopped.status == 200
    assert quick < 0.8
    assert answers["summarize"].body == MESSAGES["timeout"]  # type: ignore[attr-defined]
    assert _summaries(runs, first) == []
    assert runs._inflight == set() and runs._summarizing == set()


def test_summarize_segura_o_inflight_e_recusa_o_envio_do_mesmo_agente() -> None:
    runs, port, _item = _with_summary()
    port.summarize_gate = threading.Event()
    answers: dict[str, object] = {}
    thread = threading.Thread(target=lambda: answers.update(summarize=runs.summarize("agent-1")))
    thread.start()
    assert port.summarizing.wait(2.0)
    try:
        # A trava do estado está solta (a E/S da porta roda fora dela) e o agente está marcado.
        assert runs.editor_document()["summarizing"] is True
        assert runs.send("agent-1", "outra coisa").status == 409
        assert runs.send("agent-1", "outra coisa").body == SENDING
        assert runs.summarize("agent-1").body == SENDING
    finally:
        port.summarize_gate.set()
        thread.join(timeout=5)
    assert answers["summarize"].status == 200  # type: ignore[attr-defined]
    assert runs.editor_document()["summarizing"] is False


def test_summarize_run_em_curso_recusada() -> None:
    runs, port, _item = _with_summary(status="running")
    document = runs.editor_act({"action": "summarize"})
    assert document["error"] == SUMMARY_RUNNING
    document = runs.editor_act({"action": "send", "text": "/compact"})
    assert document["error"] == SUMMARY_RUNNING
    assert runs.summarize("agent-1").status == 409
    assert port.summarized == []
    assert _summaries(runs, "agent-1") == []


def test_summarize_durante_o_cancelar_e_recusado() -> None:
    runs, port, _item = _with_summary()
    runs._cancelling.add("agent-1")
    assert runs.summarize("agent-1").status == 409
    assert port.summarized == []


def test_summarize_conversa_vazia_nao_chama_o_sdk(stack) -> None:
    sdk, _port, runs = stack
    runs.editor_act({"action": "new"})
    document = runs.editor_document()
    draft = document["focused"]
    assert str(draft).startswith("draft-")
    before = (_snapshot(runs, draft), [item.agent_id for item in runs.board.listed()])
    for text in ("/summarize", "/compact"):
        after = runs.editor_act({"action": "send", "text": text})
        assert after["error"] == ""
    runs.editor_act({"action": "summarize"})
    assert (_snapshot(runs, draft), [item.agent_id for item in runs.board.listed()]) == before
    # Nenhuma ponte lançada, nenhum agente, nenhuma run: o texto não virou conversa.
    assert sdk.launches == 0 and sdk.agents == [] and sdk.runs == []
    assert runs.board.any_running() is False


def test_summarize_conversa_sem_mensagem_do_usuario_nao_chama_a_porta() -> None:
    runs, port, item = _with_summary()
    item.lines.clear()
    item.lines.append(RunLine("status", state="finished"))
    outcome = runs.summarize("agent-1")
    assert outcome.status == 200 and json.loads(outcome.body) == {"summarized": False}
    assert port.summarized == []
    assert _kinds(runs, "agent-1") == ["status"]


def test_summarize_compact_e_summarize_nao_enviam_mensagem() -> None:
    runs, port, _item = _with_summary()
    for text in ("/summarize", "/compact", "  /summarize  "):
        document = runs.editor_act({"action": "send", "text": text})
        assert document["error"] == ""
    assert len(port.summarized) == 3
    assert port.sent == [] and port.opened == []
    assert _kinds(runs, "agent-1").count("user") == 1
    assert _summaries(runs, "agent-1") == ["resumo"] * 3
    assert len(runs.board.listed()) == 1 and runs.board.active("agent-1") is None
    # Com argumento já é um pedido comum: segue para o SDK como mensagem.
    runs.editor_act({"action": "send", "text": "/summarize agora"})
    assert port.sent == [("agent-1", "/summarize agora")]


def test_summarize_pedido_leva_a_conversa_e_nao_leva_prompt() -> None:
    runs, port, item = _with_summary()
    item.cwd = "/tmp/repo"
    assert runs.summarize("agent-1").status == 200
    [request] = port.summarized
    assert request.agent_id == "agent-1" and request.cwd == "/tmp/repo"
    assert request.prompt == "" and request.account == "pessoal"


def test_summarize_falha_da_porta_vira_erro_e_o_fio_nao_muda() -> None:
    runs, port, _item = _with_summary()
    before = _snapshot(runs, "agent-1")
    port.summarize_error = sdk_run.RunStartError("limit", "30")
    document = runs.editor_act({"action": "summarize"})
    assert document["error"] == MESSAGES["limit"] + " Tente de novo em 30 s."
    assert _snapshot(runs, "agent-1") == before
    assert runs._inflight == set() and runs._summarizing == set()


def test_summarize_agente_de_outro_provedor_nao_chama_a_porta() -> None:
    runs, port, _item = _with_summary(agent="claude-1")
    outcome = runs.summarize("claude-1")
    assert outcome.status == 404
    assert port.summarized == []


# -- 2.4 (backend): menu `/` e Claude --------------------------------------------------------------


def test_summarize_claude_nao_chama_o_adaptador() -> None:
    runs, port, _item = _with_summary(agent="claude-1")
    # Mesmo com um porto que tivesse `summarize`, o espaço Claude nunca o chama.
    runs.provider = "claude"
    document = runs.editor_document()
    item = {entry["name"]: entry for entry in document["slash"]}["/summarize"]
    assert item["kind"] == "builtin" and item["disabled"] == MESSAGES["claude"]
    for text in ("/summarize", "/compact"):
        after = runs.editor_act({"action": "send", "text": text})
        assert after["error"] == MESSAGES["claude"]
    assert runs.summarize("claude-1").status == 422
    assert port.summarized == [] and port.sent == [] and port.opened == []
    assert _summaries(runs, "claude-1") == []
    # O adaptador Claude de verdade não tem o método, e a resposta vale até numa aba nova.
    assert not hasattr(ClaudePort, "summarize")
    runs.editor_act({"action": "new"})
    assert runs.editor_act({"action": "send", "text": "/summarize"})["error"] == MESSAGES["claude"]


def test_summarize_menu_slash_cursor_habilitado() -> None:
    runs, _port, _item = _with_summary()
    document = runs.editor_document()
    by_name = {entry["name"]: entry for entry in document["slash"]}
    item = by_name["/summarize"]
    assert item["kind"] == "builtin" and "disabled" not in item and item["description"]
    # `/compact` só digita: não aparece no menu, e o `/summarize` aparece uma vez.
    assert "/compact" not in by_name
    assert [entry["name"] for entry in document["slash"]].count("/summarize") == 1
    # Os outros itens não ganham o campo `disabled`.
    assert all("disabled" not in entry for name, entry in by_name.items() if name != "/summarize")


def test_summarize_menu_slash_porta_sem_summarize_fica_desabilitado() -> None:
    runs, _port = _runs()
    _hold(runs, "agent-1", "repo", "pessoal", "um fio")
    item = {entry["name"]: entry for entry in runs.editor_document()["slash"]}["/summarize"]
    assert item["disabled"] == MESSAGES["claude"]
    assert runs.summarize("agent-1").status == 422


def test_summarize_builtin_vence_o_comando_de_pasta_de_mesmo_nome(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("workspace_agent.commands.user_commands_dir", lambda: tmp_path / "sem-comandos-da-maquina")
    folder = tmp_path / "repo"
    (folder / ".cursor" / "commands").mkdir(parents=True)
    (folder / ".cursor" / "commands" / "compact.md").write_text("Corpo.", encoding="utf-8")
    (folder / ".cursor" / "commands" / "summarize.md").write_text("Corpo.", encoding="utf-8")
    runs, _port = _runs("pessoal", Folder("repo", str(folder)))
    runs.is_dir = lambda path: Path(path).is_dir()
    runs.port = port_with(_Port, SummarizeMixin)()
    items = runs.editor_document()["slash"]
    assert [entry["name"] for entry in items].count("/summarize") == 1
    assert next(entry for entry in items if entry["name"] == "/summarize")["kind"] == "builtin"
    assert "/compact" not in [entry["name"] for entry in items]


# -- 2.5: Context Usage ------------------------------------------------------------------------------


def test_summarize_linha_alimenta_o_context_usage() -> None:
    runs, _port, _item = _with_summary(text="a" * 40)
    before = runs.editor_document()["contextUsage"]
    assert [part["id"] for part in before["parts"]] == ["conversation"]
    assert runs.summarize("agent-1").status == 200
    usage = runs.editor_document()["contextUsage"]
    parts = {part["id"]: part for part in usage["parts"]}
    assert parts["summary"]["label"] == "~Summarized conversation"
    assert parts["summary"]["tokens"] == math.ceil(len("resumo") / 4)
    # O texto do resumo não conta duas vezes: a linha `summary` fica fora de `~Conversation`.
    assert parts["conversation"]["tokens"] == 10
    assert usage["used"] == parts["summary"]["tokens"] + 10
    # O resumo mais recente vale.
    runs.port.summary_text = "y" * 80  # type: ignore[attr-defined]
    assert runs.summarize("agent-1").status == 200
    parts = {part["id"]: part for part in runs.editor_document()["contextUsage"]["parts"]}
    assert parts["summary"]["tokens"] == 20 and parts["conversation"]["tokens"] == 10


def test_summarize_sem_resumo_nao_tem_linha_de_resumo_no_context_usage() -> None:
    runs, _port, _item = _with_summary()
    usage = runs.editor_document()["contextUsage"]
    assert "summary" not in {part["id"] for part in usage["parts"]}


# -- privacidade e celular -----------------------------------------------------------------------------


def test_summarize_mensagem_sem_chave_nem_texto_da_conversa(stack, caplog, tmp_path: Path) -> None:
    sdk, _port, runs = stack
    agent, run = _create(runs)
    _settle(runs, agent, run)
    secret = f"{KEY} {PROMPT}"
    errors = [
        fake_sdk.ConfigurationError(secret),
        fake_sdk.BadRequestError(secret),
        fake_sdk.AuthenticationError(secret),
        fake_sdk.RateLimitError(secret),
        fake_sdk.NetworkError(secret),
    ]
    with caplog.at_level(logging.DEBUG):
        for error in errors:
            sdk.fail("summarize", error)
            outcome = runs.summarize(agent)
            assert outcome.status == 502
            assert KEY not in outcome.body and PROMPT not in outcome.body
        document = runs.editor_act({"action": "summarize"})
    assert KEY not in json.dumps(document, ensure_ascii=False) and PROMPT not in document["error"]
    assert KEY not in caplog.text
    # O resumo que o SDK devolve com a chave dentro não chega ao disco.
    sdk.summarize_script(text=f"o usuário colou {KEY} aqui")
    assert runs.summarize(agent).status == 200
    write_conversations(tmp_path, runs, "ana", (KEY,))
    saved = (tmp_path / "conversations.json").read_text(encoding="utf-8")
    assert KEY not in saved
    [record] = json.loads(saved)["conversations"]
    assert [line["text"] for line in record["thread"] if line["kind"] == "summary"][-1].endswith(" aqui")


def test_summarize_linha_nao_vai_ao_celular() -> None:
    runs, _port, item = _with_summary()
    item.lines.append(RunLine("summary", text="TEXTO-DO-RESUMO"))
    body = runs.follow("agent-1", "run-1").body
    assert "TEXTO-DO-RESUMO" not in body
    assert [json.loads(row)["kind"] for row in body.strip().splitlines()] == ["user"]


def test_summarize_nao_aparece_na_lista_do_celular() -> None:
    runs, _port, _item = _with_summary()
    assert runs.summarize("agent-1").status == 200
    listed = json.loads(runs.list_conversations().body)["conversations"]
    assert [entry["agentId"] for entry in listed] == ["agent-1"]
    assert "resumo" not in runs.list_conversations().body
