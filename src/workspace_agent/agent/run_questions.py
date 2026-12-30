"""As perguntas do agente: a que segura a run, a resposta e o registro no fio."""

from __future__ import annotations

from workspace_agent.agent.questions import Questions
from workspace_agent.agent.run_state import RunState
from workspace_agent.agent.run_types import Outcome, as_json, plain_text
from workspace_agent.core.domain import RunLine

QUESTION_DONE = "Essa pergunta já foi respondida."
QUESTION_INCOMPLETE = "Responda todas as perguntas."


class RunQuestions:
    """As perguntas do agente: a que segura a run, a resposta e o registro no fio."""

    def __init__(self, state: RunState) -> None:
        self.state = state
        self.questions = Questions()

    def pending(self, agent_id: str) -> Outcome:
        """A pergunta que segura a run deste agente, para o celular. `204` sem pergunta."""
        if not self.state.board.knows(agent_id):
            return plain_text(404, "Essa run não existe.")
        pending = self.questions.pending(agent_id)
        if pending is None:
            return plain_text(204, "")
        return as_json(200, {"id": pending.id, "title": pending.title, "questions": pending.items})

    def answer(self, agent_id: str, payload: dict[str, object]) -> Outcome:
        """A resposta do celular. Vale a primeira, do editor ou do celular: o `id` diz qual pergunta é."""
        if not self.state.board.knows(agent_id):
            return plain_text(404, "Essa run não existe.")
        pending = self.questions.pending(agent_id)
        question_id = payload.get("id")
        if pending is None or not isinstance(question_id, str) or question_id != pending.id:
            return plain_text(409, QUESTION_DONE)
        if payload.get("skip") is True:
            taken = self.questions.skip_by_id(agent_id, question_id)
            given: list[str] = []
        else:
            raw = payload.get("answers")
            given = [item.strip() for item in raw if isinstance(item, str)] if isinstance(raw, list) else []
            if len(given) != len(pending.items) or not all(given):
                return plain_text(400, QUESTION_INCOMPLETE)
            taken = self.questions.answer_by_id(agent_id, question_id, given)
        if taken is None:
            return plain_text(409, QUESTION_DONE)
        state = "skipped" if taken.skipped else "answered"
        self.record(agent_id, taken.title, taken.items, given, state, phone=True)
        self.state.on_lines(agent_id)
        self.state.changes.bump()
        return as_json(200, {"id": taken.id, "status": state})

    def mark(self, agent_id: str, chosen: str) -> None:
        for line in self.state.board.thread(agent_id):
            if line.kind == "question" and line.state not in {"answered", "skipped"}:
                line.state = "answered"
                line.extra["chosen"] = chosen
                break

    def record(
        self,
        agent_id: str,
        title: str,
        items: list[dict[str, object]],
        answers: list[str],
        state: str,
        phone: bool = False,
    ) -> None:
        target = self.state.board.active(agent_id) or next(
            (item for item in self.state.board.listed() if item.agent_id == agent_id), None
        )
        if target is None:
            return
        first = str(items[0].get("prompt") or "") if items else ""
        target.lines.append(
            RunLine(
                "question",
                text=title or first,
                state=state,
                extra={"items": items, "answers": answers, **({"phone": True} if phone else {})},
            )
        )
