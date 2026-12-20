"""Um `cursor_sdk` falso para os testes do `SdkPort`: sem rede, sem ponte, só registro.

Além do registro, o fake injeta o que o SDK real faz de ruim, sem rede:

- `script(...)`: como as próximas runs se comportam (`messages`, `wait`, `raises`, `hold`, `ignore_cancel`).
- `fail(op, exc, arrived=...)`: a operação lança `exc`; com `arrived`, a chamada ficou registrada antes.
- `hang(op)`: a operação nunca responde (só o prazo do chamador a interrompe). `hung[op]` é um `threading.Event`
  disparado quando a chamada entra na operação pendurada: o teste espera por ele em vez de dormir.
- `kill_bridge(workspace)`: a ponte morre; toda chamada ao cliente dela lança `NetworkError` (causa `ConnectError`).
- `launches`: quantas vezes `launch_bridge` foi chamado.
"""

from __future__ import annotations

import asyncio
import threading
import types
from collections.abc import AsyncIterator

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


class ConnectError(Exception):
    """O `httpx.ConnectError`: a chamada nem chegou à ponte."""


class RunResult:
    """Os campos de `cursor_sdk.RunResult` que o processo lê."""

    def __init__(
        self,
        status: str,
        message: str | None = None,
        code: str | None = None,
        request_id: str | None = None,
    ) -> None:
        self.status = status
        self.error_message = message
        self.error_code = code
        self.request_id = request_id


def dead_bridge() -> NetworkError:
    error = NetworkError("a ponte caiu")
    error.__cause__ = ConnectError("recusada")
    return error


class FakeRun:
    def __init__(self, run_id: str, agent: "FakeAgent", script: dict[str, object]) -> None:
        self.id = run_id
        self.agent = agent
        self.script = script
        self.status = "running"
        self.steered: list[str] = []
        self.cancels = 0
        self.cancelled = False
        self._loop = asyncio.get_running_loop()
        self._released = asyncio.Event()
        agent.client.sdk.runs.append(self)

    def release(self) -> None:
        """Deixa a run segurada (`hold`) terminar, de qualquer thread."""
        self._loop.call_soon_threadsafe(self._released.set)

    def supports(self, operation: str) -> bool:
        return operation in {"stream", "wait", "cancel", "conversation"}

    def _final(self) -> str:
        outcome = self.script.get("wait")
        if isinstance(outcome, RunResult):
            return outcome.status
        return "cancelled" if self.cancelled else "finished"

    async def messages(self) -> AsyncIterator[object]:
        for message in self.script.get("messages") or ():  # type: ignore[union-attr]
            yield message
        raised = self.script.get("raises")
        if isinstance(raised, BaseException):
            self.status = "error"
            raise raised
        if self.script.get("hold"):
            await self._released.wait()
        self.status = self._final()

    async def wait(self) -> RunResult:
        outcome = self.script.get("wait")
        if outcome == "hang":
            await asyncio.Event().wait()
        if isinstance(outcome, RunResult):
            return outcome
        return RunResult("cancelled" if self.cancelled else "finished")

    async def cancel(self) -> None:
        await self.agent.client.enter("cancel", ("cancel", self.agent.agent_id, self.id))
        self.cancels += 1
        if self.script.get("ignore_cancel"):
            return
        raised = self.script.get("cancel_raises")
        if isinstance(raised, BaseException):
            # A run acabou entre a conferência e o `CancelRun`: termina e o SDK recusa o cancelar.
            self.cancelled = True
            self._released.set()
            raise raised
        self.cancelled = True
        self._released.set()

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

    async def send(self, prompt: str, _options: object) -> FakeRun:
        await self.client.enter("send", ("send", self.agent_id, prompt))
        self.count += 1
        return FakeRun(f"{self.agent_id}-run-{self.count}", self, dict(self.client.sdk.default_script))


class _Agents:
    def __init__(self, client: "FakeClient") -> None:
        self.client = client

    async def create(self, options: _Options) -> FakeAgent:
        agent_id = f"agent-{self.client.sdk.count + 1}"
        await self.client.enter("create", ("create", agent_id, ""))
        self.client.sdk.count += 1
        return FakeAgent(agent_id, self.client, options)


class FakeClient:
    def __init__(self, sdk: "FakeSdk", workspace: str) -> None:
        self.sdk = sdk
        self.workspace = workspace
        self.calls: list[tuple[str, str, str]] = []
        self.agents = _Agents(self)
        self.closed = False
        self.dead = False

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

    def hung_event(self, operation: str) -> threading.Event:
        return self.hung.setdefault(operation, threading.Event())

    def script(self, **kwargs: object) -> None:
        """Como as runs abertas daqui em diante se comportam: `messages`, `wait`, `raises`, `hold`, `ignore_cancel`, `cancel_raises`."""
        self.default_script.update(kwargs)

    def fail(self, operation: str, error: BaseException, *, arrived: bool = True, times: int = 1) -> None:
        """`operation` (`launch`, `create`, `send`, `resume`, `steer`, `cancel`) lança `error` `times` vezes."""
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
                return FakeAgent(agent_id, client, options)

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
        for error in (
            CursorAgentError,
            AuthenticationError,
            PermissionDeniedError,
            RateLimitError,
            AgentBusyError,
            NetworkError,
            APITimeoutError,
            UnsupportedRunOperationError,
        ):
            setattr(module, error.__name__, error)
        return module


def install(monkeypatch: pytest.MonkeyPatch) -> FakeSdk:
    sdk = FakeSdk()
    monkeypatch.setitem(__import__("sys").modules, "cursor_sdk", sdk.module())
    return sdk
