"""Cenários de `claude-extensao`, tasks 5.1 e 5.2: o celular lê as conversas da extensão e não escreve nada.

O espaço com extensão não tem porta de run, `Runs`, `conversations.json` nem modelos: o runtime monta `ExtensionReadOnly`.
`GET /conversas` e `GET /runs/<ext-id>/<id>` vêm do leitor de `extension_sessions`; `POST /runs`, `POST /runs/<agente>` e o
cancelamento dão `409` com a frase fixa. Só amostras sintéticas, chaves e tokens falsos, `tmp_path` como raiz de dados e
`HOME` de teste. Sem rede (galeria falsa), sem SDK; sockets só em 127.0.0.1, porta 0.
"""

from __future__ import annotations

import builtins
import json
import os
import sys
import threading
from pathlib import Path

import pytest

from workspace_agent.claude.extension_account import create_account_dir
from workspace_agent.claude.extension_runs import READ_ONLY
from workspace_agent.claude.extension_sessions import UNRECOGNIZED, encode_project_dir

from test_extensao_instalacao import FakeGallery, _extension_space, _Never, _publish
from test_extensao_sessoes import _result, _say, _use, _user, _write
from test_espacos import _close, _local, _open_space, _phone, _snapshot
from test_guia import _ask, _guide, _Spawns

FAKE_ANTHROPIC = "sk-ant-api03-chave-de-mentira-123456"
FAKE_TOKEN = "ghp_tokenfalsodasaida1234567890"


@pytest.fixture(autouse=True)
def _isolated(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """`~/.claude` é sempre uma pasta de teste; a plataforma da galeria é fixa."""
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setattr("platform.machine", lambda: "x86_64")


class _World:
    """Um espaço com extensão («Acme», conta «Empresa») e a pasta das sessões da conta dele."""

    def __init__(self, tmp_path: Path) -> None:
        self.tmp = tmp_path
        self.machine, self.space = _extension_space(tmp_path)
        self.root = self.space.folders[0].path
        self.config = create_account_dir(self.machine, "empresa")
        self.home = tmp_path / "home"
        self.gallery = FakeGallery()
        _publish(self.gallery, "2.1.353")
        self.options = {"extension_client": self.gallery, "extension_stop": _Never()}

    def project(self, config: Path | None = None, root: str | None = None) -> Path:
        return (config or self.config) / "projects" / encode_project_dir(root or self.root)

    def session(self, session_id: str, records: list[object], config: Path | None = None, root: str | None = None) -> Path:
        return _write(self.project(config, root), session_id, records)

    def open(self):
        return _open_space(self.machine, self.space, None, **self.options)

    def spawns(self) -> _Spawns:
        return _Spawns(self.machine, options={self.space.id: self.options})

    def runtime_of(self, spawns: _Spawns):
        return spawns.apps[self.space.id]


def _conversations(body: str) -> list[dict[str, object]]:
    return json.loads(body)["conversations"]


def _logs(app) -> str:
    """Logs do runtime (a mesma lista que a janela mostra) e o diário das rotas do celular, em texto."""
    status, body = _local(app, "GET", "/editor/logs")
    assert status == 200
    journal = app.running.listener.phone_routes.journal
    return body + json.dumps([note.text for note in journal.entries()])


# --- 5.1: sem porta de run, sem Runs, sem conversations.json, sem modelos ---------------------------------------


def test_extensao_celular_sem_sdk(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from workspace_agent.claude.extension_runs import ExtensionReadOnly
    from workspace_agent.agent.runs import Runs

    # Importar um dos dois SDKs levantaria `ImportError` aqui: o ramo da extensão nunca os toca.
    for name in ("claude_agent_sdk", "cursor_sdk"):
        monkeypatch.setitem(sys.modules, name, None)
    world = _World(tmp_path)
    app = world.open()
    try:
        running = app.running
        assert isinstance(running.runs, ExtensionReadOnly) and not isinstance(running.runs, Runs)
        assert running.listener.chat_runs is None
        assert running.writer is None
        assert not hasattr(running.runs, "port")
        assert _phone(app, "GET", "/pastas")[0] == 200
        assert sys.modules["claude_agent_sdk"] is None and sys.modules["cursor_sdk"] is None
    finally:
        _close(app)


def test_extensao_aba_sem_conversa_do_workspace_runtime_so_leitura(tmp_path: Path) -> None:
    world = _World(tmp_path)
    app = world.open()
    folder = world.machine / "espacos" / world.space.id
    try:
        assert app.running.listener.editor_settings.space["provider"] == "claude-extension"
        # O chat do workspace não tem o que mostrar: sem `Runs`, o documento é o vazio.
        assert _local(app, "GET", "/editor/chat")[0] == 200
        assert json.loads(_local(app, "GET", "/editor/chat")[1])["empty"] is True
    finally:
        _close(app)
    for name in ("conversations.json", "mcp.json", "skills.json", "model.json", "modelos.json"):
        assert not (folder / name).exists(), name
    assert not (folder / "plugins").exists()
    # O que o espaço sempre tem continua lá: o perfil da janela com as chaves da extensão.
    settings = json.loads((folder / "editor" / "User" / "settings.json").read_text(encoding="utf-8"))
    assert settings["workspaceAgent.rightHalf"] == "claudeEditor"


def test_extensao_envio_sem_modelo_do_espaco_com_extensao(tmp_path: Path) -> None:
    from test_espacos import ANA_KEY, BIA_KEY, _machine, _space
    from test_modelos import AUTO, COMPOSER, _models_of
    from test_guia import _SpacePort
    from workspace_agent.core.copy_store import put_extension_account
    from workspace_agent.core.domain import Folder
    from workspace_agent.core.spaces import create_space

    machine = _machine(tmp_path)
    cursor = _space(machine, "workspace-acme", "ana", "acme-direct")
    _models_of(machine, cursor.id, AUTO, COMPOSER)
    put_extension_account(machine / "accounts.json", "empresa", "Empresa", "contas-claude/empresa")
    disk = tmp_path / "disco" / "plano"
    disk.mkdir(parents=True)
    plan, error = create_space(machine, "Plano", "empresa", (Folder("plano", str(disk)),), provider="claude-extension")
    assert error is None and plan is not None
    gallery = FakeGallery()
    _publish(gallery, "2.1.353")
    options = {plan.id: {"extension_client": gallery, "extension_stop": _Never()}}
    spawns = _Spawns(machine, {cursor.id: _SpacePort("acme")}, options=options)
    guide = _guide(machine, spawns)
    try:
        status, body = _ask(guide, "GET", "/modelos")
        assert status == 200
        assert [item["id"] for item in json.loads(body)["models"]] == ["auto", "composer"]
        assert ANA_KEY not in body and BIA_KEY not in body
        # O espaço com extensão não subiu para isto e não gravou lista de modelos.
        assert plan.id not in spawns.calls
        assert not (machine / "espacos" / plan.id / "modelos.json").exists()
    finally:
        spawns.close()
        guide.stop()


def test_extensao_envio_sem_modelo_nao_sobe_o_runtime(tmp_path: Path) -> None:
    # Sem nenhuma lista guardada, o espaço com extensão não sobe só para dar o 409 de «sem modelo».
    (tmp_path / "so").mkdir()
    world = _World(tmp_path / "so")
    spawns = world.spawns()
    guide = _guide(world.machine, spawns)
    try:
        assert _ask(guide, "GET", "/modelos")[0] == 409
        assert spawns.calls == []
    finally:
        spawns.close()
        guide.stop()


# --- 5.2: lista e fio pelo leitor, no runtime e pelo guia -------------------------------------------------------


def test_extensao_comandos_vazios(tmp_path: Path) -> None:
    world = _World(tmp_path)
    app = world.open()
    try:
        status, body = _phone(app, "GET", "/comandos?pasta=Acme")
        assert status == 200
        assert json.loads(body) == {"commands": []}
        assert _phone(app, "GET", "/comandos?pasta=Outra")[0] == 404
    finally:
        _close(app)


def test_extensao_celular_lista(tmp_path: Path) -> None:
    world = _World(tmp_path)
    older = world.session("antiga", [_user("pergunta antiga"), _say("resposta antiga")])
    newer = world.session("recente", [_user("pergunta nova"), _say("resposta nova")])
    os.utime(older, (1_000_000, 1_000_000))
    os.utime(newer, (2_000_000, 2_000_000))
    spawns = world.spawns()
    guide = _guide(world.machine, spawns)
    try:
        status, body = _ask(guide, "GET", "/conversas")
        assert status == 200
        # O espaço estava fechado: o guia subiu o runtime dele sem janela só para ler as sessões.
        assert spawns.calls == [world.space.id]
        assert _conversations(body) == [
            {"agentId": "ext-recente", "runId": "recente", "folder": "Acme", "status": "finished"}
            | {"canSend": False, "open": False, "updatedAt": "1970-01-24T03:33:20+00:00"},
            {"agentId": "ext-antiga", "runId": "antiga", "folder": "Acme", "status": "finished"}
            | {"canSend": False, "open": False, "updatedAt": "1970-01-12T13:46:40+00:00"},
        ]
        assert not (world.machine / "espacos" / world.space.id / "conversations.json").exists()
        # O fio, pelo mesmo caminho: o texto das duas pontas e o status final que o celular espera.
        status, thread = _ask(guide, "GET", "/runs/ext-recente/recente")
        assert status == 200
        rows = [json.loads(line) for line in thread.splitlines()]
        assert rows == [
            {"kind": "user", "text": "pergunta nova"},
            {"kind": "assistant", "text": "resposta nova"},
            {"kind": "status", "state": "finished"},
        ]
        assert _ask(guide, "GET", "/runs/ext-recente/outra")[0] == 404
        # Com o runtime no ar a lista sai igual, sem subir outro.
        assert _conversations(_ask(guide, "GET", "/conversas")[1])[0]["agentId"] == "ext-recente"
        assert spawns.calls == [world.space.id]
    finally:
        spawns.close()
        guide.stop()


def test_extensao_celular_pasta_de_outro_projeto(tmp_path: Path) -> None:
    world = _World(tmp_path)
    world.session("do-espaco", [_user("meu")])
    world.session("de-outro", [_user("NAO-E-DO-ESPACO")], root="/outro/diretorio")
    world.session("parecida", [_user("NAO-E-DO-ESPACO")], root=world.root + "-extra")
    spawns = world.spawns()
    guide = _guide(world.machine, spawns)
    try:
        status, body = _ask(guide, "GET", "/conversas")
        assert status == 200
        assert [item["agentId"] for item in _conversations(body)] == ["ext-do-espaco"]
        app = world.runtime_of(spawns)
        for other in ("de-outro", "parecida"):
            assert _phone(app, "GET", f"/runs/ext-{other}/{other}")[0] == 404
        assert "NAO-E-DO-ESPACO" not in body + _logs(app)
    finally:
        spawns.close()
        guide.stop()


def test_extensao_celular_leitor_usa_a_pasta_certa(tmp_path: Path) -> None:
    world = _World(tmp_path)
    world.session("da-empresa", [_user("empresa"), _say("ok")])
    # O mesmo diretório na pasta padrão da máquina: de outra conta, nunca lido por este espaço.
    world.session("do-padrao", [_user("PADRAO")], config=world.home / ".claude")
    spawns = world.spawns()
    guide = _guide(world.machine, spawns)
    try:
        status, body = _ask(guide, "GET", "/conversas")
        assert status == 200
        assert [item["agentId"] for item in _conversations(body)] == ["ext-da-empresa"]
        app = world.runtime_of(spawns)
        assert _phone(app, "GET", "/runs/ext-do-padrao/do-padrao")[0] == 404
        assert _phone(app, "GET", "/runs/ext-da-empresa/da-empresa")[0] == 200
    finally:
        spawns.close()
        guide.stop()


def test_extensao_celular_link_simbolico(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    world = _World(tmp_path)
    folder = world.project()
    world.session("real", [_user("ok")])
    outside = tmp_path / "fora"
    outside.mkdir()
    target = outside / "alvo.jsonl"
    target.write_text(json.dumps(_user("CONTEUDO-DO-ALVO")) + "\n", encoding="utf-8")
    (folder / "atalho.jsonl").symlink_to(target)
    opened: list[str] = []
    real_open = os.open

    def watching(path: object, *args: object, **kwargs: object) -> int:
        opened.append(str(path))
        return real_open(path, *args, **kwargs)  # type: ignore[arg-type]

    monkeypatch.setattr(os, "open", watching)
    spawns = world.spawns()
    guide = _guide(world.machine, spawns)
    try:
        status, body = _ask(guide, "GET", "/conversas")
        assert status == 200
        assert [item["agentId"] for item in _conversations(body)] == ["ext-real"]
        app = world.runtime_of(spawns)
        status, answer = _phone(app, "GET", "/runs/ext-atalho/atalho")
        assert status == 404 and "CONTEUDO-DO-ALVO" not in answer
        assert not any(path.endswith(("atalho.jsonl", "alvo.jsonl")) for path in opened)
    finally:
        spawns.close()
        guide.stop()


def test_extensao_celular_atualizacao_muda_o_formato(tmp_path: Path) -> None:
    world = _World(tmp_path)
    world.session("conhecida", [_user("oi"), _say("ola")])
    world.session("futura", [{"tipo": "inventado", "carga": {"x": 1}}, {"outro": True}])
    spawns = world.spawns()
    guide = _guide(world.machine, spawns)
    try:
        status, body = _ask(guide, "GET", "/conversas")
        assert status == 200
        assert {item["agentId"] for item in _conversations(body)} == {"ext-conhecida", "ext-futura"}
        status, thread = _ask(guide, "GET", "/runs/ext-futura/futura")
        assert status == 200
        assert [json.loads(line) for line in thread.splitlines()][0] == {"kind": "assistant", "text": UNRECOGNIZED}
        normal = _ask(guide, "GET", "/runs/ext-conhecida/conhecida")[1]
        assert UNRECOGNIZED not in normal and "ola" in normal
    finally:
        spawns.close()
        guide.stop()


def test_extensao_celular_arquivo_ilegivel(tmp_path: Path) -> None:
    world = _World(tmp_path)
    world.session("boa", [_user("oi")])
    broken = world.session("trancada", [_user("SEGREDO-DA-SESSAO")])
    broken.chmod(0)
    spawns = world.spawns()
    guide = _guide(world.machine, spawns)
    try:
        status, body = _ask(guide, "GET", "/conversas")
        assert status == 200
        if os.access(broken, os.R_OK):  # executando como root, `chmod 0` não impede a leitura
            pytest.skip("o arquivo continua legível para este usuário")
        assert [item["agentId"] for item in _conversations(body)] == ["ext-boa"]
        logs = _logs(world.runtime_of(spawns))
        assert "trancada" in logs and "SEGREDO-DA-SESSAO" not in logs
        assert str(world.config) not in logs and str(tmp_path) not in logs
    finally:
        broken.chmod(0o600)
        spawns.close()
        guide.stop()


# --- 5.2: segredo na saída ---------------------------------------------------------------------------------------


def test_extensao_segredo_token_na_saida_de_ferramenta(tmp_path: Path) -> None:
    from conftest import CREDENTIAL

    world = _World(tmp_path)
    world.session(
        "tok",
        [
            _user(f"minha chave é {FAKE_ANTHROPIC}"),
            _use("b1", "Bash", {"command": f"echo {FAKE_TOKEN}"}),
            _result("b1", f"saida com {FAKE_TOKEN} e {FAKE_ANTHROPIC}"),
            _say(f"rodei e usei a credencial {CREDENTIAL}"),
        ],
    )
    spawns = world.spawns()
    guide = _guide(world.machine, spawns)
    try:
        assert _ask(guide, "GET", "/conversas")[0] == 200
        status, thread = _ask(guide, "GET", "/runs/ext-tok/tok")
        assert status == 200
        for secret in (FAKE_TOKEN, FAKE_ANTHROPIC, CREDENTIAL):
            assert secret not in thread
        assert "saida com" not in thread and "echo" not in thread
        assert "[oculto]" in thread
        rows = [json.loads(line) for line in thread.splitlines()]
        assert [(row["kind"], row.get("name", "")) for row in rows if row["kind"] == "tool"] == [("tool", "Bash")]
        # Logs do runtime e o diário das rotas do celular também não trazem o fio nem o segredo.
        app = world.runtime_of(spawns)
        logs = _logs(app)
        for secret in (FAKE_TOKEN, FAKE_ANTHROPIC, CREDENTIAL, "rodei e usei", "saida com"):
            assert secret not in logs
        assert FAKE_TOKEN not in json.dumps([note.text for note in guide.journal.entries()])
    finally:
        spawns.close()
        guide.stop()


def test_extensao_credencial_nada_escrito_nas_pastas_das_contas(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    world = _World(tmp_path)
    default = world.home / ".claude"
    for config, name in ((default, "padrao"), (world.config, "empresa")):
        world.session(name, [_user("oi"), _use("t", "Read"), _result("t", "x"), _say("ok")], config=config)
    protected = (str(default), str(world.config))
    before = {str(config): _snapshot(config) for config in (default, world.config)}
    writes: list[str] = []
    real_builtin_open = builtins.open
    real_os_open = os.open

    def checked_open(file: object, mode: str = "r", *args: object, **kwargs: object) -> object:
        if str(file).startswith(protected) and set(mode) & set("wax+"):
            writes.append(str(file))
        return real_builtin_open(file, mode, *args, **kwargs)  # type: ignore[call-overload]

    def checked_os_open(path: object, flags: int, *args: object, **kwargs: object) -> int:
        write_flags = os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND
        if str(path).startswith(protected) and flags & write_flags:
            writes.append(str(path))
        return real_os_open(path, flags, *args, **kwargs)  # type: ignore[arg-type]

    monkeypatch.setattr(builtins, "open", checked_open)
    monkeypatch.setattr(os, "open", checked_os_open)
    spawns = world.spawns()
    guide = _guide(world.machine, spawns)
    try:
        assert _ask(guide, "GET", "/conversas")[0] == 200
        assert _ask(guide, "GET", "/runs/ext-empresa/empresa")[0] == 200
    finally:
        spawns.close()
        guide.stop()
    monkeypatch.undo()
    assert writes == []
    assert {str(config): _snapshot(config) for config in (default, world.config)} == before
    assert not list(world.config.glob("*.lock")) and not list(default.glob("*.lock"))


# --- 5.2: envio recusado como somente leitura --------------------------------------------------------------------


def test_extensao_envio_chat_novo_recusado(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    for name in ("claude_agent_sdk", "cursor_sdk"):
        monkeypatch.setitem(sys.modules, name, None)
    world = _World(tmp_path)
    spawns = world.spawns()
    guide = _guide(world.machine, spawns)
    prompt = "PROMPT-FALSO-DE-CHAT-NOVO-123"
    try:
        status, body = _ask(guide, "POST", "/runs", {"folder": "Acme", "prompt": prompt})
        assert (status, body) == (409, READ_ONLY)
        assert not (world.machine / "espacos" / world.space.id / "conversations.json").exists()
        assert prompt not in _logs(world.runtime_of(spawns))
        # Direto no runtime, sem o guia, a resposta é a mesma.
        assert _phone(world.runtime_of(spawns), "POST", "/runs", {"folder": "Acme", "prompt": prompt}) == (409, READ_ONLY)
    finally:
        spawns.close()
        guide.stop()


def test_extensao_envio_continuar_recusado(tmp_path: Path) -> None:
    world = _World(tmp_path)
    world.session("abc", [_user("oi"), _say("ola")])
    spawns = world.spawns()
    guide = _guide(world.machine, spawns)
    prompt = "PROMPT-FALSO-PARA-CONTINUAR-456"
    try:
        status, body = _ask(guide, "POST", "/runs/ext-abc", {"folder": "Acme", "prompt": prompt})
        assert (status, body) == (409, READ_ONLY)
        app = world.runtime_of(spawns)
        assert prompt not in _logs(app)
        assert prompt not in json.dumps([note.text for note in guide.journal.entries()])
        # Nada foi escrito na sessão: o fio é o mesmo de antes.
        assert "PROMPT-FALSO" not in _ask(guide, "GET", "/runs/ext-abc/abc")[1]
        # A recusa curta aparece em Logs, sem o prompt (o Logs lê o mesmo texto fixo).
        assert any(READ_ONLY in note.text for note in app.running.listener.journal.entries())
    finally:
        spawns.close()
        guide.stop()


def test_extensao_envio_parar_recusado(tmp_path: Path) -> None:
    world = _World(tmp_path)
    world.session("abc", [_user("oi"), _say("ola")])
    spawns = world.spawns()
    guide = _guide(world.machine, spawns)
    try:
        status, body = _ask(guide, "POST", "/runs/ext-abc/abc/cancel", {})
        assert (status, body) == (409, READ_ONLY)
    finally:
        spawns.close()
        guide.stop()


def test_extensao_celular_leitor_somente_leitura_puro(tmp_path: Path) -> None:
    """`ExtensionReadOnly` sem pasta de conta válida: lista vazia, fio 404, escrita sempre `409`, e `rescope` só de raízes."""
    from conftest import space_scope
    from workspace_agent.core.domain import Folder
    from workspace_agent.claude.extension_runs import ExtensionReadOnly

    first, second = Folder("a", str(tmp_path / "a")), Folder("b", str(tmp_path / "b"))
    reader = ExtensionReadOnly(space_scope(first, name="Plano", account="empresa"), None)
    assert json.loads(reader.list_conversations().body) == {"conversations": []}
    assert reader.follow("ext-x", "x").status == 404
    assert json.loads(reader.list_folders().body) == {"folders": [{"name": "Plano", "path": first.path}]}
    for outcome in (reader.create("Plano", "p"), reader.send("ext-x", "p"), reader.cancel("ext-x", "x")):
        assert (outcome.status, outcome.body) == (409, READ_ONLY)
    assert reader.settle() is False
    assert reader.rescope(space_scope(first, second, name="Plano", account="empresa")) is True
    assert reader.rescope(space_scope(first, name="Outro", account="empresa")) is False
    assert [item.name for item in reader.scope().roots] == ["a", "b"]
    assert not (tmp_path / "a").exists()


class _Stuck(FakeGallery):
    """Um Open VSX que trava no primeiro pedido até o teste soltar: sem rede, sem sleep."""

    def __init__(self) -> None:
        super().__init__()
        self.asked = threading.Event()
        self.release = threading.Event()

    def get_json(self, url: str) -> dict[str, object]:
        self.asked.set()
        assert self.release.wait(30)
        return super().get_json(url)


def test_extensao_lista_nao_espera_a_instalacao(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from workspace_agent.claude import extension_install

    # `GET /extensao` (só da janela) esperaria o limite inteiro: aqui o limite é curto e a lista nem passa por ele.
    monkeypatch.setattr(extension_install, "FIRST_WAIT", 0.2)
    world = _World(tmp_path)
    stuck = _Stuck()
    _publish(stuck, "2.1.353")
    world.options = {"extension_client": stuck, "extension_stop": _Never()}
    world.session("abc", [_user("oi"), _say("ola")])
    spawns = world.spawns()
    guide = _guide(world.machine, spawns)
    try:
        status, body = _ask(guide, "GET", "/conversas")
        assert status == 200
        assert [item["agentId"] for item in _conversations(body)] == ["ext-abc"]
        assert _ask(guide, "GET", "/runs/ext-abc/abc")[0] == 200
        app = world.runtime_of(spawns)
        # A instalação está presa na rede: o estado diz `installing`, e a pasta da extensão ainda não existe.
        assert stuck.asked.wait(5)
        status, answer = _local(app, "GET", "/extensao")
        assert status == 200 and json.loads(answer) == {"state": "installing", "version": "", "pendingReload": False, "pendingVersion": ""}
        # Solta a rede: a instalação termina em segundo plano e a frase de versão chega a Logs.
        stuck.release.set()
        assert app.running.extension_loop.wait_first(10)
        assert json.loads(_local(app, "GET", "/extensao")[1]) == {"state": "installed", "version": "2.1.353", "pendingReload": False, "pendingVersion": ""}
        assert any(note.text == "Extensão do Claude na versão 2.1.353." for note in app.running.listener.journal.entries())
    finally:
        stuck.release.set()
        spawns.close()
        guide.stop()
