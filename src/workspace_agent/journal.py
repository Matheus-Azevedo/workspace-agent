"""Registro da janela. O domínio não vê estas linhas."""

from __future__ import annotations

import threading
import time
from collections import deque
from dataclasses import dataclass
from datetime import datetime

# As linhas mais antigas saem: o guia fica no ar por semanas.
LIMIT = 5000


@dataclass(frozen=True)
class Note:
    text: str
    error: bool
    part: str
    when: str
    seq: int


class Journal:
    def __init__(self) -> None:
        self._notes: deque[Note] = deque(maxlen=LIMIT)
        self._seq = 0
        self._changed = threading.Condition()

    def record(self, text: str, error: bool = False, part: str = "Processo") -> None:
        when = datetime.now().strftime("%d/%m %H:%M:%S")
        with self._changed:
            self._seq += 1
            self._notes.append(Note(text, error, part, when, self._seq))
            self._changed.notify_all()

    def entries(self) -> list[Note]:
        with self._changed:
            return list(reversed(self._notes))

    def after(self, seq: int, wait: float) -> list[Note]:
        with self._changed:
            deadline = time.monotonic() + wait
            while True:
                fresh = [note for note in reversed(self._notes) if note.seq > seq]
                if fresh or wait <= 0:
                    return fresh
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    return []
                self._changed.wait(remaining)
