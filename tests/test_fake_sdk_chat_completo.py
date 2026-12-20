"""Testes de sanidade dos fakes da `chat-completo` (Fase 0): o `cursor_sdk` falso, o `claude_agent_sdk` falso e os portos.

Cada teste dirige o fake DIRETO (`asyncio.run` e o módulo falso), sem `SdkPort`, para não depender do código de produção que as
outras partes vão mudar. Sem rede.
"""

from __future__ import annotations

import asyncio
import socket
import sys
from collections.abc import AsyncIterator
from pathlib import Path

import pytest

import fake_claude
import fake_sdk
from fake_ports import ReattachMixin, RewindMixin, SummarizeMixin, port_with


async def _open(sdk: fake_sdk.FakeSdk, workspace: str = "/w") -> tuple[fake_sdk.FakeClient, fake_sdk.FakeAgent]:
    module = sys.modules["cursor_sdk"]
    bridge = await module.AsyncClient.launch_bridge(workspace)
    client = await bridge.__aenter__()
    agent = await client.agents.create(module.AgentOptions())
    return client, agent


async def _relaunch(workspace: str = "/w") -> fake_sdk.FakeClient:
    bridge = await sys.modules["cursor_sdk"].AsyncClient.launch_bridge(workspace)
    return await bridge.__aenter__()


async def _drain(stream: AsyncIterator[object]) -> list[object]:
    return [item async for item in stream]


def _options(**kwargs: object) -> object:
    return sys.modules["cursor_sdk"].SendOptions(**kwargs)


def _kinds(events: list[object]) -> list[str]:
    return [event.kind for event in events]  # type: ignore[attr-defined]


# --- 0.1 ---


def test_fake_usage_chega_pelo_stream_e_por_wait(monkeypatch: pytest.MonkeyPatch) -> None:
    sdk = fake_sdk.install(monkeypatch)
    first = fake_sdk.TokenUsage(100, 10, 0, 0, 110)
    second = fake_sdk.TokenUsage(150, 20, 0, 0, 170)
    summed = fake_sdk.TokenUsage(250, 30, 0, 0, 280)

    async def scenario() -> None:
        _client, agent = await _open(sdk)
        delivered: list[object] = []
        turn_end = fake_sdk.TurnEndedUpdate(usage={"inputTokens": 250})
        sdk.script(usage_steps=[first, second], events=[fake_sdk.update(turn_end)])
        run = await agent.send("oi", _options(on_delta=delivered.append))
        messages = await _drain(run.messages())
        assert [m.type for m in messages] == ["usage", "usage"]  # type: ignore[attr-defined]
        assert run.usage == summed
        assert (await run.wait()).usage == summed
        # O `TurnEndedUpdate` chega ao `on_delta` guardado em `send_options`, com o `usage`.
        assert delivered == [turn_end] and delivered[0].usage == {"inputTokens": 250}  # type: ignore[attr-defined]

        # O `usage` explícito do resultado prevalece sobre a soma do stream.
        explicit = fake_sdk.TokenUsage(7, 7, 0, 0, 14)
        sdk.default_script.clear()
        sdk.script(usage_steps=[first], wait=fake_sdk.RunResult("finished", usage=explicit))
        other = await agent.send("de novo", _options())
        await _drain(other.messages())
        assert (await other.wait()).usage == explicit and other.usage == explicit

        # Sem passos e sem `usage`: `None`.
        sdk.default_script.clear()
        bare = await agent.send("sem uso", _options())
        await _drain(bare.messages())
        assert (await bare.wait()).usage is None and bare.usage is None

    asyncio.run(scenario())
    assert fake_sdk.sum_token_usage([]) is None


# --- 0.2 ---


def test_fake_events_offset_opaco_e_observe_reproduz_o_sufixo(monkeypatch: pytest.MonkeyPatch) -> None:
    sdk = fake_sdk.install(monkeypatch)

    async def scenario() -> None:
        _client, agent = await _open(sdk)
        sdk.script(messages=["m1", "m2", "m3"])
        run = await agent.send("oi", _options())
        events = await _drain(run.events())
        assert _kinds(events) == ["sdk_message"] * 3 + ["result", "done"]
        offsets = [event.offset for event in events]  # type: ignore[attr-defined]
        assert all(isinstance(offset, str) for offset in offsets) and len(set(offsets)) == 5
        for offset in offsets:
            with pytest.raises(ValueError):
                int(offset)  # type: ignore[arg-type]
        assert run.offsets == offsets and sdk.offset_of(run, 0) == offsets[0]
        assert events[3].result["status"] == "finished" and events[3].result_is_full  # type: ignore[attr-defined]
        assert run.peak_streams == 1 and run.active_streams == 0

        # `observe` só reproduz o que vem DEPOIS do offset; é síncrona (devolve o iterator).
        tail = await _drain(run.observe(after_offset=offsets[0]))
        assert [e.sdk_message for e in tail[:2]] == ["m2", "m3"]  # type: ignore[attr-defined]
        assert _kinds(tail[2:]) == ["result", "done"] and len(tail) == 4
        assert len(await _drain(run.observe())) == 5 and len(await _drain(run.observe(after_offset=None))) == 5
        with pytest.raises(fake_sdk.BadRequestError):
            await _drain(run.observe(after_offset="ofs-inventado"))
        assert run.observe_calls == [offsets[0], None, None, "ofs-inventado"]
        assert sdk.observed[0] == (run.id, offsets[0])

        # `messages()` entrega as mesmas mensagens, na mesma ordem de antes, e o status final de sempre.
        again = await agent.send("de novo", _options())
        assert await _drain(again.messages()) == ["m1", "m2", "m3"] and again.status == "finished"
        sdk.script(raises=RuntimeError("boom"))
        broken = await agent.send("falha", _options())
        got: list[object] = []
        with pytest.raises(RuntimeError):
            async for message in broken.messages():
                got.append(message)
        assert got == ["m1", "m2", "m3"] and broken.status == "error"

    asyncio.run(scenario())


def test_fake_observe_e_events_correm_juntos_com_a_run_segurada(monkeypatch: pytest.MonkeyPatch) -> None:
    sdk = fake_sdk.install(monkeypatch)

    async def scenario() -> None:
        _client, agent = await _open(sdk)
        sdk.script(messages=["a"], hold=True)
        run = await agent.send("oi", _options())
        reading = asyncio.create_task(_drain(run.events()))
        watching = asyncio.create_task(_drain(run.observe()))
        deadline = asyncio.get_running_loop().time() + 2
        while run.active_streams < 2:
            assert asyncio.get_running_loop().time() < deadline
            await asyncio.sleep(0.001)
        assert not reading.done() and not watching.done()  # a cauda viva espera o `release`
        run.release()
        events, observed = await asyncio.gather(reading, watching)
        assert _kinds(events) == _kinds(observed) == ["sdk_message", "result", "done"]
        assert run.peak_streams == 2 and run.active_streams == 0

    asyncio.run(scenario())


# --- 0.3 ---


async def _orphan(sdk: fake_sdk.FakeSdk) -> tuple[fake_sdk.FakeRun, fake_sdk.FakeClient]:
    _client, agent = await _open(sdk)
    sdk.script(messages=["m1", "m2"], hold=True)
    run = await agent.send("oi", _options())
    sdk.restart_process()
    return run, await _relaunch()


def test_fake_get_run_orfa_e_list_runs(monkeypatch: pytest.MonkeyPatch) -> None:
    sdk = fake_sdk.install(monkeypatch)

    async def cancelled() -> None:
        run, client = await _orphan(sdk)
        assert not client.dead and sdk.clients["/w"] is client  # a ponte nova é um cliente novo
        view = await client.get_run(run.id)
        assert view is not run and view.log is run.log and view.send_options is None and view.script == {}
        assert view.status == "cancelled"
        events = await _drain(view.observe())
        notes = [e.sdk_message for e in events if isinstance(getattr(e, "sdk_message", None), fake_sdk.SDKStatusMessage)]  # type: ignore[attr-defined]
        assert [(n.status, n.message) for n in notes] == [("CANCELLED", "Closed an orphaned local run whose host process has exited.")]
        result = next(e for e in events if e.kind == "result")  # type: ignore[attr-defined]
        assert result.result["status"] == "cancelled" and result.result["errorCode"] == "orphaned_process"  # type: ignore[attr-defined]
        assert (await view.wait()).status == "cancelled"
        listed = await client.list_runs(run.agent_id)
        assert [item.id for item in listed.items] == [run.id] and listed.items[0] is not run and listed.next_cursor == ""
        with pytest.raises(fake_sdk.NotFoundError):
            await client.get_run("nao-existe")

        # `fail` e `hang` valem para `get_run`.
        sdk.fail("get_run", fake_sdk.NetworkError("x"))
        with pytest.raises(fake_sdk.NetworkError):
            await client.get_run(run.id)
        assert (await client.get_run(run.id)).id == run.id
        sdk.hang("get_run")
        with pytest.raises(asyncio.TimeoutError):
            await asyncio.wait_for(client.get_run(run.id), 0.05)
        assert sdk.hung["get_run"].is_set()

    asyncio.run(cancelled())

    for state in ("running", "expired"):
        sdk = fake_sdk.install(monkeypatch)
        sdk.orphan_status = state

        async def other(state: str = state, sdk: fake_sdk.FakeSdk = sdk) -> None:
            run, client = await _orphan(sdk)
            view = await client.get_run(run.id)
            assert view.status == state
            events = await _drain(view.observe())
            if state == "running":
                assert _kinds(events) == ["sdk_message", "sdk_message"]  # o stream fecha sem `result` nem `done`
            else:
                assert _kinds(events)[-2:] == ["result", "done"] and events[-2].result["status"] == "expired"  # type: ignore[attr-defined]

        asyncio.run(other())


def test_fake_reconcile_on_resume_e_finish_run(monkeypatch: pytest.MonkeyPatch) -> None:
    sdk = fake_sdk.install(monkeypatch)
    sdk.reconcile_on_resume = True

    async def scenario() -> None:
        run, client = await _orphan(sdk)
        assert (await client.get_run(run.id)).status == "running"  # `get_run` não fecha a órfã
        await sys.modules["cursor_sdk"].AsyncAgent.resume(run.agent_id, _options(), client)
        assert (await client.get_run(run.id)).status == "cancelled"  # `resume` fecha

    asyncio.run(scenario())

    sdk = fake_sdk.install(monkeypatch)

    async def finished_while_away() -> None:
        _client, agent = await _open(sdk)
        sdk.script(messages=["m1"], hold=True)
        run = await agent.send("oi", _options())
        sdk.finish_run(run.id, "error", fake_sdk.RunResult("error", "boom", "x"))
        sdk.restart_process()  # a run já terminou: não vira órfã
        view = await (await _relaunch()).get_run(run.id)
        assert view.status == "error"
        result = (await _drain(view.observe()))[-2]
        assert result.result["status"] == "error" and result.result["errorMessage"] == "boom"  # type: ignore[attr-defined]
        assert (await view.wait()).error_message == "boom"
        with pytest.raises(AssertionError):
            sdk.finish_run(run.id)

    asyncio.run(finished_while_away())


# --- 0.4 ---


def test_fake_summarize_stream_resultado_e_falhas(monkeypatch: pytest.MonkeyPatch) -> None:
    sdk = fake_sdk.install(monkeypatch)

    async def scenario() -> None:
        client, agent = await _open(sdk)
        # Sem conversa gravada: `BadRequestError`.
        with pytest.raises(fake_sdk.BadRequestError):
            await agent.summarize()
        run = await agent.send("oi", _options())
        # Com uma run em curso: `AgentBusyError`.
        with pytest.raises(fake_sdk.AgentBusyError):
            await agent.summarize()
        await _drain(run.messages())  # a run termina: a conversa fica gravada

        sdk.summarize_script(text="o resumo")
        summary = await agent.summarize()
        messages = await _drain(summary.messages())
        assert [(m.type, m.status) for m in messages] == [("summary", "running"), ("summary", "completed")]  # type: ignore[attr-defined]
        result = await summary.wait()
        assert result.status == "finished" and result.result == "o resumo"  # o texto só vem no `wait()`
        assert not hasattr(messages[0], "text")

        sdk.summarize_script(failed=True)
        broken = await agent.summarize()
        assert [m.status for m in await _drain(broken.messages())] == ["running", "error"]  # type: ignore[attr-defined]
        assert (await broken.wait()).status == "error"

        sdk.summarize_script()
        sdk.fail("summarize", fake_sdk.RateLimitError("x"))
        with pytest.raises(fake_sdk.RateLimitError):
            await agent.summarize()
        await _drain((await agent.summarize()).messages())  # a falha injetada some depois de uma vez

        sdk.hang("summarize")
        with pytest.raises(asyncio.TimeoutError):
            await asyncio.wait_for(agent.summarize(), 0.05)
        assert sdk.hung["summarize"].is_set()
        assert any(call[0] == "summarize" for call in client.calls)

    asyncio.run(scenario())

    cloud = fake_sdk.install(monkeypatch)
    cloud.cloud = True

    async def in_the_cloud() -> None:
        _client, agent = await _open(cloud)
        assert agent.agent_id.startswith("bc-")
        with pytest.raises(fake_sdk.ConfigurationError):
            await agent.summarize()

    asyncio.run(in_the_cloud())


# --- 0.5 ---


def test_fake_supports_e_capacidades_ligaveis(monkeypatch: pytest.MonkeyPatch) -> None:
    sdk = fake_sdk.install(monkeypatch)

    async def scenario() -> None:
        client, agent = await _open(sdk)
        run = await agent.send("oi", _options())
        assert all(run.supports(op) for op in ("stream", "wait", "cancel", "conversation"))
        assert not run.supports("observe") and not run.supports("summarize")
        assert callable(getattr(run, "observe", None))  # o método existe, mesmo com `supports` falso (como no SDK real)
        sdk.enable("observe", "summarize")
        assert run.supports("observe") and run.supports("summarize")
        sdk.disable("observe", "summarize")
        assert not run.supports("observe")

        sdk.without("observe")
        assert getattr(run, "observe", None) is None
        assert callable(getattr(agent, "summarize", None)) and callable(getattr(client, "get_run", None))
        sdk.without("summarize", "get_run")
        assert getattr(agent, "summarize", None) is None and getattr(client, "get_run", None) is None

    asyncio.run(scenario())


# --- 0.6 ---


async def _round(client: fake_claude.FakeClaudeClient, prompt: str) -> list[object]:
    await client.query(prompt)
    return [message async for message in client.receive_response()]


def test_fake_claude_fork_session_e_uuid_por_mensagem(monkeypatch: pytest.MonkeyPatch) -> None:
    sdk = fake_claude.install(monkeypatch)
    module = sys.modules["claude_agent_sdk"]

    async def plain() -> None:
        client = module.ClaudeSDKClient(module.ClaudeAgentOptions())
        await client.connect()
        messages = await _round(client, "oi")
        assert all(getattr(m, "uuid", None) is None for m in messages) and client.user_uuids == []

    asyncio.run(plain())

    sdk.auto_uuids = True
    sdk.plan(
        [module.AssistantMessage([module.TextBlock("r1")]), module.ResultMessage()],
        [module.AssistantMessage([module.TextBlock("r2")]), module.ResultMessage()],
    )

    async def scenario() -> None:
        options = module.ClaudeAgentOptions(session_id="S1")
        assert options.fork_session is False and options.resume_session_at is None and options.extra_args == {}
        client = module.ClaudeSDKClient(options)
        await client.connect()
        first = await _round(client, "p1")
        second = await _round(client, "p2")
        prompt_1, prompt_2 = client.user_uuids
        # Sem `extra_args`, o prompt do usuário não volta no fluxo; o `uuid` do turno vem no `AssistantMessage`.
        assert not any(isinstance(m, module.UserMessage) for m in first + second)
        assert first[0].user_message_uuid == prompt_1 and second[0].user_message_uuid == prompt_2
        assert first[0].uuid and second[0].uuid and first[0].uuid != second[0].uuid and first[1].uuid
        assert first[0].session_id == "S1" and first[1].session_id == "S1"
        assistant_1 = first[0].uuid

        # Com `replay-user-messages`, o `UserMessage` do prompt volta, com `uuid`.
        sdk.plan([module.AssistantMessage([module.TextBlock("r")]), module.ResultMessage()])
        replaying = module.ClaudeSDKClient(module.ClaudeAgentOptions(session_id="S2", extra_args={"replay-user-messages": None}))
        await replaying.connect()
        shown = await _round(replaying, "outro")
        assert isinstance(shown[0], module.UserMessage) and shown[0].uuid == replaying.user_uuids[0]

        # Fork: sessão nova, cópia cortada no 1º assistant; a original fica inteira.
        forked = module.ClaudeSDKClient(
            module.ClaudeAgentOptions(resume="S1", fork_session=True, resume_session_at=assistant_1, resume_drops_turn=prompt_2)
        )
        await forked.connect()
        assert forked.session_id != "S1" and forked.forked_from == "S1"
        assert [e.uuid for e in sdk.transcripts[forked.session_id]] == [prompt_1, assistant_1]
        assert [e.uuid for e in sdk.transcripts["S1"]][0] == prompt_1 and len(sdk.transcripts["S1"]) == 4

        # `uuid` desconhecido e `resume_drops_turn` errado recusam, com o texto do SDK.
        with pytest.raises(module.ProcessError, match="No message found with message.uuid of: nope"):
            await module.ClaudeSDKClient(module.ClaudeAgentOptions(resume="S1", fork_session=True, resume_session_at="nope")).connect()
        with pytest.raises(module.ProcessError, match="Resume rejected by --resume-drops-turn:"):
            await module.ClaudeSDKClient(
                module.ClaudeAgentOptions(resume="S1", fork_session=True, resume_session_at=assistant_1, resume_drops_turn=prompt_1)
            ).connect()

        # Sem `fork_session`, o corte vale para a própria sessão.
        await module.ClaudeSDKClient(module.ClaudeAgentOptions(resume="S1", resume_session_at=assistant_1)).connect()
        assert [e.uuid for e in sdk.transcripts["S1"]] == [prompt_1, assistant_1]

    asyncio.run(scenario())


# --- 0.7 ---


def test_fake_claude_rewind_files_restaura_o_estado_dos_arquivos(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    sdk = fake_claude.install(monkeypatch)
    module = sys.modules["claude_agent_sdk"]
    sdk.auto_uuids = True
    store = fake_claude.CheckpointStore()
    sdk.checkpoints = store
    (tmp_path / "a.txt").write_text("v1", encoding="utf-8")

    async def edit(**options: object) -> fake_claude.FakeClaudeClient:
        sdk.plan(
            [
                fake_claude.FileWrite("a.txt", "v2"),
                fake_claude.FileWrite("b.txt", "novo"),
                module.AssistantMessage([module.TextBlock("feito")]),
                module.ResultMessage(),
            ]
        )
        client = module.ClaudeSDKClient(module.ClaudeAgentOptions(cwd=str(tmp_path), **options))
        await client.connect()
        await _round(client, "edite")
        assert (tmp_path / "a.txt").read_text(encoding="utf-8") == "v2" and (tmp_path / "b.txt").exists()
        return client

    async def scenario() -> None:
        client = await edit(enable_file_checkpointing=True)
        uuid = client.user_uuids[0]
        await client.rewind_files(uuid)
        assert (tmp_path / "a.txt").read_text(encoding="utf-8") == "v1" and not (tmp_path / "b.txt").exists()
        assert ("rewind_files", uuid) in client.calls and client.rewound == [uuid] == sdk.rewinds
        assert sorted(path.name for path in store.restored[uuid]) == ["a.txt", "b.txt"]

        with pytest.raises(module.ClaudeSDKError):
            await client.rewind_files("uuid-sem-checkpoint")
        sdk.rewind_error = module.ClaudeSDKError("injetada")
        with pytest.raises(module.ClaudeSDKError, match="injetada"):
            await client.rewind_files(uuid)
        sdk.rewind_error = None
        await client.disconnect()
        with pytest.raises(module.CLIConnectionError):
            await client.rewind_files(uuid)

        # Sem `enable_file_checkpointing`, o CLI recusa.
        (tmp_path / "a.txt").write_text("v1", encoding="utf-8")
        (tmp_path / "b.txt").unlink(missing_ok=True)
        plain = await edit()
        with pytest.raises(module.ClaudeSDKError):
            await plain.rewind_files(plain.user_uuids[0])

        # Sem armazém (`checkpoints is None`), só registra a chamada, sem tocar em arquivo.
        sdk.checkpoints = None
        (tmp_path / "a.txt").write_text("v1", encoding="utf-8")
        (tmp_path / "b.txt").unlink(missing_ok=True)
        bare = await edit(enable_file_checkpointing=True)
        await bare.rewind_files(bare.user_uuids[0])
        assert ("rewind_files", bare.user_uuids[0]) in bare.calls
        assert (tmp_path / "a.txt").read_text(encoding="utf-8") == "v2" and (tmp_path / "b.txt").exists()

    asyncio.run(scenario())


# --- 0.8 ---


def test_fake_sdk_antigo_segue_igual_e_sem_rede(monkeypatch: pytest.MonkeyPatch) -> None:
    sdk = fake_sdk.install(monkeypatch)
    fake_claude.install(monkeypatch)

    def refused(*_args: object, **_kwargs: object) -> object:
        raise AssertionError("o fake não pode abrir rede")

    monkeypatch.setattr(socket.socket, "connect", refused)
    monkeypatch.setattr(socket, "create_connection", refused)
    monkeypatch.setattr(socket, "getaddrinfo", refused)
    assert "cursor_sdk" in sys.modules and "claude_agent_sdk" in sys.modules
    assert sys.modules["cursor_sdk"] is not sys.modules["claude_agent_sdk"]

    async def scenario() -> None:
        client, agent = await _open(sdk)
        # `hold` + `release`: a run só termina quando liberada; o `status` final de sempre.
        sdk.script(messages=["m"], hold=True)
        run = await agent.send("oi", _options())
        reading = asyncio.create_task(_drain(run.messages()))
        await asyncio.sleep(0.01)
        assert not reading.done() and run.status == "running"
        run.release()
        assert await reading == ["m"] and run.status == "finished"

        # `cancel` solta a run segurada; `ignore_cancel` não.
        held = await agent.send("segura", _options())
        waiting = asyncio.create_task(_drain(held.messages()))
        await asyncio.sleep(0.01)
        await held.cancel()
        await waiting
        assert held.cancels == 1 and held.cancelled and held.status == "cancelled"
        sdk.script(ignore_cancel=True)
        stubborn = await agent.send("teimosa", _options())
        await stubborn.cancel()
        assert stubborn.cancels == 1 and not stubborn.cancelled
        sdk.default_script.clear()

        # `fail(..., arrived=True)`: a chamada ficou registrada antes de falhar.
        sdk.fail("send", fake_sdk.NetworkError("x"), arrived=True)
        with pytest.raises(fake_sdk.NetworkError):
            await agent.send("falha", _options())
        assert client.calls[-1] == ("send", agent.agent_id, "falha")

        # `hang("launch")` avisa que a chamada chegou e não responde.
        sdk.hang("launch")
        with pytest.raises(asyncio.TimeoutError):
            await asyncio.wait_for(sys.modules["cursor_sdk"].AsyncClient.launch_bridge("/outro"), 0.05)
        assert sdk.hung["launch"].is_set()
        sdk.unhang("launch")

        # `kill_bridge`: `NetworkError` com causa `ConnectError`.
        sdk.kill_bridge("/w")
        with pytest.raises(fake_sdk.NetworkError) as raised:
            await client.agents.create(_options())
        assert isinstance(raised.value.__cause__, fake_sdk.ConnectError)

    asyncio.run(scenario())
    assert sdk.launches == 2


# --- 2.16 (o registro de agentes e o prompt semeado) ---


def test_fake_agente_semeado_registra_prompt_e_agentes(monkeypatch: pytest.MonkeyPatch) -> None:
    sdk = fake_sdk.install(monkeypatch)

    async def scenario() -> None:
        client, old = await _open(sdk)
        seeded = "transcrição…\n\ntexto editado"
        new = await client.agents.create(sys.modules["cursor_sdk"].AgentOptions())
        await new.send(seeded, _options())
        assert sdk.agents == [old, new] and sdk.agents[-1].prompts == [seeded]
        assert ("send", new.agent_id, seeded) in client.calls
        assert old.prompts == [] and not any(call[:2] == ("send", old.agent_id) for call in client.calls)  # o antigo ficou sem uso

        sdk.max_prompt_chars = 50
        with pytest.raises(fake_sdk.BadRequestError):
            await new.send("x" * 51, _options())
        await new.send("x" * 50, _options())  # no limite passa

        resumed = await sys.modules["cursor_sdk"].AsyncAgent.resume(new.agent_id, _options(), client)
        assert sdk.agents[-1] is resumed and resumed.count == new.count  # os ids de run não se repetem depois do resume

    asyncio.run(scenario())


# --- 0.8 (portos em Python puro) ---


def test_portos_em_python_puro_ganham_os_metodos_por_mixin() -> None:
    from test_run import _Port

    assert all(getattr(_Port(), name, None) is None for name in ("summarize", "reattach", "rewind"))  # o porto de hoje não muda
    port = port_with(_Port, SummarizeMixin, ReattachMixin, RewindMixin)()
    assert isinstance(port, _Port)  # continua sendo o porto de sempre
    assert port.summarize("pedido") == "resumo" and port.summarized == ["pedido"]
    port.summarize_error = RuntimeError("falhou")
    with pytest.raises(RuntimeError):
        port.summarize("pedido")
    port.reattach_errors = [OSError("1"), None]
    with pytest.raises(OSError):
        port.reattach("a")
    port.reattach("b")
    assert port.reattached == ["a", "b"]
    port.rewind("pedido", "uuid-1")
    assert port.rewound == [("pedido", "uuid-1")]
    assert getattr(port_with(_Port, SummarizeMixin)(), "rewind", None) is None  # só o que o teste pediu
