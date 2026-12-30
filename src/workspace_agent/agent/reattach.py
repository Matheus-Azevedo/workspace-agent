"""Retomar as conversas e as runs gravadas quando o processo sobe."""

from __future__ import annotations

import threading
import time
from collections.abc import Callable
from pathlib import Path

from workspace_agent.agent.conversations import Conversations, PULL_WAIT
from workspace_agent.agent.model_choice import ModelChoice, conversation_model
from workspace_agent.agent.run_questions import RunQuestions
from workspace_agent.agent.run_roots import RunRoots
from workspace_agent.agent.run_state import RunState
from workspace_agent.agent.run_types import REATTACH_FAILED, RunRequest
from workspace_agent.agent.transcript import line_from_json
from workspace_agent.core.copy_store import read_conversations
from workspace_agent.core.domain import AgentGone, Folder, LocalRun, RunLine

# Tentativas de reanexar quando a rede falha (a primeira mais as repetições) e o recuo, em segundos, antes de cada repetição.
REATTACH_TRIES = 3
REATTACH_BACKOFF = (2.0, 5.0)


class Reattacher:
    """Retomar as conversas e as runs gravadas quando o processo sobe."""

    def __init__(
        self,
        state: RunState,
        roots: RunRoots,
        model: ModelChoice,
        asking: RunQuestions,
        conversations: Conversations,
    ) -> None:
        self.state = state
        self.roots = roots
        self.model = model
        self.asking = asking
        self.conversations = conversations
        # O recuo entre as tentativas de `reattach`: os testes trocam por um que não dorme.
        self.pause: Callable[[float], None] = time.sleep

    def restore(self, path: Path, legacy: tuple[Folder, ...] = ()) -> None:
        """Lê o fio gravado. `legacy` dá o caminho das conversas antigas, gravadas sem `cwd`."""
        paths = {item.name: item.path for item in legacy}
        for raw in read_conversations(path):
            agent_id = raw.get("agentId")
            if not isinstance(agent_id, str) or not agent_id:
                continue
            run_id = raw.get("runId")
            if not isinstance(run_id, str) or not run_id:
                run_id = agent_id
            status = raw.get("status") if isinstance(raw.get("status"), str) else "finished"
            offset = raw.get("offset")
            # Só marca «a reanexar»: não chama o SDK (o boot segue só de memória). Sem offset, ou numa porta sem
            # `reattach`, a run em curso vira `finished`, como sempre.
            reattach = (
                status == "running"
                and isinstance(offset, str)
                and bool(offset)
                and getattr(self.state.port, "reattach", None) is not None
            )
            if status == "running" and not reattach:
                status = "finished"
            folder = raw.get("folder") if isinstance(raw.get("folder"), str) else ""
            account = raw.get("account") if isinstance(raw.get("account"), str) else ""
            item = LocalRun(agent_id, run_id, status, folder, account)
            if reattach:
                item.offset = offset  # type: ignore[assignment]
                item.reattach = True
            title = raw.get("title")
            item.title = title if isinstance(title, str) and title else agent_id
            item.tab_open = raw.get("open") is not False
            mode = raw.get("mode")
            item.mode = mode if isinstance(mode, str) and mode else "Agente"
            model_id = raw.get("model")
            item.model_id = model_id if isinstance(model_id, str) else ""
            params = raw.get("modelParams")
            if isinstance(params, list):
                item.model_params = tuple(
                    (entry["id"], entry["value"])
                    for entry in params
                    if isinstance(entry, dict) and isinstance(entry.get("id"), str) and isinstance(entry.get("value"), str)
                )
            cwd = raw.get("cwd")
            item.cwd = cwd if isinstance(cwd, str) and cwd else paths.get(folder, "")
            dirs = raw.get("dirs")
            item.dirs = tuple(entry for entry in dirs if isinstance(entry, str) and entry) if isinstance(dirs, list) else ()
            thread = raw.get("thread")
            if isinstance(thread, list):
                for line in thread:
                    parsed = line_from_json(line)
                    if parsed is not None:
                        item.lines.append(parsed)
            self.state.board.hold(item)

    def reattach(self) -> None:
        """Religa à porta as runs que `restore` marcou «a reanexar». Roda em thread (`__main__`), nunca no boot.

        O SDK diz o estado real de cada run: terminal reproduz o que faltou no fio e fixa `finished`, `error` ou
        `cancelled`; a órfã vira `cancelled` com a nota. Falha de rede repete até `REATTACH_TRIES`; o resto, ou as
        tentativas esgotadas, deixa a run em `error` com `REATTACH_FAILED`. Nunca inventa `finished`.
        """
        pending = [(item.agent_id, item.run_id) for item in self.state.board.listed() if item.reattach and item.status == "running"]
        for agent_id, run_id in pending:
            try:
                self._one(agent_id, run_id)
            except Exception:
                # A thread não morre por nada que a porta deixe passar: a run sai de `running` com o erro.
                self._failed(agent_id, run_id)

    def _one(self, agent_id: str, run_id: str) -> None:
        item = self.state.board.get(agent_id, run_id)
        if item is None or not item.reattach or item.status != "running":
            return
        gate = self.conversations.pulls.setdefault((agent_id, run_id), threading.Lock())
        # Nunca esperar o lock de pull com a trava do estado: quem o segura precisa dela para aplicar as linhas.
        with self.state.io():
            got = gate.acquire(timeout=PULL_WAIT)
        if not got:
            return
        outcome = ""
        try:
            while True:
                item = self.state.board.get(agent_id, run_id)
                # Com o lock de pull, reconfere: dois `reattach()` seguidos chamam o SDK uma vez.
                if item is None or item.status != "running" or not item.reattach:
                    break
                request = self._request(item)
                try:
                    with self.state.io():
                        self.state.port.reattach(request)  # type: ignore[attr-defined]
                except AgentGone:
                    outcome = "failed"
                    break
                except Exception as exc:
                    item = self.state.board.get(agent_id, run_id)
                    if item is None or item.status != "running":
                        break
                    if getattr(exc, "code", "other") in {"network", "timeout"}:
                        item.reattach_failures += 1
                        if item.reattach_failures < REATTACH_TRIES:
                            pause = REATTACH_BACKOFF[min(item.reattach_failures, len(REATTACH_BACKOFF)) - 1]
                            with self.state.io():
                                self.pause(pause)
                            continue
                    outcome = "failed"
                    break
                item = self.state.board.get(agent_id, run_id)
                if item is not None and item.status == "running":
                    item.reattach = False
                    outcome = "ok"
                break
        finally:
            gate.release()
        if outcome == "ok":
            # A leitura segue pelo caminho de sempre, pelo mesmo lock de pull.
            self.conversations.take(agent_id, run_id, patient=True)
        elif outcome == "failed":
            self._failed(agent_id, run_id)

    def _request(self, item: LocalRun) -> "RunRequest":
        """O pedido como o `conversations._continue` o monta, sem o prompt e sem `model.prepare` (que lê o período de uso)."""
        cwd, dirs = self.roots.for_conversation(item)
        request = RunRequest(self.conversations.read_key() or "", cwd, "", dirs)
        model = conversation_model(item)
        request.model = model if model is not None else "auto"
        request.account = item.account or self.roots.scope.account
        request.agent_id = item.agent_id
        request.mode = self.model.sdk_mode(item.mode)
        request.run_id = item.run_id
        request.offset = item.offset or ""
        return request

    def _failed(self, agent_id: str, run_id: str) -> None:
        item = self.state.board.get(agent_id, run_id)
        if item is None or item.status != "running":
            return
        item.reattach = False
        line = RunLine("status", text=REATTACH_FAILED, state="error", extra={"code": "reattach"})
        self.conversations.apply_lines(agent_id, item, [line])
        self.state.board.release(agent_id, run_id)
        self.asking.questions.skip(agent_id)
        self.conversations.prune_pulls()
        self.state.changes.bump()
        self.state.on_settled(agent_id)
