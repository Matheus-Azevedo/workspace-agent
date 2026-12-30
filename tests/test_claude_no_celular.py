"""Change `claude-no-celular`: o celular conversa com o Claude, por processo próprio ou pela ponte da janela.

O Claude aqui é `claude_de_mentira.py`, posto no lugar do binário da extensão. Nenhum teste usa conta de verdade.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest

from workspace_agent.claude import phone_process
from workspace_agent.claude.extension_runs import READ_ONLY
from workspace_agent.claude.launcher import bridges_dir, write_launcher
from workspace_agent.claude.permission import PERMISSION_DONE, permission_of
from workspace_agent.claude.phone_process import NO_LOGIN, NO_TRUST
from workspace_agent.claude.phone_runs import ELSEWHERE, QUESTION_DONE
from workspace_agent.core.copy_store import CLAUDE_WRAPPER, ensure_editor_dir
from workspace_agent.core.spaces import claude_phone_on, space_dir

from test_espacos import _until
from test_extensao_celular import _conversations, _isolated, _logs, _World  # noqa: F401
from test_extensao_sessoes import _say, _user
from test_guia import _ask, _guide

FAKE = Path(__file__).with_name("claude_de_mentira.py")
TOKEN = "ghp_tokenfalsodasaida1234567890"


class _Phone:
    """O espaço Claude com a função ligada, o guia no ar e o celular falando com ele."""

    def __init__(self, world: _World, on: bool = True) -> None:
        self.world = world
        self.folder = space_dir(world.machine, world.space.id)
        self.spawns = world.spawns()
        self.guide = _guide(world.machine, self.spawns)
        if on:
            self.guide.act({"action": "claudePhone", "on": True, "confirm": True})
        # O runtime sobe e instala a extensão da galeria de teste; o binário dela vira o Claude de mentira.
        self.ask("GET", "/conversas")
        extensions = self.folder / "editor" / "extensions"
        assert _until(lambda: any(extensions.glob("*/package.json")))
        self.binary = next(extensions.glob("*/package.json")).parent / "resources" / "native-binary" / "claude"
        self.binary.parent.mkdir(parents=True, exist_ok=True)
        self.binary.write_text(f"#!{sys.executable}\n" + FAKE.read_text(encoding="utf-8").split("\n", 1)[1], encoding="utf-8")
        self.binary.chmod(0o755)
        self.windows: list[_Window] = []

    def ask(self, method: str, path: str, payload: dict[str, object] | None = None) -> tuple[int, str]:
        return _ask(self.guide, method, path, payload)

    def log(self, kind: str) -> list[dict[str, object]]:
        path = self.world.config / "mentira.log"
        rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()] if path.exists() else []
        return [row for row in rows if row["kind"] == kind]

    def thread(self, agent: str) -> list[dict[str, object]]:
        status, body = self.ask("GET", f"/runs/{agent}/{agent.removeprefix('ext-')}")
        assert status == 200, body
        return [json.loads(line) for line in body.splitlines()]

    def state(self, agent: str) -> str:
        return str(self.thread(agent)[-1]["state"])

    def texts(self, agent: str) -> list[object]:
        return [row["text"] for row in self.thread(agent) if row["kind"] in {"user", "assistant"}]

    def waiting(self, agent: str, what: str) -> dict[str, object]:
        found: list[str] = []

        def there() -> bool:
            status, body = self.ask("GET", f"/runs/{agent}/{what}")
            if status == 200:
                found.append(body)
            return status == 200

        assert _until(there), what
        return json.loads(found[-1])

    def window(self, session: str) -> _Window:
        opened = _Window(self, session)
        self.windows.append(opened)
        return opened

    def close(self) -> None:
        for item in self.windows:
            item.close()
        self.spawns.close()
        self.guide.stop()


class _Window:
    """O que a extensão faz: chama o lançador com o binário e os argumentos, e fala com ele por linhas."""

    def __init__(self, phone: _Phone, session: str) -> None:
        launcher = write_launcher(phone.folder)
        env = {**os.environ, "CLAUDE_CONFIG_DIR": str(phone.world.config)}
        command = [launcher, str(phone.binary), "--output-format", "stream-json", "--input-format", "stream-json", f"--resume={session}"]
        self.child = subprocess.Popen(command, cwd=phone.world.root, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        self.lines: list[dict[str, object]] = []
        threading.Thread(target=self._read, daemon=True).start()
        assert _until(lambda: any(bridges_dir(phone.folder).glob("*.sock")))

    def _read(self) -> None:
        assert self.child.stdout is not None
        for raw in self.child.stdout:
            self.lines.append(json.loads(raw))

    def send(self, item: dict[str, object]) -> None:
        assert self.child.stdin is not None
        self.child.stdin.write(json.dumps(item).encode() + b"\n")
        self.child.stdin.flush()

    def say(self, text: str) -> None:
        self.send({"type": "user", "message": {"role": "user", "content": text}})

    def got(self, kind: str) -> list[dict[str, object]]:
        return [item for item in list(self.lines) if item["type"] == kind]

    def close(self) -> None:
        if self.child.stdin is not None:
            self.child.stdin.close()
        self.child.wait(5)


@pytest.fixture
def phone(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(phone_process, "LINGER", 0.1)
    world = _World(tmp_path)
    world.session("abc", [_user("primeira"), _say("resposta")])
    opened = _Phone(world)
    yield opened
    opened.close()


def _start(phone: _Phone, prompt: str) -> str:
    status, body = phone.ask("POST", "/runs", {"folder": "Acme", "prompt": prompt})
    assert status == 201, body
    return str(json.loads(body)["agentId"])


# --- Ligar o Claude pelo celular ---------------------------------------------------------------------


def test_desligado_recusa_e_nao_abre_o_claude(tmp_path: Path) -> None:
    world = _World(tmp_path)
    world.session("abc", [_user("oi"), _say("ola")])
    phone = _Phone(world, on=False)
    try:
        assert phone.guide.celular_document()["claudePhone"] is False
        assert phone.ask("POST", "/runs", {"folder": "Acme", "prompt": "oi"}) == (409, READ_ONLY)
        assert phone.ask("POST", "/runs/ext-abc", {"folder": "Acme", "prompt": "oi"}) == (409, READ_ONLY)
        assert phone.ask("POST", "/runs/ext-abc/abc/cancel", {}) == (409, READ_ONLY)
        assert phone.ask("POST", "/runs/ext-abc/permissao", {"id": "x", "allow": True}) == (409, READ_ONLY)
        assert phone.ask("GET", "/runs/ext-abc/permissao")[0] == 204
        assert phone.log("abriu") == []
        assert json.loads(phone.ask("GET", "/pastas")[1])["folders"][0]["canSend"] is False
    finally:
        phone.close()


def test_ligar_pede_confirmacao_e_desligar_nao(tmp_path: Path) -> None:
    guide = _guide(tmp_path)
    try:
        assert guide.act({"action": "claudePhone", "on": True})["claudePhone"] is False
        assert guide.act({"action": "claudePhone", "on": True, "confirm": True})["claudePhone"] is True
        assert claude_phone_on(tmp_path)
        assert guide.act({"action": "claudePhone", "on": False})["claudePhone"] is False
        assert not claude_phone_on(tmp_path)
    finally:
        guide.stop()


def test_a_janela_so_leva_a_ponte_com_a_funcao_ligada(tmp_path: Path) -> None:
    settings = tmp_path / "editor" / "User" / "settings.json"
    ensure_editor_dir(tmp_path / "editor", extension=True, claude_wrapper=write_launcher(tmp_path))
    assert json.loads(settings.read_text())[CLAUDE_WRAPPER] == str(tmp_path / "ponte-do-claude")
    ensure_editor_dir(tmp_path / "editor", extension=True)
    assert CLAUDE_WRAPPER not in json.loads(settings.read_text())
    # A que a pessoa pôs por conta dela fica.
    settings.write_text(json.dumps({CLAUDE_WRAPPER: "/usr/local/bin/meu"}), encoding="utf-8")
    ensure_editor_dir(tmp_path / "editor", extension=True)
    assert json.loads(settings.read_text())[CLAUDE_WRAPPER] == "/usr/local/bin/meu"


def test_o_lancador_sem_a_ponte_abre_o_claude_direto(tmp_path: Path) -> None:
    space = tmp_path / "pasta com espaço"
    space.mkdir()
    launcher = write_launcher(space, script=tmp_path / "sumiu.py")
    done = subprocess.run([launcher, "/bin/echo", "um dois", "três"], capture_output=True, text=True, check=True)
    assert done.stdout == "um dois três\n"
    # Com a ponte, o que não é conversa também passa direto.
    done = subprocess.run([write_launcher(space), "/bin/echo", "um dois"], capture_output=True, text=True, check=True)
    assert done.stdout == "um dois\n" and not bridges_dir(space).exists()


# --- Conversar pelo celular --------------------------------------------------------------------------


def test_conversa_nova(phone: _Phone) -> None:
    agent = _start(phone, "bom dia")
    assert _until(lambda: phone.state(agent) == "finished")
    assert phone.texts(agent) == ["bom dia", "mensagens até aqui: 1"]
    rows = _conversations(phone.ask("GET", "/conversas")[1])
    assert [row["agentId"] for row in rows].count(agent) == 1
    assert json.loads(phone.ask("GET", "/pastas")[1])["folders"][0]["canSend"] is True
    opened = phone.log("abriu")[0]
    assert opened["cwd"] == phone.world.root
    # A pasta da conta vai; chave, sessão herdada e credencial do runtime não.
    assert opened["env"] == ["CLAUDE_CONFIG_DIR"]
    assert _until(lambda: len(phone.log("saiu")) == 1)
    assert "bom dia" not in _logs(phone.world.runtime_of(phone.spawns))


def test_conversa_fechada_continua_com_o_que_foi_dito(phone: _Phone) -> None:
    for count in (2, 3):
        assert phone.ask("POST", "/runs/ext-abc", {"folder": "Acme", "prompt": "segue"})[0] == 201
        assert _until(lambda: phone.texts("ext-abc")[-1] == f"mensagens até aqui: {count}")
    # Um processo por vez: o segundo só abre depois de o primeiro sair.
    assert _until(lambda: len(phone.log("saiu")) == len(phone.log("abriu")))


def test_dois_envios_seguidos_ficam_no_mesmo_claude(phone: _Phone) -> None:
    agent = _start(phone, "PERMITIR")
    first = phone.waiting(agent, "permissao")
    assert phone.ask("POST", f"/runs/{agent}", {"folder": "Acme", "prompt": "mais uma"})[0] == 201
    assert len(phone.log("abriu")) == 1
    assert phone.ask("POST", f"/runs/{agent}/permissao", {"id": first["id"], "allow": True})[0] == 200
    assert _until(lambda: phone.texts(agent)[-1] == "mensagens até aqui: 2")
    assert len(phone.log("abriu")) == 1


def test_conversa_aberta_aparece_dos_dois_lados(phone: _Phone) -> None:
    window = phone.window("abc")
    assert phone.ask("POST", "/runs/ext-abc", {"folder": "Acme", "prompt": "do celular"})[0] == 201
    assert _until(lambda: bool(window.got("result")))
    assert window.got("assistant")[0]["message"]["content"][0]["text"] == "mensagens até aqui: 2"  # type: ignore[index]
    assert _until(lambda: phone.state("ext-abc") == "finished")
    assert phone.texts("ext-abc")[-2:] == ["do celular", "mensagens até aqui: 2"]
    # Nenhum segundo Claude na mesma conversa.
    assert len(phone.log("abriu")) == 1


def test_aberta_em_outro_lugar_recusa(phone: _Phone) -> None:
    env = {**os.environ, "CLAUDE_CONFIG_DIR": str(phone.world.config)}
    other = subprocess.Popen([str(phone.binary), "--resume=abc"], cwd=phone.world.root, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    try:
        assert _until(lambda: len(phone.log("abriu")) == 1)
        assert phone.ask("POST", "/runs/ext-abc", {"folder": "Acme", "prompt": "não entra"}) == (409, ELSEWHERE)
        assert "não entra" not in phone.texts("ext-abc") and len(phone.log("abriu")) == 1
    finally:
        other.communicate(timeout=5)


def test_janela_aberta_no_meio_da_run_do_celular(phone: _Phone) -> None:
    assert phone.ask("POST", "/runs/ext-abc", {"folder": "Acme", "prompt": "PERMITIR"})[0] == 201
    asked = phone.waiting("ext-abc", "permissao")
    window = phone.window("abc")
    # Quem responde continua sendo o Claude que o celular abriu.
    assert phone.ask("POST", "/runs/ext-abc/permissao", {"id": asked["id"], "allow": True})[0] == 200
    assert _until(lambda: phone.state("ext-abc") == "finished")
    assert _until(lambda: not phone.world.runtime_of(phone.spawns).running.runs.settle())
    # A janela não viu essa resposta: o celular não continua por ela, para não perder o que foi dito.
    assert phone.ask("POST", "/runs/ext-abc", {"folder": "Acme", "prompt": "segue"}) == (409, ELSEWHERE)
    phone.windows.remove(window)
    window.close()
    phone.window("abc")
    assert phone.ask("POST", "/runs/ext-abc", {"folder": "Acme", "prompt": "segue"})[0] == 201


def test_conversa_do_celular_leva_a_ultima_mensagem_no_titulo(phone: _Phone) -> None:
    phone.world.session("semtitulo", [_user("oi"), _say("ola"), {"type": "last-prompt", "lastPrompt": f"veja {TOKEN}"}])
    rows = _conversations(phone.ask("GET", "/conversas")[1])
    title = str(next(row for row in rows if row["runId"] == "semtitulo")["title"])
    assert title.startswith("veja") and TOKEN not in title


@pytest.mark.parametrize("opened", [False, True])
def test_parar(phone: _Phone, opened: bool) -> None:
    window = phone.window("abc") if opened else None
    assert phone.ask("POST", "/runs/ext-abc", {"folder": "Acme", "prompt": "ESPERE"})[0] == 201
    assert _until(lambda: phone.texts("ext-abc")[-1] == "ESPERE")
    assert phone.state("ext-abc") == "running"
    status, body = phone.ask("POST", "/runs/ext-abc/abc/cancel", {})
    assert status == 200 and json.loads(body)["status"] == "cancelled"
    assert len(phone.log("parou")) == 1 and phone.state("ext-abc") == "finished"
    if window is not None:
        assert _until(lambda: bool(window.got("result")))
        # A janela não recebe a resposta de um pedido que ela não fez.
        assert window.got("control_response") == []
    assert phone.ask("POST", "/runs/ext-abc/abc/cancel", {})[0] == 409


def test_o_claude_que_sai_no_meio_vira_erro(phone: _Phone) -> None:
    agent = _start(phone, "QUEBRE")
    assert _until(lambda: phone.state(agent) == "error")


# --- Permitir ou negar -------------------------------------------------------------------------------


def test_permitir_vale_uma_vez(phone: _Phone) -> None:
    agent = _start(phone, "PERMITIR PERMITIR")
    first = phone.waiting(agent, "permissao")
    assert first["title"] == "Rodar este comando?" and first["where"] == "Na pasta repo"
    assert str(first["preview"]).startswith("echo feito") and TOKEN not in json.dumps(first)
    assert phone.ask("GET", f"/runs/{agent}/pergunta")[0] == 204
    assert phone.ask("POST", f"/runs/{agent}/permissao", {"id": first["id"]})[0] == 400
    assert phone.ask("POST", f"/runs/{agent}/permissao", {"id": first["id"], "allow": True})[0] == 200
    second = {}

    def again() -> bool:
        nonlocal second
        second = phone.waiting(agent, "permissao")
        return second["id"] != first["id"]

    assert _until(again)
    # O Claude recebe a entrada que mandou, inteira, sem regra de «sempre permitir».
    assert phone.log("licenca")[0]["got"] == {"behavior": "allow", "updatedInput": {"command": f"echo feito {TOKEN}"}}
    assert phone.ask("POST", f"/runs/{agent}/permissao", {"id": first["id"], "allow": True}) == (409, PERMISSION_DONE)
    assert phone.ask("POST", f"/runs/{agent}/permissao", {"id": second["id"], "allow": True})[0] == 200
    assert _until(lambda: phone.texts(agent)[-1] == "rodou")
    logs = _logs(phone.world.runtime_of(phone.spawns))
    assert "Ação permitida pelo celular." in logs and "echo feito" not in logs


def test_negar(phone: _Phone) -> None:
    agent = _start(phone, "PERMITIR")
    asked = phone.waiting(agent, "permissao")
    assert phone.ask("POST", f"/runs/{agent}/permissao", {"id": asked["id"], "allow": False})[0] == 200
    assert _until(lambda: phone.texts(agent)[-1] == "não rodou")


def test_parar_com_a_permissao_esperando(phone: _Phone) -> None:
    agent = _start(phone, "PERMITIR")
    phone.waiting(agent, "permissao")
    assert phone.ask("POST", f"/runs/{agent}/{agent.removeprefix('ext-')}/cancel", {})[0] == 200
    assert phone.ask("GET", f"/runs/{agent}/permissao")[0] == 204


def test_desligar_encerra_o_que_o_celular_abriu(phone: _Phone) -> None:
    agent = _start(phone, "PERMITIR")
    phone.waiting(agent, "permissao")
    phone.guide.act({"action": "claudePhone", "on": False})
    phone.ask("GET", "/conversas")
    assert _until(lambda: not phone.world.runtime_of(phone.spawns).running.runs.settle())
    assert phone.log("licenca") == []


def test_o_cartao_mostra_o_que_vai_mudar() -> None:
    def card(name: str, **given: object) -> dict[str, object]:
        return permission_of({"tool_name": name, "input": given}, "/casa/repo", lambda text: text)

    edit = card("Edit", file_path="/casa/repo/src/a.ts", old_string="um\ndois", new_string="três")
    assert (edit["where"], edit["preview"]) == ("src/a.ts", "- um\n- dois\n+ três")
    # Fora da pasta do espaço, o caminho vem inteiro.
    assert card("Write", file_path="/etc/hosts", content="x")["where"] == "/etc/hosts"
    long = card("Write", file_path="/casa/repo/a", content="x" * 5000)
    assert long["truncated"] is True and len(str(long["preview"])) == 4000
    assert card("mcp__banco__apagar", tabela="a")["where"] == "mcp__banco__apagar"


# --- Uma resposta para os dois lados -----------------------------------------------------------------


def test_celular_responde_primeiro_e_o_cartao_da_janela_fecha(phone: _Phone) -> None:
    window = phone.window("abc")
    window.say("PERMITIR")
    asked = phone.waiting("ext-abc", "permissao")
    assert phone.ask("POST", "/runs/ext-abc/permissao", {"id": asked["id"], "allow": True})[0] == 200
    assert _until(lambda: [item["request_id"] for item in window.got("control_cancel_request")] == [asked["id"]])
    # A resposta atrasada da janela não chega ao Claude.
    window.send({"type": "control_response", "response": {"request_id": asked["id"], "response": {"behavior": "deny"}}})
    assert _until(lambda: bool(window.got("result")))
    assert [row["got"]["behavior"] for row in phone.log("licenca")] == ["allow"]  # type: ignore[index]


def test_janela_responde_primeiro_e_o_celular_recebe_409(phone: _Phone) -> None:
    window = phone.window("abc")
    window.say("PERMITIR")
    asked = phone.waiting("ext-abc", "permissao")
    response = {"request_id": asked["id"], "response": {"behavior": "deny", "message": "não"}}
    window.send({"type": "control_response", "response": response})
    assert _until(lambda: bool(window.got("result")))
    assert phone.ask("POST", "/runs/ext-abc/permissao", {"id": asked["id"], "allow": True}) == (409, PERMISSION_DONE)
    assert [row["got"]["behavior"] for row in phone.log("licenca")] == ["deny"]  # type: ignore[index]


@pytest.mark.parametrize("opened", [False, True])
def test_pergunta(phone: _Phone, opened: bool) -> None:
    if opened:
        phone.window("abc")
    assert phone.ask("POST", "/runs/ext-abc", {"folder": "Acme", "prompt": "PERGUNTA"})[0] == 201
    asked = phone.waiting("ext-abc", "pergunta")
    assert asked["questions"] == [{"prompt": "Qual cor?", "options": ["Azul", "Verde"], "multiple": False}]
    assert phone.ask("GET", "/runs/ext-abc/permissao")[0] == 204
    assert phone.ask("POST", "/runs/ext-abc/pergunta", {"id": asked["id"], "answers": []})[0] == 400
    assert phone.ask("POST", "/runs/ext-abc/pergunta", {"id": asked["id"], "answers": ["Verde"]})[0] == 200
    assert _until(lambda: phone.texts("ext-abc")[-1] == "respondido")
    assert phone.log("resposta")[0]["got"]["updatedInput"]["answers"] == {"Qual cor?": "Verde"}  # type: ignore[index]
    assert phone.ask("POST", "/runs/ext-abc/pergunta", {"id": asked["id"], "answers": ["Azul"]}) == (409, QUESTION_DONE)


# --- Credencial só na extensão -----------------------------------------------------------------------


@pytest.mark.parametrize(("missing", "phrase"), [("sem-login", NO_LOGIN), ("sem-confianca", NO_TRUST)], ids=["login", "confianca"])
def test_sem_login_ou_sem_confianca_nao_comeca(phone: _Phone, missing: str, phrase: str) -> None:
    (phone.world.config / missing).touch()
    assert phone.ask("POST", "/runs", {"folder": "Acme", "prompt": "oi"}) == (409, phrase)
    assert phone.log("abriu") == []


def test_a_ponte_morta_a_forca_leva_o_claude_junto(phone: _Phone) -> None:
    window = phone.window("abc")
    assert _until(lambda: len(phone.log("abriu")) == 1)
    claude = int(phone.log("abriu")[0]["pid"])  # type: ignore[call-overload]
    window.child.kill()
    window.child.wait(5)
    assert _until(lambda: not Path("/proc", str(claude)).exists())
    # O socket que sobrou não atrapalha: a conversa está fechada e o celular continua nela.
    shutil.rmtree(phone.world.config / "sessions", ignore_errors=True)
    assert phone.ask("POST", "/runs/ext-abc", {"folder": "Acme", "prompt": "segue"})[0] == 201
    assert _until(lambda: phone.state("ext-abc") == "finished")
    assert list(bridges_dir(phone.folder).glob("*.sock")) == []


def test_o_socket_e_so_da_pessoa(phone: _Phone) -> None:
    phone.window("abc")
    folder = bridges_dir(phone.folder)
    socket = next(folder.glob("*.sock"))
    assert folder.stat().st_mode & 0o777 == 0o700 and socket.stat().st_mode & 0o777 == 0o600
    phone.windows.pop().close()
    deadline = time.monotonic() + 3
    while socket.exists() and time.monotonic() < deadline:
        time.sleep(0.05)
    assert not socket.exists()
