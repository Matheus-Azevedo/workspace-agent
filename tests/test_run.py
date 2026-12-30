from conftest import space_args
import json
import socket
import sys
import threading
from pathlib import Path

import pytest

from workspace_agent.__main__ import start, stop
from conftest import space_scope
from workspace_agent.accounts.keys import write_key
from workspace_agent.agent.run_types import Opened, RunRequest
from workspace_agent.agent.runs import Runs
from workspace_agent.agent.sdk_run import lines_from_message
from workspace_agent.core.domain import Folder, KeyGate, KeyRecord
from workspace_agent.core.domain import RunLine
from conftest import with_credential


def _token(prefix: str) -> str:
    return prefix + "".join(chr(97 + index) for index in range(8))


class _Port:
    def __init__(self) -> None:
        self.opened: list[RunRequest] = []
        self.sent: list[tuple[str, str]] = []
        self.cancelled: list[tuple[str, str]] = []
        self.events: list[RunLine] = []
        self.steered: list[tuple[str, str, str]] = []
        self.accept_steer: bool | str = True
        self._count = 0

    def open(self, request: RunRequest) -> Opened:
        self.opened.append(request)
        self._count += 1
        agent = "agent-local" if len(self.opened) == 1 else f"agent-{self._count}"
        return Opened(agent, f"run-{self._count}")

    def send(self, agent_id: str, prompt: str) -> str:
        self.sent.append((agent_id, prompt))
        self._count += 1
        return f"run-{self._count}"

    def pull(self, _agent_id: str, _run_id: str) -> list[RunLine]:
        return list(self.events)

    def steer(self, agent_id: str, run_id: str, text: str) -> bool | str:
        self.steered.append((agent_id, run_id, text))
        return self.accept_steer

    def cancel(self, agent_id: str, run_id: str) -> None:
        self.cancelled.append((agent_id, run_id))

    def close(self) -> None:
        return None


def _recorder():
    def launch(_args: list[str]) -> None:
        return None

    return launch


def _exchange(host: str, port: int, raw: bytes) -> tuple[int, str]:
    with socket.create_connection((host, port), timeout=2) as conn:
        conn.sendall(with_credential(raw))
        data = b""
        while True:
            chunk = conn.recv(4096)
            if not chunk:
                break
            data += chunk
    head, _, body = data.partition(b"\r\n\r\n")
    status = int(head.split(b" ", 2)[1])
    return status, body.decode("utf-8")


def _home(host: str, port: int, method: str, path: str, presented: str | None, payload: dict[str, str] | None = None) -> tuple[int, str]:
    body = b"" if payload is None else json.dumps(payload).encode("utf-8")
    header = f"Authorization: Bearer {presented}\r\n" if presented is not None else ""
    length = f"Content-Length: {len(body)}\r\n" if payload is not None else ""
    raw = (
        f"{method} {path} HTTP/1.1\r\nHost: 127.0.0.1\r\n{header}{length}"
        "Connection: close\r\n\r\n"
    ).encode() + body
    return _exchange(host, port, raw)


def _up(
    tmp_path: Path,
    port: _Port,
    *,
    listed: bool = True,
    key: str | None = None,
    missing_dir: bool = False,
):
    folder = tmp_path / "repo"
    folder.mkdir(exist_ok=True)
    if key is not None:
        write_key(tmp_path / "platform-key.json", key, "Ana", None)
    args = space_args(tmp_path, path=folder, name="repo")
    if missing_dir:
        # O diretório do espaço sumiu do disco depois de criado.
        folder.rmdir()
    from conftest import phone_gateway

    return phone_gateway(
        start(
            launch=_recorder(),
            which=lambda _name: None,
            profile_dir=tmp_path / "profile",
            **args,
            pick=lambda: None,
            key_path=tmp_path / "platform-key.json",
            phone_path=tmp_path / "phone-secret.json",
            run_port=port,
        )
    )


def test_domain_records_run_without_sdk(monkeypatch: pytest.MonkeyPatch) -> None:
    def refuse_socket(*_args: object, **_kwargs: object) -> None:
        raise AssertionError("o domínio abriu um socket")

    monkeypatch.setattr(socket, "socket", refuse_socket)
    # Outro teste da mesma sessão pode ter importado o SDK: o que vale é o domínio não importar.
    monkeypatch.delitem(sys.modules, "cursor_sdk", raising=False)
    key = _token("lida-")
    port = _Port()
    runs = Runs(
        space_scope(Folder("repo", "/tmp/repo")),
        KeyGate(KeyRecord("Ana", None)),
        lambda: key,
        lambda _path: True,
        port,
    )

    outcome = runs.create("repo", "um prompt")
    stored = runs.board.get("agent-local", "run-1")

    assert outcome.status == 201
    assert stored is not None
    assert "cursor_sdk" not in sys.modules
    assert key not in outcome.body
    assert key not in repr(stored.__dict__)


def test_follow_joins_assistant_pieces() -> None:
    key = _token("lida-")
    port = _Port()
    port.events = [
        RunLine("assistant", text="Olá"),
        RunLine("assistant", text=" mundo"),
        RunLine("tool", name="ler", state="concluida"),
        RunLine("assistant", text="Pronto"),
        RunLine("assistant", text="Pronto."),
        RunLine("status", state="finished"),
    ]
    runs = Runs(
        space_scope(Folder("repo", "/tmp/repo")),
        KeyGate(KeyRecord("Ana", None)),
        lambda: key,
        lambda _path: True,
        port,
    )
    runs.create("repo", "um prompt")

    body = runs.follow("agent-local", "run-1").body
    lines = [json.loads(line) for line in body.splitlines()]

    assert [line["text"] for line in lines if line["kind"] == "assistant"] == ["Olá mundo", "Pronto."]
    assert lines[0]["kind"] == "user"
    assert next(line for line in lines if line["kind"] == "tool")["name"] == "ler"


def test_overlapping_follow_reads_the_run_once() -> None:
    key = _token("lida-")
    started = threading.Event()
    release = threading.Event()

    class _Slow(_Port):
        def __init__(self) -> None:
            super().__init__()
            self.pulls = 0

        def pull(self, _agent_id: str, _run_id: str) -> list[RunLine]:
            self.pulls += 1
            started.set()
            assert release.wait(timeout=2)
            return [
                RunLine("assistant", text="uma"),
                RunLine("assistant", text=" resposta"),
                RunLine("status", state="finished"),
            ]

    port = _Slow()
    runs = Runs(
        space_scope(Folder("repo", "/tmp/repo")),
        KeyGate(KeyRecord("Ana", None)),
        lambda: key,
        lambda _path: True,
        port,
    )
    runs.create("repo", "um prompt")
    results: list[str] = []

    def read() -> None:
        results.append(runs.follow("agent-local", "run-1").body)

    first = threading.Thread(target=read)
    first.start()
    assert started.wait(timeout=2)
    second = threading.Thread(target=read)
    second.start()
    release.set()
    first.join(timeout=2)
    second.join(timeout=2)

    assert port.pulls == 1
    assert len(results) == 2
    assert all(result.count("uma resposta") == 1 for result in results)


def test_post_runs_without_key(tmp_path: Path) -> None:
    port = _Port()
    running = _up(tmp_path, port)
    try:
        assert running.home is not None
        secret = running.listener.phone.secret or ""
        status, body = _home(
            running.home.host,
            running.home.port,
            "POST",
            "/runs",
            secret,
            {"folder": "repo", "prompt": "um prompt"},
        )
    finally:
        stop(running)

    assert status == 409
    assert "Sem chave gravada, uma run local não começa." in body
    assert port.opened == []


def test_post_runs_blank_prompt(tmp_path: Path) -> None:
    port = _Port()
    running = _up(tmp_path, port, key=_token("lida-"))
    try:
        assert running.home is not None
        secret = running.listener.phone.secret or ""
        status, body = _home(
            running.home.host,
            running.home.port,
            "POST",
            "/runs",
            secret,
            {"folder": "repo", "prompt": "  "},
        )
    finally:
        stop(running)

    assert status == 400
    assert "Informe o prompt." in body
    assert port.opened == []


def test_post_runs_unknown_folder(tmp_path: Path) -> None:
    port = _Port()
    running = _up(tmp_path, port, key=_token("lida-"))
    try:
        assert running.home is not None
        secret = running.listener.phone.secret or ""
        status, body = _home(
            running.home.host,
            running.home.port,
            "POST",
            "/runs",
            secret,
            {"folder": "outra", "prompt": "um prompt"},
        )
        listed, names = _home(running.home.host, running.home.port, "GET", "/pastas", secret)
    finally:
        stop(running)

    assert status == 404
    assert "Essa pasta não está na lista." in body
    assert port.opened == []
    assert listed == 200
    assert "outra" not in names
    assert "repo" in names


def test_post_runs_missing_directory(tmp_path: Path) -> None:
    port = _Port()
    running = _up(tmp_path, port, key=_token("lida-"), missing_dir=True)
    try:
        assert running.home is not None
        secret = running.listener.phone.secret or ""
        status, body = _home(
            running.home.host,
            running.home.port,
            "POST",
            "/runs",
            secret,
            {"folder": "repo", "prompt": "um prompt"},
        )
    finally:
        stop(running)

    assert status == 404
    assert "Essa pasta não existe." in body
    assert port.opened == []


def test_post_runs_creates_local_agent(tmp_path: Path) -> None:
    key = _token("lida-")
    port = _Port()
    running = _up(tmp_path, port, key=key)
    try:
        assert running.home is not None
        secret = running.listener.phone.secret or ""
        status, body = _home(
            running.home.host,
            running.home.port,
            "POST",
            "/runs",
            secret,
            {"folder": "repo", "prompt": "um prompt"},
        )
    finally:
        stop(running)

    assert status == 201
    assert json.loads(body) == {"agentId": "agent-local", "runId": "run-1", "status": "running"}
    assert port.opened[0].cwd == str(tmp_path / "repo")
    assert port.opened[0].prompt == "um prompt"
    assert port.opened[0].model == "auto"
    assert port.opened[0].cloud is None
    assert port.opened[0].api_key == key
    assert key not in body
    assert secret not in body


def test_get_conversas_lists_the_folder(tmp_path: Path) -> None:
    key = _token("lida-")
    port = _Port()
    running = _up(tmp_path, port, key=key)
    try:
        assert running.home is not None
        secret = running.listener.phone.secret or ""
        created, _ = _home(
            running.home.host,
            running.home.port,
            "POST",
            "/runs",
            secret,
            {"folder": "repo", "prompt": "um prompt"},
        )
        status, body = _home(running.home.host, running.home.port, "GET", "/conversas", secret)
    finally:
        stop(running)

    assert created == 201
    assert status == 200
    assert json.loads(body) == {
        "conversations": [
            {"agentId": "agent-local", "runId": "run-1", "folder": "repo", "status": "running", "title": "um prompt", "open": True}
        ]
    }
    assert secret not in body


def test_get_pastas_lists_folder(tmp_path: Path) -> None:
    port = _Port()
    running = _up(tmp_path, port)
    try:
        assert running.home is not None
        secret = running.listener.phone.secret or ""
        status, body = _home(running.home.host, running.home.port, "GET", "/pastas", secret)
    finally:
        stop(running)

    assert status == 200
    assert json.loads(body) == {
        "folders": [{"name": "repo", "path": str(tmp_path / "repo")}]
    }
    assert secret not in body


def test_get_run_lines_and_log(tmp_path: Path) -> None:
    port = _Port()
    port.events = [
        RunLine("assistant", text="texto-visto"),
        RunLine("tool", name="read", state="completed"),
        RunLine("status", state="finished"),
    ]
    running = _up(tmp_path, port, key=_token("lida-"))
    try:
        assert running.home is not None
        secret = running.listener.phone.secret or ""
        created, _body = _home(
            running.home.host,
            running.home.port,
            "POST",
            "/runs",
            secret,
            {"folder": "repo", "prompt": "prompt-unico"},
        )
        status, body = _home(
            running.home.host,
            running.home.port,
            "GET",
            "/runs/agent-local/run-1",
            secret,
        )
        log = list(running.home.log)
    finally:
        stop(running)

    lines = body.strip().split("\n")
    assert created == 201
    assert status == 200
    assert json.loads(lines[0]) == {"kind": "user", "text": "prompt-unico"}
    assert json.loads(lines[1]) == {"kind": "assistant", "text": "texto-visto"}
    assert json.loads(lines[2]) == {"kind": "tool", "name": "read", "state": "completed"}
    assert json.loads(lines[3]) == {"kind": "status", "state": "finished"}
    assert log[-1] == "GET /runs/agent-local/run-1 200"
    assert all("prompt-unico" not in line and secret not in line for line in log)


def test_post_follow_up_same_agent(tmp_path: Path) -> None:
    port = _Port()
    port.events = [RunLine("status", state="finished")]
    running = _up(tmp_path, port, key=_token("lida-"))
    try:
        assert running.home is not None
        secret = running.listener.phone.secret or ""
        _home(
            running.home.host,
            running.home.port,
            "POST",
            "/runs",
            secret,
            {"folder": "repo", "prompt": "um prompt"},
        )
        _home(running.home.host, running.home.port, "GET", "/runs/agent-local/run-1", secret)
        status, body = _home(
            running.home.host,
            running.home.port,
            "POST",
            "/runs/agent-local",
            secret,
            {"prompt": "outro prompt"},
        )
    finally:
        stop(running)

    assert status == 201
    assert json.loads(body) == {"agentId": "agent-local", "runId": "run-2", "status": "running"}


def test_two_prompts_stay_one_conversation(tmp_path: Path) -> None:
    port = _Port()
    port.events = [RunLine("assistant", text="primeira"), RunLine("status", state="finished")]
    running = _up(tmp_path, port, key=_token("lida-"))
    try:
        assert running.home is not None
        secret = running.listener.phone.secret or ""
        host, home_port = running.home.host, running.home.port
        _home(host, home_port, "POST", "/runs", secret, {"folder": "repo", "prompt": "primeiro"})
        _home(host, home_port, "GET", "/runs/agent-local/run-1", secret)
        port.events = [RunLine("assistant", text="segunda"), RunLine("status", state="finished")]
        _home(host, home_port, "POST", "/runs/agent-local", secret, {"prompt": "segundo"})
        status, listed = _home(host, home_port, "GET", "/conversas", secret)
        _, thread = _home(host, home_port, "GET", "/runs/agent-local/run-2", secret)
    finally:
        stop(running)

    assert status == 200
    assert json.loads(listed)["conversations"] == [
        {"agentId": "agent-local", "runId": "run-2", "folder": "repo", "status": "running", "title": "primeiro", "open": True}
    ]
    texts = [json.loads(line) for line in thread.strip().split("\n")]
    assert [item["text"] for item in texts if item["kind"] == "user"] == ["primeiro", "segundo"]
    assert [item["text"] for item in texts if item["kind"] == "assistant"] == ["primeira", "segunda"]


def test_post_follow_up_while_running(tmp_path: Path) -> None:
    port = _Port()
    running = _up(tmp_path, port, key=_token("lida-"))
    try:
        assert running.home is not None
        secret = running.listener.phone.secret or ""
        _home(
            running.home.host,
            running.home.port,
            "POST",
            "/runs",
            secret,
            {"folder": "repo", "prompt": "um prompt"},
        )
        status, body = _home(
            running.home.host,
            running.home.port,
            "POST",
            "/runs/agent-local",
            secret,
            {"prompt": "outro prompt"},
        )
    finally:
        stop(running)

    assert status == 200
    assert status != 409
    payload = json.loads(body)
    assert payload["agentId"] == "agent-local"
    assert payload["status"] == "running"
    assert port.steered
    assert len(port.opened) == 1


def test_post_queue_while_running(tmp_path: Path) -> None:
    port = _Port()
    running = _up(tmp_path, port, key=_token("lida-"))
    try:
        assert running.home is not None
        secret = running.listener.phone.secret or ""
        _home(
            running.home.host,
            running.home.port,
            "POST",
            "/runs",
            secret,
            {"folder": "repo", "prompt": "um prompt"},
        )
        status, body = _home(
            running.home.host,
            running.home.port,
            "POST",
            "/runs/agent-local",
            secret,
            {"prompt": "espera", "delivery": "queue"},
        )
        _status, thread = _home(
            running.home.host,
            running.home.port,
            "GET",
            "/runs/agent-local/run-1",
            secret,
        )
    finally:
        stop(running)

    assert status == 200
    payload = json.loads(body)
    assert payload["agentId"] == "agent-local"
    assert port.steered == []
    assert len(port.opened) == 1
    assert any(json.loads(line).get("mark") == "Na fila" for line in thread.splitlines() if line.strip())


def test_post_parallel_while_running(tmp_path: Path) -> None:
    port = _Port()
    running = _up(tmp_path, port, key=_token("lida-"))
    try:
        assert running.home is not None
        secret = running.listener.phone.secret or ""
        _home(
            running.home.host,
            running.home.port,
            "POST",
            "/runs",
            secret,
            {"folder": "repo", "prompt": "um prompt"},
        )
        status, body = _home(
            running.home.host,
            running.home.port,
            "POST",
            "/runs/agent-local",
            secret,
            {"prompt": "outra", "delivery": "parallel"},
        )
    finally:
        stop(running)

    assert status == 201
    payload = json.loads(body)
    assert payload["agentId"] != "agent-local"
    assert payload["status"] == "running"
    assert port.steered == []
    assert len(port.opened) == 2
    first = running.runs.board.active("agent-local")
    assert first is not None
    assert first.status == "running"


def test_cancel_run(tmp_path: Path) -> None:
    port = _Port()
    running = _up(tmp_path, port, key=_token("lida-"))
    try:
        assert running.home is not None
        secret = running.listener.phone.secret or ""
        _home(
            running.home.host,
            running.home.port,
            "POST",
            "/runs",
            secret,
            {"folder": "repo", "prompt": "um prompt"},
        )
        status, body = _home(
            running.home.host,
            running.home.port,
            "POST",
            "/runs/agent-local/run-1/cancel",
            secret,
            {},
        )
        opened = len(port.opened)
        again, follow = _home(
            running.home.host,
            running.home.port,
            "GET",
            "/runs/agent-local/run-1",
            secret,
        )
    finally:
        stop(running)

    assert status == 200
    assert json.loads(body) == {"status": "cancelled"}
    assert again == 200
    follow_lines = [json.loads(line) for line in follow.strip().split("\n")]
    assert follow_lines[0] == {"kind": "user", "text": "um prompt"}
    assert follow_lines[-1] == {"kind": "status", "state": "cancelled"}
    assert opened == 1
    assert len(port.opened) == 1


def test_follow_up_after_cancel(tmp_path: Path) -> None:
    port = _Port()
    running = _up(tmp_path, port, key=_token("lida-"))
    try:
        assert running.home is not None
        secret = running.listener.phone.secret or ""
        _home(
            running.home.host,
            running.home.port,
            "POST",
            "/runs",
            secret,
            {"folder": "repo", "prompt": "um prompt"},
        )
        _home(
            running.home.host,
            running.home.port,
            "POST",
            "/runs/agent-local/run-1/cancel",
            secret,
            {},
        )
        status, body = _home(
            running.home.host,
            running.home.port,
            "POST",
            "/runs/agent-local",
            secret,
            {"prompt": "outro prompt"},
        )
    finally:
        stop(running)

    assert status == 201
    assert json.loads(body)["agentId"] == "agent-local"
    assert json.loads(body)["runId"] == "run-2"


def test_cancel_finished_run(tmp_path: Path) -> None:
    port = _Port()
    port.events = [RunLine("status", state="finished")]
    running = _up(tmp_path, port, key=_token("lida-"))
    try:
        assert running.home is not None
        secret = running.listener.phone.secret or ""
        _home(
            running.home.host,
            running.home.port,
            "POST",
            "/runs",
            secret,
            {"folder": "repo", "prompt": "um prompt"},
        )
        _home(running.home.host, running.home.port, "GET", "/runs/agent-local/run-1", secret)
        status, body = _home(
            running.home.host,
            running.home.port,
            "POST",
            "/runs/agent-local/run-1/cancel",
            secret,
            {},
        )
    finally:
        stop(running)

    assert status == 409
    assert "Essa run já não pode ser cancelada." in body
    assert port.cancelled == []


def test_post_runs_without_secret(tmp_path: Path) -> None:
    port = _Port()
    running = _up(tmp_path, port, key=_token("lida-"))
    try:
        assert running.home is not None
        status, _body = _home(
            running.home.host,
            running.home.port,
            "POST",
            "/runs",
            None,
            {"folder": "repo", "prompt": "um prompt"},
        )
    finally:
        stop(running)

    assert status == 401
    assert port.opened == []


def test_slash_command_lists_the_name_and_expands_for_the_run(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        "workspace_agent.agent.commands.user_commands_dir",
        lambda: tmp_path / "sem-comandos-da-maquina",
    )
    port = _Port()
    port.events = [RunLine("status", state="finished")]
    running = _up(tmp_path, port, key=_token("lida-"))
    try:
        assert running.home is not None
        secret = running.listener.phone.secret or ""
        command = tmp_path / "repo" / ".cursor" / "commands"
        command.mkdir(parents=True)
        (command / "opsx-fluxo.md").write_text(
            "---\nname: /opsx-fluxo\ndescription: Fluxo da change\n---\nCorpo unico do comando.\n",
            encoding="utf-8",
        )
        host, home_port = running.home.host, running.home.port
        status, listed = _home(host, home_port, "GET", "/comandos?pasta=repo", secret)
        created, _body = _home(
            host,
            home_port,
            "POST",
            "/runs",
            secret,
            {"folder": "repo", "prompt": "/opsx-fluxo"},
        )
        _, thread = _home(host, home_port, "GET", "/runs/agent-local/run-1", secret)
        logged = list(running.home.log)
    finally:
        stop(running)

    assert status == 200
    assert json.loads(listed)["commands"] == [
        {"name": "/opsx-fluxo", "description": "repo · Fluxo da change"}
    ]
    assert "Corpo unico do comando." not in listed
    assert created == 201
    assert port.opened[0].prompt == "Corpo unico do comando."
    user = [json.loads(line) for line in thread.strip().split("\n") if '"user"' in line]
    assert user[0]["text"] == "/opsx-fluxo"
    assert all("Corpo unico do comando." not in line for line in logged)


def test_machine_command_is_listed_for_the_folder(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    shared = tmp_path / "usuario" / "commands"
    shared.mkdir(parents=True)
    (shared / "todos.md").write_text(
        "---\nname: /todos\ndescription: Para todas as pastas\n---\nTexto de todas.\n",
        encoding="utf-8",
    )
    monkeypatch.setattr("workspace_agent.agent.commands.user_commands_dir", lambda: shared)
    port = _Port()
    port.events = [RunLine("status", state="finished")]
    running = _up(tmp_path, port, key=_token("lida-"))
    try:
        assert running.home is not None
        secret = running.listener.phone.secret or ""
        host, home_port = running.home.host, running.home.port
        status, listed = _home(host, home_port, "GET", "/comandos?pasta=repo", secret)
        created, _body = _home(
            host,
            home_port,
            "POST",
            "/runs",
            secret,
            {"folder": "repo", "prompt": "/todos"},
        )
    finally:
        stop(running)

    assert status == 200
    assert json.loads(listed)["commands"] == [
        {"name": "/todos", "description": "Para todas as pastas"}
    ]
    assert "Texto de todas." not in listed
    assert created == 201
    assert port.opened[0].prompt == "Texto de todas."


def test_folder_command_replaces_the_machine_command(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from workspace_agent.agent.commands import expand_command

    shared = tmp_path / "usuario" / "commands"
    shared.mkdir(parents=True)
    (shared / "todos.md").write_text(
        "---\nname: /todos\ndescription: Da máquina\n---\nTexto da máquina.\n",
        encoding="utf-8",
    )
    local = tmp_path / "repo" / ".cursor" / "commands"
    local.mkdir(parents=True)
    (local / "todos.md").write_text(
        "---\nname: /todos\ndescription: Da pasta\n---\nTexto da pasta.\n",
        encoding="utf-8",
    )
    monkeypatch.setattr("workspace_agent.agent.commands.user_commands_dir", lambda: shared)

    assert expand_command(str(tmp_path / "repo"), "/todos") == "Texto da pasta."


def test_nested_command_lists_and_expands_with_path_name(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from workspace_agent.agent.commands import expand_command, listed_commands

    monkeypatch.setattr(
        "workspace_agent.agent.commands.user_commands_dir",
        lambda: tmp_path / "sem-comandos-da-maquina",
    )
    nested = tmp_path / "repo" / ".cursor" / "commands" / "ops"
    nested.mkdir(parents=True)
    (nested / "foo.md").write_text(
        "---\ndescription: Nested ops\n---\nCorpo nested.\n",
        encoding="utf-8",
    )
    root = tmp_path / "repo" / ".cursor" / "commands"
    (root / "bar.md").write_text("Corpo raiz.\n", encoding="utf-8")

    names = {item.name: item for item in listed_commands(str(tmp_path / "repo"))}
    assert "/ops/foo" in names
    assert names["/ops/foo"].project == "repo"
    assert names["/ops/foo"].description == "Nested ops"
    assert names["/ops/foo"].label == "repo · Nested ops"
    assert "/bar" in names
    assert expand_command(str(tmp_path / "repo"), "/ops/foo") == "Corpo nested."
    assert expand_command(str(tmp_path / "repo"), "/bar extra") == "Corpo raiz.\n\nextra"


def test_child_project_commands_are_listed_under_chosen_folder(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from workspace_agent.agent.commands import expand_command, listed_commands

    monkeypatch.setattr(
        "workspace_agent.agent.commands.user_commands_dir",
        lambda: tmp_path / "sem-comandos-da-maquina",
    )
    project = tmp_path / "Projetos" / "Remote-Agent" / "workspace-agent" / ".cursor" / "commands"
    project.mkdir(parents=True)
    (project / "opsx-fluxo.md").write_text(
        "---\nname: /opsx-fluxo\ndescription: Fluxo da change\n---\nCorpo do fluxo.\n",
        encoding="utf-8",
    )
    other = tmp_path / "Projetos" / "Rastro" / ".cursor" / "commands"
    other.mkdir(parents=True)
    (other / "opsx-fluxo.md").write_text(
        "---\nname: /opsx-fluxo\ndescription: Fluxo do Rastro\n---\nCorpo do rastro.\n",
        encoding="utf-8",
    )

    names = {item.name: item for item in listed_commands(str(tmp_path / "Projetos"))}
    assert "/opsx-fluxo" not in names
    assert "/workspace-agent/opsx-fluxo" in names
    assert "/Rastro/opsx-fluxo" in names
    assert names["/workspace-agent/opsx-fluxo"].project == "workspace-agent"
    assert names["/workspace-agent/opsx-fluxo"].label == "workspace-agent · Fluxo da change"
    assert names["/Rastro/opsx-fluxo"].label == "Rastro · Fluxo do Rastro"
    assert (
        expand_command(str(tmp_path / "Projetos"), "/workspace-agent/opsx-fluxo")
        == "Corpo do fluxo."
    )
    assert expand_command(str(tmp_path / "Projetos"), "/Rastro/opsx-fluxo") == "Corpo do rastro."


def test_command_prefix_of_accented_project_is_ascii(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from workspace_agent.agent.commands import expand_command, listed_commands

    monkeypatch.setattr(
        "workspace_agent.agent.commands.user_commands_dir",
        lambda: tmp_path / "sem-comandos-da-maquina",
    )
    for project, body in (("Justiça", "Corpo da justica."), ("Rastro", "Corpo do rastro.")):
        folder = tmp_path / "Projetos" / project / ".cursor" / "commands"
        folder.mkdir(parents=True)
        (folder / "opsx-fluxo.md").write_text(
            f"---\nname: /opsx-fluxo\ndescription: Fluxo\n---\n{body}\n", encoding="utf-8"
        )

    names = {item.name: item for item in listed_commands(str(tmp_path / "Projetos"))}
    assert "/Justica/opsx-fluxo" in names
    assert names["/Justica/opsx-fluxo"].project == "Justiça"
    assert expand_command(str(tmp_path / "Projetos"), "/Justica/opsx-fluxo") == "Corpo da justica."


def test_folder_with_io_error_does_not_break_command_listing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from workspace_agent.agent.commands import listed_commands

    monkeypatch.setattr(
        "workspace_agent.agent.commands.user_commands_dir",
        lambda: tmp_path / "sem-comandos-da-maquina",
    )
    locked = tmp_path / "Projetos" / "Cofre"
    locked.mkdir(parents=True)
    commands = tmp_path / "Projetos" / "Rastro" / ".cursor" / "commands"
    commands.mkdir(parents=True)
    (commands / "x.md").write_text("Corpo.\n", encoding="utf-8")
    real_is_dir = Path.is_dir

    def is_dir(path: Path) -> bool:
        if path.name == "Cofre":
            raise OSError(5, "Input/output error")
        return real_is_dir(path)

    monkeypatch.setattr(Path, "is_dir", is_dir)

    assert [item.name for item in listed_commands([str(tmp_path / "Projetos")])] == ["/x"]


def test_unknown_slash_stays_as_typed(tmp_path: Path) -> None:
    port = _Port()
    running = _up(tmp_path, port, key=_token("lida-"))
    try:
        assert running.home is not None
        secret = running.listener.phone.secret or ""
        status, body = _home(
            running.home.host,
            running.home.port,
            "POST",
            "/runs",
            secret,
            {"folder": "repo", "prompt": "/nao-existe"},
        )
    finally:
        stop(running)

    assert status == 201
    assert port.opened[0].prompt == "/nao-existe"


def test_command_list_refuses_an_unknown_folder(tmp_path: Path) -> None:
    port = _Port()
    running = _up(tmp_path, port, key=_token("lida-"))
    try:
        assert running.home is not None
        secret = running.listener.phone.secret or ""
        status, body = _home(
            running.home.host,
            running.home.port,
            "GET",
            "/comandos?pasta=outra",
            secret,
        )
    finally:
        stop(running)

    assert status == 404
    assert "Essa pasta não está na lista." in body


def test_tool_line_omits_arguments() -> None:
    class _Block:
        type = "text"
        text = "texto-visto"

    class _Inner:
        content = (_Block(),)

    class _Assistant:
        type = "assistant"
        message = _Inner()

    class _Tool:
        type = "tool_call"
        name = "read"
        status = "completed"
        args = {"segredo": "nao-entra"}
        result = "nao-entra"

    assistant = lines_from_message(_Assistant())
    tool = lines_from_message(_Tool())
    rendered = json.dumps({"name": tool[0].name, "state": tool[0].state})

    assert assistant[0].text == "texto-visto"
    assert tool[0].kind == "tool"
    assert "nao-entra" not in rendered


# 3.10 — o celular pelo guia: cada espaço é uma pasta, nas mesmas rotas e no mesmo corpo de hoje


def _guided(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, *folders: str):
    """Um espaço Acme e o guia. O runtime do espaço sobe sem janela, neste processo, no primeiro pedido."""
    from test_espacos import _machine, _space
    from test_guia import _guide, _Spawns

    monkeypatch.setattr("workspace_agent.agent.commands.user_commands_dir", lambda: tmp_path / "sem-comandos")
    machine = _machine(tmp_path)
    space = _space(machine, "workspace-acme", "ana", *(folders or ("acme-direct",)))
    port = _Port()
    port.events = [RunLine("status", state="finished")]
    spawns = _Spawns(machine, {space.id: port})
    return machine, space, port, spawns, _guide(machine, spawns)


def _command(folder: str, name: str, description: str, body: str) -> None:
    commands = Path(folder) / ".cursor" / "commands"
    commands.mkdir(parents=True, exist_ok=True)
    (commands / f"{name}.md").write_text(f"---\nname: /{name}\ndescription: {description}\n---\n{body}\n", encoding="utf-8")


def test_run_lista_autenticada(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from test_espacos import _space
    from test_guia import _ask

    machine, space, _port, spawns, guide = _guided(tmp_path, monkeypatch, "acme-direct", "acme-core")
    orion = _space(machine, "workspace-orion", "bia", "orion-api")
    try:
        status, body = _ask(guide, "GET", "/pastas")
    finally:
        guide.stop()

    assert status == 200
    assert json.loads(body) == {
        "folders": [
            {"name": "workspace-acme", "path": space.main.path},
            {"name": "workspace-orion", "path": orion.main.path},
        ]
    }
    assert (guide.phone.secret or "") not in body
    assert spawns.calls == []


def test_run_nome_ausente(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from test_guia import _ask

    _machine_root, _space_found, port, spawns, guide = _guided(tmp_path, monkeypatch)
    try:
        answer = _ask(guide, "POST", "/runs", {"folder": "repo", "prompt": "um prompt"})
    finally:
        guide.stop()

    assert answer == (404, "Essa pasta não está na lista.")
    assert port.opened == []
    assert spawns.calls == []


def test_run_diretorio_ausente(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    import shutil

    from test_guia import _ask

    _machine_root, space, port, spawns, guide = _guided(tmp_path, monkeypatch)
    shutil.rmtree(space.main.path)
    try:
        answer = _ask(guide, "POST", "/runs", {"folder": "workspace-acme", "prompt": "um prompt"})
    finally:
        spawns.close()
        guide.stop()

    assert answer == (404, "Essa pasta não existe.")
    assert port.opened == []


def test_run_run_criada(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from test_espacos import ANA_KEY
    from test_guia import _ask

    _machine_root, space, port, spawns, guide = _guided(tmp_path, monkeypatch, "acme-direct", "acme-core")
    main, other = space.folders
    try:
        status, body = _ask(guide, "POST", "/runs", {"folder": "workspace-acme", "prompt": "um prompt"})
    finally:
        spawns.close()
        guide.stop()

    assert status == 201
    assert json.loads(body) == {"agentId": "agent-local", "runId": "run-1", "status": "running"}
    request = port.opened[0]
    assert (request.cwd, request.dirs, request.prompt, request.account) == (main.path, (other.path,), "um prompt", "ana")
    assert request.api_key == ANA_KEY
    assert request.cloud is None
    assert ANA_KEY not in body
    assert (guide.phone.secret or "") not in body


def test_run_lista_sem_o_corpo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from test_guia import _ask

    _machine_root, space, _port, spawns, guide = _guided(tmp_path, monkeypatch)
    _command(space.main.path, "opsx-fluxo", "Fluxo da change", "Corpo unico do comando.")
    try:
        status, body = _ask(guide, "GET", "/comandos?pasta=workspace-acme")
    finally:
        spawns.close()
        guide.stop()

    assert status == 200
    listed = json.loads(body)["commands"]
    assert [item["name"] for item in listed] == ["/opsx-fluxo"]
    assert "Fluxo da change" in listed[0]["description"]
    assert "Corpo unico do comando." not in body


def test_run_comandos_de_dois_diretorios(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from test_guia import _ask

    _machine_root, space, _port, spawns, guide = _guided(tmp_path, monkeypatch, "acme-direct", "acme-core")
    main, other = space.folders
    _command(main.path, "deploy", "Publica", "Corpo do deploy.")
    _command(other.path, "teste", "Testa", "Corpo do teste.")
    try:
        status, body = _ask(guide, "GET", "/comandos?pasta=workspace-acme")
    finally:
        spawns.close()
        guide.stop()

    assert status == 200
    assert {item["name"] for item in json.loads(body)["commands"]} >= {"/deploy", "/teste"}


def test_run_a_run_recebe_o_corpo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from test_guia import _ask

    _machine_root, space, port, spawns, guide = _guided(tmp_path, monkeypatch)
    _command(space.main.path, "opsx-fluxo", "Fluxo da change", "Corpo unico do comando.")
    try:
        created, _body = _ask(guide, "POST", "/runs", {"folder": "workspace-acme", "prompt": "/opsx-fluxo"})
        _status, thread = _ask(guide, "GET", "/runs/agent-local/run-1")
        logged = list(guide.home.log)
    finally:
        spawns.close()
        guide.stop()

    assert created == 201
    assert port.opened[0].prompt == "Corpo unico do comando."
    user = [json.loads(line) for line in thread.strip().split("\n") if '"user"' in line]
    assert user[0]["text"] == "/opsx-fluxo"
    assert all("Corpo unico do comando." not in line for line in logged)
