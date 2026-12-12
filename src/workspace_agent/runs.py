"""Caso de uso da run local. O domínio não vê a chave nem o SDK."""

from __future__ import annotations

import json
import threading
from collections.abc import Callable

from pathlib import Path

from workspace_agent.chat import (
    ACCOUNT_URL,
    EMPTY,
    MODES,
    NOTICE_EMPTY,
    NOTICE_LIMIT,
    PLACEHOLDER,
    REFUSED,
    SEARCH,
    SPENDING_URL,
    chip_label,
    decide_model,
    is_composer,
    model_identity,
    model_rows,
    thread_view,
)
from workspace_agent.commands import expand_command, listed_commands
from workspace_agent.copy_store import read_conversations
from workspace_agent.domain import AgentGone, Catalog, KeyGate, LocalRun, RunBoard, RunLine

IsDir = Callable[[str], bool]
ReadKey = Callable[[], str | None]
ReadModel = Callable[[], object]


class RunRequest:
    def __init__(self, api_key: str, cwd: str, prompt: str) -> None:
        self.api_key = api_key
        self.cwd = cwd
        self.prompt = prompt
        self.model: object = "auto"
        self.cloud = None
        self.account = ""
        self.agent_id = ""
        self.mode = ""


class Opened:
    def __init__(self, agent_id: str, run_id: str) -> None:
        self.agent_id = agent_id
        self.run_id = run_id


class Outcome:
    def __init__(self, status: int, body: str, content_type: str) -> None:
        self.status = status
        self.body = body
        self.content_type = content_type


def _line_from_json(raw: object) -> RunLine | None:
    if not isinstance(raw, dict):
        return None
    kind = raw.get("kind")
    if not isinstance(kind, str):
        return None
    text = raw.get("text") if isinstance(raw.get("text"), str) else ""
    name = raw.get("name") if isinstance(raw.get("name"), str) else ""
    state = raw.get("state") if isinstance(raw.get("state"), str) else ""
    if raw.get("mark") == "Direcionamento":
        state = "steer"
    extra = raw.get("extra") if isinstance(raw.get("extra"), dict) else {}
    hidden = {"key", "secret", "token", "api_key", "apiKey"}
    clean = {str(key): value for key, value in extra.items() if str(key) not in hidden}
    return RunLine(kind, text, name, state, clean)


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
    payload: dict[str, object]
    if line.kind == "assistant":
        payload = {"kind": "assistant", "text": line.text}
    elif line.kind == "user":
        payload = {"kind": "user", "text": line.text}
        if line.state == "steer":
            payload["mark"] = "Direcionamento"
    elif line.kind == "tool":
        payload = {"kind": "tool", "name": line.name, "state": line.state}
        added = line.extra.get("added")
        removed = line.extra.get("removed")
        if isinstance(added, int) and isinstance(removed, int):
            payload["added"] = added
            payload["removed"] = removed
    elif line.kind == "thinking":
        payload = {"kind": "thinking", "text": line.text}
    elif line.kind == "plan":
        payload = {"kind": "plan", "name": line.name, "text": line.text, "state": line.state}
    elif line.kind == "question":
        options = line.extra.get("options")
        payload = {
            "kind": "question",
            "text": line.text,
            "options": list(options) if isinstance(options, list) else [],
        }
    elif line.kind == "image":
        payload = {"kind": "image", "text": line.text or "Gerou uma imagem"}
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
        self.read_account = lambda: ""
        self.read_period = lambda: None
        self.read_models = lambda: []
        self.save_model = None
        self.notice: str | None = None
        self.notice_hidden = False
        self._model_override: object | None = None
        self._focus: dict[tuple[str, str], str] = {}
        self._drafts = 0
        self._refused = ""
        self._error = ""
        self.composer_fallback = "composer-2"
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
        if self.board.any_running():
            return _text(409, "Já existe uma run.")
        key = self.read_key()
        if key is None:
            return _text(409, "Sem chave gravada, uma run local não começa.")
        prepared, blocked = self._prepare_model()
        if blocked:
            return _text(403, NOTICE_EMPTY)
        request = RunRequest(key, folder.path, self._for_agent(folder.path, prompt))
        request.model = prepared
        request.account = self.read_account() or ""
        request.mode = self._sdk_mode(self._next_mode())
        try:
            opened = self.port.open(request)  # type: ignore[attr-defined]
        except Exception:
            return _text(502, "A run não começou.")
        item = self.board.record(opened.agent_id, opened.run_id, "running", folder_name.strip())
        item.account = request.account
        item.mode = self._next_mode()
        item.title = prompt.strip()[:48]
        item.lines.append(RunLine("user", text=prompt.strip()))
        self._focus[self.scope()] = item.agent_id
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
                if not item.agent_id.startswith("draft-")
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
            return self._steer(agent_id, active, prompt)
        prepared, blocked = self._prepare_model()
        if blocked:
            return _text(403, NOTICE_EMPTY)
        folder = next((item.folder for item in self.board.listed() if item.agent_id == agent_id), "")
        owned = next((item for item in self.board.listed() if item.agent_id == agent_id), None)
        try:
            run_id = self._continue(agent_id, prompt, prepared, owned)
        except AgentGone:
            return _text(404, "O agente salvo não foi encontrado.")
        except Exception:
            return _text(502, "A run não começou.")
        item = self.board.record(agent_id, run_id, "running", folder)
        if owned is not None:
            item.account = owned.account
            item.mode = owned.mode
            item.title = owned.title
            item.tab_open = owned.tab_open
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

    def restore(self, path: Path) -> None:
        for raw in read_conversations(path):
            agent_id = raw.get("agentId")
            if not isinstance(agent_id, str) or not agent_id:
                continue
            run_id = raw.get("runId")
            if not isinstance(run_id, str) or not run_id:
                run_id = agent_id
            status = raw.get("status") if isinstance(raw.get("status"), str) else "finished"
            if status == "running":
                status = "finished"
            folder = raw.get("folder") if isinstance(raw.get("folder"), str) else ""
            account = raw.get("account") if isinstance(raw.get("account"), str) else ""
            item = LocalRun(agent_id, run_id, status, folder, account)
            title = raw.get("title")
            item.title = title if isinstance(title, str) and title else agent_id
            item.tab_open = raw.get("open") is not False
            mode = raw.get("mode")
            item.mode = mode if isinstance(mode, str) and mode else "Agente"
            model_id = raw.get("model")
            item.model_id = model_id if isinstance(model_id, str) else ""
            thread = raw.get("thread")
            if isinstance(thread, list):
                for line in thread:
                    parsed = _line_from_json(line)
                    if parsed is not None:
                        item.lines.append(parsed)
            self.board.hold(item)

    def drop_account(self, account_id: str) -> None:
        self.board.drop_account(account_id)
        self._focus = {key: value for key, value in self._focus.items() if key[1] != account_id}

    def scope(self) -> tuple[str, str]:
        folder = ""
        chosen = self.catalog.chosen
        if isinstance(chosen, str):
            for item in self.catalog.list():
                if item.name == chosen or item.path == chosen:
                    folder = item.name
                    break
        return folder, self.read_account() or ""

    def editor_document(self) -> dict[str, object]:
        folder, account = self.scope()
        items = [
            item
            for item in self.board.listed()
            if item.folder == folder and item.account == account
        ]
        focus = self._focused(items)
        opened = [item for item in items if item.tab_open]
        history = [
            {
                "id": item.agent_id,
                "title": item.title or "Novo chat",
                "folder": item.folder,
                "account": item.account,
                "open": item.tab_open,
            }
            for item in items
        ]
        tabs = [item for item in history if item["open"]]
        lines = self.board.thread(focus.agent_id) if focus is not None else []
        status = focus.status if focus is not None else "idle"
        view = thread_view(lines, status)
        prepared, blocked = self._prepare_model()
        models = list(self.read_models() or [])
        notice = self._notice(blocked)
        return {
            "folder": folder,
            "account": account,
            "empty": not opened,
            "emptyText": EMPTY,
            "tabs": tabs,
            "history": history,
            "mode": focus.mode if focus is not None else "Agente",
            "modes": [{"name": name, "detail": detail} for name, detail in MODES],
            "model": chip_label(prepared, models),
            "modelId": model_identity(prepared) or "auto",
            "models": model_rows(models, prepared),
            "search": SEARCH,
            "placeholder": PLACEHOLDER,
            "header": view["header"],
            "steps": view["steps"],
            "threadHtml": view["html"],
            "sendLabel": view["sendLabel"],
            "working": status == "running",
            "notice": notice,
            "refused": self._refused,
            "error": self._error,
        }

    def editor_act(self, action: dict[str, object]) -> dict[str, object]:
        self._refused = ""
        self._error = ""
        kind = action.get("action")
        if kind == "new":
            self._new_tab()
        elif kind == "close":
            self._close_tab(str(action.get("id") or ""))
        elif kind == "open":
            self._reopen(str(action.get("id") or ""))
        elif kind == "select":
            self._select_tab(str(action.get("id") or ""))
        elif kind == "mode":
            self._set_mode(str(action.get("mode") or ""))
        elif kind == "model":
            self._set_model(str(action.get("id") or "auto"))
        elif kind == "dismiss":
            self.notice_hidden = True
        elif kind == "send":
            self._editor_send(str(action.get("text") or ""))
        elif kind == "stop":
            self._editor_stop()
        elif kind == "answer":
            self._answer(str(action.get("option") or ""), str(action.get("other") or ""))
        elif kind == "skip":
            self._skip_question()
        return self.editor_document()

    def _steer(self, agent_id: str, active: LocalRun, prompt: str) -> Outcome:
        steer = getattr(self.port, "steer", None)
        if steer is None:
            return _text(409, "Já existe uma run.")
        try:
            accepted = steer(agent_id, active.run_id, self._for_agent(self._path_of(agent_id), prompt))
        except Exception:
            return _text(502, "A run não começou.")
        if not accepted:
            return _text(422, REFUSED)
        active.lines.append(RunLine("user", text=prompt.strip(), state="steer"))
        return _json(
            200,
            {"agentId": agent_id, "runId": active.run_id, "status": "running"},
        )

    def _continue(self, agent_id: str, prompt: str, model: object, owned: LocalRun | None) -> str:
        folder_path = self._path_of(agent_id)
        expanded = self._for_agent(folder_path, prompt)
        if self._should_resume(agent_id):
            key = self.read_key() or ""
            request = RunRequest(key, folder_path, expanded)
            request.model = model
            request.account = owned.account if owned is not None else self.read_account() or ""
            request.agent_id = agent_id
            request.mode = self._sdk_mode(owned.mode if owned is not None else "Agente")
            return self.port.resume(request)  # type: ignore[attr-defined]
        return self.port.send(agent_id, expanded)  # type: ignore[attr-defined]

    def _should_resume(self, agent_id: str) -> bool:
        if getattr(self.port, "resume", None) is None:
            return False
        live = getattr(self.port, "live", None)
        if live is None:
            return False
        return not live(agent_id)

    def _prepare_model(self) -> tuple[object, bool]:
        choice = self._model_override if self._model_override is not None else self.read_model()
        model, notice, blocked = decide_model(choice, self.read_period(), self._composer_id())
        if notice == NOTICE_LIMIT and not self.notice_hidden:
            self.notice = notice
        elif notice == NOTICE_EMPTY:
            self.notice = notice
        return model, blocked

    def _composer_id(self) -> str:
        for model in self.read_models() or []:
            ident = getattr(model, "id", "")
            name = getattr(model, "display_name", "")
            if isinstance(ident, str) and is_composer(ident):
                return ident
            if isinstance(name, str) and name.lower().startswith("composer"):
                return ident if isinstance(ident, str) and ident else name
        return self.composer_fallback

    def _notice(self, blocked: bool) -> dict[str, str] | None:
        if self.notice_hidden and not blocked:
            return None
        if self.notice == NOTICE_EMPTY or blocked:
            return {"text": NOTICE_EMPTY, "href": ACCOUNT_URL, "link": "Abrir a conta"}
        if self.notice == NOTICE_LIMIT and not self.notice_hidden:
            return {"text": NOTICE_LIMIT, "href": SPENDING_URL, "link": "Mais uso"}
        return None

    def _focused(self, items: list[LocalRun] | None = None) -> LocalRun | None:
        folder, account = self.scope()
        if items is None:
            items = [
                item
                for item in self.board.listed()
                if item.folder == folder and item.account == account
            ]
        focus_id = self._focus.get((folder, account), "")
        found = next((item for item in items if item.agent_id == focus_id and item.tab_open), None)
        if found is not None:
            return found
        opened = [item for item in items if item.tab_open]
        if not opened:
            return None
        self._focus[(folder, account)] = opened[-1].agent_id
        return opened[-1]

    def _new_tab(self) -> None:
        folder, account = self.scope()
        self._drafts += 1
        agent_id = f"draft-{self._drafts}"
        item = LocalRun(agent_id, agent_id, "idle", folder, account)
        item.title = "Novo chat"
        self.board.hold(item)
        self._focus[(folder, account)] = agent_id

    def _close_tab(self, agent_id: str) -> None:
        for item in self.board.listed():
            if item.agent_id == agent_id:
                item.tab_open = False
        folder, account = self.scope()
        if self._focus.get((folder, account)) == agent_id:
            self._focus.pop((folder, account), None)

    def _reopen(self, agent_id: str) -> None:
        folder, account = self.scope()
        for item in self.board.listed():
            if item.agent_id == agent_id and item.folder == folder and item.account == account:
                item.tab_open = True
                self._focus[(folder, account)] = agent_id

    def _select_tab(self, agent_id: str) -> None:
        folder, account = self.scope()
        if any(item.agent_id == agent_id and item.tab_open for item in self.board.listed()):
            self._focus[(folder, account)] = agent_id

    def _set_mode(self, mode: str) -> None:
        names = {name for name, _detail in MODES}
        if mode not in names:
            return
        item = self._focused()
        if item is not None:
            item.mode = mode

    def _set_model(self, model_id: str) -> None:
        choice: object = "auto" if model_id in {"", "auto"} else model_id
        model, notice, blocked = decide_model(choice, self.read_period(), self._composer_id())
        if notice == NOTICE_LIMIT:
            self.notice_hidden = False
            self.notice = notice
            choice = model
        elif blocked:
            self.notice_hidden = False
            self.notice = NOTICE_EMPTY
        else:
            self.notice = None
            self.notice_hidden = False
        self._model_override = choice
        save = self.save_model
        if save is not None:
            save(choice)
        item = self._focused()
        if item is not None:
            ident = model_identity(choice)
            item.model_id = ident or "auto"

    def _editor_send(self, text: str) -> None:
        folder, account = self.scope()
        focus = self._focused()
        if focus is None or focus.agent_id.startswith("draft-"):
            outcome = self.create(folder, text)
            self._keep(outcome)
            if outcome.status == 201 and focus is not None and focus.agent_id.startswith("draft-"):
                self.board.drop_agent(focus.agent_id)
            return
        outcome = self.send(focus.agent_id, text)
        self._keep(outcome)

    def _editor_stop(self) -> None:
        focus = self._focused()
        if focus is None:
            return
        active = self.board.active(focus.agent_id)
        if active is None:
            return
        outcome = self.cancel(focus.agent_id, active.run_id)
        self._keep(outcome)

    def _answer(self, option: str, other: str) -> None:
        focus = self._focused()
        if focus is None:
            return
        chosen = other.strip() if option == "outro" else option.strip()
        if not chosen:
            return
        if focus.status == "running":
            self._keep(self.send(focus.agent_id, chosen))
            self._mark_question(focus.agent_id, chosen)
            return
        target = next(
            (item for item in self.board.listed() if item.agent_id == focus.agent_id),
            focus,
        )
        target.lines.append(RunLine("user", text=chosen))
        self._mark_question(focus.agent_id, chosen)

    def _mark_question(self, agent_id: str, chosen: str) -> None:
        for line in self.board.thread(agent_id):
            if line.kind == "question" and line.state not in {"answered", "skipped"}:
                line.state = "answered"
                line.extra["chosen"] = chosen
                break

    def _skip_question(self) -> None:
        focus = self._focused()
        if focus is None:
            return
        for line in self.board.thread(focus.agent_id):
            if line.kind == "question" and line.state not in {"answered", "skipped"}:
                line.state = "skipped"
                break

    def _keep(self, outcome: Outcome) -> None:
        if outcome.body == REFUSED:
            self._refused = REFUSED
        elif outcome.status >= 400:
            self._error = outcome.body

    def _next_mode(self) -> str:
        focus = self._focused()
        if focus is None:
            return "Agente"
        return focus.mode or "Agente"

    def _sdk_mode(self, mode: str) -> str:
        if mode == "Plan":
            return "plan"
        return ""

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
