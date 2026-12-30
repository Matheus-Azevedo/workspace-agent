"""Trocar para a versão já preparada, com volta se ela não abrir.

Corre num processo próprio (`python -m workspace_agent.machine.switch <versão>`), com o código da versão antiga.
`versoes/atual` é um atalho para a pasta em uso, e os lançadores passam por ele: trocar é mudar o atalho.
Só começa com todos os espaços fechados. Quem fecha a janela de um espaço é a pessoa: o editor pergunta pelos
arquivos não salvos, e só ela pode responder.
"""

from __future__ import annotations

import json
import os
import shutil
import signal
import subprocess
import sys
import time
import urllib.error
import urllib.request
from collections.abc import Callable
from pathlib import Path

from workspace_agent.core import spaces
from workspace_agent.core.copy_store import data_home
from workspace_agent.core.domain import is_retired
from workspace_agent.core.spaces import SpaceLock
from workspace_agent.desktop.shortcut import CURRENT, VERSIONS
from workspace_agent.machine.guide import GUIDE_LOCK, GuideLink
from workspace_agent.machine.prepare import LOCK, folder_of, is_ready
from workspace_agent.machine.updates import version_key

OUTCOME = "troca.json"
OPENED = "abriu"
CLOSE_WAIT = 20.0
OPEN_WAIT = 90.0

Start = Callable[[Path], object]


def current_version(root: Path) -> str:
    """A versão para onde `atual` aponta. Vazio quando a cópia em uso não é uma versão instalada."""
    link = root / VERSIONS / CURRENT
    name = os.path.basename(os.readlink(link)) if link.is_symlink() else ""
    return name if version_key(name) is not None and (root / VERSIONS / name).is_dir() else ""


def open_spaces(root: Path) -> list[str]:
    """Os nomes dos espaços com processo no ar, com ou sem janela."""
    return [
        space.name
        for space in spaces.list_spaces(root)
        if not is_retired(space.provider)
        and not spaces.lock_is_free(spaces.space_dir(root, space.id) / spaces.LOCK_FILE)
    ]


def note_opened(root: Path, version: str) -> None:
    """O Início desta versão desenhou a página. É o sinal que a troca espera."""
    base = root / VERSIONS
    if base.is_dir():
        spaces._atomic(base / OPENED, (version + "\n").encode("utf-8"), 0o644)


def take_outcome(root: Path) -> dict[str, object] | None:
    """Como a última troca acabou, uma vez só: o Início mostra e o arquivo sai."""
    path = root / VERSIONS / OUTCOME
    try:
        found = json.loads(path.read_text(encoding="utf-8"))
        path.unlink()
    except (OSError, UnicodeError, json.JSONDecodeError):
        return None
    return found if isinstance(found, dict) and isinstance(found.get("text"), str) else None


def _clean_env() -> dict[str, str]:
    """O ambiente de quem clica no ícone: nada da janela, do Python nem do Electron da versão antiga."""
    dropped = ("PYTHON", "VIRTUAL_ENV", "WORKSPACE_AGENT_", "ELECTRON_", "VSCODE_", "CHROME_DESKTOP")
    return {name: value for name, value in os.environ.items() if not name.startswith(dropped)}


def _start(script: Path) -> subprocess.Popen[bytes]:
    return subprocess.Popen(
        [str(script)],
        env=_clean_env(),
        cwd=Path.home(),
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )


class Switch:
    def __init__(
        self,
        root: Path,
        version: str,
        *,
        start: Start = _start,
        guide: object | None = None,
        close_wait: float = CLOSE_WAIT,
        open_wait: float = OPEN_WAIT,
    ) -> None:
        self.root = root
        self.base = root / VERSIONS
        self.new = version
        self.old = current_version(root)
        self._start = start
        self._guide = guide if guide is not None else GuideLink(root)
        self._close_wait = close_wait
        self._open_wait = open_wait

    def work(self) -> bool:
        """Verdadeiro se a versão nova ficou. Quem chama segura o lock."""
        if not self.old or self.old == self.new or not is_ready(self.root, self.new):
            return self._end(False, "Esta cópia não pode trocar de versão sozinha. Nada mudou.")
        if not self._close_lobby():
            return self._end(False, "O Início não fechou. Nada mudou.")
        if open_spaces(self.root):
            self._end(False, "Um espaço foi aberto antes da troca. Nada mudou. Feche-o e tente de novo.")
            self._open_current()
            return False
        if not self._close_guide():
            self._end(False, "O guia não encerrou. Nada mudou.")
            self._open_current()
            return False
        (self.base / OPENED).unlink(missing_ok=True)
        opened: object | None = None
        try:
            # Antes de abrir: o Início novo lê o resultado assim que desenha. Se ele não abrir, o de baixo o troca.
            self._end(True, f"Atualizado para a {self.new}.")
            self._point_to(self.new)
            opened = self._open_current()
            if self._came_up(opened):
                self._forget_older()
                return True
        except OSError:
            pass
        self._put_down(opened)
        self._point_to(self.old)
        self._end(False, f"A {self.new} não abriu, e a {self.old} voltou. Os seus dados não foram apagados.")
        self._open_current()
        return False

    # --- fechar --------------------------------------------------------------------------------

    def _free(self, lock: Path, wait: float) -> bool:
        deadline = time.monotonic() + wait
        while lock.exists() and not spaces.lock_is_free(lock):
            if time.monotonic() >= deadline:
                return False
            time.sleep(0.2)
        return True

    def _close_lobby(self) -> bool:
        from workspace_agent.machine.lobby import LOBBY_LOCK, LOBBY_RUNTIME

        folder = self.root / "inicio"
        info = spaces.read_runtime(folder / LOBBY_RUNTIME) or {}
        port, credential = info.get("port"), info.get("credential")
        if isinstance(port, int) and isinstance(credential, str):
            request = urllib.request.Request(
                f"http://127.0.0.1:{port}/aplicativo/fechar",
                data=b"{}",
                headers={"Authorization": f"Bearer {credential}"},
                method="POST",
            )
            try:
                urllib.request.urlopen(request, timeout=5).close()
            except (urllib.error.URLError, OSError):
                pass
        return self._free(folder / LOBBY_LOCK, self._close_wait)

    def _close_guide(self) -> bool:
        try:
            self._guide.act({"action": "stopGuide", "confirm": True})  # type: ignore[attr-defined]
        except Exception:  # noqa: BLE001 - sem guia no ar não há o que encerrar; o lock é quem diz
            pass
        return self._free(self.root / GUIDE_LOCK, self._close_wait)

    # --- trocar e abrir ------------------------------------------------------------------------

    def _point_to(self, version: str) -> None:
        """Troca o atalho de uma vez: em nenhum momento `atual` falta."""
        fresh = self.base / (CURRENT + ".novo")
        fresh.unlink(missing_ok=True)
        fresh.symlink_to(version)
        os.replace(fresh, self.base / CURRENT)

    def _open_current(self) -> object:
        return self._start(self.base / CURRENT / "scripts" / "abrir-janela")

    def _came_up(self, opened: object) -> bool:
        deadline = time.monotonic() + self._open_wait
        while time.monotonic() < deadline:
            try:
                if (self.base / OPENED).read_text(encoding="utf-8").strip() == self.new:
                    return True
            except (OSError, UnicodeError):
                pass
            if getattr(opened, "poll", lambda: None)() is not None:
                return False
            time.sleep(0.2)
        return False

    def _put_down(self, opened: object | None) -> None:
        """Derruba só o que esta troca abriu: o grupo do lançador e o guia da versão nova."""
        pid = getattr(opened, "pid", None)
        for sign, wait in ((signal.SIGTERM, 5.0), (signal.SIGKILL, 5.0)):
            if isinstance(pid, int):
                try:
                    os.killpg(pid, sign)
                except OSError:
                    pass
            if self._free(self.root / "inicio" / "inicio.lock", wait):
                break
        self._close_guide()

    def _forget_older(self) -> None:
        """Guarda a nova e a anterior. As mais velhas do que ela, que só este programa escreveu, saem."""
        for path in self.base.iterdir():
            key = version_key(path.name)
            if key is not None and key < (version_key(self.old) or ()) and not path.is_symlink():
                shutil.rmtree(path, ignore_errors=True)

    def _end(self, done: bool, text: str) -> bool:
        payload = {"ok": done, "text": text}
        spaces._atomic(self.base / OUTCOME, (json.dumps(payload, ensure_ascii=False) + "\n").encode("utf-8"), 0o644)
        return done


def spawn(version: str) -> object:
    """A troca num processo próprio: ele continua depois de o Início fechar."""
    return subprocess.Popen(
        [sys.executable, "-m", "workspace_agent.machine.switch", version],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
        env={**os.environ, "PYTHONPATH": str(Path(__file__).resolve().parents[2])},
    )


def main(arguments: list[str], root: Path | None = None, **parts: object) -> int:
    machine = root if root is not None else data_home()
    if len(arguments) != 1 or version_key(arguments[0]) is None or not folder_of(machine, arguments[0]).is_dir():
        return 2
    lock = SpaceLock(machine / VERSIONS / LOCK)
    for _attempt in range(10):
        if lock.acquire():
            break
        time.sleep(0.05)
    else:
        return 1
    try:
        return 0 if Switch(machine, arguments[0], **parts).work() else 1  # type: ignore[arg-type]
    finally:
        lock.release()


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
