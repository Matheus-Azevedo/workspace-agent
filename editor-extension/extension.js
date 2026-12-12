const { spawn } = require("child_process");
const fs = require("fs");
const http = require("http");
const os = require("os");
const path = require("path");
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

function listenerUrl() {
  const base = process.env.WORKSPACE_AGENT_LISTENER || "";
  return base.endsWith("/") ? base : base ? base + "/" : "";
}

function requestJson(url, body) {
  return new Promise((resolve) => {
    let target;
    try {
      target = new URL(url);
    } catch (_error) {
      resolve(null);
      return;
    }
    const payload = body ? JSON.stringify(body) : null;
    const req = http.request(
      {
        hostname: target.hostname,
        port: target.port,
        path: target.pathname,
        method: payload ? "POST" : "GET",
        headers: payload
          ? {
              "Content-Type": "application/json",
              "Content-Length": Buffer.byteLength(payload),
            }
          : {},
      },
      (res) => {
        const chunks = [];
        res.on("data", (chunk) => chunks.push(chunk));
        res.on("end", () => {
          try {
            resolve(JSON.parse(Buffer.concat(chunks).toString("utf8")));
          } catch (_error) {
            resolve(null);
          }
        });
      },
    );
    req.on("error", () => resolve(null));
    if (payload) req.write(payload);
    req.end();
  });
}

class WorktreePage {
  resolveWebviewView(webviewView) {
    webviewView.webview.options = { enableScripts: true };
    webviewView.webview.html =
      "<!DOCTYPE html><html lang=\"pt\"><body><h2>Worktree</h2><div id=\"arvores\"></div>" +
      "<script>const vscode=acquireVsCodeApi();window.addEventListener('message',(event)=>{" +
      "const root=document.getElementById('arvores');const names=(event.data&&event.data.worktrees)||[];" +
      "root.textContent=names.length?names.join('\\n'):'';});vscode.postMessage({action:'load'});</script></body></html>";
    webviewView.webview.onDidReceiveMessage(async (message) => {
      const base = listenerUrl();
      if (!base || !message || message.action !== "load") return;
      const data = await requestJson(base + "editor/configuracoes");
      if (data) webviewView.webview.postMessage(data);
    });
  }
}

class SettingsPage {
  resolveWebviewView(webviewView) {
    const html = fs.readFileSync(path.join(__dirname, "configuracoes.html"), "utf8");
    webviewView.webview.options = { enableScripts: true };
    webviewView.webview.html = html;
    webviewView.webview.onDidReceiveMessage(async (message) => {
      const base = listenerUrl();
      if (!base) return;
      const url = base + "editor/configuracoes";
      const data =
        !message || message.action === "load"
          ? await requestJson(url)
          : await requestJson(url, message);
      if (data) webviewView.webview.postMessage(data);
      applyTheme(message, data);
      if (
        data &&
        message &&
        (message.action === "selectFolder" || message.action === "pickFolder")
      ) {
        const chosen = (data.folders || []).find((item) => item.chosen);
        if (chosen && chosen.path) {
          vscode.commands.executeCommand("vscode.openFolder", vscode.Uri.file(chosen.path));
        }
      }
    });
  }
}

class ExtensionsPage {
  resolveWebviewView(webviewView) {
    const html = fs.readFileSync(path.join(__dirname, "extensoes.html"), "utf8");
    webviewView.webview.options = { enableScripts: true };
    webviewView.webview.html = html;
    webviewView.webview.onDidReceiveMessage(async (message) => {
      const base = listenerUrl();
      if (!base) return;
      const url = base + "editor/extensoes";
      const data =
        !message || message.action === "load"
          ? await requestJson(url)
          : await requestJson(url, message);
      if (data) webviewView.webview.postMessage(data);
    });
  }
}

class ChatPage {
  resolveWebviewView(webviewView) {
    const html = fs.readFileSync(path.join(__dirname, "chat.html"), "utf8");
    webviewView.webview.options = { enableScripts: true };
    webviewView.webview.html = html;
    webviewView.webview.onDidReceiveMessage(async (message) => {
      if (message && message.action === "openFile" && message.path) {
        const line = Math.max(1, Number(message.line) || 1) - 1;
        vscode.window.showTextDocument(vscode.Uri.file(message.path), {
          selection: new vscode.Range(line, 0, line, 0),
        });
        return;
      }
      const base = listenerUrl();
      if (!base) return;
      const url = base + "editor/chat";
      const data =
        !message || message.action === "load"
          ? await requestJson(url)
          : await requestJson(url, message);
      if (data) webviewView.webview.postMessage(data);
    });
  }
}

function applyTheme(message, data) {
  const theme = data && data.themes;
  if (!theme || !message) return;
  const action = message.action;
  if (action !== "load" && action !== "fileIcon" && action !== "theme" && action !== "productIcon") {
    return;
  }
  const config = vscode.workspace.getConfiguration();
  const target = vscode.ConfigurationTarget.Global;
  if ((action === "load" || action === "fileIcon") && theme.fileIconPaints !== false) {
    config.update("workbench.iconTheme", theme.fileIconId || undefined, target);
  }
  if (action === "load" || action === "theme") {
    config.update("workbench.colorTheme", theme.colorTheme, target);
  }
  if (action === "load" || action === "productIcon") {
    config.update("workbench.productIconTheme", theme.productIcon || "Default", target);
  }
}

function keepChat() {
  return vscode.commands.executeCommand("workspaceAgent.chat.focus");
}

function show(command) {
  return Promise.resolve(vscode.commands.executeCommand(command)).then(keepChat, keepChat);
}

function listenerFile() {
  const base = process.env.XDG_DATA_HOME || path.join(os.homedir(), ".local", "share");
  return path.join(base, "workspace-agent", "editor", "workspace-agent-listener.json");
}

function readListenerUrl() {
  if (process.env.WORKSPACE_AGENT_LISTENER) return process.env.WORKSPACE_AGENT_LISTENER;
  try {
    const data = JSON.parse(fs.readFileSync(listenerFile(), "utf8"));
    return typeof data.url === "string" ? data.url : "";
  } catch (_error) {
    return "";
  }
}

function startRuntime() {
  if (process.env.WORKSPACE_AGENT_LISTENER) return;
  const python = path.join(__dirname, "..", ".venv", "bin", "python");
  if (!fs.existsSync(python)) return;
  const root = path.join(__dirname, "..");
  const child = spawn(python, ["-m", "workspace_agent"], {
    cwd: root,
    env: {
      ...process.env,
      WORKSPACE_AGENT_JOINED: "1",
      PYTHONPATH: path.join(root, "src"),
    },
    detached: true,
    stdio: "ignore",
  });
  child.unref();
}

function askRuntimeToStop() {
  if (process.env.WORKSPACE_AGENT_LISTENER) return;
  const base = readListenerUrl();
  if (!base) return;
  let target;
  try {
    target = new URL(base);
  } catch (_error) {
    return;
  }
  const req = http.request({
    hostname: target.hostname,
    port: target.port,
    path: "/aplicativo/fechar",
    method: "POST",
  });
  req.on("error", () => {});
  req.end();
}

function activate(context) {
  startRuntime();
  let zoom = 1;
  const pages = {
    "workspaceAgent.logs": "<h2>Logs</h2>",
  };
  for (const [id, html] of Object.entries(pages)) {
    context.subscriptions.push(vscode.window.registerWebviewViewProvider(id, new Page(html)));
  }
  context.subscriptions.push(
    vscode.window.registerWebviewViewProvider("workspaceAgent.extensoes", new ExtensionsPage()),
    vscode.window.registerWebviewViewProvider("workspaceAgent.chat", new ChatPage()),
    vscode.window.registerWebviewViewProvider("workspaceAgent.worktree", new WorktreePage()),
    vscode.window.registerWebviewViewProvider(
      "workspaceAgent.configuracoes",
      new SettingsPage(),
    ),
  );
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

function deactivate() {
  askRuntimeToStop();
}

module.exports = { activate, deactivate, zoomTo, startRuntime, askRuntimeToStop };
