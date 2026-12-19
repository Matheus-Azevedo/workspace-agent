const { spawn } = require("child_process");
const fs = require("fs");
const http = require("http");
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

function listenerUrl() {
  const base = process.env.WORKSPACE_AGENT_LISTENER || "";
  return base.endsWith("/") ? base : base ? base + "/" : "";
}

// A escuta do espaço recusa pedido sem a credencial interna que o runtime gerou na subida.
function listenerCredential() {
  if (process.env.WORKSPACE_AGENT_CREDENTIAL) return process.env.WORKSPACE_AGENT_CREDENTIAL;
  try {
    const data = JSON.parse(fs.readFileSync(listenerFile(), "utf8"));
    return typeof data.credential === "string" ? data.credential : "";
  } catch (_error) {
    return "";
  }
}

function authHeaders(extra) {
  const credential = listenerCredential();
  return credential ? { ...extra, Authorization: "Bearer " + credential } : { ...extra };
}

// Mantém a ligação local aberta entre long-polls: sem handshake TCP por atualização do fio.
const keepAlive = new http.Agent({ keepAlive: true, maxSockets: 4 });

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
        path: target.pathname + target.search,
        agent: keepAlive,
        method: payload ? "POST" : "GET",
        headers: authHeaders(
          payload
            ? {
                "Content-Type": "application/json",
                "Content-Length": Buffer.byteLength(payload),
              }
            : {},
        ),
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

// Chat visível: Configurações avisa a troca de conta/pasta para limpar o fio na hora.

class SettingsPage {
  resolveWebviewView(webviewView) {
    const html = fs.readFileSync(path.join(__dirname, "configuracoes.html"), "utf8");
    webviewView.webview.options = { enableScripts: true };
    webviewView.webview.html = html;
    let timer = null;
    const recheck = (data) => {
      if (timer) clearTimeout(timer);
      timer = null;
      if (data && data.pending && webviewView.visible) {
        timer = setTimeout(async () => {
          const base = listenerUrl();
          if (!base) return;
          const fresh = await requestJson(base + "editor/configuracoes");
          if (fresh) webviewView.webview.postMessage(fresh);
          recheck(fresh);
        }, 1500);
      }
    };
    webviewView.onDidDispose(() => {
      if (timer) clearTimeout(timer);
    });
    webviewView.webview.onDidReceiveMessage(async (message) => {
      const base = listenerUrl();
      if (!base) return;
      const url = base + "editor/configuracoes";
      const data =
        !message || message.action === "load"
          ? await requestJson(url)
          : await requestJson(url, message);
      if (data) webviewView.webview.postMessage(data);
      announce(data);
      recheck(data);
      if (data && data.installVsix) {
        try {
          await vscode.commands.executeCommand(
            "workbench.extensions.installExtension",
            vscode.Uri.file(data.installVsix),
          );
        } catch (_error) {
          return;
        }
        const fresh = await requestJson(url);
        if (fresh) webviewView.webview.postMessage(fresh);
        applyTheme({ action: "fileIcon" }, fresh);
        return;
      }
      applyTheme(message, data);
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
      if (data && data.uninstallId) {
        try {
          await vscode.commands.executeCommand(
            "workbench.extensions.uninstallExtension",
            data.uninstallId,
          );
        } catch (_error) {
          await vscode.commands.executeCommand("workbench.action.reloadWindow");
        }
      }
    });
  }
}

function citedUri(file) {
  if (path.isAbsolute(file)) return vscode.Uri.file(file);
  const folders = vscode.workspace.workspaceFolders || [];
  for (const folder of folders) {
    const candidate = path.join(folder.uri.fsPath, file);
    if (fs.existsSync(candidate)) return vscode.Uri.file(candidate);
  }
  return folders.length
    ? vscode.Uri.file(path.join(folders[0].uri.fsPath, file))
    : vscode.Uri.file(file);
}

class ChatPage {
  resolveWebviewView(webviewView) {
    const html = fs.readFileSync(path.join(__dirname, "chat.html"), "utf8");
    webviewView.webview.options = { enableScripts: true };
    webviewView.webview.html = html;
    // O que o webview mostra: a revisão do documento e a conversa. A escuta manda só o
    // sufixo de blocos que mudou depois dessa revisão (patch), ou o fio inteiro (blocks).
    let shown = { rev: "", agent: "" };
    let polling = false;
    let alive = true;
    const revNumber = (rev) => {
      const parts = String(rev || "").split(".");
      return { epoch: parts[0] || "", n: Number(parts[1] || 0) };
    };
    const query = () =>
      "rev=" + encodeURIComponent(shown.rev) + "&agent=" + encodeURIComponent(shown.agent);
    const accept = (data) => {
      if (!data) return false;
      if (data.patch) {
        // Patch sobre outra revisão chegou fora de ordem: descarta; o próximo ciclo corrige.
        if (data.patch.base !== shown.rev) return false;
      } else if (data.rev && shown.rev) {
        const now = revNumber(shown.rev);
        const incoming = revNumber(data.rev);
        if (now.epoch === incoming.epoch && incoming.n < now.n) return false;
      }
      if (data.rev) shown = { rev: String(data.rev), agent: String(data.focused || "") };
      webviewView.webview.postMessage(data);
      return true;
    };
    const poll = async () => {
      if (polling) return;
      polling = true;
      try {
        // Mantém long-poll enquanto a view está visível: também captura troca de conta idle.
        while (alive && webviewView.visible) {
          const base = listenerUrl();
          if (!base) {
            await new Promise((resolve) => setTimeout(resolve, 1000));
            continue;
          }
          const data = await requestJson(base + "editor/chat?wait=1&" + query());
          if (!data) {
            await new Promise((resolve) => setTimeout(resolve, 500));
            continue;
          }
          accept(data);
        }
      } finally {
        polling = false;
      }
    };
    const paint = async (message) => {
      const base = listenerUrl();
      if (!base) return;
      if (!message || message.action === "load") {
        // Webview novo (ou recarregado ao reabrir / trocar conta): pede o fio inteiro.
        shown = { rev: "", agent: "" };
        const data = await requestJson(base + "editor/chat");
        accept(data);
      } else {
        accept(await requestJson(base + "editor/chat?" + query(), message));
      }
      poll();
    };
    webviewView.webview.onDidReceiveMessage(async (message) => {
      if (message && message.action === "openFile" && message.path) {
        const line = Math.max(1, Number(message.line) || 1) - 1;
        vscode.window.showTextDocument(citedUri(String(message.path)), {
          selection: new vscode.Range(line, 0, line, 0),
        });
        return;
      }
      if (message && message.action === "copy") {
        await vscode.env.clipboard.writeText(String(message.text || ""));
        return;
      }
      if (
        message &&
        message.action === "openLink" &&
        /^(https?:|mailto:)/.test(String(message.href || ""))
      ) {
        vscode.env.openExternal(vscode.Uri.parse(String(message.href)));
        return;
      }
      if (message && message.action === "attach") {
        const picked = await vscode.window.showOpenDialog({
          canSelectMany: true,
          openLabel: "Anexar",
        });
        if (picked && picked.length) {
          webviewView.webview.postMessage({
            action: "attached",
            paths: picked.map((uri) => uri.fsPath),
          });
        }
        return;
      }
      if (message && message.action === "toast" && message.text) {
        const show = message.error
          ? vscode.window.showErrorMessage
          : vscode.window.showInformationMessage;
        void show(String(message.text));
        return;
      }
      if (message && message.action === "transcribe" && message.audio) {
        const base = listenerUrl();
        if (!base) {
          webviewView.webview.postMessage({
            action: "transcript",
            ok: false,
            text: "A escuta local não está disponível.",
          });
          return;
        }
        const result = await requestJson(base + "editor/transcribe", {
          audio: String(message.audio),
          rate: message.rate || 16000,
          lang: message.lang || "pt-BR",
        });
        webviewView.webview.postMessage({
          action: "transcript",
          ok: !!(result && result.ok),
          text: result && result.text ? String(result.text) : "Não foi possível transcrever a voz.",
          send: !!message.send,
        });
        return;
      }
      await paint(message);
    });
    webviewView.onDidChangeVisibility(() => {
      if (webviewView.visible) paint(null);
    });
    webviewView.onDidDispose(() => {
      alive = false;
    });
  }
}

function announce(data) {
  const toast = data && data.toast;
  if (!toast || !toast.text) return;
  const show = toast.error ? vscode.window.showErrorMessage : vscode.window.showInformationMessage;
  void show(String(toast.text));
}

function applyTheme(message, data) {
  const theme = data && data.themes;
  if (!theme || !message) return;
  const action = message.action;
  if (
    action !== "load" &&
    action !== "fileIcon" &&
    action !== "theme" &&
    action !== "productIcon"
  ) {
    return;
  }
  const config = vscode.workspace.getConfiguration();
  const target = vscode.ConfigurationTarget.Global;
  if ((action === "load" || action === "fileIcon") && theme.fileIconPaints !== false) {
    config.update("workbench.iconTheme", theme.fileIconId || null, target);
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

// `--user-data-dir` desta janela: `globalStorageUri` fica em `<dir>/User/globalStorage/<extensão>`.
let userDataDir = "";

function rememberUserDataDir(context) {
  const storage = context && context.globalStorageUri ? context.globalStorageUri.fsPath : "";
  userDataDir = storage ? path.resolve(storage, "..", "..", "..") : "";
}

// O espaço desta janela: o do ambiente, ou o de `espacos/<id>/editor` no `--user-data-dir`.
function spaceOfWindow() {
  if (process.env.WORKSPACE_AGENT_ESPACO) return process.env.WORKSPACE_AGENT_ESPACO;
  if (!userDataDir || path.basename(userDataDir) !== "editor") return "";
  const spaceDir = path.dirname(userDataDir);
  return path.basename(path.dirname(spaceDir)) === "espacos" ? path.basename(spaceDir) : "";
}

// O Início: janela sem espaço, aberta com `inicio/editor` no `--user-data-dir` (ou pelo ambiente).
function lobbyWindow() {
  if (process.env.WORKSPACE_AGENT_INICIO === "1") return true;
  if (process.env.WORKSPACE_AGENT_ESPACO || !userDataDir) return false;
  return (
    path.basename(userDataDir) === "editor" && path.basename(path.dirname(userDataDir)) === "inicio"
  );
}

function listenerFile() {
  if ((spaceOfWindow() || lobbyWindow()) && userDataDir) {
    return path.join(userDataDir, "workspace-agent-listener.json");
  }
  // Sem espaço e sem Início não há runtime desta cópia: a raiz antiga não é mais lida.
  return "";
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
  // O lock do espaço decide: se já há runtime dele, este sai na hora e a janela usa o que está no ar.
  const space = spaceOfWindow();
  // Uma janela que não é de espaço nem o Início não sobe runtime: o runtime de dados antigos saiu.
  if (!space && !lobbyWindow()) return;
  const args = space
    ? ["-m", "workspace_agent", "--espaco", space, "--joined"]
    : ["-m", "workspace_agent", "--inicio", "--joined"];
  const child = spawn(python, args, {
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
    headers: authHeaders({}),
  });
  req.on("error", () => {});
  req.end();
}

class LogsPage {
  resolveWebviewView(webviewView) {
    webviewView.webview.options = { enableScripts: true };
    webviewView.webview.html = fs.readFileSync(path.join(__dirname, "logs.html"), "utf8");
    const paint = async () => {
      const base = listenerUrl();
      if (!base) return;
      const data = await requestJson(base + "editor/logs");
      if (data) webviewView.webview.postMessage(data);
    };
    webviewView.webview.onDidReceiveMessage(paint);
    const timer = setInterval(() => {
      if (webviewView.visible) paint();
    }, 2000);
    webviewView.onDidDispose(() => clearInterval(timer));
  }
}

// A barra azul começa pelo nome do espaço. O nome vem da escuta do espaço; sem ela, do nome do workspace.
function showSpaceName(context) {
  const item = vscode.window.createStatusBarItem(vscode.StatusBarAlignment.Left, 10000);
  item.name = "Espaço";
  item.tooltip = "Espaço do workspace-agent";
  context.subscriptions.push(item);
  let tries = 0;
  const paint = async () => {
    const base = listenerUrl();
    const found = base ? await requestJson(base + "espaco") : null;
    if (found && found.name) {
      item.text = "◉ " + found.name;
      item.show();
      return;
    }
    if (tries++ < 30) setTimeout(paint, 1000);
  };
  const fallback = vscode.workspace.name
    ? String(vscode.workspace.name).replace(/ \(Workspace\)$/, "")
    : "";
  if (fallback) {
    item.text = "◉ " + fallback;
    item.show();
  }
  paint();
}

// O Início: uma página só, que ocupa a janela. Fala com a escuta do Início, com a credencial.
class LobbyPage {
  open() {
    const panel = vscode.window.createWebviewPanel(
      "workspaceAgent.inicio",
      "Início",
      vscode.ViewColumn.One,
      { enableScripts: true, retainContextWhenHidden: true },
    );
    panel.webview.html = fs.readFileSync(path.join(__dirname, "inicio.html"), "utf8");
    const send = async (message) => {
      const base = listenerUrl();
      if (!base) {
        panel.webview.postMessage({ offline: true });
        return;
      }
      const url = base + "inicio";
      const data =
        !message || message.action === "load"
          ? await requestJson(url)
          : await requestJson(url, message);
      panel.webview.postMessage(data || { offline: true });
    };
    panel.webview.onDidReceiveMessage(send);
    for (const command of [
      "workbench.action.closeSidebar",
      "workbench.action.closeAuxiliaryBar",
      "workbench.action.closePanel",
    ]) {
      Promise.resolve(vscode.commands.executeCommand(command)).catch(() => {});
    }
    return panel;
  }
}

function paintChrome() {
  const config = vscode.workspace.getConfiguration();
  const target = vscode.ConfigurationTarget.Global;
  const saved = config.inspect("workbench.colorCustomizations");
  const dark = {
    "statusBar.background": "#007ACC",
    "statusBar.noFolderBackground": "#007ACC",
    "statusBar.debuggingBackground": "#007ACC",
    "statusBar.foreground": "#FFFFFF",
    "statusBar.noFolderForeground": "#FFFFFF",
    "sideBar.border": "#3C3C3C",
  };
  const current = { ...((saved && saved.globalValue) || {}) };
  for (const key of Object.keys(dark)) delete current[key];
  config.update(
    "workbench.colorCustomizations",
    { ...current, "[Dark+]": { ...(current["[Dark+]"] || {}), ...dark } },
    target,
  );
  config.update("chat.agentsControl.enabled", "hidden", target);
}

function activateLobby() {
  startRuntime();
  new LobbyPage().open();
}

function activate(context) {
  rememberUserDataDir(context);
  if (lobbyWindow()) {
    activateLobby();
    return;
  }
  startRuntime();
  paintChrome();
  if (spaceOfWindow()) showSpaceName(context);
  context.subscriptions.push(
    vscode.window.registerWebviewViewProvider("workspaceAgent.extensoes", new ExtensionsPage()),
    vscode.window.registerWebviewViewProvider("workspaceAgent.chat", new ChatPage()),
    vscode.window.registerWebviewViewProvider("workspaceAgent.logs", new LogsPage()),
    vscode.window.registerWebviewViewProvider("workspaceAgent.visualizador", {
      resolveWebviewView(webviewView) {
        webviewView.webview.html = "";
      },
    }),
    vscode.window.registerWebviewViewProvider("workspaceAgent.configuracoes", new SettingsPage()),
  );
  context.subscriptions.push(
    // Ctrl+/−/0: zoom de UI padrão do workbench (workbench.action.zoom*), como no Cursor/VS Code.
    vscode.commands.registerCommand("workspaceAgent.arquivos", () =>
      show("workbench.view.explorer"),
    ),
    vscode.commands.registerCommand("workspaceAgent.visualizador", () =>
      show("workbench.view.extension.wa-visualizador"),
    ),
    vscode.commands.registerCommand("workspaceAgent.sourceControl", () =>
      show("workbench.view.scm"),
    ),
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
    vscode.commands.registerCommand("workspaceAgent.linha", () =>
      show("workbench.action.gotoLine"),
    ),
  );
}

function deactivate() {
  askRuntimeToStop();
}

module.exports = {
  activate,
  deactivate,
  zoomTo,
  startRuntime,
  askRuntimeToStop,
  spaceOfWindow,
  lobbyWindow,
  listenerFile,
  rememberUserDataDir,
};
