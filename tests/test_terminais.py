"""Terminais da run: a linha do shell, a saída ao vivo, o bloco no fio e os processos em segundo plano."""

from __future__ import annotations

import signal
from types import SimpleNamespace

import pytest

from test_chat import _hold, _runs
from workspace_agent.agent import terminals
from workspace_agent.agent.chat import thread_view
from workspace_agent.agent.transcript import absorb, coalesce, render_line
from workspace_agent.agent.sdk_run import lines_from_delta, lines_from_message
from workspace_agent.core.domain import SHELL_OUTPUT_LIMIT, RunLine

BRIDGE = 100
MARK = "marca-da-ponte"
HOST = terminals.Host(BRIDGE, MARK)


def _message(status: str, args: object, result: object = None, call: str = "s1") -> SimpleNamespace:
    return SimpleNamespace(type="tool_call", name="shell", status=status, args=args, result=result, call_id=call)


def _done(**value: object) -> dict[str, object]:
    return {"status": "success", "value": {"exitCode": 0, "signal": "", "stderr": "", **value}}


def _line(message: SimpleNamespace) -> RunLine:
    [line] = lines_from_message(message)
    return line


def _delta(content: str, call: str = "s1") -> RunLine:
    update = SimpleNamespace(type="shell-tool-call-delta", call_id=call, stream="stdout", content=content)
    [line] = lines_from_delta(update)
    return line


def _shell(command: str, call: str = "s1", state: str = "completed", **extra: object) -> RunLine:
    return RunLine("tool", command, "shell", state, {"call": call, "command": command, **extra})


def _html(lines: list[RunLine], status: str) -> str:
    return str(thread_view(lines, status, line_cache=None)["html"])


def test_linha_do_shell_com_resultado() -> None:
    args = {"command": "make test", "workingDirectory": "/repo", "timeout": 30000}
    result = _done(stdout="ok\n", stderr="aviso\n", exitCode=2, signal="", executionTime=1500)
    line = _line(_message("completed", args, result))
    assert (line.kind, line.name, line.state, line.text) == ("tool", "shell", "completed", "make test")
    assert line.extra == {"call": "s1", "command": "make test", "cwd": "/repo", "output": "ok\naviso\n", "exit": 2, "ms": 1500}
    # Prazo estourado: o comando e o motivo vêm no erro.
    failed = _line(_message("completed", None, {"status": "error", "error": {"message": "timed out", "command": "sleep 9"}}))
    assert failed.state == "error" and failed.extra["command"] == "sleep 9" and failed.extra["error"] == "timed out"
    # O celular não recebe o comando nem a saída.
    assert "make test" not in render_line(line) and "aviso" not in render_line(line)


def test_saida_longa_guarda_so_a_cauda() -> None:
    text = "".join(f"linha {number}\n" for number in range(3000))
    output = str(_line(_message("completed", {"command": "seq"}, _done(stdout=text))).extra["output"])
    assert len(output) <= SHELL_OUTPUT_LIMIT and output.startswith("…\nlinha ") and output.endswith("linha 2999\n")


def test_delta_concatena_e_o_fim_nao_apaga_o_comando() -> None:
    lines: list[RunLine] = []
    absorb(lines, _delta("um\n"))  # o pedaço pode chegar antes da mensagem da ferramenta
    absorb(lines, _line(_message("running", {"command": "build"})))
    for line in coalesce([_delta("dois\n"), _delta("três\n")]):
        absorb(lines, line)
    [line] = lines
    assert line.extra["output"] == "um\ndois\ntrês\n" and line.extra["command"] == "build" and line.state == "running"
    absorb(lines, _line(_message("completed", None, _done(stdout=""))))
    [line] = lines
    assert (line.state, line.text, line.extra["command"], line.extra["exit"]) == ("completed", "build", "build", 0)
    assert line.extra["output"] == "um\ndois\ntrês\n"
    # Pedaço atrasado não mexe na linha fechada.
    absorb(lines, _delta("tarde\n"))
    assert lines[0].state == "completed" and "tarde" not in str(lines[0].extra["output"])
    absorb(lines, _delta("x" * (SHELL_OUTPUT_LIMIT * 2), call="s2"))
    absorb(lines, _delta("fim", call="s2"))
    assert len(str(lines[1].extra["output"])) <= SHELL_OUTPUT_LIMIT


def test_bloco_de_terminal_no_fio_com_escape() -> None:
    hostile = '<img src=x onerror="a()">'
    lines = [
        RunLine("user", text="vai"),
        _shell(f"echo '{hostile}'", call='s"1', output=f"\x1b[31m{hostile}\x1b[0m\n10%\r100%\n", exit=1, cwd=hostile),
        RunLine("tool", "a.py", "read", "completed", {"call": "r1"}),
    ]
    html = _html(lines, "finished")
    assert 'class="terminal erro" data-call="s&quot;1"' in html and "&gt;_" in html and "código 1" in html
    assert hostile not in html and "&lt;img src=x" in html
    assert "\x1b" not in html and "10%" not in html and "100%" in html
    # O resto das ferramentas continua agrupado na caixa.
    assert "Explorou 1 arquivo" in html and "Rodou" not in html


def test_bloco_rodando_abre_e_interrompido_nao_gira() -> None:
    lines = [RunLine("user", text="vai"), _shell("sleep 60", state="running", output="começou")]
    live = _html(lines, "running")
    assert 'class="terminal rodando" data-call="s1" open' in live and "começou" in live
    stopped = _html(lines, "cancelled")
    assert 'class="terminal parado"' in stopped and "Interrompido" in stopped and '<i class="spin">' not in stopped


class _Proc:
    """`/proc` de mentira: a ponte, os filhos dela e um processo de fora com o mesmo comando."""

    def __init__(self, monkeypatch: pytest.MonkeyPatch) -> None:
        self.table: dict[int, terminals.Process] = {}
        self.marked: set[int] = set()
        self.signals: list[tuple[str, int, int]] = []
        self.stubborn = False
        self.add(1, 0, 1, "init")
        self.add(BRIDGE, 1, 50, "cursor-sdk-bridge")
        monkeypatch.setattr(terminals, "read_processes", lambda: list(self.table.values()))
        monkeypatch.setattr(
            terminals,
            "read_environ",
            lambda pid: f"A=1\0{terminals.MARK}={MARK}\0".encode() if pid in self.marked else b"A=1\0",
        )
        monkeypatch.setattr(terminals.os, "getpid", lambda: 40)
        monkeypatch.setattr(terminals.os, "getpgrp", lambda: 50)
        monkeypatch.setattr(terminals.os, "killpg", self.killpg)
        monkeypatch.setattr(terminals.os, "kill", self.kill)
        monkeypatch.setattr(terminals, "SETTLE", 0.0)

    def add(self, pid: int, ppid: int, pgid: int, *args: str, state: str = "S") -> None:
        self.table[pid] = terminals.Process(pid, ppid, pgid, pid * 10, state, args)

    def killpg(self, pgid: int, number: int) -> None:
        self.signals.append(("group", pgid, number))
        self._die([pid for pid, item in self.table.items() if item.pgid == pgid], number)

    def kill(self, pid: int, number: int) -> None:
        self.signals.append(("pid", pid, number))
        self._die([pid], number)

    def _die(self, pids: list[int], number: int) -> None:
        if not self.stubborn or number == signal.SIGKILL:
            for pid in pids:
                self.table.pop(pid, None)


def test_acha_o_descendente_e_o_adotado_pelo_init(monkeypatch: pytest.MonkeyPatch) -> None:
    proc = _Proc(monkeypatch)
    proc.add(200, BRIDGE, 200, "python3", "-m", "http.server", "8000")
    proc.add(300, 1, 299, "sleep", "600")  # o shell (299) saiu; o marcador ficou
    proc.marked.add(300)
    proc.add(400, 1, 400, "sleep", "600")  # de fora: mesmo comando, sem vínculo com a ponte
    proc.add(500, BRIDGE, 500, "vim", "a.py")  # da ponte, mas de comando nenhum
    commands = [("a", "python3 -m http.server 8000 > /tmp/x.log 2>&1 &"), ("b", "echo oi; nohup sleep 600 &")]
    found = terminals.background(HOST, commands)
    assert [(item.pid, item.call) for item in found] == [(200, "a"), (300, "b")]
    # Sem ponte viva, só o que traz o marcador.
    assert [item.pid for item in terminals.background(terminals.Host(None, MARK), commands)] == [300]


def test_comando_em_curso_nao_aparece_como_segundo_plano(monkeypatch: pytest.MonkeyPatch) -> None:
    proc = _Proc(monkeypatch)
    proc.add(200, BRIDGE, 200, "/bin/bash", "-c", "eval")
    proc.add(201, 200, 200, "sleep", "600")
    assert terminals.background(HOST, [("a", "sleep 600 &")], busy=["sleep 600"]) == []


@pytest.mark.parametrize(
    ("args", "command", "expected"),
    [
        (("/bin/sh", "-c", "a && b"), "a && b", True),
        (("node", "server.js"), "cd web && PORT=3 nohup node server.js > log 2>&1 &", True),
        (("npm run dev",), "npm run dev &", True),
        (("/bin/bash", "./serve.sh"), "./serve.sh &", True),
        (("python", "-c", "import time; time.sleep(9)"), "python -c 'import time; time.sleep(9)' &", True),
        (("sleep", "60"), "sleep 600", False),
        (("bash",), "echo bash", False),
        (("node", "server.js", "--extra"), "node server.js", False),
    ],
)
def test_casamento_do_processo_com_o_comando(args: tuple[str, ...], command: str, expected: bool) -> None:
    assert terminals.matches(args, command) is expected


def test_o_indice_de_comandos_casa_como_matches_e_vale_o_ultimo() -> None:
    commands = [
        "cd web && PORT=3 nohup node server.js > log 2>&1 &",
        "npm run dev &",
        "./serve.sh &",
        "sleep 600",
        "python -c 'import time; time.sleep(9)' &",
        "echo bash",
        "node server.js",
        "node server.js",
        "",
    ]
    processes = [
        ("node", "server.js"),
        ("npm run dev",),
        ("/bin/bash", "./serve.sh"),
        ("sleep", "60"),
        ("sleep", "600"),
        ("python", "-c", "import time; time.sleep(9)"),
        ("bash",),
        ("node", "server.js", "--extra"),
        ("/bin/sh", "-c", "npm run dev &"),
        (),
    ]
    index = terminals._CommandIndex(commands)
    for args in processes:
        expected = [number for number, command in enumerate(commands) if terminals.matches(args, command)]
        assert index.last(args) == (expected[-1] if expected else None), args


def test_o_comando_e_tokenizado_uma_vez_por_varredura() -> None:
    """`background` cruza cada processo da máquina com cada comando do fio: sem guardar, o chat levava segundos."""
    terminals._segments.cache_clear()
    command = "cd web && PORT=3 nohup node server.js > log 2>&1 &"
    for number in range(500):
        terminals.matches(("proc", str(number)), command)
    assert terminals._segments.cache_info().misses == 1


def test_para_o_grupo_e_forca_se_seguir_vivo(monkeypatch: pytest.MonkeyPatch) -> None:
    proc = _Proc(monkeypatch)
    proc.add(300, 1, 299, "sleep", "600")
    proc.marked.add(300)
    proc.stubborn = True
    [target] = terminals.background(HOST, [("b", "sleep 600 &")])
    timers: list[object] = []

    class _Timer:
        daemon = False

        def __init__(self, _grace: float, run: object, args: tuple[object, ...]) -> None:
            timers.append(lambda: run(*args))  # type: ignore[operator]

        def start(self) -> None:
            pass

    monkeypatch.setattr(terminals.threading, "Timer", _Timer)
    assert terminals.kill(HOST, target) is True
    assert proc.signals == [("group", 299, signal.SIGTERM)]
    timers[0]()  # type: ignore[operator]
    assert proc.signals[-1] == ("group", 299, signal.SIGKILL) and 300 not in proc.table


def test_recusa_matar_fora_da_arvore(monkeypatch: pytest.MonkeyPatch) -> None:
    proc = _Proc(monkeypatch)
    proc.add(400, 1, 400, "sleep", "600")  # de fora
    proc.add(200, BRIDGE, 50, "sleep", "600")  # filho no grupo da ponte (e do app)
    for pid, pgid in ((400, 400), (200, 50), (BRIDGE, 50)):
        assert terminals.kill(HOST, terminals.Background("bg", pid, pid * 10, pgid, "sleep 600", "b")) is False
    proc.add(300, 1, 300, "sleep", "600")
    proc.marked.add(300)
    # Pid reusado (outro início) também não.
    assert terminals.kill(HOST, terminals.Background("bg", 300, 1, 300, "sleep 600", "b")) is False
    assert proc.signals == []


def test_grupo_com_estranho_recebe_sinal_um_a_um(monkeypatch: pytest.MonkeyPatch) -> None:
    proc = _Proc(monkeypatch)
    proc.add(300, 1, 300, "sleep", "600")
    proc.marked.add(300)
    proc.add(301, 1, 300, "estranho")
    [target] = terminals.background(HOST, [("b", "sleep 600 &")])
    assert terminals.kill(HOST, target, grace=60) is True
    assert proc.signals == [("pid", 300, signal.SIGTERM)] and 301 in proc.table


def _conversation(monkeypatch: pytest.MonkeyPatch, *lines: RunLine, status: str = "finished"):  # type: ignore[no-untyped-def]
    proc = _Proc(monkeypatch)
    runs, port = _runs()
    port.terminal_host = lambda _account, _cwd: HOST  # type: ignore[attr-defined]
    item = _hold(runs, "agent-1", "repo", "pessoal", "sobe o servidor", status=status)
    item.lines.extend(lines)
    return proc, runs, port


def test_documento_traz_os_terminais(monkeypatch: pytest.MonkeyPatch) -> None:
    proc, runs, _port = _conversation(
        monkeypatch,
        _shell("sleep 600 &", call="a"),
        _shell("make build", call="b", state="running"),
        status="running",
    )
    proc.add(300, 1, 299, "sleep", "600")
    proc.marked.add(300)
    document = runs.editor_document()
    assert document["terminals"] == [
        {"id": "run:b", "title": "make build", "state": "running", "call": "b"},
        {"id": "bg:300:3000", "title": "sleep 600 &", "state": "background", "call": "a"},
    ]
    assert 'class="terminal rodando" data-call="b"' in "".join(document["blocks"])  # type: ignore[arg-type]


def test_acao_stop_terminal_em_segundo_plano(monkeypatch: pytest.MonkeyPatch) -> None:
    proc, runs, port = _conversation(monkeypatch, _shell("sleep 600 &", call="a"))
    proc.add(300, 1, 299, "sleep", "600")
    proc.marked.add(300)
    proc.add(400, 1, 400, "sleep", "600")
    [row] = runs.editor_document()["terminals"]  # type: ignore[misc]
    refused = runs.editor_act({"action": "stopTerminal", "id": "bg:400:4000"})
    assert refused["refused"] == "Esse terminal já terminou." and proc.signals == []
    document = runs.editor_act({"action": "stopTerminal", "id": row["id"]})
    assert proc.signals == [("group", 299, signal.SIGTERM)]
    assert document["terminals"] == [] and document["refused"] == ""
    assert port.cancelled == []


def test_acao_stop_terminal_em_curso_para_a_run(monkeypatch: pytest.MonkeyPatch) -> None:
    proc, runs, _port = _conversation(monkeypatch, _shell("make build", call="b", state="running"), status="running")
    stopped: list[bool] = []
    monkeypatch.setattr(runs, "_editor_stop", lambda: stopped.append(True))
    assert runs.editor_act({"action": "stopTerminal", "id": "run:outro"})["refused"] == "Esse terminal já terminou."
    runs.editor_act({"action": "stopTerminal", "id": "run:b"})
    assert stopped == [True] and proc.signals == []
