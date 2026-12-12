"""Aplicativo: a janela Code-OSS e o runtime Python no mesmo tempo de vida."""

from __future__ import annotations

import threading
from dataclasses import dataclass, field

from workspace_agent.editor_shell import Chrome, on_close, on_minimize
from workspace_agent.sdk_run import RUNTIME, SDK_NAME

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


def open_application(*, joined: bool = False, **kwargs: object) -> Application:
    from workspace_agent.__main__ import start

    running = start(launch_window=not joined, **kwargs)  # type: ignore[arg-type]
    if joined:
        running.window_open = True
    return Application(running=running, chrome=Chrome())


def minimize(app: Application) -> None:
    if app.closed:
        return
    on_minimize(app.chrome)


def close_application(app: Application) -> None:
    with app.lock:
        if app.closed:
            return
        app.closed = True
    on_close(app.chrome)
    _end_editor(getattr(app.running, "editor", None))
    listener = getattr(app.running, "listener", None)
    journal = getattr(listener, "journal", None)
    if journal is not None:
        journal.record(
            "Janela fechada. O diretório desta cópia foi gravado.",
            part="Aplicativo",
        )
    from workspace_agent.__main__ import stop

    stop(app.running)  # type: ignore[arg-type]
    app.running.window_open = False  # type: ignore[attr-defined]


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
