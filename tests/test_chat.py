import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from workspace_agent.agent.chat import (
    ACCOUNT_URL,
    NOTICE_EMPTY,
    NOTICE_LIMIT,
    SPENDING_URL,
    chip_label,
    model_rows,
    render_markdown,
    thread_view,
)
from workspace_agent.accounts.keys import read_platform_key
from workspace_agent.agent.models import ModelOption, ModelParam, ModelValue
from workspace_agent.agent.run_types import RunRequest
from workspace_agent.agent.runs import Runs
from workspace_agent.agent.sdk_run import SdkPort, lines_from_message
from workspace_agent.core.copy_store import persist_copy, put_account, sign_out, write_conversations
from workspace_agent.core.domain import AgentGone, Folder, KeyGate, KeyRecord, LocalRun, RunLine
from workspace_agent.space.editor_settings import EditorSettings
from conftest import saved_records, saved_text, space_scope
from test_espacos import _apply
from test_run import _Port, _home, _token, _up

ROOT = Path(__file__).resolve().parents[1]
CHAT_HTML = (ROOT / "editor-extension" / "chat.html").read_text(encoding="utf-8")
EXTENSION = (ROOT / "editor-extension" / "extension.js").read_text(encoding="utf-8")
HTTP = (ROOT / "src" / "workspace_agent" / "space" / "http.py").read_text(encoding="utf-8")
SHELL = json.loads((ROOT / "editor-extension" / "shell.json").read_text(encoding="utf-8"))
DESIGN = (ROOT / "docs" / "design" / "editor.html").read_text(encoding="utf-8")

SAMPLE = """O **health check** fica em `src/health.ts:1`.
- A rota é nova.
- O teste cobre a resposta.

| Rota | Resposta |
| --- | --- |
| `/health` | ok |

```typescript
export function health() {
  return { ok: true }
}
```
"""


class _Composer:
    def __init__(self) -> None:
        self.id = "composer-2.5"
        self.display_name = "Composer 2.5"
        self.parameters = ()
        self.defaults: dict[str, str] = {}


class _Value:
    def __init__(self, value: str, display_name: str) -> None:
        self.value = value
        self.display_name = display_name


class _Param:
    def __init__(self) -> None:
        self.id = "effort"
        self.display_name = "Esforço"
        self.values = (
            _Value("low", "Low"),
            _Value("medium", "Medium"),
            _Value("high", "High"),
        )


class _Named:
    def __init__(self) -> None:
        self.id = "grok-4.7"
        self.display_name = "Grok 4.7"
        self.parameters = (_Param(),)
        self.defaults = {"effort": "medium"}


class _ResumePort(_Port):
    def __init__(self) -> None:
        super().__init__()
        self.resumed: list[RunRequest] = []
        self.missing: set[str] = set()
        self.alive = False

    def live(self, agent_id: str) -> bool:
        return self.alive and agent_id not in self.missing

    def resume(self, request: RunRequest) -> str:
        if request.agent_id in self.missing:
            raise AgentGone()
        self.resumed.append(request)
        self._count += 1
        return f"run-{self._count}"


def _local(running, method: str, path: str, payload: dict[str, object] | None = None) -> tuple[int, str]:
    return _home(running.listener.host, running.listener.port, method, path, None, payload)


def _runs(account: str = "pessoal", *folders: Folder) -> tuple[Runs, _Port]:
    port = _Port()
    runs = Runs(
        space_scope(*(folders or (Folder("repo", "/tmp/repo"),)), account=account),
        KeyGate(KeyRecord("Ana", None)),
        lambda: "chave-de-teste-abcdef",
        lambda _path: True,
        port,
        lambda: "auto",
    )
    return runs, port


def _hold(runs: Runs, agent_id: str, folder: str, account: str, text: str, status: str = "finished") -> LocalRun:
    item = LocalRun(agent_id, "run-1", status, folder, account)
    item.title = text[:48]
    item.lines.append(RunLine("user", text=text))
    runs.board.hold(item)
    if item.tab_open:
        runs.tabs.focus[(folder, account)] = agent_id
    return item


def test_plus_stays_before_history() -> None:
    assert CHAT_HTML.find('class="chat-plus"') < CHAT_HTML.find('aria-label="Histórico"')
    assert "Nenhum chat aberto nesta pasta e nesta conta." in CHAT_HTML


def test_slash_menu_is_in_the_composer() -> None:
    assert 'id="menu-slash"' in CHAT_HTML
    assert "atualizaMenuSlash" in CHAT_HTML
    assert "filtroSlash" in CHAT_HTML
    assert "slashNoPedido" in CHAT_HTML
    assert "slashCache" in CHAT_HTML
    assert "marcaItemSlash" in CHAT_HTML
    assert 'scrollIntoView({ block: "nearest" })' in CHAT_HTML
    assert "slash-cmd" in CHAT_HTML
    assert "marcaSlashNoTexto" in CHAT_HTML
    assert "background: var(--button)" in CHAT_HTML


def test_user_slash_commands_are_marked_as_cursor_chip() -> None:
    view = thread_view(
        [RunLine("user", text="roda /Rastro/opsx-fluxo em https://example.com/x")],
        "finished",
    )
    html = str(view["html"])
    assert 'class="slash-cmd"' in html
    assert ">/Rastro/opsx-fluxo<" in html
    assert 'class="composer-link"' in html
    assert ">https://example.com/x<" in html
    assert "--slash-fg" in CHAT_HTML
    assert "--slash-bg" in CHAT_HTML
    assert "border-radius: 6px" in CHAT_HTML
    assert "padding: 1px 4px" in CHAT_HTML
    assert "#8fbfff" in CHAT_HTML
    assert "#085ab2" in CHAT_HTML
    assert ".md a:hover" in CHAT_HTML
    assert "text-decoration: none" in CHAT_HTML
    assert ".pedido .slash-cmd" in CHAT_HTML


def test_only_known_slash_commands_are_marked() -> None:
    view = thread_view(
        [RunLine("user", text="em /home/x/projeto roda /corrigir-bug.")],
        "finished",
        commands=frozenset({"/corrigir-bug"}),
    )
    html = str(view["html"])
    assert '<span class="slash-cmd">/corrigir-bug</span>.' in html
    assert html.count('class="slash-cmd"') == 1


def test_composer_contenteditable_paints_slash_and_links() -> None:
    assert 'contenteditable="true"' in CHAT_HTML
    assert 'id="pedido"' in CHAT_HTML
    assert "marcaPedidoHtml" in CHAT_HTML
    assert "textoPedido" in CHAT_HTML
    assert "pintaPedido" in CHAT_HTML
    assert "composer-link" in CHAT_HTML
    assert "ajustaAlturaPedido" in CHAT_HTML
    assert "scrollHeight" in CHAT_HTML
    assert "min(40vh, 280px)" in CHAT_HTML
    assert "tetoAlturaPedido" in CHAT_HTML
    assert "<textarea" not in CHAT_HTML


def test_composer_has_its_own_undo_stack() -> None:
    """Repintar o compositor inutiliza o desfazer nativo: atalho e `execCommand` vão para a pilha própria."""
    keydown = CHAT_HTML[CHAT_HTML.index('pedido.addEventListener("keydown"') :]
    undo = keydown[: keydown.index("const menuAberto")]
    assert 'tecla === "z"' in undo and "event.ctrlKey || event.metaKey" in undo
    assert "event.preventDefault()" in undo and "event.stopPropagation()" in undo
    assert "andaDesfazer(" in undo
    before = CHAT_HTML[
        CHAT_HTML.index('pedido.addEventListener("beforeinput"') : CHAT_HTML.index('pedido.addEventListener("compositionstart"')
    ]
    assert '"historyUndo"' in before and '"historyRedo"' in before and "event.preventDefault()" in before
    # O `execCommand` do editor não passa pelo `beforeinput`.
    assert "document.execCommand = function" in CHAT_HTML


def test_editor_document_lists_slash_commands_and_skills(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "workspace_agent.agent.commands.user_commands_dir",
        lambda: tmp_path / "sem-comandos-da-maquina",
    )
    repo = tmp_path / "repo"
    commands = repo / ".cursor" / "commands" / "ops"
    commands.mkdir(parents=True)
    (commands / "fluxo.md").write_text(
        "---\ndescription: Fluxo nested\n---\nCorpo do fluxo.\n",
        encoding="utf-8",
    )
    skill = tmp_path / "pessoal" / "minha" / "SKILL.md"
    skill.parent.mkdir(parents=True)
    skill.write_text("# Minha\n\nResumo da skill.\n", encoding="utf-8")

    runs, port = _runs("pessoal", Folder("repo", str(repo)))
    runs.is_dir = lambda path: Path(path).is_dir()
    runs.skills_for = lambda: [{"name": "minha", "summary": "Resumo da skill.", "path": str(skill)}]
    runs.read_skill = lambda name: skill.read_text(encoding="utf-8") if name == "minha" else None
    _hold(runs, "agent-1", "repo", "pessoal", "um fio")

    document = runs.editor_document()
    slash = {item["name"]: item for item in document["slash"]}
    assert slash["/worktree"]["kind"] == "builtin"
    assert slash["/ops/fluxo"]["kind"] == "command"
    assert slash["/ops/fluxo"]["description"] == "repo · Fluxo nested"
    assert slash["/minha"]["kind"] == "skill"
    assert slash["/minha"]["description"] == "Resumo da skill."

    assert runs.conversations.for_agent("/ops/fluxo") == "Corpo do fluxo."
    assert runs.conversations.for_agent("/minha").startswith("# Minha")
    outcome = runs.create("repo", "/minha")
    assert outcome.status == 201
    assert port.opened[0].prompt.startswith("# Minha")
    created = next(item for item in runs.board.listed() if any(line.text == "/minha" for line in item.lines))
    assert created.lines[0].kind == "user"
    assert created.lines[0].text == "/minha"


def test_mode_menu_changes_the_button() -> None:
    assert 'data-mode="Agente"' in CHAT_HTML
    assert 'data-mode="Plan"' in CHAT_HTML
    assert 'data-mode="Debug"' in CHAT_HTML
    assert 'data-mode="Ask"' in CHAT_HTML
    runs, _port = _runs()
    _hold(runs, "agent-1", "repo", "pessoal", "um fio")
    document = runs.editor_act({"action": "mode", "mode": "Plan"})
    assert [item["name"] for item in document["modes"]] == ["Agente", "Plan", "Debug", "Ask"]
    assert document["mode"] == "Plan"


def test_steer_marks_the_thread_and_keeps_the_agent(tmp_path: Path) -> None:
    port = _Port()
    running = _up(tmp_path, port, key=_token("lida-"))
    try:
        assert running.home is not None
        secret = running.home.phone.secret or ""
        host, home_port = running.home.host, running.home.port
        _home(host, home_port, "POST", "/runs", secret, {"folder": "repo", "prompt": "um prompt"})
        status, body = _home(
            host,
            home_port,
            "POST",
            "/runs/agent-local",
            secret,
            {"prompt": "outro prompt"},
        )
        _status, thread = _home(host, home_port, "GET", "/runs/agent-local/run-1", secret)
    finally:
        stop_quietly(running)
    assert status == 200
    assert status != 409
    assert json.loads(body)["agentId"] == "agent-local"
    assert len(port.opened) == 1
    assert any(json.loads(line).get("mark") == "Direcionamento" for line in thread.splitlines())
    assert secret not in thread


def test_refused_steer_does_not_open_another_agent(tmp_path: Path) -> None:
    port = _Port()
    port.accept_steer = False
    running = _up(tmp_path, port, key=_token("lida-"))
    try:
        assert running.home is not None
        secret = running.home.phone.secret or ""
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
        stop_quietly(running)
    assert status == 422
    assert body == "A mensagem não entrou."
    assert len(port.opened) == 1
    assert port.sent == []


def test_live_text_shows_before_the_run_ends(tmp_path: Path) -> None:
    port = _Port()
    port.events = [RunLine("assistant", text="ao-vivo")]
    running = _up(tmp_path, port, key=_token("lida-"))
    try:
        assert running.home is not None
        secret = running.home.phone.secret or ""
        _home(
            running.home.host,
            running.home.port,
            "POST",
            "/runs",
            secret,
            {"folder": "repo", "prompt": "um prompt"},
        )
        status, body = _home(running.home.host, running.home.port, "GET", "/runs/agent-local/run-1", secret)
    finally:
        stop_quietly(running)
    assert status == 200
    assert "ao-vivo" in body
    assert '"state": "running"' in body or '"status": "running"' in body


def test_working_header_and_stop() -> None:
    runs, port = _runs()
    item = _hold(runs, "agent-1", "repo", "pessoal", "um fio", status="running")
    item.run_id = "run-1"
    item.lines.append(RunLine("tool", text="src/health.ts", name="read", state="running"))
    item.lines.append(RunLine("assistant", text="parcial"))
    runs.board.hold(item)
    view = thread_view(item.lines, "running")
    assert view["header"] == "Trabalhando"
    assert any(step["current"] and "Lendo src/health.ts" in str(step["text"]) for step in view["steps"])
    assert "parcial" in str(view["html"])
    document = runs.editor_act({"action": "stop"})
    assert document["working"] is False
    assert document["sendLabel"] == "Enviar"
    assert port.cancelled == [("agent-1", "run-1")]


def test_composer_keeps_send_and_has_stop_button() -> None:
    assert 'id="chat-parar"' in CHAT_HTML
    assert 'id="chat-enviar"' in CHAT_HTML
    assert CHAT_HTML.find('id="chat-parar"') < CHAT_HTML.find('id="chat-enviar"')
    assert "parar.hidden = !agenteTrabalhando" in CHAT_HTML
    assert 'enviar.setAttribute("aria-label", "Parar")' not in CHAT_HTML
    for gone in ('id="chat-envio-mais"', 'id="menu-envio"', "data-delivery="):
        assert gone not in CHAT_HTML and gone not in DESIGN
    # Com pergunta aberta a run espera a resposta: o envio entra nela em vez de ir para a fila.
    assert _tem('delivery || (agenteTrabalhando && !perguntaAberta ? "queue" : "steer")', CHAT_HTML)
    assert _tem('if (event.altKey && agenteTrabalhando) { enviaPedido("steer");', CHAT_HTML)
    clicks = CHAT_HTML[CHAT_HTML.index('fio.addEventListener("click"') :]
    assert _tem('closest("[data-parar]")) { post({ action: "stop" })', clicks)
    for page in (CHAT_HTML, DESIGN):
        assert "data-parar" in page and "data-send-now" in page
    assert "Enviar já" in DESIGN


def test_editor_send_while_running_steers_the_run() -> None:
    runs, port = _runs()
    item = _hold(runs, "agent-1", "repo", "pessoal", "primeiro", status="running")
    item.run_id = "run-1"
    runs.board.hold(item)
    document = runs.editor_act({"action": "send", "text": "direciona agora"})
    assert port.steered == [("agent-1", "run-1", "direciona agora")]
    assert len(port.opened) == 0
    assert document["working"] is True
    assert document["refused"] == ""
    assert any(
        line.kind == "user" and line.text == "direciona agora" and line.state == "steer"
        for line in item.lines
    )


def test_queue_mark_shows_in_thread_view() -> None:
    lines = [
        RunLine("user", text="primeiro"),
        RunLine("user", text="depois", state="queued"),
    ]
    view = thread_view(lines, "running")
    assert "Na fila" in str(view["html"])
    assert "depois" in str(view["html"])


def test_editor_queue_while_running_waits_for_flush() -> None:
    runs, port = _runs()
    port._count = 1
    item = _hold(runs, "agent-1", "repo", "pessoal", "primeiro", status="running")
    item.run_id = "run-1"
    runs.board.hold(item)
    document = runs.editor_act({"action": "send", "text": "depois", "delivery": "queue"})
    assert port.steered == []
    assert document["refused"] == ""
    assert document["working"] is True
    assert item.pending_followups == ["depois"]
    assert any(line.text == "depois" and line.state == "queued" for line in item.lines)
    port.events = [RunLine("status", state="finished")]
    after = runs.editor_document()
    assert after["working"] is True
    assert port.sent == [("agent-1", "depois")]
    active = runs.board.active("agent-1")
    assert active is not None
    assert active.run_id == "run-2"
    assert active.pending_followups == []
    # A mensagem que saiu da fila passa a ser a da run nova, sem a marca.
    assert [(line.text, line.state) for line in active.lines if line.kind == "user"] == [("depois", "")]
    assert "Na fila" not in after["threadHtml"]


def test_editor_send_now_takes_the_item_from_the_queue_and_steers_once() -> None:
    runs, port = _runs()
    item = _hold(runs, "agent-1", "repo", "pessoal", "primeiro", status="running")
    item.run_id = "run-1"
    runs.board.hold(item)
    runs.editor_act({"action": "send", "text": "um", "delivery": "queue"})
    queued = runs.editor_act({"action": "send", "text": "dois", "delivery": "queue"})
    assert 'data-send-now="dois"' in queued["threadHtml"]
    document = runs.editor_act({"action": "sendNow", "text": "dois"})
    assert port.steered == [("agent-1", "run-1", "dois")]
    assert item.pending_followups == ["um"]
    assert [(line.text, line.state) for line in item.lines[1:]] == [("um", "queued"), ("dois", "steer")]
    assert 'data-send-now="dois"' not in document["threadHtml"]
    again = runs.editor_act({"action": "sendNow", "text": "dois"})
    assert len(port.steered) == 1
    assert again["error"] == "" and again["refused"] == ""


def test_editor_send_now_refused_keeps_the_item_queued() -> None:
    runs, port = _runs()
    port.accept_steer = False
    item = _hold(runs, "agent-1", "repo", "pessoal", "primeiro", status="running")
    item.run_id = "run-1"
    runs.board.hold(item)
    runs.editor_act({"action": "send", "text": "um", "delivery": "queue"})
    runs.editor_act({"action": "send", "text": "dois", "delivery": "queue"})
    document = runs.editor_act({"action": "sendNow", "text": "um"})
    assert document["refused"]
    assert item.pending_followups == ["um", "dois"]
    assert [(line.text, line.state) for line in item.lines[1:]] == [("um", "queued"), ("dois", "queued")]


def test_editor_parallel_while_running_opens_another_agent() -> None:
    runs, port = _runs()
    item = _hold(runs, "agent-1", "repo", "pessoal", "primeiro", status="running")
    item.run_id = "run-1"
    runs.board.hold(item)
    document = runs.editor_act({"action": "send", "text": "outra tarefa", "delivery": "parallel"})
    assert port.steered == []
    assert len(port.opened) == 1
    assert document["working"] is True
    assert document["refused"] == ""
    assert document["error"] == ""
    previous = runs.board.active("agent-1")
    assert previous is not None
    assert previous.status == "running"
    assert previous.run_id == "run-1"
    focus = runs.tabs.focused()
    assert focus is not None
    assert focus.agent_id != "agent-1"
    assert focus.status == "running"
    assert any(line.text == "outra tarefa" for line in focus.lines)


def test_editor_refused_steer_keeps_working() -> None:
    runs, port = _runs()
    port.accept_steer = False
    item = _hold(runs, "agent-1", "repo", "pessoal", "primeiro", status="running")
    item.run_id = "run-1"
    runs.board.hold(item)
    document = runs.editor_act({"action": "send", "text": "nao entra"})
    assert port.steered == [("agent-1", "run-1", "nao entra")]
    assert document["refused"]
    assert document["working"] is True
    assert all(line.text != "nao entra" for line in item.lines)


def test_editor_revert_to_followup_queues_until_run_ends() -> None:
    runs, port = _runs()
    port.accept_steer = "followup"
    port._count = 1
    item = _hold(runs, "agent-1", "repo", "pessoal", "primeiro", status="running")
    item.run_id = "run-1"
    runs.board.hold(item)
    document = runs.editor_act({"action": "send", "text": "depois"})
    assert document["refused"] == ""
    assert document["working"] is True
    assert item.pending_followups == ["depois"]
    assert any(line.text == "depois" and line.state == "steer" for line in item.lines)
    assert port.sent == []
    port.events = [RunLine("status", state="finished")]
    after = runs.editor_document()
    assert after["working"] is True
    assert port.sent == [("agent-1", "depois")]
    active = runs.board.active("agent-1")
    assert active is not None
    assert active.run_id == "run-2"
    assert active.pending_followups == []


def test_editor_steer_queued_rebinds_run_id() -> None:
    runs, port = _runs()
    port.accept_steer = "run-queued"
    item = _hold(runs, "agent-1", "repo", "pessoal", "primeiro", status="running")
    item.run_id = "run-1"
    runs.board.hold(item)
    document = runs.editor_act({"action": "send", "text": "fila"})
    assert document["refused"] == ""
    assert document["working"] is True
    active = runs.board.active("agent-1")
    assert active is not None
    assert active.run_id == "run-queued"
    assert runs.board.get("agent-1", "run-1") is None


def test_sdk_steer_ignores_supports_false() -> None:
    port = SdkPort()
    port._ensure_loop()

    class _Run:
        id = "run-1"
        agent_id = "agent-1"
        status = "running"

        def supports(self, operation: str) -> bool:
            return operation in {"stream", "wait", "cancel", "conversation"}

        async def steer(self, text: str) -> str:
            assert text == "entra"
            return "complete_delivered"

    port._runs["run-1"] = _Run()
    try:
        assert port.steer("agent-1", "run-1", "entra") is True
    finally:
        port.close()


def test_sdk_steer_reports_followup_outcome() -> None:
    port = SdkPort()
    port._ensure_loop()

    class _Run:
        id = "run-1"
        agent_id = "agent-1"
        status = "running"

        def supports(self, operation: str) -> bool:
            return False

        async def steer(self, text: str) -> str:
            del text
            return "revert_to_followup"

    port._runs["run-1"] = _Run()
    try:
        assert port.steer("agent-1", "run-1", "espera") == "followup"
    finally:
        port.close()


def test_other_models_switch_to_composer_and_dismiss_keeps_it() -> None:
    runs, _port = _runs()
    _hold(runs, "agent-1", "repo", "pessoal", "um fio")
    runs.read_model = lambda: "grok-4.7"
    runs.read_period = lambda: {"limited": True, "other": 100, "auto": 10}
    runs.read_models = lambda: [_Composer(), _Named()]
    document = runs.editor_document()
    assert document["modelId"] == "composer-2.5"
    assert document["notice"]["text"] == NOTICE_LIMIT
    assert document["notice"]["href"] == SPENDING_URL
    assert document["notice"]["link"] == "Mais uso"
    assert "margin: 0 14px -10px" in CHAT_HTML
    assert "margin: 0 14px 14px" in CHAT_HTML
    hidden = runs.editor_act({"action": "dismiss"})
    assert hidden["notice"] is None
    assert hidden["modelId"] == "composer-2.5"
    again = runs.editor_act({"action": "model", "id": "grok-4.7"})
    assert again["notice"]["text"] == NOTICE_LIMIT
    assert again["modelId"] == "composer-2.5"


def _function_body(source: str, name: str) -> str:
    """O corpo de `function name(...) {` até o próximo `function` do mesmo nível de indentação (6 espaços)."""
    start = source.index(f"      function {name}(")
    end = source.find("\n      function ", start + 1)
    return source[start : end if end != -1 else len(source)]


def _css_block(source: str, selector: str, until: str) -> str:
    start = source.index(selector)
    return source[start : source.index(until, start)]


def _tem(trecho: str, fonte: str) -> bool:
    """Procura `trecho` em `fonte` sem depender do formato do prettier: espaço, `;` e vírgula final não contam."""

    def compacto(texto: str) -> str:
        return re.sub(r",(?=[)\]}])", "", re.sub(r"[\s;]+", "", texto))

    return compacto(trecho) in compacto(fonte)


def test_chat_html_aviso_de_erro_da_run() -> None:
    """[chat] Run falhou, parte C: o aviso é o componente do limite, acima do compositor, sem fundo vermelho."""
    for page in (CHAT_HTML, DESIGN):
        assert 'class="uso-aviso" id="uso-aviso"' in page
        for part in ("aviso-topo", "aviso-ico", "aviso-titulo", "aviso-msg", "aviso-acoes", "aviso-copiar", "aviso-retry"):
            assert part in page
        assert "Falha na run" in page
        assert "Tentar de novo" in page
        assert "Copiar pedido (" in page
        css = _css_block(page, "      .uso-aviso {", "      .composer {")
        assert _tem("background: var(--aviso-bg)", css)
        assert _tem("border: 1px solid var(--edge)", css)
        assert _tem("box-shadow: 0 0 8px 2px", css)
        assert _tem("padding: 12px", css)
        assert _tem("border-radius: 8px", css)
        assert _tem("fill: currentColor", css)
        assert "var(--falha)" not in css and "background: red" not in css and "#0e639c" not in css and "#1177bb" not in css
        assert "--aviso-bg:" in page and "--button-hover:" in page
    # O erro não é um bloco do fio: vem de `runError` e a prioridade está na função do aviso.
    assert "data.runError" in CHAT_HTML
    body = _function_body(CHAT_HTML, "desenhaAviso")
    assert body.index("if (runErro)") < body.index("conexaoFalhas >= FALHAS_AVISO") < body.index("else if (avisoLimite)")
    # As ações de volta ao backend.
    for acao in ("retry", "dismissError", "dismiss", "reconectar"):
        assert _tem(f'post({{ action: "{acao}" }})', CHAT_HTML), acao
    # «Tentar de novo» vai à direita e «Copiar pedido» à esquerda.
    assert CHAT_HTML.index('id="aviso-copiar"') < CHAT_HTML.index('id="aviso-retry"')


def test_chat_html_copiar_pedido_vira_copiado_por_dois_segundos() -> None:
    """[chat] Copiar pedido, parte C (a ponte do clipboard está em test_extensao_conexao)."""
    for page in (CHAT_HTML, DESIGN):
        assert "Copiado!" in page
        assert _tem("}, 2000)", page)
    assert _tem('post({ action: "copy", text: runErro.requestId })', CHAT_HTML)
    body = _function_body(CHAT_HTML, "desenhaAviso")
    assert _tem('copiar.textContent = "Copiar pedido (" + runErro.requestId + ")"', body)
    # Outro `requestId` durante o «Copiado!» cancela o timer e redefine o rótulo.
    assert _tem("copiadoId !== runErro.requestId", body) and _tem("clearTimeout(copiadoTimer)", body)
    assert _tem("copiadoId = runErro.requestId", CHAT_HTML)


def test_chat_html_reconectando_e_falha_de_conexao() -> None:
    """[chat] Processo fora do ar e Reconexão falha repetidamente, parte C."""
    for page in (CHAT_HTML, DESIGN):
        assert "Reconectando…" in page
        assert "working reconectando" in page
        assert "Falha de conexão" in page
        assert "Não foi possível alcançar o Workspace Agent. Verifique a rede e tente de novo." in page
    assert ".working.reconectando" in CHAT_HTML
    assert _tem("const FALHAS_AVISO = 5", CHAT_HTML)
    # A tela intercepta `offline` e `naoEntregue` antes de `desenha`, que tomaria `{offline:true}` por documento vazio.
    listener = CHAT_HTML[CHAT_HTML.index('window.addEventListener("message"') :]
    assert (
        listener.index('data.action === "naoEntregue"')
        < listener.index('typeof data.offline === "boolean"')
        < listener.index("desenha(data);")
    )
    # «Reconectando…» só com falhas e o agente trabalhando; Parar não depende da conexão.
    assert _tem("conexaoFalhas >= 1 && agenteTrabalhando", _function_body(CHAT_HTML, "atualizaReconectando"))
    assert _tem("parar.hidden = !agenteTrabalhando || ditando", CHAT_HTML)
    assert "conexaoFalhas" not in _function_body(CHAT_HTML, "atualizaAcaoComposer")


def test_chat_html_envio_perdido_devolve_texto() -> None:
    """[chat] Envio não chegou, parte C: texto de volta, otimista e Trabalhando fora, estado zerado, aviso, fio inteiro."""
    body = _function_body(CHAT_HTML, "naoEntregue")
    send = body[body.index('acao === "send"') : body.index('acao === "stop"')]
    assert _tem("definePedido(", send) and _tem("antesDoEnvio.blocos", send)
    assert _tem("agenteTrabalhando = antesDoEnvio.trabalhando", send)
    assert _tem('envioPendente = ""', send) and _tem("aguardandoEnvio = false", send)
    assert "A mensagem não foi enviada." in send
    # O rollback usa um fio velho: a tela pede o fio inteiro à extensão (`load` zera o que ela mostra).
    assert _tem('post({ action: "load" })', send)
    assert _tem("workingSubstituido = null", send)
    # O estado de antes é guardado na hora em que o otimista entra no fio.
    assert _tem("antesDoEnvio = { blocos: blocos.slice(), trabalhando: agenteTrabalhando }", CHAT_HTML)


def _roda_nao_entregue(cenario: dict) -> dict:
    """Executa em node o `naoEntregue` real do chat.html (e as funções de que ele depende) com o estado do cenário."""
    node = shutil.which("node")
    if node is None:
        pytest.skip("sem node no PATH")
    nomes = ("naoEntregue", "fioTemPedido", "atualizaReconectando", "ehWorking", "blocoTrabalhando", "blocoReconectando")
    codigo = "\n".join(_function_body(CHAT_HTML, nome) for nome in nomes)
    # `blocoReconectando` vai até a próxima função e leva junto a declaração da variável, que o harness já tem.
    codigo = codigo.replace("let workingSubstituido = null;", "")
    harness = r"""
const cenario = JSON.parse(process.argv[2]);
const corpo = `
  let compositor = cenario.compositor, blocos = cenario.blocos.slice(), antesDoEnvio = cenario.antesDoEnvio,
    envioPendente = cenario.envioPendente, aguardandoEnvio = cenario.aguardandoEnvio,
    agenteTrabalhando = cenario.agenteTrabalhando, conexaoFalhas = cenario.conexaoFalhas,
    workingSubstituido = cenario.workingSubstituido;
  const posts = [];
  const textoPedido = () => compositor;
  const definePedido = (texto) => { compositor = texto; };
  const marcaPedidoHtml = (texto) => texto;
  const marcaFio = () => {};
  const atualizaAcaoComposer = () => {};
  const post = (mensagem) => posts.push(mensagem);
  ${process.argv[1]}
  naoEntregue(cenario.data);
  if (cenario.depois) { conexaoFalhas = cenario.depois.conexaoFalhas; atualizaReconectando(); }
  return { compositor, blocos, antesDoEnvio, envioPendente, aguardandoEnvio, agenteTrabalhando, workingSubstituido, posts };
`;
process.stdout.write(JSON.stringify(new Function("cenario", corpo)(cenario)));
"""
    done = subprocess.run(
        [node, "-e", harness, codigo, json.dumps(cenario)], capture_output=True, text=True, timeout=30, check=False
    )
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


_PEDIDO_OI = '<p class="user">oi</p>'
_BASE = {
    "compositor": "",
    "blocos": [],
    "antesDoEnvio": None,
    "envioPendente": "",
    "aguardandoEnvio": False,
    "agenteTrabalhando": False,
    "conexaoFalhas": 0,
    "workingSubstituido": None,
    "data": {"action": "naoEntregue", "acao": "send", "text": "oi"},
}


def _cenario(**mudancas: object) -> dict:
    return {**_BASE, **mudancas}


def test_chat_html_nao_entregue_anexa_o_texto_a_o_que_a_pessoa_digitou() -> None:
    """[chat] Envio não chegou: se a pessoa já digitou outra coisa na espera, o texto perdido vem antes e nada se descarta."""
    visto = _roda_nao_entregue(
        _cenario(
            compositor="outra coisa",
            blocos=["<p>a</p>", _PEDIDO_OI, '<p class="working"></p>'],
            antesDoEnvio={"blocos": ["<p>a</p>"], "trabalhando": False},
            envioPendente="oi",
            aguardandoEnvio=True,
            agenteTrabalhando=True,
        )
    )
    assert visto["compositor"] == "oi\noutra coisa"
    assert visto["blocos"] == ["<p>a</p>"]
    assert visto["agenteTrabalhando"] is False
    assert visto["envioPendente"] == "" and visto["aguardandoEnvio"] is False and visto["antesDoEnvio"] is None
    acoes = [item["action"] for item in visto["posts"]]
    assert acoes == ["toast", "load"], acoes


def test_chat_html_nao_entregue_prefere_o_texto_do_post_e_restaura_no_compositor_vazio() -> None:
    visto = _roda_nao_entregue(
        _cenario(
            blocos=[_PEDIDO_OI],
            antesDoEnvio={"blocos": [], "trabalhando": False},
            envioPendente="texto de outro envio",
            aguardandoEnvio=True,
            agenteTrabalhando=True,
        )
    )
    assert visto["compositor"] == "oi"


def test_chat_html_nao_entregue_tardio_com_o_pedido_no_fio_nao_faz_nada() -> None:
    """[chat] Aviso tardio: o poll já trouxe a linha do usuário, então o pedido chegou; não restaura nem para o Trabalhando."""
    visto = _roda_nao_entregue(
        _cenario(compositor="rascunho novo", blocos=[_PEDIDO_OI, '<p class="working"></p>'], agenteTrabalhando=True)
    )
    assert visto["compositor"] == "rascunho novo"
    assert visto["agenteTrabalhando"] is True
    assert visto["blocos"] == [_PEDIDO_OI, '<p class="working"></p>']
    assert visto["posts"] == []


def test_chat_html_nao_entregue_sem_o_pedido_no_fio_para_o_trabalhando() -> None:
    visto = _roda_nao_entregue(_cenario(blocos=["<p>a</p>"], agenteTrabalhando=True))
    assert visto["compositor"] == "oi"
    assert visto["agenteTrabalhando"] is False


def test_chat_html_nao_entregue_nao_deixa_reconectando_preso() -> None:
    """[chat] Rollback offline: `workingSubstituido` guardava o índice do fio antigo e a volta da conexão era pulada."""
    reconectando = '<p class="working reconectando"><i class="spin"></i>Reconectando…</p>'
    visto = _roda_nao_entregue(
        _cenario(
            # O fio de antes do envio já tinha «Reconectando…» no lugar do Trabalhando (índice 1); depois do
            # otimista o registro apontava para o índice 2.
            blocos=["<p>a</p>", _PEDIDO_OI, reconectando],
            antesDoEnvio={"blocos": ["<p>a</p>", reconectando], "trabalhando": True},
            envioPendente="oi",
            aguardandoEnvio=True,
            agenteTrabalhando=True,
            conexaoFalhas=1,
            workingSubstituido={"original": '<p class="working"><i class="spin"></i>Trabalhando</p>', "indice": 2},
            depois={"conexaoFalhas": 0},
        )
    )
    assert visto["blocos"] == ["<p>a</p>", '<p class="working"><i class="spin"></i>Trabalhando</p>']


def test_chat_html_nao_entregue_retry_e_build_avisam_sem_texto() -> None:
    for acao in ("retry", "build"):
        visto = _roda_nao_entregue(
            _cenario(compositor="rascunho", data={"action": "naoEntregue", "acao": acao}, blocos=["<p>a</p>"])
        )
        assert visto["compositor"] == "rascunho"
        assert [item["action"] for item in visto["posts"]] == ["toast"]
        assert visto["posts"][0]["text"] == "A mensagem não foi enviada."


def test_chat_html_parar_perdido_avisa_e_continua_ativo() -> None:
    """[chat] Parar não chegou, parte C: aviso e o botão Parar segue habilitado."""
    body = _function_body(CHAT_HTML, "naoEntregue")
    stop = body[body.index('acao === "stop"') : body.index('acao === "answer"')]
    assert "Não foi possível parar. Tente de novo." in stop
    assert "agenteTrabalhando" not in stop and "parar.hidden" not in stop
    assert "A resposta não foi enviada." in body
    assert _tem('post({ action: "stop" })', CHAT_HTML)


def test_extensao_js_prazos_e_recuo_do_contrato() -> None:
    assert _tem("function requestJson(url, body, options)", EXTENSION)
    # send 150 s > launch 45 + open 90 = 135 s do backend; stop 45 s > cancel 20 + pull 6 + pull 5 = cerca de 31 s.
    assert _tem("send: 150000, stop: 45000, answer: 30000, padrao: 15000, poll: 20000", EXTENSION)
    assert _tem("recuo: [500, 1000, 2000, 4000, 5000]", EXTENSION)
    assert _tem('action: "naoEntregue"', EXTENSION)
    assert _tem('message.action === "reconectar"', EXTENSION)
    assert _tem("CONEXAO,", EXTENSION)
    # `retry` e `build` também chamam `send` no backend: mesmo prazo e mesmo aviso de «não entregue».
    assert _tem('retry: "send", build: "send"', EXTENSION)


def test_named_model_does_not_start_when_both_pockets_are_empty() -> None:
    runs, port = _runs()
    runs.read_model = lambda: "grok-4.7"
    runs.read_period = lambda: {"limited": True, "other": 100, "auto": 100}
    outcome = runs.create("repo", "um prompt")
    document = runs.editor_document()
    assert outcome.status == 403
    assert NOTICE_EMPTY in outcome.body
    assert port.opened == []
    assert document["notice"]["href"] == ACCOUNT_URL


def test_auto_still_starts_when_both_pockets_are_empty() -> None:
    runs, port = _runs()
    runs.read_model = lambda: "auto"
    runs.read_period = lambda: {"limited": True, "other": 100, "auto": 100}
    outcome = runs.create("repo", "um prompt com auto")
    document = runs.editor_document()
    assert outcome.status == 201
    assert port.opened
    assert document["notice"]["text"] == NOTICE_EMPTY
    assert document["working"] is True


def test_context_usage_modal_and_composer_actions_exist() -> None:
    assert 'id="btn-contexto"' in CHAT_HTML
    assert 'id="btn-anexo"' in CHAT_HTML
    assert 'id="btn-mic"' in CHAT_HTML
    assert 'id="btn-voz"' not in CHAT_HTML
    assert 'id="dictacao"' in CHAT_HTML
    assert "Start voice chat" not in CHAT_HTML
    assert "iniciaVozChat" not in CHAT_HTML
    assert "Voice Input" in CHAT_HTML
    assert 'id="menu-contexto"' in CHAT_HTML
    assert "Context Usage" in CHAT_HTML
    assert 'action: "transcribe"' in CHAT_HTML
    assert "getUserMedia" in CHAT_HTML
    assert "SpeechRecognition" not in CHAT_HTML
    assert "editor/transcribe" in EXTENSION
    runs, _port = _runs()
    _hold(runs, "agent-1", "repo", "pessoal", "um fio " * 200)
    runs.read_models = lambda: [_Named()]
    runs.model.override = {"id": "grok-4.7", "params": [{"id": "effort", "value": "medium"}]}
    document = runs.editor_document()
    usage = document["contextUsage"]
    # `_Named` só tem `effort`: sem parâmetro `context` não há limite nem percentual (o limite padrão saiu).
    assert usage["percent"] is None and usage["limit"] is None
    assert usage["parts"]
    assert any(part["id"] == "conversation" for part in usage["parts"])


def test_model_menu_has_search_auto_and_parameters() -> None:
    assert 'placeholder="Search models"' in CHAT_HTML
    assert 'id="modelo-home"' in CHAT_HTML
    assert 'id="modelo-panel"' in CHAT_HTML
    assert "posicionaMenuModelo" in CHAT_HTML
    assert "model-side" in CHAT_HTML
    runs, _port = _runs()
    _hold(runs, "agent-1", "repo", "pessoal", "um fio")
    runs.read_models = lambda: [_Named()]
    runs.model.override = "grok-4.7"
    document = runs.editor_document()
    assert document["search"] == "Search models"
    assert document["model"] == "Grok 4.7 Medium"
    assert any(item["id"] == "auto" for item in document["models"])
    marked = next(item for item in document["models"] if item["on"])
    assert marked["displayName"] == "Grok 4.7"
    assert marked["parameters"][0]["displayName"] == "Esforço"
    assert marked["parameters"][0]["value"] == "medium"
    assert marked["parameters"][0]["displayValue"] == "Medium"
    assert marked["parameters"][0]["kind"] == "menu"


def test_auto_router_replaces_the_fixed_auto_row() -> None:
    router = ModelOption(
        "auto-smart",
        "Auto",
        (ModelParam("optimize_for", "Optimize for", (ModelValue("cost", "Cost"), ModelValue("balanced", "Balanced"))),),
        {"optimize_for": "balanced"},
    )
    rows = model_rows([router], None)
    assert [row["id"] for row in rows] == ["auto-smart"]
    assert rows[0]["on"] is True
    assert rows[0]["parameters"][0]["id"] == "optimize_for"
    assert rows[0]["parameters"][0]["value"] == "balanced"
    assert chip_label({"id": "auto-smart"}, [router]) == "Auto Balanced"
    runs, _port = _runs()
    runs.read_models = lambda: [router]
    runs.editor_act({"action": "param", "id": "optimize_for", "value": "cost"})
    assert runs.model.override == {"id": "auto-smart", "params": [{"id": "optimize_for", "value": "cost"}]}
    runs.editor_act({"action": "model", "id": "auto"})
    assert runs.model.override == {"id": "auto-smart", "params": [{"id": "optimize_for", "value": "balanced"}]}


def test_second_agent_opens_while_a_run_is_going(tmp_path: Path) -> None:
    port = _Port()
    running = _up(tmp_path, port, key=_token("lida-"))
    try:
        assert running.home is not None
        secret = running.home.phone.secret or ""
        first = _home(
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
            "/runs",
            secret,
            {"folder": "repo", "prompt": "outro agente"},
        )
    finally:
        stop_quietly(running)
    assert first[0] == 201
    assert status == 201
    assert "Já existe uma run." not in body
    assert len(port.opened) == 2


def test_closed_tab_reopens_with_the_thread() -> None:
    runs, _port = _runs()
    _hold(runs, "agent-1", "repo", "pessoal", "fio intacto")
    runs.editor_act({"action": "close", "id": "agent-1"})
    closed = runs.editor_document()
    assert closed["empty"] is False
    assert [tab["title"] for tab in closed["tabs"]] == ["Novo chat"]
    assert closed["focused"] == closed["tabs"][0]["id"]
    assert any(item["id"] == "agent-1" for item in closed["history"])
    assert all(not str(item["id"]).startswith("draft-") for item in closed["history"])
    opened = runs.editor_act({"action": "open", "id": "agent-1"})
    assert opened["empty"] is False
    assert "fio intacto" in str(opened["threadHtml"])


def _partial_port():
    """A run escreve um texto e segue em curso até `finish()`."""
    from test_espacos import _SlowPort

    class _Partial(_SlowPort):
        def __init__(self) -> None:
            super().__init__()
            self.said = False

        def pull(self, agent_id: str, run_id: str) -> list[object]:
            if not self.done and not self.said:
                self.said = True
                return [RunLine("assistant", text="texto parcial da run")]
            return super().pull(agent_id, run_id)

    return _Partial()


def _acme(tmp_path: Path, *folders: str):
    from test_espacos import _machine, _space

    machine = _machine(tmp_path)
    return machine, _space(machine, "workspace-acme", "ana", *(folders or ("acme-direct",)))


def test_chat_conversa_sem_segredo(tmp_path: Path) -> None:
    from test_espacos import ANA_KEY, _close, _done_port, _open_space, _phone, _until
    from workspace_agent.core.spaces import space_dir

    machine, space = _acme(tmp_path)
    stored = space_dir(machine, space.id) / "conversations.json"
    app = _open_space(machine, space, _done_port())
    credential = app.running.credential
    secret = app.running.home.phone.secret
    try:
        status, body = _phone(
            app, "POST", "/runs", {"folder": "workspace-acme", "prompt": f"texto {ANA_KEY} e {credential} fim"}
        )
        assert status == 201
        agent = json.loads(body)["agentId"]
        assert _until(lambda: stored.is_file() and agent in stored.read_text(encoding="utf-8"), 3.0)
        during = saved_text(stored.parent)
    finally:
        _close(app)
    after = saved_text(stored.parent)
    for text in (during, after):
        assert ANA_KEY not in text
        assert credential not in text
        assert secret not in text
    record = next(item for item in saved_records(stored.parent) if item["agentId"] == agent)
    assert record["folder"] == "workspace-acme"
    assert record["account"] == "ana"
    assert record["cwd"] == space.main.path
    assert [line["kind"] for line in record["thread"]][:1] == ["user"]
    assert "texto" in record["thread"][0]["text"] and "fim" in record["thread"][0]["text"]
    assert "secret" not in after
    assert not (machine / "conversations.json").exists()
    assert not (space_dir(machine, space.id) / "editor" / "conversations.json").exists()


def test_chat_queda_do_processo(tmp_path: Path) -> None:
    import time

    from test_espacos import _close, _open_space, _phone, _until
    from workspace_agent.core.spaces import space_dir

    machine, space = _acme(tmp_path)
    root = space_dir(machine, space.id)
    stored = root / "conversations.json"
    port = _partial_port()
    app = _open_space(machine, space, port)
    try:
        status, body = _phone(app, "POST", "/runs", {"folder": "workspace-acme", "prompt": "escreve algo"})
        assert status == 201
        created = json.loads(body)
        status, thread = _phone(app, "GET", f"/runs/{created['agentId']}/{created['runId']}")
        assert status == 200
        assert "texto parcial da run" in thread
        # O runtime cai aqui: sem `stop` e sem fechar a janela. O gravador já pôs o texto no disco.
        assert _until(lambda: "texto parcial da run" in saved_text(root), 3.0)
        assert app.running.process.running is True
        assert app.running.runs.board.any_running()
        assert not (root / "conversations.json.tmp").exists()
        assert not list((root / "conversations").glob("*.tmp"))
        # No máximo uma gravação por segundo, mesmo com muitas mudanças seguidas.
        writer = app.running.writer
        before = writer.writes
        for _ in range(20):
            app.running.runs.changes.bump()
            time.sleep(0.015)
        assert writer.writes - before <= 1
    finally:
        port.finish()
        _close(app)


def test_chat_processo_sobe_de_novo(tmp_path: Path) -> None:
    from test_espacos import _close, _open_space, _phone
    from workspace_agent.core.domain import Space
    from workspace_agent.core.spaces import write_space

    machine, space = _acme(tmp_path, "acme-direct", "acme-core")
    main, other = space.folders
    first_port = _ResumePort()
    first_port.events = [RunLine("status", state="finished")]
    first = _open_space(machine, space, first_port)
    try:
        status, body = _phone(first, "POST", "/runs", {"folder": "workspace-acme", "prompt": "nasce na direct"})
        assert status == 201
        agent = json.loads(body)["agentId"]
    finally:
        _close(first)
    # No Início, a pessoa põe a outra raiz em primeiro lugar enquanto o espaço está fechado.
    write_space(machine, Space(space.id, space.name, space.account, (other, main), space.color))
    later = _ResumePort()
    later.events = [RunLine("status", state="finished")]
    second = _open_space(machine, space, later)
    try:
        listed, conversations = _phone(second, "GET", "/conversas")
        sent, reply = _phone(second, "POST", f"/runs/{agent}", {"prompt": "continua"})
    finally:
        _close(second)
    assert listed == 200
    assert [item["agentId"] for item in json.loads(conversations)["conversations"]] == [agent]
    assert sent == 201
    assert json.loads(reply)["agentId"] == agent
    assert [request.agent_id for request in later.resumed] == [agent]
    assert later.resumed[0].cwd == main.path
    assert later.resumed[0].dirs == (other.path,)
    assert later.resumed[0].account == "ana"
    assert later.opened == []


def test_chat_aba_fechada(tmp_path: Path) -> None:
    from test_espacos import _close, _done_port, _open_space, _phone

    machine, space = _acme(tmp_path)
    port = _done_port()
    port.events = [RunLine("assistant", text="fio intacto"), RunLine("status", state="finished")]
    app = _open_space(machine, space, port)
    try:
        status, body = _phone(app, "POST", "/runs", {"folder": "workspace-acme", "prompt": "pergunta"})
        assert status == 201
        created = json.loads(body)
        agent = created["agentId"]
        assert _phone(app, "GET", f"/runs/{agent}/{created['runId']}")[0] == 200
        runs = app.running.runs
        closed = runs.editor_act({"action": "close", "id": agent})
        assert agent not in [tab["id"] for tab in closed["tabs"]]
        assert any(item["id"] == agent for item in closed["history"])
        opened = runs.editor_act({"action": "open", "id": agent})
        assert agent in [tab["id"] for tab in opened["tabs"]]
        assert "fio intacto" in str(opened["threadHtml"])
        runs.editor_act({"action": "close", "id": agent})
    finally:
        _close(app)
    # Depois de o espaço fechar e abrir de novo, a aba fechada volta do histórico com o mesmo fio.
    again = _open_space(machine, space, _done_port())
    try:
        runs = again.running.runs
        document = runs.editor_document()
        assert agent not in [tab["id"] for tab in document["tabs"]]
        assert any(item["id"] == agent for item in document["history"])
        reopened = runs.editor_act({"action": "open", "id": agent})
        assert agent in [tab["id"] for tab in reopened["tabs"]]
        assert "fio intacto" in str(reopened["threadHtml"])
        assert "pergunta" in str(reopened["threadHtml"])
    finally:
        _close(again)


def test_each_account_and_folder_has_its_own_client() -> None:
    port = SdkPort()
    seen: list[tuple[str, str]] = []
    port._ensure_slot = lambda slot: seen.append(slot)  # type: ignore[method-assign]

    def invoke(coro: object, _timeout: float | None = None) -> tuple[str, str]:
        close = getattr(coro, "close", None)
        if close is not None:
            close()
        return ("agent-1", "run-1")

    port._call = invoke  # type: ignore[method-assign]
    first = RunRequest("k", "/pasta-a", "oi")
    first.account = "pessoal"
    second = RunRequest("k", "/pasta-a", "oi")
    second.account = "empresa"
    third = RunRequest("k", "/pasta-b", "oi")
    third.account = "pessoal"
    port.open(first)
    port.open(second)
    port.open(third)
    assert seen[0] == ("pessoal", "/pasta-a")
    assert seen[1] == ("empresa", "/pasta-a")
    assert seen[2] == ("pessoal", "/pasta-b")
    assert len(set(seen)) == 3


def test_restart_resumes_the_saved_agent(tmp_path: Path) -> None:
    from conftest import space_args
    from workspace_agent.core.spaces import space_dir

    (tmp_path / "repo").mkdir()
    args = space_args(tmp_path, path=tmp_path / "repo", name="repo", account="pessoal")
    (space_dir(tmp_path, str(args["space"])) / "conversations.json").write_text(
        json.dumps(
            {
                "conversations": [
                    {
                        "agentId": "agent-salvo",
                        "runId": "run-antiga",
                        "folder": "repo",
                        "account": "pessoal",
                        "title": "Salva",
                        "open": True,
                        "status": "finished",
                        "thread": [{"kind": "user", "text": "primeiro", "name": "", "state": ""}],
                    },
                    {"agentId": "agent-cursor", "source": "cursor", "folder": "repo", "account": "pessoal"},
                ]
            }
        ),
        encoding="utf-8",
    )
    port = _ResumePort()
    running = _up(tmp_path, port, key=_token("lida-"))
    try:
        assert running.home is not None
        secret = running.home.phone.secret or ""
        status, listed = _home(running.home.host, running.home.port, "GET", "/conversas", secret)
        sent, body = _home(
            running.home.host,
            running.home.port,
            "POST",
            "/runs/agent-salvo",
            secret,
            {"prompt": "continua"},
        )
    finally:
        stop_quietly(running)
    assert status == 200
    ids = [item["agentId"] for item in json.loads(listed)["conversations"]]
    assert ids == ["agent-salvo"]
    assert sent == 201
    assert json.loads(body)["agentId"] == "agent-salvo"
    assert port.resumed and port.resumed[0].agent_id == "agent-salvo"
    assert port.resumed[0].model is not None
    assert port.opened == []


def test_missing_agent_is_404(tmp_path: Path) -> None:
    (tmp_path / "conversations.json").write_text(
        json.dumps(
            {
                "conversations": [
                    {
                        "agentId": "agent-sumiu",
                        "runId": "run-antiga",
                        "folder": "repo",
                        "account": "pessoal",
                        "status": "finished",
                        "thread": [],
                    }
                ]
            }
        ),
        encoding="utf-8",
    )
    port = _ResumePort()
    port.missing.add("agent-sumiu")
    running = _up(tmp_path, port, key=_token("lida-"))
    try:
        assert running.home is not None
        secret = running.home.phone.secret or ""
        status, _body = _home(
            running.home.host,
            running.home.port,
            "POST",
            "/runs/agent-sumiu",
            secret,
            {"prompt": "continua"},
        )
    finally:
        stop_quietly(running)
    assert status == 404
    assert port.opened == []


def test_markdown_plan_and_question() -> None:
    lines = [
        RunLine("assistant", text=SAMPLE),
        RunLine(
            "plan",
            name="Health check",
            extra={"tasks": [{"text": "Rota /health", "state": "done"}, {"text": "Teste curto", "state": "now"}]},
        ),
    ]
    view = thread_view(lines, "finished")
    assert "<ul>" in str(view["html"])
    assert "<table>" in str(view["html"])
    assert "<pre>" in str(view["html"])
    assert "Construir" in str(view["html"])
    assert "<strong>" in render_markdown(SAMPLE)
    runs, _port = _runs()
    item = _hold(runs, "agent-1", "repo", "pessoal", "pergunta")
    item.lines.append(
        RunLine(
            "question",
            text="O teste fica onde?",
            extra={"options": ["Junto do arquivo", "Na pasta de testes"]},
        )
    )
    before = runs.editor_document()
    assert "Outro" in str(before["threadHtml"])
    assert "Pular" in str(before["threadHtml"])
    assert "Continuar" in str(before["threadHtml"])
    answered = runs.editor_act({"action": "answer", "option": "Junto do arquivo"})
    assert "Junto do arquivo" in str(answered["threadHtml"])


def test_scrollbar_is_the_cursor_one() -> None:
    assert "scrollbar-width: thin" in CHAT_HTML
    assert "width: 10px" in CHAT_HTML
    assert "background: transparent" in CHAT_HTML
    assert "#79797966" in CHAT_HTML
    assert "#646464b3" in CHAT_HTML
    assert "#bfbfbf66" in CHAT_HTML


def test_chat_dois_espacos_abertos(tmp_path: Path) -> None:
    acme_dir = tmp_path / "espacos" / "acme"
    orion_dir = tmp_path / "espacos" / "orion"
    acme_dir.mkdir(parents=True)
    orion_dir.mkdir(parents=True)
    acme, _port = _runs("pessoal", Folder("app", "/tmp/app"))
    orion, _other = _runs("pessoal", Folder("api", "/tmp/api"))
    _hold(acme, "agent-acme", "app", "pessoal", "da acme")
    _hold(orion, "agent-orion", "api", "pessoal", "da orion")
    write_conversations(acme_dir, acme, "pessoal", ())
    write_conversations(orion_dir, orion, "pessoal", ())
    again, _third = _runs("pessoal", Folder("app", "/tmp/app"))
    again.restore(acme_dir / "conversations.json")
    document = again.editor_document()
    assert [item["id"] for item in document["history"]] == ["agent-acme"]
    assert "agent-orion" not in json.dumps(document["tabs"])
    assert "agent-orion" not in (acme_dir / "conversations.json").read_text(encoding="utf-8")


def test_chat_conversa_de_outra_pasta_fica_fora_das_abas() -> None:
    runs, _port = _runs("pessoal")
    _hold(runs, "agent-repo", "repo", "pessoal", "da repo")
    _hold(runs, "agent-outra", "outra", "pessoal", "da outra")
    _hold(runs, "agent-empresa", "repo", "empresa", "da empresa")
    document = runs.editor_document()
    assert [item["id"] for item in document["tabs"]] == ["agent-repo"]
    assert {item.agent_id for item in runs.board.listed()} >= {"agent-outra", "agent-empresa"}


def test_chat_sem_troca_de_conta_na_janela() -> None:
    # A janela de um espaço não troca de conta: a extensão não avisa o chat de troca nenhuma.
    assert "accountSwitch" not in EXTENSION
    assert "chatHost" not in EXTENSION
    assert "chat-loading" in CHAT_HTML


def test_chat_chat_novo() -> None:
    runs, _port = _runs("pessoal", Folder("acme-app", "/tmp/acme-app"))
    document = runs.editor_act({"action": "new"})
    opened = document["tabs"][-1]
    assert opened["folder"] == "acme-app"
    assert opened["account"] == "pessoal"
    assert document["folder"] == "acme-app"
    assert document["account"] == "pessoal"


def test_chat_conta_apagada(tmp_path: Path) -> None:
    from workspace_agent.machine.lobby import Lobby
    from workspace_agent.core.spaces import create_space

    machine = tmp_path / "maquina"
    folder = tmp_path / "repo"
    folder.mkdir()
    accounts = machine / "accounts.json"
    put_account(accounts, "pessoal", "Ana", None, "chave-pessoal-123456")
    space, error = create_space(machine, "acme", "pessoal", (Folder("repo", str(folder)),))
    assert error is None and space is not None
    root = machine / "espacos" / space.id
    runs, port = _runs("pessoal")
    runs.read_key = lambda: read_platform_key(accounts, "pessoal")
    _hold(runs, "agent-pessoal", "repo", "pessoal", "fio pessoal")
    write_conversations(root, runs, "pessoal", ("chave-pessoal-123456",))
    # A pessoa apaga a conta no Início, e não na janela do espaço.
    lobby = Lobby(machine, spawn=lambda _id: True, launcher=lambda _space: None)
    lobby.apply({"action": "eraseAccount", "id": "pessoal", "confirm": True})
    stored = json.loads((root / "conversations.json").read_text(encoding="utf-8"))
    assert [item["agentId"] for item in stored["conversations"]] == ["agent-pessoal"]
    assert read_platform_key(accounts, "pessoal") is None
    outcome = runs.create("repo", "outra pergunta")
    assert outcome.status == 409
    assert port.opened == []
    # Dentro da janela de um espaço, Apagar não existe: a ação é recusada e a conta fica.
    put_account(accounts, "pessoal", "Ana", None, "chave-pessoal-123456")
    board = EditorSettings(root, machine_root=machine, account="pessoal")
    assert _apply(board, {"action": "erase", "id": "pessoal"}) == "fixed"
    assert read_platform_key(accounts, "pessoal") == "chave-pessoal-123456"


def test_chat_sair_e_entrar_de_novo_acha_as_conversas(tmp_path: Path) -> None:
    put_account(tmp_path / "accounts.json", "pessoal", "Ana", None, "chave-pessoal-123456")
    runs, _port = _runs("pessoal")
    _hold(runs, "agent-pessoal", "repo", "pessoal", "fio pessoal")
    sign_out(tmp_path, "pessoal")
    write_conversations(tmp_path, runs, "pessoal", ("chave-pessoal-123456",))
    stored = saved_text(tmp_path)
    assert "agent-pessoal" in stored
    assert "chave-pessoal-123456" not in stored
    put_account(tmp_path / "accounts.json", "pessoal", "Ana", None, "chave-pessoal-654321")
    again, _other = _runs("pessoal")
    again.restore(tmp_path / "conversations.json")
    assert any(item["id"] == "agent-pessoal" for item in again.editor_document()["history"])


def test_question_is_not_delivered_to_the_phone() -> None:
    assert "/perguntas" not in HTTP
    assert "showTextDocument" in EXTENSION


def test_shell_and_bridge_stay(tmp_path: Path) -> None:
    assert SHELL["panes"][-1] == "configuracoes"
    assert SHELL["railPx"] == 48
    port = _Port()
    running = _up(tmp_path, port, key=_token("lida-"))
    try:
        assert running.listener.host == "127.0.0.1"
        status, body = _local(running, "GET", "/editor/chat")
    finally:
        stop_quietly(running)
    assert status == 200
    assert "chave" not in body
    assert "loja-api" not in EXTENSION
    assert "loja-api" not in CHAT_HTML


def test_events_become_chat_lines() -> None:
    class _Thinking:
        type = "thinking"
        text = "ainda não existe"

    class _Task:
        type = "task"
        text = "Health check"
        status = "running"

    class _Ask:
        type = "tool_call"
        name = "ask"
        status = "completed"
        args = {"prompt": "O teste fica onde?", "options": ["Junto do arquivo"]}

    assert lines_from_message(_Thinking())[0].kind == "thinking"
    assert lines_from_message(_Task())[0].kind == "plan"
    question = lines_from_message(_Ask())[0]
    assert question.kind == "question"
    assert question.extra["options"] == ["Junto do arquivo"]


def stop_quietly(running) -> None:
    from workspace_agent.__main__ import stop

    stop(running)


def test_chat_always_has_an_open_tab_and_drafts_are_not_saved(tmp_path: Path) -> None:
    from workspace_agent.core.copy_store import _write_conversations

    runs, _port = _runs()
    first = runs.editor_document()
    assert first["empty"] is False
    assert len(first["tabs"]) == 1
    draft = first["tabs"][0]["id"]
    again = runs.editor_document()
    assert [tab["id"] for tab in again["tabs"]] == [draft]
    closed = runs.editor_act({"action": "close", "id": draft})
    assert len(closed["tabs"]) == 1
    assert closed["tabs"][0]["id"] != draft
    _write_conversations(tmp_path, runs, None, ())
    saved = json.loads((tmp_path / "conversations.json").read_text(encoding="utf-8"))
    assert saved["conversations"] == []


def test_chat_html_context_usage_sem_uso_ainda() -> None:
    """[chat-do-editor] Context Usage sem conversa: o desenho e a tela têm o estado vazio."""
    for source in (CHAT_HTML, DESIGN):
        assert 'id="contexto-vazio"' in source
        assert "Sem uso ainda" in source
        assert 'id="contexto-resumo"' in source
    body = _function_body(CHAT_HTML, "desenhaContexto")
    assert _tem('getElementById("contexto-vazio").hidden = !!usage', body)
    assert _tem('"contexto-resumo", "contexto-barra", "contexto-partes"', body)
    assert _tem("!usage", body)
