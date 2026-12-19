"""Um `cursor_sdk` falso para os testes do `SdkPort`: sem rede, sem ponte, só registro."""

from __future__ import annotations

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


class FakeRun:
    def __init__(self, run_id: str, agent: "FakeAgent") -> None:
        self.id = run_id
        self.agent = agent
        self.status = "running"
        self.steered: list[str] = []

    async def messages(self) -> AsyncIterator[object]:
        self.status = "finished"
        return
        yield  # pragma: no cover

    async def steer(self, text: str) -> str:
        self.steered.append(text)
        self.agent.client.calls.append(("steer", self.agent.agent_id, text))
        return "complete_delivered"


class FakeAgent:
    def __init__(self, agent_id: str, client: "FakeClient", options: _Options) -> None:
        self.agent_id = agent_id
        self.client = client
        self.options = options
        self.count = 0

    async def send(self, prompt: str, _options: object) -> FakeRun:
        self.count += 1
        self.client.calls.append(("send", self.agent_id, prompt))
        return FakeRun(f"{self.agent_id}-run-{self.count}", self)


class _Agents:
    def __init__(self, client: "FakeClient") -> None:
        self.client = client

    async def create(self, options: _Options) -> FakeAgent:
        self.client.sdk.count += 1
        agent = FakeAgent(f"agent-{self.client.sdk.count}", self.client, options)
        self.client.calls.append(("create", agent.agent_id, ""))
        return agent


class FakeClient:
    def __init__(self, sdk: "FakeSdk", workspace: str) -> None:
        self.sdk = sdk
        self.workspace = workspace
        self.calls: list[tuple[str, str, str]] = []
        self.agents = _Agents(self)
        self.closed = False


class _Bridge:
    def __init__(self, client: FakeClient) -> None:
        self.client = client

    async def __aenter__(self) -> FakeClient:
        return self.client

    async def __aexit__(self, *_args: object) -> None:
        self.client.closed = True


class FakeSdk:
    """Uma ponte por `workspace`, como `AsyncClient.launch_bridge`. `clients[cwd]` guarda o cliente."""

    def __init__(self) -> None:
        self.clients: dict[str, FakeClient] = {}
        self.local: list[_Options] = []
        self.count = 0

    def module(self) -> types.ModuleType:
        sdk = self
        module = types.ModuleType("cursor_sdk")

        class AsyncClient:
            @staticmethod
            async def launch_bridge(workspace: str) -> _Bridge:
                client = sdk.clients.setdefault(workspace, FakeClient(sdk, workspace))
                return _Bridge(client)

        class AsyncAgent:
            @staticmethod
            async def resume(agent_id: str, options: _Options, client: FakeClient) -> FakeAgent:
                client.calls.append(("resume", agent_id, ""))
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
        return module


def install(monkeypatch: pytest.MonkeyPatch) -> FakeSdk:
    sdk = FakeSdk()
    monkeypatch.setitem(__import__("sys").modules, "cursor_sdk", sdk.module())
    return sdk
