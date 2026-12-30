"""O estado que as partes de `Runs` dividem: a trava, o quadro, os avisos de mudança e quem está ocupado."""

from __future__ import annotations

import threading
from collections.abc import Callable, Iterator
from contextlib import contextmanager

from workspace_agent.core.domain import RunBoard


class Changes:
    """Contador de mudanças do fio. Quem espera acorda no aviso, não num relógio."""

    def __init__(self) -> None:
        self._cond = threading.Condition()
        self.count = 0

    def bump(self) -> None:
        with self._cond:
            self.count += 1
            self._cond.notify_all()

    def wait(self, seen: int, timeout: float) -> int:
        with self._cond:
            self._cond.wait_for(lambda: self.count != seen, timeout)
            return self.count


class StateLock:
    """Trava do estado de `Runs`: reentrante, e dá para soltar por inteiro em volta de uma chamada ao SDK.

    Cobre só a memória (quadro, foco, avisos). Quem chama a porta usa `unlocked()`, para uma bridge
    pendurada não segurar as outras conversas; ao voltar, retoma a mesma profundidade.
    """

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._local = threading.local()

    def _depth(self) -> int:
        return int(getattr(self._local, "depth", 0))

    def __enter__(self) -> "StateLock":
        self._lock.acquire()
        self._local.depth = self._depth() + 1
        return self

    def __exit__(self, *_exc: object) -> None:
        self._local.depth = self._depth() - 1
        self._lock.release()

    @contextmanager
    def unlocked(self) -> Iterator[None]:
        depth = self._depth()
        self._local.depth = 0
        for _ in range(depth):
            self._lock.release()
        try:
            yield
        finally:
            for _ in range(depth):
                self._lock.acquire()
            self._local.depth = depth


class RunState:
    """O estado que as partes de `Runs` dividem: a trava, o quadro, os avisos de mudança e quem está ocupado.

    Só `Runs` trava, na entrada pública. As partes partem do estado já travado e só o soltam com `io()`, em volta do SDK.
    """

    def __init__(self, port: object) -> None:
        self.port = port
        self.board = RunBoard()
        # Avisado com o agente quando uma run dele termina, para gravar o fio na hora. Roda com a trava do estado:
        # quem grava em disco não pode fazê-lo aqui (o `__main__` liga o `settled` do gravador, que só marca e acorda).
        self.on_settled: Callable[[str], None] = lambda _agent: None
        # Avisado com o agente quando o fio dele muda no quadro. O aviso da porta chega antes das linhas.
        self.on_lines: Callable[[str], None] = lambda _agent: None
        self.lock = StateLock()
        # Agentes com uma ação ao SDK em curso (enviar, steer, continuar): a segunda recebe 409.
        self.inflight: set[str] = set()
        self.cancelling: set[str] = set()
        # Agentes com `summarize` em curso: a tela mostra «Resumindo…» sem haver run.
        self.summarizing: set[str] = set()
        # Agentes que uma edição substituiu por outro: `conversations.json` não os traz de volta (`copy_store`).
        self.retired: set[str] = set()
        self.changes = Changes()
        if hasattr(port, "on_change"):
            port.on_change = self.changes.bump  # type: ignore[attr-defined]

    def io(self):  # type: ignore[no-untyped-def]
        """Solta a trava do estado em volta de uma chamada à porta (SDK). Ao voltar, o estado pode ter mudado."""
        return self.lock.unlocked()
