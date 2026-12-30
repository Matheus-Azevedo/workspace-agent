"""Reescrever a conversa: editar um pedido e resumir."""

from __future__ import annotations

from workspace_agent.agent.chat import NOTICE_EMPTY, QUEUE_DROPPED_MARK
from workspace_agent.agent.chat_tabs import ChatTabs
from workspace_agent.agent.conversations import Conversations, carry
from workspace_agent.agent.model_choice import ModelChoice, conversation_model
from workspace_agent.agent.run_roots import RunRoots
from workspace_agent.agent.run_state import RunState
from workspace_agent.agent.run_types import CANCELLING, Outcome, RunRequest, SENDING, as_json, explain, plain_text
from workspace_agent.agent.transcript import line_index, seed_prompt
from workspace_agent.core.domain import AgentGone, LocalRun, RunLine

SUMMARY_RUNNING = "Pare a run antes de resumir."
# `edit`: só estas frases.
EDIT_RUNNING = "Pare a run antes de editar."
EDIT_CHANGED = "O fio mudou."
EDIT_SUMMARIZING = "Aguarde o resumo antes de editar."
# Aviso no fio quando a transcrição semeada perdeu as trocas mais antigas.
SEED_NOTICE = "Conversa anterior cortada"


class Rewriter:
    """Reescrever a conversa: editar um pedido e resumir."""

    def __init__(
        self,
        state: RunState,
        roots: RunRoots,
        tabs: ChatTabs,
        model: ModelChoice,
        conversations: Conversations,
    ) -> None:
        self.state = state
        self.roots = roots
        self.tabs = tabs
        self.model = model
        self.conversations = conversations

    def summarize(self, agent_id: str) -> Outcome:
        """Resume a conversa do agente local (`agent.summarize()`), sem enviar mensagem e sem abrir run.

        O resultado entra no fio como linha `summary`. Usa `state.inflight` e `state.io()` como o `send`, e não barra o cancelar.
        """
        if not self.state.board.knows(agent_id):
            return plain_text(404, "Essa run não existe.")
        active = self.state.board.active(agent_id)
        if active is not None and active.status == "running":
            return plain_text(409, SUMMARY_RUNNING)
        if agent_id in self.state.inflight:
            return plain_text(409, SENDING)
        if agent_id in self.state.cancelling:
            return plain_text(409, CANCELLING)
        owned = next((item for item in self.state.board.listed() if item.agent_id == agent_id), None)
        if agent_id.startswith("draft-") or not any(line.kind == "user" for line in self.state.board.thread(agent_id)):
            # Sem conversa não há o que resumir: nada é chamado, o fio não muda e nenhuma run abre.
            return as_json(200, {"summarized": False})
        prepared, blocked = self.model.prepare(conversation_model(owned))
        if blocked:
            return plain_text(403, NOTICE_EMPTY)
        cwd, dirs = self.roots.for_conversation(owned)
        request = RunRequest(self.conversations.read_key() or "", cwd, "", dirs)
        request.model = prepared
        request.account = (owned.account if owned is not None else "") or self.roots.scope.account
        request.agent_id = agent_id
        self.state.inflight.add(agent_id)
        self.state.summarizing.add(agent_id)
        self.state.changes.bump()
        try:
            try:
                with self.state.io():
                    text = self.state.port.summarize(request)  # type: ignore[attr-defined]
            except AgentGone:
                return plain_text(404, "O agente salvo não foi encontrado.")
            except Exception as exc:
                return plain_text(502, explain(exc))
            owned = next((item for item in self.state.board.listed() if item.agent_id == agent_id), None)
            if owned is None:
                # A conversa saiu do quadro durante a chamada (conta apagada, espaço trocado).
                return plain_text(404, "Essa run não existe.")
            owned.lines.append(RunLine("summary", text=text))
        finally:
            self.state.inflight.discard(agent_id)
            self.state.summarizing.discard(agent_id)
        self.state.changes.bump()
        self.state.on_lines(agent_id)
        self.state.on_settled(agent_id)
        return as_json(200, {"summarized": True})

    def edit(self, agent_id: str, line: object, original: str, text: str) -> Outcome:
        """Edita uma mensagem do usuário: trunca o fio a partir dela e recomeça com o texto editado, num agente novo.

        O SDK do Cursor não tem rewind: a conversa passa a um agente semeado com as mensagens anteriores (transcrição de
        texto) e o `agentId` muda. A aba e o histórico seguem a conversa; o registro antigo ganha a marca `retired`.
        `line` é o índice da linha `user` em `board.thread`; `original` é o texto dela, para detectar fio que mudou.
        Usa `state.inflight` e `state.io()` como o `send`, e não barra o cancelar de outra conversa. Falha da porta não muda nada.
        """
        if not self.state.board.knows(agent_id):
            return plain_text(404, "Essa run não existe.")
        if text.strip() == "":
            return plain_text(400, "Informe o prompt.")
        active = self.state.board.active(agent_id)
        if active is not None and active.status == "running":
            return plain_text(409, EDIT_RUNNING)
        if agent_id in self.state.summarizing:
            return plain_text(409, EDIT_SUMMARIZING)
        if agent_id in self.state.inflight:
            return plain_text(409, SENDING)
        if agent_id in self.state.cancelling:
            return plain_text(409, CANCELLING)
        thread = self.state.board.thread(agent_id)
        index = line_index(line)
        if index is None or not 0 <= index < len(thread):
            return plain_text(409, EDIT_CHANGED)
        target = thread[index]
        if target.kind != "user" or target.state != "" or target.text.strip() != original.strip():
            return plain_text(409, EDIT_CHANGED)
        if not self.conversations.gate.allows_local_run():
            return plain_text(409, "Sem chave gravada, uma run local não começa.")
        key = self.conversations.read_key()
        if key is None:
            return plain_text(409, "Sem chave gravada, uma run local não começa.")
        owned = next((item for item in self.state.board.listed() if item.agent_id == agent_id), None)
        prepared, blocked = self.model.prepare(conversation_model(owned))
        if blocked:
            return plain_text(403, NOTICE_EMPTY)
        first = next(position for position, entry in enumerate(thread) if entry.kind == "user" and entry.state == "")
        kept = list(thread[:index])
        waiting = [entry for run in self.state.board.runs_of(agent_id) for entry in run.pending_followups if entry.strip()]
        dropped_queue = bool(waiting) or any(
            entry.kind == "user" and entry.state in {"queued", "steer"} and entry.extra.get("followup")
            for entry in thread[index + 1 :]
        )
        # Os pedidos «Na fila» que ficam antes da editada e nunca foram enviados passam a descartados, como no cancelar
        # (a marca só entra com a troca feita; a transcrição já os deixa de fora).
        left = list(waiting)
        unsent: list[RunLine] = []
        for entry in reversed(kept):
            if entry.kind == "user" and entry.state in {"queued", "steer"} and entry.extra.get("followup") and entry.text in left:
                left.remove(entry.text)
                unsent.append(entry)
        edited = text.strip()
        expanded = self.conversations.for_agent(text)
        prompt, trimmed = seed_prompt([entry for entry in kept if not any(entry is gone for gone in unsent)], expanded)
        cwd, dirs = self.roots.for_conversation(owned)
        request = RunRequest(key, cwd, prompt, dirs)
        request.model = prepared
        request.account = (owned.account if owned is not None else "") or self.roots.scope.account
        request.mode = self.model.sdk_mode(owned.mode if owned is not None else "Agente")
        self.state.inflight.add(agent_id)
        try:
            try:
                with self.state.io():
                    opened = self.state.port.open(request)  # type: ignore[attr-defined]
            except Exception as exc:
                return plain_text(502, explain(exc))
            # Com a trava de volta, o fio pode ter mudado. O agente novo que ficou para trás é órfão no SDK, como no `send`.
            current = self.state.board.thread(agent_id)
            still = self.state.board.active(agent_id)
            if (
                not self.state.board.knows(agent_id)
                or index >= len(current)
                or current[index] is not target
                or (still is not None and still.status == "running")
            ):
                return plain_text(409, EDIT_CHANGED)
            owned = next((item for item in self.state.board.listed() if item.agent_id == agent_id), owned)
            item = LocalRun(opened.agent_id, opened.run_id, "running", owned.folder if owned is not None else "")
            if owned is not None:
                carry(owned, item)
            item.account = request.account
            item.cwd = request.cwd
            item.dirs = tuple(request.dirs)
            item.pending_followups = []
            for run in self.state.board.runs_of(agent_id):
                run.pending_followups = []
            if index == first:
                item.title = edited[:48]
            for entry in unsent:
                entry.state = "dropped"
            item.lines.extend(kept)
            if trimmed:
                item.lines.append(RunLine("status", text=SEED_NOTICE, state="seed_trimmed"))
            if dropped_queue:
                item.lines.append(RunLine("status", text=QUEUE_DROPPED_MARK, state="queue_dropped"))
            fresh = RunLine("user", text=edited)
            item.lines.append(fresh)
            self.state.board.replace_agent(agent_id, item)
            self.state.retired.add(agent_id)
            self.conversations.seeds.pop(agent_id, None)
            if prompt != expanded:
                self.conversations.seeds[item.agent_id] = (fresh, prompt)
            for focus_key, focused in list(self.tabs.focus.items()):
                if focused == agent_id:
                    self.tabs.set_focus(focus_key, item.agent_id)
            self.conversations.prune_pulls()
        finally:
            self.state.inflight.discard(agent_id)
        self.state.changes.bump()
        # O agente velho sai do índice e o arquivo dele é apagado na mesma gravação (`retired`).
        self.state.on_lines(agent_id)
        self.state.on_settled(item.agent_id)
        return as_json(201, {"agentId": item.agent_id, "runId": item.run_id, "status": item.status})
