"""`chat-confiavel`, tasks 5.1 e 5.4: a extensão do chat com a ligação ao processo instável.

`node` com o `vscode` falso e um servidor HTTP em 127.0.0.1 porta 0 que ora some, ora pendura. Sem rede, sem runtime real.
Os prazos e o recuo de `CONEXAO` (exportado por `extension.js`) são reduzidos no probe: o teste não espera 150 s.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
EXTENSION = ROOT / "editor-extension"

PROBE = r"""
const Module = require("module");
const http = require("http");
const seen = { messages: [], requests: [], clipboard: [], errors: [] };
const t0 = Date.now();
const vscode = {
  StatusBarAlignment: { Left: 1 },
  ViewColumn: { One: 1 },
  ConfigurationTarget: { Global: 1 },
  Uri: { file: (value) => ({ fsPath: value }), parse: (value) => value },
  Range: class {},
  env: { clipboard: { writeText: async (text) => { seen.clipboard.push(text); } }, openExternal: () => {} },
  workspace: { getConfiguration: () => ({ inspect: () => undefined, update: () => undefined, get: () => undefined }), workspaceFolders: [], name: "" },
  window: {
    tabGroups: { all: [], onDidChangeTabs: () => ({ dispose() {} }), onDidChangeTabGroups: () => ({ dispose() {} }) },
    registerWebviewViewProvider: (id, provider) => { providers[id] = provider; return { dispose() {} }; },
    createWebviewPanel: () => ({ webview: { cspSource: "origem", asWebviewUri: (uri) => uri.fsPath || String(uri), postMessage() {}, onDidReceiveMessage() {} } }),
    createStatusBarItem: () => ({ text: "", show() {}, dispose() {} }),
    showInformationMessage: () => undefined,
    showErrorMessage: (text) => { seen.errors.push(text); },
    showTextDocument: () => undefined,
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
const DOC = { rev: "e.1", focused: "a", tabs: [], blocks: [], working: false };
// `ok`: responde; `down`: derruba o socket; `hang-post`: o POST ao chat nunca responde; `drop-post`: o POST derruba o socket.
const state = { mode: "ok" };
const server = http.createServer((req, res) => {
  let body = "";
  req.on("data", (chunk) => (body += chunk));
  req.on("end", () => {
    seen.requests.push({ t: Date.now() - t0, method: req.method, url: req.url, body });
    if (state.mode === "down") return req.socket.destroy();
    if (req.method === "POST" && req.url.includes("editor/chat")) {
      if (state.mode === "hang-post") return;
      if (state.mode === "drop-post") return req.socket.destroy();
    }
    res.setHeader("Content-Type", "application/json");
    // O long-poll real espera até 10 s; aqui responde logo depois, sem laço apertado.
    if (req.url.includes("wait=1")) setTimeout(() => res.end(JSON.stringify(DOC)), 60);
    else res.end(JSON.stringify(DOC));
  });
});
server.listen(0, "127.0.0.1", async () => {
  const base = "http://127.0.0.1:" + server.address().port + "/";
  process.env.WORKSPACE_AGENT_LISTENER = base;
  process.env.WORKSPACE_AGENT_CREDENTIAL = "wsi_probe";
  process.env.WORKSPACE_AGENT_ESPACO = "acme";
  const extension = require(process.argv[1]);
  const out = {};
  const finish = () => {
    out.messages = seen.messages;
    out.requests = seen.requests;
    out.clipboard = seen.clipboard;
    out.errors = seen.errors;
    process.stdout.write(JSON.stringify(out));
    process.exit(0);
  };
  const mode = process.argv[2];
  if (mode === "request_json") {
    // `requestJson` sem opção devolve null (os doze chamadores testam `if (data)`); com opção, {offline:true}.
    state.mode = "down";
    out.semOpcao = await extension.requestJson(base + "x");
    out.comOffline = await extension.requestJson(base + "x", null, { offline: true });
    state.mode = "hang-post";
    const antes = Date.now();
    out.prazo = await extension.requestJson(base + "editor/chat", { a: 1 }, { timeoutMs: 150, offline: true });
    out.prazoMs = Date.now() - antes;
    state.mode = "ok";
    out.ok = await extension.requestJson(base + "x", null, { timeoutMs: 1000, offline: true });
    return finish();
  }
  const context = { subscriptions: [], globalStorageUri: { fsPath: "/tmp/x/User/globalStorage/workspace-agent.workspace-agent" } };
  // Prazos e recuo curtos: a mesma lógica, sem esperar segundos.
  Object.assign(extension.CONEXAO.prazos, { send: 200, stop: 200, answer: 200, padrao: 500, poll: 500 });
  extension.CONEXAO.recuo.splice(0, 5, 40, 80, 160, 320, 400);
  extension.activate(context);
  let receive = null;
  const view = {
    visible: true,
    onDidDispose() {},
    onDidChangeVisibility() {},
    webview: { cspSource: "origem", asWebviewUri: (uri) => uri.fsPath || String(uri), options: {}, html: "", postMessage(message) { seen.messages.push({ t: Date.now() - t0, m: message }); }, onDidReceiveMessage(fn) { receive = fn; } },
  };
  providers["workspaceAgent.chat"].resolveWebviewView(view);
  const chatRequests = () => seen.requests.filter((r) => r.url.includes("editor/chat"));
  if (mode === "fora_do_ar") {
    state.mode = "down";
    await receive({ action: "load" });
    await sleep(500);
    out.antes = seen.messages.length;
    state.mode = "ok";
    await sleep(700);
  } else if (mode === "reconexao_repetida") {
    state.mode = "down";
    await receive({ action: "load" });
    await sleep(1800);
  } else if (mode === "envio_perdido" || mode === "envio_derrubado" || mode === "parar_perdido" || mode === "resposta_perdida" || mode === "retry_perdido" || mode === "build_perdido") {
    await receive({ action: "load" });
    await sleep(150);
    state.mode = mode === "envio_derrubado" ? "drop-post" : "hang-post";
    seen.messages.length = 0;
    const antes = Date.now();
    const message = mode === "retry_perdido" ? { action: "retry" } : mode === "build_perdido" ? { action: "build" } : mode === "parar_perdido" ? { action: "stop" } : mode === "resposta_perdida" ? { action: "answer", answers: ["a"] } : { action: "send", text: "oi", delivery: "steer" };
    await receive(message);
    out.esperouMs = Date.now() - antes;
    await sleep(150);
    out.posts = chatRequests().filter((r) => r.method === "POST").length;
  } else if (mode === "reconectar") {
    state.mode = "down";
    await receive({ action: "load" });
    await sleep(300);
    state.mode = "ok";
    seen.requests.length = 0;
    seen.messages.length = 0;
    await receive({ action: "reconectar" });
    await sleep(200);
  } else if (mode === "reconectar_contador") {
    // O processo continua fora do ar: «Tentar de novo» zera o contador, e a próxima falha do poll conta 1.
    state.mode = "down";
    await receive({ action: "load" });
    await sleep(350);
    seen.messages.length = 0;
    await receive({ action: "reconectar" });
    await sleep(700);
  } else if (mode === "copiar") {
    await receive({ action: "load" });
    await receive({ action: "copy", text: "r-9f3a1c" });
  } else if (mode === "acao_comum_fora_do_ar") {
    // Uma ação que não é send/stop/answer perdida não vira «não entregue».
    await receive({ action: "load" });
    await sleep(100);
    state.mode = "drop-post";
    seen.messages.length = 0;
    await receive({ action: "mode", mode: "Plan" });
    await sleep(100);
  }
  finish();
});
"""


def _probe(mode: str) -> dict:
    node = shutil.which("node")
    if node is None:
        pytest.skip("sem node no PATH")
    env = {key: value for key, value in os.environ.items() if not key.startswith(("WORKSPACE_AGENT_", "FAKE_"))}
    done = subprocess.run(
        [node, "-e", PROBE, str(EXTENSION / "extension.js"), mode],
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
        env=env,
    )
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def _offline(seen: dict) -> list[dict]:
    return [item for item in seen["messages"] if item["m"].get("offline") is True]


def test_extensao_request_json_so_muda_com_a_opcao() -> None:
    seen = _probe("request_json")
    assert seen["semOpcao"] is None
    assert seen["comOffline"] == {"offline": True}
    assert seen["prazo"] == {"offline": True}
    assert 100 <= seen["prazoMs"] < 1500
    assert seen["ok"] == {"rev": "e.1", "focused": "a", "tabs": [], "blocks": [], "working": False}


def test_extensao_processo_fora_do_ar_manda_offline() -> None:
    seen = _probe("fora_do_ar")
    offline = _offline(seen)
    assert offline, "a tela nunca soube que o processo caiu"
    assert offline[0]["m"] == {"offline": True, "falhas": 1}
    messages = [item["m"] for item in seen["messages"]]
    # Com o processo de volta: primeiro {offline:false}, depois o estado real (documento com `rev`).
    voltou = messages.index({"offline": False})
    assert any(m.get("rev") == "e.1" for m in messages[voltou + 1 :])
    assert messages.count({"offline": False}) == 1


def test_extensao_reconexao_repetida_avisa_falha() -> None:
    seen = _probe("reconexao_repetida")
    offline = _offline(seen)
    contagem = [item["m"]["falhas"] for item in offline]
    assert contagem[:6] == [1, 2, 3, 4, 5, 6], contagem
    tempos = [item["t"] for item in offline]
    intervalos = [b - a for a, b in zip(tempos, tempos[1:])]
    # O recuo cresce (40, 80, 160, 320 no probe): a última espera é bem maior que a primeira.
    assert intervalos[4] > intervalos[0] + 100, intervalos
    assert not any(item["m"].get("offline") is False for item in seen["messages"])


def test_extensao_reconectar_nao_vai_ao_processo() -> None:
    seen = _probe("reconectar")
    corpos = [json.loads(r["body"]) for r in seen["requests"] if r["method"] == "POST" and r["body"]]
    assert all(c.get("action") != "reconectar" for c in corpos)
    # Pede o fio inteiro de novo e, estando de volta, avisa a tela.
    assert any(r["method"] == "GET" and r["url"].endswith("editor/chat") for r in seen["requests"])
    assert {"offline": False} in [item["m"] for item in seen["messages"]]


def test_extensao_reconectar_zera_o_contador_de_falhas() -> None:
    seen = _probe("reconectar_contador")
    contagem = [item["m"]["falhas"] for item in _offline(seen)]
    # Sem o `falhas = 0` do `reconectar` a contagem seguiria de onde estava (5, 6...) em vez de recomeçar.
    assert contagem and contagem[0] == 1, contagem


@pytest.mark.parametrize("modo", ["envio_perdido", "envio_derrubado"])
def test_extensao_envio_perdido_devolve_texto(modo: str) -> None:
    seen = _probe(modo)
    perdidas = [item["m"] for item in seen["messages"] if item["m"].get("action") == "naoEntregue"]
    assert perdidas == [{"action": "naoEntregue", "acao": "send", "text": "oi"}]
    # O pedido foi uma vez só: sem repetir (a tela decide se a pessoa envia de novo).
    assert seen["posts"] == 1
    if modo == "envio_perdido":
        # Pendurado: vale o prazo do envio (200 ms no probe), não a espera infinita.
        assert 150 <= seen["esperouMs"] < 3000


def test_extensao_parar_perdido_avisa() -> None:
    seen = _probe("parar_perdido")
    perdidas = [item["m"] for item in seen["messages"] if item["m"].get("action") == "naoEntregue"]
    assert [item["acao"] for item in perdidas] == ["stop"]
    assert seen["posts"] == 1


@pytest.mark.parametrize("acao", ["retry", "build"])
def test_extensao_retry_e_build_perdidos_avisam_sem_texto(acao: str) -> None:
    """`retry` e `build` chamam `send` no backend: têm o prazo do envio (200 ms no probe, não os 15 s padrão) e o aviso."""
    seen = _probe(f"{acao}_perdido")
    perdidas = [item["m"] for item in seen["messages"] if item["m"].get("action") == "naoEntregue"]
    assert perdidas == [{"action": "naoEntregue", "acao": acao}]
    assert 150 <= seen["esperouMs"] < 3000


def test_extensao_resposta_perdida_avisa() -> None:
    seen = _probe("resposta_perdida")
    perdidas = [item["m"] for item in seen["messages"] if item["m"].get("action") == "naoEntregue"]
    assert [item["acao"] for item in perdidas] == ["answer"]


def test_extensao_acao_comum_perdida_nao_vira_nao_entregue() -> None:
    seen = _probe("acao_comum_fora_do_ar")
    assert not [item for item in seen["messages"] if item["m"].get("action") == "naoEntregue"]


def test_chat_copiar_pedido_usa_clipboard_e_copiado() -> None:
    seen = _probe("copiar")
    assert seen["clipboard"] == ["r-9f3a1c"]
