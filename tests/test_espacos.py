"""Cenários de `espacos`: modelo, dados isolados, escopo constante e um processo por espaço. Sem rede."""

from __future__ import annotations

import builtins
import io
import json
import os
import socket
from pathlib import Path

import pytest

from workspace_agent.core.copy_store import put_account
from workspace_agent.core.domain import Folder, Space, space_id_for, validate_space
from workspace_agent.core.spaces import create_space, list_spaces, read_space, space_dir, workspace_file
from workspace_agent.space.editor_settings import EditorSettings
from conftest import saved_text


def _dirs(tmp_path: Path, *names: str) -> tuple[Folder, ...]:
    made: list[Folder] = []
    for name in names:
        path = tmp_path / "disco" / name
        path.mkdir(parents=True, exist_ok=True)
        made.append(Folder(name, str(path)))
    return tuple(made)


def _space(tmp_path: Path, name: str, account: str, *folders: str) -> Space:
    space, error = create_space(tmp_path, name, account, _dirs(tmp_path, *folders))
    assert error is None and space is not None
    return space


# 1.13 — modelo de espaço


def test_espaco_espaco_aceito(tmp_path: Path) -> None:
    folders = _dirs(tmp_path, "acme-direct", "acme-core")
    space, error = create_space(tmp_path, "workspace-acme", "ana", folders)
    assert error is None and space is not None
    stored = read_space(tmp_path, space.id)
    assert stored is not None
    assert [item.path for item in stored.folders] == [item.path for item in folders]
    assert stored.main.path == folders[0].path
    assert stored.account == "ana"
    assert space.id == "workspace-acme"
    workspace = json.loads(workspace_file(tmp_path, stored).read_text(encoding="utf-8"))
    assert [item["path"] for item in workspace["folders"]] == [item.path for item in folders]


def test_espaco_nome_repetido(tmp_path: Path) -> None:
    _space(tmp_path, "workspace-acme", "ana", "acme-direct")
    before = sorted(str(item) for item in (tmp_path / "espacos").rglob("*"))
    space, error = create_space(tmp_path, "Workspace-Acme", "bia", _dirs(tmp_path, "outro"))
    assert space is None
    assert error == "duplicate_space"
    assert sorted(str(item) for item in (tmp_path / "espacos").rglob("*")) == before
    assert [item.name for item in list_spaces(tmp_path)] == ["workspace-acme"]


def test_espaco_sem_diretorio(tmp_path: Path) -> None:
    space, error = create_space(tmp_path, "workspace-orion", "ana", ())
    assert space is None
    assert error == "no_folder"
    assert not (tmp_path / "espacos").exists()


def test_espaco_dominio_sem_disco(monkeypatch: pytest.MonkeyPatch) -> None:
    def refuse(*_args: object, **_kwargs: object) -> None:
        raise AssertionError("o domínio abriu arquivo ou socket")

    monkeypatch.setattr(socket, "socket", refuse)
    monkeypatch.setattr(builtins, "open", refuse)
    monkeypatch.setattr(io, "open", refuse)
    monkeypatch.setattr(os, "open", refuse)
    monkeypatch.setattr(os, "stat", refuse)
    monkeypatch.setattr(os, "listdir", refuse)
    refused = validate_space("workspace-acme", "ana", (Folder("acme", "acme-direct"),))
    assert refused == "relative_path"
    assert validate_space("workspace-acme", "ana", (Folder("acme", "/disco/acme"),)) is None
    assert validate_space("x", "ana", (Folder("a", "/a"), Folder("a", "/b"))) == "duplicate_name"
    assert space_id_for("Workspace Acme", ("workspace-acme",)) == "workspace-acme-2"


# 1.14 — dados do espaço


def _board(tmp_path: Path, space: Space, **kwargs: object) -> EditorSettings:
    return EditorSettings(
        space_dir(tmp_path, space.id),
        machine_root=tmp_path,
        account=space.account,
        **kwargs,  # type: ignore[arg-type]
    )


def _apply(board: EditorSettings, action: dict[str, object], pick=lambda: None) -> str | None:
    from workspace_agent.core.folders import Folders
    from workspace_agent.core.domain import Catalog
    from workspace_agent.network.phone import Phone
    from workspace_agent.network.tunnel import Tunnel

    return board.apply(
        action,
        folders=Folders(Catalog(), board.root / "folders.json"),
        phone=Phone(board.machine_root / "phone-secret.json", "wsa_segredo"),
        tunnel=Tunnel(lambda _port, _drop: None),  # type: ignore[arg-type, return-value]
        pick=pick,
    )


def test_espaco_servidor_de_um_espaco(tmp_path: Path) -> None:
    put_account(tmp_path / "accounts.json", "ana", "Ana", "ana@acme.example", "crsr_ana_123456")
    acme = _space(tmp_path, "workspace-acme", "ana", "acme-direct")
    orion = _space(tmp_path, "workspace-orion", "ana", "orion-api")
    board = _board(tmp_path, acme)
    other = _board(tmp_path, orion)
    assert _apply(board, {"action": "addServer", "name": "Jira", "form": "address", "url": "https://jira.example/mcp"}) is None
    stored = json.loads((space_dir(tmp_path, acme.id) / "mcp.json").read_text(encoding="utf-8"))
    assert [item["name"] for item in stored["servers"]] == ["Jira"]
    assert stored["servers"][0]["account"] == "ana"
    assert not (space_dir(tmp_path, orion.id) / "mcp.json").exists()
    assert not (tmp_path / "mcp.json").exists()
    assert [item["name"] for item in board.servers.listed()] == ["Jira"]
    assert other.servers.listed() == []
    assert other.servers_for_run("ana") == {}


def test_espaco_conta_compartilhada(tmp_path: Path) -> None:
    put_account(tmp_path / "accounts.json", "ana", "Ana", "ana@acme.example", "crsr_ana_123456")
    put_account(tmp_path / "accounts.json", "bia", "Bia", "bia@orion.example", "crsr_bia_123456")
    acme = _space(tmp_path, "workspace-acme", "ana", "acme-direct")
    loja = _space(tmp_path, "workspace-loja", "ana", "loja-api")
    first = _board(tmp_path, acme)
    second = _board(tmp_path, loja)
    assert first.key_of("ana") == second.key_of("ana") == "crsr_ana_123456"
    assert first.ctx.accounts_path() == second.ctx.accounts_path() == tmp_path / "accounts.json"
    assert _apply(first, {"action": "relogin", "id": "ana"}) is None
    assert _apply(second, {"action": "relogin", "id": "ana"}) is None
    assert (tmp_path / "browser" / "ana").is_dir()
    assert sorted(item.name for item in (tmp_path / "browser").iterdir()) == ["ana", "bia"]
    assert first.accounts.profile_label() == second.accounts.profile_label() == "browser/ana"
    assert not (space_dir(tmp_path, acme.id) / "browser").exists()
    assert not (space_dir(tmp_path, acme.id) / "accounts.json").exists()


def _plugin(tmp_path: Path, name: str, skill: str) -> Path:
    folder = tmp_path / "fontes" / name
    (folder / ".cursor-plugin").mkdir(parents=True)
    (folder / ".cursor-plugin" / "plugin.json").write_text(json.dumps({"name": name}), encoding="utf-8")
    skill_dir = folder / "skills" / skill
    skill_dir.mkdir(parents=True)
    (skill_dir / "SKILL.md").write_text(f"---\nname: {skill}\ndescription: Faz {skill}.\n---\n", encoding="utf-8")
    return folder


def _skill_names(board: EditorSettings) -> set[str]:
    return {item["name"] for group in board.skills.listed()["groups"] for item in group["items"]}  # type: ignore[index]


def test_espaco_skill_de_plugin(tmp_path: Path) -> None:
    put_account(tmp_path / "accounts.json", "ana", "Ana", None, "crsr_ana_123456")
    acme = _space(tmp_path, "workspace-acme", "ana", "acme-direct")
    orion = _space(tmp_path, "workspace-orion", "ana", "orion-api")
    source = _plugin(tmp_path, "quadros", "desenhar-quadro")
    board = _board(tmp_path, acme, skill_roots=(None, None, None))
    other = _board(tmp_path, orion, skill_roots=(None, None, None))
    assert _apply(board, {"action": "addPlugin", "origin": "machine"}, pick=lambda: str(source)) is None
    assert "desenhar-quadro" in _skill_names(board)
    assert "desenhar-quadro" in {item["name"] for item in board.run_skills()}
    assert "desenhar-quadro" not in _skill_names(other)
    assert "desenhar-quadro" not in {item["name"] for item in other.run_skills()}


def test_espaco_skill_da_maquina(tmp_path: Path) -> None:
    put_account(tmp_path / "accounts.json", "ana", "Ana", None, "crsr_ana_123456")
    agents = tmp_path / "home" / ".agents" / "skills" / "revisar"
    agents.mkdir(parents=True)
    (agents / "SKILL.md").write_text("---\nname: revisar\ndescription: Revisa.\n---\n", encoding="utf-8")
    acme = _space(tmp_path, "workspace-acme", "ana", "acme-direct")
    orion = _space(tmp_path, "workspace-orion", "ana", "orion-api")
    roots = (None, None, tmp_path / "home" / ".agents" / "skills")
    board = _board(tmp_path, acme, skill_roots=roots)
    other = _board(tmp_path, orion, skill_roots=roots)
    assert "revisar" in _skill_names(board)
    assert "revisar" in _skill_names(other)
    assert _apply(board, {"action": "toggleSkill", "name": "revisar"}) is None
    assert "revisar" not in {item["name"] for item in board.run_skills()}
    assert "revisar" in {item["name"] for item in other.run_skills()}
    assert json.loads((space_dir(tmp_path, acme.id) / "skills.json").read_text(encoding="utf-8")) == {"disabled": ["revisar"]}
    assert not (space_dir(tmp_path, orion.id) / "skills.json").exists()


def test_espaco_janela_nao_troca_conta_nem_pasta(tmp_path: Path) -> None:
    put_account(tmp_path / "accounts.json", "ana", "Ana", None, "crsr_ana_123456")
    put_account(tmp_path / "accounts.json", "bia", "Bia", None, "crsr_bia_123456", active=False)
    acme = _space(tmp_path, "workspace-acme", "ana", "acme-direct")
    board = _board(tmp_path, acme)
    before = (tmp_path / "accounts.json").read_text(encoding="utf-8")
    assert _apply(board, {"action": "activate", "id": "bia"}) == "fixed"
    assert _apply(board, {"action": "selectFolder", "name": "acme-direct"}) == "fixed"
    assert (tmp_path / "accounts.json").read_text(encoding="utf-8") == before
    assert board.ctx.own_account() == "ana"


# Ajudantes do runtime de um espaço: SDK falso, janela falsa, escutas em 127.0.0.1 porta 0.

ANA_KEY = "crsr_ana_chave_123456"
BIA_KEY = "crsr_bia_chave_654321"


class _Window:
    def __init__(self) -> None:
        self.code: int | None = None
        self.terminated = False

    def poll(self) -> int | None:
        return self.code

    def terminate(self) -> None:
        self.terminated = True
        self.code = 0


class _Launches:
    def __init__(self) -> None:
        self.calls: list[list[str]] = []
        self.options: list[dict[str, object]] = []
        self.windows: list[_Window] = []

    def __call__(self, args: list[str], **kwargs: object) -> _Window:
        self.calls.append(list(args))
        self.options.append(kwargs)
        window = _Window()
        self.windows.append(window)
        return window


class _SlowPort:
    """A run fica em curso até `finish()`; aí a porta entrega o texto final e o fim."""

    def __init__(self) -> None:
        self.opened: list[object] = []
        self.resumed: list[object] = []
        self.sent: list[tuple[str, str]] = []
        self.done = False
        self.closed = False
        self._count = 0

    def open(self, request: object) -> object:
        from workspace_agent.agent.run_types import Opened

        self.opened.append(request)
        self._count += 1
        return Opened(f"agent-{self._count}", f"run-{self._count}")

    def send(self, agent_id: str, prompt: str) -> str:
        self.sent.append((agent_id, prompt))
        self._count += 1
        return f"run-{self._count}"

    def pull(self, _agent_id: str, _run_id: str) -> list[object]:
        from workspace_agent.core.domain import RunLine

        if not self.done:
            return []
        return [RunLine("assistant", text="pronto no fim"), RunLine("status", state="finished")]

    def finish(self) -> None:
        self.done = True

    def close(self) -> None:
        self.closed = True


def _done_port():
    """A porta de `test_run` com a run terminada na primeira puxada: fechar não espera por ela."""
    from test_run import _Port
    from workspace_agent.core.domain import RunLine

    port = _Port()
    port.events = [RunLine("status", state="finished")]
    return port


def _machine(tmp_path: Path, active: str = "ana") -> Path:
    machine = tmp_path / "maquina"
    machine.mkdir(parents=True, exist_ok=True)
    put_account(machine / "accounts.json", "ana", "Ana", None, ANA_KEY, active=active == "ana")
    put_account(machine / "accounts.json", "bia", "Bia", None, BIA_KEY, active=active == "bia")
    return machine


def _open_space(machine: Path, space: Space, port: object, launches: _Launches | None = None, **kwargs: object):
    """O runtime do espaço neste processo. `_phone` fala com ele por uma escuta da casa de teste."""
    from conftest import phone_gateway
    from workspace_agent.application import open_application

    app = open_application(
        space=space.id,
        data_root=machine,
        run_port=port,
        launch=launches if launches is not None else _Launches(),
        which=lambda name: "/usr/bin/code-oss" if name == "code-oss" else None,
        pick=lambda: None,
        **kwargs,
    )
    phone_gateway(app.running, machine / "phone-secret.json")
    return app


def _phone(app, method: str, path: str, payload: dict[str, str] | None = None) -> tuple[int, str]:
    from test_run import _home

    home = app.running.home
    return _home(home.host, home.port, method, path, home.phone.secret, payload)


def _local(app, method: str, path: str) -> tuple[int, str]:
    from test_run import _home

    listener = app.running.listener
    return _home(listener.host, listener.port, method, path, None)


def _snapshot(root: Path) -> dict[str, tuple[int, int]]:
    return {str(item): (item.stat().st_mtime_ns, item.stat().st_size) for item in root.rglob("*") if item.is_file()}


def _until(check, timeout: float = 5.0) -> bool:
    import time

    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if check():
            return True
        time.sleep(0.02)
    return check()


# 1.15 — escopo constante e várias raízes


def test_espaco_outra_conta_ativa_no_arquivo(tmp_path: Path) -> None:
    machine = _machine(tmp_path, active="bia")
    space = _space(machine, "workspace-acme", "ana", "acme-direct")
    port = _done_port()
    app = _open_space(machine, space, port)
    try:
        status, _body = _phone(app, "POST", "/runs", {"folder": "workspace-acme", "prompt": "primeira"})
        assert status == 201
        put_account(machine / "accounts.json", "bia", "Bia", None, BIA_KEY, active=True)
        status, _body = _phone(app, "POST", "/runs", {"folder": "workspace-acme", "prompt": "segunda"})
        assert status == 201
    finally:
        _close(app)
    assert [request.account for request in port.opened] == ["ana", "ana"]
    assert [request.api_key for request in port.opened] == [ANA_KEY, ANA_KEY]


def test_espaco_duas_conversas_em_paralelo(monkeypatch: pytest.MonkeyPatch) -> None:
    import fake_sdk
    from workspace_agent.agent.run_types import RunRequest
    from workspace_agent.agent.sdk_run import SdkPort

    sdk = fake_sdk.install(monkeypatch)
    port = SdkPort()
    try:
        first = RunRequest(ANA_KEY, "/disco/a", "na raiz a")
        first.account = "ana"
        second = RunRequest(ANA_KEY, "/disco/b", "na raiz b")
        second.account = "ana"
        opened_a = port.open(first)
        opened_b = port.open(second)
        port.send(opened_a.agent_id, "continua a")
        port.steer(opened_a.agent_id, opened_a.run_id, "corrige a")
        again = RunRequest(ANA_KEY, "/disco/a", "volta em a")
        again.account = "ana"
        again.agent_id = "agent-salvo"
        port.resume(again)
    finally:
        port.close()
    client_a = sdk.clients["/disco/a"]
    client_b = sdk.clients["/disco/b"]
    assert ("send", opened_a.agent_id, "continua a") in client_a.calls
    assert ("steer", opened_a.agent_id, "corrige a") in client_a.calls
    assert ("resume", "agent-salvo", "") in client_a.calls
    assert all(call[1] == opened_b.agent_id for call in client_b.calls)
    assert not hasattr(port, "_current")


def test_espaco_run_com_dois_diretorios(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    import fake_sdk
    from conftest import space_scope
    from test_run import _Port
    from workspace_agent.core.domain import KeyGate, KeyRecord
    from workspace_agent.agent.run_types import RunRequest
    from workspace_agent.agent.runs import Runs
    from workspace_agent.agent.sdk_run import SdkPort

    first, second = _dirs(tmp_path, "a", "b")
    port = _Port()
    runs = Runs(
        space_scope(first, second, name="workspace-acme", account="ana"),
        KeyGate(KeyRecord("Ana", None)),
        lambda: ANA_KEY,
        lambda path: Path(path).is_dir(),
        port,
        lambda: "auto",
    )
    assert runs.create("workspace-acme", "um prompt").status == 201
    assert port.opened[0].cwd == first.path
    assert port.opened[0].dirs == (second.path,)
    stored = runs.board.listed()[0]
    assert (stored.cwd, stored.dirs) == (first.path, (second.path,))

    sdk = fake_sdk.install(monkeypatch)
    real = SdkPort()
    try:
        request = RunRequest(ANA_KEY, first.path, "um prompt", (second.path,))
        request.account = "ana"
        real.open(request)
    finally:
        real.close()
    assert sdk.local[0].kwargs["cwd"] == first.path
    assert sdk.local[0].kwargs["dirs"] == [second.path]


def test_espaco_ordem_trocada(tmp_path: Path) -> None:
    from conftest import space_scope
    from test_chat import _ResumePort
    from workspace_agent.core.copy_store import write_conversations
    from workspace_agent.core.domain import KeyGate, KeyRecord
    from workspace_agent.agent.runs import Runs

    first, second = _dirs(tmp_path, "a", "b")

    def runs_for(*roots: Folder, port: object) -> Runs:
        return Runs(
            space_scope(*roots, name="workspace-acme", account="ana"),
            KeyGate(KeyRecord("Ana", None)),
            lambda: ANA_KEY,
            lambda path: Path(path).is_dir(),
            port,
            lambda: "auto",
        )

    born = _ResumePort()
    runs = runs_for(first, second, port=born)
    assert runs.create("workspace-acme", "nasce em a").status == 201
    agent_id = born.opened[0]
    agent = runs.board.listed()[0].agent_id
    runs.board.listed()[0].status = "finished"
    runs.board.release(agent, runs.board.listed()[0].run_id)
    write_conversations(tmp_path, runs, "ana", ())
    del agent_id

    later = _ResumePort()
    swapped = runs_for(second, first, port=later)
    swapped.restore(tmp_path / "conversations.json")
    assert swapped.send(agent, "continua").status in {200, 201, 202}
    assert later.resumed[0].cwd == first.path
    assert later.resumed[0].dirs == (second.path,)


def test_espaco_comandos_das_duas_raizes(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from conftest import space_scope
    from test_run import _Port
    from workspace_agent.core.domain import KeyGate, KeyRecord
    from workspace_agent.agent.runs import Runs

    monkeypatch.setattr("workspace_agent.agent.commands.user_commands_dir", lambda: tmp_path / "sem-comandos")
    first, second = _dirs(tmp_path, "a", "b")
    for folder, name in ((first, "deploy"), (second, "teste")):
        commands = Path(folder.path) / ".cursor" / "commands"
        commands.mkdir(parents=True)
        (commands / f"{name}.md").write_text(f"Corpo de {name}.\n", encoding="utf-8")
    runs = Runs(
        space_scope(first, second, name="workspace-acme", account="ana"),
        KeyGate(KeyRecord("Ana", None)),
        lambda: ANA_KEY,
        lambda path: Path(path).is_dir(),
        _Port(),
        lambda: "auto",
    )
    slash = {item["name"] for item in runs.editor_document()["slash"]}
    assert {"/deploy", "/teste"} <= slash
    listed = json.loads(runs.list_commands("workspace-acme").body)
    assert {item["name"] for item in listed["commands"]} >= {"/deploy", "/teste"}
    assert runs.conversations.for_agent("/teste") == "Corpo de teste."


# 1.16 — um processo por espaço


def _close(app, poll: float = 0.05) -> None:
    from workspace_agent.application import close_application

    close_application(app, poll)


def test_espaco_atalho_duas_vezes(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from test_run import _Port
    from workspace_agent import __main__ as runtime
    from workspace_agent.core.spaces import SpaceBusy, read_runtime

    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "xdg"))
    machine = _machine(tmp_path / "xdg" / "workspace-agent")
    machine = tmp_path / "xdg" / "workspace-agent" / "maquina"
    space = _space(machine, "workspace-acme", "ana", "acme-direct")
    first = _Launches()
    app = _open_space(machine, space, _Port(), first)
    root = space_dir(machine, space.id)
    try:
        before = _snapshot(root)
        runtime_before = read_runtime(root / "runtime.json")
        second = _Launches()
        with pytest.raises(SpaceBusy):
            _open_space(machine, space, _Port(), second)
        assert second.calls == []
        assert _snapshot(root) == before
        assert runtime.bring_to_front(
            space.id,
            data_root=machine,
            launch=second,
            which=lambda name: "/usr/bin/code-oss" if name == "code-oss" else None,
        )
        assert len(second.calls) == 1
        assert f"--user-data-dir={root / 'editor'}" in second.calls[0]
        assert "--wait" not in second.calls[0]
        assert _snapshot(root) == before
        brought: list[str] = []
        monkeypatch.setattr(runtime, "data_home", lambda: machine)
        monkeypatch.setattr(runtime, "bring_to_front", lambda found: brought.append(found))
        with pytest.raises(SystemExit) as leaving:
            runtime.main(["--espaco", space.id])
        assert leaving.value.code == 0
        assert brought == [space.id]
        assert read_runtime(root / "runtime.json") == runtime_before
        assert _snapshot(root) == before
        assert len(first.calls) == 1
        assert first.windows[0].terminated is False
    finally:
        _close(app)


def test_espaco_dois_espacos_abertos(tmp_path: Path) -> None:
    from test_run import _Port
    from workspace_agent.core.spaces import read_runtime

    machine = _machine(tmp_path)
    acme = _space(machine, "workspace-acme", "ana", "acme-direct")
    orion = _space(machine, "workspace-orion", "bia", "orion-api")
    launches = _Launches()
    first = _open_space(machine, acme, _Port(), launches)
    try:
        second = _open_space(machine, orion, _Port(), launches)
        try:
            assert len(launches.calls) == 2
            assert f"--user-data-dir={space_dir(machine, acme.id) / 'editor'}" in launches.calls[0]
            assert f"--user-data-dir={space_dir(machine, orion.id) / 'editor'}" in launches.calls[1]
            assert all(window.poll() is None for window in launches.windows)
            ports = {
                read_runtime(space_dir(machine, item.id) / "runtime.json")["port"]  # type: ignore[index]
                for item in (acme, orion)
            }
            assert ports == {first.running.listener.port, second.running.listener.port}
            assert len(ports) == 2
            assert _local(first, "GET", "/editor/chat")[0] == 200
            assert _local(second, "GET", "/editor/chat")[0] == 200
            assert first.running.scope.account == "ana"
            assert second.running.scope.account == "bia"
        finally:
            _close(second)
    finally:
        _close(first)


def test_espaco_fechar_com_outro_espaco_aberto(tmp_path: Path) -> None:
    from test_run import _Port
    from workspace_agent.core.spaces import lock_is_free

    machine = _machine(tmp_path)
    acme = _space(machine, "workspace-acme", "ana", "acme-direct")
    orion = _space(machine, "workspace-orion", "bia", "orion-api")
    from test_guia import _ask, _guide, _Spawns

    launches = _Launches()
    first = _open_space(machine, acme, _Port(), launches)
    second = _open_space(machine, orion, _Port(), launches)
    spawns = _Spawns(machine)
    guide = _guide(machine, spawns)
    try:
        host, port = first.running.listener.host, first.running.listener.port
        _close(first)
        with pytest.raises(OSError):
            socket.create_connection((host, port), timeout=1)
        assert not (space_dir(machine, acme.id) / "runtime.json").exists()
        assert lock_is_free(space_dir(machine, acme.id) / "espaco.lock")
        assert launches.windows[0].terminated is True
        assert launches.windows[1].terminated is False
        assert _local(second, "GET", "/editor/chat")[0] == 200
        assert (space_dir(machine, orion.id) / "runtime.json").is_file()
        status, body = _phone(second, "GET", "/pastas")
        assert status == 200
        assert "workspace-orion" in body
        # O guia continua respondendo ao celular e alcança o espaço que ficou aberto.
        status, body = _ask(guide, "GET", "/pastas")
        assert status == 200
        assert [item["name"] for item in json.loads(body)["folders"]] == ["workspace-acme", "workspace-orion"]
        assert _ask(guide, "GET", "/comandos?pasta=workspace-orion")[0] == 200
        assert spawns.calls == []
    finally:
        _close(second)
        guide.stop()


def test_espaco_fechar_com_run_em_curso(tmp_path: Path) -> None:
    import threading

    from workspace_agent.core.spaces import lock_is_free

    machine = _machine(tmp_path)
    acme = _space(machine, "workspace-acme", "ana", "acme-direct")
    root = space_dir(machine, acme.id)
    launches = _Launches()
    port = _SlowPort()
    app = _open_space(machine, acme, port, launches)
    status, _body = _phone(app, "POST", "/runs", {"folder": "workspace-acme", "prompt": "uma run longa"})
    assert status == 201
    closing = threading.Thread(target=_close, args=(app,), daemon=True)
    closing.start()
    try:
        assert _until(lambda: launches.windows[0].terminated)
        assert app.running.window_open is False
        closing.join(0.3)
        assert closing.is_alive()
        assert not lock_is_free(root / "espaco.lock")
        assert (root / "runtime.json").is_file()
        assert app.running.process.running is True
    finally:
        port.finish()
        closing.join(5)
    assert not closing.is_alive()
    assert app.running.process.running is False
    assert port.closed is True
    assert not (root / "runtime.json").exists()
    assert lock_is_free(root / "espaco.lock")
    stored = saved_text(root)
    assert "pronto no fim" in stored
    notes = " ".join(note.text for note in app.running.listener.journal.entries())
    assert "run em curso" in notes


# 2.10 — a janela identifica o espaço


def _fake_electron(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Um Electron compilado de mentira: a janela sai por ele e leva o ambiente do espaço."""
    root = tmp_path / "code-oss"
    binary = root / ".build" / "electron" / "code-oss"
    binary.parent.mkdir(parents=True)
    binary.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    binary.chmod(0o755)
    monkeypatch.setenv("WORKSPACE_AGENT_CODE_OSS", str(root))
    return binary


def _colored(machine: Path, name: str, account: str, color: str, *folders: str) -> Space:
    space, error = create_space(machine, name, account, _dirs(machine, *folders), color=color)
    assert error is None and space is not None
    return space


def test_espaco_duas_janelas_lado_a_lado(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from test_run import _Port

    _fake_electron(tmp_path, monkeypatch)
    machine = _machine(tmp_path)
    acme = _colored(machine, "workspace-acme", "ana", "#8b0000", "acme-direct", "acme-core")
    orion = _colored(machine, "workspace-orion", "bia", "#00508b", "orion-api")
    launches = _Launches()
    first = _open_space(machine, acme, _Port(), launches)
    second = _open_space(machine, orion, _Port(), launches)
    try:
        for index, (space, color) in enumerate(((acme, "#8b0000"), (orion, "#00508b"))):
            root = space_dir(machine, space.id)
            args = launches.calls[index]
            assert f"--user-data-dir={root / 'editor'}" in args
            assert f"--extensions-dir={root / 'editor' / 'extensions'}" in args
            assert args[-1] == str(workspace_file(machine, space))
            env = launches.options[index]["env"]
            assert env["WORKSPACE_AGENT_ESPACO"] == space.id  # type: ignore[index]
            assert env["WORKSPACE_AGENT_LISTENER"].startswith("http://127.0.0.1:")  # type: ignore[index]
            assert env["WORKSPACE_AGENT_CREDENTIAL"] == "wsi_credencial-de-teste"  # type: ignore[index]
            settings = json.loads((root / "editor" / "User" / "settings.json").read_text(encoding="utf-8"))
            assert settings["window.title"] == space.name
            for theme in ("Dark+", "Cursor Dark", "Cursor Light"):
                assert settings["workbench.colorCustomizations"][f"[{theme}]"]["titleBar.activeBackground"] == color
            assert "titleBar.activeBackground" not in settings["workbench.colorCustomizations"]
            workspace = json.loads(workspace_file(machine, space).read_text(encoding="utf-8"))
            assert [item["path"] for item in workspace["folders"]] == [item.path for item in space.folders]
        assert launches.calls[0] != launches.calls[1]
    finally:
        _close(second)
        _close(first)


def test_espaco_troca_de_tema(tmp_path: Path) -> None:
    from workspace_agent.core.copy_store import ensure_editor_dir

    machine = _machine(tmp_path)
    space = _colored(machine, "workspace-acme", "ana", "#8b0000", "acme-direct")
    editor = space_dir(machine, space.id) / "editor"
    ensure_editor_dir(editor, space_name=space.name, space_color=space.color)
    board = _board(machine, space)
    assert _apply(board, {"action": "theme", "id": "cdark"}) is None
    settings_path = editor / "User" / "settings.json"
    assert json.loads(settings_path.read_text(encoding="utf-8"))["workbench.colorTheme"] == "Cursor Dark"
    # A janela abre de novo (com ou sem a cor na chamada): a cor do espaço continua em cada tema.
    for color in (space.color, ""):
        ensure_editor_dir(editor, space_name=space.name, space_color=color)
        after = json.loads(settings_path.read_text(encoding="utf-8"))
        assert after["workbench.colorTheme"] == "Cursor Dark"
        assert after["window.title"] == space.name
        for theme in ("Dark+", "Cursor Dark", "Cursor Light"):
            assert after["workbench.colorCustomizations"][f"[{theme}]"]["titleBar.activeBackground"] == "#8b0000"
        assert "titleBar.activeBackground" not in after["workbench.colorCustomizations"]


# O Início: `Lobby` com a escuta de `127.0.0.1`, lançadores em `tmp_path`, sem `gio`.


class _Launchers:
    """A área de trabalho e o menu de mentira, e o script desta cópia."""

    def __init__(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, script: bool = True) -> None:
        from workspace_agent.desktop import shortcut

        self.desktop = tmp_path / "mesa"
        self.menu = tmp_path / "xdg" / "applications"
        self.script = tmp_path / "copia" / "scripts" / "abrir-janela"
        if script:
            self.script.parent.mkdir(parents=True, exist_ok=True)
            self.script.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
            self.script.chmod(0o755)
        monkeypatch.setenv("WORKSPACE_AGENT_DESKTOP", str(self.desktop))
        monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "xdg"))
        monkeypatch.setattr(shortcut, "repo_script", lambda: self.script)
        monkeypatch.setattr(shortcut, "_trust", lambda _target: True)
        monkeypatch.setattr(shortcut, "_trusted", lambda _target: True)

    def entry(self, folder: str, space_id: str = "") -> Path:
        base = self.desktop if folder == "mesa" else self.menu
        return base / (f"workspace-agent-{space_id}.desktop" if space_id else "workspace-agent.desktop")


def _accepting(name: str = "Ana", email: str | None = "ana@acme.example"):
    from workspace_agent.accounts.keys import Account, Confirmation

    return lambda _key: Confirmation("accepted", Account(name, email))


def _lobby(machine: Path, **kwargs: object):
    from workspace_agent.machine.lobby import Lobby

    kwargs.setdefault("confirm", _accepting())
    kwargs.setdefault("spawn", lambda _id: True)
    kwargs.setdefault("reload", lambda _id: None)
    return Lobby(machine, **kwargs)  # type: ignore[arg-type]


def _create(lobby, name: str, account: str, folders: tuple[Folder, ...], color: str = "") -> dict[str, object]:
    return lobby.apply(
        {
            "action": "createSpace",
            "name": name,
            "account": account,
            "color": color,
            "folders": [{"name": item.name, "path": item.path} for item in folders],
        }
    )


def _lobby_call(running, method: str, payload: dict[str, object] | None = None, credential: str | None = "wsi_credencial-de-teste"):
    import urllib.error
    import urllib.request

    request = urllib.request.Request(
        f"http://127.0.0.1:{running.listener.port}/inicio",
        data=json.dumps(payload).encode() if payload is not None else None,
        method=method,
        headers={"Authorization": f"Bearer {credential}"} if credential else {},
    )
    try:
        with urllib.request.urlopen(request, timeout=5) as response:
            return response.status, json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        return error.code, {}


# 2.10 — o Início, os lançadores e a janela do espaço


def test_espaco_lancador_geral(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from workspace_agent import __main__ as runtime
    from workspace_agent.machine.lobby import SpaceBusy, start_lobby, stop_lobby

    _fake_electron(tmp_path, monkeypatch)
    machine = _machine(tmp_path)
    acme = _space(machine, "workspace-acme", "ana", "acme-direct")
    orion = _space(machine, "workspace-orion", "bia", "orion-api")
    launches = _Launches()
    running = start_lobby(root=machine, launch=launches, which=lambda _name: None)
    try:
        # O lançador geral corre `scripts/abrir-janela` sem argumento, que roda `--inicio`.
        assert runtime.parse_arguments(["--inicio"], env={}).lobby is True
        assert len(launches.calls) == 1
        args, env = launches.calls[0], launches.options[0]["env"]
        assert f"--user-data-dir={machine / 'inicio' / 'editor'}" in args
        assert f"--extensions-dir={machine / 'inicio' / 'editor' / 'extensions'}" in args
        assert not any(item.endswith(".code-workspace") for item in args)
        assert env["WORKSPACE_AGENT_INICIO"] == "1"  # type: ignore[index]
        assert "WORKSPACE_AGENT_ESPACO" not in env  # type: ignore[operator]
        status, document = _lobby_call(running, "GET")
        assert status == 200
        assert [item["name"] for item in document["spaces"]] == ["workspace-acme", "workspace-orion"]
        assert [item["open"] for item in document["spaces"]] == [False, False]
        assert _lobby_call(running, "GET", credential=None)[0] == 401
        assert _lobby_call(running, "GET", credential="outra")[0] == 401
        # Nenhum editor de espaço abre: nenhum runtime de espaço tomou o lock.
        for space in (acme, orion):
            assert not (space_dir(machine, space.id) / "runtime.json").exists()
            assert not (space_dir(machine, space.id) / "editor").exists()
        settings = json.loads((machine / "inicio" / "editor" / "User" / "settings.json").read_text(encoding="utf-8"))
        assert settings["workbench.activityBar.location"] == "hidden"
        assert settings["workbench.statusBar.visible"] is False
        assert settings["workbench.editor.editorActionsLocation"] == "hidden"
        with pytest.raises(SpaceBusy):
            start_lobby(root=machine, launch=launches, which=lambda _name: None)
        assert len(launches.calls) == 1
    finally:
        stop_lobby(running)
    assert not (machine / "inicio" / "runtime.json").exists()
    start_lobby(root=machine, launch=_Launches(), which=lambda _name: None, launch_window=False).lock.release()


def test_espaco_criar_espaco(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from test_run import _Port

    launchers = _Launchers(tmp_path, monkeypatch)
    machine = _machine(tmp_path)
    lobby = _lobby(machine)
    folders = _dirs(machine, "acme-direct", "acme-core")
    document = _create(lobby, "workspace-acme", "ana", folders, "#8b0000")
    assert document["created"] == "workspace-acme"
    assert [item["name"] for item in document["spaces"]] == ["workspace-acme"]  # type: ignore[index]
    assert "O lançador está na área de trabalho e no menu de aplicações." in document["notice"]["text"]  # type: ignore[index]
    stored = read_space(machine, "workspace-acme")
    assert stored is not None and stored.color == "#8b0000"
    assert [item.path for item in stored.folders] == [item.path for item in folders]
    for folder in ("mesa", "menu"):
        text = launchers.entry(folder, "workspace-acme").read_text(encoding="utf-8")
        assert "Name=workspace-acme\n" in text
        assert f"Exec={launchers.script} --espaco workspace-acme\n" in text
    assert not launchers.entry("mesa").exists()
    # O celular vê esse espaço na lista de pastas seguinte (nesta etapa, pelo runtime que o abre).
    app = _open_space(machine, stored, _Port())
    try:
        status, body = _phone(app, "GET", "/pastas")
    finally:
        _close(app)
    assert status == 200
    assert "workspace-acme" in body


def test_espaco_lancador_do_espaco(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    import shlex

    from test_run import _Port
    from workspace_agent import __main__ as runtime

    launchers = _Launchers(tmp_path, monkeypatch)
    _fake_electron(tmp_path, monkeypatch)
    machine = _machine(tmp_path)
    created = _create(_lobby(machine), "workspace-acme", "ana", _dirs(machine, "acme-direct", "acme-core"))
    space = read_space(machine, str(created["created"]))
    assert space is not None
    exec_line = next(
        line[5:] for line in launchers.entry("mesa", space.id).read_text(encoding="utf-8").splitlines() if line.startswith("Exec=")
    )
    command = shlex.split(exec_line)
    assert command[0] == str(launchers.script)
    arguments = runtime.parse_arguments(command[1:], env={})
    assert (arguments.space, arguments.lobby) == (space.id, False)
    launches = _Launches()
    app = _open_space(machine, space, _Port(), launches)
    try:
        args = launches.calls[0]
        assert args[-1] == str(workspace_file(machine, space))
        assert f"--user-data-dir={space_dir(machine, space.id) / 'editor'}" in args
        assert launches.options[0]["env"]["WORKSPACE_AGENT_ESPACO"] == space.id  # type: ignore[index]
        assert "WORKSPACE_AGENT_INICIO" not in launches.options[0]["env"]  # type: ignore[operator]
        assert app.running.scope.account == "ana"
        assert [item.path for item in app.running.scope.roots] == [item.path for item in space.folders]
        workspace = json.loads(workspace_file(machine, space).read_text(encoding="utf-8"))
        assert [item["path"] for item in workspace["folders"]] == [item.path for item in space.folders]
    finally:
        _close(app)
    assert not (machine / "inicio").exists()


def test_espaco_apagar_espaco(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    launchers = _Launchers(tmp_path, monkeypatch)
    machine = _machine(tmp_path)
    lobby = _lobby(machine)
    folders = _dirs(machine, "acme-direct")
    _create(lobby, "workspace-acme", "ana", folders)
    _create(lobby, "workspace-orion", "bia", _dirs(machine, "orion-api"))
    root = space_dir(machine, "workspace-acme")
    (root / "conversations.json").write_text('{"conversations": []}', encoding="utf-8")
    sem_confirmar = lobby.apply({"action": "deleteSpace", "id": "workspace-acme"})
    assert root.is_dir()
    assert sem_confirmar["notice"]["kind"] == "leve"  # type: ignore[index]
    document = lobby.apply({"action": "deleteSpace", "id": "workspace-acme", "confirm": True})
    assert document["deleted"] == "workspace-acme"
    assert not root.exists()
    assert [item["name"] for item in document["spaces"]] == ["workspace-orion"]  # type: ignore[index]
    for folder in ("mesa", "menu"):
        assert not launchers.entry(folder, "workspace-acme").exists()
        assert launchers.entry(folder, "workspace-orion").is_file()
    assert Path(folders[0].path).is_dir()
    assert (machine / "accounts.json").is_file()
    assert space_dir(machine, "workspace-orion").is_dir()
    # Com o espaço aberto, não apaga por baixo do runtime.
    from test_run import _Port

    other = read_space(machine, "workspace-orion")
    assert other is not None
    app = _open_space(machine, other, _Port())
    try:
        refused = lobby.apply({"action": "deleteSpace", "id": "workspace-orion", "confirm": True})
        assert refused["notice"]["kind"] == "falha"  # type: ignore[index]
        assert space_dir(machine, "workspace-orion").is_dir()
    finally:
        _close(app)


def test_processo_sem_espaco_nem_inicio_sai_com_erro(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys) -> None:
    """Não há mais runtime sobre os dados antigos: sem `--espaco` e sem `--inicio` o processo sai com erro e não grava nada."""
    from workspace_agent import __main__ as runtime

    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))
    opened: list[object] = []
    monkeypatch.setattr("workspace_agent.application.open_application", lambda **kwargs: opened.append(kwargs))
    with pytest.raises(SystemExit) as leaving:
        runtime.main([])
    assert leaving.value.code == 2
    assert "--espaco" in capsys.readouterr().err
    assert opened == [] and list(tmp_path.iterdir()) == []
    with pytest.raises(TypeError):
        runtime.start()  # type: ignore[call-arg]


# Início: Escolher conta avisa e Renomear conta

def _orphan_space(tmp_path: Path, conversations: list[dict[str, object]]):
    from workspace_agent.core.copy_store import sign_out

    machine = _machine(tmp_path)
    lobby = _lobby(machine)
    space = create_space(machine, "Solto", "ana", _dirs(tmp_path, "solto"))[0]
    assert space is not None
    (space_dir(machine, space.id) / "conversations.json").write_text(json.dumps({"conversations": conversations}), encoding="utf-8")
    sign_out(machine, "ana")
    return machine, lobby, space


def _talk(agent: str, account: str) -> dict[str, object]:
    return {"agentId": agent, "runId": agent, "account": account, "title": agent}


def test_inicio_escolher_conta_sem_conversas_de_outra_conta_escolhe_direto(tmp_path: Path) -> None:
    machine, lobby, space = _orphan_space(tmp_path, [_talk("a1", "bia")])
    document = lobby.apply({"action": "chooseAccount", "id": space.id, "account": "bia"})
    assert "confirmAccount" not in document
    assert read_space(machine, space.id).account == "bia"


def test_inicio_escolher_conta_com_conversas_pede_confirmacao_e_nao_muda(tmp_path: Path) -> None:
    machine, lobby, space = _orphan_space(tmp_path, [_talk("a1", "ana"), _talk("a2", "ana"), _talk("b1", "bia")])
    document = lobby.apply({"action": "chooseAccount", "id": space.id, "account": "bia"})
    assert document["confirmAccount"]["count"] == 2
    assert document["confirmAccount"]["from"] == "ana"
    assert "2 conversas da conta ana" in document["notice"]["text"]
    assert read_space(machine, space.id).account == "ana"


def test_inicio_escolher_conta_confirmada_aplica_e_as_conversas_ficam_no_disco(tmp_path: Path) -> None:
    from workspace_agent.core.copy_store import read_conversations

    machine, lobby, space = _orphan_space(tmp_path, [_talk("a1", "ana")])
    lobby.apply({"action": "chooseAccount", "id": space.id, "account": "bia", "confirm": True})
    assert read_space(machine, space.id).account == "bia"
    assert [item["agentId"] for item in read_conversations(space_dir(machine, space.id) / "conversations.json")] == ["a1"]


def test_inicio_escolher_a_conta_original_mostra_as_conversas_de_novo(tmp_path: Path) -> None:
    from workspace_agent.core.copy_store import sign_out

    machine, lobby, space = _orphan_space(tmp_path, [_talk("a1", "ana")])
    lobby.apply({"action": "chooseAccount", "id": space.id, "account": "bia", "confirm": True})
    put_account(machine / "accounts.json", "ana", "Ana", None, ANA_KEY, active=False)
    sign_out(machine, "bia")
    document = lobby.apply({"action": "chooseAccount", "id": space.id, "account": "ana"})
    assert "confirmAccount" not in document
    assert read_space(machine, space.id).account == "ana"


def _accounts_file(machine: Path) -> dict[str, object]:
    return json.loads((machine / "accounts.json").read_text(encoding="utf-8"))


def test_inicio_renomear_conta_grava_so_o_nome_e_mantem_0600(tmp_path: Path) -> None:
    machine = _machine(tmp_path)
    put_account(machine / "accounts.json", "ana", "Ana", "ana@acme.example", ANA_KEY, active=True)
    before = {item["id"]: item for item in _accounts_file(machine)["accounts"]}
    document = _lobby(machine).apply({"action": "renameAccount", "account": "ana", "name": "  Ana Acme  "})
    assert document["renamed"] == "ana"
    after = {item["id"]: item for item in _accounts_file(machine)["accounts"]}
    assert after["ana"]["name"] == "Ana Acme"
    assert {k: v for k, v in after["ana"].items() if k != "name"} == {k: v for k, v in before["ana"].items() if k != "name"}
    assert after["bia"] == before["bia"]
    assert (machine / "accounts.json").stat().st_mode & 0o777 == 0o600


def test_inicio_renomear_conta_recusa_nome_vazio_e_conta_inexistente(tmp_path: Path) -> None:
    machine = _machine(tmp_path)
    lobby = _lobby(machine)
    raw = (machine / "accounts.json").read_bytes()
    assert lobby.apply({"action": "renameAccount", "account": "ana", "name": "   "})["refused"] == "name"
    assert lobby.apply({"action": "renameAccount", "account": "zed", "name": "Zed"})["refused"] == "missing"
    assert (machine / "accounts.json").read_bytes() == raw


def test_inicio_renomear_conta_com_o_mesmo_nome_nao_grava_de_novo(tmp_path: Path) -> None:
    machine = _machine(tmp_path)
    lobby = _lobby(machine)
    assert lobby.apply({"action": "renameAccount", "account": "ana", "name": "Nova"})["renamed"] == "ana"
    stamp = (machine / "accounts.json").stat().st_mtime_ns
    document = lobby.apply({"action": "renameAccount", "account": "ana", "name": " Nova "})
    assert "renamed" not in document
    assert (machine / "accounts.json").stat().st_mtime_ns == stamp
