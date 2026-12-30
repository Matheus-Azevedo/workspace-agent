// O botão Conversas do espaço com a extensão do Claude. A lista da extensão só é relida quando abre, então uma
// conversa nova do celular demora a aparecer nela. Esta relê a cada clique e não toca na tela da extensão.
const vscode = require("vscode");

const COMMAND = "workspaceAgent.conversas";
// Comando da própria extensão do Claude: o primeiro argumento é o id da conversa, o terceiro é a coluna.
const OPEN = "claude-vscode.editor.open";
const FAILED = "Não foi possível ler as conversas. Use Atualizar para tentar de novo.";
const NONE = "Nenhuma conversa neste espaço.";
const BUSY =
  "O celular ainda está usando esta conversa. Aberta agora, ela não mostra o resto ao vivo.";
const ANYWAY = "Abrir assim mesmo";
// Sem a ponte, a extensão ignora a conversa que nasceu no celular e abriria uma aba vazia.
const UNLINKED =
  "Esta conversa começou no celular. Ligue «Claude pelo celular» em Início → Celular, feche e abra este espaço e tente de novo.";

const two = (value) => String(value).padStart(2, "0");

function dayOf(date, now) {
  const start = (value) => new Date(value.getFullYear(), value.getMonth(), value.getDate());
  const days = Math.round((start(now) - start(date)) / 86400000);
  if (days <= 0) return "Hoje";
  if (days === 1) return "Ontem";
  return two(date.getDate()) + "/" + two(date.getMonth() + 1) + "/" + date.getFullYear();
}

function stateOf(item) {
  if (item.phone) return ["device-mobile", "Em uso no celular"];
  return item.open ? ["circle-filled", "Aberta"] : ["circle-outline", "Fechada"];
}

// Um `$(nome)` no título viraria ícone: o editor lê isso em qualquer rótulo da lista.
function plain(text) {
  return String(text).replace(/\$\(/g, "$\u200b(");
}

function itemsOf(data, now) {
  if (!data || !Array.isArray(data.conversations)) return [{ label: FAILED, alwaysShow: true }];
  if (!data.conversations.length) return [{ label: NONE, alwaysShow: true }];
  const items = [];
  let day = "";
  for (const item of data.conversations) {
    const date = new Date(item.updatedAt);
    const known = !Number.isNaN(date.getTime());
    const current = known ? dayOf(date, now) : "Sem data";
    if (current !== day) {
      day = current;
      items.push({ label: day, kind: vscode.QuickPickItemKind.Separator });
    }
    const [icon, state] = stateOf(item);
    const hour = known ? two(date.getHours()) + ":" + two(date.getMinutes()) + " · " : "";
    items.push({
      label: "$(" + icon + ") " + plain(item.title || "Sem título"),
      description: hour + state,
      id: item.id,
      phone: item.phone === true,
      began: item.began === true,
    });
  }
  return items;
}

function openConversation(id, column) {
  return vscode.commands.executeCommand(OPEN, id, undefined, column, undefined, undefined, {
    programmatic: "pin-to-panel",
  });
}

// `read` devolve o documento de `GET /editor/conversas`, ou `null`; `column` diz a coluna do grupo do Claude;
// `linked` diz se esta janela tem a ponte com o celular.
function showConversations({ read, column, linked, space }) {
  const list = vscode.window.createQuickPick();
  list.title = space ? "Conversas de " + space : "Conversas";
  list.placeholder = "Buscar conversa";
  list.buttons = [{ iconPath: new vscode.ThemeIcon("refresh"), tooltip: "Atualizar" }];
  let turn = 0;
  let closed = false;
  const refresh = async () => {
    const mine = ++turn;
    list.busy = true;
    const data = await read();
    // Fechada, ou com uma leitura mais nova a caminho: esta não vale mais.
    if (closed || mine !== turn) return;
    const marked = list.activeItems[0] && list.activeItems[0].id;
    list.items = itemsOf(data, new Date());
    const again = marked && list.items.find((item) => item.id === marked);
    if (again) list.activeItems = [again];
    list.busy = false;
  };
  list.onDidTriggerButton(refresh);
  list.onDidAccept(async () => {
    const chosen = list.selectedItems[0];
    if (!chosen || !chosen.id) return;
    list.hide();
    if (chosen.began && !linked()) {
      vscode.window.showWarningMessage(UNLINKED);
      return;
    }
    if (chosen.phone && (await vscode.window.showWarningMessage(BUSY, ANYWAY)) !== ANYWAY) return;
    try {
      await openConversation(chosen.id, column());
    } catch (_error) {
      vscode.window.showErrorMessage("A extensão do Claude não abriu a conversa.");
    }
  });
  list.onDidHide(() => {
    closed = true;
    list.dispose();
  });
  list.show();
  return refresh();
}

module.exports = { COMMAND, showConversations };
