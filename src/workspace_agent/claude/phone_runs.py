"""O celular num espaço Claude, quando a pessoa liga «Claude pelo celular» no Início (ADR-011).

Uma conversa tem um dono só. Aberta na janela, o pedido vai pela ponte ao processo que a extensão já abriu; fechada ou
nova, o runtime abre o Claude por uma run (`phone_process`). Aberta em outro lugar, o pedido é recusado: dois processos na
mesma conversa misturam as mensagens. Desligado, tudo o que escreve responde como em `ExtensionReadOnly`.
"""

from __future__ import annotations

import subprocess
import threading
import time
import uuid
from collections.abc import Callable
from datetime import datetime, timezone
from pathlib import Path

from workspace_agent.agent.run_types import Outcome, as_json, plain_text
from workspace_agent.agent.transcript import render_line
from workspace_agent.claude.bridge import ask
from workspace_agent.claude.extension_runs import NO_RUN, NOT_LISTED, ExtensionReadOnly
from workspace_agent.claude.extension_sessions import MAX_TITLE, Note, open_sessions, read_thread, scrub, session_root
from workspace_agent.claude.permission import PERMISSION_DONE, QUESTION_TOOL, answers_for, permission_of, question_of
from workspace_agent.claude.phone_process import NOT_STARTED, PhoneProcess, Popen, claude_env, command_for, not_ready
from workspace_agent.core.domain import EXTENSION_AGENT_PREFIX, RunLine, Scope

ELSEWHERE = "Esta conversa está aberta no computador sem ligação com o celular. Feche-a lá e envie de novo."
NO_PROMPT = "Informe o prompt."
NOT_RUNNING = "Essa run já não pode ser cancelada."
QUESTION_DONE = "Essa pergunta já foi respondida."
QUESTION_INCOMPLETE = "Responda todas as perguntas."
BAD_ANSWER = "O pedido chegou incompleto ou malformado."
DENIED = "A pessoa negou pelo celular."
SKIPPED = "A pessoa pulou a pergunta no celular. Siga sem essa resposta."
RUN_FAILED = "A run terminou com erro."
CANCEL_WAIT = 4.0

Check = Callable[[Path | None, str, dict[str, str]], str]


class ExtensionPhone(ExtensionReadOnly):
    def __init__(
        self,
        scope: Scope,
        config_dir: Path | None,
        hidden: Callable[[], list[str]] | None = None,
        note: Note | None = None,
        *,
        enabled: Callable[[], bool],
        binary: Callable[[], Path | None],
        bridges: Path,
        standard: bool = False,
        popen: Popen = subprocess.Popen,
        check: Check = not_ready,
    ) -> None:
        super().__init__(scope, config_dir, hidden, note)
        self._enabled = enabled
        self._binary = binary
        self._bridges = bridges
        self._standard = standard
        self._popen = popen
        self._check = check
        self._lock = threading.Lock()
        self._live: dict[str, PhoneProcess] = {}
        # Uma mensagem por vez em cada conversa: dois toques não abrem dois processos.
        self._sending: dict[str, threading.Lock] = {}

    # --- quem tem a conversa ---------------------------------------------------------------------

    def _bridge(self, session: str) -> tuple[Path, dict[str, object]] | None:
        return self._bridged().get(session)

    def _bridged(self) -> dict[str, tuple[Path, dict[str, object]]]:
        """As conversas abertas numa janela com a ponte: `sessão -> (socket, estado)`."""
        found: dict[str, tuple[Path, dict[str, object]]] = {}
        if not self._enabled():
            return found
        try:
            paths = sorted(self._bridges.glob("*.sock"))
        except OSError:
            return found
        for path in paths:
            if not path.stem.isdigit() or not Path("/proc", path.stem).exists():
                # Uma ponte morta à força deixa o socket para trás.
                path.unlink(missing_ok=True)
                continue
            state = ask(path, {"op": "state"}, 1.0)
            if state is not None and isinstance(state.get("session"), str) and state["session"]:
                found[str(state["session"])] = (path, state)
        return found

    def _process(self, session: str) -> PhoneProcess | None:
        with self._lock:
            return self._live.get(session)

    def _state(self, session: str) -> dict[str, object] | None:
        live = self._process(session)
        if live is not None and not live.ended.is_set():
            return live.state()
        bridge = self._bridge(session)
        return bridge[1] if bridge is not None else (live.state() if live is not None else None)

    def _missed(self, session: str, bridge: Path) -> bool:
        """A janela abriu a conversa com uma run do celular em curso: o Claude dela não sabe o que veio depois."""
        live = self._process(session)
        try:
            return live is not None and bridge.stat().st_mtime < live.ended_at
        except OSError:
            return False

    def _tell(self, session: str, payload: dict[str, object]) -> bool:
        live = self._process(session)
        if live is not None and not live.ended.is_set():
            return live.ask(payload).get("ok") is True
        bridge = self._bridge(session)
        return bridge is not None and (ask(bridge[0], payload) or {}).get("ok") is True

    def _known(self, agent_id: str) -> str:
        """O id da sessão, se ela é deste espaço. Vazio se não é."""
        session = agent_id[len(EXTENSION_AGENT_PREFIX) :] if agent_id.startswith(EXTENSION_AGENT_PREFIX) else ""
        if not session or self._config_dir is None:
            return ""
        return session if self._process(session) is not None or session_root(self._config_dir, self._roots(), session) else ""

    def _own_pids(self) -> set[int]:
        with self._lock:
            return {item.pid for item in self._live.values() if not item.ended.is_set()}

    # --- leitura ---------------------------------------------------------------------------------

    def _open_now(self) -> set[str]:
        return open_sessions(self._config_dir, ignore=self._own_pids()) if self._config_dir is not None else set()

    def _rows(self) -> list[dict[str, object]]:
        if not self._enabled():
            # Desligado com um pedido esperando: ninguém mais o responderia.
            self.close()
        rows = super()._rows()
        with self._lock:
            live = dict(self._live)
        bridged = self._bridged()
        for row in rows:
            session = str(row["runId"])
            item = live.pop(session, None)
            if session in bridged and (item is None or item.ended.is_set()):
                row["status"] = _status(bridged[session][1])
            elif item is not None:
                row["status"] = _status(item.state())
        waiting = [
            {
                "agentId": EXTENSION_AGENT_PREFIX + session,
                "runId": session,
                "folder": self._scope.space_name,
                "status": _status(item.state()),
                "title": self._clean(" ".join(item.prompt.split()))[:MAX_TITLE],
                "updatedAt": datetime.fromtimestamp(item.started, timezone.utc).isoformat(timespec="seconds"),
                "open": False,
            }
            for session, item in live.items()
        ]
        return waiting + rows

    def follow(self, agent_id: str, run_id: str) -> Outcome:
        if self._config_dir is None or agent_id != EXTENSION_AGENT_PREFIX + run_id:
            return plain_text(404, NO_RUN)
        # O estado antes do fio: se a run acaba entre os dois, a próxima leitura traz o fim.
        live, state = self._process(run_id), self._state(run_id)
        lines = read_thread(self._config_dir, self._roots(), run_id, self._secrets(), note=self._note)
        if lines is None:
            if live is None:
                return plain_text(404, NO_RUN)
            lines = [RunLine("user", text=self._clean(live.prompt))]
        status = _status(state) if state is not None else "finished"
        lines.append(RunLine("status", state=status, text=RUN_FAILED if status == "error" else ""))
        return plain_text(200, "\n".join(render_line(line) for line in lines) + "\n")

    def _secrets(self) -> list[str]:
        return [item for item in self._hidden() if item]

    def _clean(self, text: str) -> str:
        return scrub(text, self._secrets())

    # --- escrita ---------------------------------------------------------------------------------

    def create(self, folder_name: str, prompt: str, phone_choice: object | None = None) -> Outcome:
        if not self._enabled() or self._config_dir is None:
            return super().create(folder_name, prompt, phone_choice)
        main = self._scope.main
        if main is None or folder_name.strip() != self._scope.space_name:
            return plain_text(404, NOT_LISTED)
        if not prompt.strip():
            return plain_text(400, NO_PROMPT)
        session = str(uuid.uuid4())
        refused = self._start(session, prompt.strip(), main.path, new=True)
        return refused if refused is not None else self._running(201, session)

    def send(self, agent_id: str, prompt: str, delivery: str = "steer", own_model: bool = False) -> Outcome:
        if not self._enabled() or self._config_dir is None:
            return super().send(agent_id, prompt, delivery, own_model)
        session = self._known(agent_id)
        if not session:
            return plain_text(404, NO_RUN)
        if not prompt.strip():
            return plain_text(400, NO_PROMPT)
        with self._lock:
            turn = self._sending.setdefault(session, threading.Lock())
        with turn:
            live = self._process(session)
            if live is not None and not live.ended.is_set():
                if live.ask({"op": "send", "text": prompt.strip()}).get("ok") is True:
                    return self._running(200, session)
                # Já respondeu e está saindo: espera, para não haver dois ao mesmo tempo.
                if not live.ended.wait(12.0):
                    return plain_text(502, NOT_STARTED)
            bridge = self._bridge(session)
            if bridge is not None and self._missed(session, bridge[0]):
                return plain_text(409, ELSEWHERE)
            if bridge is not None:
                sent = (ask(bridge[0], {"op": "send", "text": prompt.strip()}) or {}).get("ok") is True
                return self._running(200, session) if sent else plain_text(502, NOT_STARTED)
            if session in self._open_now():
                return plain_text(409, ELSEWHERE)
            root = session_root(self._config_dir, self._roots(), session)
            if not root:
                return plain_text(404, NO_RUN)
            refused = self._start(session, prompt.strip(), root, new=False)
            return refused if refused is not None else self._running(200, session)

    def _start(self, session: str, prompt: str, cwd: str, new: bool) -> Outcome | None:
        assert self._config_dir is not None
        binary = self._binary()
        env = claude_env(self._config_dir, self._standard)
        reason = self._check(binary, cwd, env)
        if reason or binary is None:
            return plain_text(409, reason or NOT_STARTED)
        live = PhoneProcess(session, prompt)
        others = [path for path in self._roots() if path != cwd]
        if not live.start(command_for(binary, session, new, others), cwd, env, self._popen):
            return plain_text(502, NOT_STARTED)
        with self._lock:
            self._live[session] = live
        return None

    def _running(self, status: int, session: str) -> Outcome:
        return as_json(status, {"agentId": EXTENSION_AGENT_PREFIX + session, "runId": session, "status": "running"})

    def cancel(self, agent_id: str, run_id: str) -> Outcome:
        if not self._enabled():
            return super().cancel(agent_id, run_id)
        session = self._known(agent_id)
        if not session or session != run_id:
            return plain_text(404, NO_RUN)
        if not self._tell(session, {"op": "interrupt"}):
            return plain_text(409, NOT_RUNNING)
        limit = time.monotonic() + CANCEL_WAIT
        while time.monotonic() < limit and (self._state(session) or {}).get("busy") is True:
            time.sleep(0.1)
        return as_json(200, {"status": "running" if (self._state(session) or {}).get("busy") is True else "cancelled"})

    # --- pergunta e permissão --------------------------------------------------------------------

    def _pending(self, agent_id: str) -> tuple[str, str, dict[str, object]] | None:
        """`(sessão, id, pedido)` do primeiro que espera. O id é vazio se nada espera; `None` se a conversa não é daqui."""
        session = self._known(agent_id)
        if not session:
            return None
        waiting = (self._state(session) or {}).get("pending")
        first = waiting[0] if isinstance(waiting, list) and waiting else None
        if not isinstance(first, dict) or not isinstance(first.get("request"), dict):
            return session, "", {}
        return session, str(first.get("id") or ""), first["request"]

    def pending_question(self, agent_id: str) -> Outcome:
        found = self._pending(agent_id) if self._enabled() else None
        if found is None or found[2].get("tool_name") != QUESTION_TOOL:
            return plain_text(204, "")
        return as_json(200, {"id": found[1], **question_of(found[2], self._clean)})

    def answer_question(self, agent_id: str, payload: dict[str, object]) -> Outcome:
        if not self._enabled():
            return super().answer_question(agent_id, payload)
        found = self._pending(agent_id)
        if found is None:
            return plain_text(404, NO_RUN)
        session, request_id, request = found
        if not request_id or payload.get("id") != request_id or request.get("tool_name") != QUESTION_TOOL:
            return plain_text(409, QUESTION_DONE)
        if payload.get("skip") is True:
            response: dict[str, object] = {"behavior": "deny", "message": SKIPPED}
        else:
            answered = answers_for(request, payload.get("answers"))
            if answered is None:
                return plain_text(400, QUESTION_INCOMPLETE)
            response = {"behavior": "allow", "updatedInput": answered}
        if not self._tell(session, {"op": "answer", "id": request_id, "response": response}):
            return plain_text(409, QUESTION_DONE)
        return as_json(200, {"id": request_id, "status": "skipped" if payload.get("skip") is True else "answered"})

    def pending_permission(self, agent_id: str) -> Outcome:
        found = self._pending(agent_id) if self._enabled() else None
        if found is None or not found[1] or found[2].get("tool_name") == QUESTION_TOOL:
            return plain_text(204, "")
        main = self._scope.main
        return as_json(200, {"id": found[1], **permission_of(found[2], main.path if main is not None else "", self._clean)})

    def answer_permission(self, agent_id: str, payload: dict[str, object]) -> Outcome:
        if not self._enabled():
            return super().answer_permission(agent_id, payload)
        found = self._pending(agent_id)
        if found is None:
            return plain_text(404, NO_RUN)
        session, request_id, request = found
        if not isinstance(payload.get("allow"), bool) or not isinstance(payload.get("id"), str):
            return plain_text(400, BAD_ANSWER)
        if not request_id or payload["id"] != request_id or request.get("tool_name") == QUESTION_TOOL:
            return plain_text(409, PERMISSION_DONE)
        # Só esta ação: a entrada volta como o Claude mandou, sem as sugestões de «sempre permitir».
        response: dict[str, object] = (
            {"behavior": "allow", "updatedInput": request.get("input") or {}}
            if payload["allow"]
            else {"behavior": "deny", "message": DENIED}
        )
        if not self._tell(session, {"op": "answer", "id": request_id, "response": response}):
            return plain_text(409, PERMISSION_DONE)
        return as_json(200, {"id": request_id, "status": "allowed" if payload["allow"] else "denied"})

    # --- ciclo de vida ---------------------------------------------------------------------------

    def settle(self) -> bool:
        with self._lock:
            return any(not item.ended.is_set() for item in self._live.values())

    def rescope(self, scope: Scope) -> bool:
        return False if self.settle() else super().rescope(scope)

    def close(self) -> None:
        with self._lock:
            live = list(self._live.values())
        for item in live:
            item.end()


def _status(state: dict[str, object]) -> str:
    if state.get("busy") is True:
        return "running"
    return "error" if state.get("failed") is True else "finished"
