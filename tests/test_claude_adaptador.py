"""Tasks 3.5 a 3.9: opções da sessão, plano, modo e modelo, clientes vivos e gasto, com o `claude_agent_sdk` falso.

Sem rede, sem socket e sem o binário do Claude: só `tests/fake_claude.py` e `tmp_path`.
"""

from __future__ import annotations

import asyncio
import json
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
from fake_claude import (
    AssistantMessage,
    Ask,
    Hold,
    TextBlock,
    ToolResultBlock,
    ToolUseBlock,
    UserMessage,
    done,
)
from test_claude_run import KEY, _Setup

from workspace_agent.chat import thread_view
from workspace_agent.claude_run import (
    DUPLICATE_SERVER,
    MODE_FAILED,
    PLAN_DENIED,
    RESERVED_SERVER,
    SPEND_FAILED,
    ClaudePort,
    Spend,
    StreamState,
    claude_server_config,
    lines_from_claude,
    server_key,
    spend_of,
    spend_since,
)
from workspace_agent.editor_settings import EditorSettings
from workspace_agent.runs import BUILD_PROMPT


@pytest.fixture
def setup(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    made = _Setup(tmp_path, monkeypatch)
    yield made
    made.close()


def _write_servers(root: Path, servers: list[dict[str, object]]) -> EditorSettings:
    root.mkdir(parents=True, exist_ok=True)
    (root / "mcp.json").write_text(json.dumps({"servers": servers, "plugins": []}), encoding="utf-8")
    return EditorSettings(root, account="pessoal")


def _http(name: str, enabled: bool = True, account: str = "pessoal") -> dict[str, object]:
    return {"account": account, "name": name, "enabled": enabled, "url": f"https://{name}.example/mcp", "secret": "s3gredo-mcp"}


def _options(setup: _Setup, index: int = 0):
    return setup.sdk.clients[index].options


def _calls(setup: _Setup, index: int = 0) -> list[tuple[str, str]]:
    return setup.sdk.clients[index].calls


def _wait(check, timeout: float = 5.0) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if check():
            return
        time.sleep(0.01)
    raise AssertionError("a condição não veio a tempo")


def _plan_mode(setup: _Setup) -> None:
    """A aba em foco passa para Plan, como a pessoa faz no seletor do chat."""
    setup.runs.editor_document()
    setup.runs.editor_act({"action": "mode", "mode": "Plan"})


# --- 3.5: prompt, servidores do espaço, nome do servidor na linha ----------------------------------


def test_prompt_preset_claude_code(setup: _Setup) -> None:
    status, agent, run = setup.create()

    prompt = _options(setup).system_prompt
    assert status == 201
    assert prompt["type"] == "preset" and prompt["preset"] == "claude_code"
    # Sem texto do workspace, não há `append`.
    assert "append" not in prompt
    setup.finish(agent, run)


def test_texto_do_workspace_vai_no_append(setup: _Setup) -> None:
    setup.port.append_text = lambda: "## estilo\nSem ponto e vírgula."

    status, agent, run = setup.create()

    assert status == 201
    assert _options(setup).system_prompt == {"type": "preset", "preset": "claude_code", "append": "## estilo\nSem ponto e vírgula."}
    setup.finish(agent, run)


def test_servidores_ligados_na_run_claude(setup: _Setup, tmp_path: Path) -> None:
    settings = _write_servers(tmp_path / "espaco", [_http("github"), _http("postgres", enabled=False)])
    setup.port.servers_for = settings.servers_for_run

    status, agent, run = setup.create()

    options = _options(setup)
    assert status == 201
    assert set(options.mcp_servers) == {"workspace", "github"}
    assert options.mcp_servers["github"]["url"] == "https://github.example/mcp"
    assert options.allowed_tools == ["mcp__workspace__*", "mcp__github__*"]
    assert "AskUserQuestion" not in options.allowed_tools
    setup.finish(agent, run)


def test_servidor_workspace_le_skill(setup: _Setup) -> None:
    setup.port.skills_for = lambda: [{"name": "revisar", "summary": "Revisa o diff"}]
    setup.port.read_skill = lambda name: "# Revisar\nLeia o diff." if name == "revisar" else None
    _status, agent, run = setup.create()
    server = _options(setup).mcp_servers["workspace"]

    assert server["type"] == "sdk" and server["name"] == "workspace"
    (tool,) = server["instance"]["tools"]
    assert tool.name == "read_skill" and "revisar" in tool.description

    def read(args: dict[str, object]) -> str:
        return asyncio.run(tool.handler(args))["content"][0]["text"]

    assert read({"name": "revisar"}) == "# Revisar\nLeia o diff."
    assert "não está ligada" in read({"name": "outra"})
    assert "revisar: Revisa o diff" in read({})
    setup.finish(agent, run)


def test_servidor_de_outro_espaco_fora(setup: _Setup, tmp_path: Path) -> None:
    here = _write_servers(tmp_path / "espaco-a", [_http("github")])
    _write_servers(tmp_path / "espaco-b", [_http("jira")])
    setup.port.servers_for = here.servers_for_run

    _status, agent, run = setup.create()

    assert "jira" not in _options(setup).mcp_servers
    assert "mcp__jira__*" not in _options(setup).allowed_tools
    setup.finish(agent, run)


def test_servidor_com_cwd_usa_env_c(setup: _Setup, tmp_path: Path) -> None:
    lint = {"account": "pessoal", "name": "lint", "enabled": True, "command": "lint-mcp", "args": ["--fast", "a b"], "cwd": "/home/ana/loja-api"}
    settings = _write_servers(tmp_path / "espaco", [lint])
    setup.port.servers_for = settings.servers_for_run

    _status, agent, run = setup.create()

    config = _options(setup).mcp_servers["lint"]
    # O comando é uma lista: nenhum texto passa por shell, e o SDK não tem `cwd` no servidor de comando.
    assert config["command"] == "env"
    assert config["args"][:3] == ["-C", "/home/ana/loja-api", "lint-mcp"] and config["args"][3:] == ["--fast", "a b"]
    assert "cwd" not in config
    assert "shell" not in config
    setup.finish(agent, run)


def test_servidor_de_comando_sem_cwd_fica_como_esta() -> None:
    config = {"command": "uvx", "args": ["x"], "env": {"A": "1"}}

    assert claude_server_config(config) == config
    assert claude_server_config({"type": "http", "url": "https://a.example", "headers": {}}) == {
        "type": "http",
        "url": "https://a.example",
        "headers": {},
    }


def test_linha_mostra_nome_do_servidor(setup: _Setup, tmp_path: Path) -> None:
    settings = _write_servers(tmp_path / "espaco", [_http("meu.servidor")])
    setup.port.servers_for = settings.servers_for_run
    setup.sdk.plan(
        [
            AssistantMessage([ToolUseBlock("m1", "mcp__meu_servidor__buscar", {"query": "pagamentos"})]),
            UserMessage([ToolResultBlock("m1", "ok")]),
            done(),
        ]
    )

    _status, agent, run = setup.create()
    assert setup.finish(agent, run) == "finished"

    assert _options(setup).allowed_tools[-1] == "mcp__meu_servidor__*"
    assert "meu.servidor" in _options(setup).mcp_servers
    tool = next(line for line in setup.runs.board.thread(agent) if line.kind == "tool")
    assert (tool.name, tool.text, tool.extra["server"], tool.state) == ("buscar", "pagamentos", "meu.servidor", "completed")


def test_linha_do_servidor_sem_mapa_usa_o_nome_do_sdk() -> None:
    state = StreamState(servers={"meu_servidor": "meu.servidor", "meu": "meu"})
    block = ToolUseBlock("c", "mcp__meu_servidor__buscar__fundo", {"query": "x"})

    (line,) = lines_from_claude(AssistantMessage([block]), state)

    assert (line.name, line.extra["server"]) == ("buscar__fundo", "meu.servidor")
    (other,) = lines_from_claude(AssistantMessage([ToolUseBlock("d", "mcp__outro__ler", {})]), StreamState())
    assert (other.name, other.extra["server"]) == ("ler", "outro")
    assert server_key("meu.servidor x") == "meu_servidor_x"


def test_linha_de_skill_do_servidor_workspace() -> None:
    state = StreamState(servers={"workspace": "workspace"})

    (line,) = lines_from_claude(AssistantMessage([ToolUseBlock("s", "mcp__workspace__read_skill", {"name": "revisar"})]), state)

    assert (line.kind, line.name, line.text) == ("tool", "skill", "revisar")
    assert "server" not in line.extra


def test_servidor_chamado_workspace_nao_entra(setup: _Setup, tmp_path: Path) -> None:
    settings = _write_servers(tmp_path / "espaco", [_http("workspace"), _http("github")])
    setup.port.servers_for = settings.servers_for_run

    _status, agent, run = setup.create()

    options = _options(setup)
    assert options.mcp_servers["workspace"]["type"] == "sdk"
    assert "github" in options.mcp_servers
    assert options.allowed_tools.count("mcp__workspace__*") == 1
    assert RESERVED_SERVER in [note.text for note in setup.journal.entries()]
    setup.finish(agent, run)


def test_dois_servidores_com_o_mesmo_nome_do_sdk(setup: _Setup, tmp_path: Path) -> None:
    settings = _write_servers(tmp_path / "espaco", [_http("a.b"), _http("a b")])
    setup.port.servers_for = settings.servers_for_run

    _status, agent, run = setup.create()

    assert [name for name in _options(setup).mcp_servers if name != "workspace"] == ["a.b"]
    assert DUPLICATE_SERVER in [note.text for note in setup.journal.entries()]
    setup.finish(agent, run)


def test_segredo_do_servidor_fora_do_log_e_do_fio(setup: _Setup, tmp_path: Path) -> None:
    settings = _write_servers(tmp_path / "espaco", [_http("github")])
    setup.port.servers_for = settings.servers_for_run
    _status, agent, run = setup.create()
    setup.finish(agent, run)

    assert "s3gredo-mcp" not in " ".join(note.text for note in setup.journal.entries())
    assert "s3gredo-mcp" not in setup.thread(agent)


# --- 3.6: plano espera Construir -------------------------------------------------------------------

PLAN = "# Migrar a API\n1. Criar a rota\n2. Testar"


def _plan_turn(ask: Ask) -> list[object]:
    return [
        AssistantMessage([ToolUseBlock("p1", "ExitPlanMode", {"plan": PLAN})]),
        ask,
        UserMessage([ToolResultBlock("p1", PLAN_DENIED, is_error=True)]),
        AssistantMessage([TextBlock("Aguardo o Construir.")]),
        done(),
    ]


def test_plano_nega_exit_plan_mode(setup: _Setup) -> None:
    ask = Ask("ExitPlanMode", {"plan": PLAN})
    setup.sdk.plan(_plan_turn(ask))
    _plan_mode(setup)
    before = sorted(path.name for path in setup.api.iterdir())

    _status, agent, run = setup.create("planeje")

    assert _options(setup).permission_mode == "plan"
    assert setup.finish(agent, run) == "finished"
    assert type(ask.result).__name__ == "PermissionResultDeny"
    assert ask.result.message == PLAN_DENIED and ask.result.interrupt is False
    assert ("interrupt", "") not in _calls(setup)
    plan = next(line for line in setup.runs.board.thread(agent) if line.kind == "plan")
    # A negação é nossa: o cartão não vira erro, e o texto do plano está nele.
    assert plan.state == "completed" and plan.text == PLAN
    html = thread_view(setup.runs.board.thread(agent), False)["html"]
    assert "data-build" in html and "Criar a rota" in html
    assert sorted(path.name for path in setup.api.iterdir()) == before


def test_exit_plan_mode_fora_do_plan_passa(setup: _Setup) -> None:
    ask = Ask("ExitPlanMode", {"plan": PLAN})
    setup.sdk.plan([ask, done()])

    _status, agent, run = setup.create()
    setup.finish(agent, run)

    assert type(ask.result).__name__ == "PermissionResultAllow"


def test_construir_muda_para_accept_edits(setup: _Setup) -> None:
    setup.sdk.plan(_plan_turn(Ask("ExitPlanMode", {"plan": PLAN})), [AssistantMessage([TextBlock("construído")]), done()])
    _plan_mode(setup)
    _status, agent, run = setup.create("planeje")
    assert setup.finish(agent, run) == "finished"

    setup.runs.editor_act({"action": "build"})

    calls = _calls(setup)
    assert [call for call in calls if call[0] in {"set_permission_mode", "query"}] == [
        ("query", "planeje"),
        ("set_permission_mode", "acceptEdits"),
        ("query", BUILD_PROMPT),
    ]
    assert len(setup.sdk.clients) == 1
    again = next(line for line in setup.runs.board.thread(agent) if line.kind == "plan")
    assert again.state == "built"


def test_plano_depois_de_construir_nao_nega(setup: _Setup) -> None:
    second = Ask("ExitPlanMode", {"plan": PLAN})
    setup.sdk.plan(_plan_turn(Ask("ExitPlanMode", {"plan": PLAN})), [second, done()])
    _plan_mode(setup)
    _status, agent, run = setup.create("planeje")
    setup.finish(agent, run)
    setup.runs.editor_act({"action": "build"})
    _wait(lambda: second.result is not None)

    # Já em `acceptEdits`, o `can_use_tool` deixa passar.
    assert type(second.result).__name__ == "PermissionResultAllow"


# --- 3.7: modo e modelo seguem a conversa ----------------------------------------------------------


def test_troca_para_plan_antes_do_envio(setup: _Setup) -> None:
    _status, agent, run = setup.create("um")
    assert setup.finish(agent, run) == "finished"
    assert _options(setup).permission_mode == "acceptEdits"

    _plan_mode(setup)
    outcome = setup.runs.send(agent, "dois")

    assert outcome.status == 201
    sent = [call for call in _calls(setup) if call[0] in {"set_permission_mode", "query"}]
    assert sent == [("query", "um"), ("set_permission_mode", "plan"), ("query", "dois")]
    setup.finish(agent, json.loads(outcome.body)["runId"])


def test_sem_mudanca_nao_chama_set(setup: _Setup) -> None:
    _status, agent, run = setup.create("um")
    setup.finish(agent, run)
    second = json.loads(setup.runs.send(agent, "dois").body)["runId"]
    setup.finish(agent, second)
    third = json.loads(setup.runs.send(agent, "três").body)["runId"]
    setup.finish(agent, third)

    assert [call[0] for call in _calls(setup) if call[0].startswith("set_")] == []


def test_troca_de_modelo_antes_do_envio(setup: _Setup) -> None:
    _status, agent, run = setup.create("um")
    setup.finish(agent, run)
    assert not hasattr(_options(setup), "model") or _options(setup).model is None

    setup.runs.read_model = lambda: "claude-sonnet-x"
    second = json.loads(setup.runs.send(agent, "dois").body)["runId"]
    setup.finish(agent, second)
    # O mesmo modelo no envio seguinte: nenhuma chamada nova.
    third = json.loads(setup.runs.send(agent, "três").body)["runId"]
    setup.finish(agent, third)
    # Voltar para Padrão é `set_model(None)`.
    setup.runs.read_model = lambda: "auto"
    fourth = json.loads(setup.runs.send(agent, "quatro").body)["runId"]
    setup.finish(agent, fourth)

    seen = [call for call in _calls(setup) if call[0] in {"set_model", "query"}]
    assert seen == [
        ("query", "um"),
        ("set_model", "claude-sonnet-x"),
        ("query", "dois"),
        ("query", "três"),
        ("set_model", "None"),
        ("query", "quatro"),
    ]


def test_modelo_da_abertura_nao_chama_set_model(setup: _Setup) -> None:
    setup.runs.read_model = lambda: "claude-sonnet-x"
    _status, agent, run = setup.create("um")
    setup.finish(agent, run)

    second = json.loads(setup.runs.send(agent, "dois").body)["runId"]
    setup.finish(agent, second)

    assert _options(setup).model == "claude-sonnet-x"
    assert not [call for call in _calls(setup) if call[0] == "set_model"]


def test_falha_ao_aplicar_o_modo_vira_502_sem_enviar(setup: _Setup) -> None:
    _status, agent, run = setup.create("um")
    setup.finish(agent, run)
    setup.sdk.clients[0].set_error = RuntimeError("SEGREDO-DO-SDK")
    _plan_mode(setup)

    outcome = setup.runs.send(agent, "dois")

    assert outcome.status == 502
    assert [call for call in _calls(setup) if call[0] == "query"] == [("query", "um")]
    logged = " ".join(note.text for note in setup.journal.entries())
    assert MODE_FAILED in logged and "SEGREDO-DO-SDK" not in logged


# --- 3.8: clientes vivos ---------------------------------------------------------------------------


def _live(setup: _Setup, index: int) -> bool:
    return setup.sdk.clients[index].connected


def test_cliente_fora_de_foco_desconecta(setup: _Setup) -> None:
    _status, first, run_a = setup.create("a")
    setup.finish(first, run_a)
    assert setup.port.live(first)

    _status, second, run_b = setup.create("b")
    setup.finish(second, run_b)

    # Foco em B: o cliente de A, parado, foi desconectado.
    assert not _live(setup, 0) and _live(setup, 1)
    assert not setup.port.live(first) and setup.port.live(second)
    assert ("disconnect", "") in _calls(setup, 0)

    # Volta a A: a aba muda o foco, B solta o cliente, e a mensagem em A usa `resume`.
    setup.runs.editor_act({"action": "select", "id": first})
    assert not setup.port.live(second)
    outcome = setup.runs.send(first, "de novo")

    assert outcome.status == 201
    resumed = setup.sdk.clients[2]
    assert resumed.options.resume == first.removeprefix("claude-")
    assert [call for call in resumed.calls if call[0] == "query"] == [("query", "de novo")]
    assert setup.port.live(first)
    setup.finish(first, json.loads(outcome.body)["runId"])


def test_run_paralela_fora_de_foco_viva(setup: _Setup) -> None:
    hold = Hold()
    setup.sdk.plan([hold, AssistantMessage([TextBlock("a termina")]), done()])
    _status, first, run_a = setup.create("a")

    _status, second, run_b = setup.create("b")
    setup.finish(second, run_b)

    # A segue em curso fora de foco: o cliente continua conectado.
    assert _live(setup, 0) and setup.port.live(first)
    hold.release()
    assert setup.finish(first, run_a) == "finished"
    # Terminou fora de foco: o cliente é solto, e a próxima mensagem usa `resume`.
    _wait(lambda: not _live(setup, 0))
    assert not setup.port.live(first)
    assert setup.port.live(second)


def test_fechar_a_aba_solta_o_cliente_parado(setup: _Setup) -> None:
    _status, agent, run = setup.create("a")
    setup.finish(agent, run)
    assert _live(setup, 0)

    setup.runs.editor_act({"action": "close", "id": agent})

    assert not _live(setup, 0) and not setup.port.live(agent)


def test_foco_chega_a_porta_e_porta_sem_foco_segue(setup: _Setup) -> None:
    seen: list[str] = []
    original = setup.port.focus
    setup.port.focus = lambda agent_id: (seen.append(agent_id), original(agent_id))[1]
    _status, agent, run = setup.create("a")
    setup.finish(agent, run)
    setup.runs.editor_act({"action": "new"})

    assert seen[0] == agent and seen[-1].startswith("draft-")
    # O cliente da conversa que perdeu o foco para o rascunho foi solto.
    assert not setup.port.live(agent)


def test_runs_com_porta_sem_focus_nem_model(tmp_path: Path) -> None:
    """A porta do Cursor não declara `focus` nem `model` em `send`: `Runs` não os inventa."""
    from conftest import space_scope
    from workspace_agent.domain import Folder, KeyGate, KeyRecord
    from workspace_agent.runs import Opened, Runs

    class Port:
        def __init__(self) -> None:
            self.sent: list[tuple[str, str, str]] = []

        def open(self, request: object) -> Opened:
            return Opened("agent-1", "run-1")

        def send(self, agent_id: str, prompt: str, mode: str = "") -> str:
            self.sent.append((agent_id, prompt, mode))
            return "run-2"

        def live(self, _agent_id: str) -> bool:
            return True

        def pull(self, _agent_id: str, _run_id: str) -> list[object]:
            return []

    folder = tmp_path / "repo"
    folder.mkdir()
    port = Port()
    runs = Runs(space_scope(Folder("repo", str(folder)), account="ana"), KeyGate(KeyRecord("Ana", None)), lambda: "chave", lambda _p: True, port)
    created = json.loads(runs.create("repo", "oi").body)
    runs.board.get("agent-1", "run-1").status = "finished"  # type: ignore[union-attr]

    assert runs.send(created["agentId"], "mais").status == 201
    assert port.sent == [("agent-1", "mais", "agent")]
    runs.editor_act({"action": "new"})


def test_varias_runs_com_direcionar_parar_e_trocar_de_foco(setup: _Setup) -> None:
    """Concorrência: três runs ao mesmo tempo, um direcionamento, um Parar e trocas de foco vindas de outras threads."""
    holds = [Hold(), Hold(), Hold()]
    for hold in holds:
        setup.sdk.plan([hold, AssistantMessage([TextBlock("fim")]), done()], [AssistantMessage([TextBlock("segunda")]), done()])
    made = [setup.create(f"run {index}") for index in range(3)]
    assert all(status == 201 for status, _agent, _run in made)
    agents = [agent for _status, agent, _run in made]
    runs = [run for _status, _agent, run in made]
    assert all(_live(setup, index) for index in range(3))

    def steer() -> int:
        return setup.runs.send(agents[0], "mude o rumo", "steer").status

    def stop() -> int:
        return setup.runs.cancel(agents[1], runs[1]).status

    def move_focus() -> None:
        for agent in (agents[2], agents[0], agents[1], agents[2]):
            setup.runs.editor_act({"action": "select", "id": agent})

    with ThreadPoolExecutor(max_workers=3) as pool:
        futures = [pool.submit(steer), pool.submit(stop), pool.submit(move_focus)]
        results = [future.result(timeout=20) for future in futures]
    assert results[0] == 200 and results[1] == 200

    holds[0].release()
    holds[2].release()
    assert setup.finish(agents[0], runs[0], timeout=15) == "finished"
    assert setup.finish(agents[2], runs[2], timeout=15) == "finished"
    item = setup.runs.board.get(agents[1], runs[1])
    assert item is not None and item.status == "cancelled"
    # Só o cliente da conversa em foco (a terceira) segue conectado quando todas pararam.
    _wait(lambda: [_live(setup, index) for index in range(3)] == [False, False, True])
    assert [setup.port.live(agent) for agent in agents] == [False, False, True]


# --- 3.9: custo do fim da resposta -----------------------------------------------------------------


class _Spent:
    def __init__(self, setup: _Setup) -> None:
        self.calls: list[tuple[str, str, Spend]] = []
        setup.port.on_spend = lambda account, session, spend: self.calls.append((account, session, spend))


def test_result_entrega_gasto(setup: _Setup) -> None:
    spent = _Spent(setup)
    setup.sdk.plan(
        [
            AssistantMessage([TextBlock("pronto")]),
            done(
                total_cost_usd=0.10,
                usage={"input_tokens": 1000, "output_tokens": 50, "cache_read_input_tokens": 700, "cache_creation_input_tokens": 30},
            ),
        ]
    )

    _status, agent, run = setup.create()
    assert setup.finish(agent, run) == "finished"

    assert spent.calls == [("pessoal", agent, Spend(0.10, 1000, 50, 700, 30))]
    # Custo e uso ficam fora do fio e fora do celular.
    thread = setup.thread(agent)
    assert "0.1" not in thread and "1000" not in thread
    assert all("cost" not in repr(line.extra) and "usage" not in repr(line.extra) for line in setup.runs.board.thread(agent))


def test_result_acumulado_soma_diferenca(setup: _Setup) -> None:
    spent = _Spent(setup)
    setup.sdk.plan(
        [done(total_cost_usd=0.10, usage={"input_tokens": 1000, "output_tokens": 10})],
        [done(total_cost_usd=0.25, usage={"input_tokens": 1800, "output_tokens": 40})],
    )
    _status, agent, run = setup.create("um")
    setup.finish(agent, run)
    second = json.loads(setup.runs.send(agent, "dois").body)["runId"]
    setup.finish(agent, second)

    assert [call[2] for call in spent.calls] == [Spend(0.10, 1000, 10), Spend(0.15, 800, 30)]


def test_valor_menor_que_o_anterior_entra_inteiro() -> None:
    last = Spend(0.25, 1800, 40)

    assert spend_since(last, Spend(0.05, 300, 5)) == Spend(0.05, 300, 5)
    assert spend_since(None, Spend(0.05, 300, 5)) == Spend(0.05, 300, 5)
    assert spend_since(Spend(0.10, 1000, 10), Spend(0.10, 1000, 10)) == Spend(0.0, 0, 0)


def test_sessao_retomada_conta_a_partir_do_zero(setup: _Setup) -> None:
    spent = _Spent(setup)
    for cost in (0.30, 0.05, 0.40):
        setup.sdk.plan([done(total_cost_usd=cost)])
    _status, first, run_a = setup.create("a")
    setup.finish(first, run_a)
    _status, second, run_b = setup.create("b")
    setup.finish(second, run_b)
    # A foi solta ao passar para B: a retomada é um cliente novo, que não traz o total antigo.
    resumed = json.loads(setup.runs.send(first, "de novo").body)["runId"]
    setup.finish(first, resumed)

    assert [call[2].cost_usd for call in spent.calls] == [0.30, 0.05, 0.40]


def test_parar_sem_result_nao_soma(setup: _Setup) -> None:
    spent = _Spent(setup)
    setup.sdk.plan([Hold(), done()])
    _status, agent, run = setup.create()

    assert setup.runs.cancel(agent, run).status == 200
    _wait(lambda: setup.runs.board.get(agent, run).status == "cancelled")  # type: ignore[union-attr]

    assert spent.calls == []
    item = setup.runs.board.get(agent, run)
    assert item is not None and item.status == "cancelled"


def test_result_sem_custo_nem_uso_nao_chama(setup: _Setup) -> None:
    spent = _Spent(setup)
    setup.sdk.plan([done(total_cost_usd=None, usage=None)])

    _status, agent, run = setup.create()
    setup.finish(agent, run)

    assert spent.calls == []
    assert spend_of(done(total_cost_usd=None, usage=None)) is None
    assert spend_of(done(total_cost_usd=None, usage={"input_tokens": 5})) == Spend(0.0, 5)


def test_falha_do_gasto_nao_derruba_a_run(setup: _Setup) -> None:
    def broken(_account: str, _session: str, _spend: Spend) -> None:
        raise OSError("SEGREDO-DO-DISCO")

    setup.port.on_spend = broken
    _status, agent, run = setup.create()

    assert setup.finish(agent, run) == "finished"
    logged = " ".join(note.text for note in setup.journal.entries())
    assert SPEND_FAILED in logged and "SEGREDO-DO-DISCO" not in logged


def test_chave_nunca_vai_ao_gasto(setup: _Setup) -> None:
    spent = _Spent(setup)
    _status, agent, run = setup.create()
    setup.finish(agent, run)

    assert KEY not in repr(spent.calls)
