"""Um `cursor_sdk` falso para os testes do `SdkPort`: sem rede, sem ponte, só registro.

Além do registro, o fake injeta o que o SDK real faz de ruim, sem rede:

- `script(...)`: como as próximas runs se comportam (`messages`, `wait`, `raises`, `hold`, `ignore_cancel`).
- `fail(op, exc, arrived=...)`: a operação lança `exc`; com `arrived`, a chamada ficou registrada antes.
- `hang(op)`: a operação nunca responde (só o prazo do chamador a interrompe). `hung[op]` é um `threading.Event`
  disparado quando a chamada entra na operação pendurada: o teste espera por ele em vez de dormir.
- `kill_bridge(workspace)`: a ponte morre; toda chamada ao cliente dela lança `NetworkError` (causa `ConnectError`).
- `launches`: quantas vezes `launch_bridge` foi chamado.

Capacidades da `chat-completo` (todas desligadas por padrão: quem não as pede vê o fake de sempre):

- `usage_steps=[TokenUsage, ...]` e `events=[msg(...), update(...), step(...)]` no `script`; `usage` em `FakeRun` e `RunResult`.
- `FakeRun.events()` e `observe(after_offset=...)` com offset opaco (string); `FakeClient.get_run`/`list_runs`/`observe_run`.
- `restart_process()`, `orphan_status`, `reconcile_on_resume`, `finish_run(...)`: a run sem dono depois do reinício.
- `FakeAgent.summarize()` (`summarize_script(...)`), `cloud`, `strict_resume`, `agent_state`, `agents`, `max_prompt_chars`.
- `capabilities`/`enable`/`disable` (o `supports()`) e `without(...)` (método ausente, como numa bridge antiga).
- `fail`/`hang` aceitam também `get_run`, `list_runs`, `observe` e `summarize`.
"""

from __future__ import annotations

import asyncio
import copy
import hashlib
import inspect
import threading
import types
from collections.abc import AsyncIterator, Mapping, Sequence
from dataclasses import dataclass, replace

import pytest


class _Options:
    def __init__(self, **kwargs: object) -> None:
        self.kwargs = kwargs

    def __getattr__(self, name: str) -> object:
        try:
            return self.__dict__["kwargs"][name]
        except KeyError as exc:
            raise AttributeError(name) from exc


# Erros tipados com os mesmos nomes do `cursor_sdk.errors`: o `classify` do `SdkPort` lê o nome da classe.


class CursorAgentError(Exception):
    def __init__(
        self,
        message: str = "",
        *,
        code: str | None = None,
        request_id: str | None = None,
        retry_after: str | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.code = code
        self.request_id = request_id
        self.retry_after = retry_after


class AuthenticationError(CursorAgentError):
    pass


class PermissionDeniedError(CursorAgentError):
    pass


class RateLimitError(CursorAgentError):
    pass


class AgentBusyError(CursorAgentError):
    pass


class NetworkError(CursorAgentError):
    pass


class APITimeoutError(NetworkError):
    pass


class UnsupportedRunOperationError(CursorAgentError):
    """O `cancel` de uma run que acabou na janela: o SDK recusa a operação."""


class ConfigurationError(CursorAgentError):
    """Operação que o SDK recusa pela configuração (`summarize()` num agente de nuvem)."""


class BadRequestError(CursorAgentError):
    """Pedido inválido para o estado atual (`summarize()` antes de haver conversa salva; offset desconhecido)."""


class NotFoundError(CursorAgentError):
    """Run ou agente que o SDK não conhece."""


class AgentNotFoundError(NotFoundError):
    pass


class ConnectError(Exception):
    """O `httpx.ConnectError`: a chamada nem chegou à ponte."""


@dataclass(frozen=True)
class TokenUsage:
    """Os campos de `cursor_sdk.TokenUsage` (contagem por turno ou acumulada)."""

    input_tokens: int
    output_tokens: int
    cache_read_tokens: int
    cache_write_tokens: int
    total_tokens: int
    reasoning_tokens: int | None = None

    def to_json(self) -> dict[str, int]:
        payload = {
            "inputTokens": self.input_tokens,
            "outputTokens": self.output_tokens,
            "cacheReadTokens": self.cache_read_tokens,
            "cacheWriteTokens": self.cache_write_tokens,
            "totalTokens": self.total_tokens,
        }
        if self.reasoning_tokens is not None:
            payload["reasoningTokens"] = self.reasoning_tokens
        return payload


def sum_token_usage(usages: Sequence[TokenUsage | None]) -> TokenUsage | None:
    """A regra do SDK (`cursor_sdk.types.sum_token_usage`): soma campo a campo; `None` se ninguém reportou."""
    items = [usage for usage in usages if usage is not None]
    if not items:
        return None
    reasoning = [usage.reasoning_tokens for usage in items if usage.reasoning_tokens is not None]
    input_tokens = sum(usage.input_tokens for usage in items)
    output_tokens = sum(usage.output_tokens for usage in items)
    return TokenUsage(
        input_tokens,
        output_tokens,
        sum(usage.cache_read_tokens for usage in items),
        sum(usage.cache_write_tokens for usage in items),
        input_tokens + output_tokens,
        sum(reasoning) if reasoning else None,
    )


# Mensagens e atualizações com os nomes e a ordem de campos do SDK; o `type` tem padrão para o teste montá-las curtas.


@dataclass(frozen=True)
class SDKUsageMessage:
    type: str = "usage"
    agent_id: str = ""
    run_id: str = ""
    usage: TokenUsage | None = None


@dataclass(frozen=True)
class SDKSummaryMessage:
    """Não leva o texto do resumo: ele vem em `RunResult.result` (confere com o SDK)."""

    type: str = "summary"
    agent_id: str = ""
    run_id: str = ""
    status: str = "running"
    fallback: bool = False


@dataclass(frozen=True)
class SDKStatusMessage:
    type: str = "status"
    agent_id: str = ""
    run_id: str = ""
    status: str = ""
    message: str = ""


@dataclass(frozen=True)
class TurnEndedUpdate:
    type: str = "turn-ended"
    usage: Mapping[str, object] | None = None


@dataclass(frozen=True)
class SummaryStartedUpdate:
    type: str = "summary-started"


@dataclass(frozen=True)
class SummaryCompletedUpdate:
    type: str = "summary-completed"
    failed: bool = False
    fallback: bool = False


@dataclass(frozen=True)
class TextDeltaUpdate:
    """O pedaço de texto que o `on_delta` recebe (o produto lê `type` e `text`)."""

    type: str = "text-delta"
    text: str = ""


def text_delta(text: str) -> TextDeltaUpdate:
    return TextDeltaUpdate(text=text)


@dataclass(frozen=True)
class RunStreamEvent:
    kind: str
    offset: str | None = None
    sdk_message: object | None = None
    result: Mapping[str, object] | None = None
    done: Mapping[str, object] | None = None
    interaction_update: object | None = None
    step: object | None = None
    result_is_full: bool = False


def msg(message: object) -> RunStreamEvent:
    """Um item de `script(events=[...])`: uma mensagem do SDK no stream."""
    return RunStreamEvent("sdk_message", sdk_message=message)


def update(interaction_update: object) -> RunStreamEvent:
    """Um item de `script(events=[...])`: um `interaction_update` (vai ao `on_delta` guardado)."""
    return RunStreamEvent("interaction_update", interaction_update=interaction_update)


def step(conversation_step: object) -> RunStreamEvent:
    """Um item de `script(events=[...])`: um `step` (vai ao `on_step` guardado)."""
    return RunStreamEvent("step", step=conversation_step)


@dataclass
class FakeListResult:
    items: list["FakeRun"]
    next_cursor: str = ""


class RunResult:
    """Os campos de `cursor_sdk.RunResult` que o processo lê."""

    def __init__(
        self,
        status: str,
        message: str | None = None,
        code: str | None = None,
        request_id: str | None = None,
        *,
        id: str = "",
        agent_id: str = "",
        result: str = "",
        usage: TokenUsage | None = None,
    ) -> None:
        self.status = status
        self.error_message = message
        self.error_code = code
        self.request_id = request_id
        self.id = id
        self.agent_id = agent_id
        self.result = result
        self.usage = usage


def dead_bridge() -> NetworkError:
    error = NetworkError("a ponte caiu")
    error.__cause__ = ConnectError("recusada")
    return error


ORPHAN_MESSAGE = "Closed an orphaned local run whose host process has exited."


def _offset(run_id: str, index: int) -> str:
    """Offset opaco, como o do SDK: string que não é número nem aceita aritmética (o formato é do armazém)."""
    return "ofs-" + hashlib.sha1(f"{run_id}:{index}".encode()).hexdigest()[:10]


def _result_payload(result: RunResult, run_id: str, agent_id: str) -> dict[str, object]:
    """O `RunResult` como o fio o manda (camelCase, o formato de `RunResult.from_json`)."""
    payload: dict[str, object] = {
        "runId": result.id or run_id,
        "agentId": result.agent_id or agent_id,
        "status": result.status,
        "result": result.result,
    }
    if result.usage is not None:
        payload["usage"] = result.usage.to_json()
    if result.error_message:
        payload["errorMessage"] = result.error_message
    if result.error_code:
        payload["errorCode"] = result.error_code
    if result.request_id:
        payload["requestId"] = result.request_id
    return payload


class FakeRun:
    """Uma run. A original (`send`/`summarize`) é a «raiz»; `get_run` devolve uma visão nova que COMPARTILHA o
    `log`, os `offsets` e os contadores da raiz, mas não tem `send_options`, `script` nem `hold` (como o `RunSnapshot`)."""

    def __init__(
        self,
        run_id: str,
        agent: "FakeAgent",
        script: dict[str, object],
        *,
        origin: "FakeRun | None" = None,
        send_options: object | None = None,
    ) -> None:
        self.id = run_id
        self.agent = agent
        self.agent_id = agent.agent_id
        self.script = script
        self.status = "running"
        self.steered: list[str] = []
        self.cancels = 0
        self.cancelled = False
        self.send_options = send_options
        self._loop = asyncio.get_running_loop()
        self._released = asyncio.Event()
        self._turn_usages: list[TokenUsage] = []
        self._terminal: RunResult | None = None
        self._snapshot_usage: TokenUsage | None = None
        if origin is None:
            self._root = self
            self.log: list[RunStreamEvent] = []
            self.offsets: list[str] = []
            self.observe_calls: list[str | None] = []
            # Quantas vezes o produto abriu o stream da run: `events()` direto e `messages()` (que não conta em `events_calls`).
            self.events_calls = 0
            self.messages_calls = 0
            self.orphaned = False
            self._counts = {"active": 0, "peak": 0}
            self._planned = False
            self._plan_len = 0
            self._finalized = False
            self._closing: RunResult | None = None
            self._forced: RunResult | None = None
            agent.client.sdk.runs.append(self)
        else:
            self._root = origin
            self.log = origin.log
            self.offsets = origin.offsets
            self.observe_calls = origin.observe_calls
            self._counts = origin._counts
            self.status = origin.status
            self.cancelled = origin.cancelled
            if origin._closing is not None:
                self._snapshot_usage = origin._closing.usage

    def __getattribute__(self, name: str) -> object:
        if name == "observe" and "observe" in object.__getattribute__(self, "agent").client.sdk.missing:
            raise AttributeError(name)  # `sdk.without("observe")`: a bridge antiga, sem o método
        return object.__getattribute__(self, name)

    @property
    def active_streams(self) -> int:
        return self._root._counts["active"]

    @property
    def peak_streams(self) -> int:
        return self._root._counts["peak"]

    def release(self) -> None:
        """Deixa a run segurada (`hold`) terminar, de qualquer thread."""
        root = self._root
        root._loop.call_soon_threadsafe(root._released.set)

    def supports(self, operation: str) -> bool:
        return operation in self.agent.client.sdk.capabilities

    @property
    def usage(self) -> TokenUsage | None:
        """Como o SDK: o `usage` do resultado terminal; senão a soma dos `SDKUsageMessage` lidos; senão o do snapshot."""
        if self._terminal is not None and self._terminal.usage is not None:
            return self._terminal.usage
        accumulated = sum_token_usage(self._turn_usages)
        if accumulated is not None:
            return accumulated
        return self._snapshot_usage

    def _with_usage(self, result: RunResult) -> RunResult:
        if result.usage is None:
            preferred = sum_token_usage(self._turn_usages)
            if preferred is None:
                preferred = self._snapshot_usage
            if preferred is not None:
                result = copy.copy(result)
                result.usage = preferred
        self._terminal = result
        return result

    def _final(self) -> str:
        outcome = self.script.get("wait")
        if isinstance(outcome, RunResult):
            return outcome.status
        return "cancelled" if self.cancelled else "finished"

    def _outcome(self) -> RunResult:
        scripted = self.script.get("wait")
        result = copy.copy(scripted) if isinstance(scripted, RunResult) else RunResult(self._final())
        result.id = result.id or self.id
        result.agent_id = result.agent_id or self.agent_id
        return result

    # --- o log (só a raiz escreve) ---

    def _append(self, event: RunStreamEvent) -> None:
        index = len(self.log)
        offset = _offset(self.id, index)
        self.log.append(replace(event, offset=offset))
        self.offsets.append(offset)

    def _plan(self) -> None:
        """Grava no log, uma vez, o que o script entrega: `messages`, depois `usage_steps`, depois `events`."""
        root = self._root
        if root._planned:
            return
        root._planned = True
        script = root.script
        for message in script.get("messages") or ():  # type: ignore[union-attr]
            root._append(msg(message))
        for usage in script.get("usage_steps") or ():  # type: ignore[union-attr]
            root._append(msg(SDKUsageMessage("usage", root.agent_id, root.id, usage)))
        for item in script.get("events") or ():  # type: ignore[union-attr]
            root._append(item if isinstance(item, RunStreamEvent) else msg(item))
        root._plan_len = len(root.log)

    def _close(self, result: RunResult) -> None:
        """Fecha o log com `result` e `done`; a conversa do agente passa a estar gravada."""
        root = self._root
        if root._finalized:
            return
        root._finalized = True
        root._closing = result
        root._append(RunStreamEvent("result", result=_result_payload(result, root.id, root.agent_id), result_is_full=True))
        root._append(RunStreamEvent("done", done={}))
        root.agent.client.sdk.state_of(root.agent_id)["saved"] = True

    async def _settle(self) -> BaseException | None:
        """O fim da run, na ordem de sempre: `raises` → `status="error"`; `hold` espera `_released`; depois o status final."""
        root = self._root
        raised = root.script.get("raises")
        if isinstance(raised, BaseException):
            if not root._finalized:
                root.status = "error"
                root._close(RunResult("error", str(raised), id=root.id, agent_id=root.agent_id))
            return raised
        if root.script.get("hold"):
            await root._released.wait()
        if not root._finalized:
            root.status = root._final()
            root._close(root._outcome())
        return None

    def _reconcile_orphan(self) -> None:
        """A bridge fecha a run sem dono (`orphan_status`): `cancelled` com a nota da bridge, `expired`, ou segue `running`."""
        root = self._root
        if not root.orphaned or root._finalized:
            return
        state = root.agent.client.sdk.orphan_status
        if state == "running":
            return
        root._plan()
        if state == "cancelled":
            root._append(msg(SDKStatusMessage("status", root.agent_id, root.id, "CANCELLED", ORPHAN_MESSAGE)))
            result = RunResult("cancelled", ORPHAN_MESSAGE, "orphaned_process", id=root.id, agent_id=root.agent_id)
        else:
            result = RunResult(state, id=root.id, agent_id=root.agent_id)
        root.status = state
        root._forced = result
        root._close(result)

    def _view(self, client: "FakeClient") -> "FakeRun":
        root = self._root
        agent = FakeAgent(root.agent_id, client, root.agent.options)
        return FakeRun(root.id, agent, {}, origin=root)

    # --- os consumidores ---

    def _enter_stream(self) -> None:
        counts = self._root._counts
        counts["active"] += 1
        counts["peak"] = max(counts["peak"], counts["active"])

    def _leave_stream(self) -> None:
        self._root._counts["active"] -= 1

    async def _deliver(self, event: RunStreamEvent, *, callbacks: bool) -> None:
        message = event.sdk_message
        if isinstance(message, SDKUsageMessage) and message.usage is not None:
            if not any(message.usage is seen for seen in self._turn_usages):  # reler a run não soma de novo
                self._turn_usages.append(message.usage)
        if event.kind == "result":
            self._terminal = self._root._closing
        options = self.send_options
        if not callbacks or options is None:
            return
        for payload, name in ((event.interaction_update, "on_delta"), (event.step, "on_step")):
            handler = getattr(options, name, None)
            if payload is not None and handler is not None:
                outcome = handler(payload)
                if inspect.isawaitable(outcome):
                    await outcome

    async def events(self) -> AsyncIterator[RunStreamEvent]:
        """Como `AsyncRun.events()`: cada evento com offset; `interaction_update`/`step` vão ao `on_delta`/`on_step` guardados."""
        self._root.events_calls += 1
        stream = self._events()
        try:
            async for event in stream:
                yield event
        finally:
            await stream.aclose()

    async def _events(self) -> AsyncIterator[RunStreamEvent]:
        if self._root is not self:
            async for event in self._replay(None, observed=False):
                yield event
            return
        self._enter_stream()
        try:
            self._plan()
            index = 0
            while index < self._plan_len:
                event = self.log[index]
                index += 1
                await self._deliver(event, callbacks=True)
                yield event
            raised = await self._settle()
            if raised is not None:
                raise raised
            while index < len(self.log):
                event = self.log[index]
                index += 1
                await self._deliver(event, callbacks=True)
                yield event
        finally:
            self._leave_stream()

    async def messages(self) -> AsyncIterator[object]:
        self._root.messages_calls += 1
        stream = self._events()
        try:
            async for event in stream:
                if event.sdk_message is not None:
                    yield event.sdk_message
        finally:
            await stream.aclose()

    def observe(self, *, after_offset: str | None = None) -> AsyncIterator[RunStreamEvent]:
        """SÍNCRONA, como a do SDK: devolve o async iterator (o produto não faz `await run.observe(...)`)."""
        return self._replay(after_offset, observed=True)

    async def _replay(self, after_offset: str | None, *, observed: bool) -> AsyncIterator[RunStreamEvent]:
        """Reproduz do log o que vem DEPOIS de `after_offset`, e a cauda viva. Não chama `on_delta` (o SDK também não)."""
        root = self._root
        client = self.agent.client
        if observed:
            await client.enter("observe", ("observe", self.agent_id, self.id))
            self.observe_calls.append(after_offset)
            client.sdk.observed.append((self.id, after_offset))
        root._plan()
        index = 0
        if after_offset not in (None, ""):
            try:
                index = root.offsets.index(after_offset) + 1  # type: ignore[arg-type]
            except ValueError:
                raise BadRequestError(f"unknown offset: {after_offset}") from None
        self._enter_stream()
        try:
            while True:
                while index < len(root.log):
                    event = root.log[index]
                    index += 1
                    await self._deliver(event, callbacks=False)
                    yield event
                if root._finalized or root.orphaned:
                    return  # run sem dono ainda `running`: o stream fecha sem `result` nem `done`
                await root._settle()
        finally:
            self._leave_stream()

    async def wait(self) -> RunResult:
        root = self._root
        outcome = root.script.get("wait")
        if outcome == "hang":
            await asyncio.Event().wait()
        if root._forced is not None:
            result = root._forced
        elif isinstance(outcome, RunResult):
            result = copy.copy(outcome)  # o roteiro é compartilhado entre as runs: não gravar o id nele
        else:
            result = RunResult("cancelled" if root.cancelled else "finished", id=self.id, agent_id=self.agent_id)
        if isinstance(outcome, RunResult):
            result.id = result.id or self.id
            result.agent_id = result.agent_id or self.agent_id
        return self._with_usage(result)

    async def cancel(self) -> None:
        root = self._root
        await self.agent.client.enter("cancel", ("cancel", self.agent.agent_id, self.id))
        self.cancels += 1
        if root is not self:
            root.cancels += 1
        if root.script.get("ignore_cancel"):
            return
        raised = root.script.get("cancel_raises")
        if isinstance(raised, BaseException):
            # A run acabou entre a conferência e o `CancelRun`: termina e o SDK recusa o cancelar.
            root.cancelled = self.cancelled = True
            root._released.set()
            raise raised
        root.cancelled = self.cancelled = True
        root._released.set()

    async def steer(self, text: str) -> str:
        await self.agent.client.enter("steer", ("steer", self.agent.agent_id, text))
        self.steered.append(text)
        return "complete_delivered"


class FakeAgent:
    def __init__(self, agent_id: str, client: "FakeClient", options: _Options) -> None:
        self.agent_id = agent_id
        self.client = client
        self.options = options
        self.count = 0
        self.prompts: list[str] = []
        self.summaries = 0

    def __getattribute__(self, name: str) -> object:
        if name == "summarize" and "summarize" in object.__getattribute__(self, "client").sdk.missing:
            raise AttributeError(name)  # `sdk.without("summarize")`: o espaço sem a operação
        return object.__getattribute__(self, name)

    async def send(self, prompt: str, _options: object) -> FakeRun:
        await self.client.enter("send", ("send", self.agent_id, prompt))
        sdk = self.client.sdk
        if sdk.max_prompt_chars is not None and len(prompt) > sdk.max_prompt_chars:
            raise BadRequestError("prompt too large")
        self.count += 1
        self.prompts.append(prompt)
        state = sdk.state_of(self.agent_id)
        state["prompts"].append(prompt)  # type: ignore[union-attr]
        state["runs"] = self.count
        return FakeRun(f"{self.agent_id}-run-{self.count}", self, dict(sdk.default_script), send_options=_options)

    async def summarize(self) -> FakeRun:
        """Como `AsyncAgent.summarize()`: nuvem recusa, run em curso recusa, sem conversa gravada recusa; senão uma run de resumo."""
        sdk = self.client.sdk
        await self.client.enter("summarize", ("summarize", self.agent_id, ""))
        state = sdk.state_of(self.agent_id)
        if state["cloud"] or self.agent_id.startswith("bc-"):
            raise ConfigurationError("summarize() is only supported for local SDK agents.")
        if any(run.agent_id == self.agent_id and run.status == "running" for run in sdk.runs):
            raise AgentBusyError("another run is active")
        if not state["saved"]:
            raise BadRequestError("the agent has no saved conversation")
        self.summaries += 1
        run_id = f"{self.agent_id}-sum-{self.summaries}"
        config = sdk.summary
        failed = bool(config["failed"])
        events = [
            update(SummaryStartedUpdate()),
            msg(SDKSummaryMessage("summary", self.agent_id, run_id, "running")),
            msg(SDKSummaryMessage("summary", self.agent_id, run_id, "error" if failed else "completed", bool(config["fallback"]))),
            update(SummaryCompletedUpdate(failed=failed, fallback=bool(config["fallback"]))),
        ]
        wait = config["wait"]
        if wait is None:
            wait = (
                RunResult("error", "o resumo falhou", "summarize_failed")
                if failed
                else RunResult("finished", result=str(config["text"]))
            )
        script: dict[str, object] = {"events": events, "wait": wait, "hold": config["hold"], "raises": config["raises"]}
        return FakeRun(run_id, self, script)


class _Agents:
    def __init__(self, client: "FakeClient") -> None:
        self.client = client

    async def create(self, options: _Options) -> FakeAgent:
        sdk = self.client.sdk
        kwargs = getattr(options, "kwargs", None)
        cloud = bool(sdk.cloud or (isinstance(kwargs, dict) and kwargs.get("cloud")))
        agent_id = f"{'bc' if cloud else 'agent'}-{sdk.count + 1}"
        await self.client.enter("create", ("create", agent_id, ""))
        sdk.count += 1
        sdk.state_of(agent_id)["cloud"] = cloud
        agent = FakeAgent(agent_id, self.client, options)
        sdk.agents.append(agent)
        return agent


class FakeClient:
    def __init__(self, sdk: "FakeSdk", workspace: str) -> None:
        self.sdk = sdk
        self.workspace = workspace
        self.calls: list[tuple[str, str, str]] = []
        self.agents = _Agents(self)
        self.closed = False
        self.dead = False

    def __getattribute__(self, name: str) -> object:
        if name == "get_run" and "get_run" in object.__getattribute__(self, "sdk").missing:
            raise AttributeError(name)  # `sdk.without("get_run")`
        return object.__getattribute__(self, name)

    async def enter(self, operation: str, call: tuple[str, str, str]) -> None:
        """Porta de toda chamada à ponte: ponte morta, atraso, falha injetada e registro."""
        if self.dead:
            raise dead_bridge()
        rule = self.sdk.rules.get(operation)
        if rule is not None:
            if rule.get("hang"):
                self.sdk.hung_event(operation).set()
                await asyncio.Event().wait()
            error = rule.get("exc")
            if error is not None and int(rule.get("times", 1)) > 0:  # type: ignore[arg-type]
                rule["times"] = int(rule["times"]) - 1  # type: ignore[arg-type]
                if rule.get("arrived"):
                    self.calls.append(call)
                raise error  # type: ignore[misc]
        self.calls.append(call)

    async def _agent_unary(self, method: str, message: dict[str, object]) -> object:
        """RPC cru. Sem roteiro (`prompt_context_script`), responde como a bridge 1.5.3: o método não existe."""
        run_id = str(message.get("runId") or "")
        self.sdk.unary_calls.append((method, run_id))
        if method != "GetPromptContextUsage" or run_id not in self.sdk.prompt_contexts:
            raise NotFoundError(f"unimplemented: {method}")
        return copy.deepcopy(self.sdk.prompt_contexts[run_id])

    async def get_run(self, run_id: str, options: object = None) -> FakeRun:
        """Uma visão NOVA da run (o `RunSnapshot` do SDK), nunca o objeto em memória da run velha."""
        run = self.sdk.find_run(run_id)
        await self.enter("get_run", ("get_run", run.agent_id if run is not None else "", run_id))
        self.sdk.get_run_options.append(options)
        if run is None:
            raise NotFoundError(f"run not found: {run_id}")
        run._plan()
        return run._view(self)

    async def list_runs(
        self,
        agent_id: str,
        options: object = None,
        *,
        runtime: str | None = None,
        cwd: str | None = None,
        cursor: str | None = None,
        limit: int | None = None,
        api_key: str | None = None,
    ) -> FakeListResult:
        await self.enter("list_runs", ("list_runs", agent_id, ""))
        items: list[FakeRun] = []
        for run in self.sdk.runs:
            if run.agent_id == agent_id:
                run._plan()
                items.append(run._view(self))
        return FakeListResult(items)

    async def observe_run(self, run_id: str, *, after_offset: str | None = None) -> AsyncIterator[RunStreamEvent]:
        run = self.sdk.find_run(run_id)
        if run is None:
            await self.enter("observe", ("observe", "", run_id))
            raise NotFoundError(f"run not found: {run_id}")
        async for event in run._view(self)._replay(after_offset, observed=True):
            yield event


class _Bridge:
    def __init__(self, client: FakeClient) -> None:
        self.client = client

    async def __aenter__(self) -> FakeClient:
        return self.client

    async def __aexit__(self, *_args: object) -> None:
        self.client.closed = True


class FakeSdk:
    """Uma ponte por `workspace`, como `AsyncClient.launch_bridge`. `clients[cwd]` guarda o cliente vivo."""

    def __init__(self) -> None:
        self.clients: dict[str, FakeClient] = {}
        self.local: list[_Options] = []
        self.count = 0
        self.launches = 0
        self.launch_delay = 0.0
        self.runs: list[FakeRun] = []
        self.default_script: dict[str, object] = {}
        self.rules: dict[str, dict[str, object]] = {}
        self.hung: dict[str, threading.Event] = {}
        # Os agentes criados e reabertos, em ordem (o semeado e o antigo ficam visíveis).
        self.agents: list[FakeAgent] = []
        # Estado que sobrevive ao `restart_process`: `saved` (conversa gravada), `cloud`, `prompts`, `runs`.
        self.agent_state: dict[str, dict[str, object]] = {}
        self.cloud = False  # `True`: os agentes novos são de nuvem (`bc-N`)
        self.strict_resume = False  # `True`: `resume` de id desconhecido levanta `AgentNotFoundError`
        self.max_prompt_chars: int | None = None  # com valor, `send` acima dele levanta `BadRequestError`
        self.capabilities: set[str] = {"stream", "wait", "cancel", "conversation"}
        self.missing: set[str] = set()  # métodos que não existem (`without`)
        self.orphan_status = "cancelled"  # o que `get_run` mostra de uma run sem dono: cancelled, running ou expired
        self.reconcile_on_resume = False  # `True`: a bridge só fecha a órfã quando o agente é reaberto (`resume`)
        self.observed: list[tuple[str, str | None]] = []  # (run_id, after_offset) de cada `observe`
        self.get_run_options: list[object] = []  # as `options` de cada `get_run` que chegou à ponte (o produto manda `runtime`/`cwd`)
        self.summary: dict[str, object] = {}
        self.summarize_script()
        self.prompt_contexts: dict[str, object] = {}
        self.unary_calls: list[tuple[str, str]] = []  # (método, run_id) de cada `_agent_unary`

    def prompt_context_script(self, run_id: str, payload: object) -> None:
        """O que `GetPromptContextUsage` responde para essa run."""
        self.prompt_contexts[run_id] = payload

    def hung_event(self, operation: str) -> threading.Event:
        return self.hung.setdefault(operation, threading.Event())

    def state_of(self, agent_id: str) -> dict[str, object]:
        return self.agent_state.setdefault(agent_id, {"saved": False, "cloud": agent_id.startswith("bc-"), "prompts": [], "runs": 0})

    def find_run(self, run_id: str) -> FakeRun | None:
        return next((run for run in self.runs if run.id == run_id), None)

    def offset_of(self, run: FakeRun, index: int) -> str:
        """O offset do evento `index` do log da run (para o teste de `observe(after_offset=...)`)."""
        run._plan()
        return run.offsets[index]

    def script(self, **kwargs: object) -> None:
        """Como as runs abertas daqui em diante se comportam: `messages`, `wait`, `raises`, `hold`, `ignore_cancel`, `cancel_raises`, `usage_steps`, `events`."""
        self.default_script.update(kwargs)

    def summarize_script(
        self,
        *,
        text: str = "resumo",
        fallback: bool = False,
        failed: bool = False,
        hold: bool = False,
        raises: BaseException | None = None,
        wait: object | None = None,
    ) -> None:
        """Como as próximas runs de `summarize()` se comportam (volta ao padrão a cada chamada)."""
        self.summary = {"text": text, "fallback": fallback, "failed": failed, "hold": hold, "raises": raises, "wait": wait}

    def fail(self, operation: str, error: BaseException, *, arrived: bool = True, times: int = 1) -> None:
        """`operation` (`launch`, `create`, `send`, `resume`, `steer`, `cancel`, `get_run`, `list_runs`, `observe`, `summarize`) lança `error` `times` vezes."""
        self.rules[operation] = {"exc": error, "arrived": arrived, "times": times}

    def hang(self, operation: str) -> None:
        self.hung_event(operation).clear()
        self.rules[operation] = {"hang": True}

    def unhang(self, operation: str) -> None:
        self.rules.pop(operation, None)

    def kill_bridge(self, workspace: str) -> None:
        """A próxima chamada ao cliente desse `workspace` lança `NetworkError` com causa `ConnectError`."""
        client = self.clients.get(workspace)
        if client is not None:
            client.dead = True

    def enable(self, *operations: str) -> None:
        """Liga capacidades no `supports()` (`summarize`, `observe`, `get_run`, `fork`). O SDK real nunca as liga."""
        self.capabilities.update(operations)

    def disable(self, *operations: str) -> None:
        self.capabilities.difference_update(operations)

    def without(self, *names: str) -> None:
        """O método some (`observe`, `summarize`, `get_run`): `getattr(obj, nome, None)` dá `None`, como numa bridge antiga."""
        self.missing.update(names)

    def restart_process(self) -> None:
        """«O processo do produto caiu e subiu de novo»: os clientes fecham e morrem, a próxima ponte é um cliente novo,
        e as runs ainda não terminadas ficam sem dono. Agentes e runs (estado e log) sobrevivem. Sem `reconcile_on_resume`,
        a bridge já fecha as órfãs conforme `orphan_status`."""
        for client in self.clients.values():
            client.closed = True
            client.dead = True
        for run in self.runs:
            if run._finalized:
                continue
            run._plan()
            run.orphaned = True
            if not self.reconcile_on_resume:
                run._reconcile_orphan()

    def finish_run(self, run_id: str, status: str = "finished", result: RunResult | None = None) -> None:
        """Grava o estado terminal e o `result` no log, sem passar por `messages()`: a run acabou enquanto o processo
        estava fora. Vale para run ainda aberta; com `result`, o status é o dele."""
        run = self.find_run(run_id)
        if run is None:
            raise NotFoundError(f"run not found: {run_id}")
        if run._finalized:
            raise AssertionError(f"a run {run_id} já terminou")
        run._plan()
        outcome = result if result is not None else RunResult(status)
        outcome.id = outcome.id or run.id
        outcome.agent_id = outcome.agent_id or run.agent_id
        run.status = outcome.status
        run._forced = outcome
        run._close(outcome)
        try:
            run.release()
        except RuntimeError:  # o laço da run já fechou
            run._released.set()

    def module(self) -> types.ModuleType:
        sdk = self
        module = types.ModuleType("cursor_sdk")

        class AsyncClient:
            @staticmethod
            async def launch_bridge(workspace: str) -> _Bridge:
                sdk.launches += 1
                rule = sdk.rules.get("launch")
                if sdk.launch_delay:
                    await asyncio.sleep(sdk.launch_delay)
                if rule is not None:
                    if rule.get("hang"):
                        sdk.hung_event("launch").set()
                        await asyncio.Event().wait()
                    error = rule.get("exc")
                    if error is not None and int(rule.get("times", 1)) > 0:  # type: ignore[arg-type]
                        rule["times"] = int(rule["times"]) - 1  # type: ignore[arg-type]
                        raise error  # type: ignore[misc]
                client = sdk.clients.get(workspace)
                if client is None or client.dead:
                    client = FakeClient(sdk, workspace)
                    sdk.clients[workspace] = client
                return _Bridge(client)

        class AsyncAgent:
            @staticmethod
            async def resume(agent_id: str, options: _Options, client: FakeClient) -> FakeAgent:
                await client.enter("resume", ("resume", agent_id, ""))
                if sdk.strict_resume and agent_id not in sdk.agent_state:
                    raise AgentNotFoundError(f"agent not found: {agent_id}")
                state = sdk.state_of(agent_id)
                if sdk.reconcile_on_resume:
                    for run in sdk.runs:
                        if run.agent_id == agent_id:
                            run._reconcile_orphan()
                agent = FakeAgent(agent_id, client, options)
                agent.count = int(state["runs"])  # type: ignore[call-overload]
                sdk.agents.append(agent)
                return agent

        def local_options(**kwargs: object) -> _Options:
            options = _Options(**kwargs)
            sdk.local.append(options)
            return options

        module.AsyncClient = AsyncClient  # type: ignore[attr-defined]
        module.AsyncAgent = AsyncAgent  # type: ignore[attr-defined]
        module.AgentOptions = _Options  # type: ignore[attr-defined]
        module.LocalAgentOptions = local_options  # type: ignore[attr-defined]
        module.SendOptions = _Options  # type: ignore[attr-defined]
        module.CustomTool = _Options  # type: ignore[attr-defined]
        module.RunResult = RunResult  # type: ignore[attr-defined]
        module.sum_token_usage = sum_token_usage  # type: ignore[attr-defined]
        for item in (
            TokenUsage,
            SDKUsageMessage,
            SDKSummaryMessage,
            SDKStatusMessage,
            TurnEndedUpdate,
            SummaryStartedUpdate,
            SummaryCompletedUpdate,
            TextDeltaUpdate,
            RunStreamEvent,
            CursorAgentError,
            AuthenticationError,
            PermissionDeniedError,
            RateLimitError,
            AgentBusyError,
            NetworkError,
            APITimeoutError,
            UnsupportedRunOperationError,
            ConfigurationError,
            BadRequestError,
            NotFoundError,
            AgentNotFoundError,
        ):
            setattr(module, item.__name__, item)
        return module


def install(monkeypatch: pytest.MonkeyPatch) -> FakeSdk:
    sdk = FakeSdk()
    monkeypatch.setitem(__import__("sys").modules, "cursor_sdk", sdk.module())
    return sdk
