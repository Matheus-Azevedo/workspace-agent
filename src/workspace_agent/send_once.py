"""Um envio do celular repetido não abre outra run: o app desiste antes de o computador terminar e manda de novo."""

from __future__ import annotations

import hashlib
import re
import threading
from collections import OrderedDict
from collections.abc import Callable
from typing import Protocol, TypeVar

SEND_FIELD = "sendId"
SEND_ID = re.compile(r"[A-Za-z0-9_-]{8,64}")
LIMIT = 500
# Acima do que o guia espera pelo runtime.
WAIT = 60.0


class Result(Protocol):
    @property
    def status(self) -> int: ...


T = TypeVar("T", bound=Result)


class _Send:
    def __init__(self) -> None:
        self.done = threading.Event()
        self.outcome: Result | None = None


class SendOnce:
    def __init__(self, limit: int = LIMIT, wait: float = WAIT) -> None:
        self._sends: OrderedDict[str, _Send] = OrderedDict()
        self._limit = limit
        self._wait = wait
        self._lock = threading.Lock()

    def run(self, send_id: object, parts: tuple[str, ...], work: Callable[[], T], busy: Callable[[], T]) -> T:
        """Faz `work` uma vez por id e conteúdo. O repetido recebe a mesma resposta, mesmo com o primeiro ainda a correr.

        A recusa não fica guardada: nada começou, e a pessoa pode tentar de novo com o mesmo id.
        """
        if not isinstance(send_id, str) or not SEND_ID.fullmatch(send_id):
            return work()
        key = hashlib.sha256("\0".join((send_id, *parts)).encode("utf-8", "replace")).hexdigest()
        with self._lock:
            found = self._sends.get(key)
            mine = found is None
            if found is None:
                found = self._sends[key] = _Send()
        if not mine:
            if not found.done.wait(self._wait) or found.outcome is None:
                return busy()
            return found.outcome  # type: ignore[return-value]
        try:
            outcome = work()
            found.outcome = outcome
            return outcome
        finally:
            with self._lock:
                if found.outcome is None or found.outcome.status != 201:
                    self._sends.pop(key, None)
                self._trim()
            found.done.set()

    def _trim(self) -> None:
        for key in [key for key, item in self._sends.items() if item.outcome is not None]:
            if len(self._sends) <= self._limit:
                return
            del self._sends[key]
