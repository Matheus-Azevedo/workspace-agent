"""Adaptador do cursor-sdk. O import acontece só ao abrir uma run."""

from __future__ import annotations

import asyncio
import threading

from workspace_agent.domain import AgentGone, RunLine
from workspace_agent.runs import Opened, RunRequest

SDK_NAME = "cursor-sdk"
RUNTIME = "local"


class RunStartError(Exception):
    pass


def slot_for(account: str, cwd: str) -> tuple[str, str]:
    return (account, cwd)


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
        return [RunLine("thinking", text=text if isinstance(text, str) else "")]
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


def _tool_lines(message: object) -> list[RunLine]:
    name = getattr(message, "name", "")
    state = getattr(message, "status", "")
    name = name if isinstance(name, str) else ""
    state = state if isinstance(state, str) else ""
    args = getattr(message, "args", None)
    if isinstance(args, dict):
        options = args.get("options")
        if isinstance(options, list) and all(isinstance(item, str) for item in options):
            prompt = args.get("prompt") if isinstance(args.get("prompt"), str) else ""
            if not prompt and isinstance(args.get("title"), str):
                prompt = args["title"]
            return [RunLine("question", text=prompt, extra={"options": list(options)})]
    target = _tool_target(args)
    extra = _tool_counts(getattr(message, "result", None))
    if name in {"generate_image", "image"}:
        return [RunLine("image", text="Gerou uma imagem", name=name, state=state)]
    return [RunLine("tool", text=target, name=name, state=state, extra=extra)]


def _tool_target(args: object) -> str:
    if not isinstance(args, dict):
        return ""
    for key in ("path", "file", "target", "query", "command"):
        value = args.get(key)
        if isinstance(value, str):
            return value
    return ""


def _tool_counts(result: object) -> dict[str, object]:
    if not isinstance(result, dict):
        return {}
    added = result.get("added")
    removed = result.get("removed")
    if isinstance(added, int) and isinstance(removed, int):
        return {"added": added, "removed": removed}
    return {}


class SdkPort:
    def __init__(self) -> None:
        self._loop: asyncio.AbstractEventLoop | None = None
        self._thread: threading.Thread | None = None
        self._lanes: dict[tuple[str, str], dict[str, object]] = {}
        self._current: tuple[str, str] | None = None
        self._agents: dict[str, object] = {}
        self._runs: dict[str, object] = {}
        self._inbox: dict[str, list[RunLine]] = {}
        self._readers: set[str] = set()
        self._lock = threading.Lock()

    def open(self, request: RunRequest) -> Opened:
        self._ensure_slot(slot_for(request.account, request.cwd))
        agent_id, run_id = self._call(self._open(request))
        return Opened(agent_id, run_id)

    def send(self, agent_id: str, prompt: str) -> str:
        return self._call(self._send(agent_id, prompt))

    def resume(self, request: RunRequest) -> str:
        self._ensure_slot(slot_for(request.account, request.cwd))
        return self._call(self._resume(request))

    def live(self, agent_id: str) -> bool:
        return agent_id in self._agents

    def steer(self, agent_id: str, run_id: str, text: str) -> bool:
        del agent_id
        try:
            return bool(self._call(self._steer(run_id, text)))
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
            future = asyncio.run_coroutine_threadsafe(self._leave(), loop)
            future.result(timeout=10)
        else:
            loop.call_soon_threadsafe(loop.stop)
        if self._thread is not None:
            self._thread.join(timeout=5)
        self._loop = None
        self._thread = None
        self._lanes = {}
        self._current = None

    def _ensure_slot(self, slot: tuple[str, str]) -> None:
        self._ensure_loop()
        if slot in self._lanes:
            self._current = slot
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

    def _client(self) -> object | None:
        if self._current is None:
            return None
        lane = self._lanes.get(self._current)
        if lane is None:
            return None
        return lane.get("client")

    async def _launch(self, account: str, workspace: str) -> None:
        from cursor_sdk import AsyncClient

        slot = (account, workspace)
        try:
            bridge = await AsyncClient.launch_bridge(workspace=workspace)
            client = await bridge.__aenter__()
        except Exception as exc:
            raise RunStartError from exc
        self._lanes[slot] = {"bridge": bridge, "client": client}
        self._current = slot

    async def _open(self, request: RunRequest) -> tuple[str, str]:
        from cursor_sdk import LocalAgentOptions

        client = self._client()
        if client is None:
            raise RunStartError
        kwargs: dict[str, object] = {
            "model": request.model,
            "api_key": request.api_key,
            "local": LocalAgentOptions(cwd=request.cwd),
        }
        if request.mode == "plan":
            kwargs["mode"] = "plan"
        agent = await client.agents.create(**kwargs)  # type: ignore[attr-defined]
        run = await agent.send(request.prompt)
        agent_id = agent.agent_id
        self._agents[agent_id] = agent
        self._runs[run.id] = run
        self._arm(run.id)
        return agent_id, run.id

    async def _send(self, agent_id: str, prompt: str) -> str:
        agent = self._agents.get(agent_id)
        if agent is None:
            raise RunStartError
        run = await agent.send(prompt)  # type: ignore[attr-defined]
        self._runs[run.id] = run
        self._arm(run.id)
        return run.id

    async def _resume(self, request: RunRequest) -> str:
        from cursor_sdk import AsyncAgent

        client = self._client()
        if client is None:
            raise RunStartError
        try:
            agent = await AsyncAgent.resume(request.agent_id, client=client)
        except Exception as exc:
            if type(exc).__name__ in {"AgentNotFoundError", "NotFoundError"}:
                raise AgentGone() from exc
            raise
        run = await agent.send(request.prompt)
        self._agents[agent.agent_id] = agent
        self._runs[run.id] = run
        self._arm(run.id)
        return run.id

    async def _steer(self, run_id: str, text: str) -> bool:
        run = self._runs.get(run_id)
        if run is None:
            return False
        supports = getattr(run, "supports", None)
        if callable(supports) and not supports("steer"):
            return False
        try:
            outcome = await run.steer(text)  # type: ignore[attr-defined]
        except Exception:
            return False
        if outcome == "complete_delivered":
            return True
        if type(outcome).__name__ == "SteerQueued":
            queued = getattr(outcome, "run", None)
            queued_id = getattr(queued, "id", None)
            if queued is not None and isinstance(queued_id, str):
                self._runs[queued_id] = queued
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
                bucket.extend(lines_from_message(message))
            state = getattr(run, "status", "")
            if not isinstance(state, str) or state in {"", "running"}:
                state = "finished"
        except Exception:
            state = "error"
        bucket.append(RunLine("status", state=state))

    async def _pull(self, run_id: str) -> list[RunLine]:
        if run_id not in self._runs:
            raise RunStartError
        self._arm(run_id)
        await asyncio.sleep(0)
        bucket = self._inbox.setdefault(run_id, [])
        lines = list(bucket)
        bucket.clear()
        return lines

    async def _cancel(self, run_id: str) -> None:
        run = self._runs.get(run_id)
        if run is None:
            raise RunStartError
        if run.supports("cancel") and run.status == "running":  # type: ignore[attr-defined]
            await run.cancel()  # type: ignore[attr-defined]

    async def _leave(self) -> None:
        for lane in list(self._lanes.values()):
            bridge = lane.get("bridge")
            if bridge is not None:
                await bridge.__aexit__(None, None, None)  # type: ignore[attr-defined]
        self._lanes.clear()
        loop = self._loop
        if loop is not None:
            loop.stop()
