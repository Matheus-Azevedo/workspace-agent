"""Instalar pelo botão: corre `scripts/instalar --app` em segundo plano e guarda o progresso.

O domínio não corre processo. A aba lê `view()` e volta a pedir enquanto `running()`.
"""

from __future__ import annotations

import re
import subprocess
import threading
from collections.abc import Callable, Iterable
from pathlib import Path

# O mesmo que `scripts/instalar --lista`: id, pede a senha de administrador, rótulo.
STEPS: tuple[tuple[str, bool, str], ...] = (
    ("python", False, "Python 3.11 ou mais novo"),
    ("sistema", True, "Pacotes do sistema: pkg-config libx11-dev libxkbfile-dev libsecret-1-dev libkrb5-dev"),
    ("venv", False, "Ambiente .venv desta cópia"),
    ("pacote", False, "workspace-agent e cursor-sdk no .venv"),
    ("code-oss", False, "Editor em .editor (VS Code com as mudanças de editor/)"),
    ("node", False, "Node da .nvmrc do editor"),
    ("pnpm", False, "pnpm pelo corepack"),
    ("dependencias", False, "Dependências do editor (pnpm install)"),
    ("compilar", False, "Compilação do editor (pnpm run compile)"),
    ("electron", False, "Electron do editor (pnpm run electron)"),
    ("atalho", False, "Atalho do Início na área de trabalho e no menu de aplicações"),
    ("sandbox", True, "Sandbox do editor (perfil do AppArmor)"),
)
# Uma versão publicada já traz o editor e as bibliotecas: `scripts/instalar` só tem estes passos nela.
PUBLISHED_STEPS = ("python", "atalho", "sandbox")
ASK = "Instalar o que falta neste computador?"
ADMIN = "pede a senha de administrador, se faltar algum pacote ou a permissão da sandbox"
DONE = "Pronto. Abra o Início pelo atalho workspace-agent ou com scripts/abrir-janela."
TAIL = 8
_STATE = {"inicio": "running", "ok": "skipped", "feito": "done", "falta": "todo", "falhou": "failed"}
_MARK = re.compile(r"^::passo (\S+) (\S+) ?(.*)$")
_END = re.compile(r"^::fim (ok|falhou)(?: (\S+))?$")
_SECRETS = (
    re.compile(r"crsr_[A-Za-z0-9_\-]+"),
    re.compile(r"wsa_[A-Za-z0-9_\-]+"),
    re.compile(r"(?i)(bearer\s+)\S+"),
    re.compile(r"https://[A-Za-z0-9\-]+\.trycloudflare\.com\S*"),
    re.compile(r"\b(?:gh[pousr]_|github_pat_|glpat-)[A-Za-z0-9_\-]+"),
)

Spawn = Callable[[list[str]], Iterable[str] | subprocess.Popen]


def repo_installer() -> Path:
    return Path(__file__).resolve().parents[3] / "scripts" / "instalar"


def steps_of(copy: Path) -> tuple[tuple[str, bool, str], ...]:
    """Os passos que `scripts/instalar` tem na cópia dada."""
    published = (copy / "versao.json").is_file() and not (copy / ".git").exists()
    return tuple(step for step in STEPS if step[0] in PUBLISHED_STEPS) if published else STEPS


def hide(text: str, hidden: Iterable[str] = ()) -> str:
    """Troca chave, segredo, token e endereço do túnel por ***."""
    for value in hidden:
        if value:
            text = text.replace(value, "***")
    for pattern in _SECRETS:
        text = pattern.sub(lambda match: (match.group(1) if match.lastindex else "") + "***", text)
    return text


def _spawn(command: list[str]) -> subprocess.Popen:
    return subprocess.Popen(
        command,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        errors="replace",
    )


class Installer:
    def __init__(
        self,
        log_path: Path,
        *,
        script: Path | None = None,
        spawn: Spawn | None = None,
        background: Callable[[Callable[[], None]], None] | None = None,
        hidden: Callable[[], Iterable[str]] | None = None,
    ) -> None:
        self.log_path = log_path
        self.script = script if script is not None else repo_installer()
        self.spawn = spawn if spawn is not None else _spawn
        self.background = background if background is not None else (
            lambda work: threading.Thread(target=work, name="workspace-agent-instalar", daemon=True).start()
        )
        self.hidden = hidden if hidden is not None else (lambda: ())
        self._lock = threading.Lock()
        self.steps = steps_of(self.script.parents[1])
        self._state = "idle"
        self._steps = self._fresh()
        self._output: list[str] = []
        self._result = ""
        self._failed = ""

    def _fresh(self) -> list[dict[str, object]]:
        return [{"id": key, "admin": admin, "label": label, "state": "todo", "detail": ""} for key, admin, label in self.steps]

    def running(self) -> bool:
        with self._lock:
            return self._state == "running"

    def start(self) -> bool:
        """Sim no modal. Com uma instalação a correr, não começa outra."""
        with self._lock:
            if self._state == "running":
                return False
            self._state = "running"
            self._steps = self._fresh()
            self._output = []
            self._result = ""
            self._failed = ""
        self.background(self._run)
        return True

    def view(self) -> dict[str, object]:
        with self._lock:
            return {
                "state": self._state,
                "steps": [dict(step) for step in self._steps],
                "output": list(self._output[-TAIL:]),
                "result": self._result,
                "failedStep": self._failed,
            }

    def _run(self) -> None:
        hidden = [value for value in self.hidden() if value]
        ended = ""
        try:
            self.log_path.parent.mkdir(parents=True, exist_ok=True)
            log = self.log_path.open("w", encoding="utf-8")
        except OSError:
            log = None
        try:
            process = self.spawn([str(self.script), "--app"])
            lines = process.stdout if isinstance(process, subprocess.Popen) else process
            for raw in lines or ():
                line = hide(raw.rstrip("\n"), hidden)
                if log is not None:
                    log.write(line + "\n")
                    log.flush()
                end = _END.match(line)
                if end:
                    ended = end.group(1)
                    continue
                self._absorb(line)
            code = process.wait() if isinstance(process, subprocess.Popen) else (0 if ended == "ok" else 1)
        except OSError:
            code = 1
        finally:
            if log is not None:
                log.close()
        self._finish(code == 0 and ended == "ok")

    def _absorb(self, line: str) -> None:
        mark = _MARK.match(line)
        with self._lock:
            if mark is None:
                if line.strip():
                    self._output.append(line)
                    del self._output[:-TAIL * 4]
                return
            key, word, text = mark.groups()
            state = _STATE.get(word)
            for step in self._steps:
                if step["id"] != key or state is None:
                    continue
                step["state"] = state
                if word != "inicio":
                    step["detail"] = text
                if state == "failed":
                    self._failed = key

    def _finish(self, ok: bool) -> None:
        with self._lock:
            if ok:
                self._state = "done"
                self._result = DONE
                return
            self._state = "failed"
            failed = next((step for step in self._steps if step["id"] == self._failed), None)
            if failed is None:
                failed = next((step for step in self._steps if step["state"] == "running"), None)
                if failed is not None:
                    failed["state"] = "failed"
                    self._failed = str(failed["id"])
            if failed is None:
                self._result = f"A instalação parou. Veja {self.log_path}."
                return
            what = str(failed["detail"] or "Veja a saída abaixo.")
            failed["detail"] = what
            self._result = f"Falhou o passo «{failed['label']}». {what} O registo completo está em {self.log_path}."
