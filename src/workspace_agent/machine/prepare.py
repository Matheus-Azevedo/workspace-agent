"""Preparar uma versão publicada ao lado da que está em uso: baixar, conferir e montar.

Corre num processo próprio (`python -m workspace_agent.machine.prepare <versão>`), porque abrir um espaço fecha
o Início. Tudo fica em `versoes/`: `andamento.json` diz o passo, `trabalho.lock` diz se alguém está nele e a
pasta `versoes/<versão>` só vale com o arquivo `pronta` dentro, que é o último a ser escrito.
"""

from __future__ import annotations

import errno
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import time
import urllib.request
from collections.abc import Callable
from contextlib import AbstractContextManager
from pathlib import Path
from typing import IO

from workspace_agent.core import spaces
from workspace_agent.core.copy_store import data_home
from workspace_agent.core.spaces import SpaceLock
from workspace_agent.desktop.shortcut import VERSIONS
from workspace_agent.machine.updates import DOWNLOADS, MANIFEST, Release, read_latest, version_key

FOLDER = VERSIONS
PROGRESS = "andamento.json"
LOCK = "trabalho.lock"
CANCEL = "cancelar"
READY = "pronta"
PACKED_EDITOR = Path("VSCode-linux-x64") / "code-oss"
STEPS = ("baixar", "conferir", "preparar")
CHUNK = 1 << 20
# O arquivo, o que sai dele e as bibliotecas do Python, com folga.
NEEDED = 3_000_000_000
STALLED = 60
# Quanto o processo da preparação pode demorar a dar sinal depois do clique.
STARTING = 10.0

NO_SPACE = "Falta espaço em disco. São precisos 3 GB livres."
DOWNLOAD_FAILED = "O download parou. Confira a internet e tente de novo."
MISMATCH = "O arquivo baixado não é o publicado. Ele foi apagado e nada mudou."
BAD_PACKAGE = "O pacote desta versão está com defeito. Nada mudou."
NO_LIBRARIES = "As bibliotecas do Python não foram instaladas. Confira a internet e tente de novo."
INTERRUPTED = "A preparação parou no meio. Tente de novo."

_FILE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,120}\.tar\.gz")

Opener = Callable[[str], AbstractContextManager[IO[bytes]]]
Run = Callable[[list[str], dict[str, str]], bool]


class PrepareFailed(Exception):
    """A frase curta que a página mostra."""


class Cancelled(Exception):
    """A pessoa cancelou."""


def folder_of(root: Path, version: str) -> Path:
    if version_key(version) is None:
        raise ValueError(version)
    return root / FOLDER / version


def is_ready(root: Path, version: str) -> bool:
    return (folder_of(root, version) / READY).is_file()


def _open(url: str) -> AbstractContextManager[IO[bytes]]:
    return urllib.request.urlopen(  # type: ignore[no-any-return]
        urllib.request.Request(url, headers={"User-Agent": "workspace-agent"}), timeout=STALLED
    )


class Preparation:
    def __init__(self, root: Path, release: Release, *, opener: Opener = _open, run: Run | None = None) -> None:
        self.root = root
        self.release = release
        self.base = root / FOLDER
        self.target = folder_of(root, release.version)
        self.archive = self.base / "baixado.tar.gz"
        self._opener = opener
        self._run = run if run is not None else self._run_quietly
        self._written = 0.0
        self.failure = ""

    # --- andamento -----------------------------------------------------------------------------

    def _note(self, state: str, step: str = "", got: int = 0, failure: str = "") -> None:
        self.failure = failure
        payload = {"version": self.release.version, "state": state, "step": step, "got": got, "failure": failure}
        self._written = time.monotonic()
        spaces._atomic(self.base / PROGRESS, (json.dumps(payload, ensure_ascii=False) + "\n").encode("utf-8"), 0o644)

    def _still_wanted(self) -> None:
        if (self.base / CANCEL).exists():
            raise Cancelled

    # --- os passos -----------------------------------------------------------------------------

    def work(self) -> str:
        """Faz os três passos. Devolve `ready`, `cancelled` ou `failed`. Quem chama segura o lock."""
        if is_ready(self.root, self.release.version):
            self._note("ready")
            return "ready"
        (self.base / CANCEL).unlink(missing_ok=True)
        try:
            self._clean()
            self._download()
            self._assemble()
        except Cancelled:
            self._clean()
            self._note("cancelled")
            return "cancelled"
        except (PrepareFailed, OSError) as error:
            self._clean()
            full = getattr(error, "errno", None) == errno.ENOSPC
            self._note("failed", failure=str(error) if isinstance(error, PrepareFailed) else NO_SPACE if full else INTERRUPTED)
            return "failed"
        finally:
            (self.base / CANCEL).unlink(missing_ok=True)
        self._note("ready")
        return "ready"

    def _clean(self) -> None:
        """Tira só o que uma preparação deixou: o arquivo baixado e a pasta desta versão, que não ficou pronta."""
        self.archive.unlink(missing_ok=True)
        if self.target.exists() and not (self.target / READY).is_file():
            shutil.rmtree(self.target)

    def _download(self) -> None:
        release = self.release
        self._note("running", "baixar")
        if shutil.disk_usage(self.base).free < NEEDED:
            raise PrepareFailed(NO_SPACE)
        if not _FILE.fullmatch(release.file):
            raise PrepareFailed(BAD_PACKAGE)
        digest, got = hashlib.sha256(), 0
        try:
            with self._opener(f"{DOWNLOADS}{release.tag}/{release.file}") as source, self.archive.open("wb") as out:
                while chunk := source.read(CHUNK):
                    self._still_wanted()
                    got += len(chunk)
                    if got > release.size:
                        break
                    digest.update(chunk)
                    out.write(chunk)
                    if time.monotonic() - self._written > 0.5:
                        self._note("running", "baixar", got)
        except (OSError, ValueError) as error:
            raise PrepareFailed(NO_SPACE if getattr(error, "errno", None) == errno.ENOSPC else DOWNLOAD_FAILED) from None
        if got < release.size:
            raise PrepareFailed(DOWNLOAD_FAILED)
        self._note("running", "conferir", got)
        if got != release.size or digest.hexdigest() != release.sha256:
            raise PrepareFailed(MISMATCH)

    def _assemble(self) -> None:
        self._note("running", "preparar", self.release.size)
        self.target.mkdir(parents=True)
        self._extract()
        self.archive.unlink(missing_ok=True)
        try:
            manifest = json.loads((self.target / MANIFEST).read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError):
            manifest = None
        editor = self.target / PACKED_EDITOR
        if (
            not isinstance(manifest, dict)
            or manifest.get("programa") != self.release.version
            or manifest.get("editor") != self.release.editor
            or not os.access(editor, os.X_OK)
            or not (self.target / "scripts" / "abrir-janela").is_file()
        ):
            raise PrepareFailed(BAD_PACKAGE)
        python = self.target / ".venv" / "bin" / "python"
        # Sem pip no ambiente: no Ubuntu ele pede um pacote do sistema. O da versão vem em `pip.whl`.
        self._step([sys.executable, "-m", "venv", "--without-pip", str(self.target / ".venv")], NO_LIBRARIES)
        # Só o que está em `requisitos.txt`, com o resumo de cada arquivo, e nada que precise ser compilado.
        self._step(
            [str(python), str(self.target / "pip.whl" / "pip"), "install", "--no-input", "--disable-pip-version-check", "--no-cache-dir"]
            + ["--require-hashes", "--only-binary", ":all:", "-r", str(self.target / "requisitos.txt")],
            NO_LIBRARIES,
        )
        self._step([str(python), "-c", "import workspace_agent.machine.lobby, cursor_sdk"], BAD_PACKAGE)
        self._step([str(editor), "-e", "process.exit(0)"], BAD_PACKAGE)
        (self.target / READY).write_text(self.release.sha256 + "\n", encoding="utf-8")

    def _extract(self) -> None:
        """Só o que está dentro da pasta única do pacote. O filtro do `tarfile` recusa caminho e atalho para fora."""
        top = f"workspace-agent-{self.release.version}/"
        if not hasattr(tarfile, "data_filter"):
            raise PrepareFailed("Este Python é antigo demais para atualizar. Instale o Python 3.12 e tente de novo.")
        try:
            with tarfile.open(self.archive, "r:gz") as package:
                for member in package:
                    self._still_wanted()
                    if member.name + "/" == top:
                        continue
                    if not member.name.startswith(top):
                        raise PrepareFailed(BAD_PACKAGE)
                    # Um atalho físico guarda o nome do outro arquivo com a pasta do pacote.
                    changes = {"name": member.name[len(top) :]}
                    if member.islnk():
                        changes["linkname"] = member.linkname.removeprefix(top)
                    package.extract(member.replace(**changes, deep=False), self.target, filter="data")
        except (tarfile.TarError, EOFError, ValueError):
            raise PrepareFailed(BAD_PACKAGE) from None

    def _step(self, command: list[str], failure: str) -> None:
        self._still_wanted()
        env = {name: value for name, value in os.environ.items() if not name.startswith(("PYTHON", "VIRTUAL_ENV"))}
        env.update(PYTHONPATH=str(self.target / "src"), PYTHONDONTWRITEBYTECODE="1", ELECTRON_RUN_AS_NODE="1")
        if not self._run(command, env):
            self._still_wanted()
            raise PrepareFailed(failure)

    def _run_quietly(self, command: list[str], env: dict[str, str]) -> bool:
        """Corre até o fim ou até a pessoa cancelar. A saída fica em `preparar.log`."""
        with (self.base / "preparar.log").open("ab") as log:
            process = subprocess.Popen(command, env=env, cwd=self.base, stdin=subprocess.DEVNULL, stdout=log, stderr=log)
            while True:
                try:
                    return process.wait(timeout=0.5) == 0
                except subprocess.TimeoutExpired:
                    if (self.base / CANCEL).exists():
                        process.terminate()
                        process.wait()
                        return False


# --- do lado do Início -----------------------------------------------------------------------------


def progress(root: Path, version: str, asked: float = 0.0) -> dict[str, object]:
    """O que a página mostra desta versão: `idle`, `running`, `ready` ou `failed`.

    `asked` é a hora do clique: até o processo novo escrever, o andamento em disco é o de antes.
    """
    if is_ready(root, version):
        return {"state": "ready", "step": "", "got": 0, "failure": ""}
    try:
        found = json.loads((root / FOLDER / PROGRESS).read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError):
        found = None
    busy = _working(root)
    if not busy and 0 <= time.time() - asked < STARTING and _written_at(root) < asked:
        busy, found = True, None
    if not isinstance(found, dict) or found.get("version") != version:
        found = {}
    state = found.get("state")
    if busy:
        running = state == "running"
        got = found.get("got")
        return {
            "state": "running",
            "step": found.get("step") if running and found.get("step") in STEPS else STEPS[0],
            "got": got if running and isinstance(got, int) else 0,
            "failure": "",
        }
    if state == "running":
        return {"state": "failed", "step": "", "got": 0, "failure": INTERRUPTED}
    if state == "failed":
        return {"state": "failed", "step": "", "got": 0, "failure": str(found.get("failure") or INTERRUPTED)}
    return {"state": "idle", "step": "", "got": 0, "failure": ""}


def _working(root: Path) -> bool:
    return (root / FOLDER / LOCK).exists() and not spaces.lock_is_free(root / FOLDER / LOCK)


def _written_at(root: Path) -> float:
    try:
        return (root / FOLDER / PROGRESS).stat().st_mtime
    except OSError:
        return 0.0


def cancel(root: Path) -> None:
    if _working(root):
        (root / FOLDER / CANCEL).touch()


def spawn(version: str) -> object:
    """A preparação num processo próprio, desligado do Início."""
    source = str(Path(__file__).resolve().parents[2])
    return subprocess.Popen(
        [sys.executable, "-m", "workspace_agent.machine.prepare", version],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
        env={**os.environ, "PYTHONPATH": source},
    )


def main(arguments: list[str], root: Path | None = None) -> int:
    """Prepara a versão pedida, se for a que a última busca achou."""
    machine = root if root is not None else data_home()
    release = read_latest(machine)
    if release is None or arguments != [release.version]:
        return 2
    lock = SpaceLock(machine / FOLDER / LOCK)
    # A página pergunta pelo lock tomando-o por um instante: uma recusa só não quer dizer que há outro processo.
    for _attempt in range(10):
        if lock.acquire():
            break
        time.sleep(0.05)
    else:
        return 0
    try:
        return 0 if Preparation(machine, release).work() != "failed" else 1
    finally:
        lock.release()


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
