"""Cenários de `claude-extensao`, tasks 3.2 (aba de instalação ausente) e 3.5: `extension.js` no espaço com extensão.

`node` com o `vscode` falso, escuta só em 127.0.0.1 porta 0, `tmp_path` como raiz. Sem rede, sem runtime real.
Os ids de comando e o `viewType` do Claude são suposições do spike 1.2 (constante `CLAUDE` em `extension.js`).
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

import telas
from workspace_agent.core.copy_store import EXTENSION_SETTINGS, ensure_editor_dir
from workspace_agent.desktop.window import default_code_oss

ROOT = Path(__file__).resolve().parent.parent
EXTENSION = ROOT / "editor-extension"
SHELL_OUT = default_code_oss() / "out/vs/workbench/contrib/workspaceAgent/browser/shell.contribution.js"

PROBE = r"""
const Module = require("module");
const http = require("http");
const path = require("path");
const seen = { commands: [], providers: [], views: {}, panels: [], contexts: [], handlers: {}, requests: [] };
const listeners = [];
const claudeTab = (active) => ({ input: { viewType: "mainThreadWebview-claudeVSCodePanel" }, label: "Claude", isActive: !!active });
const fileTab = (active) => ({ input: { uri: "file:///a.py" }, label: "a.py", isActive: !!active });
const groups = [{ viewColumn: 1, tabs: [], isActive: false }, { viewColumn: 2, tabs: [], isActive: true }];
const renumber = () => groups.forEach((group, index) => (group.viewColumn = index + 1));
// Como a extensão real: reaproveita o grupo que já tem aba dela ou o único; senão cria o PRÓPRIO grupo, travado.
function openClaude() {
  let target = groups.find((group) => group.tabs.some((tab) => tab.input.viewType));
  if (!target && groups.length === 1) target = groups[0];
  if (!target) { target = { viewColumn: 0, tabs: [], isActive: false }; groups.push(target); renumber(); }
  target.locked = true;
  target.tabs.forEach((tab) => (tab.isActive = false));
  target.tabs.push(claudeTab(true));
  fire();
}
const fire = () => setImmediate(() => listeners.forEach((fn) => fn()));
const lastGroup = () => groups[groups.length - 1];
const activeOf = (group) => group.tabs.find((tab) => tab.isActive);
// Como o Code-OSS: os comandos de mover agem no editor ativo do grupo em FOCO.
let focusedGroup = groups.find((group) => group.isActive);
const focusNames = ["First", "Second", "Third", "Fourth", "Fifth", "Sixth", "Seventh", "Eighth"].map((n) => "workbench.action.focus" + n + "EditorGroup");
function moveFocused(to) {
  const from = focusedGroup;
  if (!from || from === to) return;
  moveActive(from, to);
}
function moveActive(from, to) {
  const tab = activeOf(from);
  if (!tab) return;
  from.tabs.splice(from.tabs.indexOf(tab), 1);
  to.tabs.push(tab);
  fire();
}
const mode = process.argv[2];
const behaviour = { stuck: mode === "loop" };
const vscode = {
  StatusBarAlignment: { Left: 1 },
  ViewColumn: { One: 1 },
  ConfigurationTarget: { Global: 1 },
  Uri: { file: (value) => ({ fsPath: value }), parse: (value) => value },
  Range: class {},
  env: { clipboard: {}, openExternal: () => {} },
  workspace: {
    getConfiguration: (section) => ({
      inspect: () => undefined,
      update: () => undefined,
      get: (key) => (section === "workspaceAgent" && key === "rightHalf" ? process.env.FAKE_RIGHT_HALF || undefined : undefined),
    }),
    workspaceFolders: [],
    name: "",
  },
  window: {
    tabGroups: {
      get all() { return groups; },
      onDidChangeTabs: (fn) => { listeners.push(fn); return { dispose() {} }; },
      onDidChangeTabGroups: (fn) => { listeners.push(fn); return { dispose() {} }; },
    },
    registerWebviewViewProvider: (id, provider) => { seen.providers.push(id); seen.views[id] = provider; return { dispose() {} }; },
    createWebviewPanel: (type, title) => {
      const panel = { type, title, webview: { cspSource: "origem", asWebviewUri: (uri) => uri.fsPath || String(uri), html: "", messages: [], postMessage(m) { this.messages.push(m); }, onDidReceiveMessage(fn) { panel.receive = fn; } } };
      seen.panels.push(panel);
      return panel;
    },
    createStatusBarItem: () => ({ text: "", show() {}, dispose() {} }),
    showInformationMessage: () => undefined,
    showErrorMessage: () => undefined,
    showTextDocument: () => undefined,
  },
  commands: {
    registerCommand: (id, fn) => { seen.handlers[id] = fn; return { dispose() {} }; },
    executeCommand: (name, ...args) => {
      if (name === "setContext") { seen.contexts.push([args[0], args[1]]); return Promise.resolve(); }
      seen.commands.push(name);
      if (name === "claude-vscode.editor.openLast" || name === "claude-vscode.newConversation") openClaude();
      else if (name === "workbench.action.newGroupLeft") { focusedGroup = { viewColumn: 0, tabs: [], isActive: true }; groups.forEach((group) => (group.isActive = false)); groups.unshift(focusedGroup); renumber(); fire(); }
      else if (focusNames.includes(name)) { focusedGroup = groups[focusNames.indexOf(name)]; groups.forEach((group) => (group.isActive = group === focusedGroup)); }
      else if (name === "workbench.action.moveEditorToLastGroup" && !behaviour.stuck) moveFocused(lastGroup());
      else if (name === "workbench.action.moveEditorToFirstGroup" && !behaviour.stuck) moveFocused(groups[0]);
      else if (behaviour.stuck && name.startsWith("workbench.action.moveEditor")) fire();
      else if (seen.handlers[name]) return Promise.resolve(seen.handlers[name]());
      return Promise.resolve();
    },
  },
};
const load = Module._load;
Module._load = function (request) {
  if (request === "vscode") return vscode;
  if (request === "child_process") return { spawn: () => ({ unref() {} }) };
  return load.apply(this, arguments);
};
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
const server = http.createServer((req, res) => {
  let body = "";
  req.on("data", (chunk) => (body += chunk));
  req.on("end", () => {
    seen.requests.push({ method: req.method, url: req.url, body });
    res.setHeader("Content-Type", "application/json");
    if (req.url === "/espaco") res.end(JSON.stringify({ id: "acme", name: "Acme", provider: process.env.FAKE_PROVIDER || "claude-extension" }));
    else if (req.url === "/extensao" && req.method === "POST") res.end(JSON.stringify({ state: "installed", version: "2.1.353" }));
    else if (req.url === "/extensao") res.end(JSON.stringify({ state: process.env.FAKE_STATE || "installed", version: "" }));
    else res.end("{}");
  });
});
server.listen(0, "127.0.0.1", async () => {
  process.env.WORKSPACE_AGENT_LISTENER = "http://127.0.0.1:" + server.address().port + "/";
  process.env.WORKSPACE_AGENT_CREDENTIAL = "wsi_probe";
  process.env.WORKSPACE_AGENT_ESPACO = "acme";
  const shape = (group) => group.tabs.map((tab) => (tab.input.viewType ? "claude" : "file"));
  const snapshot = () => groups.map(shape);
  const base = { counted: () => seen.commands.filter((name) => /moveEditor|lockEditorGroup|setEditorLayout|openLast/.test(name)).length };
  if (mode === "lastclose" || mode === "moved" || mode === "newconv" || mode === "file" || mode === "shortcut" || mode === "loop") {
    if (mode !== "lastclose") groups[0].tabs.push(fileTab(false));
    lastGroup().tabs.push(claudeTab(true));
  }
  if (mode === "straymoved") { lastGroup().tabs.push(claudeTab(false), claudeTab(true)); }
  if (mode === "recreate") { lastGroup().tabs.push(claudeTab(true)); }
  if (mode === "single") { groups.pop(); }
  if (mode === "cursor" || mode === "half") { groups[0].tabs.push(fileTab(true)); }
  const extension = require(process.argv[1]);
  const context = { subscriptions: [], globalStorageUri: { fsPath: path.join(process.argv[3], "User", "globalStorage", "workspace-agent.workspace-agent") } };
  extension.activate(context);
  await sleep(150);
  if (mode !== "single") seen.commands.length = 0;
  const out = {};
  if (mode === "lastclose") { groups.pop(); fire(); await sleep(150); }  // grupo travado some com a última aba (medido na 1.2)
  if (mode === "moved") { const tab = claudeTab(true); groups[0].tabs.forEach((t) => (t.isActive = false)); groups[0].tabs.push(tab); fire(); await sleep(150); out.windows = seen.panels.length; }
  if (mode === "straymoved") {
    // Foco no grupo Claude (o último, com 2 abas); uma aba do Claude ativa sobra no grupo da esquerda.
    groups[0].tabs.push(claudeTab(true));
    fire();
    await sleep(300);
  }
  if (mode === "loop") { const tab = claudeTab(true); groups[0].tabs.push(tab); fire(); await sleep(400); }
  if (mode === "recreate") { groups.pop(); fire(); await sleep(150); }
  if (mode === "newconv") { const before = groups.length; await vscode.commands.executeCommand("claude-vscode.newConversation"); await sleep(150); out.before = before; }
  if (mode === "file") { lastGroup().tabs.forEach((t) => (t.isActive = false)); lastGroup().tabs.push(fileTab(true)); fire(); await sleep(150); }
  if (mode === "shortcut") { await seen.handlers["workspaceAgent.sourceControl"](); await sleep(100); }
  if (mode === "panelempty" || mode === "panelfull") {
    if (mode === "panelempty") lastGroup().tabs.length = 0;
    seen.commands.length = 0;
    let receive = null;
    const view = { visible: true, onDidDispose() {}, webview: { cspSource: "origem", asWebviewUri: (uri) => uri.fsPath || String(uri), options: {}, html: "", postMessage() {}, onDidReceiveMessage(fn) { receive = fn; } } };
    seen.views["workspaceAgent.configuracoes"].resolveWebviewView(view);
    await receive({ action: "openClaudePanel" });
    await sleep(100);
    out.settingsPosts = seen.requests.filter((r) => r.url.includes("editor/configuracoes")).length;
  }
  if (mode === "missing") {
    const panel = seen.panels[0];
    out.html = panel ? panel.webview.html : "";
    if (panel) await panel.receive({ action: "retry" });
    await sleep(100);
    out.painted = panel ? panel.webview.messages.map((m) => m.state) : [];
  }
  out.commands = seen.commands.slice();
  out.groups = snapshot();
  out.providers = seen.providers;
  out.contexts = seen.contexts;
  out.panels = seen.panels.map((panel) => panel.type);
  out.requests = seen.requests.map((r) => r.method + " " + r.url);
  out.listeners = listeners.length;
  out.emptyLocked = groups.filter((group) => group.locked && !group.tabs.length).length;
  out.total = groups.length;
  out.moves = seen.commands.filter((name) => /moveEditor/.test(name)).length;
  process.stdout.write(JSON.stringify(out));
  server.close();
  process.exit(0);
});
"""


def _probe(mode: str, tmp_path: Path, **extra: str) -> dict:
    node = shutil.which("node")
    if node is None:
        pytest.skip("sem node no PATH")
    env = {key: value for key, value in os.environ.items() if not key.startswith(("WORKSPACE_AGENT_", "FAKE_"))}
    env["FAKE_RIGHT_HALF"] = "claudeEditor"
    env.update(extra)
    done = subprocess.run(
        [node, "-e", PROBE, str(EXTENSION / "extension.js"), mode, str(tmp_path / "editor")],
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
        env=env,
    )
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)



def _shell_method(name: str) -> str:
    """O corpo de um método do `shell.contribution.js` compilado do fork (`pnpm run build-fast --client-only`)."""
    if not SHELL_OUT.is_file():
        pytest.skip("sem o editor compilado")
    text = SHELL_OUT.read_text(encoding="utf-8")
    found = re.search(rf"\n  (?:get )?{re.escape(name)}\([^)]*\) \{{\n(.*?)\n  \}}\n", text, re.S)
    assert found, f"método {name} não está no shell compilado"
    return found.group(1)


def _shell_js() -> str:
    _shell_method("balance")  # pula se o compilado faltar
    return SHELL_OUT.read_text(encoding="utf-8")


def test_extensao_janela_sem_rede_mostra_aviso(tmp_path: Path) -> None:
    seen = _probe("missing", tmp_path, FAKE_STATE="missing")
    assert seen["panels"] == ["workspaceAgent.extensaoAusente"]
    assert "A extensão do Claude não foi instalada." in seen["html"]
    assert "Tentar de novo" in seen["html"]
    assert "POST /extensao" in seen["requests"]
    assert seen["painted"] == ["missing", "installed"]
    # Sem a extensão não há grupo Claude para guardar: o guardião nem sobe.
    assert seen["listeners"] == 0 and seen["moves"] == 0
    assert "claude-vscode.editor.openLast" not in seen["commands"]


def test_extensao_aba_abre_na_metade_direita(tmp_path: Path) -> None:
    editor = tmp_path / "ed"
    ensure_editor_dir(editor, space_name="Acme", extension=True)
    saved = json.loads((editor / "User" / "settings.json").read_text(encoding="utf-8"))
    assert {key: saved[key] for key in EXTENSION_SETTINGS} == {
        "claudeCode.preferredLocation": "panel",
        "claudeCode.lockEditorGroups": True,
        "claudeCode.openSessionsInActiveGroup": False,
        "workbench.editor.dragToOpenWindow": False,
        "workspaceAgent.rightHalf": "claudeEditor",
    }
    seen = _probe("half", tmp_path)
    assert "workspaceAgent.chat" not in seen["providers"]
    assert ["workspaceAgent.extensionSpace", True] in seen["contexts"]
    package = json.loads((EXTENSION / "package.json").read_text(encoding="utf-8"))
    chat = package["contributes"]["views"]["wa-chat"][0]
    assert chat["id"] == "workspaceAgent.chat" and chat["when"] == "!workspaceAgent.extensionSpace"
    assert package["contributes"]["configuration"]["properties"]["workspaceAgent.rightHalf"]["default"] == "chat"
    # O fork (task 3.4): o modo vem de `workspaceAgent.rightHalf`, sem barra auxiliar e sem levar a aba do Claude ao Visualizador.
    js = _shell_js()
    assert 'const RIGHT_HALF = "workspaceAgent.rightHalf";' in js
    assert 'const CLAUDE_EDITOR = "claudeEditor";' in js
    assert 'const CLAUDE_PANEL = "claudeVSCodePanel";' in js
    assert "this.configuration.getValue(RIGHT_HALF) === CLAUDE_EDITOR" in _shell_method("claudeEditor")
    assert "editor.viewType.endsWith(CLAUDE_PANEL)" in _shell_method("isClaudeTab")
    assert "&& !this.isClaudeTab(event.editor)" in js
    assert "event.partId === Parts.AUXILIARYBAR_PART && !event.visible && !this.claudeEditor" in js
    # Boot: a barra auxiliar fica escondida e o chat do workspace não abre nela.
    arrange = _shell_method("arrange")
    assert re.search(r"if \(this\.claudeEditor\) \{\s+this\.layout\.setPartHidden\(true, Parts\.AUXILIARYBAR_PART\);", arrange)
    assert re.search(r"if \(!this\.claudeEditor\) \{\s+void this\.panes\.openPaneComposite\(CHAT,", arrange)
    # O editor tem a largura toda (dois grupos 50/50 no Visualizador) e a faixa de abas não é desligada.
    balance = _shell_method("balanceClaudeEditor")
    assert "this.layout.setSize(Parts.EDITOR_PART, { width: viewer ? contentWidth : half," in balance
    assert "GroupsArrangement.EVEN" in _shell_method("arrangeClaudeGroups")
    assert "showTabs" not in js


def test_extensao_aba_fechar_a_ultima_reabre(tmp_path: Path) -> None:
    seen = _probe("lastclose", tmp_path)
    assert seen["commands"][:2] == ["claude-vscode.editor.openLast", "workbench.action.newGroupLeft"]
    assert seen["groups"] == [[], ["claude"]]
    assert seen["moves"] == 0


def test_extensao_aba_mover_e_devolvido(tmp_path: Path) -> None:
    seen = _probe("moved", tmp_path)
    assert seen["commands"].count("workbench.action.moveEditorToLastGroup") == 1
    assert seen["moves"] == 1
    assert seen["windows"] == 0
    assert seen["groups"] == [["file"], ["claude", "claude"]]


def test_extensao_aba_mover_foca_o_grupo_da_aba_antes(tmp_path: Path) -> None:
    # O foco está no grupo Claude; a aba solta está na esquerda. Sem focar o grupo dela, o comando moveria o editor errado.
    seen = _probe("straymoved", tmp_path)
    commands = seen["commands"]
    assert commands.index("workbench.action.focusFirstEditorGroup") < commands.index("workbench.action.moveEditorToLastGroup")
    assert seen["moves"] == 1
    assert seen["groups"] == [[], ["claude", "claude", "claude"]]


def test_extensao_aba_sem_laco(tmp_path: Path) -> None:
    # O workbench não obedece e cada tentativa dispara outro evento: o freio para o guardião.
    seen = _probe("loop", tmp_path)
    assert 1 <= seen["moves"] <= 6


def test_extensao_aba_grupo_fechado_e_recriado(tmp_path: Path) -> None:
    # O grupo Claude some: `openLast` faz a extensão criar e travar o dela; o guardião só refaz o Visualizador.
    seen = _probe("recreate", tmp_path)
    assert seen["commands"][:2] == ["claude-vscode.editor.openLast", "workbench.action.newGroupLeft"]
    assert seen["groups"] == [[], ["claude"]]
    assert not any(name in seen["commands"] for name in ("workbench.action.lockEditorGroup", "vscode.setEditorLayout"))


def test_extensao_aba_nao_cria_grupo_proprio(tmp_path: Path) -> None:
    seen = _probe("single", tmp_path)
    assert seen["total"] <= 2 and seen["emptyLocked"] == 0
    assert seen["groups"] == [[], ["claude"]]
    assert "vscode.setEditorLayout" not in seen["commands"]
    assert "workbench.action.lockEditorGroup" not in seen["commands"]


def test_extensao_aba_nova_conversa_no_mesmo_grupo(tmp_path: Path) -> None:
    seen = _probe("newconv", tmp_path)
    assert seen["groups"] == [["file"], ["claude", "claude"]]
    assert len(seen["groups"]) == seen["before"]
    assert seen["moves"] == 0


def test_extensao_aba_arquivo_vai_para_o_visualizador(tmp_path: Path) -> None:
    seen = _probe("file", tmp_path)
    assert seen["commands"].count("workbench.action.moveEditorToFirstGroup") == 1
    assert seen["groups"] == [["file", "file"], ["claude"]]


def test_extensao_aba_atalho_da_faixa_nao_mexe_na_direita(tmp_path: Path) -> None:
    seen = _probe("shortcut", tmp_path)
    assert seen["commands"][:2] == ["workbench.view.scm", "workbench.action.focusSecondEditorGroup"]
    assert not any(name in seen["commands"] for name in ("workbench.action.lockEditorGroup", "vscode.setEditorLayout"))
    assert seen["moves"] == 0
    # O fork (task 3.4): com um painel da faixa aberto, o editor não some e o grupo da esquerda encolhe.
    show = _shell_method("showPane")
    claude_branch, plain_branch = show.split("} else {")
    assert "this.layout.setPartHidden(false, Parts.EDITOR_PART);" in claude_branch
    assert "this.layout.setPartHidden(true, Parts.AUXILIARYBAR_PART);" in claude_branch
    assert "this.layout.setPartHidden(!viewer, Parts.EDITOR_PART);" in plain_branch
    groups = _shell_method("arrangeClaudeGroups")
    assert "this.groups.arrangeGroups(GroupsArrangement.MAXIMIZE, claude);" in groups
    assert "const claude = all.find((group) => group.editors.some((editor) => this.isClaudeTab(editor)))" in groups
    # Só o grupo do Claude fica: nada no fork move, fecha ou destrava grupo.
    assert not any(word in _shell_js() for word in ("lockEditorGroup", "moveEditor", "closeEditor(", "unlockGroup"))
    assert "width: viewer ? 0 : leftWidth" in _shell_method("balanceClaudeEditor")


def test_extensao_aba_painel_search_sai_do_visualizador() -> None:
    # Search e Run não estão na RAIL do fork: sem tratar, depois do Visualizador (sidebar de largura 0 e editor largo)
    # a busca abria num painel invisível e a metade esquerda mostrava o grupo de editor vazio.
    js = _shell_js()
    assert 'const RAIL = [' in js and "workbench.view.search" not in js
    opened = _shell_method("onOpen")
    assert "if (location !== ViewContainerLocation.Sidebar || !RAIL.includes(id) && !this.claudeEditor) {" in opened
    assert opened.rstrip().endswith("this.showPane(id);")
    # No Cursor vale a regra de antes: painel fora da RAIL (`!RAIL.includes(id) && !this.claudeEditor`) não mexe no layout.
    # Ativar o grupo da esquerda desfaz o maximizar; o fork refaz sem esperar outro layout.
    assert "this.groups.onDidActivateGroup(() => this.keepClaudeAlone())" in js
    assert "this.groups.onDidChangeGroupMaximized(() => this.keepClaudeAlone())" in js
    keep = _shell_method("keepClaudeAlone")
    assert "this.ready && this.claudeEditor" in keep and "this.arrangeClaudeGroups(false)" in keep
    groups = _shell_method("arrangeClaudeGroups")
    assert "} else if (!this.groups.mainPart.hasMaximizedGroup()) {" in groups


def test_extensao_aba_espaco_cursor_intacto(tmp_path: Path) -> None:
    plain = tmp_path / "outro"
    ensure_editor_dir(plain, space_name="Cursor")
    text = (plain / "User" / "settings.json").read_text(encoding="utf-8")
    assert "claudeCode." not in text and "rightHalf" not in text
    seen = _probe("cursor", tmp_path, FAKE_RIGHT_HALF="chat", FAKE_PROVIDER="cursor")
    assert "workspaceAgent.chat" in seen["providers"]
    assert ["workspaceAgent.extensionSpace", False] in seen["contexts"]
    assert seen["listeners"] == 0 and seen["moves"] == 0 and seen["commands"] == []
    # Sem a chave no `settings.json` (espaço Cursor) o chat do workspace segue como hoje.
    assert "workspaceAgent.chat" in _probe("cursor", tmp_path, FAKE_RIGHT_HALF="", FAKE_PROVIDER="cursor")["providers"]
    # O fork (task 3.4) mantém o ramo `chat`: barra auxiliar forçada com metade e o chat aberto nela.
    balance = _shell_method("balance")
    assert balance.startswith("    if (this.claudeEditor) {\n      this.balanceClaudeEditor();\n      return;\n    }\n")
    assert "this.layout.setSize(Parts.AUXILIARYBAR_PART, { width: half, height: auxiliary.height });" in balance
    assert "this.layout.setSize(Parts.EDITOR_PART, { width: leftWidth, height: editor.height });" in balance
    assert "void this.panes.openPaneComposite(CHAT, ViewContainerLocation.AuxiliaryBar, false);" in _shell_method("arrange")
    plain_branch = _shell_method("showPane").split("} else {")[1]
    assert "this.layout.setPartHidden(false, Parts.AUXILIARYBAR_PART);" in plain_branch
    assert "this.layout.setPartHidden(!viewer, Parts.EDITOR_PART);" in plain_branch
    assert "this.layout.setPartHidden(false, Parts.AUXILIARYBAR_PART);" in _shell_method("arrange")
    # Fora do `claudeEditor` nenhuma aba é do Claude: todo editor continua indo ao Visualizador.
    assert "return this.claudeEditor && editor instanceof WebviewInput" in _shell_method("isClaudeTab")


def test_extensao_aba_sem_conversa_do_workspace(tmp_path: Path) -> None:
    from test_espacos import _close
    from test_extensao_instalacao import FakeGallery, _extension_space, _open, _publish

    machine, space = _extension_space(tmp_path)
    gallery = FakeGallery()
    _publish(gallery, "2.1.353")
    app = _open(machine, space, gallery)
    try:
        assert app.running.listener.editor_settings.space["provider"] == "claude-extension"
    finally:
        _close(app)
    folder = machine / "espacos" / space.id
    for name in ("conversations.json", "mcp.json", "skills.json", "model.json"):
        assert not (folder / name).exists(), name


# 6.1 — Detalhes do espaço com extensão


def _extension_board(tmp_path: Path, provider: str = "claude-extension"):
    from workspace_agent.core.copy_store import put_account, put_extension_account
    from workspace_agent.space.editor_settings import EditorSettings

    machine = tmp_path / "maquina"
    space = machine / "espacos" / "plano"
    space.mkdir(parents=True)
    if provider == "claude-extension":
        put_extension_account(machine / "accounts.json", "plano", "Plano", "contas-claude/plano", active=True)
    else:
        put_account(machine / "accounts.json", "plano", "Plano", None, "crsr_de_mentira_123456", active=True)
    board = EditorSettings(space, machine_root=machine, account="plano")
    board.space = {"id": "plano", "name": "Plano", "color": "", "provider": provider}
    return board, space


def _space_document(board) -> dict[str, object]:
    accounts = board.accounts.listed()
    return board._space_document(accounts, board.themes.current(), (), None)


def test_extensao_detalhes_com_aviso(tmp_path: Path) -> None:
    """Detalhes com aviso."""
    board, _space = _extension_board(tmp_path)
    detail = _space_document(board)["detail"]
    assert isinstance(detail, dict)
    info = detail["extension"]
    assert info["label"] == "Extensão do Claude"
    assert "Account & Usage" in info["text"] and "View details" in info["text"]
    assert info["openLabel"] == "Abrir o painel do Claude"
    for absent in ("key", "claude", "usage", "link", "keyNotice", "keyAsk", "plan", "email", "composer"):
        assert absent not in detail, absent
    assert "adminKey" not in json.dumps(detail) and "Trocar" not in json.dumps(detail)
    page = telas.page("configuracoes")
    assert "fichaExtensao" in page and "if (detail.extension) return fichaExtensao(detail)" in page
    # O espaço do Cursor segue com a ficha de hoje.
    other, _ = _extension_board(tmp_path / "outro", "cursor")
    cursor = _space_document(other)["detail"]
    assert "extension" not in cursor and cursor["key"]["replace"] == "Trocar"  # type: ignore[index,operator]


def test_extensao_detalhes_botao_abre_o_painel(tmp_path: Path) -> None:
    """Botão abre o painel."""
    empty = _probe("panelempty", tmp_path)
    assert empty["commands"][:1] == ["workbench.action.focusSecondEditorGroup"]
    assert "claude-vscode.editor.openLast" in empty["commands"]
    assert empty["settingsPosts"] == 0
    full = _probe("panelfull", tmp_path)
    assert full["commands"] == ["workbench.action.focusSecondEditorGroup"]
    assert full["settingsPosts"] == 0


# 6.3 — MCP, plugins e Skills


def test_extensao_aba_mcp_com_aviso(tmp_path: Path) -> None:
    """Lista da conta: a aba não mostra o que é do workspace."""
    board, space = _extension_board(tmp_path)
    document = _space_document(board)
    assert document["extension"] is True
    assert "da conta do Claude deste espaço" in document["extensionNotice"]  # type: ignore[operator]
    assert "workspace não se aplicam." in document["extensionNotice"]  # type: ignore[operator]
    assert document["mcp"] == [] and document["plugins"] == []
    assert document["skills"]["groups"] == []  # type: ignore[index]
    for action in (
        {"action": "addServer", "name": "x", "command": "echo"},
        {"action": "addPlugin", "name": "p"},
        {"action": "toggleSkill", "name": "s"},
        {"action": "toggleServer", "name": "x"},
        {"action": "addSkill", "name": "s"},
    ):
        answer = board.apply(action, folders=None, phone=None, tunnel=None, pick=lambda: None)  # type: ignore[arg-type]
        assert answer == "extension", action
    for absent in ("mcp.json", "skills.json", "plugins"):
        assert not (space / absent).exists(), absent
    page = telas.page("configuracoes")
    assert "if (doc.extension) return mcpClaude();" in page and "if (doc.extension) return skillsClaude();" in page
    # Espaço do Cursor: sem aviso, abas de hoje.
    other, _ = _extension_board(tmp_path / "outro", "cursor")
    assert _space_document(other)["extension"] is False and _space_document(other)["extensionNotice"] == ""


# 6.4 — Desenho


def test_extensao_design_mostra_a_variante() -> None:
    design = ROOT / "docs" / "design"
    for name in ("inicio.html", "editor.html"):
        text = (design / name).read_text(encoding="utf-8")
        assert "Extensão do Claude" in text, name
    editor = (design / "editor.html").read_text(encoding="utf-8")
    assert "Abrir o painel do Claude" in editor


# 3.6 — Ambiente da janela: conta, sem credencial da Anthropic


def _window_space(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, config: str, name: str = "Acme", account: str = "empresa"):
    from test_espacos import _fake_electron
    from workspace_agent.core.copy_store import put_extension_account
    from workspace_agent.core.domain import Folder
    from workspace_agent.core.spaces import create_space

    machine = tmp_path / "maquina"
    machine.mkdir(exist_ok=True)
    home = tmp_path / "home"
    (home / ".claude" / "projects").mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("HOME", str(home))
    if not (tmp_path / "code-oss").exists():
        _fake_electron(tmp_path, monkeypatch)
    put_extension_account(machine / "accounts.json", account, account.title(), config)
    disk = tmp_path / "disco" / name.lower()
    disk.mkdir(parents=True, exist_ok=True)
    space, error = create_space(machine, name, account, (Folder("repo", str(disk)),), provider="claude-extension")
    assert error is None and space is not None
    return machine, space, home


def _open_window_space(machine: Path, space, launches=None):
    from test_espacos import _Launches
    from test_extensao_instalacao import _Never, _open, _publish
    from test_extensoes import FakeGallery

    gallery = FakeGallery()
    _publish(gallery, "2.1.353")
    return _open(machine, space, gallery, launches if launches is not None else _Launches())


def _first_env(launches) -> dict[str, str]:
    assert launches.options, "a janela não abriu"
    return launches.options[0]["env"]  # type: ignore[return-value]


def test_extensao_espaco_duas_contas_em_espacos_diferentes(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Duas contas de extensão em espaços diferentes."""
    from test_espacos import _Launches, _close
    from workspace_agent.core.copy_store import put_extension_account
    from workspace_agent.core.domain import Folder
    from workspace_agent.core.spaces import create_space

    machine, acme, _home = _window_space(tmp_path, monkeypatch, "contas-claude/empresa")
    put_extension_account(machine / "accounts.json", "pessoal", "Pessoal", "default")
    disk = tmp_path / "disco" / "pessoal"
    disk.mkdir(parents=True)
    pessoal, error = create_space(machine, "Pessoal", "pessoal", (Folder("repo", str(disk)),), provider="claude-extension")
    assert error is None and pessoal is not None
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", "/herdado/de/fora")
    first, second = _Launches(), _Launches()
    one = _open_window_space(machine, acme, first)
    two = _open_window_space(machine, pessoal, second)
    try:
        assert _first_env(first)["CLAUDE_CONFIG_DIR"] == str(machine / "contas-claude" / "empresa")
        assert Path(_first_env(first)["CLAUDE_CONFIG_DIR"]).is_absolute()
        assert "CLAUDE_CONFIG_DIR" not in _first_env(second)
    finally:
        _close(one)
        _close(two)


def test_extensao_credencial_chave_na_sessao_grafica(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Chave na sessão gráfica."""
    from test_espacos import _Launches, _close

    machine, space, _home = _window_space(tmp_path, monkeypatch, "contas-claude/empresa")
    for name, value in (
        ("ANTHROPIC_API_KEY", "falso-1"),
        ("ANTHROPIC_AUTH_TOKEN", "falso-2"),
        ("CLAUDECODE", "1"),
        ("CLAUDE_CODE_SSE_PORT", "1234"),
        ("CLAUDE_CODE_OAUTH_TOKEN", "falso-3"),
        ("OUTRA_VARIAVEL", "fica"),
    ):
        monkeypatch.setenv(name, value)
    launches = _Launches()
    app = _open_window_space(machine, space, launches)
    try:
        env = _first_env(launches)
        for name in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "CLAUDECODE", "CLAUDE_CODE_SSE_PORT", "CLAUDE_CODE_OAUTH_TOKEN"):
            assert name not in env, name
        assert env["OUTRA_VARIAVEL"] == "fica" and env["WORKSPACE_AGENT_CREDENTIAL"]
    finally:
        _close(app)


def test_extensao_credencial_variavel_herdada_na_conta_padrao(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Variável herdada na conta padrão."""
    from test_espacos import _Launches, _close

    machine, space, _home = _window_space(tmp_path, monkeypatch, "default")
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", "/herdado/de/fora")
    launches = _Launches()
    app = _open_window_space(machine, space, launches)
    try:
        assert "CLAUDE_CONFIG_DIR" not in _first_env(launches)
    finally:
        _close(app)


def test_extensao_credencial_outros_espacos_mantem_o_ambiente(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """O espaço do Cursor não perde as variáveis herdadas."""
    from test_espacos import _Launches, _close, _dirs, _fake_electron, _machine, _open_space, _space

    _fake_electron(tmp_path, monkeypatch)
    machine = _machine(tmp_path)
    space = _space(machine, "workspace-acme", "ana", "acme-direct")
    for name in ("ANTHROPIC_API_KEY", "CLAUDECODE", "CLAUDE_CODE_SSE_PORT"):
        monkeypatch.setenv(name, "falso")
    launches = _Launches()
    app = _open_space(machine, space, None, launches)
    try:
        env = _first_env(launches)
        assert {"ANTHROPIC_API_KEY", "CLAUDECODE", "CLAUDE_CODE_SSE_PORT"} <= set(env)
    finally:
        _close(app)


def test_extensao_credencial_ramo_do_code_oss_do_path(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """O `code-oss` do PATH também recebe o ambiente limpo e a pasta da conta."""
    from test_espacos import _Launches
    from workspace_agent.desktop.window import open_window, window_environment, window_unset

    monkeypatch.setenv("ANTHROPIC_API_KEY", "falso")
    monkeypatch.setenv("CLAUDE_CODE_SSE_PORT", "1")
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", "/herdado")
    launches = _Launches()
    env = window_environment(listener_url="http://127.0.0.1:1", credential="c", space_id="x", config_dir="/conta/a")
    opened, _ = open_window(
        launch=launches,
        which=lambda name: "/usr/bin/code-oss" if name == "code-oss" else None,
        profile_dir=tmp_path / "perfil",
        code_oss=tmp_path / "sem-build",
        env=env,
        unset=window_unset("claude-extension", False),
    )
    assert opened
    sent = launches.options[0]["env"]
    assert "ANTHROPIC_API_KEY" not in sent and "CLAUDE_CODE_SSE_PORT" not in sent
    assert sent["CLAUDE_CONFIG_DIR"] == "/conta/a"
    assert window_unset("cursor", True) == () and window_unset("claude", True) == ()


def test_extensao_credencial_nada_escrito_nas_pastas_das_contas(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Nada escrito nas pastas das contas: criar, abrir, fechar e listar conversas não tocam `~/.claude` nem a pasta da conta."""
    from test_espacos import _close, _phone

    machine, space, home = _window_space(tmp_path, monkeypatch, "contas-claude/empresa")
    account = machine / "contas-claude" / "empresa"
    (account / "projects").mkdir(parents=True)
    (account / "conta.marcador").write_text("x", encoding="utf-8")
    (home / ".claude" / "login.marcador").write_text("x", encoding="utf-8")

    def snapshot(root: Path) -> dict[str, tuple[int, int]]:
        return {str(i): (i.stat().st_mtime_ns, i.stat().st_size) for i in root.rglob("*")}

    before = (snapshot(home / ".claude"), snapshot(account))
    app = _open_window_space(machine, space)
    try:
        assert _phone(app, "GET", "/conversas")[0] == 200
    finally:
        _close(app)
    assert (snapshot(home / ".claude"), snapshot(account)) == before


def test_extensao_credencial_extensao_fora_da_pasta_da_conta(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Extensão fora da pasta da conta: sessão do espaço no `~/.claude` numa conta não padrão vira aviso."""
    import builtins
    import os
    import time
    from test_espacos import _close
    from workspace_agent.claude.extension_sessions import WRONG_FOLDER, encode_project_dir

    machine, space, home = _window_space(tmp_path, monkeypatch, "contas-claude/empresa")
    app = _open_window_space(machine, space)
    try:
        settings = app.running.listener.editor_settings
        assert _space_document(settings)["detail"]["extension"]["warning"] == ""  # type: ignore[index]
        folder = home / ".claude" / "projects" / encode_project_dir(space.folders[0].path)
        folder.mkdir(parents=True)
        session = folder / "x.jsonl"
        session.write_text('{"segredo": "nunca lido"}\n', encoding="utf-8")
        later = time.time() + 60
        os.utime(session, (later, later))
        opened: list[str] = []
        real_open = builtins.open
        monkeypatch.setattr(builtins, "open", lambda file, *a, **k: (opened.append(str(file)), real_open(file, *a, **k))[1])
        detail = _space_document(settings)["detail"]
        assert detail["extension"]["warning"] == WRONG_FOLDER  # type: ignore[index]
        assert WRONG_FOLDER == "A extensão pode estar usando a pasta padrão do Claude, e não a desta conta."
        _space_document(settings)
        notes = [item.text for item in app.running.listener.journal.entries()]
        assert notes.count(WRONG_FOLDER) == 1
        assert not [path for path in opened if path.endswith("x.jsonl")]
        assert str(home) not in json.dumps(notes)
    finally:
        _close(app)


def test_extensao_credencial_conta_padrao_sem_aviso(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Na conta padrão a pasta do `~/.claude` é a certa: sem aviso."""
    from test_espacos import _close

    machine, space, _home = _window_space(tmp_path, monkeypatch, "default")
    app = _open_window_space(machine, space)
    try:
        assert app.running.listener.editor_settings.extension_warning is None
    finally:
        _close(app)


def test_extensao_pasta_da_conta_invalida_nao_abre_na_pasta_padrao(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Conta que não é a padrão com pasta insegura (`contas-claude` link): a janela não abre, nem com a variável herdada."""
    from test_espacos import _Launches, _close, _phone
    from workspace_agent.__main__ import ACCOUNT_FOLDER_REFUSED, show_window
    from workspace_agent.desktop.window import window_unset

    machine, space, home = _window_space(tmp_path, monkeypatch, "contas-claude/empresa")
    elsewhere = tmp_path / "outro-lugar"
    elsewhere.mkdir()
    (machine / "contas-claude").symlink_to(elsewhere, target_is_directory=True)
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", "/herdado/de/fora")
    launches = _Launches()
    app = _open_window_space(machine, space, launches)
    try:
        assert launches.options == [] and app.running.window_open is False
        texts = [(note.text, note.error) for note in app.running.listener.journal.entries()]
        assert (ACCOUNT_FOLDER_REFUSED, True) in texts
        assert "/" not in ACCOUNT_FOLDER_REFUSED
        # Pedir a janela depois também recusa, e a lista do celular segue vazia (`config_dir` nulo).
        assert show_window(app.running) == {"opened": False, "window": False}
        assert launches.options == []
        status, body = _phone(app, "GET", "/conversas")
        assert status == 200 and json.loads(body)["conversations"] == []
    finally:
        _close(app)
    assert not (home / ".claude" / "settings.json").exists()
    # Em qualquer conta de extensão, o `CLAUDE_CONFIG_DIR` herdado sai do ambiente (a conta válida o repõe em `env`).
    assert "CLAUDE_CONFIG_DIR" in window_unset("claude-extension", False)
    assert "CLAUDE_CONFIG_DIR" in window_unset("claude-extension", True)
