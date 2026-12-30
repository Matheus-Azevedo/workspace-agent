"""Aplicativo: a janela Code-OSS e o runtime Python no mesmo tempo de vida."""

from __future__ import annotations

import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, field

from workspace_agent.core.editor_shell import Chrome, on_close, on_minimize
from workspace_agent.agent.sdk_run import RUNTIME, SDK_NAME

BRIDGE_HOST = "127.0.0.1"


@dataclass
class Application:
    running: object
    chrome: Chrome
    sdk: str = SDK_NAME
    runtime: str = RUNTIME
    bridge: str = BRIDGE_HOST
    closed: bool = False
    lock: threading.Lock = field(default_factory=threading.Lock)

    @property
    def minimized(self) -> bool:
        return self.chrome.minimized and not self.closed


def open_application(*, joined: bool = False, headless: bool = False, **kwargs: object) -> Application:
    """`joined`: a janela subiu o runtime. `headless`: o guia subiu o runtime sem janela."""
    from workspace_agent.__main__ import start

    running = start(launch_window=not (joined or headless), headless=headless, **kwargs)  # type: ignore[arg-type]
    if joined:
        running.window_open = True
    return Application(running=running, chrome=Chrome())


def minimize(app: Application) -> None:
    if app.closed:
        return
    on_minimize(app.chrome)


def close_application(app: Application, poll: float = 0.5) -> None:
    with app.lock:
        if app.closed:
            return
        app.closed = True
    on_close(app.chrome)
    _end_editor(getattr(app.running, "editor", None))
    app.running.window_open = False  # type: ignore[attr-defined]
    listener = getattr(app.running, "listener", None)
    journal = getattr(listener, "journal", None)
    runs = getattr(app.running, "runs", None)
    if _running(runs):
        if journal is not None:
            journal.record(
                "Janela fechada com run em curso. O espaço encerra quando ela terminar.",
                part="Aplicativo",
            )
        wait_for_runs(runs, poll)
    from workspace_agent.__main__ import stop

    stop(app.running)  # type: ignore[arg-type]
    if journal is not None:
        journal.record(
            "Janela fechada. O diretório desta cópia foi gravado.",
            part="Aplicativo",
        )


IDLE_LIMIT = 600.0
# Atualizar, no Início: sem pedido há este tanto, o celular conta como desconectado.
PHONE_GONE_LIMIT = 60.0


class IdleWatch:
    """O runtime que o guia subiu sem janela: conta o tempo desde o último pedido do celular."""

    def __init__(self, limit: float = IDLE_LIMIT, clock: Callable[[], float] = time.monotonic) -> None:
        self.limit = limit
        self.clock = clock
        self._last = clock()
        self._lock = threading.Lock()

    def touch(self) -> None:
        with self._lock:
            self._last = self.clock()

    def expired(self, limit: float | None = None) -> bool:
        with self._lock:
            return self.clock() - self._last >= (self.limit if limit is None else limit)


def idle_over(app: Application, idle: IdleWatch, limit: float | None = None) -> bool:
    """Sem janela, sem run em curso e sem pedido há `limit`: o runtime pode descer.

    Com a janela aberta o relógio recomeça. A run em curso segura o runtime até terminar.
    """
    running = app.running
    if app.closed:
        return False
    if getattr(running, "window_open", False):
        idle.touch()
        return False
    if not idle.expired(limit):
        return False
    runs = getattr(running, "runs", None)
    settle = getattr(runs, "settle", None)
    if callable(settle):
        # Como no fechar: a run que a porta não consegue mais puxar não segura o runtime no ar.
        return not settle()
    return not _running(runs)


def _running(runs: object | None) -> bool:
    board = getattr(runs, "board", None)
    any_running = getattr(board, "any_running", None)
    return bool(any_running()) if callable(any_running) else False


def wait_for_runs(runs: object, poll: float = 0.5) -> None:
    """Sem janela, puxa as runs em curso até a última terminar. Nenhuma run é cortada."""
    settle = getattr(runs, "settle", None)
    changes = getattr(runs, "changes", None)
    if not callable(settle):
        return
    seen = 0
    while settle():
        if changes is not None:
            seen = changes.wait(seen, poll)
        else:
            time.sleep(poll)


def _end_editor(editor: object | None) -> None:
    if editor is None:
        return
    poll = getattr(editor, "poll", None)
    if callable(poll) and poll() is not None:
        return
    terminate = getattr(editor, "terminate", None)
    if not callable(terminate):
        return
    try:
        terminate()
    except OSError:
        return
