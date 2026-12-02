"""Caso de uso do túnel de saída. O domínio não vê o endereço."""

from __future__ import annotations

import re
import subprocess
import threading
from collections.abc import Callable
from dataclasses import dataclass

PUBLIC_URL = re.compile(r"https://[a-z0-9-]+\.trycloudflare\.com")


def cloudflared_command(port: int) -> list[str]:
    return [
        "cloudflared",
        "tunnel",
        "--url",
        f"http://127.0.0.1:{port}",
        "--no-autoupdate",
    ]


@dataclass(frozen=True)
class TunnelView:
    address: str | None
    down: bool
    dialog: bool


@dataclass
class Link:
    address: str | None
    close: Callable[[], None]
    alive: Callable[[], bool]


Drop = Callable[[], None]
Opener = Callable[[int, Drop], Link]


def open_cloudflared(port: int, on_drop: Drop) -> Link:
    try:
        proc = subprocess.Popen(
            cloudflared_command(port),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
        )
    except OSError:
        return Link(None, lambda: None, lambda: False)

    found = threading.Event()
    state_lock = threading.Lock()
    holder: dict[str, str | None] = {"url": None}
    closed = False

    def watch() -> None:
        nonlocal closed
        stream = proc.stdout
        if stream is not None:
            for line in stream:
                match = PUBLIC_URL.search(line)
                if match and holder["url"] is None:
                    holder["url"] = match.group(0)
                    found.set()
        proc.wait()
        with state_lock:
            finished = closed
        if holder["url"] is not None and not finished:
            on_drop()
        else:
            found.set()

    threading.Thread(target=watch, name="workspace-agent-tunnel", daemon=True).start()
    found.wait(timeout=20)

    def close() -> None:
        nonlocal closed
        with state_lock:
            closed = True
        if proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()

    def alive() -> bool:
        return proc.poll() is None

    return Link(holder["url"], close, alive)


class Tunnel:
    def __init__(self, open_link: Opener) -> None:
        self.open_link = open_link
        self.address: str | None = None
        self.down = False
        self.dialog = False
        self._epoch = 0
        self._close: Callable[[], None] | None = None
        self._lock = threading.Lock()

    def view(self) -> TunnelView:
        with self._lock:
            return TunnelView(self.address, self.down, self.dialog)

    def connect(self, port: int | None) -> None:
        with self._lock:
            self._epoch += 1
            epoch = self._epoch
            self.dialog = False
            if port is None:
                previous = self._pop()
                self.down = True
            else:
                previous = None

        if previous is not None:
            previous()
        if port is None:
            return

        def dropped() -> None:
            with self._lock:
                if self._epoch != epoch or self.address is None:
                    return
                self.address = None
                self._close = None
                self.dialog = False
                self.down = True

        link = self.open_link(port, dropped)
        with self._lock:
            if self._epoch != epoch:
                rejected = link.close
                previous = None
            elif not link.address or not link.alive():
                rejected = link.close
                previous = self._pop()
                self.down = True
            else:
                rejected = None
                previous = self._pop()
                self.address = link.address
                self._close = link.close
                self.down = False
        if previous is not None:
            previous()
        if rejected is not None:
            rejected()

    def ask(self) -> None:
        with self._lock:
            self.dialog = self.address is not None

    def cancel(self) -> None:
        with self._lock:
            self.dialog = False

    def disconnect(self) -> None:
        with self._lock:
            self._epoch += 1
            self.dialog = False
            self.down = False
            previous = self._pop()
        if previous is not None:
            previous()

    def _pop(self) -> Callable[[], None] | None:
        closer = self._close
        self._close = None
        self.address = None
        return closer
