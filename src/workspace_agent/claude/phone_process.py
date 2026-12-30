"""O Claude aberto pelo runtime do espaço, para a conversa que não está em nenhuma janela.

Usa o binário que veio na extensão, sem mudança, e o login que a pessoa fez nela: aqui não se lê nem se passa credencial.
O processo dura uma run. Ele sai logo depois da resposta, para a janela poder abrir a mesma conversa.
"""

from __future__ import annotations

import json
import os
import subprocess
import threading
import time
from collections.abc import Callable, Mapping
from pathlib import Path

from workspace_agent.claude.bridge import Wire, die_with_parent, handle
from workspace_agent.core.claude_env import inherited_from_claude

NO_EXTENSION = "A extensão do Claude ainda não está instalada. Abra este espaço no computador uma vez."
NO_TRUST = "O Claude ainda não confia na pasta deste espaço. Abra uma conversa no computador e confirme."
NO_LOGIN = "A conta deste espaço está sem login. Entre pela extensão do Claude, no computador."
NOT_STARTED = "A run não começou."
# Uma mensagem posta na fila começa logo depois da resposta anterior: é o tempo de ela aparecer.
LINGER = 1.0
END_WAIT = 8.0
CHECK_WAIT = 15.0

Popen = Callable[..., "subprocess.Popen[bytes]"]


def claude_env(config_dir: Path, standard: bool, environ: Mapping[str, str] | None = None) -> dict[str, str]:
    """O mesmo ambiente da janela: sem chave herdada, com a pasta da conta. A padrão fica sem a variável."""
    source = dict(os.environ if environ is None else environ)
    for name in inherited_from_claude(source):
        source.pop(name, None)
    # O runtime roda com o Python do projeto e com a credencial interna: nada disso passa ao agente.
    for name in [item for item in source if item.startswith(("WORKSPACE_AGENT_", "PYTHONPATH"))]:
        source.pop(name)
    if not standard:
        source["CLAUDE_CONFIG_DIR"] = str(config_dir)
    return source


def _asked(command: list[str], cwd: str, env: dict[str, str]) -> dict[str, object]:
    try:
        done = subprocess.run(command, cwd=cwd, env=env, stdin=subprocess.DEVNULL, capture_output=True, timeout=CHECK_WAIT, check=False)
        found = json.loads(done.stdout)
    except (OSError, subprocess.SubprocessError, ValueError):
        return {}
    return found if isinstance(found, dict) else {}


def not_ready(binary: Path | None, cwd: str, env: dict[str, str]) -> str:
    """Por que o Claude não pode começar nesta pasta, ou vazio. Na dúvida, não começa."""
    if binary is None:
        return NO_EXTENSION
    if _asked([str(binary), "--setting-sources", "user", "workspace-trust", "--json"], cwd, env).get("trusted") is not True:
        return NO_TRUST
    if _asked([str(binary), "auth", "status", "--json"], cwd, env).get("loggedIn") is not True:
        return NO_LOGIN
    return ""


def command_for(binary: Path, session: str, new: bool, others: list[str]) -> list[str]:
    """Os argumentos que a própria extensão usa, sem o que é da janela. Sem modo de permissão: vale o da conta."""
    return [
        str(binary),
        "--output-format",
        "stream-json",
        "--verbose",
        "--input-format",
        "stream-json",
        "--permission-prompt-tool=stdio",
        "--setting-sources=user,project,local",
        *(f"--add-dir={path}" for path in others),
        f"--session-id={session}" if new else f"--resume={session}",
    ]


class PhoneProcess:
    """Uma conversa que o celular abriu. `prompt` fica só na memória, até a sessão existir no disco."""

    def __init__(self, session: str, prompt: str, started: float | None = None) -> None:
        self.session = session
        self.prompt = prompt
        self.started = started if started is not None else time.time()
        self.wire = Wire(session)
        self.ended = threading.Event()
        self.ended_at = 0.0
        self._child: subprocess.Popen[bytes] | None = None
        self._inward = threading.Lock()
        self._closing = False

    @property
    def pid(self) -> int:
        return self._child.pid if self._child is not None else 0

    def start(self, command: list[str], cwd: str, env: dict[str, str], popen: Popen = subprocess.Popen) -> bool:
        """Quem abre é a mesma thread que lê até o fim: `die_with_parent` mata o filho quando a thread que o abriu acaba."""
        opened = threading.Event()

        def work() -> None:
            try:
                self._child = popen(
                    command,
                    cwd=cwd,
                    env=env,
                    stdin=subprocess.PIPE,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.DEVNULL,
                    start_new_session=True,
                    preexec_fn=die_with_parent,
                )
            except (OSError, subprocess.SubprocessError):
                self.ended.set()
                return
            finally:
                opened.set()
            self._read()

        threading.Thread(target=work, name="workspace-agent-claude", daemon=True).start()
        opened.wait()
        if self.ask({"op": "send", "text": self.prompt}).get("ok") is True:
            return True
        self.end()
        return False

    def ask(self, payload: dict[str, object]) -> dict[str, object]:
        """O mesmo pedido que se faz a uma ponte."""
        if self.ended.is_set():
            return {"ok": False}
        try:
            return handle(self.wire, payload, self._write, lambda _raw: None)
        except (OSError, ValueError):
            return {"ok": False}

    def state(self) -> dict[str, object]:
        return self.wire.state()

    def _write(self, raw: bytes) -> None:
        with self._inward:
            if self._closing or self._child is None or self._child.stdin is None:
                raise OSError("fechado")
            self._child.stdin.write(raw)
            self._child.stdin.flush()

    def _read(self) -> None:
        child = self._child
        assert child is not None and child.stdout is not None
        answered = False
        try:
            for raw in child.stdout:
                before = self.wire.state()["busy"]
                self.wire.from_claude(raw)
                if before and not self.wire.state()["busy"]:
                    answered = True
                    threading.Timer(LINGER, self._finish).start()
        except (OSError, ValueError):
            pass
        child.wait()
        with self.wire.lock:
            # Saiu no meio da resposta, ou sem responder nada.
            if self.wire.busy or not answered:
                self.wire.failed = True
            self.wire.busy = False
            self.wire.pending.clear()
        self.ended_at = time.time()
        self.ended.set()

    def _finish(self) -> None:
        """Fecha a entrada se nada novo chegou depois da resposta. A trava impede uma mensagem de cair no vão."""
        with self._inward:
            if self.wire.state()["busy"] or self._closing:
                return
            self._closing = True
            self._close_input()
        if not self.ended.wait(END_WAIT):
            self.end()

    def _close_input(self) -> None:
        try:
            if self._child is not None and self._child.stdin is not None:
                self._child.stdin.close()
        except OSError:
            pass

    def end(self) -> None:
        child = self._child
        if child is None or child.poll() is not None:
            return
        child.terminate()
        try:
            child.wait(3.0)
        except subprocess.TimeoutExpired:
            child.kill()
