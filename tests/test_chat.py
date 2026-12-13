import json
from pathlib import Path

from workspace_agent.chat import (
    ACCOUNT_URL,
    NOTICE_EMPTY,
    NOTICE_LIMIT,
    SPENDING_URL,
    render_markdown,
    thread_view,
)
from workspace_agent.copy_store import erase, persist_copy, put_account, sign_out
from workspace_agent.domain import AgentGone, Catalog, Folder, KeyGate, KeyRecord, LocalRun, RunLine
from workspace_agent.runs import RunRequest, Runs
from workspace_agent.sdk_run import SdkPort, lines_from_message
from test_run import _Port, _home, _token, _up

ROOT = Path(__file__).resolve().parents[1]
CHAT_HTML = (ROOT / "editor-extension" / "chat.html").read_text(encoding="utf-8")
EXTENSION = (ROOT / "editor-extension" / "extension.js").read_text(encoding="utf-8")
HTTP = (ROOT / "src" / "workspace_agent" / "http.py").read_text(encoding="utf-8")
SHELL = json.loads((ROOT / "editor-extension" / "shell.json").read_text(encoding="utf-8"))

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


def _runs(account: str = "pessoal") -> tuple[Runs, _Port, dict[str, str]]:
    holder = {"account": account}
    port = _Port()
    catalog = Catalog(
        (Folder("repo", "/tmp/repo"), Folder("outra", "/tmp/outra")),
        "repo",
    )
    runs = Runs(
        catalog,
        KeyGate(KeyRecord("Ana", None)),
        lambda: "chave-de-teste-abcdef",
        lambda _path: True,
        port,
        lambda: "auto",
    )
    runs.read_account = lambda: holder["account"]
    return runs, port, holder


def _hold(runs: Runs, agent_id: str, folder: str, account: str, text: str, status: str = "finished") -> LocalRun:
    item = LocalRun(agent_id, "run-1", status, folder, account)
    item.title = text[:48]
    item.lines.append(RunLine("user", text=text))
    runs.board.hold(item)
    if item.tab_open:
        runs._focus[(folder, account)] = agent_id
    return item


def test_plus_stays_before_history() -> None:
    assert CHAT_HTML.find('class="chat-plus"') < CHAT_HTML.find('aria-label="Histórico"')
    assert "Nenhum chat aberto nesta pasta e nesta conta." in CHAT_HTML


def test_mode_menu_changes_the_button() -> None:
    assert 'data-mode="Agente"' in CHAT_HTML
    assert 'data-mode="Plan"' in CHAT_HTML
    assert 'data-mode="Debug"' in CHAT_HTML
    assert 'data-mode="Ask"' in CHAT_HTML
    runs, _port, _holder = _runs()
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
    runs, port, _holder = _runs()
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


def test_other_models_switch_to_composer_and_dismiss_keeps_it() -> None:
    runs, _port, _holder = _runs()
    _hold(runs, "agent-1", "repo", "pessoal", "um fio")
    runs.read_model = lambda: "grok-4.7"
    runs.read_period = lambda: {"limited": True, "other": 100, "auto": 10}
    runs.read_models = lambda: [_Composer(), _Named()]
    document = runs.editor_document()
    assert document["modelId"] == "composer-2.5"
    assert document["notice"]["text"] == NOTICE_LIMIT
    assert document["notice"]["href"] == SPENDING_URL
    assert document["notice"]["link"] == "Mais uso"
    assert "margin: 0 14px 8px" in CHAT_HTML
    assert "margin: 0 14px 14px" in CHAT_HTML
    hidden = runs.editor_act({"action": "dismiss"})
    assert hidden["notice"] is None
    assert hidden["modelId"] == "composer-2.5"
    again = runs.editor_act({"action": "model", "id": "grok-4.7"})
    assert again["notice"]["text"] == NOTICE_LIMIT
    assert again["modelId"] == "composer-2.5"


def test_named_model_does_not_start_when_both_pockets_are_empty() -> None:
    runs, port, _holder = _runs()
    runs.read_model = lambda: "grok-4.7"
    runs.read_period = lambda: {"limited": True, "other": 100, "auto": 100}
    outcome = runs.create("repo", "um prompt")
    document = runs.editor_document()
    assert outcome.status == 403
    assert NOTICE_EMPTY in outcome.body
    assert port.opened == []
    assert document["notice"]["href"] == ACCOUNT_URL


def test_auto_still_starts_when_both_pockets_are_empty() -> None:
    runs, port, _holder = _runs()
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
    runs, _port, _holder = _runs()
    _hold(runs, "agent-1", "repo", "pessoal", "um fio " * 200)
    runs.read_models = lambda: [_Named()]
    runs._model_override = {"id": "grok-4.7", "params": [{"id": "effort", "value": "medium"}]}
    document = runs.editor_document()
    usage = document["contextUsage"]
    assert usage["percent"] >= 0
    assert usage["parts"]
    assert any(part["id"] == "conversation" for part in usage["parts"])


def test_model_menu_has_search_auto_and_parameters() -> None:
    assert 'placeholder="Buscar modelos..."' in CHAT_HTML
    assert 'id="modelo-home"' in CHAT_HTML
    assert 'id="modelo-panel"' in CHAT_HTML
    assert "posicionaMenuModelo" in CHAT_HTML
    assert "model-side" in CHAT_HTML
    runs, _port, _holder = _runs()
    _hold(runs, "agent-1", "repo", "pessoal", "um fio")
    runs.read_models = lambda: [_Named()]
    runs._model_override = "grok-4.7"
    document = runs.editor_document()
    assert document["search"] == "Buscar modelos..."
    assert document["model"] == "Grok 4.7 Medium"
    assert any(item["id"] == "auto" for item in document["models"])
    marked = next(item for item in document["models"] if item["on"])
    assert marked["displayName"] == "Grok 4.7"
    assert marked["parameters"][0]["displayName"] == "Esforço"
    assert marked["parameters"][0]["value"] == "medium"
    assert marked["parameters"][0]["displayValue"] == "Medium"
    assert marked["parameters"][0]["kind"] == "menu"


def test_second_agent_is_refused_while_a_run_is_going(tmp_path: Path) -> None:
    port = _Port()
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
            "/runs",
            secret,
            {"folder": "repo", "prompt": "outro agente"},
        )
    finally:
        stop_quietly(running)
    assert status == 409
    assert "Já existe uma run." in body
    assert len(port.opened) == 1


def test_closed_tab_reopens_with_the_thread() -> None:
    runs, _port, _holder = _runs()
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


def test_close_keeps_the_thread_without_the_key(tmp_path: Path) -> None:
    key = "chave-da-conta-abcdef"
    runs, _port, _holder = _runs()
    item = _hold(runs, "agent-1", "repo", "pessoal", f"texto {key} fim")
    item.lines.append(RunLine("assistant", text="resposta"))
    persist_copy(tmp_path, runs, (key,), "pessoal")
    stored = (tmp_path / "conversations.json").read_text(encoding="utf-8")
    assert "agent-1" in stored
    assert "repo" in stored
    assert "pessoal" in stored
    assert "resposta" in stored
    assert key not in stored
    assert "secret" not in stored
    assert not (tmp_path / "editor" / "conversations.json").exists()


def test_each_account_and_folder_has_its_own_client() -> None:
    port = SdkPort()
    seen: list[tuple[str, str]] = []
    port._ensure_slot = lambda slot: seen.append(slot)  # type: ignore[method-assign]

    def invoke(coro: object) -> tuple[str, str]:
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
    (tmp_path / "conversations.json").write_text(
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
    runs, _port, _holder = _runs()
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


def test_folder_switch_keeps_the_other_conversations() -> None:
    runs, _port, _holder = _runs()
    _hold(runs, "agent-repo", "repo", "pessoal", "da repo")
    _hold(runs, "agent-outra", "outra", "pessoal", "da outra")
    runs.catalog.select("outra")
    document = runs.editor_document()
    assert [item["id"] for item in document["tabs"]] == ["agent-outra"]
    assert any(item.agent_id == "agent-repo" for item in runs.board.listed())


def test_account_switch_keeps_the_other_signed_in() -> None:
    runs, _port, holder = _runs("pessoal")
    _hold(runs, "agent-pessoal", "repo", "pessoal", "da pessoal")
    _hold(runs, "agent-empresa", "repo", "empresa", "da empresa")
    holder["account"] = "empresa"
    document = runs.editor_document()
    assert [item["id"] for item in document["tabs"]] == ["agent-empresa"]
    assert any(item.account == "pessoal" for item in runs.board.listed())


def test_account_switch_refreshes_chat_ui() -> None:
    assert "accountSwitch" in EXTENSION
    assert "chatHost" in EXTENSION
    assert "Trocando conta" in CHAT_HTML
    assert "chat-loading" in CHAT_HTML
    assert "_CHAT_SCOPE_ACTIONS" in HTTP
    assert "_chat_mark" in HTTP


def test_new_chat_belongs_to_the_current_folder_and_account() -> None:
    runs, _port, _holder = _runs("pessoal")
    document = runs.editor_act({"action": "new"})
    opened = document["tabs"][-1]
    assert opened["folder"] == "repo"
    assert opened["account"] == "pessoal"


def test_sign_out_leaves_threads_and_relogin_brings_them_back(tmp_path: Path) -> None:
    put_account(tmp_path / "accounts.json", "pessoal", "Ana", None, "chave-pessoal-123456")
    put_account(tmp_path / "accounts.json", "empresa", "Bia", None, "chave-empresa-123456", active=False)
    runs, _port, holder = _runs("pessoal")
    _hold(runs, "agent-pessoal", "repo", "pessoal", "fio pessoal")
    _hold(runs, "agent-empresa", "repo", "empresa", "fio empresa")
    sign_out(tmp_path, "pessoal")
    holder["account"] = "empresa"
    document = runs.editor_document()
    assert [item["id"] for item in document["tabs"]] == ["agent-empresa"]
    persist_copy(tmp_path, runs, ("chave-pessoal-123456", "chave-empresa-123456"), "empresa")
    stored = (tmp_path / "conversations.json").read_text(encoding="utf-8")
    assert "agent-pessoal" in stored
    assert "agent-empresa" in stored
    assert "chave-pessoal-123456" not in stored
    holder["account"] = "pessoal"
    again = runs.editor_document()
    assert any(item["id"] == "agent-pessoal" for item in again["tabs"])


def test_erase_removes_only_that_account(tmp_path: Path) -> None:
    put_account(tmp_path / "accounts.json", "pessoal", "Ana", None, "chave-pessoal-123456")
    put_account(tmp_path / "accounts.json", "empresa", "Bia", None, "chave-empresa-123456", active=False)
    runs, _port, holder = _runs("pessoal")
    _hold(runs, "agent-pessoal", "repo", "pessoal", "fio pessoal")
    _hold(runs, "agent-empresa", "repo", "empresa", "fio empresa")
    erase(tmp_path, "pessoal")
    runs.drop_account("pessoal")
    holder["account"] = "empresa"
    persist_copy(tmp_path, runs, ("chave-pessoal-123456", "chave-empresa-123456"), "empresa")
    stored = json.loads((tmp_path / "conversations.json").read_text(encoding="utf-8"))
    assert [item["account"] for item in stored["conversations"]] == ["empresa"]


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
    from workspace_agent.copy_store import _write_conversations

    runs, _port, _holder = _runs()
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
