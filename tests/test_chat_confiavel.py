"""Chat confiável (backend): erro da run com motivo, erros tipados, prazo, bridge relançada e cancelar confirmado.

SDK falso (`fake_sdk`), sem rede e sem a ponte de verdade. Cada teste leva o nome do cenário do `code-spec.md`.
"""

from __future__ import annotations

import asyncio
import json
import threading
import time
from collections.abc import Callable, Iterator
from pathlib import Path

import fake_sdk
import pytest

from conftest import saved_records, saved_text, space_scope
from test_chat import _hold, _runs
from test_run import _Port
from workspace_agent.agent import sdk_run
from workspace_agent.agent import conversations
from workspace_agent.agent.chat import QUEUE_DROPPED_MARK
from workspace_agent.agent.run_types import CANCELLING, MESSAGES, RUN_FAILED, explain
from workspace_agent.agent.runs import Runs
from workspace_agent.agent.sdk_run import RunStartError, SdkPort, classify
from workspace_agent.core.copy_store import write_conversations
from workspace_agent.core.domain import Folder, KeyGate, KeyRecord, LocalRun, RunLine

KEY = "chave-secreta-abcdef"
PROMPT = "refatora o módulo de pagamentos agora"
WORKSPACE = "/tmp/repo"


def _until(check: Callable[[], bool], timeout: float = 3.0) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if check():
            return True
        time.sleep(0.01)
    return check()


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


def _create(runs: Runs, prompt: str = PROMPT) -> tuple[str, str]:
    outcome = runs.create("repo", prompt)
    assert outcome.status == 201, outcome.body
    body = json.loads(outcome.body)
    return body["agentId"], body["runId"]


def _settle(runs: Runs, agent: str, run: str, timeout: float = 3.0):
    """Puxa da porta até a run sair de `running`."""
    item = runs.board.get(agent, run)
    assert item is not None
    assert _until(lambda: (runs.conversations.take(agent, run), item.status != "running")[1], timeout)
    return item


def _request(prompt: str = "oi", cwd: str = "/disco/a", agent_id: str = "") -> object:
    from workspace_agent.agent.run_types import RunRequest

    request = RunRequest(KEY, cwd, prompt)
    request.account = "ana"
    request.agent_id = agent_id
    return request


def _errors(item) -> list[RunLine]:
    return [line for line in item.lines if line.kind == "status" and line.state == "error"]


# -- 1. Erro da run com motivo -------------------------------------------------------------------


def test_run_termina_em_erro_com_motivo(stack) -> None:
    sdk, _port, runs = stack
    sdk.script(wait=fake_sdk.RunResult("error", message="cota estourada", code="E1", request_id="r-9"))
    agent, run = _create(runs)
    item = _settle(runs, agent, run)
    [line] = _errors(item)
    assert item.status == "error"
    assert line.text == "cota estourada"
    assert line.extra == {"code": "E1", "request_id": "r-9", "dismissed": False}
    assert runs.board.active(agent) is None


def test_run_erro_sobrevive_ao_reinicio(stack, tmp_path: Path) -> None:
    sdk, _port, runs = stack
    # O SDK ecoa a chave e o pedido na mensagem: nenhum dos dois pode chegar ao fio nem ao disco.
    sdk.script(
        wait=fake_sdk.RunResult("error", message=f"falhou com {KEY} em '{PROMPT}'", code="E1", request_id="r-9")
    )
    agent, run = _create(runs)
    item = _settle(runs, agent, run)
    assert KEY not in item.lines[-1].text and PROMPT not in item.lines[-1].text
    write_conversations(tmp_path, runs, "ana", (KEY,))
    stored = saved_text(tmp_path)
    assert KEY not in stored
    record = saved_records(tmp_path)[0]["thread"][-1]
    # O pedido continua no fio como linha do usuário; a linha de erro não o repete.
    assert record["state"] == "error" and PROMPT not in record["text"]

    again = Runs(
        space_scope(Folder("repo", WORKSPACE), account="ana"),
        KeyGate(KeyRecord("Ana", None)),
        lambda: KEY,
        lambda _path: True,
        _Port(),
        lambda: "auto",
    )
    again.restore(tmp_path / "conversations.json")
    again.editor_act({"action": "open", "id": agent})
    document = again.editor_document()
    assert document["runError"]["requestId"] == "r-9"  # type: ignore[index]
    assert document["runError"]["code"] == "E1"  # type: ignore[index]


def test_run_excecao_no_stream_vira_linha_de_erro(stack) -> None:
    sdk, _port, runs = stack
    sdk.script(raises=fake_sdk.NetworkError("queda com SEGREDO-DO-SDK", request_id="r-3"))
    agent, run = _create(runs)
    item = _settle(runs, agent, run)
    [line] = _errors(item)
    assert item.status == "error"
    assert line.text == MESSAGES["network"]
    assert "SEGREDO-DO-SDK" not in line.text
    assert line.extra["request_id"] == "r-3"


def test_run_erro_sem_motivo_do_sdk_usa_frase_padrao(stack) -> None:
    sdk, _port, runs = stack
    # Bridge antiga: `RunResult` sem `error_message`.
    sdk.script(wait=fake_sdk.RunResult("error"))
    agent, run = _create(runs)
    _settle(runs, agent, run)
    document = runs.editor_document()
    assert document["runError"]["message"] == RUN_FAILED  # type: ignore[index]


def test_run_erro_longo_e_cortado(stack) -> None:
    sdk, _port, runs = stack
    sdk.script(wait=fake_sdk.RunResult("error", message="x" * 1000))
    agent, run = _create(runs)
    item = _settle(runs, agent, run)
    assert len(item.lines[-1].text) == 300


# -- 2. Erros tipados e prazo --------------------------------------------------------------------


def test_run_limite_de_uso_diz_quando_tentar(stack) -> None:
    sdk, _port, runs = stack
    sdk.fail("create", fake_sdk.RateLimitError("limite", retry_after="30"), arrived=False)
    outcome = runs.create("repo", PROMPT)
    assert outcome.status == 502
    assert "Limite de uso atingido." in outcome.body and "30 s" in outcome.body
    assert runs.board.listed() == ()
    assert [call for call in sdk.clients[WORKSPACE].calls if call[0] == "send"] == []


def test_run_chave_invalida_nao_repete_a_chave(stack, caplog: pytest.LogCaptureFixture) -> None:
    sdk, _port, runs = stack
    sdk.fail("create", fake_sdk.AuthenticationError(f"chave {KEY} recusada"), arrived=False)
    outcome = runs.create("repo", PROMPT)
    assert outcome.body == MESSAGES["auth"]
    assert KEY not in outcome.body
    assert KEY not in caplog.text


@pytest.mark.parametrize(
    ("error", "code"),
    [
        (fake_sdk.AuthenticationError("x"), "auth"),
        (fake_sdk.PermissionDeniedError("x"), "auth"),
        (fake_sdk.RateLimitError("x"), "limit"),
        (fake_sdk.AgentBusyError("x"), "busy"),
        (fake_sdk.APITimeoutError("x"), "timeout"),
        (TimeoutError(), "timeout"),
        (fake_sdk.NetworkError("x"), "network"),
        (ValueError("x"), "other"),
    ],
)
def test_run_classifica_o_erro_do_sdk(error: BaseException, code: str) -> None:
    assert classify(error) == code


def test_run_mensagem_do_erro_nunca_repassa_o_texto_do_sdk() -> None:
    other = RunStartError("other")
    assert explain(other) == MESSAGES["other"]
    # `retry_after` sem formato definido: só aparece quando for só dígitos.
    assert "Tente de novo" not in explain(RunStartError("limit", "em 2 minutos"))
    assert explain(RunStartError("limit", "30")).endswith("Tente de novo em 30 s.")
    assert explain(RunStartError("limit"), entered=False) == "Limite de uso atingido. A mensagem não entrou."


def test_run_steer_recusado_por_limite_diz_que_nao_entrou(stack) -> None:
    sdk, _port, runs = stack
    sdk.script(hold=True)
    agent, run = _create(runs)
    sdk.fail("steer", fake_sdk.RateLimitError("limite"), arrived=False)
    outcome = runs.send(agent, "corrige isso", delivery="steer")
    assert outcome.status == 502
    assert outcome.body == "Limite de uso atingido. A mensagem não entrou."
    # A mensagem não entrou: nada no fio nem na fila.
    item = runs.board.get(agent, run)
    assert item is not None and item.pending_followups == []
    assert all(line.text != "corrige isso" for line in item.lines)


def test_run_prazo_esgotado_na_abertura(stack, monkeypatch: pytest.MonkeyPatch) -> None:
    sdk, _port, runs = stack
    monkeypatch.setitem(sdk_run.DEADLINES, "open", 0.3)
    sdk.hang("create")
    started = time.monotonic()
    outcome = runs.create("repo", PROMPT)
    assert time.monotonic() - started < 2.0
    assert outcome.status == 502 and outcome.body == MESSAGES["timeout"]


def test_run_bridge_pendurada_responde_prazo(stack, monkeypatch: pytest.MonkeyPatch) -> None:
    sdk, _port, runs = stack
    monkeypatch.setitem(sdk_run.DEADLINES, "send", 1.0)
    first, first_run = _create(runs, "conversa A")
    _settle(runs, first, first_run)
    sdk.script(hold=True)
    second, second_run = _create(runs, "conversa B")
    sdk.hang("send")
    answers: dict[str, object] = {}

    def slow() -> None:
        answers["send"] = runs.send(first, "mais uma", delivery="steer")

    thread = threading.Thread(target=slow)
    thread.start()
    # Só depois de o `send` entrar na ponte pendurada o Parar da outra conversa é medido.
    assert sdk.hung_event("send").wait(2.0)
    started = time.monotonic()
    stopped = runs.cancel(second, second_run)
    quick = time.monotonic() - started
    thread.join(timeout=5)
    assert stopped.status == 200
    assert quick < 0.8
    assert answers["send"].body == MESSAGES["timeout"]  # type: ignore[attr-defined]


def test_run_lock_do_listener_livre_com_pull_pendurado(monkeypatch: pytest.MonkeyPatch) -> None:
    from types import SimpleNamespace

    from workspace_agent.space.http import Listener

    gate = threading.Event()
    entered = threading.Event()
    hung = {"first": True}

    class _Blocked(_Port):
        def pull(self, agent_id: str, run_id: str) -> list[RunLine]:
            # Só o primeiro pull (o da leitura do chat) pendura; o do cancelar já não.
            if hung["first"]:
                hung["first"] = False
                entered.set()
                gate.wait(5)
            return super().pull(agent_id, run_id)

    # O cancelar espera um pull em curso da mesma run até `PULL_WAIT` (6 s) e segue sem ele. Curto aqui.
    monkeypatch.setattr(conversations, "PULL_WAIT", 0.3)
    port = _Blocked()
    port.on_change = lambda: None  # type: ignore[attr-defined]
    runs = Runs(
        space_scope(Folder("repo", WORKSPACE), account="pessoal"),
        KeyGate(KeyRecord("Ana", None)),
        lambda: KEY,
        lambda _path: True,
        port,
        lambda: "auto",
    )
    _hold(runs, "agent-1", "repo", "pessoal", "um pedido", status="running")
    holder = SimpleNamespace(_lock=threading.Lock(), chat_runs=runs, CHAT_WAIT=5.0)
    holder.chat_document = runs.editor_document
    holder.chat_payload = lambda document, since, agent: Listener.chat_payload(holder, document, since, agent)  # type: ignore[arg-type]
    waiting = threading.Thread(target=lambda: Listener.chat_wait(holder, "", "", False))  # type: ignore[arg-type]
    waiting.start()
    try:
        assert entered.wait(2.0)
        assert holder._lock.acquire(timeout=1)
        holder._lock.release()
        started = time.monotonic()
        assert runs.cancel("agent-1", "run-1").status == 200
        # Bem abaixo do pull pendurado (5 s): o cancelar espera só o `PULL_WAIT` e marca a run como cancelada.
        assert time.monotonic() - started < 2.0
        assert runs.board.get("agent-1", "run-1").status == "cancelled"  # type: ignore[union-attr]
    finally:
        gate.set()
        waiting.join(timeout=5)


# -- 3. Bridge relançada -------------------------------------------------------------------------


def test_run_bridge_caiu_reabre_sem_reiniciar(stack) -> None:
    sdk, port, _runs = stack
    first = port.open(_request())
    old = sdk.clients["/disco/a"]
    sdk.kill_bridge("/disco/a")
    second = port.open(_request("outra"))
    assert sdk.launches == 2
    assert old.closed
    assert sdk.clients["/disco/a"] is not old
    assert second.agent_id != first.agent_id
    assert port.live(second.agent_id)
    # O agente da ponte velha não vale mais: a próxima ação dele retoma em ponte nova.
    assert not port.live(first.agent_id)


def test_run_open_tardio_nao_duplica(stack) -> None:
    sdk, port, _runs = stack
    # `NetworkError` sem causa `ConnectError`: a chamada pode ter chegado, então não repete.
    error = fake_sdk.NetworkError("queda")
    assert error.__cause__ is None
    sdk.fail("create", error, arrived=True)
    with pytest.raises(RunStartError) as caught:
        port.open(_request())
    assert caught.value.code == "network"
    assert [call[0] for call in sdk.clients["/disco/a"].calls] == ["create"]
    assert sdk.launches == 1
    assert sdk.count == 0


def test_run_open_com_conexao_perdida_depois_de_chegar_nao_repete(stack) -> None:
    """O `create` chegou e o `send` do agente falha com `ConnectError`: `reached` impede a repetição e o agente não é duplicado."""
    sdk, port, _runs = stack
    sdk.fail("send", fake_sdk.dead_bridge(), arrived=True)
    with pytest.raises(RunStartError) as caught:
        port.open(_request())
    assert caught.value.code == "network"
    assert sdk.count == 1
    assert sdk.launches == 1
    assert [call[0] for call in sdk.clients["/disco/a"].calls] == ["create", "send"]
    # O agente que não chegou a quem chamou não deixa conta nem slot para trás.
    assert port._accounts == {} and port._slots == {}


def test_run_resume_tardio_nao_repete(stack) -> None:
    sdk, port, _runs = stack
    sdk.fail("resume", fake_sdk.NetworkError("queda"), arrived=True)
    with pytest.raises(RunStartError) as caught:
        port.resume(_request(agent_id="agent-salvo"))
    assert caught.value.code == "network"
    assert [call[0] for call in sdk.clients["/disco/a"].calls] == ["resume"]
    assert sdk.launches == 1


def test_run_send_nao_repete(stack) -> None:
    sdk, port, _runs = stack
    opened = port.open(_request())
    client = sdk.clients["/disco/a"]
    sdk.fail("send", fake_sdk.NetworkError("queda"), arrived=True)
    with pytest.raises(RunStartError) as caught:
        port.send(opened.agent_id, "mais um")
    assert caught.value.code == "network"
    # Um `send` da abertura e um só desta tentativa: o pedido não foi enviado de novo.
    assert [call[0] for call in client.calls].count("send") == 2
    assert sdk.launches == 1
    assert client.closed
    assert not port.live(opened.agent_id)


def test_run_duas_abas_um_slot_uma_bridge(stack) -> None:
    sdk, port, _runs = stack
    sdk.launch_delay = 0.2
    opened: list[object] = []

    def tab(prompt: str) -> None:
        opened.append(port.open(_request(prompt)))

    threads = [threading.Thread(target=tab, args=(text,)) for text in ("a", "b")]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=5)
    assert len(opened) == 2
    assert sdk.launches == 1
    assert not sdk.clients["/disco/a"].closed


def test_run_ponte_que_nao_sobe_responde_prazo(stack, monkeypatch: pytest.MonkeyPatch) -> None:
    sdk, port, _runs = stack
    monkeypatch.setitem(sdk_run.DEADLINES, "launch", 0.2)
    sdk.hang("launch")
    with pytest.raises(RunStartError) as caught:
        port.open(_request())
    assert caught.value.code == "timeout"


# -- 4. Cancelar confirmado ----------------------------------------------------------------------


def _port_empty(port: SdkPort, run: str) -> bool:
    tables = (port._inbox, port._runs, port._streamed, port._done, port._offsets, port._pulled, port._replay)
    return all(run not in table for table in tables) and run not in port._readers


def test_run_cancelada_confirma_e_limpa(stack) -> None:
    sdk, port, runs = stack
    sdk.script(hold=True)
    agent, run = _create(runs)
    outcome = runs.cancel(agent, run)
    assert outcome.status == 200
    assert json.loads(outcome.body) == {"status": "cancelled"}
    item = runs.board.get(agent, run)
    assert item is not None and item.status == "cancelled"
    assert runs.board.active(agent) is None
    # Uma linha `cancelled` só: a do SDK, sem a duplicada do cancelar.
    assert [line.state for line in item.lines if line.kind == "status"] == ["cancelled"]
    again = runs.follow(agent, run)
    assert again.status == 200
    assert json.loads(again.body.strip().split("\n")[-1]) == {"kind": "status", "state": "cancelled"}
    assert sdk.count == 1
    assert sdk.runs[0].cancels == 1
    assert _port_empty(port, run)


def test_run_continuacao_depois_do_cancelamento(stack) -> None:
    sdk, _port, runs = stack
    sdk.script(hold=True)
    agent, run = _create(runs)
    assert runs.cancel(agent, run).status == 200
    outcome = runs.send(agent, "outro pedido")
    assert outcome.status == 201
    assert json.loads(outcome.body)["runId"] != run


def test_run_cancelar_sem_confirmacao_504(stack, monkeypatch: pytest.MonkeyPatch) -> None:
    sdk, _port, runs = stack
    monkeypatch.setattr(sdk_run, "CONFIRM_WAIT", 0.2)
    sdk.script(hold=True, ignore_cancel=True)
    agent, run = _create(runs)
    first = runs.cancel(agent, run)
    item = runs.board.get(agent, run)
    assert first.status == 504
    assert "não confirmou" in first.body
    assert item is not None and item.status == "running"
    assert runs.board.active(agent) is item
    # Cancelar de novo é aceito: a segunda chamada chega ao SDK, que desta vez confirma.
    sdk.runs[0].script["ignore_cancel"] = False
    second = runs.cancel(agent, run)
    assert second.status == 200
    assert sdk.runs[0].cancels == 2
    assert item.status == "cancelled"


def test_run_cancelar_descarta_a_fila(stack) -> None:
    from workspace_agent.agent.chat import thread_view

    sdk, _port, runs = stack
    sdk.script(hold=True)
    agent, run = _create(runs)
    queued = runs.send(agent, "depois disso", delivery="queue")
    assert queued.status == 200
    item = runs.board.get(agent, run)
    assert item is not None and item.pending_followups == ["depois disso"]
    assert runs.cancel(agent, run).status == 200
    assert item.pending_followups == []
    assert any(line.state == "queue_dropped" and line.text == QUEUE_DROPPED_MARK for line in item.lines)
    assert [line.state for line in item.lines if line.kind == "user"][-1] == "dropped"
    assert QUEUE_DROPPED_MARK in str(thread_view(runs.board.thread(agent), "cancelled")["html"])
    # Nada foi enviado depois: só o `send` da abertura chegou ao SDK.
    assert [call[0] for call in sdk.clients[WORKSPACE].calls].count("send") == 1


def test_run_cancelar_com_erro_do_sdk_devolve_a_fila(stack) -> None:
    sdk, _port, runs = stack
    sdk.script(hold=True)
    agent, run = _create(runs)
    runs.send(agent, "depois disso", delivery="queue")
    sdk.fail("cancel", fake_sdk.AuthenticationError("recusada"), arrived=False)
    outcome = runs.cancel(agent, run)
    item = runs.board.get(agent, run)
    assert outcome.status == 502 and outcome.body == MESSAGES["auth"]
    assert item is not None and item.status == "running"
    assert item.pending_followups == ["depois disso"]


def test_run_estado_do_porto_limpo_ao_terminar(stack) -> None:
    sdk, port, runs = stack
    agent, run = _create(runs)
    _settle(runs, agent, run)
    assert _port_empty(port, run)
    assert runs.board.get(agent, run).status == "finished"  # type: ignore[union-attr]


# -- Chat: o aviso de erro acima do compositor ---------------------------------------------------


def _failed(runs: Runs, agent: str = "agent-1", text: str = "cota estourada") -> LocalRun:
    """Uma conversa cuja única run terminou em erro, com o pedido e a linha de erro no fio."""
    item = LocalRun(agent, "run-0", "error", "repo", "pessoal")
    item.title = "faz o pedido"
    item.lines.append(RunLine("user", text="faz o pedido"))
    item.lines.append(
        RunLine("status", text=text, state="error", extra={"code": "E1", "request_id": "r-9", "dismissed": False})
    )
    runs.board.hold(item)
    runs.tabs.focus[("repo", "pessoal")] = agent
    return item


def test_chat_erro_da_run_no_documento() -> None:
    runs, _port = _runs()
    _failed(runs)
    document = runs.editor_document()
    assert document["working"] is False
    assert document["runError"] == {
        "title": "Falha na run",
        "message": "cota estourada",
        "code": "E1",
        "requestId": "r-9",
    }
    # O fio não desenha bloco de erro: o aviso vai acima do compositor.
    assert "cota estourada" not in str(document["threadHtml"])


def test_chat_sem_erro_o_documento_nao_traz_aviso() -> None:
    runs, _port = _runs()
    _hold(runs, "agent-1", "repo", "pessoal", "um fio")
    assert runs.editor_document()["runError"] is None


def test_chat_tentar_de_novo_reenvia_o_ultimo_pedido() -> None:
    runs, port = _runs()
    _failed(runs)
    document = runs.editor_act({"action": "retry"})
    assert port.sent == [("agent-1", "faz o pedido")]
    assert document["runError"] is None
    assert runs.board.active("agent-1") is not None


def test_chat_dispensar_e_reabrir(tmp_path: Path) -> None:
    runs, _port = _runs()
    _failed(runs, "agent-1", "primeiro erro")
    _failed(runs, "agent-2", "segundo erro")
    runs.editor_act({"action": "select", "id": "agent-1"})
    assert runs.editor_document()["runError"]["message"] == "primeiro erro"  # type: ignore[index]
    document = runs.editor_act({"action": "dismissError"})
    assert document["runError"] is None
    write_conversations(tmp_path, runs, "pessoal", ())
    marks = {item["agentId"]: item["thread"][-1]["extra"]["dismissed"] for item in saved_records(tmp_path)}
    assert marks == {"agent-1": True, "agent-2": False}

    again, _other = _runs()
    again.restore(tmp_path / "conversations.json")
    again.editor_act({"action": "select", "id": "agent-1"})
    assert again.editor_document()["runError"] is None
    # O erro de outra conversa, não dispensado, volta.
    again.editor_act({"action": "select", "id": "agent-2"})
    assert again.editor_document()["runError"]["message"] == "segundo erro"  # type: ignore[index]


def test_chat_erro_chega_ao_celular_com_a_mensagem() -> None:
    from workspace_agent.agent.transcript import render_line

    line = RunLine("status", text="cota estourada", state="error", extra={"request_id": "r-9"})
    assert json.loads(render_line(line)) == {"kind": "status", "state": "error", "message": "cota estourada"}
    assert json.loads(render_line(RunLine("status", state="finished"))) == {"kind": "status", "state": "finished"}


# -- 2.3. Estado de `Runs` sem E/S do SDK (concorrência) -----------------------------------------


def test_run_segunda_acao_no_mesmo_agente_devolve_409(stack, monkeypatch: pytest.MonkeyPatch) -> None:
    from workspace_agent.agent.run_types import SENDING

    sdk, _port, runs = stack
    monkeypatch.setitem(sdk_run.DEADLINES, "send", 1.0)
    agent, run = _create(runs, "conversa A")
    _settle(runs, agent, run)
    sdk.hang("send")
    answers: dict[str, object] = {}
    thread = threading.Thread(target=lambda: answers.update(first=runs.send(agent, "um", delivery="steer")))
    thread.start()
    try:
        assert _until(lambda: agent in runs.state.inflight)
        started = time.monotonic()
        second = runs.send(agent, "dois", delivery="steer")
        assert time.monotonic() - started < 0.5
        assert second.status == 409 and second.body == SENDING
    finally:
        thread.join(timeout=5)
    assert answers["first"].body == MESSAGES["timeout"]  # type: ignore[attr-defined]
    # Passada a chamada, o agente volta a aceitar ação.
    assert agent not in runs.state.inflight


def test_run_estado_livre_enquanto_o_open_pendura() -> None:
    gate = threading.Event()
    entered = threading.Event()

    class _Slow(_Port):
        def open(self, request):  # type: ignore[no-untyped-def]
            entered.set()
            gate.wait(5)
            return super().open(request)

    port = _Slow()
    port.on_change = lambda: None  # type: ignore[attr-defined]
    runs = Runs(
        space_scope(Folder("repo", WORKSPACE), account="ana"),
        KeyGate(KeyRecord("Ana", None)),
        lambda: KEY,
        lambda _path: True,
        port,
        lambda: "auto",
    )
    thread = threading.Thread(target=lambda: runs.create("repo", PROMPT))
    thread.start()
    try:
        assert entered.wait(2.0)
        done = threading.Event()
        threading.Thread(target=lambda: (runs.list_conversations(), runs.editor_document(), done.set()), daemon=True).start()
        assert done.wait(1.0), "o estado de Runs ficou preso na chamada à porta"
    finally:
        gate.set()
        thread.join(timeout=5)


def test_run_pull_em_curso_nao_trava_nem_duplica() -> None:
    """Dois `_take` da mesma run: o segundo volta sem esperar o primeiro; o pull da outra run segue."""
    gate = threading.Event()
    calls: list[str] = []

    class _Blocked(_Port):
        def pull(self, agent_id: str, run_id: str) -> list[RunLine]:
            calls.append(agent_id)
            if agent_id == "agent-1":
                gate.wait(5)
            return super().pull(agent_id, run_id)

    port = _Blocked()
    port.on_change = lambda: None  # type: ignore[attr-defined]
    runs = Runs(
        space_scope(Folder("repo", WORKSPACE), account="pessoal"),
        KeyGate(KeyRecord("Ana", None)),
        lambda: KEY,
        lambda _path: True,
        port,
        lambda: "auto",
    )
    _hold(runs, "agent-1", "repo", "pessoal", "um pedido", status="running")
    first = threading.Thread(target=lambda: runs.conversations.take("agent-1", "run-1"))
    first.start()
    try:
        assert _until(lambda: calls == ["agent-1"])
        started = time.monotonic()
        assert runs.conversations.take("agent-1", "run-1") is True
        assert time.monotonic() - started < 0.5
        assert calls == ["agent-1"]
    finally:
        gate.set()
        first.join(timeout=5)


def test_run_cancelar_duas_vezes_no_mesmo_agente_devolve_409(stack, monkeypatch: pytest.MonkeyPatch) -> None:
    from workspace_agent.agent.run_types import CANCELLING

    sdk, _port, runs = stack
    monkeypatch.setattr(sdk_run, "CONFIRM_WAIT", 0.8)
    sdk.script(hold=True, ignore_cancel=True)
    agent, run = _create(runs)
    answers: dict[str, object] = {}
    thread = threading.Thread(target=lambda: answers.update(first=runs.cancel(agent, run)))
    thread.start()
    try:
        assert _until(lambda: agent in runs.state.cancelling)
        second = runs.cancel(agent, run)
        assert second.status == 409 and second.body == CANCELLING
    finally:
        thread.join(timeout=5)
    assert answers["first"].status == 504  # type: ignore[attr-defined]
    assert runs.board.get(agent, run).status == "running"  # type: ignore[union-attr]


def test_run_estado_reentrante_solta_e_retoma_a_profundidade() -> None:
    from workspace_agent.agent.run_state import StateLock

    state = StateLock()
    other = threading.Event()

    def grab() -> None:
        with state:
            other.set()

    with state:
        with state:
            with state.unlocked():
                thread = threading.Thread(target=grab)
                thread.start()
                assert other.wait(1.0)
                thread.join(timeout=1)
            assert state._depth() == 2
        assert state._depth() == 1
    assert state._depth() == 0


# -- Revisão: correções do code review -----------------------------------------------------------


def _queued(item: LocalRun, text: str = "depois") -> LocalRun:
    item.pending_followups.append(text)
    item.lines.append(RunLine("user", text=text, state="queued", extra={"followup": True}))
    return item


def test_run_create_grava_o_modo_lido_antes_da_abertura() -> None:
    """A troca de aba durante o `open` não muda o modo que a conversa nova grava."""
    runs, port = _runs()
    tab = _hold(runs, "agent-1", "repo", "pessoal", "um fio")
    tab.mode = "Plan"

    class _Switch(type(port)):  # type: ignore[misc]
        def open(self, request):  # type: ignore[no-untyped-def]
            tab.mode = "Agente"
            return super().open(request)

    runs.port = _Switch()
    outcome = runs.create("repo", "pedido novo")
    created = runs.board.get(json.loads(outcome.body)["agentId"], json.loads(outcome.body)["runId"])
    assert created is not None and created.mode == "Plan"
    assert runs.port.opened[0].mode == "plan"  # type: ignore[attr-defined]


def test_run_cancelar_confirma_sem_esperar_o_wait_do_sdk(stack, monkeypatch: pytest.MonkeyPatch) -> None:
    sdk, _port, runs = stack
    # O `wait()` pendurado não atrasa o `finish`: o estado já era conhecido quando o stream fechou.
    monkeypatch.setattr(sdk_run, "RESULT_WAIT", 5.0)
    monkeypatch.setattr(sdk_run, "CONFIRM_WAIT", 1.0)
    sdk.script(hold=True, wait="hang")
    agent, run = _create(runs)
    started = time.monotonic()
    outcome = runs.cancel(agent, run)
    assert outcome.status == 200 and json.loads(outcome.body) == {"status": "cancelled"}
    assert time.monotonic() - started < 0.9


def test_run_prazos_do_cancelar_em_ordem() -> None:
    assert sdk_run.CONFIRM_WAIT > sdk_run.RESULT_WAIT
    assert sdk_run.DEADLINES["cancel"] > sdk_run.CONFIRM_WAIT
    # «Parar» na extensão dá 30 s: porta + espera do pull em curso + pull final cabem nele.
    assert sdk_run.DEADLINES["cancel"] + conversations.PULL_WAIT + sdk_run.DEADLINES["pull"] < 30.0


def test_run_cancelar_run_que_acabou_na_janela_do_sdk(stack) -> None:
    """O SDK recusa o `CancelRun` de uma run que já terminou: conta como cancelada, sem 502."""
    sdk, _port, runs = stack
    sdk.script(hold=True, cancel_raises=fake_sdk.UnsupportedRunOperationError("acabou"))
    agent, run = _create(runs)
    outcome = runs.cancel(agent, run)
    assert outcome.status == 200 and json.loads(outcome.body) == {"status": "cancelled"}
    assert runs.board.active(agent) is None


def test_run_cancelar_run_que_terminou_na_janela_devolve_o_estado_real() -> None:
    runs, port = _runs()
    item = _queued(_hold(runs, "agent-1", "repo", "pessoal", "pedido", status="running"))

    def cancel(_agent: str, _run: str) -> None:
        # A run terminou sozinha: a porta já a esqueceu e o pull final traz o estado real.
        port.events = [RunLine("status", state="finished")]
        raise RunStartError("other")

    port.cancel = cancel  # type: ignore[method-assign]
    outcome = runs.cancel("agent-1", "run-1")
    assert outcome.status == 200 and json.loads(outcome.body) == {"status": "finished"}
    assert item.status == "finished" and runs.board.active("agent-1") is None
    assert item.pending_followups == [] and port.sent == []
    assert any(line.state == "queue_dropped" for line in item.lines)


def test_run_cancelar_nao_devolve_a_fila_a_item_que_ja_acabou() -> None:
    runs, port = _runs()
    item = _queued(_hold(runs, "agent-1", "repo", "pessoal", "pedido", status="running"))

    def cancel(_agent: str, _run: str) -> None:
        # Outra thread assentou e gravou o item enquanto o cancelar esperava o SDK.
        item.status = "finished"
        runs.board.release("agent-1", "run-1")
        raise RunStartError("timeout")

    port.cancel = cancel  # type: ignore[method-assign]
    outcome = runs.cancel("agent-1", "run-1")
    assert outcome.status == 200
    assert item.pending_followups == []
    assert any(line.state == "queue_dropped" for line in item.lines)


def test_run_fila_durante_o_cancelar_e_recusada() -> None:
    runs, port = _runs()
    item = _hold(runs, "agent-1", "repo", "pessoal", "pedido", status="running")
    answers: dict[str, object] = {}

    def cancel(_agent: str, _run: str) -> None:
        answers["queue"] = runs.send("agent-1", "tarde demais", delivery="queue")

    port.cancel = cancel  # type: ignore[method-assign]
    assert runs.cancel("agent-1", "run-1").status == 200
    queued = answers["queue"]
    assert queued.status == 409 and queued.body == CANCELLING  # type: ignore[attr-defined]
    assert item.pending_followups == []
    assert all(line.text != "tarde demais" for line in item.lines)
    assert port.sent == []


def test_run_pull_com_run_religada_nao_perde_as_linhas() -> None:
    runs, _port = _runs()
    item = _hold(runs, "agent-1", "repo", "pessoal", "pedido", status="running")

    class _Rebind(_Port):
        def pull(self, agent_id: str, run_id: str) -> list[RunLine]:
            # Um steer enfileirado religa a run a outro id no meio do pull.
            runs.board.rebind(agent_id, run_id, "run-9")
            return [RunLine("assistant", text="resposta do pull"), RunLine("status", state="finished")]

    runs.port = _Rebind()
    assert runs.conversations.take("agent-1", "run-1") is True
    assert item.run_id == "run-9"
    assert any(line.kind == "assistant" and line.text == "resposta do pull" for line in item.lines)
    # O estado final da run antiga não encerra a nova.
    assert item.status == "running" and runs.board.active("agent-1") is item
    assert ("agent-1", "run-1") not in runs.conversations.pulls


def test_run_flush_marca_o_agente_enquanto_continua() -> None:
    runs, _port = _runs()
    item = _queued(_hold(runs, "agent-1", "repo", "pessoal", "pedido"))
    seen: dict[str, bool] = {}

    class _Watch(_Port):
        def send(self, agent_id: str, prompt: str) -> str:
            seen["inflight"] = agent_id in runs.state.inflight
            return super().send(agent_id, prompt)

    runs.port = _Watch()
    runs.conversations.flush_followups(item)
    assert seen == {"inflight": True}
    assert "agent-1" not in runs.state.inflight
    assert runs.board.active("agent-1") is not None


def test_run_flush_nao_recria_conversa_removida() -> None:
    runs, port = _runs()
    gone = _queued(_hold(runs, "agent-1", "repo", "pessoal", "pedido"))
    runs.board.drop_agent("agent-1")
    runs.conversations.flush_followups(gone)
    assert port.sent == [] and not runs.board.knows("agent-1")

    again = _queued(_hold(runs, "agent-2", "repo", "pessoal", "outro"))

    class _Drop(_Port):
        def send(self, agent_id: str, prompt: str) -> str:
            runs.board.drop_agent(agent_id)  # a conta foi apagada durante a chamada
            return super().send(agent_id, prompt)

    runs.port = _Drop()
    runs.conversations.flush_followups(again)
    assert not runs.board.knows("agent-2")


def test_run_flush_com_run_ativa_devolve_a_fila_a_ela() -> None:
    runs, port = _runs()
    old = _queued(_hold(runs, "agent-1", "repo", "pessoal", "pedido"))
    current = runs.board.record("agent-1", "run-2", "running", "repo")
    runs.conversations.flush_followups(old)
    assert port.sent == []
    assert current.pending_followups == ["depois"] and old.pending_followups == []


def test_run_flush_com_envio_em_curso_deixa_a_fila_para_o_envio() -> None:
    runs, port = _runs()
    old = _queued(_hold(runs, "agent-1", "repo", "pessoal", "pedido"))
    runs.state.inflight.add("agent-1")
    runs.conversations.flush_followups(old)
    runs.state.inflight.discard("agent-1")
    assert port.sent == [] and old.pending_followups == ["depois"]
    # O envio do usuário adota a fila ao abrir a run.
    assert runs.send("agent-1", "pedido novo").status == 201
    adopted = runs.board.active("agent-1")
    assert adopted is not None and adopted.pending_followups == ["depois"] and old.pending_followups == []


def test_run_erro_de_leitura_nao_derruba_a_ponte_das_irmas(stack) -> None:
    sdk, port, runs = stack
    sdk.script(hold=True)
    first, _first_run = _create(runs, "conversa A")
    client = sdk.clients[WORKSPACE]
    # A run B falha no stream sem `ConnectError` (erro de leitura): a ponte e a run A seguem.
    sdk.script(hold=False, raises=fake_sdk.NetworkError("leitura"))
    second, second_run = _create(runs, "conversa B")
    item = _settle(runs, second, second_run)
    assert item.status == "error"
    assert sdk.launches == 1 and not client.closed and port.live(first)
    # Com `ConnectError` a conexão se perdeu: a ponte cai.
    sdk.script(raises=fake_sdk.dead_bridge())
    third, third_run = _create(runs, "conversa C")
    _settle(runs, third, third_run)
    assert _until(lambda: client.closed)


def test_run_descarta_so_a_ponte_que_falhou(stack) -> None:
    sdk, port, _runs = stack
    opened = port.open(_request())
    slot = ("ana", "/disco/a")
    old = port._lanes[slot]
    fresh: dict[str, object] = {"bridge": None, "client": object()}
    port._lanes[slot] = fresh  # outra chamada já relançou a ponte do slot
    asyncio.run_coroutine_threadsafe(port._drop_lane(slot, old), port._loop).result(2)  # type: ignore[arg-type]
    assert port._lanes[slot] is fresh and port.live(opened.agent_id)
    asyncio.run_coroutine_threadsafe(port._drop_lane(slot, fresh), port._loop).result(2)  # type: ignore[arg-type]
    assert slot not in port._lanes and not port.live(opened.agent_id)


def test_run_erro_nao_traz_trecho_do_pedido() -> None:
    runs, _port = _runs()
    _hold(runs, "agent-1", "repo", "pessoal", PROMPT)
    cleaned = runs.conversations._clean_error("agent-1", "falhou: módulo de pagamentos agora, tente depois")
    assert "módulo de pagamentos" not in cleaned
    assert "falhou" in cleaned and "tente depois" in cleaned
    # Curto demais para ser tirado: a palavra solta fica.
    assert runs.conversations._clean_error("agent-1", "módulo") == "módulo"
    # O pedido que o SDK recebeu é o expandido (skill): trechos dele saem também.
    runs.read_skill = lambda name: "corpo secreto da skill de pagamento" if name == "pagar" else None
    _hold(runs, "agent-2", "repo", "pessoal", "/pagar agora")
    assert "skill de pagamento" not in runs.conversations._clean_error("agent-2", "erro em: corpo secreto da skill de pagamento.")


@pytest.mark.parametrize(
    ("error", "expected"),
    [(fake_sdk.AuthenticationError("x"), MESSAGES["auth"]), (fake_sdk.AgentBusyError("x"), MESSAGES["busy"])],
)
def test_run_steer_recusado_por_chave_ou_ocupado_tem_mensagem_propria(stack, error: BaseException, expected: str) -> None:
    sdk, _port, runs = stack
    sdk.script(hold=True)
    agent, _run = _create(runs)
    sdk.fail("steer", error, arrived=False)
    outcome = runs.send(agent, "corrige isso", delivery="steer")
    assert outcome.status == 502 and outcome.body == expected


def test_run_follow_diz_o_motivo_da_porta() -> None:
    runs, port = _runs()
    _hold(runs, "agent-1", "repo", "pessoal", "pedido", status="running")

    def typed(_agent: str, _run: str) -> list[RunLine]:
        raise RunStartError("network")

    port.pull = typed  # type: ignore[method-assign]
    outcome = runs.follow("agent-1", "run-1")
    assert outcome.status == 502 and outcome.body == MESSAGES["network"]

    def untyped(_agent: str, _run: str) -> list[RunLine]:
        raise RuntimeError("SEGREDO")

    port.pull = untyped  # type: ignore[method-assign]
    other = runs.follow("agent-1", "run-1")
    assert other.status == 502 and other.body == MESSAGES["other"]


def test_celular_lista_de_modelos_nao_segura_o_lock_do_diario() -> None:
    from workspace_agent.space.http import PhoneRoutes

    entered = threading.Event()
    gate = threading.Event()

    def slow_models(_secret: str) -> list[object]:
        entered.set()
        gate.wait(5)
        return []

    runs, _port = _runs()
    routes = PhoneRoutes(runs, None, slow_models, None, lambda: KEY)
    thread = threading.Thread(target=lambda: routes.route("GET", "/modelos", b""))
    thread.start()
    try:
        assert entered.wait(2.0)
        assert routes._lock.acquire(timeout=0.5), "o diário ficou preso na lista de modelos"
        routes._lock.release()
        assert routes.route("GET", "/pastas", b"")[0] == 200
    finally:
        gate.set()
        thread.join(timeout=5)


def test_run_fechar_o_porto_cancela_as_leituras_pendentes(monkeypatch: pytest.MonkeyPatch) -> None:
    sdk = fake_sdk.install(monkeypatch)
    port = SdkPort()
    sdk.script(hold=True)
    opened = port.open(_request())
    task = port._reads[opened.run_id]
    port.close()
    assert task.done() and task.cancelled()
    assert port._reads == {}


def test_run_lock_de_pull_some_com_a_run() -> None:
    runs, port = _runs()
    _hold(runs, "agent-1", "repo", "pessoal", "pedido", status="running")
    runs.conversations.take("agent-1", "run-1")
    assert ("agent-1", "run-1") in runs.conversations.pulls
    # Cancelar sem linha final do SDK cai no fallback `cancelled`, que também solta o lock.
    assert runs.cancel("agent-1", "run-1").status == 200
    assert runs.conversations.pulls == {}

    _hold(runs, "agent-2", "repo", "pessoal", "outro", status="running")
    runs.conversations.take("agent-2", "run-1")
    port.accept_steer = "run-9"
    assert runs.send("agent-2", "dica", delivery="steer").status == 200
    # Religada a run, o lock da id antiga some.
    assert ("agent-2", "run-1") not in runs.conversations.pulls

    _hold(runs, "agent-3", "repo", "outra", "de outra conta", status="running")
    runs.conversations.take("agent-3", "run-1")
    runs.drop_account("outra")
    assert ("agent-3", "run-1") not in runs.conversations.pulls


# -- 7. Context Usage sem conversa ---------------------------------------------------------------


def test_chat_context_usage_chat_novo_sem_numero() -> None:
    """[chat-do-editor] Context Usage sem conversa / Chat novo: sem mensagem do usuário não há consumo."""
    runs, _port = _runs()
    assert runs.editor_document()["contextUsage"] is None
    # Uma aba nova (rascunho) também não marca a base fixa.
    document = runs.editor_act({"action": "new"})
    assert document["contextUsage"] is None


def test_chat_context_usage_primeira_mensagem_estima() -> None:
    """[chat-do-editor] Context Usage sem conversa / Primeira mensagem: com a mensagem volta a estimar."""
    runs, _port = _runs()
    _hold(runs, "agent-1", "repo", "pessoal", "um pedido")
    usage = runs.editor_document()["contextUsage"]
    assert usage is not None
    assert any(part["id"] == "conversation" for part in usage["parts"])


def test_chat_context_usage_restaurado_com_fio(tmp_path: Path) -> None:
    runs, _port = _runs()
    _hold(runs, "agent-1", "repo", "pessoal", "um pedido")
    write_conversations(tmp_path, runs, "pessoal", ())
    again, _other = _runs()
    again.restore(tmp_path / "conversations.json")
    again.editor_act({"action": "select", "id": "agent-1"})
    assert again.editor_document()["contextUsage"] is not None


@pytest.mark.parametrize("answer", ["aceito", "recusado", "erro"])
def test_run_que_acaba_durante_o_direcionar_solta_a_fila(answer: str) -> None:
    entered, release = threading.Event(), threading.Event()

    class _Late(_Port):
        def steer(self, agent_id: str, run_id: str, text: str) -> bool | str:
            entered.set()
            release.wait(5)
            if answer == "erro":
                raise RuntimeError("caiu")
            return answer == "aceito"

    port = _Late()
    runs = Runs(
        space_scope(Folder("repo", WORKSPACE), account="ana"),
        KeyGate(KeyRecord("Ana", None)),
        lambda: KEY,
        lambda _path: True,
        port,
        lambda: "auto",
    )
    agent, _run = _create(runs)
    assert runs.send(agent, "da fila", delivery="queue").status == 200
    outcomes: list[int] = []
    steering = threading.Thread(target=lambda: outcomes.append(runs.send(agent, "direciona").status))
    steering.start()
    assert entered.wait(2)
    port.events = [RunLine("status", state="finished")]
    runs.settle()
    port.events = []
    assert port.sent == []
    release.set()
    steering.join(5)
    # O resultado do direcionar segue o dele, e o pedido que esperava sai uma vez só.
    assert outcomes == [{"aceito": 200, "recusado": 422, "erro": 502}[answer]]
    assert port.sent == [(agent, "da fila")]
    assert runs.board.any_running()
    assert [line.state for line in runs.board.thread(agent) if line.text == "da fila"] == [""]
