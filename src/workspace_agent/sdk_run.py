"""Adaptador do cursor-sdk. O import acontece só ao abrir uma run."""

from __future__ import annotations

import asyncio
import threading
from collections.abc import Callable

from workspace_agent.domain import AgentGone, RunLine
from workspace_agent.questions import Questions, parse_items
from workspace_agent.runs import Opened, RunRequest

SDK_NAME = "cursor-sdk"
RUNTIME = "local"
SKILL_TOOL = "read_skill"
QUESTION_TOOL = "ask_question"
_OWN = {SKILL_TOOL, QUESTION_TOOL}
_TARGETS = ("path", "file", "target", "pattern", "globPattern", "query", "command", "url", "description", "toolName")


class RunStartError(Exception):
    pass


def slot_for(account: str, cwd: str) -> tuple[str, str]:
    return (account, cwd)


def _local_options(factory: Callable[..., object], request: RunRequest, tools: dict[str, object]) -> object:
    """`cwd` é a raiz principal (escopa o armazém do agente); `dirs`, as outras raízes, sem repetir."""
    dirs = [item for item in dict.fromkeys(request.dirs) if item and item != request.cwd]
    return factory(cwd=request.cwd, dirs=dirs or None, custom_tools=tools)


def lines_from_message(message: object) -> list[RunLine]:
    kind = getattr(message, "type", None)
    if kind == "assistant":
        content = getattr(getattr(message, "message", None), "content", ()) or ()
        lines: list[RunLine] = []
        for block in content:
            if getattr(block, "type", None) == "text":
                text = getattr(block, "text", "")
                if isinstance(text, str) and text:
                    lines.append(RunLine("assistant", text=text))
        return lines
    if kind == "thinking":
        text = getattr(message, "text", "")
        duration = getattr(message, "thinking_duration_ms", None)
        extra = {"ms": duration} if isinstance(duration, int) else {}
        return [RunLine("thinking", text=text if isinstance(text, str) else "", extra=extra)]
    if kind == "task":
        text = getattr(message, "text", "")
        status = getattr(message, "status", "")
        return [
            RunLine(
                "plan",
                text=text if isinstance(text, str) else "",
                state=status if isinstance(status, str) else "",
            )
        ]
    if kind == "tool_call":
        return _tool_lines(message)
    return []


def lines_from_delta(update: object) -> list[RunLine]:
    """Pedacos do on_delta: texto e pensamento entram no fio antes da mensagem completa."""
    kind = getattr(update, "type", None)
    if kind == "text-delta":
        text = getattr(update, "text", "")
        if isinstance(text, str) and text:
            return [RunLine("assistant", text=text, delta=True)]
        return []
    if kind == "thinking-delta":
        text = getattr(update, "text", "")
        if isinstance(text, str) and text:
            return [RunLine("thinking", text=text, delta=True)]
        return []
    if kind == "thinking-completed":
        duration = getattr(update, "thinking_duration_ms", None)
        if isinstance(duration, int):
            return [RunLine("thinking", text="", extra={"ms": duration})]
        return []
    return []


def _tool_lines(message: object) -> list[RunLine]:
    name = getattr(message, "name", "")
    state = getattr(message, "status", "")
    name = name if isinstance(name, str) else ""
    state = state if isinstance(state, str) else ""
    args = getattr(message, "args", None)
    result = getattr(message, "result", None)
    call = getattr(message, "call_id", "")
    call = call if isinstance(call, str) else ""
    own = name
    if name == "mcp" and isinstance(args, dict) and isinstance(args.get("toolName"), str):
        own = args["toolName"]
    if own.endswith(QUESTION_TOOL):
        return []
    if own.endswith(SKILL_TOOL):
        inner = args.get("args") if isinstance(args, dict) and isinstance(args.get("args"), dict) else args
        skill = inner.get("name") if isinstance(inner, dict) and isinstance(inner.get("name"), str) else ""
        return [RunLine("tool", text=skill, name="skill", state=state, extra={"call": call} if call else {})]
    if isinstance(args, dict):
        options = args.get("options")
        if isinstance(options, list) and all(isinstance(item, str) for item in options):
            prompt = args.get("prompt") if isinstance(args.get("prompt"), str) else ""
            if not prompt and isinstance(args.get("title"), str):
                prompt = args["title"]
            return [RunLine("question", text=prompt, extra={"options": list(options)})]
    failed = state == "error" or (isinstance(result, dict) and result.get("status") == "error")
    value = result.get("value") if isinstance(result, dict) and isinstance(result.get("value"), dict) else {}
    extra: dict[str, object] = {"call": call} if call else {}
    if name in {"generateImage", "generate_image", "image"} and not failed:
        path = value.get("filePath") or (args.get("filePath") if isinstance(args, dict) else "")
        description = args.get("description") if isinstance(args, dict) else ""
        if isinstance(path, str) and path:
            extra["path"] = path
        return [RunLine("image", text=description if isinstance(description, str) else "", name=name, state=state, extra=extra)]
    if name == "createPlan" and isinstance(args, dict) and isinstance(args.get("plan"), str):
        return [RunLine("plan", text=args["plan"], name=name, state=state, extra=extra)]
    if name == "updateTodos" and isinstance(args, dict) and isinstance(args.get("todos"), list):
        todos = [
            {"text": str(item.get("content") or ""), "state": str(item.get("status") or "pending")}
            for item in args["todos"]
            if isinstance(item, dict)
        ]
        return [RunLine("todos", name=name, state=state, extra={**extra, "todos": todos})]
    target = _tool_target(args)
    extra.update(_tool_counts(result))
    if name == "mcp" and isinstance(args, dict) and isinstance(args.get("providerIdentifier"), str):
        extra["server"] = args["providerIdentifier"]
    return [RunLine("tool", text=target, name=name, state="error" if failed else state, extra=extra)]


def _tool_target(args: object) -> str:
    if not isinstance(args, dict):
        return ""
    for key in _TARGETS:
        value = args.get(key)
        if isinstance(value, str) and value:
            return value
    return ""


def _tool_counts(result: object) -> dict[str, object]:
    if not isinstance(result, dict):
        return {}
    added = result.get("added")
    removed = result.get("removed")
    if isinstance(added, int) and isinstance(removed, int):
        return {"added": added, "removed": removed}
    value = result.get("value")
    if not isinstance(value, dict):
        return {}
    added = value.get("linesAdded")
    removed = value.get("linesRemoved")
    if isinstance(added, int) or isinstance(removed, int):
        return {"added": added if isinstance(added, int) else 0, "removed": removed if isinstance(removed, int) else 0}
    created = value.get("linesCreated")
    if isinstance(created, int):
        return {"added": created, "removed": 0}
    return {}


def _skill_description(skills: list[dict[str, str]]) -> str:
    listed = "\n".join(f"- {item['name']}: {item.get('summary') or ''}".rstrip() for item in skills)
    return (
        "Lê o SKILL.md de uma skill ligada nesta máquina. Quando o pedido combinar com a descrição "
        "de uma skill, chame com o nome dela antes de seguir e siga o que o arquivo diz. "
        "Sem nome, devolve a lista atual das skills ligadas.\n\nSkills ligadas:\n" + (listed or "- nenhuma")
    )


QUESTION_SCHEMA = {
    "type": "object",
    "properties": {
        "title": {"type": "string"},
        "questions": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "prompt": {"type": "string"},
                    "options": {"type": "array", "items": {"type": "string"}},
                    "allow_multiple": {"type": "boolean"},
                },
                "required": ["prompt", "options"],
            },
        },
    },
    "required": ["questions"],
}


class SdkPort:
    def __init__(self) -> None:
        self._loop: asyncio.AbstractEventLoop | None = None
        self._thread: threading.Thread | None = None
        # Uma ponte por (conta, cwd). Cada chamada leva o slot dela: não há conta corrente compartilhada.
        self._lanes: dict[tuple[str, str], dict[str, object]] = {}
        self._agents: dict[str, object] = {}
        self._slots: dict[str, tuple[str, str]] = {}
        self._runs: dict[str, object] = {}
        self._inbox: dict[str, list[RunLine]] = {}
        self._readers: set[str] = set()
        self._streamed: dict[str, set[str]] = {}
        self._lock = threading.Lock()
        self._accounts: dict[str, str] = {}
        self.questions: Questions | None = None
        self.servers_for: Callable[[str], dict[str, dict[str, object]]] = lambda _account: {}
        self.skills_for: Callable[[], list[dict[str, str]]] = lambda: []
        self.read_skill: Callable[[str], str | None] = lambda _name: None
        # Chamado a cada linha nova no inbox: acorda quem espera o fio, sem poll.
        self.on_change: Callable[[], None] = lambda: None

    def open(self, request: RunRequest) -> Opened:
        slot = slot_for(request.account, request.cwd)
        self._ensure_slot(slot)
        agent_id, run_id = self._call(self._open(request, slot))
        return Opened(agent_id, run_id)

    def send(self, agent_id: str, prompt: str, mode: str = "") -> str:
        return self._call(self._send(agent_id, prompt, mode))

    def _tools(self, holder: dict[str, str]) -> dict[str, object]:
        """As ferramentas do processo: a skill ligada e a pergunta que segura a run."""
        from cursor_sdk import CustomTool

        def skill(args: object, _context: object) -> str:
            name = args.get("name") if isinstance(args, dict) else ""
            if not isinstance(name, str) or not name.strip():
                listed = self.skills_for()
                return "\n".join(f"- {item['name']}: {item.get('summary') or ''}" for item in listed) or "Nenhuma skill ligada."
            text = self.read_skill(name.strip())
            return text if text else f"A skill {name} não está ligada nesta máquina."

        def ask(args: object, _context: object) -> str:
            questions = self.questions
            title, items = parse_items(args)
            if questions is None or not items or not holder.get("agent"):
                return "A pergunta não chegou ao chat."
            question = questions.ask(holder["agent"], title, items)
            self.on_change()
            question.wait()
            return question.reply()

        return {
            SKILL_TOOL: CustomTool(
                execute=skill,
                description=_skill_description(self.skills_for()),
                input_schema={"type": "object", "properties": {"name": {"type": "string"}}},
            ),
            QUESTION_TOOL: CustomTool(
                execute=ask,
                description=(
                    "Faz à pessoa uma ou mais perguntas com alternativas no chat do editor e espera a "
                    "resposta. Use quando precisar que a pessoa escolha antes de seguir. A pessoa pode "
                    "escrever outra resposta ou pular."
                ),
                input_schema=QUESTION_SCHEMA,
            ),
        }

    def _servers(self, agent_id: str) -> dict[str, dict[str, object]] | None:
        account = self._accounts.get(agent_id, "")
        found = self.servers_for(account) if account else {}
        return found or None

    def resume(self, request: RunRequest) -> str:
        slot = slot_for(request.account, request.cwd)
        self._ensure_slot(slot)
        return self._call(self._resume(request, slot))

    def live(self, agent_id: str) -> bool:
        return agent_id in self._agents

    def steer(self, agent_id: str, run_id: str, text: str) -> bool | str:
        """Entrega o texto na run em curso.

        True — entrou na mesma run (`complete_delivered` ou fila sem run nova).
        str «followup» — a run não aceitou agora; o chamador deve mandar como
        continuação quando a run atual terminar.
        str (outro) — id da run nova quando o SDK enfileirou (`SteerQueued`).
        False — recusa real (sem método, conta, erro).
        """
        del agent_id
        try:
            return self._call(self._steer(run_id, text))
        except RunStartError:
            return False

    def pull(self, agent_id: str, run_id: str) -> list[RunLine]:
        del agent_id
        return self._call(self._pull(run_id))

    def cancel(self, agent_id: str, run_id: str) -> None:
        del agent_id
        self._call(self._cancel(run_id))

    def close(self) -> None:
        loop = self._loop
        if loop is None:
            return
        if self._lanes:
            # O laço para só depois de `_leave` devolver: parar dentro da corrotina deixava o future sem resultado.
            future = asyncio.run_coroutine_threadsafe(self._leave(), loop)
            try:
                future.result(timeout=10)
            except Exception:
                pass
        loop.call_soon_threadsafe(loop.stop)
        if self._thread is not None:
            self._thread.join(timeout=5)
        self._loop = None
        self._thread = None
        self._lanes = {}
        self._slots = {}

    def _ensure_slot(self, slot: tuple[str, str]) -> None:
        self._ensure_loop()
        if slot in self._lanes:
            return
        self._call(self._launch(slot[0], slot[1]))

    def _ensure_loop(self) -> None:
        with self._lock:
            if self._loop is not None:
                return
            ready = threading.Event()

            def runner() -> None:
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)
                self._loop = loop
                loop.call_soon(ready.set)
                loop.run_forever()

            self._thread = threading.Thread(target=runner, name="workspace-agent-sdk", daemon=True)
            self._thread.start()
            ready.wait()

    def _call(self, coro: object) -> object:
        loop = self._loop
        if loop is None:
            raise RunStartError
        future = asyncio.run_coroutine_threadsafe(coro, loop)  # type: ignore[arg-type]
        try:
            return future.result()
        except AgentGone:
            raise
        except RunStartError:
            raise
        except Exception as exc:
            raise RunStartError from exc

    def _client(self, slot: tuple[str, str]) -> object | None:
        lane = self._lanes.get(slot)
        if lane is None:
            return None
        return lane.get("client")

    async def _launch(self, account: str, workspace: str) -> None:
        from cursor_sdk import AsyncClient

        slot = (account, workspace)
        if slot in self._lanes:
            return
        try:
            bridge = await AsyncClient.launch_bridge(workspace=workspace)
            client = await bridge.__aenter__()
        except Exception as exc:
            raise RunStartError from exc
        self._lanes[slot] = {"bridge": bridge, "client": client}

    def _delta_pair(self) -> tuple[Callable[[object], None], Callable[[str], None]]:
        """on_delta pode disparar antes do send devolver o run_id; guarda os pedaços até ligar."""
        pending: list[RunLine] = []
        flags: set[str] = set()
        bound: dict[str, str] = {"id": ""}

        def on_delta(update: object) -> None:
            kind = getattr(update, "type", None)
            if kind == "text-delta":
                flags.add("assistant")
            elif kind in {"thinking-delta", "thinking-completed"}:
                flags.add("thinking")
            lines = lines_from_delta(update)
            if not lines:
                return
            run_id = bound["id"]
            if not run_id:
                pending.extend(lines)
                return
            self._streamed.setdefault(run_id, set()).update(flags)
            self._inbox.setdefault(run_id, []).extend(lines)
            self.on_change()

        def bind(run_id: str) -> None:
            bound["id"] = run_id
            if flags:
                self._streamed.setdefault(run_id, set()).update(flags)
            if pending:
                self._inbox.setdefault(run_id, []).extend(pending)
                pending.clear()
                self.on_change()

        return on_delta, bind

    async def _open(self, request: RunRequest, slot: tuple[str, str]) -> tuple[str, str]:
        from cursor_sdk import AgentOptions, LocalAgentOptions, SendOptions

        client = self._client(slot)
        if client is None:
            raise RunStartError
        holder: dict[str, str] = {"agent": ""}
        servers = self.servers_for(request.account) if request.account else {}
        options = AgentOptions(
            model=request.model,  # type: ignore[arg-type]
            api_key=request.api_key,
            local=_local_options(LocalAgentOptions, request, self._tools(holder)),
            mcp_servers=servers or None,
            mode="plan" if request.mode == "plan" else None,
        )
        agent = await client.agents.create(options)  # type: ignore[attr-defined]
        agent_id = agent.agent_id
        holder["agent"] = agent_id
        self._accounts[agent_id] = request.account
        self._slots[agent_id] = slot
        on_delta, bind = self._delta_pair()
        send = SendOptions(
            mcp_servers=servers or None,
            mode="plan" if request.mode == "plan" else None,
            on_delta=on_delta,
        )
        run = await agent.send(request.prompt, send)  # type: ignore[attr-defined]
        bind(run.id)
        self._agents[agent_id] = agent
        self._runs[run.id] = run
        self._arm(run.id)
        return agent_id, run.id

    async def _send(self, agent_id: str, prompt: str, mode: str = "") -> str:
        from cursor_sdk import SendOptions

        agent = self._agents.get(agent_id)
        if agent is None:
            raise RunStartError
        on_delta, bind = self._delta_pair()
        options = SendOptions(
            mcp_servers=self._servers(agent_id),
            mode=mode or None,
            on_delta=on_delta,
        )  # type: ignore[arg-type]
        run = await agent.send(prompt, options)  # type: ignore[attr-defined]
        bind(run.id)
        self._runs[run.id] = run
        self._arm(run.id)
        return run.id

    async def _resume(self, request: RunRequest, slot: tuple[str, str]) -> str:
        from cursor_sdk import AgentOptions, AsyncAgent, LocalAgentOptions, SendOptions

        client = self._client(slot)
        if client is None:
            raise RunStartError
        holder = {"agent": request.agent_id}
        servers = self.servers_for(request.account) if request.account else {}
        # Local send exige model explícito; sem ele o resume sobe e o send falha.
        options = AgentOptions(
            model=request.model,
            api_key=request.api_key or None,
            local=_local_options(LocalAgentOptions, request, self._tools(holder)),
            mcp_servers=servers or None,
            mode="plan" if request.mode == "plan" else None,
        )
        try:
            agent = await AsyncAgent.resume(request.agent_id, options, client=client)
        except Exception as exc:
            if type(exc).__name__ in {"AgentNotFoundError", "NotFoundError"}:
                raise AgentGone() from exc
            raise
        self._accounts[agent.agent_id] = request.account
        self._slots[agent.agent_id] = slot
        on_delta, bind = self._delta_pair()
        run = await agent.send(
            request.prompt,
            SendOptions(
                mcp_servers=servers or None,
                mode="plan" if request.mode == "plan" else None,
                on_delta=on_delta,
            ),  # type: ignore[arg-type]
        )
        bind(run.id)
        self._agents[agent.agent_id] = agent
        self._runs[run.id] = run
        self._arm(run.id)
        return run.id

    async def _steer(self, run_id: str, text: str) -> bool | str:
        run = self._runs.get(run_id)
        if run is None:
            return False
        # supports("steer") no cursor-sdk 1.5.x nunca inclui steer (só stream/wait/
        # cancel/conversation); o método existe e deve ser chamado mesmo assim.
        steer = getattr(run, "steer", None)
        if not callable(steer):
            return False
        try:
            outcome = await steer(text)
        except Exception:
            return False
        if outcome == "complete_delivered":
            return True
        if outcome == "revert_to_followup":
            return "followup"
        if type(outcome).__name__ == "SteerQueued":
            queued = getattr(outcome, "run", None)
            queued_id = getattr(queued, "id", None)
            if queued is not None and isinstance(queued_id, str):
                self._runs[queued_id] = queued
                self._arm(queued_id)
                return queued_id
            return True
        return False

    def _arm(self, run_id: str) -> None:
        if run_id in self._readers:
            return
        self._readers.add(run_id)
        asyncio.get_running_loop().create_task(self._read(run_id))

    async def _read(self, run_id: str) -> None:
        run = self._runs.get(run_id)
        bucket = self._inbox.setdefault(run_id, [])
        if run is None:
            bucket.append(RunLine("status", state="error"))
            return
        try:
            async for message in run.messages():  # type: ignore[attr-defined]
                kind = getattr(message, "type", None)
                streamed = self._streamed.get(run_id, set())
                # on_delta já mostrou o texto; messages() repetiria e gerava 1212 / dois "Pensou".
                if kind == "assistant" and "assistant" in streamed:
                    continue
                if kind == "thinking" and "thinking" in streamed:
                    duration = getattr(message, "thinking_duration_ms", None)
                    if isinstance(duration, int):
                        bucket.append(RunLine("thinking", text="", extra={"ms": duration}))
                        self.on_change()
                    continue
                fresh = lines_from_message(message)
                if fresh:
                    bucket.extend(fresh)
                    self.on_change()
            state = getattr(run, "status", "")
            if not isinstance(state, str) or state in {"", "running"}:
                state = "finished"
        except Exception:
            state = "error"
        bucket.append(RunLine("status", state=state))
        self._streamed.pop(run_id, None)
        self.on_change()

    async def _pull(self, run_id: str) -> list[RunLine]:
        if run_id not in self._runs:
            raise RunStartError
        self._arm(run_id)
        await asyncio.sleep(0)
        bucket = self._inbox.setdefault(run_id, [])
        lines = bucket[:]
        # on_delta pode vir de outra thread: tira só o que foi copiado.
        del bucket[: len(lines)]
        return lines

    async def _cancel(self, run_id: str) -> None:
        run = self._runs.get(run_id)
        if run is None:
            raise RunStartError
        if run.supports("cancel") and run.status == "running":  # type: ignore[attr-defined]
            await run.cancel()  # type: ignore[attr-defined]

    async def _leave(self) -> None:
        """Fecha a ponte de cada (conta, cwd). Uma ponte que falha ao sair não segura as outras."""
        for lane in list(self._lanes.values()):
            bridge = lane.get("bridge")
            if bridge is None:
                continue
            try:
                await bridge.__aexit__(None, None, None)  # type: ignore[attr-defined]
            except Exception:
                continue
        self._lanes.clear()
