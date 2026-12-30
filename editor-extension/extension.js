const { spawn } = require("child_process");
const fs = require("fs");
const http = require("http");
const path = require("path");
const vscode = require("vscode");
const conversas = require("./conversas");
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

// Prazos e recuo da ligação com o processo, em ms. Sempre acima do pior caso do backend para a
// mesma operação: a extensão só declara «não entregue» quando o processo já teria respondido, e o
// texto devolvido ao compositor não duplica o pedido.
//   send: launch 45 s + open/resume 90 s = 135 s (chat sem run viva ou delivery «parallel»), logo 150 s.
//   stop: cancel 20 s + espera do pull 6 s + pull 5 s = cerca de 31 s, logo 45 s.
//   edit: abre um agente novo (launch 45 s + open 90 s = 135 s), o mesmo pior caso do `send`, logo 150 s.
//   summarize: acorda o agente e espera o resumo do modelo (DEADLINES["summarize"] = 120 s no backend,
//   mais o launch de 45 s), logo 180 s.
// O objeto é exportado e lido a cada uso: o teste reduz os valores.
const CONEXAO = {
  prazos: {
    send: 150000,
    stop: 45000,
    answer: 30000,
    padrao: 15000,
    poll: 20000,
    summarize: 180000,
  },
  recuo: [500, 1000, 2000, 4000, 5000],
};

// Ações da tela cuja perda a pessoa precisa ver, e a chave do prazo de cada uma. `retry` e `build`
// também chamam `send` no backend, então têm o prazo dele.
const PRAZO_DA_ACAO = {
  send: "send",
  retry: "send",
  build: "send",
  sendNow: "send",
  stop: "stop",
  stopTerminal: "stop",
  answer: "answer",
  edit: "send",
  summarize: "summarize",
};
const ACOES_ENTREGUES = Object.keys(PRAZO_DA_ACAO);
// Os campos que a escuta omite quando não mudaram (`TOP_FIELDS` em `chat.py`). O webview recebe sempre o
// documento completo: o ausente é preenchido aqui com o último valor recebido.
const CAMPOS_DO_TOPO = [
  "models",
  "modes",
  "slash",
  "search",
  "tabs",
  "history",
  "steps",
  "terminals",
  "contextUsage",
  "placeholder",
  "emptyText",
];

function prazoDe(action) {
  return ACOES_ENTREGUES.includes(action)
    ? CONEXAO.prazos[PRAZO_DA_ACAO[action]]
    : CONEXAO.prazos.padrao;
}

function recuoDe(falhas) {
  const recuo = CONEXAO.recuo;
  return recuo[Math.max(0, Math.min(falhas, recuo.length) - 1)];
}

// `options` é opt-in: sem ele a função devolve `null` em qualquer falha e não tem prazo, como os
// cerca de doze chamadores que testam `if (data)`. Com `{timeoutMs, offline}` o prazo é total e,
// com `offline:true`, a falha (rede, prazo ou resposta que não é JSON) devolve `{offline:true}`.
function requestJson(url, body, options) {
  const timeoutMs = options && options.timeoutMs > 0 ? options.timeoutMs : 0;
  const failure = options && options.offline ? { offline: true } : null;
  return new Promise((resolve) => {
    let settled = false;
    let timer = null;
    const finish = (value) => {
      if (settled) return;
      settled = true;
      if (timer) clearTimeout(timer);
      resolve(value);
    };
    let target;
    try {
      target = new URL(url);
    } catch (_error) {
      finish(null);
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
        res.on("error", () => finish(failure));
        res.on("close", () => finish(failure));
        res.on("end", () => {
          try {
            finish(JSON.parse(Buffer.concat(chunks).toString("utf8")));
          } catch (_error) {
            finish(failure);
          }
        });
      },
    );
    req.on("error", () => finish(failure));
    if (timeoutMs) {
      timer = setTimeout(() => {
        finish(failure);
        req.destroy();
      }, timeoutMs);
    }
    if (payload) req.write(payload);
    req.end();
  });
}

const PAGES = path.join(__dirname, "telas");

// Mostra uma tela de `telas/`: o editor carrega o estilo e o código dela, e nada de fora da pasta.
function showPage(webview, name) {
  const folder = path.join(PAGES, name);
  webview.options = { enableScripts: true, localResourceRoots: [vscode.Uri.file(PAGES)] };
  webview.html = fs
    .readFileSync(path.join(folder, name + ".html"), "utf8")
    .replaceAll("{{origem}}", webview.cspSource)
    .replace(/(href|src)="(\.\.?\/[^"]+)"/g, (_all, attribute, file) => {
      const address = webview.asWebviewUri(vscode.Uri.file(path.join(folder, file)));
      return attribute + '="' + address + '"';
    });
}

// Chat visível: Configurações avisa a troca de conta/pasta para limpar o fio na hora.

class SettingsPage {
  resolveWebviewView(webviewView) {
    showPage(webviewView.webview, "configuracoes");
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
      if (message && message.action === "openClaudePanel") {
        // É da janela, não do runtime: só no espaço com extensão.
        if (extensionSpace) await openClaudePanel();
        return;
      }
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
      // Login de MCP, gh ou glab: pergunta coisas e abre o navegador, então roda num terminal à vista.
      if (data && data.terminal) {
        const { name, command, cwd } = data.terminal;
        const terminal = vscode.window.createTerminal({ name, cwd });
        terminal.show();
        terminal.sendText(command);
      }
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
    showPage(webviewView.webview, "extensoes");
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
    showPage(webviewView.webview, "chat");
    // O que o webview mostra: a revisão do documento e a conversa. A escuta manda só o
    // sufixo de blocos que mudou depois dessa revisão (patch), ou o fio inteiro (blocks).
    let shown = { rev: "", agent: "" };
    // Último valor de cada campo do topo: a escuta só manda o campo que mudou depois de `shown.rev`.
    let topo = {};
    let polling = false;
    let alive = true;
    const revNumber = (rev) => {
      const parts = String(rev || "").split(".");
      return { epoch: parts[0] || "", n: Number(parts[1] || 0) };
    };
    const query = () =>
      "rev=" + encodeURIComponent(shown.rev) + "&agent=" + encodeURIComponent(shown.agent);
    // `acao` marca a resposta de uma ação cuja recusa a tela mostra no aviso do compositor (e não
    // como toast): o documento volta igual, com esse campo a mais.
    const accept = (data, acao) => {
      if (!data) return false;
      if (data.patch) {
        // Patch sobre outra revisão chegou fora de ordem: descarta; o próximo ciclo corrige.
        if (data.patch.base !== shown.rev) return false;
      } else if (data.rev && shown.rev) {
        const now = revNumber(shown.rev);
        const incoming = revNumber(data.rev);
        if (now.epoch === incoming.epoch && incoming.n < now.n) return false;
      }
      if (data.rev) {
        // Só a resposta com `patch` omite campos; o documento inteiro traz todos.
        const ausentes = data.patch ? CAMPOS_DO_TOPO.filter((campo) => !(campo in data)) : [];
        if (ausentes.some((campo) => !(campo in topo))) {
          // Campo ausente sem valor guardado: o próximo ciclo, sem revisão, traz o documento inteiro.
          shown = { rev: "", agent: "" };
          topo = {};
          return false;
        }
        data = { ...data };
        for (const campo of CAMPOS_DO_TOPO) {
          if (campo in data) topo[campo] = data[campo];
          else if (campo in topo) data[campo] = topo[campo];
        }
        shown = { rev: String(data.rev), agent: String(data.focused || "") };
      }
      webviewView.webview.postMessage(
        acao === "edit" || acao === "summarize" ? { ...data, acao } : data,
      );
      return true;
    };
    // Falhas seguidas de ligação com o processo; a tela mostra «Reconectando…» a partir da
    // primeira e o aviso «Falha de conexão» a partir da quinta.
    let falhas = 0;
    let avisouOffline = false;
    const falhou = () => {
      falhas += 1;
      avisouOffline = true;
      webviewView.webview.postMessage({ offline: true, falhas });
    };
    const voltou = () => {
      falhas = 0;
      if (!avisouOffline) return;
      avisouOffline = false;
      webviewView.webview.postMessage({ offline: false });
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
          const data = await requestJson(base + "editor/chat?wait=1&" + query(), null, {
            timeoutMs: CONEXAO.prazos.poll,
            offline: true,
          });
          if (data && data.offline === true) {
            falhou();
            await new Promise((resolve) => setTimeout(resolve, recuoDe(falhas)));
            continue;
          }
          voltou();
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
        topo = {};
        const data = await requestJson(base + "editor/chat", null, {
          timeoutMs: CONEXAO.prazos.padrao,
          offline: true,
        });
        // Falhar aqui não conta: o poll que sobe logo abaixo conta e avisa a tela.
        if (!data || data.offline !== true) {
          voltou();
          accept(data);
        }
      } else {
        const data = await requestJson(base + "editor/chat?" + query(), message, {
          timeoutMs: prazoDe(message.action),
          offline: true,
        });
        if (data && data.offline === true) {
          // Só o que a pessoa precisa ver perdido vira aviso; o poll cuida da conexão.
          if (ACOES_ENTREGUES.includes(message.action)) {
            webviewView.webview.postMessage({
              action: "naoEntregue",
              acao: message.action,
              text: message.action === "send" ? String(message.text || "") : undefined,
            });
          }
        } else {
          voltou();
          accept(data, message.action);
        }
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
      if (message && message.action === "reconectar") {
        // «Tentar de novo» do aviso «Falha de conexão»: só da extensão, o processo não sabe.
        falhas = 0;
        await paint(null);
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
  // Abrir a aba só preenche o que ainda não foi escolhido: regravar trocaria um tema escolhido no editor.
  const missing = (key) => {
    const saved = config.inspect(key);
    return action === "load" && (!saved || saved.globalValue === undefined);
  };
  if ((action === "fileIcon" || missing("workbench.iconTheme")) && theme.fileIconPaints !== false) {
    config.update("workbench.iconTheme", theme.fileIconId || null, target);
  }
  if (action === "theme" || missing("workbench.colorTheme")) {
    config.update("workbench.colorTheme", theme.colorTheme, target);
  }
  if (action === "productIcon" || missing("workbench.productIconTheme")) {
    config.update("workbench.productIconTheme", theme.productIcon || "Default", target);
  }
}

// Espaço com a extensão do Claude: o chat é o grupo Claude do editor, não a vista `workspaceAgent.chat`.
// Todo o resto depende do Code-OSS real ou da extensão do Claude; cada item diz se o spike 1.2 mediu.
const CLAUDE = {
  // Medido na 1.2: o `viewType` real é `mainThreadWebview-claudeVSCodePanel`.
  viewType: "claudeVSCodePanel",
  // Medido na 1.2: todos abrem a aba no grupo da própria extensão (que ela cria e trava sozinha).
  openLast: "claude-vscode.editor.openLast",
  newConversation: "claude-vscode.newConversation",
  // Medido na 1.2: com o grupo Claude sozinho, dá `[Visualizador vazio | Claude travado]`, 50/50.
  newGroupLeft: "workbench.action.newGroupLeft",
  // A confirmar na 1.2: foco e mover aba entre os dois grupos (a lista de Sessions também segue sem medir).
  focusGroup: "workbench.action.focusSecondEditorGroup",
  moveToLastGroup: "workbench.action.moveEditorToLastGroup",
  moveToFirstGroup: "workbench.action.moveEditorToFirstGroup",
  // Os dois comandos de mover agem no editor ativo do grupo em foco: antes de mover, o foco vai ao grupo da aba.
  focusNth: [
    "workbench.action.focusFirstEditorGroup",
    "workbench.action.focusSecondEditorGroup",
    "workbench.action.focusThirdEditorGroup",
    "workbench.action.focusFourthEditorGroup",
    "workbench.action.focusFifthEditorGroup",
    "workbench.action.focusSixthEditorGroup",
    "workbench.action.focusSeventhEditorGroup",
    "workbench.action.focusEighthEditorGroup",
  ],
  // A confirmar na 1.2: o Code-OSS só mostra a extensão instalada depois de recarregar.
  reload: "workbench.action.reloadWindow",
  // Freio contra laço: no máximo `limit` correções em `windowMs`, e `passes` por disparo.
  limit: 6,
  windowMs: 5000,
  passes: 4,
};

const MISSING_TAB = "workspaceAgent.extensaoAusente";
let extensionSpace = false;

function readSetting(section, key) {
  try {
    const config = vscode.workspace.getConfiguration(section);
    return config && typeof config.get === "function" ? config.get(key) : undefined;
  } catch (_error) {
    return undefined;
  }
}

function isClaudeTab(tab) {
  const type = tab && tab.input && typeof tab.input.viewType === "string" ? tab.input.viewType : "";
  return type === CLAUDE.viewType || type.endsWith("-" + CLAUDE.viewType);
}

function editorGroups() {
  const all = vscode.window.tabGroups ? Array.from(vscode.window.tabGroups.all) : [];
  return all.sort((a, b) => (a.viewColumn || 0) - (b.viewColumn || 0));
}

function run(command, ...args) {
  return Promise.resolve()
    .then(() => vscode.commands.executeCommand(command, ...args))
    .catch(() => undefined);
}

// Move a aba ativa de `group`: foca o grupo dela (por coluna) e só então roda o comando de mover.
async function moveActiveOf(group, command) {
  const focus = CLAUDE.focusNth[(group.viewColumn || 0) - 1];
  if (!focus) return false;
  await run(focus);
  await run(command);
  return true;
}

// Guardião das abas: o grupo Claude (o último) só tem abas do Claude, e o Claude nunca fica sem aba.
// Uma correção por passada, estado relido a cada uma; o freio impede laço entre o guardião e o workbench.
function createGuardian() {
  let running = false;
  let pending = false;
  let stopped = false;
  const stamps = [];
  const allowed = () => {
    const now = Date.now();
    while (stamps.length && now - stamps[0] > CLAUDE.windowMs) stamps.shift();
    if (stamps.length >= CLAUDE.limit) return false;
    stamps.push(now);
    return true;
  };
  // O guardião não cria nem trava grupo: a extensão cria e trava o dela; ele só garante o Visualizador à esquerda.
  const pass = async () => {
    const groups = editorGroups();
    const weight = (group) => group.tabs.filter(isClaudeTab).length;
    const holders = groups.filter((group) => weight(group) > 0);
    if (!holders.length) {
      if (!allowed()) return false;
      await run(CLAUDE.openLast);
      return true;
    }
    // O grupo Claude é o que tem mais abas do Claude (empate: o mais à direita).
    const claudeGroup = holders.reduce((best, group) =>
      weight(group) >= weight(best) ? group : best,
    );
    const claudeIsLast = groups.indexOf(claudeGroup) === groups.length - 1;
    for (const group of groups) {
      if (group !== claudeGroup && group.tabs.some((tab) => isClaudeTab(tab) && tab.isActive)) {
        if (!CLAUDE.focusNth[(group.viewColumn || 0) - 1]) continue;
        if (!allowed()) return false;
        return moveActiveOf(group, claudeIsLast ? CLAUDE.moveToLastGroup : CLAUDE.moveToFirstGroup);
      }
    }
    if (groups.length < 2) {
      if (!allowed()) return false;
      await run(CLAUDE.newGroupLeft);
      return true;
    }
    if (claudeGroup.tabs.some((tab) => !isClaudeTab(tab) && tab.isActive)) {
      if (!CLAUDE.focusNth[(claudeGroup.viewColumn || 0) - 1] || !allowed()) return false;
      return moveActiveOf(
        claudeGroup,
        claudeIsLast ? CLAUDE.moveToFirstGroup : CLAUDE.moveToLastGroup,
      );
    }
    return false;
  };
  const check = async () => {
    if (stopped) return;
    if (running) {
      pending = true;
      return;
    }
    running = true;
    try {
      for (let count = 0; count < CLAUDE.passes && !stopped; count += 1) {
        pending = false;
        if (!(await pass())) break;
      }
    } finally {
      running = false;
    }
    if (pending && !stopped) check();
  };
  return { check, stop: () => (stopped = true) };
}

function startGuardian(context) {
  const guardian = createGuardian();
  const tabs = vscode.window.tabGroups;
  if (tabs) {
    context.subscriptions.push(
      tabs.onDidChangeTabs(() => guardian.check()),
      tabs.onDidChangeTabGroups(() => guardian.check()),
    );
  }
  context.subscriptions.push({ dispose: guardian.stop });
  guardian.check();
  // O primeiro `openLast` pode vir antes de a extensão do Claude ativar: uma segunda olhada resolve.
  const retry = setTimeout(guardian.check, 2000);
  if (retry.unref) retry.unref();
  context.subscriptions.push({ dispose: () => clearTimeout(retry) });
  return guardian;
}

// «Abrir o painel do Claude» (Detalhes): foca o grupo Claude e, com o grupo sem conversa, reabre a última.
async function openClaudePanel() {
  await run(CLAUDE.focusGroup);
  const groups = editorGroups();
  const last = groups[groups.length - 1];
  if (!last || !last.tabs.some(isClaudeTab)) await run(CLAUDE.openLast);
}

function keepChat() {
  if (extensionSpace) return run(CLAUDE.focusGroup);
  return vscode.commands.executeCommand("workspaceAgent.chat.focus");
}

// O botão Conversas, no topo da aba do Claude.
async function openConversations() {
  const base = listenerUrl();
  const found = base ? await requestJson(base + "espaco") : null;
  return conversas.showConversations({
    space: found && found.name,
    read: () =>
      base
        ? requestJson(base + "editor/conversas", null, { timeoutMs: CONEXAO.prazos.padrao })
        : Promise.resolve(null),
    linked: () => Boolean(readSetting("claudeCode", "claudeProcessWrapper")),
    column: () => {
      const group = editorGroups().find((item) => item.tabs.some(isClaudeTab));
      return group && group.viewColumn;
    },
  });
}

// «A extensão do Claude não foi instalada.» com Tentar de novo: uma aba da janela, sem o guardião.
function openMissingTab(state) {
  const panel = vscode.window.createWebviewPanel(
    MISSING_TAB,
    "Extensão do Claude",
    vscode.ViewColumn.One,
    { enableScripts: true },
  );
  showPage(panel.webview, "extensao");
  const paint = (data) => panel.webview.postMessage(data || state);
  panel.webview.onDidReceiveMessage(async (message) => {
    const base = listenerUrl();
    if (!base) return;
    const retry = message && message.action === "retry";
    const data = await requestJson(base + "extensao", retry ? { action: "retry" } : null);
    if (data) paint(data);
    // A extensão instalada só aparece no Code-OSS depois de recarregar a janela.
    if (retry && data && data.state === "installed") await run(CLAUDE.reload);
  });
  paint(state);
  return panel;
}

// `GET /espaco` confirma o provedor; o `GET /extensao` decide entre guardar as abas e mostrar o aviso.
async function startExtensionSpace(context) {
  const base = listenerUrl();
  if (base) {
    const found = await requestJson(base + "espaco");
    if (found && found.provider && found.provider !== "claude-extension") {
      extensionSpace = false;
      await vscode.commands.executeCommand("setContext", "workspaceAgent.extensionSpace", false);
      return;
    }
  }
  const state = base ? await requestJson(base + "extensao") : null;
  // `installing`: a instalação ainda corre no runtime depois da espera dele; Tentar de novo espera por ela.
  if (
    state &&
    (state.state === "missing" || state.state === "installing" || state.state === "unsupported")
  ) {
    openMissingTab(state);
    return;
  }
  startGuardian(context);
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
    showPage(webviewView.webview, "logs");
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
    showPage(panel.webview, "inicio");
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
  extensionSpace = readSetting("workspaceAgent", "rightHalf") === "claudeEditor";
  vscode.commands.executeCommand("setContext", "workspaceAgent.extensionSpace", extensionSpace);
  context.subscriptions.push(
    vscode.window.registerWebviewViewProvider("workspaceAgent.extensoes", new ExtensionsPage()),
    ...(extensionSpace
      ? []
      : [vscode.window.registerWebviewViewProvider("workspaceAgent.chat", new ChatPage())]),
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
    vscode.commands.registerCommand(conversas.COMMAND, openConversations),
    vscode.commands.registerCommand(MISSING_TAB, async () => {
      const base = listenerUrl();
      const state = base ? await requestJson(base + "extensao") : null;
      openMissingTab(state || { state: "missing", version: "" });
    }),
  );
  if (extensionSpace) startExtensionSpace(context);
}

function deactivate() {
  askRuntimeToStop();
}

module.exports = {
  activate,
  CONEXAO,
  prazoDe,
  requestJson,
  deactivate,
  zoomTo,
  startRuntime,
  askRuntimeToStop,
  spaceOfWindow,
  lobbyWindow,
  listenerFile,
  rememberUserDataDir,
};
