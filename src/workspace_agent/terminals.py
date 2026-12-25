"""Comandos do agente que seguem vivos depois de o shell dele voltar. Só Linux (`/proc`); sem ele, nada.

O SDK não dá pid nem marca de segundo plano: o processo é achado pelo comando, entre os da ponte do slot.
«Da ponte» é descender dela ou trazer no ambiente o marcador com que ela subiu (`MARK`): o `cmd &` é adotado
pelo init quando o shell sai e deixa de ser descendente. Só esses são listados ou recebem sinal.
"""

from __future__ import annotations

import os
import re
import shlex
import signal
import threading
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

PROC = Path("/proc")
MARK = "WORKSPACE_AGENT_BRIDGE"
# Segundos entre o SIGTERM e o SIGKILL.
GRACE = 3.0
# Quanto `kill` espera o processo sair antes de responder, para a tela já vir sem ele.
SETTLE = 0.4

_PUNCTUATION = "();<>|&\n"
_DESCRIPTOR = re.compile(r"(?<!\S)\d+(?=[<>])")
_INTERPRETERS = {"sh", "bash", "zsh", "dash", "node", "python", "python3", "env"}
_WRAPPERS = {"nohup", "setsid", "exec", "time", "do", "then", "else"}


@dataclass(frozen=True)
class Process:
    pid: int
    ppid: int
    pgid: int
    start: int
    state: str
    args: tuple[str, ...]


@dataclass(frozen=True)
class Host:
    """A ponte do slot: o pid (`None` se já saiu) e o marcador do ambiente dela."""

    pid: int | None
    mark: str


@dataclass(frozen=True)
class Background:
    id: str
    pid: int
    start: int
    pgid: int
    command: str
    call: str


def read_processes() -> list[Process]:
    found: list[Process] = []
    try:
        names = [entry for entry in os.listdir(PROC) if entry.isdigit()]
    except OSError:
        return found
    for name in names:
        try:
            stat = (PROC / name / "stat").read_bytes()
            cmdline = (PROC / name / "cmdline").read_bytes()
            # O nome entre parênteses pode ter espaço e «)»: os campos vêm depois do último.
            fields = stat.rsplit(b")", 1)[1].split()
            process = Process(
                pid=int(name),
                ppid=int(fields[1]),
                pgid=int(fields[2]),
                start=int(fields[19]),
                state=fields[0].decode(),
                args=tuple(part.decode("utf-8", "replace") for part in cmdline.split(b"\0") if part),
            )
        except (OSError, ValueError, IndexError):
            continue
        found.append(process)
    return found


def read_environ(pid: int) -> bytes:
    try:
        return (PROC / str(pid) / "environ").read_bytes()
    except OSError:
        return b""


def _descendants(processes: Sequence[Process], root: int | None) -> set[int]:
    if root is None:
        return set()
    children: dict[int, list[int]] = {}
    for process in processes:
        children.setdefault(process.ppid, []).append(process.pid)
    found: set[int] = set()
    pending = [root]
    while pending:
        for child in children.get(pending.pop(), ()):
            if child not in found and child != root:
                found.add(child)
                pending.append(child)
    return found


class _Tree:
    """Uma leitura de `/proc` vista de uma ponte: o que é dela e o que nunca se toca."""

    def __init__(self, host: Host) -> None:
        self.host = host
        self.processes = read_processes()
        self.by_pid = {process.pid: process for process in self.processes}
        self._below = _descendants(self.processes, host.pid)
        self._spared_pids = {os.getpid(), host.pid}
        bridge = self.by_pid.get(host.pid) if host.pid is not None else None
        # O grupo da ponte é o do app: um `killpg` nele derrubaria os dois.
        self.spared_groups = {0, 1, getattr(os, "getpgrp", lambda: 0)(), bridge.pgid if bridge else 0}

    def ours(self, process: Process) -> bool:
        if process.pid <= 1 or process.pid in self._spared_pids or process.pgid in self.spared_groups:
            return False
        if process.pid in self._below:
            return True
        entry = f"{MARK}={self.host.mark}".encode()
        return bool(self.host.mark) and entry in read_environ(process.pid).split(b"\0")

    def group(self, pgid: int) -> list[Process]:
        return [process for process in self.processes if process.pgid == pgid and process.state != "Z"]


@lru_cache(maxsize=1024)
def _segments(command: str) -> tuple[tuple[str, ...], ...]:
    """Os comandos simples de uma linha de shell, sem redirecionamento, `nohup` nem `VAR=valor` na frente.

    Guardado por comando: `background` compara cada processo da máquina com cada comando do fio, e o mesmo
    comando era tokenizado de novo a cada processo (centenas de vezes, segundos de CPU por documento do chat).
    """
    return tuple(tuple(segment) for segment in _split_segments(command))


def _split_segments(command: str) -> list[list[str]]:
    # O descritor colado no operador (`2>`) sai antes: depois do léxico ele se confundiria com um argumento (`8000 > x`).
    command = _DESCRIPTOR.sub("", command.replace("\\\n", " "))
    lexer = shlex.shlex(command, posix=True, punctuation_chars=_PUNCTUATION)
    lexer.whitespace = " \t\r"
    lexer.whitespace_split = True
    try:
        tokens = list(lexer)
    except ValueError:
        return []
    segments: list[list[str]] = [[]]
    redirected = False
    for token in tokens:
        if token and all(char in _PUNCTUATION for char in token):
            if ">" in token or "<" in token:
                redirected = True
            else:
                segments.append([])
        elif redirected:
            redirected = False
        else:
            segments[-1].append(token)
    for segment in segments:
        while segment and (segment[0] in _WRAPPERS or ("=" in segment[0] and segment[0].split("=")[0].isidentifier())):
            segment.pop(0)
    return [segment for segment in segments if segment]


def matches(args: Sequence[str], command: str) -> bool:
    """O processo é desse comando: o shell que leva a linha inteira, ou um dos comandos simples dela."""
    wanted = " ".join(command.split())
    if not args or not wanted:
        return False
    if any(" ".join(arg.split()) == wanted for arg in args):
        return True
    shapes = [" ".join(args)]
    if len(args) > 1 and os.path.basename(args[0]) in _INTERPRETERS:
        # Script com shebang: o processo é `bash ./x.sh` para o comando `./x.sh`.
        shapes.append(" ".join(args[1:]))
    return any(" ".join(segment) in shapes for segment in _segments(command))


class _CommandIndex:
    """Os comandos do fio indexados uma vez: cada processo é achado por consulta, não por comparação com todos.

    Dá o mesmo resultado de `matches` contra cada comando, na ordem: de vários casamentos vale o último.
    """

    def __init__(self, commands: Sequence[str]) -> None:
        self._lines: dict[str, int] = {}
        self._shapes: dict[str, int] = {}
        for index, command in enumerate(commands):
            wanted = " ".join(command.split())
            if not wanted:
                continue
            # A ordem crescente sobrescreve: a chave guarda o último comando que a tem.
            self._lines[wanted] = index
            for segment in _segments(command):
                self._shapes[" ".join(segment)] = index

    def last(self, args: Sequence[str]) -> int | None:
        """A posição do último comando que casa com o processo, ou `None`."""
        if not args:
            return None
        hits = [self._lines[key] for key in {" ".join(arg.split()) for arg in args} if key in self._lines]
        shapes = {" ".join(args)}
        if len(args) > 1 and os.path.basename(args[0]) in _INTERPRETERS:
            shapes.add(" ".join(args[1:]))
        hits.extend(self._shapes[shape] for shape in shapes if shape in self._shapes)
        return max(hits) if hits else None


def background(host: Host, commands: Sequence[tuple[str, str]], busy: Sequence[str] = ()) -> list[Background]:
    """Os processos vivos dos comandos que já voltaram, um por grupo de processos.

    `commands` são pares `(call, comando)` na ordem do fio; com o mesmo comando duas vezes vale o último.
    `busy` são os comandos em curso: o processo deles em primeiro plano (o líder ainda é filho da ponte) fica de fora.
    """
    if not commands or (host.pid is None and not host.mark):
        return []
    tree = _Tree(host)
    index = _CommandIndex([command for _call, command in commands])
    found: dict[int, Background] = {}
    for process in sorted(tree.processes, key=lambda item: (item.pid != item.pgid, item.start, item.pid)):
        if process.state == "Z" or process.pgid in found:
            continue
        position = index.last(process.args)
        match = commands[position] if position is not None else None
        if match is None or not tree.ours(process):
            continue
        leader = tree.by_pid.get(process.pgid)
        if leader is not None and leader.ppid == host.pid and any(matches(process.args, item) for item in busy):
            continue
        found[process.pgid] = Background(
            f"bg:{process.pid}:{process.start}", process.pid, process.start, process.pgid, match[1], match[0]
        )
    return sorted(found.values(), key=lambda item: (item.start, item.pid))


def _send(tree: _Tree, pgid: int, known: set[tuple[int, int]], number: int) -> list[Process]:
    """Sinaliza o grupo inteiro só quando todo ele é da ponte; senão, um a um, só os dela."""
    members = tree.group(pgid)
    mine = [item for item in members if (item.pid, item.start) in known or tree.ours(item)]
    if not mine or pgid in tree.spared_groups:
        return []
    try:
        if len(mine) == len(members):
            os.killpg(pgid, number)
        else:
            for item in mine:
                os.kill(item.pid, number)
    except (ProcessLookupError, PermissionError):
        pass
    return mine


def _force(host: Host, pgid: int, known: set[tuple[int, int]], done: Callable[[], None] | None) -> None:
    tree = _Tree(host)
    # Sem nenhum conhecido vivo, o número do grupo pode já ser de outro: não se toca.
    if any((item.pid, item.start) in known for item in tree.group(pgid)):
        _send(tree, pgid, known, signal.SIGKILL)
    if done is not None:
        done()


def kill(host: Host, target: Background, grace: float | None = None, done: Callable[[], None] | None = None) -> bool:
    """SIGTERM no grupo do processo e, se algo seguir vivo depois de `grace`, SIGKILL.

    Falso quando o alvo já saiu, o pid foi reusado ou não é da ponte: nada é sinalizado.
    """
    tree = _Tree(host)
    process = tree.by_pid.get(target.pid)
    if process is None or process.start != target.start or process.pgid != target.pgid or not tree.ours(process):
        return False
    known = {(item.pid, item.start) for item in tree.group(target.pgid) if tree.ours(item)}
    if not _send(tree, target.pgid, known, signal.SIGTERM):
        return False
    timer = threading.Timer(GRACE if grace is None else grace, _force, (host, target.pgid, known, done))
    timer.daemon = True
    timer.start()
    deadline = time.monotonic() + SETTLE
    while time.monotonic() < deadline:
        if not any((item.pid, item.start) in known and item.state != "Z" for item in read_processes()):
            break
        time.sleep(0.05)
    return True
