const vscode = acquireVsCodeApi();
const BACK =
  '<svg width="16" height="16" viewBox="0 0 24 24" aria-hidden="true"><path d="M15 6 9 12l6 6" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>';
const OUT =
  '<svg width="12" height="12" viewBox="0 0 16 16" aria-hidden="true"><path d="M6 3.5H3.5v9h9V10" fill="none" stroke="currentColor" stroke-width="1.3" stroke-linejoin="round"/><path d="M8.5 3.5H12.5V7.5" fill="none" stroke="currentColor" stroke-width="1.3" stroke-linejoin="round"/><path d="M12.2 3.8 7.2 8.8" fill="none" stroke="currentColor" stroke-width="1.3" stroke-linecap="round"/></svg>';
let doc = null;
let tab = "conta";
const open = {};
const tabs = document.querySelector(".cfg-tabs");
const painel = document.getElementById("painel");
const TAB_IDS = {
  Conta: "conta",
  Detalhes: "conta",
  Pastas: "pastas",
  Repositórios: "repositorios",
  "MCP e plugins": "mcp",
  Skills: "skills",
  Temas: "temas",
  App: "app",
  "Área de trabalho": "atalho",
};

// As abas vêm do documento: na janela de um espaço não há Pastas nem App, e a primeira é Detalhes.
function syncTabs() {
  const names = (doc && doc.tabs) || [];
  if (!names.length) return;
  const wanted = names.map((name) => TAB_IDS[name]).filter(Boolean);
  if (!wanted.includes(tab)) tab = wanted[0];
  tabs.innerHTML = names
    .filter((name) => TAB_IDS[name])
    .map(
      (name) =>
        '<button type="button" role="tab" data-cfg="' +
        TAB_IDS[name] +
        '" class="' +
        (TAB_IDS[name] === tab ? "on" : "") +
        '" aria-selected="' +
        String(TAB_IDS[name] === tab) +
        '">' +
        esc(name) +
        "</button>",
    )
    .join("");
}
tabs.addEventListener("click", (event) => {
  const button = event.target.closest("[data-cfg]");
  if (!button) return;
  tab = button.getAttribute("data-cfg");
  tabs.querySelectorAll("[role='tab']").forEach((item) => {
    const on = item === button;
    item.classList.toggle("on", on);
    item.setAttribute("aria-selected", String(on));
  });
  draw();
});
window.addEventListener("message", (event) => {
  const focused = document.activeElement && document.activeElement.id;
  const typed = {};
  painel.querySelectorAll("input[id], textarea[id], select[id]").forEach((input) => {
    typed[input.id] = input.value;
  });
  doc = event.data;
  open.installStarting = false;
  if (open.chavePosted && doc && doc.detail && !doc.detail.keyNotice) {
    open.chave = false;
    open.chavePosted = false;
  }
  // O formulário do Claude só fecha quando a gravação deu certo: o texto digitado não se perde.
  const recusado = !!(doc && doc.claude && doc.claude.notice);
  ["servidor", "skillClaude"].forEach((key) => {
    if (!open[key] || !open[key].saving) return;
    if (recusado) open[key].saving = false;
    else open[key] = null;
  });
  if (doc && doc.draft) {
    open.skillClaude = { ...doc.draft, editing: true };
    delete typed["claude-skill-texto"];
  }
  draw();
  painel.querySelectorAll("input[id], textarea[id], select[id]").forEach((input) => {
    if (typed[input.id] !== undefined && input.type !== "radio" && input.type !== "checkbox") {
      input.value = typed[input.id];
    }
  });
  const again = focused ? document.getElementById(focused) : null;
  if (again && again.setSelectionRange) {
    again.focus();
    again.setSelectionRange(again.value.length, again.value.length);
  }
});

function act(action) {
  return " data-post='" + esc(JSON.stringify(action)).replaceAll("'", "&#39;") + "'";
}

function draw() {
  if (!doc) {
    painel.innerHTML = espera("Carregando…");
    return;
  }
  syncTabs();
  const pages = { conta, pastas, repositorios, mcp, skills, temas, app, atalho };
  painel.innerHTML = (pages[tab] || conta)();
  painel.querySelectorAll("[data-post]").forEach((button) => {
    button.addEventListener("click", () => {
      post(JSON.parse(button.getAttribute("data-post")));
    });
  });
  painel.querySelectorAll("[data-open]").forEach((button) => {
    button.addEventListener("click", () => {
      const key = button.getAttribute("data-open");
      open[key] = !open[key];
      draw();
    });
  });
  painel.querySelectorAll(".pick-btn").forEach((button) => {
    button.addEventListener("click", () => {
      const list = button.parentElement.querySelector(".pick-list");
      list.hidden = !list.hidden;
      button.setAttribute("aria-expanded", String(!list.hidden));
    });
  });
  bind("chave-gravar", () => {
    post({
      action: "replaceKey",
      id: doc.detail.id,
      key: field("chave-nova"),
      confirmed: !!(doc.detail && doc.detail.keyAsk),
    });
    // O formulário fica aberto até a conta aceitar: a recusa e o pedido de confirmação voltam no documento.
    open.chavePosted = true;
  });
  bind("conta-editar-gravar", () => {
    const name = field("conta-editar-nome");
    if (!name.trim()) return;
    post({
      action: "editAccount",
      id: doc.detail.id,
      name,
      email: field("conta-editar-email"),
    });
    open.editar = false;
  });
  bind("skill-adicionar", () => {
    post({ action: "addSkill", name: field("skill-nome") });
    open.skill = false;
  });
  bind("conta-gravar", () => {
    const name = field("conta-nome");
    post({
      action: "addAccount",
      id: name
        .toLowerCase()
        .replace(/[^a-z0-9]+/g, "-")
        .replace(/^-|-$/g, ""),
      name,
      email: field("conta-email"),
      key: field("conta-chave"),
    });
    open.conta = false;
  });
  bind("mcp-adicionar", () => {
    post({
      action: "addServer",
      name: field("mcp-nome"),
      form: open.mcpForm || "computer",
      command: field("mcp-comando"),
      env: field("mcp-variaveis"),
      url: field("mcp-endereco"),
      headers: field("mcp-cabecalho"),
    });
    open.mcp = false;
    open.mcpNome = "";
  });
  painel.querySelectorAll("[data-form]").forEach((button) => {
    button.addEventListener("click", () => {
      open.mcpForm = button.getAttribute("data-form");
      open.mcpNome = field("mcp-nome");
      draw();
    });
  });
  painel.querySelectorAll("[data-origin]").forEach((button) => {
    button.addEventListener("click", () => {
      const origin = button.getAttribute("data-origin");
      if (origin === "machine") {
        post({ action: "addPlugin", origin });
        open.plugin = false;
        return;
      }
      open.pluginOrigin = origin;
      if (origin === "marketplace")
        post({ action: "searchMarket", text: open["busca-marketplace"] || "" });
      draw();
    });
  });
  bind("trazer-confirmar", () => {
    const id = field("trazer-espaco");
    if (id) post({ action: "bring", id });
  });
  bind("plugin-clonar", () => {
    post({ action: "addPlugin", origin: "repository", url: field("plugin-url") });
    open.plugin = false;
  });
  painel.querySelectorAll(".cfg-search").forEach((input) => {
    input.addEventListener("input", () => {
      open[input.id] = input.value;
      if (input.id === "busca-marketplace") {
        clearTimeout(open.marketTimer);
        open.marketTimer = setTimeout(
          () => post({ action: "searchMarket", text: input.value }),
          300,
        );
        return;
      }
      draw();
      const again = document.getElementById(input.id);
      if (again) {
        again.focus();
        again.setSelectionRange(again.value.length, again.value.length);
      }
    });
  });
  painel.querySelectorAll("[data-host]").forEach((button) => {
    button.addEventListener("click", () => {
      const host = button.getAttribute("data-host");
      const kind = button.getAttribute("data-repo") || "token";
      if (kind === "enter") {
        post({ action: "enterRepo", host });
        return;
      }
      if (kind === "client") {
        post({ action: "saveRepoClient", host, clientId: field("client-" + host) });
        open["repo-setup-" + host] = false;
        return;
      }
      post({ action: "connect", host, token: field("token-" + host) });
      open["repo-" + host] = false;
    });
  });
  bind("segredo-copiar", () => {
    const secret = doc.app && doc.app.secret;
    if (secret && navigator.clipboard) navigator.clipboard.writeText(secret);
  });
  bind("tunel-copiar", () => {
    const address = doc.app && doc.app.tunnelAddress;
    if (address && navigator.clipboard) navigator.clipboard.writeText(address);
  });
  // Instalar: a pergunta e o Não ficam no webview; só o Sim chega ao runtime.
  bind("instalar-abrir", () => {
    open.install = "ask";
    draw();
  });
  bind("instalar-nao", () => {
    open.install = false;
    draw();
  });
  bind("instalar-sim", () => {
    open.install = "run";
    open.installStarting = true;
    draw();
    post({ action: "install" });
  });
  bind("instalar-fechar", () => {
    open.install = false;
    draw();
  });
  bind("cloudflared-abrir", () => {
    open.cloudflared = true;
    draw();
  });
  bind("cloudflared-nao", () => {
    open.cloudflared = false;
    draw();
  });
  bind("cloudflared-sim", () => {
    open.cloudflared = false;
    draw();
    post({ action: "tunnelInstall" });
  });
}
// Cliques dos blocos do Claude e dos logins da máquina.
painel.addEventListener("click", (event) => {
  const alvo = event.target.closest("button");
  if (!alvo) return;
  if (alvo.dataset.confirma) {
    open.confirma = alvo.dataset.confirma;
    return draw();
  }
  open.confirma = "";
  if (alvo.dataset.editar) {
    const item = JSON.parse(alvo.dataset.editar);
    open.servidor = { ...item, editing: true };
    return draw();
  }
  if (alvo.id === "claude-novo") {
    open.servidor = open.servidor ? null : {};
    return draw();
  }
  if (alvo.id === "claude-gravar") {
    const form = open.servidor || {};
    post({
      action: "claudeSaveServer",
      editing: !!form.editing,
      name: form.editing ? form.name : valor("claude-nome").trim(),
      scope: form.editing ? form.scope : valor("claude-alcance"),
      folder: form.editing ? form.folder : valor("claude-pasta"),
      transport: valor("claude-tipo"),
      command: valor("claude-comando"),
      url: valor("claude-url"),
      secrets: valor("claude-segredos"),
    });
    form.saving = true;
  }
  if (alvo.id === "claude-instalar")
    post({ action: "claudePlugin", op: "install", name: valor("claude-plugin").trim() });
  if (alvo.id === "claude-mercado-gravar")
    post({ action: "claudeMarketplace", source: valor("claude-mercado") });
  if (alvo.id === "claude-skill-nova") {
    open.skillClaude = open.skillClaude
      ? null
      : {
          name: "",
          content: "---\nname: minha-skill\ndescription: Quando usar esta skill.\n---\n\n",
        };
    return draw();
  }
  if (alvo.id === "claude-skill-gravar") {
    const form = open.skillClaude || {};
    const destino = valor("claude-skill-destino").split(":");
    post({
      action: "claudeSaveSkill",
      editing: !!form.editing,
      name: form.editing ? form.name : valor("claude-skill-nome").trim(),
      group: form.editing ? form.group : destino[0],
      folder: form.editing ? form.folder : destino.slice(1).join(":"),
      content: valor("claude-skill-texto"),
    });
    form.saving = true;
  }
  if (alvo.id === "cli-entrar")
    post({ action: "cliLogin", tool: valor("cli-ferramenta"), host: valor("cli-host") });
});
// Trocar o tipo troca os campos sem perder o que já foi digitado no nome.
painel.addEventListener("change", (event) => {
  if (event.target.id !== "claude-tipo" || !open.servidor) return;
  if (!open.servidor.editing) {
    open.servidor.name = valor("claude-nome");
    open.servidor.scope = valor("claude-alcance");
    open.servidor.folder = valor("claude-pasta");
  }
  open.servidor.transport = event.target.value;
  draw();
});
post({ action: "load" });
