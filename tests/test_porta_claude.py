"""Cenários de `claude-na-run`, tasks 5.1 a 5.4: porta pelo provedor do espaço, chave da conta, ligações e best-of-n.

SDK falso (`fake_claude`, `fake_sdk`), sem rede e sem o binário do Claude. Sockets só em 127.0.0.1, porta 0.
"""

from __future__ import annotations

import asyncio
import json
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import fake_claude
import pytest
from fake_claude import AssistantMessage, Hold, TextBlock, done

from conftest import phone_gateway, space_scope
from workspace_agent import claude_spend
from workspace_agent.__main__ import start, stop
from workspace_agent.chat import NOTICE_EMPTY, NOTICE_LIMIT
from workspace_agent.claude_run import ClaudePort
from workspace_agent.copy_store import put_account
from workspace_agent.domain import Folder, KeyGate, KeyRecord, agent_is_of
from workspace_agent.models import ModelOption, write_model_list
from workspace_agent.runs import Runs
from workspace_agent.sdk_run import SdkPort
from workspace_agent.spaces import create_space, space_dir
from workspace_agent.worktrees import Worktrees

CLAUDE_KEY = "chave-claude-de-teste-0101"
CURSOR_KEY = "chave-cursor-de-teste-0202"


def _machine(tmp_path: Path, *, claude: bool = True) -> Path:
    machine = tmp_path / "maquina"
    machine.mkdir(parents=True, exist_ok=True)
    put_account(machine / "accounts.json", "ana", "Ana", None, CURSOR_KEY, active=True)
    if claude:
        put_account(machine / "accounts.json", "pessoal", "pessoal", None, CLAUDE_KEY, active=False, provider="claude")
    return machine


def _space(machine: Path, tmp_path: Path, provider: str):
    name = "Pesquisa" if provider == "claude" else "Loja"
    folder = tmp_path / "disco" / name.lower()
    folder.mkdir(parents=True, exist_ok=True)
    found, error = create_space(machine, name, "pessoal" if provider == "claude" else "ana", (Folder(name.lower(), str(folder)),), provider=provider)
    assert error is None and found is not None
    return found


def _up(machine: Path, found, port: object | None = None, **kwargs: object):
    return start(
        launch=lambda *_a, **_k: None,
        which=lambda _name: None,
        profile_dir=machine / "perfil",
        pick=lambda: None,
        phone_path=machine / "phone-secret.json",
        launch_window=False,
        space=found.id,
        data_root=machine,
        run_port=port,
        **kwargs,
    )


def _until(check, timeout: float = 5.0) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if check():
            return True
        time.sleep(0.01)
    return check()


def _finish(running, agent: str, run: str) -> str:
    def settled() -> bool:
        running.runs.follow(agent, run)
        item = running.runs.board.get(agent, run)
        return item is not None and item.status != "running"

    assert _until(settled)
    return running.runs.board.get(agent, run).status


def _create(running, prompt: str = "oi") -> tuple[int, str, str]:
    outcome = running.runs.create(running.scope.space_name, prompt)
    body = json.loads(outcome.body) if outcome.status == 201 else {}
    return outcome.status, body.get("agentId", ""), body.get("runId", "")


@pytest.fixture
def sdk(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    return fake_claude.install(monkeypatch)


# --- 5.1: a porta pelo provedor do espaço -----------------------------------------------------------


def test_porta_pelo_provedor_do_espaco(tmp_path: Path, sdk) -> None:
    machine = _machine(tmp_path)
    claude = _space(machine, tmp_path, "claude")
    running = _up(machine, claude)
    try:
        assert isinstance(running.runs.port, ClaudePort)
        assert not isinstance(running.runs.port, SdkPort)
        assert running.runs.port.config_dir == space_dir(machine, claude.id) / "claude"
    finally:
        stop(running)
    cursor = _space(machine, tmp_path, "cursor")
    other = _up(machine, cursor)
    try:
        assert isinstance(other.runs.port, SdkPort)
        assert not isinstance(other.runs.port, ClaudePort)
    finally:
        stop(other)


def test_dominio_decide_o_dono_do_id() -> None:
    assert agent_is_of("claude", "claude-abc") and not agent_is_of("claude", "agent-abc")
    assert agent_is_of("cursor", "agent-abc") and not agent_is_of("cursor", "claude-abc")


def _write_conversation(machine: Path, found, agent: str, account: str) -> None:
    (space_dir(machine, found.id) / "conversations.json").write_text(
        json.dumps(
            {
                "conversations": [
                    {
                        "agentId": agent,
                        "runId": "run-antiga",
                        "folder": found.name,
                        "account": account,
                        "title": "Salva",
                        "status": "finished",
                        "thread": [{"kind": "user", "text": "primeiro", "name": "", "state": ""}],
                    }
                ]
            }
        ),
        encoding="utf-8",
    )


def test_conversa_de_outro_provedor_404(tmp_path: Path, sdk) -> None:
    machine = _machine(tmp_path)
    found = _space(machine, tmp_path, "claude")
    _write_conversation(machine, found, "agent-salvo", "pessoal")
    running = _up(machine, found)
    try:
        assert running.runs.board.knows("agent-salvo")
        outcome = running.runs.send("agent-salvo", "continue")
        assert outcome.status == 404
        assert "não foi encontrado" in outcome.body
        assert sdk.clients == []
    finally:
        stop(running)


class _CountingPort:
    """Uma porta do Cursor que conta qualquer chamada."""

    def __init__(self) -> None:
        self.calls: list[str] = []

    def live(self, agent_id: str) -> bool:
        self.calls.append("live")
        return False

    def resume(self, request: object) -> str:
        self.calls.append("resume")
        return "run-2"

    def send(self, agent_id: str, prompt: str) -> str:
        self.calls.append("send")
        return "run-2"


def test_conversa_claude_num_espaco_cursor_404(tmp_path: Path) -> None:
    machine = _machine(tmp_path)
    found = _space(machine, tmp_path, "cursor")
    _write_conversation(machine, found, "claude-salvo", "ana")
    port = _CountingPort()
    running = _up(machine, found, port)
    try:
        outcome = running.runs.send("claude-salvo", "continue")
        assert outcome.status == 404
        assert "não foi encontrado" in outcome.body
        assert port.calls == []
    finally:
        stop(running)


def test_espaco_cursor_segue_igual(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    import fake_sdk

    monkeypatch.delitem(sys.modules, "claude_agent_sdk", raising=False)
    fake_sdk.install(monkeypatch)
    machine = _machine(tmp_path)
    found = _space(machine, tmp_path, "cursor")
    listed: list[str] = []

    def list_models(secret: str) -> list[ModelOption]:
        listed.append(secret)
        return [ModelOption("composer-2", "Composer 2", (), {})]

    running = _up(machine, found, list_models=list_models)
    try:
        assert isinstance(running.runs.port, SdkPort)
        assert running.runs.provider == "cursor"
        assert running.runs.read_key() == CURSOR_KEY
        # O limite do período do Cursor segue valendo no espaço Cursor.
        running.runs.read_period = lambda: {"limited": True, "other": 100, "auto": 100}
        running.runs._model_override = {"id": "gpt-5"}
        assert running.runs.create("Loja", "oi").status == 403
        running.runs._model_override = None
        running.runs.read_period = lambda: None
        status, agent, run = _create(running)
        assert status == 201 and agent.startswith("agent-")
        assert running.listener.models_now()[0].id == "composer-2"
        assert listed == [CURSOR_KEY]
        assert "claude_agent_sdk" not in sys.modules
    finally:
        stop(running)


# --- 5.2: chave da conta, limite do Cursor e várias runs ---------------------------------------------


def test_run_do_claude_usa_a_chave_da_conta_do_espaco(tmp_path: Path, sdk) -> None:
    machine = _machine(tmp_path)
    found = _space(machine, tmp_path, "claude")
    running = _up(machine, found)
    try:
        assert running.runs.read_key() == CLAUDE_KEY
        status, agent, run = _create(running)
        assert status == 201 and agent.startswith("claude-")
        assert _finish(running, agent, run) == "finished"
        assert sdk.clients[0].options.env["ANTHROPIC_API_KEY"] == CLAUDE_KEY
    finally:
        stop(running)


def test_paralelo_no_claude(tmp_path: Path, sdk) -> None:
    machine = _machine(tmp_path)
    found = _space(machine, tmp_path, "claude")
    hold = Hold()
    sdk.plan([hold, AssistantMessage([TextBlock("primeira")]), done()], [AssistantMessage([TextBlock("segunda")]), done()])
    running = _up(machine, found)
    try:
        status, agent, run = _create(running, "começa")
        assert status == 201
        outcome = running.runs.send(agent, "outra frente", "parallel")
        body = json.loads(outcome.body)
        assert outcome.status == 201
        assert body["agentId"].startswith("claude-") and body["agentId"] != agent
        assert running.runs.board.get(agent, run).status == "running"
        assert _finish(running, body["agentId"], body["runId"]) == "finished"
        hold.release()
        assert _finish(running, agent, run) == "finished"
        assert len(sdk.clients) == 2
    finally:
        stop(running)


def test_steer_e_queue_na_porta_claude(tmp_path: Path, sdk) -> None:
    machine = _machine(tmp_path)
    found = _space(machine, tmp_path, "claude")
    hold = Hold()
    sdk.plan([hold, AssistantMessage([TextBlock("primeira")]), done()], [AssistantMessage([TextBlock("depois")]), done()])
    running = _up(machine, found)
    try:
        status, agent, run = _create(running, "começa")
        assert status == 201
        steer = running.runs.send(agent, "mude o rumo", "steer")
        assert steer.status == 200
        queued = running.runs.send(agent, "e depois isto", "queue")
        assert queued.status == 200
        assert ("query", "mude o rumo") in sdk.clients[0].calls
        hold.release()
        assert _finish(running, agent, run) == "finished"
        # O texto guardado sai quando a run termina, na mesma sessão.
        assert _until(lambda: ("query", "e depois isto") in sdk.clients[0].calls)
        assert len(sdk.clients) == 1
    finally:
        stop(running)


def test_espaco_claude_sem_conta_409(tmp_path: Path, sdk) -> None:
    machine = _machine(tmp_path)
    found = _space(machine, tmp_path, "claude")
    (machine / "accounts.json").write_text(json.dumps({"accounts": [], "active": None}), encoding="utf-8")
    running = _up(machine, found)
    try:
        outcome = running.runs.create("Pesquisa", "oi")
        assert outcome.status == 409
        assert "uma run local não começa" in outcome.body
        assert sdk.clients == []
    finally:
        stop(running)


def test_espaco_claude_conta_sem_chave_409() -> None:
    runs = Runs(space_scope(Folder("pesquisa", "/tmp/p"), account="pessoal"), KeyGate(KeyRecord("Ana", None)), lambda: None, lambda _p: True, object())
    runs.provider = "claude"
    outcome = runs.create("pesquisa", "oi")
    assert outcome.status == 409
    assert "uma run local não começa" in outcome.body


class _Urls:
    """Guarda os pedidos de rede de `urllib` e recusa todos: nada de rede em teste."""

    def __init__(self) -> None:
        self.requests: list[tuple[str, dict[str, str]]] = []

    def __call__(self, request: object, *args: object, **kwargs: object) -> object:
        url = getattr(request, "full_url", str(request))
        self.requests.append((url, {k.lower(): v for k, v in getattr(request, "headers", {}).items()}))
        raise OSError("sem rede em teste")


def test_cursor_nao_recebe_chave_claude(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, sdk) -> None:
    urls = _Urls()
    monkeypatch.setattr(urllib.request, "urlopen", urls)
    machine = _machine(tmp_path)
    found = _space(machine, tmp_path, "claude")
    listed: list[str] = []
    running = _up(machine, found, list_models=lambda secret: listed.append(secret) or [])
    try:
        phone_gateway(running, machine / "phone-secret.json")
        from test_run import _home

        home = running.home
        # Task 6.1: o celular lê a lista Claude do espaço; só a Anthropic vê a chave Claude.
        status, _body = _home(home.host, home.port, "GET", "/modelos", home.phone.secret)
        assert status == 200
        assert running.listener.models_now() == []
        running.listener.editor_settings.usage("pessoal")
        settings = running.listener.editor_settings
        settings._detail(settings._public_accounts())
        time.sleep(0.2)
        assert listed == []
        assert [url for url, headers in urls.requests if "cursor.com" in url] == []
        for url, headers in urls.requests:
            if "anthropic.com" in url:
                continue
            assert CLAUDE_KEY not in url and CLAUDE_KEY not in json.dumps(headers)
    finally:
        stop(running)


def test_claude_sem_aviso_de_limite(tmp_path: Path, sdk) -> None:
    machine = _machine(tmp_path)
    found = _space(machine, tmp_path, "claude")
    running = _up(machine, found)
    try:
        # Uma conta do Cursor desta máquina com o período esgotado: o espaço Claude nem a lê.
        exhausted = {"limited": True, "other": 100, "auto": 100}
        running.listener.editor_settings.usage = lambda _account: exhausted
        assert running.runs.read_period() is None
        running.runs._model_override = {"id": "claude-opus-4-5"}
        status, agent, run = _create(running)
        assert status == 201
        assert running.runs.notice is None
        view = json.dumps(running.runs.editor_document(), ensure_ascii=False)
        assert NOTICE_LIMIT not in view and NOTICE_EMPTY not in view
        assert _finish(running, agent, run) == "finished"
        assert sdk.clients[0].options.model == "claude-opus-4-5"
    finally:
        stop(running)


def test_prepare_model_claude_ignora_o_limite() -> None:
    runs = Runs(space_scope(Folder("pesquisa", "/tmp/p"), account="pessoal"), KeyGate(KeyRecord("Ana", None)), lambda: "k", lambda _p: True, object())
    runs.provider = "claude"
    runs.read_period = lambda: {"limited": True, "other": 100, "auto": 100}
    assert runs._prepare_model({"id": "claude-opus-4-5"}) == ({"id": "claude-opus-4-5"}, False)
    assert runs.notice is None


# --- 5.3: ligações da ClaudePort ---------------------------------------------------------------------


def _claude_running(tmp_path: Path, sdk, **kwargs: object):
    machine = _machine(tmp_path)
    found = _space(machine, tmp_path, "claude")
    running = _up(machine, found, ClaudePort(space_dir(machine, found.id) / "claude"), **kwargs)
    return machine, found, running


def test_servidores_e_skills_ligados_na_run_claude(tmp_path: Path, sdk) -> None:
    machine = _machine(tmp_path)
    found = _space(machine, tmp_path, "claude")
    (space_dir(machine, found.id) / "mcp.json").write_text(
        json.dumps(
            {
                "servers": [
                    {"account": "pessoal", "name": "github", "enabled": True, "url": "https://github.example/mcp", "secret": "s3gredo-mcp"},
                    {"account": "pessoal", "name": "postgres", "enabled": False, "url": "https://pg.example/mcp"},
                ],
                "plugins": [],
            }
        ),
        encoding="utf-8",
    )
    running = _up(machine, found)
    try:
        port = running.runs.port
        settings = running.listener.editor_settings
        assert port.questions is running.runs.questions
        assert port.skills_for == settings.run_skills and port.read_skill == settings.read_skill
        status, agent, run = _create(running)
        assert status == 201
        assert set(sdk.clients[0].options.mcp_servers) == {"workspace", "github"}
        assert _finish(running, agent, run) == "finished"
    finally:
        stop(running)


def test_regras_do_cursor_chegam_a_run_claude(tmp_path: Path, sdk) -> None:
    machine = _machine(tmp_path)
    found = _space(machine, tmp_path, "claude")
    repo = Path(found.folders[0].path)
    rules = repo / ".cursor" / "rules"
    rules.mkdir(parents=True)
    (rules / "estilo.mdc").write_text("---\nalwaysApply: true\n---\nSem ponto e vírgula.\n", encoding="utf-8")
    (rules / "api.mdc").write_text("---\nglobs: src/api/**\n---\nValide a entrada.\n", encoding="utf-8")
    running = _up(machine, found)
    try:
        status, agent, run = _create(running)
        assert status == 201
        options = sdk.clients[0].options
        assert "Sem ponto e vírgula." in options.system_prompt["append"]
        assert "Valide a entrada." not in options.system_prompt["append"]
        tools = {tool.name: tool for tool in options.mcp_servers["workspace"]["instance"]["tools"]}
        assert "read_rule" in tools
        reply = asyncio.run(tools["read_rule"].handler({"name": "api"}))["content"][0]["text"]
        assert reply == "Valide a entrada."
        assert _finish(running, agent, run) == "finished"
        # Com o interruptor desligado, nada vai ao prompt.
        running.listener.editor_settings.apply(
            {"action": "toggleCursorRules"}, folders=None, phone=None, tunnel=None, pick=lambda: None  # type: ignore[arg-type]
        )
        status, agent, run = _create(running)
        assert status == 201
        assert "append" not in sdk.clients[1].options.system_prompt
        assert _finish(running, agent, run) == "finished"
    finally:
        stop(running)


def test_log_da_porta_vai_ao_journal_sem_a_chave(tmp_path: Path, sdk) -> None:
    sdk.missing_binary = True
    machine, found, running = _claude_running(tmp_path, sdk)
    try:
        status, _agent, _run = _create(running)
        assert status == 502
        notes = running.listener.journal.entries()
        claude = [note for note in notes if note.part == "Claude"]
        assert claude and all(note.error for note in claude)
        assert "não foi encontrado" in claude[0].text
        assert all(CLAUDE_KEY not in note.text for note in notes)
    finally:
        stop(running)


def test_gasto_da_run_vai_ao_claude_spend(tmp_path: Path, sdk) -> None:
    sdk.plan([AssistantMessage([TextBlock("oi")]), done(total_cost_usd=0.25, usage={"input_tokens": 100, "output_tokens": 20})])
    machine, found, running = _claude_running(tmp_path, sdk)
    try:
        status, agent, run = _create(running)
        assert status == 201
        assert _finish(running, agent, run) == "finished"
        assert _until(lambda: claude_spend.month_of(machine, "pessoal") is not None)
        month = claude_spend.month_of(machine, "pessoal")
        assert month["costUsd"] == pytest.approx(0.25)
        assert month["input"] == 100 and month["output"] == 20
        raw = (machine / "claude-spend.json").read_text(encoding="utf-8")
        assert CLAUDE_KEY not in raw and "Pesquisa" not in raw
        assert (machine / "claude-spend.lock").exists()
    finally:
        stop(running)


def test_celular_lista_conversa_claude(tmp_path: Path, sdk) -> None:
    from test_run import _home

    machine = _machine(tmp_path)
    found = _space(machine, tmp_path, "claude")
    running = _up(machine, found)
    try:
        phone_gateway(running, machine / "phone-secret.json")
        status, agent, run = _create(running)
        assert status == 201
        assert _finish(running, agent, run) == "finished"
        home = running.home
        code, body = _home(home.host, home.port, "GET", "/conversas", home.phone.secret)
        assert code == 200
        listed = json.loads(body)["conversations"]
        assert [(item["agentId"], item["folder"], item["status"]) for item in listed] == [(agent, "Pesquisa", "finished")]
        assert CLAUDE_KEY not in body
    finally:
        stop(running)


# --- 5.4: best-of-n pelo provedor ---------------------------------------------------------------------


def _git(repo: Path) -> None:
    repo.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "init"], cwd=repo, check=True, capture_output=True)
    subprocess.run(["git", "config", "user.email", "a@b.c"], cwd=repo, check=True)
    subprocess.run(["git", "config", "user.name", "pessoa"], cwd=repo, check=True)
    (repo / "leia.txt").write_text("oi\n", encoding="utf-8")
    subprocess.run(["git", "add", "leia.txt"], cwd=repo, check=True)
    subprocess.run(["git", "commit", "-m", "inicio"], cwd=repo, check=True, capture_output=True)


class _Trees(Worktrees):
    def __init__(self, root: Path) -> None:
        super().__init__(root)
        self.models: list[str] = []

    def best_of_n(self, folder, models, hint=""):
        self.models = list(models)
        return super().best_of_n(folder, models, hint)


def _cursor_models(*ids: str) -> list[ModelOption]:
    return [ModelOption(item, item, (), {}) for item in ids]


def test_best_of_n_pelo_provedor(tmp_path: Path, sdk) -> None:
    machine = _machine(tmp_path)
    found = _space(machine, tmp_path, "claude")
    repo = Path(found.folders[0].path)
    repo.rmdir()
    _git(repo)
    fetched: list[str] = []

    def list_claude_models(secret: str) -> list[ModelOption]:
        fetched.append(secret)
        return _cursor_models("claude-opus-4-5", "claude-sonnet-4-5")

    cursor_listed: list[str] = []
    running = _up(machine, found, list_claude_models=list_claude_models, list_models=lambda secret: cursor_listed.append(secret) or _cursor_models("composer-2"))
    try:
        trees = _Trees(tmp_path / "casa")
        running.runs.worktrees = trees
        running.runs.editor_act({"action": "send", "text": "/best-of-n"})
        assert trees.models == ["claude-opus-4-5", "claude-sonnet-4-5"]
        assert len(trees.rows(str(repo))) == 2
        assert fetched == [CLAUDE_KEY]
        assert cursor_listed == []
        # A lista lida com sucesso fica guardada: o segundo pedido não vai de novo à API.
        running.runs.editor_act({"action": "send", "text": "/best-of-n"})
        assert fetched == [CLAUDE_KEY]
    finally:
        stop(running)


def test_best_of_n_claude_usa_a_lista_guardada(tmp_path: Path, sdk) -> None:
    machine = _machine(tmp_path)
    found = _space(machine, tmp_path, "claude")
    write_model_list(space_dir(machine, found.id) / "modelos.json", _cursor_models("claude-haiku-4-5"))
    running = _up(machine, found, list_claude_models=lambda _secret: pytest.fail("a lista guardada basta"))
    try:
        assert [item.id for item in running.runs.read_provider_models()] == ["claude-haiku-4-5"]
    finally:
        stop(running)


def test_best_of_n_claude_sem_lista_nao_cria_checkout(tmp_path: Path, sdk) -> None:
    machine = _machine(tmp_path)
    found = _space(machine, tmp_path, "claude")
    repo = Path(found.folders[0].path)
    repo.rmdir()
    _git(repo)
    running = _up(machine, found, list_claude_models=lambda _secret: None)
    try:
        trees = _Trees(tmp_path / "casa")
        running.runs.worktrees = trees
        running.runs.editor_act({"action": "send", "text": "/best-of-n"})
        assert trees.models == [] and trees.rows(str(repo)) == []
    finally:
        stop(running)


def test_best_of_n_cursor_segue_a_lista_do_cursor(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    import fake_sdk

    fake_sdk.install(monkeypatch)
    machine = _machine(tmp_path)
    found = _space(machine, tmp_path, "cursor")
    repo = Path(found.folders[0].path)
    repo.rmdir()
    _git(repo)
    running = _up(machine, found, list_models=lambda _secret: _cursor_models("composer-2", "gpt-5"), list_claude_models=lambda _s: pytest.fail("Cursor não lê a lista Claude"))
    try:
        running.listener.models_now()
        trees = _Trees(tmp_path / "casa")
        running.runs.worktrees = trees
        running.runs.editor_act({"action": "send", "text": "/best-of-n"})
        assert trees.models == ["composer-2", "gpt-5"]
    finally:
        stop(running)
