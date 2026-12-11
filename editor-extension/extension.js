const vscode = require("vscode");
const shell = require("./shell.json");

function zoomTo(current, key) {
  let tenths = Math.round(current * 10);
  if (key === "0") tenths = 10;
  else if (key === "-" || key === "_") tenths -= 1;
  else if (key === "+" || key === "=") tenths += 1;
  else return current;
  const low = Math.round(shell.zoomMin * 10);
  const high = Math.round(shell.zoomMax * 10);
  tenths = Math.max(low, Math.min(high, tenths));
  return tenths / 10;
}

class Page {
  constructor(html) {
    this.html = html;
  }

  resolveWebviewView(webviewView) {
    webviewView.webview.options = { enableScripts: false };
    webviewView.webview.html = this.html;
  }
}

function keepChat() {
  return vscode.commands.executeCommand("workspaceAgent.chat.focus");
}

function show(command) {
  return Promise.resolve(vscode.commands.executeCommand(command)).then(keepChat, keepChat);
}

function activate(context) {
  let zoom = 1;
  const pages = {
    "workspaceAgent.worktree": "<h2>Worktree</h2>",
    "workspaceAgent.logs": "<h2>Logs</h2>",
    "workspaceAgent.extensoes":
      '<section><input type="search" aria-label="Buscar extensões" placeholder="Buscar extensões no Open VSX" /><h2>Instaladas</h2><h2>Recomendadas</h2></section>',
    "workspaceAgent.configuracoes": "<h2>Configurações</h2>",
    "workspaceAgent.chat": '<section aria-label="Chat"></section>',
  };
  for (const [id, html] of Object.entries(pages)) {
    context.subscriptions.push(vscode.window.registerWebviewViewProvider(id, new Page(html)));
  }
  context.subscriptions.push(
    vscode.commands.registerCommand("workspaceAgent.zoomIn", () => {
      zoom = zoomTo(zoom, "+");
    }),
    vscode.commands.registerCommand("workspaceAgent.zoomOut", () => {
      zoom = zoomTo(zoom, "-");
    }),
    vscode.commands.registerCommand("workspaceAgent.zoomReset", () => {
      zoom = zoomTo(zoom, "0");
    }),
    vscode.commands.registerCommand("workspaceAgent.arquivos", () => show("workbench.view.explorer")),
    vscode.commands.registerCommand("workspaceAgent.worktree", () => show("workspaceAgent.worktree.focus")),
    vscode.commands.registerCommand("workspaceAgent.terminal", () =>
      show("workbench.action.terminal.focus"),
    ),
    vscode.commands.registerCommand("workspaceAgent.logs", () => show("workspaceAgent.logs.focus")),
    vscode.commands.registerCommand("workspaceAgent.extensoes", () =>
      show("workspaceAgent.extensoes.focus"),
    ),
    vscode.commands.registerCommand("workspaceAgent.configuracoes", () =>
      show("workspaceAgent.configuracoes.focus"),
    ),
    vscode.commands.registerCommand("workspaceAgent.problemas", () =>
      show("workbench.actions.view.problems"),
    ),
    vscode.commands.registerCommand("workspaceAgent.linha", () => show("workbench.action.gotoLine")),
  );
}

function deactivate() {}

module.exports = { activate, deactivate, zoomTo };
