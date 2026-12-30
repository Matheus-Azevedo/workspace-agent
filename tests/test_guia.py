"""Cenários do guia e da credencial interna do runtime de um espaço. Sem rede; sockets só em 127.0.0.1.

O guia em teste escuta a casa em `127.0.0.1`, porta 0, nunca na 8765. O runtime que ele sobe sem
janela sobe neste processo, pelo `spawn` injetado; o relógio da espera é de mentira.
"""

from __future__ import annotations

import json
import socket
from pathlib import Path
from urllib.parse import urlencode

import pytest

from conftest import CREDENTIAL, saved_text
from test_espacos import _close, _done_port, _machine, _open_space, _space, _until
from workspace_agent.core.spaces import space_dir


def _raw(host: str, port: int, method: str, path: str, header: str = "") -> tuple[int, str]:
    """Pedido local sem a credencial que os auxiliares dos outros testes acrescentam."""
    raw = f"{method} {path} HTTP/1.1\r\nHost: 127.0.0.1\r\n{header}Content-Length: 0\r\nConnection: close\r\n\r\n"
    with socket.create_connection((host, port), timeout=2) as conn:
        conn.sendall(raw.encode())
        data = b""
        while True:
            chunk = conn.recv(4096)
            if not chunk:
                break
            data += chunk
    head, _, body = data.partition(b"\r\n\r\n")
    return int(head.split(b" ", 2)[1]), body.decode("utf-8")


def test_guia_pedido_local_sem_credencial(tmp_path: Path) -> None:
    machine = _machine(tmp_path)
    space = _space(machine, "workspace-acme", "ana", "acme-direct")
    app = _open_space(machine, space, _done_port())
    listener = app.running.listener
    credential = app.running.credential
    asked: list[bool] = []
    listener.on_close = lambda: asked.append(True)
    host, port = listener.host, listener.port
    try:
        refusals = [
            _raw(host, port, "POST", "/aplicativo/fechar"),
            _raw(host, port, "POST", "/aplicativo/fechar", "Authorization: Bearer wsi_outra-credencial\r\n"),
            _raw(host, port, "POST", "/aplicativo/fechar", f"Authorization: {credential}\r\n"),
            _raw(host, port, "GET", "/editor/chat"),
            _raw(host, port, "GET", "/editor/configuracoes"),
            _raw(host, port, "GET", "/"),
            # Só a imagem do fio aceita a credencial na query, porque `<img>` não manda cabeçalho.
            _raw(host, port, "GET", f"/editor/chat?credencial={credential}"),
        ]
        for status, body in refusals:
            assert status == 401
            assert "Pedido recusado." in body
            assert credential not in body
        assert asked == []
        assert app.running.process.running is True
        assert _raw(host, port, "GET", "/editor/chat", f"Authorization: Bearer {credential}\r\n")[0] == 200
        assert _raw(host, port, "POST", "/aplicativo/fechar", f"Authorization: Bearer {credential}\r\n")[0] == 204
        assert asked == [True]
        _extension_asks_to_stop(space_dir(machine, space.id) / "editor")
        assert _until(lambda: asked == [True, True])
    finally:
        _close(app)


STOP_PROBE = """
const Module = require("module");
const path = require("path");
const load = Module._load;
Module._load = function (request, parent, isMain) {
  if (request === "vscode") return {};
  return load.apply(this, arguments);
};
delete process.env.WORKSPACE_AGENT_LISTENER;
delete process.env.WORKSPACE_AGENT_CREDENTIAL;
delete process.env.WORKSPACE_AGENT_ESPACO;
const extension = require(process.argv[1]);
const storage = path.join(process.argv[2], "User", "globalStorage", "workspace-agent.workspace-agent");
extension.rememberUserDataDir({ globalStorageUri: { fsPath: storage } });
extension.askRuntimeToStop();
"""


def _extension_asks_to_stop(editor: Path) -> None:
    """A extensão da janela aberta sem o lançador: lê a escuta e a credencial do arquivo em `editor/`."""
    import shutil
    import subprocess

    source = (Path(__file__).resolve().parents[1] / "editor-extension" / "extension.js")
    text = source.read_text(encoding="utf-8")
    assert "headers: authHeaders({})" in text
    assert 'Authorization: "Bearer " + credential' in text
    node = shutil.which("node")
    if node is None:
        pytest.skip("sem node no PATH")
    subprocess.run([node, "-e", STOP_PROBE, str(source), str(editor)], check=True, timeout=30, capture_output=True)


class _Logins:
    """O login OAuth pendente de um servidor MCP: só o `state` amarra o retorno do navegador."""

    def __init__(self, state: str, account: str, name: str) -> None:
        self.pending = {state: (account, name)}

    def waiting(self) -> bool:
        return bool(self.pending)

    def finish(self, state: str, code: str) -> tuple[str, str, dict[str, object]] | None:
        found = self.pending.pop(state, None)
        if found is None or not code:
            return None
        oauth = {"token_endpoint": "https://auth.example/token", "client_id": "cli", "refresh": ""}
        return found[0], found[1], {"secret": "acesso-do-servidor", "oauth": oauth}


def test_guia_retorno_do_login_mcp(tmp_path: Path) -> None:
    machine = _machine(tmp_path)
    space = _space(machine, "workspace-acme", "ana", "acme-direct")
    app = _open_space(machine, space, _done_port())
    listener = app.running.listener
    settings = listener.editor_settings
    settings.probe = lambda _item: ("connected", 2)
    settings.probe_http = lambda *_args: ("connected", 2, "")
    settings.background = lambda work: work()
    stored = space_dir(machine, space.id) / "mcp.json"
    try:
        assert settings.redirect == listener.url + "mcp/retorno"
        listener.apply_settings({"action": "addServer", "name": "Remoto", "form": "address", "url": "https://mcp.example/sse"})
        settings.logins = _Logins("estado-pendente", "ana", "Remoto")
        host, port = listener.host, listener.port
        unknown, unknown_body = _raw(host, port, "GET", "/mcp/retorno?" + urlencode({"state": "outro", "code": "c"}))
        assert unknown == 200
        assert "O login não terminou" in unknown_body
        status, body = _raw(
            host, port, "GET", "/mcp/retorno?" + urlencode({"state": "estado-pendente", "code": "codigo"})
        )
        assert status == 200
        assert "Pronto. O servidor entrou." in body
        assert app.running.credential not in body
        server = next(item for item in json.loads(stored.read_text(encoding="utf-8"))["servers"] if item["name"] == "Remoto")
        assert server["secret"] == "acesso-do-servidor"
        assert server["account"] == "ana"
        assert stored.stat().st_mode & 0o777 == 0o600
        assert not (machine / "mcp.json").exists()
    finally:
        _close(app)


# --- o guia (etapa 3) ----------------------------------------------------------------------------

LAN = "192.168.0.20"
TUNNEL_URL = "https://quadro-azul.trycloudflare.com"


class _Clock:
    """Relógio de mentira: `sleep` só avança o tempo."""

    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.now += seconds


class _Opener:
    """O abridor do túnel sem cloudflared: guarda a porta e devolve uma URL `https` fixa."""

    def __init__(self) -> None:
        self.ports: list[int] = []
        self.closed: list[int] = []

    def __call__(self, port: int, _on_drop: object) -> object:
        from workspace_agent.network.tunnel import Link

        self.ports.append(port)
        return Link(TUNNEL_URL, lambda: self.closed.append(port), lambda: port not in self.closed)


class _SpacePort:
    """A porta de um espaço: agentes com o prefixo do espaço e a run terminada na primeira puxada."""

    def __init__(self, prefix: str) -> None:
        self.prefix = prefix
        self.opened: list[object] = []
        self.sent: list[tuple[str, str]] = []
        self.resumed: list[object] = []
        self.cancelled: list[tuple[str, str]] = []
        self.closed = False
        self._count = 0

    def open(self, request: object) -> object:
        from workspace_agent.agent.run_types import Opened

        self.opened.append(request)
        self._count += 1
        return Opened(f"{self.prefix}-agent-{self._count}", f"{self.prefix}-run-{self._count}")

    def send(self, agent_id: str, prompt: str) -> str:
        self.sent.append((agent_id, prompt))
        self._count += 1
        return f"{self.prefix}-run-{self._count}"

    def live(self, _agent_id: str) -> bool:
        """Nenhum agente vive na ponte deste runtime: a conversa gravada volta por `resume`."""
        return False

    def resume(self, request: object) -> str:
        self.resumed.append(request)
        self._count += 1
        return f"{self.prefix}-run-{self._count}"

    def pull(self, _agent_id: str, _run_id: str) -> list[object]:
        from workspace_agent.core.domain import RunLine

        return [RunLine("assistant", text=f"feito em {self.prefix}"), RunLine("status", state="finished")]

    def cancel(self, agent_id: str, run_id: str) -> None:
        self.cancelled.append((agent_id, run_id))

    def close(self) -> None:
        self.closed = True


class _Spawns:
    """O guia sobe o runtime do espaço sem janela, aqui no mesmo processo."""

    def __init__(
        self,
        machine: Path,
        ports: dict[str, object] | None = None,
        fail: set[str] | None = None,
        options: dict[str, dict[str, object]] | None = None,
    ) -> None:
        self.machine = machine
        self.ports = ports if ports is not None else {}
        self.fail = fail if fail is not None else set()
        self.options = options if options is not None else {}
        self.calls: list[str] = []
        self.apps: dict[str, object] = {}
        self.launches: dict[str, object] = {}

    def __call__(self, space_id: str) -> object:
        from test_espacos import _Launches
        from workspace_agent.core.spaces import read_space

        self.calls.append(space_id)
        if space_id in self.fail:
            return None
        found = read_space(self.machine, space_id)
        assert found is not None
        launches = _Launches()
        self.launches[space_id] = launches
        port = self.ports.setdefault(space_id, _SpacePort(space_id.removeprefix("workspace-")))
        self.apps[space_id] = _open_space(self.machine, found, port, launches, headless=True, **self.options.get(space_id, {}))
        return None

    def close(self) -> None:
        for app in self.apps.values():
            _close(app)


def _guide(machine: Path, spawn: object | None = None, **parts: object):
    from workspace_agent.machine.guide import Guide

    clock = _Clock()
    parts.setdefault("lan", lambda: LAN)
    parts.setdefault("opener", _Opener())
    parts.setdefault("locate", lambda: "/usr/local/bin/cloudflared")
    parts.setdefault("install", lambda: None)
    parts.setdefault("sleep", clock.sleep)
    parts.setdefault("clock", clock)
    return Guide(machine, spawn=spawn if spawn is not None else _Spawns(machine), **parts).start()  # type: ignore[arg-type]


def _ask(guide, method: str, path: str, payload: dict[str, object] | None = None, secret: str | None = "") -> tuple[int, str]:
    """O celular na escuta da casa do guia, com o segredo atual se `secret` ficar vazio."""
    from test_run import _home

    presented = guide.phone.secret if secret == "" else secret
    return _home(guide.home.host, guide.home.port, method, path, presented, payload)  # type: ignore[arg-type]


def _record(machine: Path, space_id: str, *items: tuple[str, str]) -> None:
    """`conversations.json` de um espaço fechado: (agentId, título), na ordem do histórico."""
    rows = [
        {
            "agentId": agent,
            "runId": agent.replace("agent", "run"),
            "folder": "",
            "account": "ana",
            "title": title,
            "open": False,
            "mode": "Agente",
            "model": "composer",
            "status": "finished",
            "thread": [{"kind": "user", "text": title}, {"kind": "assistant", "text": f"resposta de {title}"}],
        }
        for agent, title in items
    ]
    path = space_dir(machine, space_id) / "conversations.json"
    path.write_text(json.dumps({"conversations": rows}), encoding="utf-8")


def _listening(host: str, port: int) -> bool:
    try:
        socket.create_connection((host, port), timeout=1).close()
    except OSError:
        return False
    return True


# 3.9 — um guia por máquina, porta ocupada, guia sem janela, encerrar o guia


def test_guia_dois_lancadores_ao_mesmo_tempo(tmp_path: Path, monkeypatch) -> None:
    import threading

    from workspace_agent.machine import guide as guide_module
    from workspace_agent.machine.guide import GUIDE_FILE, GuideBusy, ensure_guide

    machine = _machine(tmp_path)
    _space(machine, "workspace-acme", "ana", "acme-direct")
    _space(machine, "workspace-orion", "bia", "orion-api")
    together = threading.Barrier(2)
    up = threading.Event()
    started: list[object] = []
    busy: list[bool] = []

    def spawn() -> None:
        together.wait(5)
        try:
            started.append(_guide(machine))
        except GuideBusy:
            busy.append(True)
            assert up.wait(5)
        else:
            up.set()

    found: list[dict[str, object] | None] = []
    launchers = [threading.Thread(target=lambda: found.append(ensure_guide(machine, spawn=spawn, sleep=lambda _s: None))) for _ in range(2)]
    for item in launchers:
        item.start()
    for item in launchers:
        item.join(10)
    try:
        assert len(started) == 1
        assert busy == [True]
        assert len(found) == 2 and all(item is not None for item in found)
        assert {item["port"] for item in found} == {started[0].control.port}  # type: ignore[index, union-attr]
        assert {item["homePort"] for item in found} == {started[0].home.port}  # type: ignore[index, union-attr]
        stored = json.loads((machine / GUIDE_FILE).read_text(encoding="utf-8"))
        assert stored["homePort"] == started[0].home.port  # type: ignore[union-attr]
        assert (machine / GUIDE_FILE).stat().st_mode & 0o777 == 0o600
        assert (machine / "guia-credencial.json").stat().st_mode & 0o777 == 0o600
        status, body = _ask(started[0], "GET", "/pastas")
        assert status == 200
        assert [item["name"] for item in json.loads(body)["folders"]] == ["workspace-acme", "workspace-orion"]
        # Um terceiro lançador acha o guia e não sobe outro.
        assert ensure_guide(machine, spawn=lambda: started.append("outro")) is not None
        assert len(started) == 1
        # `python -m workspace_agent.guia` com um guia no ar sai com código 0, sem abrir porta.
        monkeypatch.setattr(guide_module, "data_home", lambda: machine)
        before = (machine / GUIDE_FILE).read_bytes()
        assert guide_module.main([]) == 0
        assert guide_module.main(["--garantir"]) == 0
        assert (machine / GUIDE_FILE).read_bytes() == before
    finally:
        for item in started:
            item.stop()  # type: ignore[union-attr]


def test_guia_porta_tomada(tmp_path: Path) -> None:
    from workspace_agent.machine.guide import HOME_BUSY, GuideLink

    machine = _machine(tmp_path)
    other = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    other.bind(("127.0.0.1", 0))
    other.listen(1)
    taken = other.getsockname()[1]
    try:
        guide = _guide(machine, home_bind=("127.0.0.1", taken))
        try:
            assert guide.home is None
            stored = json.loads((machine / "guia.json").read_text(encoding="utf-8"))
            assert stored["homeBusy"] is True
            document = GuideLink(machine).document()
            assert document is not None
            assert document["homeBusy"] is True
            assert document["homeText"] == HOME_BUSY == "A porta 8765 está ocupada por outro programa."
            assert document["address"] == ""
            assert document["secret"].startswith("wsa_")
            assert any(note.text == HOME_BUSY and note.error for note in guide.journal.entries())
            assert _listening("127.0.0.1", taken)
        finally:
            guide.stop()
        assert _listening("127.0.0.1", taken)
    finally:
        other.close()


def test_guia_ultima_janela_fechada(tmp_path: Path) -> None:
    machine = _machine(tmp_path)
    acme = _space(machine, "workspace-acme", "ana", "acme-direct")
    spawns = _Spawns(machine)
    guide = _guide(machine, spawns)
    app = _open_space(machine, acme, _SpacePort("acme"))
    try:
        assert _ask(guide, "POST", "/runs", {"folder": "workspace-acme", "prompt": "antes de fechar"})[0] == 201
        _close(app)
        assert app.running.process.running is False
        status, body = _ask(guide, "GET", "/pastas")
        assert status == 200
        assert json.loads(body)["folders"][0]["name"] == "workspace-acme"
        status, body = _ask(guide, "GET", "/conversas")
        assert status == 200
        assert [item["agentId"] for item in json.loads(body)["conversations"]] == ["acme-agent-1"]
        assert spawns.calls == []
    finally:
        _close(app)
        spawns.close()
        guide.stop()


def test_guia_encerrar_o_guia(tmp_path: Path) -> None:
    from workspace_agent.machine.guide import GuideLink, guide_info
    from workspace_agent.core.spaces import lock_is_free

    machine = _machine(tmp_path)
    opener = _Opener()
    guide = _guide(machine, opener=opener)
    host, port = guide.home.host, guide.home.port
    link = GuideLink(machine)
    try:
        assert link.act({"action": "tunnelOn"})["tunnelAddress"] == TUNNEL_URL  # type: ignore[index]
        kept = link.act({"action": "stopGuide"})
        assert kept is not None and not kept.get("stopping")
        assert _listening(host, port)
        answer = link.act({"action": "stopGuide", "confirm": True})
        assert answer is not None and answer["stopping"] is True
        assert guide.stopped.wait(5)
        assert not _listening(host, port)
        assert opener.closed == [port]
        assert guide_info(machine) is None
        assert not (machine / "guia-credencial.json").exists()
        assert lock_is_free(machine / "guia.lock")
    finally:
        guide.stop()


# 3.10 — espaços como pastas, conversas de todos os espaços, encaminhar, contrato idêntico


def test_guia_dois_espacos(tmp_path: Path) -> None:
    machine = _machine(tmp_path)
    acme = _space(machine, "workspace-acme", "ana", "acme-direct", "acme-core")
    orion = _space(machine, "workspace-orion", "bia", "orion-api")
    spawns = _Spawns(machine)
    guide = _guide(machine, spawns)
    try:
        status, body = _ask(guide, "GET", "/pastas")
        assert status == 200
        assert json.loads(body) == {
            "folders": [
                {"name": "workspace-acme", "path": acme.main.path},
                {"name": "workspace-orion", "path": orion.main.path},
            ]
        }
        assert guide.phone.secret not in body
        assert spawns.calls == []
        _space(machine, "workspace-loja", "ana", "loja-api")
        assert [item["name"] for item in json.loads(_ask(guide, "GET", "/pastas")[1])["folders"]][-1] == "workspace-loja"
    finally:
        guide.stop()


def test_guia_espaco_fechado(tmp_path: Path) -> None:
    machine = _machine(tmp_path)
    acme = _space(machine, "workspace-acme", "ana", "acme-direct")
    orion = _space(machine, "workspace-orion", "bia", "orion-api")
    _record(machine, orion.id, ("orion-agent-7", "conversa guardada"))
    spawns = _Spawns(machine)
    guide = _guide(machine, spawns)
    app = _open_space(machine, acme, _SpacePort("acme"))
    try:
        assert _ask(guide, "POST", "/runs", {"folder": "workspace-acme", "prompt": "em acme"})[0] == 201
        status, body = _ask(guide, "GET", "/conversas")
        assert status == 200
        listed = json.loads(body)["conversations"]
        assert [(item["agentId"], item["folder"]) for item in listed] == [
            ("acme-agent-1", "workspace-acme"),
            ("orion-agent-7", "workspace-orion"),
        ]
        assert set(listed[1]) == {"agentId", "runId", "folder", "status", "title", "open"}
        assert listed[1]["status"] == "finished"
        # A aba ficou marcada como aberta no arquivo, mas a janela do espaço não está no ar.
        assert (listed[1]["title"], listed[1]["open"]) == ("conversa guardada", False)
        assert (listed[0]["title"], listed[0]["open"]) == ("em acme", True)
        assert spawns.calls == []
    finally:
        _close(app)
        guide.stop()


def test_guia_agrupadas_por_espaco(tmp_path: Path) -> None:
    machine = _machine(tmp_path)
    acme = _space(machine, "workspace-acme", "ana", "acme-direct")
    orion = _space(machine, "workspace-orion", "bia", "orion-api")
    # Gravadas em ordem alternada: Acme, Orion, Acme.
    _record(machine, acme.id, ("acme-agent-1", "primeira"))
    _record(machine, orion.id, ("orion-agent-1", "segunda"))
    _record(machine, acme.id, ("acme-agent-1", "primeira"), ("acme-agent-2", "terceira"))
    guide = _guide(machine)
    try:
        listed = json.loads(_ask(guide, "GET", "/conversas")[1])["conversations"]
        assert [item["agentId"] for item in listed] == ["acme-agent-1", "acme-agent-2", "orion-agent-1"]
        assert [item["folder"] for item in listed] == ["workspace-acme", "workspace-acme", "workspace-orion"]
    finally:
        guide.stop()


def test_guia_chat_novo_pelo_celular(tmp_path: Path) -> None:
    from workspace_agent.__main__ import ask_for_window

    machine = _machine(tmp_path)
    _space(machine, "workspace-acme", "ana", "acme-direct")
    orion = _space(machine, "workspace-orion", "bia", "orion-api")
    spawns = _Spawns(machine)
    guide = _guide(machine, spawns)
    try:
        status, body = _ask(guide, "POST", "/runs", {"folder": "workspace-orion", "prompt": "chat novo pelo celular"})
        assert status == 201
        agent = json.loads(body)["agentId"]
        assert spawns.calls == [orion.id]
        app = spawns.apps[orion.id]
        assert app.running.window_open is False
        assert spawns.launches[orion.id].calls == []
        stored = json.loads((space_dir(machine, orion.id) / "runtime.json").read_text(encoding="utf-8"))
        assert stored["window"] is False
        from test_espacos import _lobby

        rows = {row["id"]: row for row in _lobby(machine).apply({"action": "load"})["spaces"]}
        assert (rows[orion.id]["state"], rows[orion.id]["stateText"]) == ("headless", "Sem janela, atendendo o celular")
        # A pessoa abre Orion: a janela sobe no runtime que já está no ar.
        assert ask_for_window(orion.id, data_root=machine) is True
        assert app.running.window_open is True
        assert len(spawns.launches[orion.id].calls) == 1
        assert f"--user-data-dir={space_dir(machine, orion.id) / 'editor'}" in spawns.launches[orion.id].calls[0]
        assert json.loads((space_dir(machine, orion.id) / "runtime.json").read_text(encoding="utf-8"))["window"] is True
        history = app.running.runs.editor_document()["history"]
        assert agent in [item["id"] for item in history]
        rows = {row["id"]: row for row in _lobby(machine).apply({"action": "load"})["spaces"]}
        assert (rows[orion.id]["state"], rows[orion.id]["stateText"]) == ("open", "Aberto")
        # Com a janela aberta, pedir de novo não abre outra.
        assert ask_for_window(orion.id, data_root=machine) is False
        assert len(spawns.launches[orion.id].calls) == 1
    finally:
        spawns.close()
        guide.stop()


def test_guia_run_no_espaco(tmp_path: Path) -> None:
    machine = _machine(tmp_path)
    acme = _space(machine, "workspace-acme", "ana", "acme-direct", "acme-core")
    orion = _space(machine, "workspace-orion", "bia", "orion-api")
    acme_port, orion_port = _SpacePort("acme"), _SpacePort("orion")
    spawns = _Spawns(machine, {orion.id: orion_port})
    guide = _guide(machine, spawns)
    app = _open_space(machine, acme, acme_port)
    try:
        status, body = _ask(guide, "POST", "/runs", {"folder": "workspace-acme", "prompt": "rode em acme"})
        assert status == 201
        created = json.loads(body)
        assert created == {"agentId": "acme-agent-1", "runId": "acme-run-1", "status": "running"}
        assert [request.prompt for request in acme_port.opened] == ["rode em acme"]  # type: ignore[attr-defined]
        assert acme_port.opened[0].cwd == acme.main.path  # type: ignore[attr-defined]
        assert orion_port.opened == []
        assert spawns.calls == []
    finally:
        _close(app)
        guide.stop()


def test_guia_continuacao_pelo_agente(tmp_path: Path) -> None:
    machine = _machine(tmp_path)
    acme = _space(machine, "workspace-acme", "ana", "acme-direct")
    orion = _space(machine, "workspace-orion", "bia", "orion-api")
    _record(machine, orion.id, ("orion-agent-7", "conversa guardada"))
    acme_port, orion_port = _SpacePort("acme"), _SpacePort("orion")
    spawns = _Spawns(machine, {orion.id: orion_port})
    guide = _guide(machine, spawns)
    app = _open_space(machine, acme, acme_port)
    try:
        status, body = _ask(guide, "POST", "/runs/orion-agent-7", {"prompt": "continua em orion"})
        assert status == 201
        assert json.loads(body)["agentId"] == "orion-agent-7"
        assert spawns.calls == [orion.id]
        assert [request.prompt for request in orion_port.resumed] == ["continua em orion"]  # type: ignore[attr-defined]
        assert acme_port.sent == [] and acme_port.resumed == []
        run = json.loads(body)["runId"]
        status, body = _ask(guide, "GET", f"/runs/orion-agent-7/{run}")
        assert status == 200
        assert "feito em orion" in body
        assert _ask(guide, "POST", "/runs/agente-de-ninguem", {"prompt": "x"}) == (404, "Essa run não existe.")
    finally:
        _close(app)
        spawns.close()
        guide.stop()


def test_guia_espaco_desconhecido(tmp_path: Path) -> None:
    machine = _machine(tmp_path)
    _space(machine, "workspace-acme", "ana", "acme-direct")
    spawns = _Spawns(machine)
    guide = _guide(machine, spawns)
    try:
        assert _ask(guide, "POST", "/runs", {"folder": "workspace-outro", "prompt": "x"}) == (404, "Essa pasta não está na lista.")
        assert _ask(guide, "GET", "/comandos?pasta=workspace-outro") == (404, "Essa pasta não está na lista.")
        assert spawns.calls == []
    finally:
        guide.stop()


def test_guia_resposta_encaminhada(tmp_path: Path) -> None:
    from test_espacos import ANA_KEY, BIA_KEY

    machine = _machine(tmp_path)
    acme = _space(machine, "workspace-acme", "ana", "acme-direct")
    orion = _space(machine, "workspace-orion", "bia", "orion-api")
    _record(machine, orion.id, ("orion-agent-7", "conversa guardada"))
    spawns = _Spawns(machine)
    guide = _guide(machine, spawns, )
    app = _open_space(machine, acme, _SpacePort("acme"))
    try:
        bodies = [
            _ask(guide, "GET", "/pastas")[1],
            _ask(guide, "GET", "/conversas")[1],
            _ask(guide, "GET", "/comandos?pasta=workspace-acme")[1],
            _ask(guide, "POST", "/runs", {"folder": "workspace-acme", "prompt": "x"})[1],
            _ask(guide, "GET", "/runs/acme-agent-1/acme-run-1")[1],
            _ask(guide, "POST", "/runs/orion-agent-7", {"prompt": "y"})[1],
            _ask(guide, "GET", "/caminho-qualquer")[1],
            _ask(guide, "GET", "/pastas", secret="wsa_errado")[1],
        ]
        for body in bodies:
            assert ANA_KEY not in body and BIA_KEY not in body
            assert CREDENTIAL not in body and "wsi_" not in body
            assert guide.phone.secret not in body
    finally:
        _close(app)
        spawns.close()
        guide.stop()


def test_guia_mesmo_corpo(tmp_path: Path) -> None:
    machine = _machine(tmp_path)
    acme = _space(machine, "workspace-acme", "ana", "acme-direct")
    guide = _guide(machine)
    app = _open_space(machine, acme, _SpacePort("acme"))
    try:
        assert _ask(guide, "POST", "/runs", {"folder": "workspace-acme", "prompt": "uma run"})[0] == 201
        status, body = _ask(guide, "GET", "/runs/acme-agent-1/acme-run-1")
        direct = app.running.runs.follow("acme-agent-1", "acme-run-1")
        assert status == 200
        assert body == direct.body
        lines = [json.loads(line) for line in body.splitlines()]
        assert lines == [
            {"kind": "user", "text": "uma run"},
            {"kind": "assistant", "text": "feito em acme"},
            {"kind": "status", "state": "finished"},
        ]
        status, body = _ask(guide, "POST", "/runs/acme-agent-1/acme-run-1/cancel")
        assert status == direct.status or status in {200, 409}
    finally:
        _close(app)
        guide.stop()


def test_guia_rota_desconhecida(tmp_path: Path) -> None:
    machine = _machine(tmp_path)
    _space(machine, "workspace-acme", "ana", "acme-direct")
    spawns = _Spawns(machine)
    guide = _guide(machine, spawns)
    try:
        assert _ask(guide, "GET", "/caminho-qualquer") == (404, "O computador não tem essa rota.")
        assert _ask(guide, "POST", "/outra/rota", {"x": "y"}) == (404, "O computador não tem essa rota.")
        assert _ask(guide, "GET", "/caminho-qualquer", secret=None)[0] == 401
        assert spawns.calls == []
    finally:
        guide.stop()


# 3.11 — espaço fechado, credencial interna no encaminhamento


def test_guia_prompt_num_espaco_fechado(tmp_path: Path) -> None:
    machine = _machine(tmp_path)
    _space(machine, "workspace-acme", "ana", "acme-direct")
    orion = _space(machine, "workspace-orion", "bia", "orion-api")
    loja = _space(machine, "workspace-loja", "ana", "loja-api")
    _record(machine, loja.id, ("loja-agent-1", "conversa da loja"))
    clock = _Clock()
    spawns = _Spawns(machine, fail={loja.id})
    guide = _guide(machine, spawns, clock=clock, sleep=clock.sleep)
    try:
        status, body = _ask(guide, "POST", "/runs", {"folder": "workspace-orion", "prompt": "acorda orion"})
        assert status == 201
        assert json.loads(body)["agentId"] == "orion-agent-1"
        assert spawns.calls == [orion.id]
        assert spawns.apps[orion.id].running.window_open is False
        assert spawns.launches[orion.id].calls == []
        # A subida que falha: até 10 s no relógio de mentira e 502.
        before = clock.now
        assert _ask(guide, "POST", "/runs", {"folder": "workspace-loja", "prompt": "x"}) == (502, "A run não começou.")
        assert 10.0 <= clock.now - before < 10.5
        assert spawns.calls.count(loja.id) == 1
        assert _ask(guide, "POST", "/runs/loja-agent-1", {"prompt": "y"}) == (502, "A run não começou.")
        assert _ask(guide, "GET", "/runs/loja-agent-1/loja-run-1")[0] == 502
    finally:
        spawns.close()
        guide.stop()


def _headless(machine: Path, space, port: object):
    return _open_space(machine, space, port, headless=True)


def test_guia_ocioso(tmp_path: Path) -> None:
    from test_run import _home
    from workspace_agent.application import IdleWatch, idle_over

    machine = _machine(tmp_path)
    orion = _space(machine, "workspace-orion", "bia", "orion-api")
    clock = _Clock()
    app = _headless(machine, orion, _SpacePort("orion"))
    idle = IdleWatch(600, clock)
    app.running.listener.on_phone = idle.touch
    try:
        clock.now = 599
        assert idle_over(app, idle) is False
        listener = app.running.listener
        assert _home(listener.host, listener.port, "GET", "/celular/pastas", CREDENTIAL)[0] == 200
        clock.now = 599 + 599
        assert idle_over(app, idle) is False
        clock.now = 599 + 600
        assert idle_over(app, idle) is True
        _close(app)
        assert not (space_dir(machine, orion.id) / "runtime.json").exists()
        assert app.running.process.running is False
    finally:
        _close(app)


def test_guia_run_longa(tmp_path: Path) -> None:
    from test_espacos import _SlowPort
    from test_run import _home
    from workspace_agent.application import IdleWatch, idle_over

    machine = _machine(tmp_path)
    orion = _space(machine, "workspace-orion", "bia", "orion-api")
    clock = _Clock()
    port = _SlowPort()
    app = _headless(machine, orion, port)
    idle = IdleWatch(600, clock)
    try:
        listener = app.running.listener
        payload = {"folder": "workspace-orion", "prompt": "uma run longa"}
        assert _home(listener.host, listener.port, "POST", "/celular/runs", CREDENTIAL, payload)[0] == 201
        clock.now = 601
        assert idle_over(app, idle) is False
        clock.now = 6000
        assert idle_over(app, idle) is False
        assert app.running.process.running is True
        port.finish()
        assert idle_over(app, idle) is True
        _close(app)
        stored = saved_text(space_dir(machine, orion.id))
        assert "pronto no fim" in stored
    finally:
        port.finish()
        _close(app)


def test_inicio_apagar_espaco_sem_janela(tmp_path: Path) -> None:
    from test_espacos import _lobby

    machine = _machine(tmp_path)
    orion = _space(machine, "workspace-orion", "bia", "orion-api")
    app = _headless(machine, orion, _SpacePort("orion"))
    try:
        refused = _lobby(machine).apply({"action": "deleteSpace", "id": orion.id, "confirm": True})
        assert refused["notice"]["text"] == "O espaço está sem janela, atendendo o celular. Use Encerrar e apague depois."  # type: ignore[index]
        assert space_dir(machine, orion.id).is_dir()
    finally:
        _close(app)


def test_inicio_encerrar_so_o_espaco_sem_janela(tmp_path: Path) -> None:
    from test_espacos import _lobby

    machine = _machine(tmp_path)
    acme = _space(machine, "workspace-acme", "ana", "acme-direct")
    orion = _space(machine, "workspace-orion", "bia", "orion-api")
    windowed = _open_space(machine, acme, _SpacePort("acme"))
    headless = _headless(machine, orion, _SpacePort("orion"))
    asked: list[str] = []
    windowed.running.listener.on_close = lambda: asked.append(acme.id)
    headless.running.listener.on_close = lambda: (asked.append(orion.id), _close(headless))
    try:
        lobby = _lobby(machine)
        refused = lobby.apply({"action": "stopSpace", "id": acme.id})
        assert refused["notice"]["text"] == "Este espaço tem janela. Feche a janela dele."  # type: ignore[index]
        document = lobby.apply({"action": "stopSpace", "id": orion.id})
        assert asked == [orion.id]
        rows = {row["id"]: row for row in document["spaces"]}  # type: ignore[index,union-attr]
        assert rows[orion.id]["state"] == "closed"
    finally:
        _close(windowed)
        _close(headless)


def test_guia_celular_desconectado(tmp_path: Path) -> None:
    from workspace_agent.application import PHONE_GONE_LIMIT, IdleWatch, idle_over

    machine = _machine(tmp_path)
    orion = _space(machine, "workspace-orion", "bia", "orion-api")
    clock = _Clock()
    app = _headless(machine, orion, _SpacePort("orion"))
    idle = IdleWatch(600, clock)
    try:
        clock.now = 59
        assert idle_over(app, idle, PHONE_GONE_LIMIT) is False
        clock.now = 60
        assert idle_over(app, idle, PHONE_GONE_LIMIT) is True
        assert idle_over(app, idle) is False
    finally:
        _close(app)


class _Recorder:
    """Um runtime de mentira em 127.0.0.1: guarda o que o guia mandou e responde 201."""

    def __init__(self) -> None:
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
        import threading

        recorder = self
        self.seen: list[tuple[str, str, dict[str, str], bytes]] = []

        class _Handler(BaseHTTPRequestHandler):
            def _answer(self) -> None:
                length = int(self.headers.get("Content-Length", "0") or "0")
                body = self.rfile.read(length) if length else b""
                recorder.seen.append((self.command, self.path, dict(self.headers.items()), body))
                if self.path == "/espaco":
                    data = b"{}"
                    status = 200
                else:
                    data = json.dumps({"agentId": "acme-agent-9", "runId": "acme-run-9", "status": "running"}).encode()
                    status = 201
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            do_GET = _answer
            do_POST = _answer

            def log_message(self, format: str, *args: object) -> None:
                return

        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()

    def close(self) -> None:
        self.httpd.shutdown()
        self.httpd.server_close()


def test_guia_pedido_encaminhado(tmp_path: Path) -> None:
    from workspace_agent.core.spaces import write_runtime

    machine = _machine(tmp_path)
    acme = _space(machine, "workspace-acme", "ana", "acme-direct")
    recorder = _Recorder()
    write_runtime(space_dir(machine, acme.id) / "runtime.json", 4242, recorder.httpd.server_address[1], CREDENTIAL)
    spawns = _Spawns(machine)
    guide = _guide(machine, spawns)
    try:
        status, body = _ask(guide, "POST", "/runs", {"folder": "workspace-acme", "prompt": "encaminhe"})
        assert status == 201
        assert json.loads(body)["agentId"] == "acme-agent-9"
        forwarded = [item for item in recorder.seen if item[1].startswith("/celular/")]
        assert [(method, path) for method, path, _headers, _body in forwarded] == [("POST", "/celular/runs")]
        for _method, _path, headers, raw in recorder.seen:
            assert headers["Authorization"] == f"Bearer {CREDENTIAL}"
            assert guide.phone.secret not in json.dumps(headers)
            assert guide.phone.secret.encode() not in raw
        sent = json.loads(forwarded[0][3])
        assert sent["folder"] == "workspace-acme"
        assert sent["prompt"] == "encaminhe"
        assert sent["space"] == acme.id
        assert spawns.calls == []
    finally:
        guide.stop()
        recorder.close()
