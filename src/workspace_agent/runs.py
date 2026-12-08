"""Caso de uso da run local. O domínio não vê a chave nem o SDK."""

from __future__ import annotations

import json
import threading
from collections.abc import Callable

from workspace_agent.commands import expand_command, listed_commands
from workspace_agent.domain import Catalog, KeyGate, RunBoard, RunLine

IsDir = Callable[[str], bool]
ReadKey = Callable[[], str | None]
ReadModel = Callable[[], object]


class RunRequest:
    def __init__(self, api_key: str, cwd: str, prompt: str) -> None:
        self.api_key = api_key
        self.cwd = cwd
        self.prompt = prompt
        self.model = "auto"
        self.cloud = None


class Opened:
    def __init__(self, agent_id: str, run_id: str) -> None:
        self.agent_id = agent_id
        self.run_id = run_id


class Outcome:
    def __init__(self, status: int, body: str, content_type: str) -> None:
        self.status = status
        self.body = body
        self.content_type = content_type


def _text(status: int, body: str) -> Outcome:
    return Outcome(status, body, "text/plain; charset=utf-8")


def _json(status: int, payload: dict[str, object]) -> Outcome:
    return Outcome(status, json.dumps(payload, ensure_ascii=False), "application/json")


def coalesce(lines: list[RunLine]) -> list[RunLine]:
    merged: list[RunLine] = []
    for line in lines:
        if line.kind == "assistant" and line.text == "":
            continue
        previous = merged[-1] if merged else None
        if line.kind == "assistant" and previous is not None and previous.kind == "assistant":
            merged[-1] = RunLine("assistant", text=_join_answer(previous.text, line.text))
            continue
        merged.append(line)
    return merged


def _join_answer(previous: str, incoming: str) -> str:
    if incoming.startswith(previous):
        return incoming
    return previous + incoming


def render_line(line: RunLine) -> str:
    if line.kind == "assistant":
        payload: dict[str, str] = {"kind": "assistant", "text": line.text}
    elif line.kind == "user":
        payload = {"kind": "user", "text": line.text}
    elif line.kind == "tool":
        payload = {"kind": "tool", "name": line.name, "state": line.state}
    else:
        payload = {"kind": "status", "state": line.state}
    return json.dumps(payload, ensure_ascii=False)


class Runs:
    def __init__(
        self,
        catalog: Catalog,
        gate: KeyGate,
        read_key: ReadKey,
        is_dir: IsDir,
        port: object,
        read_model: ReadModel | None = None,
    ) -> None:
        self.catalog = catalog
        self.gate = gate
        self.read_key = read_key
        self.is_dir = is_dir
        self.port = port
        self.read_model = read_model if read_model is not None else (lambda: "auto")
        self.board = RunBoard()
        self._pulls = threading.Lock()

    def close(self) -> None:
        closer = getattr(self.port, "close", None)
        if closer is not None:
            closer()

    def list_folders(self) -> Outcome:
        payload = {
            "folders": [
                {"name": item.name, "path": item.path} for item in self.catalog.list()
            ]
        }
        return _json(200, payload)

    def list_commands(self, folder_name: str) -> Outcome:
        folder = self._folder(folder_name)
        if folder is None:
            return _text(404, "Essa pasta não está na lista.")
        if not self.is_dir(folder.path):
            return _text(404, "Essa pasta não existe.")
        payload = {
            "commands": [
                {"name": item.name, "description": item.description}
                for item in listed_commands(folder.path)
            ]
        }
        return _json(200, payload)

    def create(self, folder_name: str, prompt: str) -> Outcome:
        if not self.gate.allows_local_run():
            return _text(409, "Sem chave gravada, uma run local não começa.")
        if prompt.strip() == "":
            return _text(400, "Informe o prompt.")
        folder = next(
            (item for item in self.catalog.list() if item.name == folder_name.strip()),
            None,
        )
        if folder is None:
            return _text(404, "Essa pasta não está na lista.")
        if not self.is_dir(folder.path):
            return _text(404, "Essa pasta não existe.")
        key = self.read_key()
        if key is None:
            return _text(409, "Sem chave gravada, uma run local não começa.")
        request = RunRequest(key, folder.path, self._for_agent(folder.path, prompt))
        request.model = self.read_model()
        try:
            opened = self.port.open(request)  # type: ignore[attr-defined]
        except Exception:
            return _text(502, "A run não começou.")
        item = self.board.record(opened.agent_id, opened.run_id, "running", folder_name.strip())
        item.lines.append(RunLine("user", text=prompt.strip()))
        return _json(
            201,
            {"agentId": item.agent_id, "runId": item.run_id, "status": item.status},
        )

    def list_conversations(self) -> Outcome:
        payload = {
            "conversations": [
                {
                    "agentId": item.agent_id,
                    "runId": item.run_id,
                    "folder": item.folder,
                    "status": item.status,
                }
                for item in self.board.listed()
            ]
        }
        return _json(200, payload)

    def follow(self, agent_id: str, run_id: str) -> Outcome:
        item = self.board.get(agent_id, run_id)
        if item is None:
            return _text(404, "Essa run não existe.")
        if item.status == "running":
            with self._pulls:
                current = self.board.get(agent_id, run_id)
                if current is None:
                    return _text(404, "Essa run não existe.")
                item = current
                if item.status == "running":
                    try:
                        fresh = coalesce(list(self.port.pull(agent_id, run_id)))  # type: ignore[attr-defined]
                    except Exception:
                        return _text(502, "A run não começou.")
                    for line in fresh:
                        item.lines.append(line)
                        if line.kind == "status" and line.state:
                            item.status = line.state
                    if item.status != "running":
                        self.board.release(agent_id, run_id)
                    if not item.lines or item.lines[-1].kind != "status":
                        item.lines.append(RunLine("status", state=item.status))
        body = "\n".join(render_line(line) for line in self.board.thread(agent_id))
        if body:
            body += "\n"
        return _text(200, body)

    def send(self, agent_id: str, prompt: str) -> Outcome:
        if not self.board.knows(agent_id):
            return _text(404, "Essa run não existe.")
        if prompt.strip() == "":
            return _text(400, "Informe o prompt.")
        active = self.board.active(agent_id)
        if active is not None and active.status == "running":
            return _text(409, "Já existe uma run.")
        try:
            run_id = self.port.send(agent_id, self._for_agent(self._path_of(agent_id), prompt))  # type: ignore[attr-defined]
        except Exception:
            return _text(502, "A run não começou.")
        folder = next((item.folder for item in self.board.listed() if item.agent_id == agent_id), "")
        item = self.board.record(agent_id, run_id, "running", folder)
        item.lines.append(RunLine("user", text=prompt.strip()))
        return _json(
            201,
            {"agentId": item.agent_id, "runId": item.run_id, "status": item.status},
        )

    def cancel(self, agent_id: str, run_id: str) -> Outcome:
        item = self.board.get(agent_id, run_id)
        if item is None:
            return _text(404, "Essa run não existe.")
        if item.status != "running":
            return _text(409, "Essa run já não pode ser cancelada.")
        try:
            self.port.cancel(agent_id, run_id)  # type: ignore[attr-defined]
        except Exception:
            return _text(502, "A run não começou.")
        item.status = "cancelled"
        self.board.release(agent_id, run_id)
        item.lines.append(RunLine("status", state="cancelled"))
        return _json(200, {"status": "cancelled"})

    def _folder(self, folder_name: str):
        return next((item for item in self.catalog.list() if item.name == folder_name.strip()), None)

    def _path_of(self, agent_id: str) -> str:
        name = next((item.folder for item in self.board.listed() if item.agent_id == agent_id), "")
        folder = self._folder(name)
        if folder is None:
            return ""
        return folder.path

    def _for_agent(self, folder_path: str, prompt: str) -> str:
        if folder_path == "":
            return prompt.strip()
        return expand_command(folder_path, prompt)
