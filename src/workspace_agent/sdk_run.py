"""Adaptador do cursor-sdk. O import acontece só ao abrir uma run."""

from __future__ import annotations

import asyncio
import threading

from workspace_agent.domain import RunLine
from workspace_agent.runs import Opened, RunRequest

SDK_NAME = "cursor-sdk"
RUNTIME = "local"


class RunStartError(Exception):
    pass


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
    if kind == "tool_call":
        name = getattr(message, "name", "")
        state = getattr(message, "status", "")
        return [
            RunLine(
                "tool",
                name=name if isinstance(name, str) else "",
                state=state if isinstance(state, str) else "",
            )
        ]
    return []


class SdkPort:
    def __init__(self) -> None:
        self._loop: asyncio.AbstractEventLoop | None = None
        self._thread: threading.Thread | None = None
        self._bridge: object | None = None
        self._client: object | None = None
        self._agents: dict[str, object] = {}
        self._runs: dict[str, object] = {}
        self._lock = threading.Lock()

    def open(self, request: RunRequest) -> Opened:
        self._ensure(request.cwd)
        agent_id, run_id = self._call(self._open(request))
        return Opened(agent_id, run_id)

    def send(self, agent_id: str, prompt: str) -> str:
        return self._call(self._send(agent_id, prompt))

    def pull(self, agent_id: str, run_id: str) -> list[RunLine]:
        return self._call(self._pull(run_id))

    def cancel(self, agent_id: str, run_id: str) -> None:
        self._call(self._cancel(run_id))

    def close(self) -> None:
        loop = self._loop
        if loop is None or self._bridge is None:
            return
        future = asyncio.run_coroutine_threadsafe(self._leave(), loop)
        future.result(timeout=10)
        if self._thread is not None:
            self._thread.join(timeout=5)
        self._loop = None
        self._thread = None
        self._bridge = None
        self._client = None

    def _ensure(self, workspace: str) -> None:
        with self._lock:
            if self._loop is not None:
                return
            ready = threading.Event()
            holder: dict[str, object] = {}

            def runner() -> None:
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)
                self._loop = loop

                async def startup() -> None:
                    try:
                        from cursor_sdk import AsyncClient

                        bridge = await AsyncClient.launch_bridge(workspace=workspace)
                        holder["bridge"] = bridge
                        holder["client"] = await bridge.__aenter__()
                    except Exception as exc:
                        holder["error"] = exc
                    ready.set()

                loop.create_task(startup())
                loop.run_forever()

            self._thread = threading.Thread(target=runner, name="workspace-agent-sdk", daemon=True)
            self._thread.start()
            ready.wait()
            error = holder.get("error")
            if error is not None or "client" not in holder:
                loop = self._loop
                self._loop = None
                if loop is not None:
                    loop.call_soon_threadsafe(loop.stop)
                if self._thread is not None:
                    self._thread.join(timeout=5)
                    self._thread = None
                raise RunStartError
            self._bridge = holder["bridge"]
            self._client = holder["client"]

    def _call(self, coro: object) -> object:
        loop = self._loop
        if loop is None:
            raise RunStartError
        future = asyncio.run_coroutine_threadsafe(coro, loop)  # type: ignore[arg-type]
        try:
            return future.result()
        except RunStartError:
            raise
        except Exception as exc:
            raise RunStartError from exc

    async def _open(self, request: RunRequest) -> tuple[str, str]:
        from cursor_sdk import LocalAgentOptions

        client = self._client
        if client is None:
            raise RunStartError
        agent = await client.agents.create(  # type: ignore[attr-defined]
            model=request.model,
            api_key=request.api_key,
            local=LocalAgentOptions(cwd=request.cwd),
        )
        run = await agent.send(request.prompt)
        agent_id = agent.agent_id
        self._agents[agent_id] = agent
        self._runs[run.id] = run
        return agent_id, run.id

    async def _send(self, agent_id: str, prompt: str) -> str:
        agent = self._agents.get(agent_id)
        if agent is None:
            raise RunStartError
        run = await agent.send(prompt)  # type: ignore[attr-defined]
        self._runs[run.id] = run
        return run.id

    async def _pull(self, run_id: str) -> list[RunLine]:
        run = self._runs.get(run_id)
        if run is None:
            raise RunStartError
        lines: list[RunLine] = []
        async for message in run.messages():  # type: ignore[attr-defined]
            lines.extend(lines_from_message(message))
        result = await run.wait()  # type: ignore[attr-defined]
        lines.append(RunLine("status", state=result.status))
        return lines

    async def _cancel(self, run_id: str) -> None:
        run = self._runs.get(run_id)
        if run is None:
            raise RunStartError
        if run.supports("cancel") and run.status == "running":  # type: ignore[attr-defined]
            await run.cancel()  # type: ignore[attr-defined]

    async def _leave(self) -> None:
        bridge = self._bridge
        loop = self._loop
        if bridge is not None:
            await bridge.__aexit__(None, None, None)  # type: ignore[attr-defined]
        if loop is not None:
            loop.stop()
