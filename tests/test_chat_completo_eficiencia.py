"""`chat-completo`, fase 3 (B): eficiência do servidor, sem SDK e sem rede.

Medidores (3.1/3.17), E/S do documento fora da trava (3.2/3.3), cache por linha (3.4/3.5), coalescer no long-poll
(3.6/3.7), topo só com o que mudou (3.8–3.10) e gravação por conversa (3.11–3.16).
"""

from __future__ import annotations

import errno
import json
import logging
import os
import shutil
import subprocess
import threading
import time
from collections.abc import Callable
from pathlib import Path
from types import SimpleNamespace

import pytest

from conftest import saved_text
from test_chat import _hold, _runs
from test_melhorias import _streaming_runs, _waiter
from workspace_agent.agent import chat
from workspace_agent.agent.chat import TOP_FIELDS, LineCache, render_markdown, thread_view
from workspace_agent.core import copy_store
from workspace_agent.core.copy_store import (
    ConversationWriter,
    conversation_file,
    read_conversations,
    write_conversations,
)
from workspace_agent.agent.context_sources import SOURCES_TTL
from workspace_agent.agent.runs import Runs
from workspace_agent.core.domain import RunLine
from workspace_agent.space.http import Listener

ROOT = Path(__file__).resolve().parents[1]
EXTENSION = ROOT / "editor-extension" / "extension.js"
KEY = "chave-de-teste-abcdef"


def _until(check: Callable[[], bool], timeout: float = 3.0) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if check():
            return True
        time.sleep(0.01)
    return check()


class _Meter:
    """Conta as renderizações de markdown (`chat._blocks`) e as peças refeitas (`_user_row`, `_activity_box`).

    As três são chamadas por nome dentro de `chat`: o monkeypatch as alcança.
    """

    def __init__(self, monkeypatch: pytest.MonkeyPatch) -> None:
        self.calls = 0
        self.pieces = 0
        for name, counter in (("_blocks", "calls"), ("_user_row", "pieces"), ("_activity_box", "pieces")):
            monkeypatch.setattr(chat, name, self._count(getattr(chat, name), counter))
        render_markdown.cache_clear()

    def _count(self, real: Callable[..., str], counter: str) -> Callable[..., str]:
        def counted(*args: object) -> str:
            setattr(self, counter, getattr(self, counter) + 1)
            return real(*args)

        return counted

    def reset(self) -> None:
        self.calls = 0
        self.pieces = 0


def _fio(pairs: int = 10, live: str | None = "chegando") -> list[RunLine]:
    lines: list[RunLine] = []
    for index in range(pairs):
        lines.append(RunLine("user", text=f"pedido {index}"))
        lines.append(RunLine("tool", name="read", text=f"src/a{index}.py", state="completed"))
        lines.append(RunLine("assistant", text=f"**resposta {index}** com `codigo` e\n\n- item"))
        lines.append(RunLine("status", state="finished"))
    lines.append(RunLine("user", text="mais um"))
    if live is not None:
        lines.append(RunLine("assistant", text=live))
    return lines


# -- 3.4/3.5: cache por linha ----------------------------------------------------------------------------


def test_cache_um_delta_refaz_uma_linha(monkeypatch: pytest.MonkeyPatch) -> None:
    meter = _Meter(monkeypatch)
    cache = LineCache()
    lines = _fio()
    first = thread_view(lines, "running", line_cache=cache)["blocks"]
    meter.reset()
    lines[-1].text += " mais texto"
    second = thread_view(lines, "running", line_cache=cache)["blocks"]
    # Só a bolha que chega volta ao markdown; as fechadas vêm do cache, como o mesmo objeto.
    assert meter.calls == 1 and meter.pieces == 0
    changed = [index for index, (a, b) in enumerate(zip(first, second)) if a != b]  # type: ignore[arg-type]
    assert changed == [len(second) - 2]  # type: ignore[arg-type]
    # Antes da bolha viva, tudo é o mesmo objeto; o último bloco é o rodapé «Trabalhando».
    assert all(a is b for a, b in zip(first[:-2], second[:-2]))  # type: ignore[index]


def test_cache_vista_igual_a_sem_cache() -> None:
    lines = [
        RunLine("user", text="primeiro https://exemplo.com"),
        RunLine("user", text="desvio", state="steer"),
        RunLine("user", text="depois", state="queued", extra={"followup": True}),
        RunLine("thinking", text="pensando", extra={"ms": 2100}),
        RunLine("tool", name="read", text="a.py", state="completed"),
        RunLine("tool", name="edit", text="b.py", state="running", extra={"added": 2, "removed": 1}),
        RunLine("assistant", text="# Título\n\n```py\nx = 1\n```"),
        RunLine("plan", text="plano", name="Plano", extra={"tasks": [{"text": "a", "state": "pending"}]}),
        RunLine("todos", extra={"todos": [{"text": "a", "state": "done"}]}),
        RunLine("question", text="qual?", extra={"options": ["x", "y"]}),
        RunLine("question", text="feita", state="answered", extra={"chosen": "x"}),
        RunLine("image", text="figura", extra={"path": "/tmp/x.png"}),
        RunLine("status", text="", state="queue_dropped"),
        RunLine("summary", text="resumo"),
        RunLine("user", text="último"),
    ]
    url = lambda path: f"http://x/{path}"  # noqa: E731
    for status in ("running", "finished"):
        plain = thread_view(lines, status, image_url=url, line_cache=None)
        cache = LineCache()
        cold = thread_view(lines, status, image_url=url, line_cache=cache)
        warm = thread_view(lines, status, image_url=url, line_cache=cache)
        for view in (cold, warm):
            assert view["blocks"] == plain["blocks"]
            assert view["html"] == plain["html"]
            assert view["steps"] == plain["steps"]


def test_cache_texto_parcial_nao_fica_guardado(monkeypatch: pytest.MonkeyPatch) -> None:
    _Meter(monkeypatch)
    cache = LineCache()
    lines = _fio(pairs=2, live="")
    thread_view(lines, "running", line_cache=cache)
    size, markdown = len(cache), render_markdown.cache_info().currsize
    for index in range(50):
        lines[-1].text += f"delta {index} "
        thread_view(lines, "running", line_cache=cache)
    assert len(cache) == size
    assert render_markdown.cache_info().currsize == markdown
    lines.append(RunLine("status", state="finished"))
    thread_view(lines, "finished", line_cache=cache)
    # Fechada, a bolha entra uma vez (e a vista sem run em curso perde o rodapé «Trabalhando»).
    assert len(cache) == size + 1


def test_cache_grupo_muda_so_com_current_ou_itens() -> None:
    cache = LineCache()
    lines = [RunLine("user", text="oi"), RunLine("tool", name="read", text="a.py", state="")]
    running = thread_view(lines, "running", line_cache=cache)["blocks"]
    idle = thread_view(lines, "finished", line_cache=cache)["blocks"]
    assert running[1] != idle[1]  # type: ignore[index]
    hits = cache.hits
    again = thread_view(lines, "finished", line_cache=cache)["blocks"]
    assert again[1] is idle[1] and cache.hits > hits  # type: ignore[index]


def test_cache_linha_user_leva_o_indice() -> None:
    cache = LineCache()
    one = thread_view([RunLine("user", text="igual")], "finished", line_cache=cache)["blocks"]
    two = thread_view([RunLine("user", text="outro"), RunLine("user", text="igual")], "finished", line_cache=cache)["blocks"]
    assert 'data-line="0"' in one[0]  # type: ignore[index]
    assert 'data-line="1"' in two[1]  # type: ignore[index]


# -- 3.6/3.7: coalescer no chat_wait ---------------------------------------------------------------------


def _counted_waiter(runs: Runs) -> tuple[Callable[..., dict[str, object]], list[int]]:
    from types import SimpleNamespace

    calls = [0]

    def document() -> dict[str, object]:
        calls[0] += 1
        return runs.editor_document()

    holder = SimpleNamespace(_lock=threading.Lock(), chat_runs=runs, CHAT_WAIT=5.0, chat_document=document)
    holder.chat_payload = lambda doc, since, agent: Listener.chat_payload(holder, doc, since, agent)  # type: ignore[arg-type]
    return (lambda since, agent, wait: Listener.chat_wait(holder, since, agent, wait)), calls  # type: ignore[arg-type]


def test_chat_wait_coalesce_k_mudancas_um_documento() -> None:
    runs, port = _streaming_runs()
    wait, calls = _counted_waiter(runs)
    rev = str(wait("", "", False)["rev"])

    def burst() -> None:
        time.sleep(0.05)
        for index in range(10):
            port.inbox.append(RunLine("assistant", text=f"p{index} ", delta=True))
            runs.changes.bump()
            time.sleep(0.002)

    calls[0] = 0
    threading.Thread(target=burst).start()
    answer = wait(rev, "agent-1", True)
    # Entrada + uma montagem depois da janela; o patch traz os dez deltas.
    assert calls[0] == 2
    joined = "".join(answer["patch"]["blocks"])  # type: ignore[index]
    assert all(f"p{index}" in joined for index in range(10))


def test_chat_wait_latencia_ate_a_janela() -> None:
    runs, port = _streaming_runs()
    wait = _waiter(runs)
    rev = str(wait("", "", False)["rev"])  # type: ignore[operator]

    def later() -> None:
        port.inbox.append(RunLine("assistant", text="novo", delta=True))
        runs.changes.bump()

    timer = threading.Timer(0.02, later)
    timer.start()
    started = time.monotonic()
    wait(rev, "agent-1", True)  # type: ignore[operator]
    elapsed = time.monotonic() - started
    assert 0.02 + Listener.CHAT_COALESCE * 0.8 <= elapsed < 0.02 + Listener.CHAT_COALESCE + 0.25


def test_chat_wait_cliente_atrasado_sem_janela() -> None:
    runs, port = _streaming_runs()
    wait = _waiter(runs)
    rev = str(wait("", "", False)["rev"])  # type: ignore[operator]
    port.inbox.append(RunLine("assistant", text="novo", delta=True))
    runs.editor_document()
    started = time.monotonic()
    answer = wait(rev, "agent-1", True)  # type: ignore[operator]
    assert time.monotonic() - started < Listener.CHAT_COALESCE
    assert "novo" in "".join(answer["patch"]["blocks"])  # type: ignore[index]


def test_gravador_acorda_por_cada_bump_sem_janela() -> None:
    runs, port = _streaming_runs()
    wait = _waiter(runs)
    rev = str(wait("", "", False)["rev"])  # type: ignore[operator]
    poller = threading.Thread(target=lambda: wait(rev, "agent-1", True))  # type: ignore[operator]
    poller.start()
    time.sleep(0.05)
    seen = runs.changes.count
    woke: list[float] = []

    def writer_side() -> None:
        runs.changes.wait(seen, 1.0)
        woke.append(time.monotonic())

    side = threading.Thread(target=writer_side)
    side.start()
    time.sleep(0.02)
    port.inbox.append(RunLine("assistant", text="novo", delta=True))
    bumped = time.monotonic()
    runs.changes.bump()
    side.join(1)
    poller.join(6)
    # Quem dorme a janela é o long-poll; o `Changes` acorda os outros na hora.
    assert woke and woke[0] - bumped < 0.03


def test_duas_acordadas_do_chat_wait_nao_se_atropelam() -> None:
    runs, port = _streaming_runs()
    wait = _waiter(runs)
    rev = str(wait("", "", False)["rev"])  # type: ignore[operator]
    answers: list[dict[str, object]] = []
    threads = [threading.Thread(target=lambda: answers.append(wait(rev, "agent-1", True))) for _ in range(2)]  # type: ignore[operator]
    for thread in threads:
        thread.start()
    time.sleep(0.05)
    port.inbox.append(RunLine("assistant", text="junto", delta=True))
    runs.changes.bump()
    for thread in threads:
        thread.join(3)
    assert len(answers) == 2
    assert all("junto" in "".join(item["patch"]["blocks"]) for item in answers)  # type: ignore[index]


# -- 3.2/3.3: E/S de editor_document fora da trava -------------------------------------------------------


def _two_conversations() -> Runs:
    runs, _port = _runs()
    _hold(runs, "agent-1", "repo", "pessoal", "primeira")
    _hold(runs, "agent-2", "repo", "pessoal", "segunda", status="running")
    runs.tabs.focus[("repo", "pessoal")] = "agent-1"
    return runs


def _hanging(runs: Runs, attribute: str) -> tuple[threading.Event, threading.Event]:
    entered, release = threading.Event(), threading.Event()
    real = getattr(runs, attribute)

    def hang(*args: object) -> object:
        entered.set()
        release.wait(5)
        return real(*args)

    setattr(runs, attribute, hang)
    return entered, release


@pytest.mark.parametrize("attribute", ["read_models", "context_bits", "skills_for", "read_model"])
def test_leitura_pendurada_nao_trava_cancelar(attribute: str) -> None:
    runs = _two_conversations()
    entered, release = _hanging(runs, attribute)
    reader = threading.Thread(target=runs.editor_document)
    reader.start()
    try:
        assert entered.wait(2)
        started = time.monotonic()
        assert runs.cancel("agent-2", "run-1").status == 200
        assert time.monotonic() - started < 1.0
        assert reader.is_alive()
    finally:
        release.set()
        reader.join(5)


def test_read_models_com_rede_pendurada_nao_trava_o_envio_noutra_aba() -> None:
    runs = _two_conversations()
    runs.cancel("agent-2", "run-1")
    entered, release = threading.Event(), threading.Event()
    network = {"stuck": False}

    def network_list() -> list[object]:
        # Um leitor de modelos que um dia vai à rede e pendura.
        if network["stuck"]:
            entered.set()
            release.wait(5)
        return []

    now = [0.0]
    runs.clock = lambda: now[0]
    runs.read_models = network_list
    runs.editor_document()
    network["stuck"] = True
    now[0] += SOURCES_TTL + 1
    reader = threading.Thread(target=runs.editor_document)
    reader.start()
    try:
        assert entered.wait(2)
        started = time.monotonic()
        outcome: list[int] = []
        sender = threading.Thread(target=lambda: outcome.append(runs.send("agent-2", "oi").status))
        sender.start()
        sender.join(1.0)
        assert outcome and time.monotonic() - started < 1.0
    finally:
        release.set()
        reader.join(5)


def test_editor_document_nao_faz_es_com_a_trava() -> None:
    runs = _two_conversations()
    owned: list[bool] = []

    def watch(real: Callable[..., object]) -> Callable[..., object]:
        def wrapped(*args: object) -> object:
            owned.append(runs.state.lock._lock._is_owned())  # type: ignore[attr-defined]
            return real(*args)

        return wrapped

    for attribute in ("read_models", "context_bits", "read_model", "skills_for", "read_period", "is_dir"):
        setattr(runs, attribute, watch(getattr(runs, attribute)))
    runs.editor_document()
    runs.editor_act({"action": "select", "id": "agent-1"})
    assert owned and not any(owned)


def test_duas_leituras_de_editor_document_simultaneas() -> None:
    runs = _two_conversations()
    reads = [0]

    def slow() -> list[object]:
        reads[0] += 1
        time.sleep(0.05)
        return []

    runs.read_models = slow
    documents: list[dict[str, object]] = []
    threads = [threading.Thread(target=lambda: documents.append(runs.editor_document())) for _ in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(3)
    assert len(documents) == 2 and reads[0] <= 2
    assert documents[0]["slash"] == documents[1]["slash"]
    before = reads[0]
    runs.editor_document()
    assert reads[0] == before


def test_fontes_invalidam_por_acao_e_por_prazo() -> None:
    runs = _two_conversations()
    now = [100.0]
    runs.clock = lambda: now[0]
    reads = [0]

    def counted() -> list[object]:
        reads[0] += 1
        return []

    runs.read_models = counted
    runs.editor_document()
    runs.editor_document()
    assert reads[0] == 1
    runs.invalidate_sources()
    runs.editor_document()
    assert reads[0] == 2
    now[0] += SOURCES_TTL + 0.1
    runs.editor_document()
    assert _until(lambda: reads[0] == 3)  # vencida: relê em segundo plano
    runs.editor_act({"action": "model", "id": "auto"})
    assert reads[0] == 4


def test_acao_com_fontes_vencidas_nao_espera_a_releitura(monkeypatch: pytest.MonkeyPatch) -> None:
    runs = _two_conversations()
    now = [100.0]
    runs.clock = lambda: now[0]
    runs.editor_document()
    reads = [0]

    def slow(_roots: object) -> list[object]:
        reads[0] += 1
        time.sleep(1.0)
        return [SimpleNamespace(name="/novo", label="Novo")]

    monkeypatch.setattr("workspace_agent.agent.context_sources.listed_commands", slow)
    now[0] += SOURCES_TTL + 0.1
    started = time.monotonic()
    opened = runs.editor_act({"action": "new"})
    assert time.monotonic() - started < 0.3
    started = time.monotonic()
    runs.editor_act({"action": "close", "id": opened["focused"]})
    assert time.monotonic() - started < 0.3
    seen = runs.changes.count
    assert runs.changes.wait(seen, 3.0) != seen  # a releitura acorda o chat
    assert "/novo" in [item["name"] for item in runs.editor_document()["slash"]]  # type: ignore[attr-defined]
    assert reads[0] == 1


def test_invalidar_durante_a_leitura_nao_guarda_o_velho() -> None:
    runs = _two_conversations()
    entered, release = threading.Event(), threading.Event()
    lists = {"now": ["velho"]}

    def models() -> list[object]:
        seen = list(lists["now"])
        if seen == ["velho"]:
            entered.set()
            release.wait(5)
        return seen

    runs.read_models = models
    reader = threading.Thread(target=runs.editor_document)
    reader.start()
    assert entered.wait(2)
    lists["now"] = ["novo"]
    runs.invalidate_sources()
    release.set()
    reader.join(5)
    assert runs.sources.read()["models"] == ["novo"]


def test_editor_act_devolve_o_estado_pos_acao() -> None:
    runs = _two_conversations()
    document = runs.editor_act({"action": "select", "id": "agent-2"})
    assert document["focused"] == "agent-2"


# -- 3.8/3.9: topo só com o que mudou --------------------------------------------------------------------


def test_payload_so_campos_que_mudaram() -> None:
    runs, port = _streaming_runs()
    wait = _waiter(runs)
    first = wait("", "", False)  # type: ignore[operator]
    assert all(field in first for field in TOP_FIELDS)
    port.inbox.append(RunLine("assistant", text="texto que soma contexto " * 20, delta=True))
    runs.editor_document()
    answer = wait(str(first["rev"]), "agent-1", False)  # type: ignore[operator]
    assert "patch" in answer and "contextUsage" in answer
    assert not {"models", "modes", "slash", "tabs", "history", "search", "placeholder"} & set(answer)


def test_payload_sem_rev_traz_tudo() -> None:
    runs, _port = _streaming_runs()
    wait = _waiter(runs)
    first = wait("", "", False)  # type: ignore[operator]
    for since, agent in (("", "agent-1"), ("outra.1", "agent-1"), (str(first["rev"]), "agent-x")):
        answer = wait(since, agent, False)  # type: ignore[operator]
        assert all(field in answer for field in TOP_FIELDS), (since, agent)


def test_payload_volateis_sempre() -> None:
    runs, _port = _streaming_runs()
    wait = _waiter(runs)
    first = wait("", "", False)  # type: ignore[operator]
    answer = wait(str(first["rev"]), "agent-1", False)  # type: ignore[operator]
    for field in ("working", "header", "sendLabel", "asking", "error", "runError", "notice", "refused", "focused", "rev",
                  "folder", "account", "mode", "model", "modelId"):
        assert field in answer, field
    assert not set(TOP_FIELDS) & set(answer)


def test_payload_troca_de_agente_traz_tudo() -> None:
    runs = _two_conversations()
    wait = _waiter(runs)
    first = wait("", "", False)  # type: ignore[operator]
    runs.editor_act({"action": "select", "id": "agent-2"})
    answer = wait(str(first["rev"]), "agent-1", False)  # type: ignore[operator]
    assert all(field in answer for field in TOP_FIELDS)


# -- 3.10: a extensão preenche o campo ausente -----------------------------------------------------------

PROBE = r"""
const Module = require("module");
const http = require("http");
const seen = { messages: [], requests: [] };
const vscode = {
  StatusBarAlignment: { Left: 1 }, ViewColumn: { One: 1 }, ConfigurationTarget: { Global: 1 },
  Uri: { file: (value) => ({ fsPath: value }), parse: (value) => value }, Range: class {},
  env: { clipboard: { writeText: async () => {} }, openExternal: () => {} },
  workspace: { getConfiguration: () => ({ inspect: () => undefined, update: () => undefined, get: () => undefined }), workspaceFolders: [], name: "" },
  window: {
    tabGroups: { all: [], onDidChangeTabs: () => ({ dispose() {} }), onDidChangeTabGroups: () => ({ dispose() {} }) },
    registerWebviewViewProvider: (id, provider) => { providers[id] = provider; return { dispose() {} }; },
    createWebviewPanel: () => ({ webview: { cspSource: "origem", asWebviewUri: (uri) => uri.fsPath || String(uri), postMessage() {}, onDidReceiveMessage() {} } }),
    createStatusBarItem: () => ({ text: "", show() {}, dispose() {} }),
    showInformationMessage: () => undefined, showErrorMessage: () => undefined, showTextDocument: () => undefined,
  },
  commands: { registerCommand: () => ({ dispose() {} }), executeCommand: () => Promise.resolve() },
};
const providers = {};
const load = Module._load;
Module._load = function (request) {
  if (request === "vscode") return vscode;
  if (request === "child_process") return { spawn: () => ({ unref() {} }) };
  return load.apply(this, arguments);
};
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
const scenario = JSON.parse(process.argv[2]);
let polls = 0;
const server = http.createServer((req, res) => {
  seen.requests.push(req.url);
  res.setHeader("Content-Type", "application/json");
  if (!req.url.includes("wait=1")) return res.end(JSON.stringify(scenario.full));
  polls += 1;
  const next = scenario.polls[polls - 1];
  if (next) return setTimeout(() => res.end(JSON.stringify(next)), 30);
  setTimeout(() => res.end(JSON.stringify(scenario.full)), 400);
});
server.listen(0, "127.0.0.1", async () => {
  process.env.WORKSPACE_AGENT_LISTENER = "http://127.0.0.1:" + server.address().port + "/";
  process.env.WORKSPACE_AGENT_CREDENTIAL = "wsi_probe";
  process.env.WORKSPACE_AGENT_ESPACO = "acme";
  const extension = require(process.argv[1]);
  extension.activate({ subscriptions: [], globalStorageUri: { fsPath: "/tmp/x/User/globalStorage/w" } });
  let receive = null;
  providers["workspaceAgent.chat"].resolveWebviewView({
    visible: true, onDidDispose() {}, onDidChangeVisibility() {},
    webview: { cspSource: "origem", asWebviewUri: (uri) => uri.fsPath || String(uri), options: {}, html: "", postMessage(message) { seen.messages.push(message); }, onDidReceiveMessage(fn) { receive = fn; } },
  });
  await receive({ action: "load" });
  await sleep(300);
  process.stdout.write(JSON.stringify(seen));
  process.exit(0);
});
"""


def _top(**changes: object) -> dict[str, object]:
    base: dict[str, object] = {field: [] for field in TOP_FIELDS}
    base.update({"contextUsage": None, "placeholder": "p", "emptyText": "e", "search": "s"})
    base.update(changes)
    return base


def _extension(scenario: dict[str, object]) -> dict[str, list]:
    node = shutil.which("node")
    if node is None:
        pytest.skip("sem node no PATH")
    env = {key: value for key, value in os.environ.items() if not key.startswith(("WORKSPACE_AGENT_", "FAKE_"))}
    done = subprocess.run(
        [node, "-e", PROBE, str(EXTENSION), json.dumps(scenario)],
        capture_output=True, text=True, timeout=60, check=False, env=env,
    )
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def test_extensao_campo_ausente_mantem_o_anterior() -> None:
    full = {"rev": "e.1", "focused": "a", "blocks": [], "working": False, **_top(models=[{"id": "m1"}], tabs=[{"id": "a"}])}
    patch = {"rev": "e.2", "focused": "a", "working": True, "patch": {"base": "e.1", "from": 0, "blocks": []},
             "contextUsage": {"used": 3}}
    seen = _extension({"full": full, "polls": [patch]})
    documents = [message for message in seen["messages"] if message.get("rev")]
    second = next(message for message in documents if message["rev"] == "e.2")
    assert second["models"] == [{"id": "m1"}] and second["tabs"] == [{"id": "a"}]
    assert second["contextUsage"] == {"used": 3} and second["working"] is True


def test_extensao_campo_ausente_sem_valor_guardado_pede_tudo() -> None:
    lacking = {key: value for key, value in _top().items() if key != "slash"}
    full = {"rev": "e.1", "focused": "a", "blocks": [], "working": False, **lacking}
    patch = {"rev": "e.2", "focused": "a", "working": True, "patch": {"base": "e.1", "from": 0, "blocks": []}}
    seen = _extension({"full": full, "polls": [patch]})
    assert not any(message.get("rev") == "e.2" for message in seen["messages"])
    # O ciclo seguinte vai sem revisão: a escuta devolve o documento inteiro.
    polled = [url for url in seen["requests"] if "wait=1" in url]
    assert len(polled) >= 2 and "rev=&" in polled[1]


# -- 3.11–3.16: gravação por conversa --------------------------------------------------------------------


def _board_runs(*agents: str) -> Runs:
    runs, _port = _runs()
    for agent in agents:
        _hold(runs, agent, "repo", "pessoal", f"pedido de {agent}")
    return runs


class _Bytes:
    """Bytes e caminhos que passam por `copy_store._write_bytes` (todas as gravações das conversas)."""

    def __init__(self, monkeypatch: pytest.MonkeyPatch) -> None:
        self.paths: list[Path] = []
        self.total = 0
        real = copy_store._write_bytes

        def counted(path: Path, raw: bytes, private: bool) -> None:
            self.paths.append(path)
            self.total += len(raw)
            real(path, raw, private)

        monkeypatch.setattr(copy_store, "_write_bytes", counted)


def test_grava_so_a_conversa_alterada(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    runs = _board_runs("a", "b")
    digests: dict[str, str] = {}
    write_conversations(tmp_path, runs, "pessoal", (), digests=digests)
    meter = _Bytes(monkeypatch)
    write_conversations(tmp_path, runs, "pessoal", ())
    baseline = meter.total
    b_time = conversation_file(tmp_path, "b").stat().st_mtime_ns
    meter.paths.clear()
    meter.total = 0
    runs.board.thread("a")[0].text += " e mais"
    assert write_conversations(tmp_path, runs, "pessoal", (), {"a"}, digests) == set()
    # Os metadados não mudaram: nem o índice volta ao disco.
    assert meter.paths == [conversation_file(tmp_path, "a")]
    assert conversation_file(tmp_path, "b").stat().st_mtime_ns == b_time
    assert meter.total < baseline
    # Nada mudou: nenhum byte vai ao disco, nem com o lote inteiro.
    meter.paths.clear()
    write_conversations(tmp_path, runs, "pessoal", (), None, digests)
    assert meter.paths == []


def test_indice_so_depois_dos_arquivos(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    runs = _board_runs("a", "b")
    meter = _Bytes(monkeypatch)
    write_conversations(tmp_path, runs, "pessoal", ())
    assert meter.paths[-1] == tmp_path / "conversations.json"
    index = json.loads((tmp_path / "conversations.json").read_text(encoding="utf-8"))["conversations"]
    assert [item["threadFile"] for item in index] == ["a.json", "b.json"]
    assert all("thread" not in item for item in index)
    # Conversa nova cujo arquivo falhou fica fora do índice nesta rodada.
    _hold(runs, "c", "repo", "pessoal", "terceira")
    real = copy_store._write_bytes

    def failing(path: Path, raw: bytes, private: bool) -> None:
        if path.name == "c.json":
            raise OSError(errno.ENOSPC, "cheio")
        real(path, raw, private)

    monkeypatch.setattr(copy_store, "_write_bytes", failing)
    assert write_conversations(tmp_path, runs, "pessoal", ()) == {"c"}
    assert [item["agentId"] for item in read_conversations(tmp_path / "conversations.json")] == ["a", "b"]


def test_arquivo_antigo_inline_abre_e_converte(tmp_path: Path) -> None:
    stored = tmp_path / "conversations.json"
    stored.write_text(json.dumps({"conversations": [
        {"agentId": "velho", "runId": "r", "folder": "repo", "account": "pessoal", "status": "finished",
         "thread": [{"kind": "user", "text": "antigo"}, {"kind": "assistant", "text": "resposta"}]},
    ]}), encoding="utf-8")
    runs, _port = _runs()
    runs.restore(stored)
    assert [line.text for line in runs.board.thread("velho")] == ["antigo", "resposta"]
    write_conversations(tmp_path, runs, "pessoal", ())
    index = json.loads(stored.read_text(encoding="utf-8"))["conversations"]
    assert index[0]["threadFile"] == "velho.json" and "thread" not in index[0]
    again, _other = _runs()
    again.restore(stored)
    assert [line.text for line in again.board.thread("velho")] == ["antigo", "resposta"]


def test_migracao_interrompida_antes_do_indice(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    stored = tmp_path / "conversations.json"
    old = {"conversations": [
        {"agentId": agent, "runId": "r", "folder": "repo", "account": "pessoal", "status": "finished",
         "thread": [{"kind": "user", "text": f"fio {agent}"}]}
        for agent in ("a", "b")
    ]}
    stored.write_text(json.dumps(old), encoding="utf-8")
    runs, _port = _runs()
    runs.restore(stored)
    real = copy_store._write_bytes

    def no_index(path: Path, raw: bytes, private: bool) -> None:
        if path.name == "conversations.json":
            raise OSError(errno.EIO, "caiu")
        real(path, raw, private)

    monkeypatch.setattr(copy_store, "_write_bytes", no_index)
    with pytest.raises(OSError):
        write_conversations(tmp_path, runs, "pessoal", ())
    assert conversation_file(tmp_path, "a").is_file() and conversation_file(tmp_path, "b").is_file()
    # O índice antigo continua inteiro e lido como antes.
    assert [record["thread"][0]["text"] for record in read_conversations(stored)] == ["fio a", "fio b"]
    monkeypatch.setattr(copy_store, "_write_bytes", real)
    write_conversations(tmp_path, runs, "pessoal", ())
    assert all("threadFile" in record for record in read_conversations(stored, threads=False))


def test_indice_misto_inline_e_arquivo(tmp_path: Path) -> None:
    runs = _board_runs("novo")
    write_conversations(tmp_path, runs, "pessoal", ())
    index = json.loads((tmp_path / "conversations.json").read_text(encoding="utf-8"))
    index["conversations"].append(
        {"agentId": "antigo", "runId": "r", "folder": "repo", "account": "pessoal", "thread": [{"kind": "user", "text": "x"}]}
    )
    (tmp_path / "conversations.json").write_text(json.dumps(index), encoding="utf-8")
    records = {record["agentId"]: record for record in read_conversations(tmp_path / "conversations.json")}
    assert records["novo"]["thread"][0]["text"] == "pedido de novo"
    assert records["antigo"]["thread"][0]["text"] == "x"
    # A conversa só do índice também vai para o arquivo dela na gravação seguinte.
    write_conversations(tmp_path, runs, "pessoal", ())
    assert conversation_file(tmp_path, "antigo").is_file()


def test_arquivo_de_conversa_ausente_abre_vazio_e_continua(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    runs = _board_runs("x")
    write_conversations(tmp_path, runs, "pessoal", ())
    conversation_file(tmp_path, "x").unlink()
    again, port = _runs()
    with caplog.at_level(logging.WARNING):
        again.restore(tmp_path / "conversations.json")
    assert again.board.knows("x") and again.board.thread("x") == []
    assert "pedido de x" not in caplog.text
    assert again.send("x", "continua").status == 201


def test_arquivo_de_conversa_corrompido_vira_dot_corrompido(tmp_path: Path) -> None:
    runs = _board_runs("x")
    write_conversations(tmp_path, runs, "pessoal", ())
    target = conversation_file(tmp_path, "x")
    target.write_text('{"agentId": "x", "thread": [', encoding="utf-8")
    again, _port = _runs()
    again.restore(tmp_path / "conversations.json")
    assert again.board.thread("x") == []
    assert target.with_suffix(".corrompido").is_file()
    write_conversations(tmp_path, again, "pessoal", ())
    assert json.loads(target.read_text(encoding="utf-8"))["agentId"] == "x"


def test_bytes_fora_do_utf8_viram_dot_corrompido(tmp_path: Path) -> None:
    runs = _board_runs("x")
    write_conversations(tmp_path, runs, "pessoal", ())
    target = conversation_file(tmp_path, "x")
    target.write_bytes(b'{"agentId": "x", "thread": ["\xff"]}')
    again, _port = _runs()
    again.restore(tmp_path / "conversations.json")
    assert again.board.thread("x") == [] and target.with_suffix(".corrompido").is_file()


def test_erro_de_leitura_passageiro_nao_apaga_o_fio(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    runs = _board_runs("x", "y")
    write_conversations(tmp_path, runs, "pessoal", ())
    target = conversation_file(tmp_path, "x")
    before = target.read_bytes()
    real = Path.read_bytes

    def denied(self: Path) -> bytes:
        if self == target:
            raise PermissionError(errno.EACCES, "negado")
        return real(self)

    monkeypatch.setattr(Path, "read_bytes", denied)
    again, _port = _runs()
    again.restore(tmp_path / "conversations.json")
    monkeypatch.setattr(Path, "read_bytes", real)
    # A conversa fica fora desta subida; a gravação não substitui o arquivo por um fio vazio.
    assert not again.board.knows("x") and again.board.knows("y")
    write_conversations(tmp_path, again, "pessoal", ())
    assert target.read_bytes() == before
    assert [record["agentId"] for record in read_conversations(tmp_path / "conversations.json")] == ["x", "y"]


def test_nome_do_arquivo_nao_escapa_da_pasta(tmp_path: Path) -> None:
    for agent in ("../fora", "a/b", "c:d", ".oculto", "z" * 300):
        target = conversation_file(tmp_path, agent)
        assert target.parent == tmp_path / "conversations"
        assert target.name.startswith("x-") and target.name.endswith(".json")
    assert conversation_file(tmp_path, "agent-1.v2").name == "agent-1.v2.json"


def test_conversa_sem_segredo_em_nenhum_arquivo(tmp_path: Path) -> None:
    runs, _port = _runs()
    item = _hold(runs, "a", "repo", "pessoal", f"colei {KEY} e o segredo-do-celular")
    item.lines.append(RunLine("assistant", text=f"vi {KEY}"))
    item.lines.append(RunLine("tool", name="shell", text="x", extra={"token": "tok-1", "cmd": f"echo {KEY}"}))
    write_conversations(tmp_path, runs, "pessoal", (KEY, "segredo-do-celular"))
    text = saved_text(tmp_path)
    assert KEY not in text and "segredo-do-celular" not in text and "tok-1" not in text
    index = (tmp_path / "conversations.json").read_text(encoding="utf-8")
    assert '"account": "pessoal"' in index and '"thread"' not in index and "vi " not in index
    assert "vi " in conversation_file(tmp_path, "a").read_text(encoding="utf-8")


def test_editar_apaga_o_arquivo_do_agente_aposentado(tmp_path: Path) -> None:
    runs = _board_runs("velho", "outro")
    write_conversations(tmp_path, runs, "pessoal", ())
    runs.retired.add("velho")
    write_conversations(tmp_path, runs, "pessoal", ())
    assert not conversation_file(tmp_path, "velho").exists()
    assert [record["agentId"] for record in read_conversations(tmp_path / "conversations.json", threads=False)] == ["outro"]


def test_historico_aba_fechada_volta_com_o_fio(tmp_path: Path) -> None:
    runs = _board_runs("a")
    runs.board.get("a", "run-1").tab_open = False  # type: ignore[union-attr]
    write_conversations(tmp_path, runs, "pessoal", ())
    again, _port = _runs()
    again.restore(tmp_path / "conversations.json")
    document = again.editor_document()
    assert "a" in [item["id"] for item in document["history"]]
    again.editor_act({"action": "open", "id": "a"})
    assert "pedido de a" in again.editor_document()["threadHtml"]


def test_leitores_de_metadados_nao_abrem_o_fio(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """O guia e o Início leem só o índice (`threads=False`); `Runs.restore` resolve o fio (os testes acima)."""
    runs = _board_runs("a")
    write_conversations(tmp_path, runs, "pessoal", ())
    opened: list[str] = []
    real = Path.read_text

    def spy(self: Path, *args: object, **kwargs: object) -> str:
        opened.append(self.name)
        return real(self, *args, **kwargs)  # type: ignore[arg-type]

    monkeypatch.setattr(Path, "read_text", spy)
    records = read_conversations(tmp_path / "conversations.json", threads=False)
    assert records[0]["agentId"] == "a" and "thread" not in records[0]
    assert opened == ["conversations.json"]


def test_falha_de_disco_mantem_dirty_e_regrava(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture) -> None:
    runs = _board_runs("a", "b")
    digests: dict[str, str] = {}
    writer = ConversationWriter(
        lambda: None,
        runs.changes,
        interval=0.05,
        write_some=lambda batch: write_conversations(tmp_path, runs, "pessoal", ("segredo",), batch, digests),
    )
    real = os.replace
    failing = {"on": True}

    def flaky(source: object, target: object) -> None:
        if failing["on"] and str(target).endswith("a.json"):
            raise OSError(errno.ENOSPC, "pedido de a")
        real(source, target)  # type: ignore[arg-type]

    monkeypatch.setattr(os, "replace", flaky)
    with caplog.at_level(logging.WARNING):
        writer.flush()
    assert conversation_file(tmp_path, "b").is_file() and not conversation_file(tmp_path, "a").is_file()
    assert writer._dirty == {"a"} and writer._marked.is_set()
    assert "pedido de a" not in caplog.text and "OSError" in caplog.text
    failing["on"] = False
    writer.flush("b")
    assert conversation_file(tmp_path, "a").is_file() and writer._dirty == set()


def test_queda_o_arquivo_da_conversa_ja_tem_o_texto(tmp_path: Path) -> None:
    runs, port = _streaming_runs()
    digests: dict[str, str] = {}
    writer = ConversationWriter(
        lambda: None,
        runs.changes,
        interval=0.05,
        write_some=lambda batch: write_conversations(tmp_path, runs, "pessoal", (), batch, digests),
    )
    runs.on_lines = writer.mark
    runs.on_settled = writer.settled
    writer.start()
    try:
        port.inbox.append(RunLine("assistant", text="texto que já está no disco", delta=True))
        runs.editor_document()
        assert _until(lambda: "texto que já está no disco" in saved_text(tmp_path))
    finally:
        writer.stop()


def test_on_settled_nao_grava_com_a_trava(tmp_path: Path) -> None:
    runs = _two_conversations()
    entered, release = threading.Event(), threading.Event()

    def stuck(batch: set[str] | None) -> set[str]:
        entered.set()
        release.wait(5)
        return set()

    writer = ConversationWriter(lambda: None, runs.changes, interval=0.05, write_some=stuck)
    runs.on_settled = writer.settled
    runs.on_lines = writer.mark
    writer.start()
    try:
        started = time.monotonic()
        assert runs.cancel("agent-2", "run-1").status == 200
        assert entered.wait(2)
        runs.editor_document()
        assert runs.editor_act({"action": "select", "id": "agent-2"})["focused"] == "agent-2"
        assert time.monotonic() - started < 1.0
    finally:
        release.set()
        writer.stop()


def test_duas_gravacoes_de_conversas_diferentes_simultaneas(tmp_path: Path) -> None:
    runs = _board_runs("a", "b")
    digests: dict[str, str] = {}
    writer = ConversationWriter(
        lambda: None,
        runs.changes,
        write_some=lambda batch: write_conversations(tmp_path, runs, "pessoal", (), batch, digests),
    )
    writer.flush()
    threads = [threading.Thread(target=writer.flush, args=(agent,)) for agent in ("a", "b")]
    for thread in threads:
        thread.start()
    writer.mark("a")
    for thread in threads:
        thread.join(3)
    records = read_conversations(tmp_path / "conversations.json")
    assert {record["agentId"] for record in records} == {"a", "b"}
    assert all(record["thread"] for record in records)
    assert not list((tmp_path / "conversations").glob("*.tmp"))


def test_gravador_x_restore_nunca_ve_indice_sem_arquivo(tmp_path: Path) -> None:
    runs = _board_runs("a")
    digests: dict[str, str] = {}
    stop = threading.Event()
    problems: list[str] = []

    def writer_side() -> None:
        for index in range(120):
            if index % 10 == 0:
                _hold(runs, f"n{index}", "repo", "pessoal", f"nova {index}")
            runs.board.thread("a")[0].text += "."
            write_conversations(tmp_path, runs, "pessoal", (), None, digests)
        stop.set()

    def reader_side() -> None:
        while not stop.is_set():
            for record in read_conversations(tmp_path / "conversations.json", threads=False):
                if "threadFile" in record and not conversation_file(tmp_path, str(record["agentId"])).is_file():
                    problems.append(str(record["agentId"]))

    threads = [threading.Thread(target=writer_side), threading.Thread(target=reader_side)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(30)
    assert problems == []


def test_apagar_espaco_remove_a_pasta_de_conversas(tmp_path: Path) -> None:
    runs = _board_runs("a")
    write_conversations(tmp_path / "espaco", runs, "pessoal", ())
    assert (tmp_path / "espaco" / "conversations").is_dir()
    # O Início apaga o espaço com `shutil.rmtree(space_dir(...))` (`lobby.py`): a pasta nova vai junto.
    shutil.rmtree(tmp_path / "espaco")
    assert not (tmp_path / "espaco" / "conversations").exists()


# -- 3.1/3.17: medidores ---------------------------------------------------------------------------------


def test_medidores_antes_depois(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    """Os números da fase: o «antes» é a mesma medida com o caminho antigo (sem cache, documento inteiro, tudo)."""
    meter = _Meter(monkeypatch)
    lines = _fio(pairs=50)
    thread_view(lines, "running", line_cache=None)
    meter.reset()
    lines[-1].text += " delta"
    thread_view(lines, "running", line_cache=None)
    before_pieces = meter.calls + meter.pieces
    cache = LineCache()
    thread_view(lines, "running", line_cache=cache)
    meter.reset()
    lines[-1].text += " delta"
    thread_view(lines, "running", line_cache=cache)
    after_pieces = meter.calls + meter.pieces

    runs, port = _streaming_runs()
    wait, _calls = _counted_waiter(runs)
    first = wait("", "", False)
    full_bytes = len(json.dumps(first, ensure_ascii=False))
    port.inbox.append(RunLine("assistant", text="x" * 40, delta=True))
    runs.editor_document()
    lean_bytes = len(json.dumps(wait(str(first["rev"]), "agent-1", False), ensure_ascii=False))

    before_documents = _documents_for_burst(monkeypatch, 0.0)
    after_documents = _documents_for_burst(monkeypatch, 0.06)

    board = _board_runs("a", "b", "c")
    for agent in ("a", "b", "c"):
        item = board.board.get(agent, "run-1")
        for index in range(60):
            item.lines.append(RunLine("assistant", text=f"{agent} resposta {index} " * 5))  # type: ignore[union-attr]
    digests: dict[str, str] = {}
    write_conversations(tmp_path, board, "pessoal", (), digests=digests)
    sizes = _Bytes(monkeypatch)
    write_conversations(tmp_path / "antes", board, "pessoal", ())
    before_disk = sizes.total
    sizes.total = 0
    board.board.get("a", "run-1").lines.append(RunLine("assistant", text="nova"))  # type: ignore[union-attr]
    write_conversations(tmp_path, board, "pessoal", (), {"a"}, digests)
    after_disk = sizes.total

    assert before_pieces >= 100 and after_pieces == 1
    assert after_documents < before_documents
    assert lean_bytes < full_bytes
    assert after_disk < before_disk / 2
    with capsys.disabled():
        print(
            f"\n[medidores] peças refeitas por delta (fio de 202 linhas): {before_pieces} -> {after_pieces}; "
            f"documentos montados para 10 deltas seguidos: {before_documents} -> {after_documents}; "
            f"payload com 1 campo mudado: {full_bytes} -> {lean_bytes} bytes; "
            f"gravação com 1 de 3 conversas mudada: {before_disk} -> {after_disk} bytes"
        )


def _documents_for_burst(monkeypatch: pytest.MonkeyPatch, window: float) -> int:
    """Quantos documentos o long-poll monta até o cliente ter os 10 deltas de uma rajada (janela 0 = antes)."""
    monkeypatch.setattr(Listener, "CHAT_COALESCE", window)
    runs, port = _streaming_runs()
    wait, calls = _counted_waiter(runs)
    rev = str(wait("", "", False)["rev"])
    calls[0] = 0

    def burst() -> None:
        time.sleep(0.05)
        for index in range(10):
            port.inbox.append(RunLine("assistant", text=f"q{index} ", delta=True))
            runs.changes.bump()
            time.sleep(0.004)

    sender = threading.Thread(target=burst)
    sender.start()
    shown = ""
    deadline = time.monotonic() + 5
    while "q9" not in shown and time.monotonic() < deadline:
        answer = wait(rev, "agent-1", True)
        rev = str(answer["rev"])
        shown = "".join(answer["patch"]["blocks"] if "patch" in answer else answer["blocks"])  # type: ignore[index]
    sender.join(2)
    return calls[0]
