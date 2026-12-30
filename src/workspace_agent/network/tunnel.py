"""Caso de uso do túnel de saída. O domínio não vê o endereço."""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import threading
import time
import urllib.error
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

PUBLIC_URL = re.compile(r"https://[a-z0-9-]+\.trycloudflare\.com")
RELEASE = "https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-"
_ARCH = {"x86_64": "amd64", "aarch64": "arm64"}

Which = Callable[[str], str | None]
OpenUrl = Callable[..., object]
Install = Callable[[], str | None]
Locate = Callable[[], str | None]
Reach = Callable[[str], bool]

REACH_PAUSE = 4.0
REACH_LATE = 600.0


def cloudflared_command(port: int, binary: str = "cloudflared") -> list[str]:
    return [
        binary,
        "tunnel",
        "--url",
        f"http://127.0.0.1:{port}",
        "--no-autoupdate",
    ]


def locate_cloudflared(which: Which = shutil.which, root: Path | None = None) -> str | None:
    found = which("cloudflared")
    if found:
        return found
    candidate = (root or Path.home()) / ".local" / "bin" / "cloudflared"
    if candidate.is_file() and os.access(candidate, os.X_OK):
        return str(candidate)
    return None


def install_cloudflared(
    dest: Path | None = None,
    machine: str | None = None,
    urlopen: OpenUrl | None = None,
) -> str | None:
    import platform

    arch = _ARCH.get(machine if machine is not None else platform.machine())
    if arch is None:
        return None
    target = dest or Path.home() / ".local" / "bin" / "cloudflared"
    opener = urlopen or urllib.request.urlopen
    try:
        with opener(RELEASE + arch, timeout=60) as response:
            status = int(getattr(response, "status", 200))
            payload = response.read()
    except (urllib.error.URLError, TimeoutError, OSError):
        return None
    if status != 200 or not isinstance(payload, (bytes, bytearray)) or not payload:
        return None
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_name(target.name + ".tmp")
    temporary.write_bytes(payload)
    os.chmod(temporary, 0o755)
    temporary.replace(target)
    os.chmod(target, 0o755)
    return str(target)


@dataclass(frozen=True)
class TunnelView:
    address: str | None
    down: bool
    dialog: bool
    installed: bool | None = None
    confirm_install: bool = False
    install_failed: bool = False
    ready: bool = False
    late: bool = False


@dataclass
class Link:
    address: str | None
    close: Callable[[], None]
    alive: Callable[[], bool]


Drop = Callable[[], None]
Opener = Callable[[int, Drop], Link]


def open_cloudflared(port: int, on_drop: Drop) -> Link:
    binary = locate_cloudflared() or "cloudflared"
    try:
        proc = subprocess.Popen(
            cloudflared_command(port, binary),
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
    def __init__(
        self,
        open_link: Opener,
        locate: Locate | None = None,
        install: Install | None = None,
        reach: Reach | None = None,
        pause: float = REACH_PAUSE,
    ) -> None:
        # Sem `reach`, o endereço devolvido já vale.
        self.reach = reach
        self.pause = pause
        self.ready = False
        self._since = 0.0
        self.open_link = open_link
        self.locate = locate if locate is not None else locate_cloudflared
        self.install = install if install is not None else install_cloudflared
        self.on_note: Callable[[str, bool], None] | None = None
        self.address: str | None = None
        self.down = False
        self.dialog = False
        self.installed: bool | None = None
        self.confirm_install = False
        self.install_failed = False
        self._epoch = 0
        self._close: Callable[[], None] | None = None
        self._lock = threading.Lock()

    def view(self) -> TunnelView:
        with self._lock:
            return TunnelView(
                self.address,
                self.down,
                self.dialog,
                self.installed,
                self.confirm_install,
                self.install_failed,
                self.ready,
                self.address is not None and not self.ready and time.monotonic() - self._since > REACH_LATE,
            )

    def check(self) -> None:
        with self._lock:
            self.dialog = False
            self.install_failed = False
            found = self.locate()
            self.installed = found is not None
            self.confirm_install = found is None

    def perform_install(self) -> None:
        with self._lock:
            if not self.confirm_install:
                return
            installed = self.install()
            self.confirm_install = False
            if installed:
                self.installed = True
                self.install_failed = False
            else:
                self.installed = False
                self.install_failed = True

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
            note: Callable[[str, bool], None] | None
            with self._lock:
                if self._epoch != epoch or self.address is None:
                    return
                self.address = None
                self.ready = False
                self._close = None
                self.dialog = False
                self.down = True
                note = self.on_note
            if note is not None:
                note("O caminho de fora caiu. O endereço de fora deixou de valer.", True)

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
                self.ready = self.reach is None
                self._since = time.monotonic()
                self._close = link.close
                self.down = False
        if previous is not None:
            previous()
        if rejected is not None:
            rejected()
        elif self.reach is not None and link.address:
            threading.Thread(
                target=self._await_ready,
                args=(self.reach, link.address, epoch),
                name="workspace-agent-tunnel-ready",
                daemon=True,
            ).start()

    def _await_ready(self, reach: Reach, address: str, epoch: int) -> None:
        """Pergunta de tempos em tempos até o endereço responder por fora ou deixar de valer."""
        while True:
            try:
                answered = reach(address)
            except Exception:  # noqa: BLE001
                answered = False
            with self._lock:
                if self._epoch != epoch or self.address != address:
                    return
                self.ready = answered
                note = self.on_note
            if answered:
                if note is not None:
                    note("O endereço de fora está pronto para o celular.", False)
                return
            time.sleep(self.pause)

    def ask(self) -> None:
        with self._lock:
            self.dialog = self.address is not None
            self.confirm_install = False

    def cancel(self) -> None:
        with self._lock:
            self.dialog = False
            self.confirm_install = False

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
        self.ready = False
        return closer
