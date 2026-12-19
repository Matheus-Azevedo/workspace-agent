"""Um `claude_agent_sdk` falso para os testes do `ClaudePort`: sem rede, sem binário, só registro.

Os nomes das classes de mensagem e de bloco são os do SDK real: o mapeamento puro as reconhece pelo nome.
"""

from __future__ import annotations

import asyncio
import threading
import types
from collections.abc import AsyncIterator
from dataclasses import dataclass, field

import pytest


@dataclass
class TextBlock:
    text: str


@dataclass
class ThinkingBlock:
    thinking: str
    signature: str = ""


@dataclass
class ToolUseBlock:
    id: str
    name: str
    input: dict[str, object] = field(default_factory=dict)


@dataclass
class ToolResultBlock:
    tool_use_id: str
    content: object = None
    is_error: bool | None = None


@dataclass
class AssistantMessage:
    content: list[object]
    model: str = "claude-fake"


@dataclass
class UserMessage:
    content: object


@dataclass
class SystemMessage:
    subtype: str = "init"
    data: dict[str, object] = field(default_factory=dict)


@dataclass
class StreamEvent:
    event: dict[str, object]
    uuid: str = "u"
    session_id: str = "s"
    parent_tool_use_id: str | None = None


@dataclass
class ResultMessage:
    is_error: bool = False
    subtype: str = "success"
    session_id: str = "s"
    total_cost_usd: float | None = 0.10
    usage: dict[str, object] | None = field(default_factory=lambda: {"input_tokens": 1000, "output_tokens": 10})


@dataclass
class PermissionResultAllow:
    updated_input: dict[str, object] | None = None
    behavior: str = "allow"


@dataclass
class PermissionResultDeny:
    message: str = ""
    interrupt: bool = False
    behavior: str = "deny"


@dataclass
class SdkMcpTool:
    name: str
    description: str
    input_schema: object
    handler: object


class ClaudeSDKError(Exception):
    pass


class CLINotFoundError(ClaudeSDKError):
    pass


class ProcessError(ClaudeSDKError):
    """Como o real: o texto da exceção carrega o `stderr`."""

    def __init__(self, message: str, exit_code: int | None = None, stderr: str | None = None) -> None:
        self.exit_code = exit_code
        self.stderr = stderr
        super().__init__(f"{message}\nError output: {stderr}" if stderr else message)


def text_delta(text: str) -> StreamEvent:
    return StreamEvent({"type": "content_block_delta", "index": 0, "delta": {"type": "text_delta", "text": text}})


def done(**kwargs: object) -> ResultMessage:
    return ResultMessage(**kwargs)  # type: ignore[arg-type]


class Hold:
    """Segura a resposta até o teste liberar (ou até o `interrupt`)."""

    def __init__(self, on_interrupt: list[object] | None = None) -> None:
        self.event = threading.Event()
        # O que o fluxo ainda entrega quando o `interrupt` chega (por exemplo, o `ResultMessage` do turno abortado).
        self.on_interrupt: list[object] = list(on_interrupt or [])

    def release(self) -> None:
        self.event.set()


class Ask:
    """O SDK chamando `can_use_tool` no meio da resposta; guarda o resultado para o teste."""

    def __init__(self, tool: str, tool_input: dict[str, object]) -> None:
        self.tool = tool
        self.tool_input = tool_input
        self.result: object = None


class FakeClaudeClient:
    def __init__(self, sdk: "FakeClaudeSdk", options: object) -> None:
        self.sdk = sdk
        self.options = options
        self.calls: list[tuple[str, str]] = []
        self.connected = False
        self.interrupted = False
        self.turns: list[list[object]] = sdk.take_plan()
        self.asked = 0
        self.query_error: Exception | None = None
        # `query()` fica parado até o teste liberar (o pedido «no ar»); `querying` avisa que ele chegou.
        self.query_hold: Hold | None = None
        self.querying = threading.Event()
        self.receives = 0
        self.set_error: Exception | None = None

    async def connect(self, prompt: object = None) -> None:
        resume = getattr(self.options, "resume", None)
        if self.sdk.missing_binary:
            raise CLINotFoundError("Claude Code not found")
        if resume is not None and self.sdk.sessions is not None and resume not in self.sdk.sessions:
            raise ProcessError("Command failed", exit_code=1, stderr=f"No conversation found with session ID: {resume}")
        self.connected = True
        self.calls.append(("connect", ""))

    async def query(self, prompt: str, session_id: str = "default") -> None:
        if self.query_hold is not None:
            self.querying.set()
            while not self.query_hold.event.is_set():
                await asyncio.sleep(0.005)
        if self.query_error is not None:
            raise self.query_error
        self.calls.append(("query", prompt))

    async def set_permission_mode(self, mode: str) -> None:
        if self.set_error is not None:
            raise self.set_error
        self.calls.append(("set_permission_mode", mode))

    async def set_model(self, model: str | None = None) -> None:
        if self.set_error is not None:
            raise self.set_error
        self.calls.append(("set_model", str(model)))

    async def interrupt(self) -> None:
        self.calls.append(("interrupt", ""))
        self.interrupted = True

    async def disconnect(self) -> None:
        self.connected = False
        self.calls.append(("disconnect", ""))

    async def receive_response(self) -> AsyncIterator[object]:
        self.receives += 1
        turn = self.turns.pop(0) if self.turns else [AssistantMessage([TextBlock("pronto")]), done()]
        for item in turn:
            if isinstance(item, Hold):
                while not item.event.is_set() and not self.interrupted:
                    await asyncio.sleep(0.005)
                if self.interrupted:
                    self.interrupted = False
                    for late in item.on_interrupt:
                        yield late
                    return
            elif isinstance(item, Ask):
                self.asked += 1
                callback = getattr(self.options, "can_use_tool")
                item.result = await callback(item.tool, item.tool_input, None)
            elif isinstance(item, BaseException):
                raise item
            else:
                yield item


class FakeClaudeSdk:
    """`clients` guarda cada `ClaudeSDKClient` criado, na ordem. `plan` roteiriza os turnos do próximo cliente."""

    def __init__(self) -> None:
        self.clients: list[FakeClaudeClient] = []
        self.plans: list[list[list[object]]] = []
        self.missing_binary = False
        # `None`: qualquer sessão existe. Um conjunto: só essas aceitam `resume`.
        self.sessions: set[str] | None = None

    def plan(self, *turns: list[object]) -> None:
        self.plans.append([list(turn) for turn in turns])

    def take_plan(self) -> list[list[object]]:
        return self.plans.pop(0) if self.plans else []

    def module(self) -> types.ModuleType:
        sdk = self
        module = types.ModuleType("claude_agent_sdk")

        class ClaudeAgentOptions:
            def __init__(self, **kwargs: object) -> None:
                self.kwargs = kwargs

            def __getattr__(self, name: str) -> object:
                try:
                    return self.__dict__["kwargs"][name]
                except KeyError:
                    return None

        class ClaudeSDKClient(FakeClaudeClient):
            def __init__(self, options: object = None) -> None:
                super().__init__(sdk, options)
                sdk.clients.append(self)

        def tool(name: str, description: str, input_schema: object):
            def wrap(handler: object) -> SdkMcpTool:
                return SdkMcpTool(name, description, input_schema, handler)

            return wrap

        def create_sdk_mcp_server(name: str, version: str = "1.0.0", tools: list[SdkMcpTool] | None = None) -> dict[str, object]:
            return {"type": "sdk", "name": name, "instance": {"version": version, "tools": list(tools or [])}}

        module.tool = tool  # type: ignore[attr-defined]
        module.create_sdk_mcp_server = create_sdk_mcp_server  # type: ignore[attr-defined]
        module.ClaudeAgentOptions = ClaudeAgentOptions  # type: ignore[attr-defined]
        module.ClaudeSDKClient = ClaudeSDKClient  # type: ignore[attr-defined]
        for item in (
            CLINotFoundError,
            ClaudeSDKError,
            ProcessError,
            PermissionResultAllow,
            PermissionResultDeny,
            TextBlock,
            ThinkingBlock,
            ToolUseBlock,
            ToolResultBlock,
            AssistantMessage,
            UserMessage,
            SystemMessage,
            StreamEvent,
            ResultMessage,
        ):
            setattr(module, item.__name__, item)
        return module


def install(monkeypatch: pytest.MonkeyPatch) -> FakeClaudeSdk:
    sdk = FakeClaudeSdk()
    monkeypatch.setitem(__import__("sys").modules, "claude_agent_sdk", sdk.module())
    return sdk
