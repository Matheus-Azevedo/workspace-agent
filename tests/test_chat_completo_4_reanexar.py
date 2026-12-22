"""Change `chat-completo`, Fase 4-C (tasks 4.1 a 4.5): reanexar a run depois de reiniciar o app.

Sem rede e sem SDK de verdade. A porta de verdade (`SdkPort`) roda sobre o SDK falso (`fake_sdk`); a «vida 1» é o app que
caiu (grava o fio e o offset e fecha a porta) e a «vida 2» é o app que subiu de novo sobre o mesmo `FakeSdk`. Os testes só
da lógica de `Runs` usam a porta em Python puro com `ReattachMixin` (`fake_ports`), que o produto reconhece pela presença
do método. O offset é opaco: nenhum teste o lê como número.
"""

from __future__ import annotations

import asyncio
import json
import logging
import sys
import threading
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace

import fake_sdk
import pytest
from fake_ports import ReattachMixin, port_with

from conftest import saved_records, space_scope
from test_chat import _hold, _runs
from test_chat_confiavel import KEY, PROMPT, WORKSPACE, _create, _settle, _until
from test_run import _Port
from workspace_agent import runs as runs_module
from workspace_agent import sdk_run
from workspace_agent.chat import thread_view
from workspace_agent.claude_run import ClaudePort
from workspace_agent.copy_store import write_conversations
from workspace_agent.domain import AgentGone, Folder, KeyGate, KeyRecord, RunLine
from workspace_agent.runs import (
    ORPHAN_NOTE,
    REATTACH_BACKOFF,
    REATTACH_FAILED,
    REATTACHING,
    Runs,
)
from workspace_agent.sdk_run import RunStartError, SdkPort


def _tool(number: int) -> SimpleNamespace:
    """Uma chamada de ferramenta do SDK: cada uma vira uma linha `tool` própria (o `call_id` as distingue)."""
    return SimpleNamespace(
        type="tool_call",
        name="read",
        status="completed",
        args={"path": f"arq{number}.py"},
        result=None,
        call_id=f"c{number}",
    )


def _answer(text: str) -> SimpleNamespace:
    return SimpleNamespace(type="assistant", message=SimpleNamespace(content=[SimpleNamespace(type="text", text=text)]))


def _tools(item) -> list[str]:
    return [line.text for line in item.lines if line.kind == "tool"]


def _statuses(item) -> list[RunLine]:
    return [line for line in item.lines if line.kind == "status"]


def _calls(sdk: fake_sdk.FakeSdk, name: str) -> list[tuple[str, str, str]]:
    return [call for client in sdk.clients.values() for call in client.calls if call[0] == name]


class World:
    """Duas vidas do app sobre o mesmo `FakeSdk`: a que cai e a que sobe de novo."""

    def __init__(self, sdk: fake_sdk.FakeSdk, root: Path) -> None:
        self.sdk = sdk
        self.root = root
        self.ports: list[SdkPort] = []

    def boot(self) -> tuple[SdkPort, Runs]:
        port = SdkPort()
        self.ports.append(port)
        runs = Runs(
            space_scope(Folder("repo", WORKSPACE), account="ana"),
            KeyGate(KeyRecord("Ana", None)),
            lambda: KEY,
            lambda _path: True,
            port,
            lambda: "auto",
        )
        # O recuo entre tentativas não faz o teste dormir.
        runs.pause = lambda _seconds: None
        return port, runs

    def first_life(self, count: int = 2) -> tuple[str, str]:
        """Abre uma run que segue em curso, lê `count` eventos, grava o fio e o offset e fecha a porta (o app caiu)."""
        self.sdk.script(messages=[_tool(number) for number in range(1, count + 1)], hold=True)
        port, runs = self.boot()
        agent, run = _create(runs)
        item = runs.board.get(agent, run)
        assert item is not None
        assert _until(lambda: (runs._take(agent, run), len(_tools(item)) == count)[1])
        write_conversations(self.root, runs, "ana", (KEY,))
        port.close()
        self.sdk.default_script.clear()
        return agent, run

    def away(self, run_id: str, *numbers: int) -> None:
        """A run produziu estes eventos enquanto o app estava fora."""
        run = self.sdk.find_run(run_id)
        assert run is not None
        for number in numbers:
            run._append(fake_sdk.msg(_tool(number)))

    def second_life(self) -> tuple[SdkPort, Runs]:
        port, runs = self.boot()
        runs.restore(self.root / "conversations.json")
        return port, runs

    def saved_offset(self) -> str:
        offset = saved_records(self.root)[0]["offset"]
        assert isinstance(offset, str)
        return offset


@pytest.fixture
def world(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Iterator[World]:
    sdk = fake_sdk.install(monkeypatch)
    built = World(sdk, tmp_path)
    try:
        yield built
    finally:
        for port in built.ports:
            port.close()


@pytest.fixture
def stack(world: World) -> tuple[fake_sdk.FakeSdk, SdkPort, Runs]:
    port, runs = world.boot()
    return world.sdk, port, runs


def _write_record(
    root: Path,
    agent: str = "agent-1",
    run: str = "run-1",
    offset: str | None = "seg-0003",
    *,
    status: str = "running",
    account: str = "ana",
    cwd: str = WORKSPACE,
    tools: tuple[int, ...] = (),
) -> None:
    """Um `conversations.json` à mão (fio inline, o formato antigo que `restore` ainda lê)."""
    thread: list[dict[str, object]] = [{"kind": "user", "text": PROMPT, "name": "", "state": ""}]
    for number in tools:
        thread.append(
            {"kind": "tool", "text": f"arq{number}.py", "name": "read", "state": "completed", "extra": {"call": f"c{number}"}}
        )
    record: dict[str, object] = {
        "agentId": agent,
        "runId": run,
        "folder": "repo",
        "account": account,
        "title": "pedido",
        "status": status,
        "cwd": cwd,
        "dirs": [],
        "mode": "Agente",
        "model": "auto",
        "thread": thread,
    }
    if offset is not None:
        record["offset"] = offset
    (root / "conversations.json").write_text(json.dumps({"conversations": [record]}), encoding="utf-8")


def _plain_restored(root: Path, offset: str | None = "seg-0003", **kwargs: object):
    """`Runs` sobre a porta em Python puro COM `reattach` e o arquivo de uma run `running` restaurado."""
    runs, _plain = _runs()
    port = port_with(_Port, ReattachMixin)()
    runs.port = port
    pauses: list[float] = []
    runs.pause = pauses.append
    _write_record(root, "agent-1", "run-1", offset, account="pessoal", cwd="/tmp/repo", **kwargs)  # type: ignore[arg-type]
    runs.restore(root / "conversations.json")
    return runs, port, pauses


# -- 4.1 e 4.2: o offset ---------------------------------------------------------------------------


def test_leitura_ao_vivo_usa_events_uma_vez(stack) -> None:
    sdk, _port, runs = stack
    sdk.script(messages=[_tool(1), _tool(2)], hold=True)
    agent, run = _create(runs)
    root = sdk.find_run(run)
    assert root is not None
    for _ in range(4):
        runs._take(agent, run)
    assert _until(lambda: root.events_calls == 1)
    assert root.events_calls == 1 and root.messages_calls == 0
    assert root.peak_streams == 1


def test_events_mantem_on_delta_sem_duplicar_texto(stack) -> None:
    sdk, _port, runs = stack
    sdk.script(
        events=[
            fake_sdk.update(fake_sdk.text_delta("Olá ")),
            fake_sdk.update(fake_sdk.text_delta("mundo")),
            fake_sdk.msg(_answer("Olá mundo")),
        ]
    )
    agent, run = _create(runs)
    item = _settle(runs, agent, run)
    assert [line.text for line in item.lines if line.kind == "assistant"] == ["Olá mundo"]
    assert item.status == "finished"


def test_offset_gravado_com_o_run_id(stack, tmp_path: Path) -> None:
    sdk, _port, runs = stack
    sdk.script(messages=[_tool(1), _tool(2), _tool(3)], hold=True)
    agent, run = _create(runs)
    item = runs.board.get(agent, run)
    assert item is not None
    assert _until(lambda: (runs._take(agent, run), len(_tools(item)) == 3)[1])
    root = sdk.find_run(run)
    assert root is not None and item.status == "running"
    # O offset é o do último evento lido (o terceiro), como o SDK o deu: string opaca, igual byte a byte.
    assert item.offset == root.offsets[2]
    write_conversations(tmp_path, runs, "ana", (KEY,))
    [record] = saved_records(tmp_path)
    assert record["runId"] == run and record["status"] == "running"
    assert record["offset"] == root.offsets[2]
    with pytest.raises(ValueError):
        int(record["offset"])  # type: ignore[arg-type]
    # O offset mora no índice, não no arquivo do fio.
    assert root.offsets[2] not in (tmp_path / "conversations" / f"{agent}.json").read_text(encoding="utf-8")


def test_offset_nao_vai_ao_celular_nem_ao_log(stack, tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    sdk, _port, runs = stack
    sdk.script(messages=[_tool(1), _tool(2)], hold=True)
    caplog.set_level(logging.DEBUG)
    agent, run = _create(runs)
    item = runs.board.get(agent, run)
    assert item is not None
    assert _until(lambda: (runs._take(agent, run), len(_tools(item)) == 2)[1])
    assert item.offset is not None
    write_conversations(tmp_path, runs, "ana", (KEY,))
    listed = runs.list_conversations()
    assert set(json.loads(listed.body)["conversations"][0]) == {"agentId", "runId", "folder", "status"}
    runs.editor_act({"action": "open", "id": agent})
    seen = "\n".join(
        [
            listed.body,
            runs.follow(agent, run).body,
            json.dumps(runs.editor_document(), default=str),
            caplog.text,
        ]
    )
    assert item.offset not in seen and "ofs-" not in seen


def test_offset_e_apagado_na_run_terminal(stack, tmp_path: Path) -> None:
    _sdk, _port, runs = stack
    agent, run = _create(runs)
    item = _settle(runs, agent, run)
    assert item.status == "finished" and item.offset is None
    write_conversations(tmp_path, runs, "ana", (KEY,))
    [record] = saved_records(tmp_path)
    assert record["status"] == "finished" and "offset" not in record


def test_offset_nunca_e_interpretado(tmp_path: Path) -> None:
    port = SdkPort()
    # Parece número, e é só texto: ninguém o converte, compara nem corta.
    for text in ("0007", "seg-0003", " a:b/c ", "00"):
        port._remember("run-x", SimpleNamespace(offset=text))
        assert port._offsets["run-x"] == text
    port._remember("run-x", SimpleNamespace(offset=None))
    port._remember("run-x", SimpleNamespace(offset=""))
    port._remember("run-x", SimpleNamespace(offset=12))
    assert port._offsets["run-x"] == "00"
    # Duas runs com o mesmo offset não se misturam.
    port._remember("run-y", SimpleNamespace(offset="00"))
    assert port._offsets == {"run-x": "00", "run-y": "00"}

    runs, _plain = _runs()
    item = _hold(runs, "agent-1", "repo", "pessoal", "oi", status="running")
    item.offset = "0007"
    write_conversations(tmp_path, runs, "pessoal", ())
    [record] = saved_records(tmp_path)
    assert record["offset"] == "0007"


def test_offset_round_trip_chega_ao_observe_sem_mudar(world: World) -> None:
    agent, run = world.first_life()
    saved = world.saved_offset()
    world.away(run, 3)
    world.sdk.restart_process()
    _port, runs = world.second_life()
    runs.reattach()
    _settle(runs, agent, run)
    root = world.sdk.find_run(run)
    assert root is not None and root.observe_calls == [saved] and world.sdk.observed == [(run, saved)]


class _SlowRun:
    """Uma run de mão: o segundo evento só sai quando o teste solta o portão (o `pull` cai entre os dois)."""

    id = "run-s"
    status = "running"

    def __init__(self) -> None:
        self.first = asyncio.Event()
        self.second = asyncio.Event()

    async def events(self):
        yield SimpleNamespace(kind="sdk_message", sdk_message=_tool(1), offset="seg-0001")
        await self.first.wait()
        yield SimpleNamespace(kind="sdk_message", sdk_message=_tool(2), offset="seg-0002")
        await self.second.wait()


def test_offset_pulado_nunca_passa_das_linhas_entregues() -> None:
    port = SdkPort()
    try:
        port._ensure_loop()

        async def arm() -> _SlowRun:
            run = _SlowRun()
            port._runs["run-s"] = run
            port._arm("run-s")
            return run

        run = port._call(arm())
        assert _until(lambda: len(port._inbox.get("run-s", [])) == 1)
        lines = port.pull("agent", "run-s")
        # As linhas do primeiro evento saíram junto do offset dele, e só dele.
        assert [line.text for line in lines] == ["arq1.py"] and port.offset_of("run-s") == "seg-0001"
        port._loop.call_soon_threadsafe(run.first.set)  # type: ignore[union-attr]
        assert _until(lambda: len(port._inbox.get("run-s", [])) == 1 and port._offsets.get("run-s") == "seg-0002")
        # O offset lido pelo `_read` já andou, o entregue não: só anda com o `pull`.
        assert port.offset_of("run-s") == "seg-0001"
        assert [line.text for line in port.pull("agent", "run-s")] == ["arq2.py"]
        assert port.offset_of("run-s") == "seg-0002"
    finally:
        port.close()


class _MessagesOnly:
    """Bridge antiga: só `messages()`, sem `events()`."""

    id = "run-m"
    status = "finished"

    async def messages(self):
        yield _tool(1)


def test_sem_events_cai_em_messages_e_nao_grava_offset() -> None:
    port = SdkPort()
    try:
        port._ensure_loop()

        async def arm() -> None:
            port._runs["run-m"] = _MessagesOnly()
            port._arm("run-m")

        port._call(arm())
        assert _until(lambda: port._done["run-m"].is_set())
        lines = port.pull("agent", "run-m")
        assert [line.kind for line in lines] == ["tool", "status"] and port.offset_of("run-m") is None
        assert port._offsets == {} and port._pulled == {}
    finally:
        port.close()


def test_steer_enfileirado_zera_o_offset(tmp_path: Path) -> None:
    runs, port = _runs()
    item = _hold(runs, "agent-1", "repo", "pessoal", "pedido", status="running")
    item.offset = "seg-0005"
    port.accept_steer = "run-9"
    assert runs.send("agent-1", "outro texto").status == 200
    rebound = runs.board.get("agent-1", "run-9")
    assert rebound is item and item.offset is None
    write_conversations(tmp_path, runs, "pessoal", ())
    [record] = saved_records(tmp_path)
    assert record["status"] == "running" and "offset" not in record


def test_porta_limpa_as_tabelas_novas_ao_terminar(world: World) -> None:
    agent, run = world.first_life()
    world.sdk.restart_process()
    port, runs = world.second_life()
    runs.reattach()
    _settle(runs, agent, run)
    tables = (port._inbox, port._runs, port._streamed, port._done, port._offsets, port._pulled, port._replay, port._attach_locks)
    assert _until(lambda: all(run not in table for table in tables) and run not in port._readers)


# -- 4.2 e 4.3: restore só marca ------------------------------------------------------------------


def test_restore_marca_a_reanexar_sem_chamar_o_sdk(world: World) -> None:
    agent, run = world.first_life()
    saved = world.saved_offset()
    launches = world.sdk.launches
    _port, runs = world.second_life()
    item = runs.board.get(agent, run)
    assert item is not None and item.status == "running" and item.reattach and item.offset == saved
    assert runs.board.active(agent) is item and runs.board.any_running()
    # Nada foi ao SDK: nem ponte, nem `get_run`, nem `observe`.
    assert world.sdk.launches == launches and _calls(world.sdk, "get_run") == [] and world.sdk.observed == []
    listed = runs.list_conversations().body
    assert json.loads(listed)["conversations"][0]["status"] == "running" and saved not in listed


def test_registro_sem_offset_nao_reanexa(world: World) -> None:
    _write_record(world.root, offset=None)
    port, runs = world.boot()
    runs.restore(world.root / "conversations.json")
    runs.reattach()
    item = runs.board.get("agent-1", "run-1")
    assert item is not None and item.status == "finished" and not item.reattach
    assert not runs.board.any_running() and world.sdk.launches == 0
    assert _calls(world.sdk, "get_run") == [] and world.sdk.observed == []


def test_registro_com_offset_vazio_ou_nao_texto_nao_reanexa(world: World) -> None:
    for bad in ("", 7):
        _write_record(world.root, offset=bad)  # type: ignore[arg-type]
        _port, runs = world.boot()
        runs.restore(world.root / "conversations.json")
        item = runs.board.get("agent-1", "run-1")
        assert item is not None and item.status == "finished" and not item.reattach


def test_claude_restore_nao_reanexa(tmp_path: Path) -> None:
    assert getattr(ClaudePort, "reattach", None) is None
    runs, port = _runs()
    _write_record(tmp_path, "agent-1", "run-1", "seg-0003", account="pessoal", cwd="/tmp/repo")
    runs.restore(tmp_path / "conversations.json")
    runs.reattach()
    item = runs.board.get("agent-1", "run-1")
    assert item is not None and item.status == "finished" and not item.reattach
    assert not runs.board.any_running() and port.opened == []


def test_reanexar_take_e_cancelar_esperam_a_porta(tmp_path: Path) -> None:
    pulls: list[str] = []

    class _Counting(ReattachMixin, _Port):
        def pull(self, agent_id: str, run_id: str) -> list[RunLine]:
            pulls.append(run_id)
            return super().pull(agent_id, run_id)

    runs, _plain = _runs()
    runs.port = _Counting()
    _write_record(tmp_path, "agent-1", "run-1", "seg-0003", account="pessoal", cwd="/tmp/repo")
    runs.restore(tmp_path / "conversations.json")
    started = time.monotonic()
    assert runs._take("agent-1", "run-1") is True and runs._take("agent-1", "run-1", patient=True) is True
    assert time.monotonic() - started < 0.5 and pulls == []
    assert runs.follow("agent-1", "run-1").status == 200
    cancelled = runs.cancel("agent-1", "run-1")
    assert cancelled.status == 409 and cancelled.body == REATTACHING
    assert pulls == [] and runs.port.cancelled == []  # type: ignore[attr-defined]


def test_reanexar_monta_o_pedido_com_run_offset_e_raizes(tmp_path: Path) -> None:
    runs, port, _pauses = _plain_restored(tmp_path)
    runs.reattach()
    [request] = port.reattached
    assert (request.run_id, request.offset, request.agent_id) == ("run-1", "seg-0003", "agent-1")  # type: ignore[attr-defined]
    assert (request.cwd, request.account, request.api_key) == ("/tmp/repo", "pessoal", "chave-de-teste-abcdef")  # type: ignore[attr-defined]
    item = runs.board.get("agent-1", "run-1")
    # Religou: a leitura segue pelo caminho normal (a run ainda está em curso na porta de mão).
    assert item is not None and not item.reattach and item.status == "running"
    runs.reattach()  # nada a religar: não chama a porta de novo
    assert len(port.reattached) == 1


# -- 4.3 e 4.4: o estado real ---------------------------------------------------------------------


@pytest.mark.parametrize("status", ["finished", "error", "cancelled"])
def test_reanexar_run_terminal_reproduz_o_que_faltou(world: World, status: str) -> None:
    agent, run = world.first_life()
    saved = world.saved_offset()
    world.away(run, 3, 4)
    result = (
        fake_sdk.RunResult("error", "falhou feio", "E7", "req-1") if status == "error" else fake_sdk.RunResult(status)
    )
    world.sdk.finish_run(run, status, result)
    world.sdk.restart_process()
    port, runs = world.second_life()
    runs.reattach()
    item = _settle(runs, agent, run)
    # Só o sufixo: as ferramentas 1 e 2 já estavam no fio e não voltam; 3 e 4 entram uma vez.
    assert _tools(item) == ["arq1.py", "arq2.py", "arq3.py", "arq4.py"]
    root = world.sdk.find_run(run)
    assert root is not None and root.observe_calls == [saved]
    assert world.sdk.get_run_options == [{"runtime": "local", "cwd": WORKSPACE}] * 2  # o do começo e o do fim
    # O estado é o real: nunca um `finished` presumido.
    assert item.status == status and runs.board.active(agent) is None
    last = _statuses(item)[-1]
    assert last.state == status
    if status == "error":
        assert last.text == "falhou feio" and last.extra["code"] == "E7" and last.extra["request_id"] == "req-1"
        assert runs.editor_act({"action": "open", "id": agent})["runError"]["code"] == "E7"  # type: ignore[index]
    else:
        assert last.text == ""
    assert _until(lambda: run not in port._runs and run not in port._replay)


def test_reanexar_run_viva_segue_o_stream(world: World) -> None:
    """O dono ainda existe: `get_run` diz `running`, o `observe` entrega os eventos novos e fecha."""
    sdk = world.sdk
    sdk.script(messages=[_tool(1), _tool(2), _tool(3), _tool(4)])

    async def make() -> tuple[str, str]:
        module = sys.modules["cursor_sdk"]
        bridge = await module.AsyncClient.launch_bridge(WORKSPACE)
        client = await bridge.__aenter__()
        agent = await client.agents.create(module.AgentOptions())
        run = await agent.send(PROMPT, module.SendOptions())
        return agent.agent_id, run.id

    agent, run = asyncio.run(make())
    root = sdk.find_run(run)
    assert root is not None and root.status == "running"
    _write_record(world.root, agent, run, sdk.offset_of(root, 1), tools=(1, 2))
    sdk.default_script.clear()
    _port, runs = world.second_life()
    runs.reattach()
    item = _settle(runs, agent, run)
    assert _tools(item) == ["arq1.py", "arq2.py", "arq3.py", "arq4.py"]
    assert item.status == "finished" and root.observe_calls == [root.offsets[1]]
    assert root.peak_streams == 1 and root.active_streams == 0


def test_reanexar_sem_dono_e_sem_resume_fecha_como_erro_nunca_finished(world: World) -> None:
    """A bridge deixa a run `running` sem dono e o stream fecha sem `result`: erro, nunca `finished`."""
    agent, run = world.first_life()
    world.sdk.orphan_status = "running"
    world.sdk.restart_process()
    _port, runs = world.second_life()
    runs.reattach()
    item = _settle(runs, agent, run)
    assert item.status == "error" and _statuses(item)[-1].text == REATTACH_FAILED
    assert not any(line.state == "finished" for line in _statuses(item))
    assert runs.editor_act({"action": "open", "id": agent})["runError"]["message"] == REATTACH_FAILED  # type: ignore[index]


# -- 4.4: a run órfã ------------------------------------------------------------------------------


@pytest.mark.parametrize("reconcile_on_resume", [True, False])
def test_run_sem_dono_vira_cancelada_com_nota(world: World, reconcile_on_resume: bool) -> None:
    """`True`: a bridge só fecha a órfã no `resume`. `False`: ela já veio fechada (o `resume` é pulado)."""
    agent, run = world.first_life()
    world.sdk.reconcile_on_resume = reconcile_on_resume
    world.sdk.restart_process()
    _port, runs = world.second_life()
    runs.reattach()
    item = _settle(runs, agent, run)
    assert item.status == "cancelled" and runs.board.active(agent) is None
    note = _statuses(item)[-1]
    assert note.state == "cancelled" and note.text == ORPHAN_NOTE and note.extra["code"] == "orphaned_process"
    order = [call[0] for client in world.sdk.clients.values() for call in client.calls]
    assert ("resume" in order) is reconcile_on_resume
    if reconcile_on_resume:
        assert order.index("resume") > order.index("get_run")
    document = runs.editor_act({"action": "open", "id": agent})
    assert f'<p class="steer-mark">{ORPHAN_NOTE}</p>' in document["threadHtml"]  # type: ignore[operator]
    assert document["runError"] is None and document["working"] is False
    assert ORPHAN_NOTE in runs.follow(agent, run).body
    assert runs.board.any_running() is False


def test_run_sem_dono_aceita_outro_prompt_como_run_nova(world: World) -> None:
    agent, run = world.first_life()
    world.sdk.restart_process()
    _port, runs = world.second_life()
    runs.reattach()
    _settle(runs, agent, run)
    world.sdk.default_script.clear()
    outcome = runs.send(agent, "outro")
    assert outcome.status == 201, outcome.body
    assert json.loads(outcome.body)["runId"] != run


def test_run_expirada_vira_cancelada_sem_nota_de_orfa(world: World) -> None:
    agent, run = world.first_life()
    world.sdk.orphan_status = "expired"
    world.sdk.restart_process()
    _port, runs = world.second_life()
    runs.reattach()
    item = _settle(runs, agent, run)
    assert item.status == "cancelled" and _statuses(item)[-1].text == ""
    assert ORPHAN_NOTE not in runs.editor_act({"action": "open", "id": agent})["threadHtml"]  # type: ignore[operator]


def test_thread_view_desenha_cancelled_so_com_texto() -> None:
    user = RunLine("user", text="oi")
    com = thread_view([user, RunLine("status", text="uma nota", state="cancelled")], "cancelled")["html"]
    sem = thread_view([user, RunLine("status", state="cancelled")], "cancelled")["html"]
    assert '<p class="steer-mark">uma nota</p>' in com and "steer-mark" not in sem
    erro = thread_view([user, RunLine("status", text="falhou", state="error")], "error")["html"]
    assert "steer-mark" not in erro and "falhou" not in erro  # o erro segue acima do compositor, fora do fio


# -- 4.4: falhas ----------------------------------------------------------------------------------


def test_reanexar_falha_de_rede_repete_e_depois_erro(world: World) -> None:
    agent, run = world.first_life()
    world.sdk.restart_process()
    world.sdk.fail("get_run", fake_sdk.NetworkError("sem rede"), times=3)
    settled: list[str] = []
    _port, runs = world.second_life()
    runs.on_settled = settled.append
    runs.reattach()
    item = runs.board.get(agent, run)
    assert item is not None and len(_calls(world.sdk, "get_run")) == 3
    assert item.status == "error" and item.reattach_failures == 3 and not item.reattach
    assert _statuses(item)[-1].text == REATTACH_FAILED and _statuses(item)[-1].extra["code"] == "reattach"
    assert not any(line.state == "finished" for line in _statuses(item))
    assert runs.board.active(agent) is None and not runs.board.any_running() and settled == [agent]
    assert runs.editor_act({"action": "open", "id": agent})["runError"]["message"] == REATTACH_FAILED  # type: ignore[index]
    assert world.sdk.observed == []


def test_reanexar_rede_volta_na_terceira_tentativa(world: World) -> None:
    agent, run = world.first_life()
    world.sdk.restart_process()
    world.sdk.fail("get_run", fake_sdk.NetworkError("sem rede"), times=2)
    _port, runs = world.second_life()
    runs.reattach()
    item = _settle(runs, agent, run)
    assert item.reattach_failures == 2 and item.status == "cancelled"  # órfã: o estado real, não erro


@pytest.mark.parametrize("operation", ["get_run", "resume"])
def test_reanexar_agente_inexistente_vira_erro(world: World, operation: str) -> None:
    agent, run = world.first_life()
    world.sdk.reconcile_on_resume = True  # a run segue `running` até o `resume`: ele é chamado
    world.sdk.restart_process()
    world.sdk.fail(operation, fake_sdk.AgentNotFoundError("sumiu"))
    _port, runs = world.second_life()
    runs.reattach()
    item = runs.board.get(agent, run)
    assert item is not None and item.status == "error" and item.reattach_failures == 0
    assert _statuses(item)[-1].text == REATTACH_FAILED
    assert not any(line.state == "finished" for line in _statuses(item))
    assert world.sdk.observed == []


@pytest.mark.parametrize(
    ("errors", "calls", "status", "failures", "paused"),
    [
        ([RunStartError("network"), RunStartError("timeout"), RunStartError("network")], 3, "error", 3, list(REATTACH_BACKOFF)),
        ([RunStartError("network"), None], 2, "running", 1, [REATTACH_BACKOFF[0]]),
        ([RunStartError("auth")], 1, "error", 0, []),
        ([RunStartError("other")], 1, "error", 0, []),
        ([AgentGone()], 1, "error", 0, []),
    ],
)
def test_reanexar_tentativas_e_recuo(tmp_path: Path, errors, calls: int, status: str, failures: int, paused: list[float]) -> None:
    runs, port, pauses = _plain_restored(tmp_path)
    port.reattach_errors = list(errors)
    runs.reattach()
    item = runs.board.get("agent-1", "run-1")
    assert item is not None and len(port.reattached) == calls
    assert item.status == status and item.reattach_failures == failures and pauses == paused
    if status == "error":
        assert _statuses(item)[-1].text == REATTACH_FAILED and not item.reattach and not runs.board.any_running()
    else:
        assert not item.reattach and runs.board.active("agent-1") is item


# -- 4.3: o replay ---------------------------------------------------------------------------------


def test_replay_aplica_deltas_via_on_delta_proprio(world: World) -> None:
    agent, run = world.first_life()
    root = world.sdk.find_run(run)
    assert root is not None
    root._append(fake_sdk.update(fake_sdk.text_delta("Olá ")))
    root._append(fake_sdk.update(fake_sdk.text_delta("mundo")))
    root._append(fake_sdk.msg(_answer("Olá mundo")))
    world.sdk.finish_run(run, "finished")
    world.sdk.restart_process()
    _port, runs = world.second_life()
    runs.reattach()
    item = _settle(runs, agent, run)
    # O `observe` não chama o `on_delta`: o porto chama o dele, e a mensagem completa não repete o texto.
    assert [line.text for line in item.lines if line.kind == "assistant"] == ["Olá mundo"]
    assert item.status == "finished"


def test_replay_de_run_terminal_pendurado_tem_teto(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    agent, run = world.first_life()
    world.sdk.restart_process()  # a run já veio fechada (`cancelled`, órfã)
    world.sdk.hang("observe")
    monkeypatch.setattr(sdk_run, "REPLAY_WAIT", 0.2)
    _port, runs = world.second_life()
    runs.reattach()
    item = _settle(runs, agent, run)
    assert world.sdk.hung_event("observe").is_set()
    # O `observe` não fechou, e o estado veio do snapshot.
    assert item.status == "cancelled" and _statuses(item)[-1].text == ORPHAN_NOTE


def test_offset_desconhecido_vira_erro_com_frase_fixa(world: World) -> None:
    agent, run = world.first_life()
    world.sdk.restart_process()
    saved = world.saved_offset()
    index = json.loads((world.root / "conversations.json").read_text(encoding="utf-8"))
    index["conversations"][0]["offset"] = "ofs-que-o-sdk-nao-tem"
    (world.root / "conversations.json").write_text(json.dumps(index), encoding="utf-8")
    assert saved != "ofs-que-o-sdk-nao-tem"
    _port, runs = world.second_life()
    runs.reattach()
    item = _settle(runs, agent, run)
    [error] = [line for line in item.lines if line.kind == "status" and line.state == "error"]
    assert item.status == "error" and error.text == runs_module.RUN_FAILED


# -- 4.5: concorrência do lock de pull por run -----------------------------------------------------


@contextmanager
def _hung_reattach(world: World, runs: Runs, monkeypatch: pytest.MonkeyPatch) -> Iterator[threading.Thread]:
    """A thread A entra no `get_run` pendurado e segura o lock de pull; ao sair, a chamada vence o prazo e repete sem pendurar."""
    monkeypatch.setitem(sdk_run.DEADLINES, "attach", 1.0)
    monkeypatch.setattr(runs_module, "PULL_WAIT", 0.3)
    world.sdk.hang("get_run")
    first = threading.Thread(target=runs.reattach, name="reanexar-A")
    first.start()
    try:
        assert world.sdk.hung_event("get_run").wait(5)
        yield first
    finally:
        world.sdk.unhang("get_run")
        first.join(timeout=15)
        assert not first.is_alive()


def test_reanexar_e_leitura_disputam_o_lock_de_pull(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    agent, run = world.first_life()
    saved = world.saved_offset()
    world.sdk.restart_process()
    port, runs = world.second_life()
    with _hung_reattach(world, runs, monkeypatch):
        second = threading.Thread(target=runs.reattach, name="reanexar-B")
        second.start()
        started = time.monotonic()
        assert runs._take(agent, run, patient=True) is True  # C
        assert time.monotonic() - started < 0.5
        second.join(timeout=5)
        assert not second.is_alive()
        # Enquanto A segura o lock, B e C não chegam ao SDK nem à porta.
        assert [call for call in sum((c.calls for c in world.sdk.clients.values()), []) if call[0] in {"get_run", "resume", "observe"}] == []
        assert world.sdk.observed == [] and port._runs == {} and port._readers == set()
    item = _settle(runs, agent, run)
    root = world.sdk.find_run(run)
    assert root is not None and root.observe_calls == [saved]
    # O `get_run` do começo e o do fim: uma só religação, mesmo com três threads.
    assert len(_calls(world.sdk, "get_run")) == 2
    assert item.status == "cancelled" and root.peak_streams == 1 and root.active_streams == 0


def test_reanexar_take_nao_bloqueado_nem_502(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    agent, run = world.first_life()
    world.sdk.restart_process()
    _port, runs = world.second_life()
    with _hung_reattach(world, runs, monkeypatch):
        started = time.monotonic()
        assert runs._take(agent, run) is True
        assert time.monotonic() - started < 0.5
        followed = runs.follow(agent, run)
        assert followed.status == 200 and time.monotonic() - started < 0.8


def test_reanexar_nao_segura_o_estado(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    agent, run = world.first_life()
    world.sdk.restart_process()
    _port, runs = world.second_life()
    other = _hold(runs, "agent-9", "repo", "ana", "outra conversa")
    with _hung_reattach(world, runs, monkeypatch):
        started = time.monotonic()
        runs.editor_document()
        assert runs.cancel("agent-9", other.run_id).status == 409
        assert runs.list_conversations().status == 200
        # O prazo da chamada pendurada é 1 s: se algo esperasse por ela, passaria disso.
        assert time.monotonic() - started < 0.8


def test_porta_reattach_idempotente_um_leitor(world: World) -> None:
    agent, run = world.first_life()
    saved = world.saved_offset()
    world.sdk.restart_process()
    port, _runs = world.boot()
    request = runs_module.RunRequest(KEY, WORKSPACE, "")
    request.account, request.agent_id, request.run_id, request.offset = "ana", agent, run, saved
    failures: list[BaseException] = []

    def attach() -> None:
        try:
            port.reattach(request)
        except BaseException as exc:  # noqa: BLE001
            failures.append(exc)

    threads = [threading.Thread(target=attach) for _ in range(8)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=15)
    assert failures == []
    root = world.sdk.find_run(run)
    assert root is not None and root.observe_calls == [saved]
    assert port._readers == {run} and set(port._runs) == {run}
    # `pull` repetido não abre outro consumidor.
    assert _until(lambda: port._done[run].is_set())
    port.pull(agent, run)
    assert root.observe_calls == [saved] and root.peak_streams == 1


def test_observe_nao_abre_segundo_consumidor_com_a_run_em_curso(world: World) -> None:
    """Run viva noutro dono: o `observe` é o único stream aberto, e o `pull` repetido não cria outro."""
    sdk = world.sdk
    sdk.script(messages=[_tool(1), _tool(2)])

    async def make() -> tuple[str, str]:
        module = sys.modules["cursor_sdk"]
        bridge = await module.AsyncClient.launch_bridge(WORKSPACE)
        client = await bridge.__aenter__()
        agent = await client.agents.create(module.AgentOptions())
        run = await agent.send(PROMPT, module.SendOptions())
        return agent.agent_id, run.id

    agent, run = asyncio.run(make())
    root = sdk.find_run(run)
    assert root is not None
    sdk.default_script.clear()
    port, runs = world.boot()
    request = runs_module.RunRequest(KEY, WORKSPACE, "")
    request.account, request.agent_id, request.run_id, request.offset = "ana", agent, run, sdk.offset_of(root, 0)
    port.reattach(request)
    for _ in range(5):
        try:
            port.pull(agent, run)
        except RunStartError:
            break  # a run já acabou e a porta a esqueceu
    assert root.observe_calls == [root.offsets[0]] and root.events_calls == 0
    assert root.peak_streams == 1 and runs.board.any_running() is False
