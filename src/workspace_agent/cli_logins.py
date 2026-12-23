"""Logins do `gh` e do `glab` desta máquina. Só host e usuário: o token nunca é pedido à ferramenta."""

from __future__ import annotations

import re
import shutil
import subprocess
import threading
import time
from collections.abc import Callable

TOOLS = ("gh", "glab")
_HOST = re.compile(r"[A-Za-z0-9][A-Za-z0-9.-]*(:\d+)?")
_LOGGED = re.compile(r"Logged in to (\S+) (?:account|as) (\S+)")
_TTL = 60.0


class CliLogins:
    def __init__(self, background: Callable[[Callable[[], None]], None], run=subprocess.run, which=shutil.which) -> None:
        self.background = background
        self.run = run
        self.which = which
        self.rows: list[dict[str, str]] = []
        self.loading = False
        self._read_at: float | None = None
        self._lock = threading.Lock()

    def tools(self) -> list[str]:
        return [tool for tool in TOOLS if self.which(tool)]

    def listed(self) -> list[dict[str, str]]:
        """O último estado lido; a leitura vai à rede, então roda em segundo plano."""
        with self._lock:
            stale = self._read_at is None or time.monotonic() - self._read_at > _TTL
            if not stale or self.loading:
                return list(self.rows)
            self.loading = True
        self.background(self._refresh)
        return list(self.rows)

    def _refresh(self) -> None:
        rows: list[dict[str, str]] = []
        for tool in self.tools():
            try:
                done = self.run([tool, "auth", "status"], capture_output=True, text=True, timeout=20)
            except (OSError, subprocess.TimeoutExpired):
                continue
            for host, user in _LOGGED.findall(f"{done.stdout}\n{done.stderr}"):
                rows.append({"tool": tool, "host": host, "user": user})
        with self._lock:
            self.rows = rows
            self.loading = False
            self._read_at = time.monotonic()

    def forget(self) -> None:
        with self._lock:
            self._read_at = None

    def logout(self, tool: str, host: str, user: str) -> bool:
        if not any(row == {"tool": tool, "host": host, "user": user} for row in self.rows):
            return False
        command = [tool, "auth", "logout", "--hostname", host]
        if tool == "gh":
            command += ["--user", user]
        try:
            done = self.run(command, input="y\n", capture_output=True, text=True, timeout=20)
        except (OSError, subprocess.TimeoutExpired):
            return False
        self.forget()
        return done.returncode == 0

    def login_command(self, tool: str, host: str) -> str | None:
        if tool not in TOOLS or not _HOST.fullmatch(host):
            return None
        return f"{tool} auth login --hostname {host}"
