"""Um `claude_agent_sdk` falso para os testes do `ClaudePort`: sem rede, sem binário, só registro.

Os nomes das classes de mensagem e de bloco são os do SDK real: o mapeamento puro as reconhece pelo nome.

Capacidades da `chat-completo` (todas desligadas por padrão: os testes de hoje não notam):

- `FakeClaudeSdk.auto_uuids = True`: `uuid` por mensagem, `AssistantMessage.user_message_uuid`, `session_id` do cliente e uma
  transcrição por sessão (`transcripts`). O `UserMessage` do prompt só volta no fluxo com `extra_args={"replay-user-messages": None}`.
- `fork_session`, `resume_session_at` e `resume_drops_turn` em `connect()` (só com transcrição, isto é, com `auto_uuids`).
- `rewind_files(uuid)`; com `FakeClaudeSdk.checkpoints = CheckpointStore()` e `enable_file_checkpointing=True` ele restaura
  os arquivos de verdade (o plano `FileWrite(path, text)` os escreve). Sem o armazém só registra a chamada.
"""

from __future__ import annotations

import asyncio
import threading
import types
from collections.abc import AsyncIterator, Iterable
from dataclasses import dataclass, field, replace
from pathlib import Path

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
    uuid: str | None = None
    user_message_uuid: str | None = None
    user_message_uuids: list[str] | None = None
    session_id: str | None = None
    message_id: str | None = None


@dataclass
class UserMessage:
    content: object
    uuid: str | None = None
    parent_tool_use_id: str | None = None
    tool_use_result: dict[str, object] | None = None
    origin: object | None = None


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
    uuid: str | None = None
    user_message_uuid: str | None = None
    user_message_uuids: list[str] | None = None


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


class CLIConnectionError(ClaudeSDKError):
    """Como o real: o cliente não está conectado."""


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


class FileWrite:
    """Item de plano: escreve o arquivo no disco real (em `tmp_path`), como a ferramenta de edição do Claude. Não vai ao fluxo."""

    def __init__(self, path: str, text: str) -> None:
        self.path = path
        self.text = text


@dataclass
class Entry:
    """Uma linha da transcrição de uma sessão: `turn` é o `uuid` do prompt do turno a que ela pertence."""

    uuid: str
    role: str
    text: str
    turn: str


class CheckpointStore:
    """O estado dos arquivos por `uuid` de mensagem do usuário: `snapshot` antes do turno, `restore` no `rewind_files`.

    Só `pathlib` sobre as pastas da sessão (`cwd` e `add_dirs`): sem rede, sem subprocesso. O `uuid` do turno só existe com
    `FakeClaudeSdk.auto_uuids`; sem ele o `query()` não tira snapshot.
    """

    def __init__(self) -> None:
        self.snapshots: dict[str, tuple[list[Path], dict[Path, bytes]]] = {}
        self.restored: dict[str, list[Path]] = {}

    @staticmethod
    def _files(roots: Iterable[Path]) -> dict[Path, bytes]:
        found: dict[Path, bytes] = {}
        for root in roots:
            if root.is_dir():
                for item in sorted(root.rglob("*")):
                    if item.is_file():
                        found[item] = item.read_bytes()
        return found

    def snapshot(self, uuid: str, roots: Iterable[Path]) -> None:
        folders = list(roots)
        self.snapshots[uuid] = (folders, self._files(folders))

    def restore(self, uuid: str) -> list[Path]:
        """Devolve ao conteúdo do snapshot o que mudou e apaga o que nasceu depois dele; devolve o que tocou."""
        folders, before = self.snapshots[uuid]
        touched: list[Path] = []
        now = self._files(folders)
        for item, content in before.items():
            if now.get(item) != content:
                item.parent.mkdir(parents=True, exist_ok=True)
                item.write_bytes(content)
                touched.append(item)
        for item in now:
            if item not in before:
                item.unlink()
                touched.append(item)
        self.restored[uuid] = touched
        return touched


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
        # `session_id`: a de `options.session_id` (abrir) ou `options.resume` (retomar); `s` sem nenhuma.
        self.session_id: str = getattr(options, "session_id", None) or getattr(options, "resume", None) or "s"
        self.forked_from: str | None = None
        self.user_uuids: list[str] = []  # o `uuid` do prompt de cada `query()` (só com `auto_uuids`)
        self.rewound: list[str] = []
        self._turn_uuid: str | None = None
        self._turn_prompt = ""

    async def connect(self, prompt: object = None) -> None:
        resume = getattr(self.options, "resume", None)
        if self.sdk.missing_binary:
            raise CLINotFoundError("Claude Code not found")
        if resume is not None and self.sdk.sessions is not None and resume not in self.sdk.sessions:
            raise ProcessError("Command failed", exit_code=1, stderr=f"No conversation found with session ID: {resume}")
        if resume is not None and self.sdk.auto_uuids:
            self._resume_transcript(str(resume))
        self.connected = True
        self.calls.append(("connect", ""))

    def _resume_transcript(self, resume: str) -> None:
        """`fork_session`, `resume_session_at` e `resume_drops_turn` sobre a transcrição da sessão retomada."""
        sdk = self.sdk
        entries = sdk.transcripts.setdefault(resume, [])
        cut = getattr(self.options, "resume_session_at", None)
        if cut is not None:
            position = next((index for index, entry in enumerate(entries) if entry.uuid == cut), None)
            if position is None:
                raise ProcessError("Command failed", exit_code=1, stderr=f"No message found with message.uuid of: {cut}")
            dropped = getattr(self.options, "resume_drops_turn", None)
            if dropped is not None:
                stray = [entry for entry in entries[position + 1 :] if entry.turn != dropped]
                if stray:
                    raise ProcessError(
                        "Command failed",
                        exit_code=1,
                        stderr=f"Resume rejected by --resume-drops-turn: entry {stray[0].uuid} is not part of turn {dropped}",
                    )
            entries = entries[: position + 1]
        if getattr(self.options, "fork_session", False):
            self.session_id = sdk.next_session()
            self.forked_from = resume
            sdk.transcripts[self.session_id] = list(entries)  # a cópia; a original fica como estava
        else:
            sdk.transcripts[resume] = list(entries)  # sem fork, o corte vale para a própria sessão

    async def query(self, prompt: str, session_id: str = "default") -> None:
        if self.query_hold is not None:
            self.querying.set()
            while not self.query_hold.event.is_set():
                await asyncio.sleep(0.005)
        if self.query_error is not None:
            raise self.query_error
        if self.sdk.auto_uuids:
            self._turn_uuid = self.sdk.next_uuid()
            self._turn_prompt = prompt
            self.user_uuids.append(self._turn_uuid)
            self.sdk.transcripts.setdefault(self.session_id, []).append(Entry(self._turn_uuid, "user", prompt, self._turn_uuid))
            store = self.sdk.checkpoints
            if store is not None and getattr(self.options, "enable_file_checkpointing", False):
                store.snapshot(self._turn_uuid, self._roots())
        self.calls.append(("query", prompt))

    def _roots(self) -> list[Path]:
        roots = [getattr(self.options, "cwd", None), *(getattr(self.options, "add_dirs", None) or [])]
        return [Path(str(root)) for root in roots if root]

    async def rewind_files(self, user_message_id: str) -> None:
        """Como o real: exige conexão e `enable_file_checkpointing`; com o armazém ligado, restaura os arquivos."""
        self.calls.append(("rewind_files", user_message_id))
        if not self.connected:
            raise CLIConnectionError("Not connected. Call connect() first.")
        if self.sdk.rewind_error is not None:
            raise self.sdk.rewind_error
        if not getattr(self.options, "enable_file_checkpointing", False):
            raise ClaudeSDKError("File checkpointing is not enabled")
        store = self.sdk.checkpoints
        if store is not None:
            if user_message_id not in store.snapshots:
                raise ClaudeSDKError(f"No file checkpoint found for message: {user_message_id}")
            store.restore(user_message_id)
        self.rewound.append(user_message_id)
        self.sdk.rewinds.append(user_message_id)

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
        if self.sdk.auto_uuids and self._turn_uuid is not None and "replay-user-messages" in (getattr(self.options, "extra_args", None) or {}):
            yield UserMessage(self._turn_prompt, uuid=self._turn_uuid)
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
            elif isinstance(item, FileWrite):
                target = Path(item.path)
                if not target.is_absolute():
                    target = Path(str(getattr(self.options, "cwd", None) or ".")) / target
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(item.text, encoding="utf-8")
            else:
                yield self._stamped(item)

    def _stamped(self, item: object) -> object:
        """Com `auto_uuids`, carimba o `uuid` (e o do prompt que o turno responde) no que o plano não trouxer."""
        sdk = self.sdk
        if not sdk.auto_uuids or not isinstance(item, (AssistantMessage, ResultMessage)):
            return item
        changes: dict[str, object] = {}
        if item.uuid is None:
            changes["uuid"] = sdk.next_uuid()
        if item.user_message_uuid is None:
            changes["user_message_uuid"] = self._turn_uuid
        if isinstance(item, AssistantMessage):
            if item.session_id is None:
                changes["session_id"] = self.session_id
        elif item.session_id == "s":
            changes["session_id"] = self.session_id
        stamped = replace(item, **changes)
        if isinstance(stamped, AssistantMessage):
            text = "".join(block.text for block in stamped.content if isinstance(block, TextBlock))
            sdk.transcripts.setdefault(self.session_id, []).append(Entry(str(stamped.uuid), "assistant", text, str(self._turn_uuid)))
        return stamped


class FakeClaudeSdk:
    """`clients` guarda cada `ClaudeSDKClient` criado, na ordem. `plan` roteiriza os turnos do próximo cliente."""

    def __init__(self) -> None:
        self.clients: list[FakeClaudeClient] = []
        self.plans: list[list[list[object]]] = []
        self.missing_binary = False
        # `None`: qualquer sessão existe. Um conjunto: só essas aceitam `resume`.
        self.sessions: set[str] | None = None
        # Desligado por padrão: com `True` o cliente carimba `uuid`, mantém a transcrição por sessão e entende o fork.
        self.auto_uuids = False
        self.transcripts: dict[str, list[Entry]] = {}
        self.checkpoints: CheckpointStore | None = None
        self.rewind_error: Exception | None = None
        self.rewinds: list[str] = []
        self._uuids = 0
        self._sessions = 0

    def next_uuid(self) -> str:
        self._uuids += 1
        return f"uuid-{self._uuids:04d}"

    def next_session(self) -> str:
        self._sessions += 1
        return f"session-fork-{self._sessions}"

    def plan(self, *turns: list[object]) -> None:
        self.plans.append([list(turn) for turn in turns])

    def take_plan(self) -> list[list[object]]:
        return self.plans.pop(0) if self.plans else []

    def module(self) -> types.ModuleType:
        sdk = self
        module = types.ModuleType("claude_agent_sdk")

        class ClaudeAgentOptions:
            # Os padrões do SDK real, só na leitura (`kwargs` guarda apenas o que o produto passou); o resto dá `None`.
            _DEFAULTS = {
                "fork_session": lambda: False,
                "enable_file_checkpointing": lambda: False,
                "resume_session_at": lambda: None,
                "resume_drops_turn": lambda: None,
                "extra_args": dict,
            }

            def __init__(self, **kwargs: object) -> None:
                self.kwargs = kwargs

            def __getattr__(self, name: str) -> object:
                try:
                    return self.__dict__["kwargs"][name]
                except KeyError:
                    factory = self._DEFAULTS.get(name)
                    return factory() if factory is not None else None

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
            CLIConnectionError,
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
