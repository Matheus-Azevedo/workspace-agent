const vscode = acquireVsCodeApi();
let doc = null;
let page = "Espaços";
let view = { kind: "list" };
// A extensão do Claude é o método padrão ao criar conta e espaço.
const DEFAULT_METHOD = "claude-extension";
let form = novoForm();
let menu = "";
let pendingPick = false;
let faltaMais = false;
// Adicionar conta em Contas: o provedor e o nome escolhidos (o formulário do Novo espaço guarda os seus em `form`).
let addProvider = DEFAULT_METHOD;
let addName = "";
let addKind = "default";
let api = null;
let apiSeq = 0;
let apiToast = null;
let apiBusy = false;
let foraDoAr = false;
let atualiza = null;
let notasAbertas = false;
const nav = document.getElementById("nav");
const corpo = document.getElementById("corpo");

function novoForm(extra) {
  return Object.assign(
    {
      name: "",
      color: "",
      account: "",
      folders: [],
      addKey: false,
      key: "",
      bringOld: true,
      provider: DEFAULT_METHOD,
      accountName: "",
      configKind: "default",
    },
    extra || {},
  );
}

function spaceById(id) {
  return ((doc && doc.spaces) || []).find((item) => item.id === id);
}

function accountLabel(item) {
  return [item.name, item.email, item.providerLabel].filter(Boolean).join(" · ");
}

window.addEventListener("message", (event) => {
  const data = event.data || {};
  if (data.only === "api") {
    chegouApi(data.api || {});
    return;
  }
  if (data.only === "updates") {
    chegouAtualizacoes(data.updates || {});
    return;
  }
  if (data.offline) {
    foraDoAr = true;
    apiBusy = false;
    corpo.innerHTML =
      '<div class="aviso falha">O Início não alcançou o processo. Feche esta janela e abra o atalho de novo.</div>';
    return;
  }
  doc = data;
  foraDoAr = false;
  respondeuTunel();
  const wasPick = pendingPick;
  if (doc.picked && pendingPick) {
    const list = view.kind === "folders" ? view.folders : form.folders;
    list.push({
      name: uniqueName(doc.picked.name, list),
      path: doc.picked.path,
    });
  }
  pendingPick = false;
  if (doc.created) {
    view = { kind: "list" };
    form = novoForm();
  }
  if (doc.added) {
    form.account = doc.added;
    form.addKey = false;
    form.key = "";
    form.provider = DEFAULT_METHOD;
    form.accountName = "";
    form.configKind = "default";
  }
  if (!doc.refused) {
    faltaMais = false;
    addProvider = DEFAULT_METHOD;
    addName = "";
    addKind = "default";
  }
  const stay = wasPick || doc.refused || (doc.notice && doc.notice.kind === "falha");
  const ask = (doc.celular || {}).retentionAsk;
  if (ask) view = { kind: "retention", days: ask.days, count: ask.count };
  if (doc.confirmAccount) {
    view = { kind: "confirmAccount", ...doc.confirmAccount };
    doc.notice = null;
  }
  const leaves = [
    "folders",
    "rename",
    "delete",
    "eraseAccount",
    "chooseAccount",
    "confirmAccount",
    "renameAccount",
  ];
  if (!stay && !doc.confirmAccount && leaves.includes(view.kind)) view = { kind: "list" };
  draw();
});

function draw() {
  if (!doc) return;
  nav.innerHTML =
    (doc.pages || ["Espaços", "Contas"])
      .map(
        (name) =>
          '<button type="button" data-page="' +
          esc(name) +
          '" class="' +
          (name === page ? "on" : "") +
          '">' +
          esc(name) +
          "</button>",
      )
      .join("") + guiaNoNav();
  let html = avisos();
  if (view.kind === "new") html += '<div class="form-largo">' + novo() + "</div>";
  else if (view.kind === "folders") html += '<div class="form-largo">' + pastas() + "</div>";
  else if (view.kind === "rename") html += '<div class="form-largo">' + renomear() + "</div>";
  else if (view.kind === "delete") html += apagarEspaco();
  else if (view.kind === "discardOld") html += descartarAntigos();
  else if (view.kind === "eraseAccount") html += apagarConta();
  else if (view.kind === "chooseAccount") html += escolherConta();
  else if (view.kind === "confirmAccount") html += confirmarConta();
  else if (view.kind === "replaceSecret") html += gerarOutro();
  else if (view.kind === "stopGuide") html += encerrarGuia();
  else if (view.kind === "claudePhone") html += ligarClaude();
  else if (view.kind === "retention") html += confirmarLimpeza();
  else if (view.kind === "installComputer") html += instalarComputador();
  else if (view.kind === "tunnelInstall") html += instalarCloudflared();
  else if (page === "Contas") html += contas();
  else if (page === "Celular") html += celular();
  else if (page === "API") html += paginaApi();
  else if (page === "Atualizações") html += paginaAtualizacoes();
  else html += lista();
  const volta = rolagemApi();
  corpo.innerHTML = html;
  volta();
  ligar();
}

function avisos() {
  const list = doc.notices && doc.notices.length ? doc.notices : doc.notice ? [doc.notice] : [];
  const fieldNotice = list.filter((item) => item && item.field);
  const shown = list.filter((item) => item && item.text && !item.field);
  return (
    shown
      .map(
        (item) =>
          '<div class="aviso ' +
          (item.kind === "ok" ? "" : esc(item.kind)) +
          '" role="status">' +
          esc(item.text) +
          "</div>",
      )
      .join("") +
    (fieldNotice.length && view.kind === "list" && page === "Espaços"
      ? '<div class="aviso falha" role="status">' + esc(fieldNotice[0].text) + "</div>"
      : "")
  );
}

function guiaNoNav() {
  const cel = doc.celular || {};
  if (!cel.guide) return '<span class="guia"><i class="ponto off"></i>Guia fora do ar</span>';
  if (cel.homeBusy)
    return '<span class="guia"><i class="ponto falha"></i>Sem escuta da casa</span>';
  return '<span class="guia"><i class="ponto"></i>Guia no ar</span>';
}

function ligar() {
  ligarApi();
  ligarAtualizacoes();
  nav.querySelectorAll("[data-page]").forEach((button) => {
    button.addEventListener("click", () => {
      page = button.getAttribute("data-page");
      corpo.scrollTop = 0;
      view = { kind: "list" };
      menu = "";
      apiToast = null;
      draw();
      if (naApi()) post({ action: "api" });
      if (naAtualizacoes()) post({ action: "updates" });
    });
  });
  corpo.querySelectorAll("[data-post]").forEach((button) => {
    button.addEventListener("click", () => {
      menu = "";
      const action = JSON.parse(button.getAttribute("data-post"));
      post(action);
      pediuTunel(action.action);
    });
  });
  corpo.querySelectorAll("[data-menu]").forEach((button) => {
    button.addEventListener("click", () => {
      const id = button.getAttribute("data-menu");
      menu = menu === id ? "" : id;
      draw();
    });
  });
  corpo.querySelectorAll("[data-go]").forEach((button) => {
    button.addEventListener("click", () => {
      const kind = button.getAttribute("data-go");
      const id = button.getAttribute("data-id") || "";
      const space = spaceById(id);
      menu = "";
      if (kind === "new") {
        form = novoForm();
        view = { kind: "new" };
      } else if (kind === "folders" && space) {
        view = { kind: "folders", id, folders: space.folders.map((item) => ({ ...item })) };
      } else if (kind === "rename" && space) {
        view = { kind: "rename", id, name: space.name, color: space.color };
      } else {
        view = { kind, id };
      }
      doc.notice = null;
      doc.notices = [];
      draw();
    });
  });
  corpo.querySelectorAll("[data-pair]").forEach((button) => {
    button.addEventListener("click", () => {
      const pair = ((doc.previous || {}).pairs || [])[Number(button.getAttribute("data-pair"))];
      if (!pair) return;
      form = novoForm({
        account: pair.account,
        folders: pair.path ? [{ name: pair.folder, path: pair.path }] : [],
      });
      view = { kind: "new" };
      doc.notice = null;
      doc.notices = [];
      draw();
    });
  });
  corpo.querySelectorAll("[data-color]").forEach((button) => {
    button.addEventListener("click", () => {
      syncFormFields();
      if (view.kind === "rename") view.color = button.getAttribute("data-color");
      else form.color = button.getAttribute("data-color");
      draw();
    });
  });
  corpo.querySelectorAll("[data-drop]").forEach((button) => {
    button.addEventListener("click", () => {
      syncFormFields();
      const list = view.kind === "folders" ? view.folders : form.folders;
      list.splice(Number(button.getAttribute("data-drop")), 1);
      draw();
    });
  });
  corpo.querySelectorAll("[data-move]").forEach((button) => {
    button.addEventListener("click", () => {
      syncFormFields();
      const list = view.kind === "folders" ? view.folders : form.folders;
      const from = Number(button.getAttribute("data-move"));
      const to = from + Number(button.getAttribute("data-by"));
      if (to < 0 || to >= list.length) return;
      const [moved] = list.splice(from, 1);
      list.splice(to, 0, moved);
      draw();
    });
  });
  const on = (id, run) => {
    const node = document.getElementById(id);
    if (node) node.addEventListener("click", run);
  };
  on("cancelar", () => {
    view = { kind: "list" };
    doc.notice = null;
    doc.notices = [];
    draw();
  });
  on("escolher", () => {
    syncFormFields();
    pendingPick = true;
    post({ action: "pickFolder" });
  });
  on("criar", () => {
    syncFormFields();
    const action = {
      action: "createSpace",
      name: form.name,
      color: form.color,
      account: form.account,
      folders: form.folders,
    };
    if (document.getElementById("trazer") && form.bringOld === false) action.bringOld = false;
    post(action);
  });
  on("gravar-pastas", () => {
    syncFormFields();
    post({ action: "updateFolders", id: view.id, folders: view.folders });
  });
  on("gravar-nome", () => {
    syncFormFields();
    post({ action: "renameSpace", id: view.id, name: view.name, color: view.color });
  });
  on("confirmar-descartar", () => {
    view = { kind: "list" };
    post({ action: "discardOld", confirm: true });
  });
  on("confirmar-apagar", () => post({ action: "deleteSpace", id: view.id, confirm: true }));
  on("confirmar-conta", () =>
    post({ action: "chooseAccount", id: view.id, account: value("conta-escolhida") }),
  );
  on("confirmar-troca-conta", () =>
    post({ action: "chooseAccount", id: view.id, account: view.account, confirm: true }),
  );
  on("salvar-nome-conta", () =>
    post({ action: "renameAccount", account: view.id, name: value("nome-conta") }),
  );
  on("confirmar-apagar-conta", () => post({ action: "eraseAccount", id: view.id, confirm: true }));
  on("confirmar-segredo", () => {
    view = { kind: "list" };
    post({ action: "replaceSecret", confirm: true });
  });
  on("confirmar-encerrar", () => {
    view = { kind: "list" };
    post({ action: "stopGuide", confirm: true });
  });
  const prazo = document.getElementById("prazo");
  if (prazo)
    prazo.addEventListener("change", () => {
      prazo.disabled = true;
      post({ action: "retention", days: Number(prazo.value) });
    });
  on("confirmar-limpeza", () => {
    const days = view.days;
    view = { kind: "list" };
    post({ action: "retention", days, confirm: true });
  });
  on("confirmar-claude", () => {
    view = { kind: "list" };
    post({ action: "claudePhone", on: true, confirm: true });
  });
  on("confirmar-instalar", () => {
    view = { kind: "list" };
    post({ action: "installComputer" });
  });
  on("confirmar-cloudflared", () => {
    view = { kind: "list" };
    post({ action: "tunnelInstall" });
  });
  on("copiar-app", () => {
    if (navigator.clipboard) navigator.clipboard.writeText(LINK_DO_APP).catch(() => {});
  });
  on("copiar-segredo", () => copiar("segredo"));
  on("copiar-casa", () => copiar("endereco-casa"));
  on("copiar-endereco", () => copiar("endereco-tunel"));
  on("chave-gravar", () => {
    syncFormFields();
    post({
      action: "addAccount",
      provider: form.provider,
      name: form.accountName,
      key: form.key,
      configKind: form.configKind,
    });
  });
  on("chave-cancelar", () => {
    form.addKey = false;
    form.key = "";
    draw();
  });
  on("adicionar-conta", () => {
    faltaMais = true;
    draw();
  });
  on("chave-gravar-conta", () => {
    addName = value("nome-conta-nova");
    addKind = value("config-kind") || "own";
    post({
      action: "addAccount",
      provider: addProvider,
      name: addName,
      key: value("chave"),
      configKind: addKind,
    });
  });
  on("chave-cancelar-conta", () => {
    faltaMais = false;
    addProvider = DEFAULT_METHOD;
    addName = "";
    addKind = "default";
    draw();
  });
  const provedor = document.getElementById("provedor");
  if (provedor) {
    provedor.addEventListener("change", () => {
      if (view.kind === "new") {
        syncFormFields();
        form.key = "";
      } else {
        addName = value("nome-conta-nova");
        addKind = value("config-kind") || addKind;
        addProvider = provedor.value;
      }
      draw();
    });
  }
  const select = document.getElementById("conta");
  if (select) {
    select.addEventListener("change", () => {
      syncFormFields();
      if (select.value === "__nova") {
        form.addKey = true;
        form.account = "";
      }
      draw();
    });
  }
}

document.addEventListener("click", (event) => {
  if (menu && !event.target.closest(".menu, [data-menu]")) {
    menu = "";
    draw();
  }
});

setInterval(() => {
  const install = doc && doc.desktop && doc.desktop.install;
  const cel = doc && doc.celular;
  const busy =
    (install && install.state === "running") || (cel && cel.cloudflared === "installing");
  if (busy && view.kind === "list") post({ action: "load" });
  const preparing = atualiza && atualiza.prepare && atualiza.prepare.state !== "idle";
  if (atualiza && (atualiza.searching || preparing) && naAtualizacoes())
    post({ action: "updates" });
}, 1000);
setInterval(() => {
  if (naApi() && !document.hidden && !apiBusy) post({ action: "api" });
  if (preparandoTunel() && view.kind === "list") post({ action: "load" });
}, 3000);
post({ action: "load" });
