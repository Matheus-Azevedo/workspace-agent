"""Registro da janela. O domínio não vê estas linhas."""

from __future__ import annotations

import threading
from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class Note:
    text: str
    error: bool
    part: str
    when: str


class Journal:
    def __init__(self) -> None:
        self._notes: list[Note] = []
        self._lock = threading.Lock()

    def record(self, text: str, error: bool = False, part: str = "Processo") -> None:
        when = datetime.now().strftime("%d/%m %H:%M:%S")
        with self._lock:
            self._notes.append(Note(text, error, part, when))

    def entries(self) -> list[Note]:
        with self._lock:
            return list(reversed(self._notes))
