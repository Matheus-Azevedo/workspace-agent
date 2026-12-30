"""Pergunta com alternativas que segura a run. Sem SDK, sem socket e sem segredo."""

from __future__ import annotations

import itertools
import threading

SKIPPED = "A pessoa pulou a pergunta."
_ids = itertools.count(1)


class Question:
    def __init__(self, agent_id: str, title: str, items: list[dict[str, object]]) -> None:
        self.id = f"pergunta-{next(_ids)}"
        self.agent_id = agent_id
        self.title = title
        self.items = items
        self.answers: list[str] = []
        self.skipped = False
        self._done = threading.Event()

    @property
    def done(self) -> bool:
        return self._done.is_set()

    def resolve(self, answers: list[str]) -> None:
        self.answers = answers
        self._done.set()

    def skip(self) -> None:
        self.skipped = True
        self._done.set()

    def wait(self, timeout: float | None = None) -> bool:
        return self._done.wait(timeout)

    def reply(self) -> str:
        """O texto que a run recebe como resultado da ferramenta."""
        if self.skipped:
            return SKIPPED
        parts = []
        for item, answer in zip(self.items, self.answers):
            prompt = str(item.get("prompt") or "")
            parts.append(f"{prompt}: {answer}" if prompt else answer)
        return "\n".join(parts) if parts else SKIPPED


def parse_items(args: object) -> tuple[str, list[dict[str, object]]]:
    """Lê os argumentos da ferramenta: um título e uma ou mais perguntas com alternativas."""
    if not isinstance(args, dict):
        return "", []
    title = args.get("title") if isinstance(args.get("title"), str) else ""
    raw = args.get("questions")
    if not isinstance(raw, list):
        raw = [args]
    items: list[dict[str, object]] = []
    for entry in raw:
        if not isinstance(entry, dict):
            continue
        prompt = entry.get("prompt") or entry.get("question") or ""
        options: list[str] = []
        for option in entry.get("options") or ():
            if isinstance(option, str) and option.strip():
                options.append(option.strip())
            elif isinstance(option, dict) and isinstance(option.get("label"), str):
                options.append(option["label"].strip())
        items.append(
            {
                "prompt": str(prompt),
                "options": options,
                "multiple": any(entry.get(key) is True for key in ("allow_multiple", "multiple", "multiSelect")),
            }
        )
    return str(title), items


class Questions:
    def __init__(self) -> None:
        self._pending: dict[str, Question] = {}
        self._lock = threading.Lock()

    def ask(self, agent_id: str, title: str, items: list[dict[str, object]]) -> Question:
        question = Question(agent_id, title, items)
        with self._lock:
            previous = self._pending.get(agent_id)
            self._pending[agent_id] = question
        if previous is not None and not previous.done:
            previous.skip()
        return question

    def pending(self, agent_id: str) -> Question | None:
        with self._lock:
            question = self._pending.get(agent_id)
        if question is None or question.done:
            return None
        return question

    def answer(self, agent_id: str, answers: list[str]) -> Question | None:
        with self._lock:
            question = self._pending.pop(agent_id, None)
        if question is None or question.done:
            return None
        question.resolve(answers)
        return question

    def skip(self, agent_id: str) -> Question | None:
        with self._lock:
            question = self._pending.pop(agent_id, None)
        if question is None or question.done:
            return None
        question.skip()
        return question

    def answer_by_id(self, agent_id: str, question_id: str, answers: list[str]) -> Question | None:
        """Responde só se `question_id` ainda é a pergunta pendente. `None` quando outro lado chegou antes."""
        question = self._take(agent_id, question_id)
        if question is not None:
            question.resolve(answers)
        return question

    def skip_by_id(self, agent_id: str, question_id: str) -> Question | None:
        question = self._take(agent_id, question_id)
        if question is not None:
            question.skip()
        return question

    def _take(self, agent_id: str, question_id: str) -> Question | None:
        with self._lock:
            question = self._pending.get(agent_id)
            if question is None or question.done or question.id != question_id:
                return None
            del self._pending[agent_id]
        return question
