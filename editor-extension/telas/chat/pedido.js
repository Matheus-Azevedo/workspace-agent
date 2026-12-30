function escapeHtml(text) {
  return String(text || "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function marcaSlashNoTexto(text) {
  return marcaPedidoHtml(String(text || "").replace(/\n/g, " "));
}

function marcaPedidoHtml(text) {
  const raw = String(text || "");
  const hits = [];
  const slash =
    /(^|[^A-Za-z0-9_./-])(\/[A-Za-z0-9][A-Za-z0-9._-]*(?:\/[A-Za-z0-9][A-Za-z0-9._-]*)*)/g;
  const conhecidos = new Set(
    slashCache.map(function (item) {
      return item.name;
    }),
  );
  // «/compact» é apelido de «/summarize» e o menu não o lista.
  if (conhecidos.has("/summarize")) conhecidos.add("/compact");
  let match;
  while ((match = slash.exec(raw))) {
    const token = match[2].replace(/\.+$/, "");
    const start = match.index + match[1].length;
    const end = start + token.length;
    if (!conhecidos.has(token) || raw[end] === "/") continue;
    hits.push({
      start: start,
      end: end,
      kind: "slash",
      token: token,
      prefix: match[1],
      prefixAt: match.index,
    });
  }
  const url = /https?:\/\/[^\s<>"']+/g;
  while ((match = url.exec(raw))) {
    hits.push({
      start: match.index,
      end: match.index + match[0].length,
      kind: "link",
      token: match[0],
      prefix: "",
      prefixAt: match.index,
    });
  }
  hits.sort(function (a, b) {
    return a.start - b.start || b.end - a.end;
  });
  const kept = [];
  let limit = 0;
  hits.forEach(function (hit) {
    if (hit.start < limit) return;
    kept.push(hit);
    limit = hit.end;
  });
  let out = "";
  let last = 0;
  kept.forEach(function (hit) {
    if (hit.kind === "slash") {
      out += escapeHtml(raw.slice(last, hit.prefixAt));
      out += escapeHtml(hit.prefix);
    } else {
      out += escapeHtml(raw.slice(last, hit.start));
    }
    if (hit.kind === "slash") {
      out += '<span class="slash-cmd">' + escapeHtml(hit.token) + "</span>";
    } else {
      out += '<span class="composer-link">' + escapeHtml(hit.token) + "</span>";
    }
    last = hit.end;
  });
  out += escapeHtml(raw.slice(last));
  return out.split("\n").join("<br>");
}

function textoPedido() {
  if (!pedido) return "";
  return String(pedido.innerText || "")
    .replace(/\u00a0/g, " ")
    .replace(/\r/g, "");
}

function offsetPedido() {
  const sel = window.getSelection();
  if (!sel || sel.rangeCount === 0 || !pedido.contains(sel.focusNode)) {
    return textoPedido().length;
  }
  let count = 0;
  const endNode = sel.focusNode;
  const endOff = sel.focusOffset;
  function walk(node) {
    if (node === endNode && node.nodeType === Node.TEXT_NODE) {
      count += endOff;
      return true;
    }
    if (node.nodeType === Node.TEXT_NODE) {
      count += node.nodeValue.length;
      return false;
    }
    if (node.nodeName === "BR") {
      count += 1;
      return false;
    }
    const kids = node.childNodes;
    for (let i = 0; i < kids.length; i++) {
      if (node === endNode && i === endOff) return true;
      if (walk(kids[i])) return true;
    }
    return false;
  }
  walk(pedido);
  return count;
}

function colocaOffsetPedido(offset) {
  const target = Math.max(0, offset);
  const sel = window.getSelection();
  if (!sel) return;
  let left = target;
  function place(node) {
    if (node.nodeType === Node.TEXT_NODE) {
      const size = node.nodeValue.length;
      if (left <= size) {
        const range = document.createRange();
        range.setStart(node, left);
        range.collapse(true);
        sel.removeAllRanges();
        sel.addRange(range);
        return true;
      }
      left -= size;
      return false;
    }
    if (node.nodeName === "BR") {
      if (left === 0) {
        const range = document.createRange();
        range.setStartAfter(node);
        range.collapse(true);
        sel.removeAllRanges();
        sel.addRange(range);
        return true;
      }
      left -= 1;
      return false;
    }
    for (let i = 0; i < node.childNodes.length; i++) {
      if (place(node.childNodes[i])) return true;
    }
    return false;
  }
  if (!place(pedido)) {
    const range = document.createRange();
    range.selectNodeContents(pedido);
    range.collapse(false);
    sel.removeAllRanges();
    sel.addRange(range);
  }
}

function definePedido(text, reiniciaDesfazer) {
  const plain = String(text || "");
  pedido.innerHTML = plain ? marcaPedidoHtml(plain) : "";
  colocaOffsetPedido(plain.length);
  ajustaAlturaPedido();
  agendaRascunho();
  if (reiniciaDesfazer) zeraDesfazer(plain);
  else registraDesfazer(plain, plain.length);
}

function zeraDesfazer(texto) {
  passosDesfazer = [{ texto: texto, cursor: texto.length }];
  passoAtual = 0;
  tipoDesfazer = "";
}

// Texto igual ao do passo atual não empilha: é o que deixa o desfazer usar `definePedido`.
function registraDesfazer(texto, cursor, tipo, separa) {
  if (texto === passosDesfazer[passoAtual].texto) return;
  const agora = Date.now();
  const continua =
    !separa && !!tipo && tipo === tipoDesfazer && agora - quandoDesfazer < DESFAZER_PAUSA;
  if (continua) passosDesfazer.pop();
  else passosDesfazer.length = passoAtual + 1;
  passosDesfazer.push({ texto: texto, cursor: cursor });
  if (passosDesfazer.length > DESFAZER_MAX) passosDesfazer.shift();
  passoAtual = passosDesfazer.length - 1;
  tipoDesfazer = tipo || "";
  quandoDesfazer = agora;
}

// Antes da edição: guarda onde o cursor estava, para o desfazer voltar a ele.
function anotaCursorDesfazer() {
  const passo = passosDesfazer[passoAtual];
  const cursor = offsetPedido();
  if (cursor !== passo.cursor) tipoDesfazer = "";
  passo.cursor = cursor;
  const sel = window.getSelection();
  selecaoAntes = !!sel && !sel.isCollapsed;
}

function registraDigitacao(inputType, data) {
  const quebra = inputType === "insertLineBreak" || inputType === "insertParagraph";
  let tipo = "";
  if (quebra || inputType === "insertText") tipo = "insertText";
  else if (/^deleteContent/.test(inputType) && !selecaoAntes) tipo = inputType;
  const separa = quebra || selecaoAntes || /\s/.test(data || "");
  selecaoAntes = false;
  registraDesfazer(textoPedido(), offsetPedido(), tipo, separa);
}

// `direcao`: -1 desfaz, 1 refaz.
function andaDesfazer(direcao) {
  const passo = passosDesfazer[passoAtual + direcao];
  if (!passo) return;
  passoAtual += direcao;
  tipoDesfazer = "";
  const cursor = passo.cursor;
  definePedido(passo.texto);
  colocaOffsetPedido(cursor);
  slashIndice = 0;
  atualizaAcaoComposer();
}

function pintaPedido() {
  if (!pedido || pedindoComposicao) return;
  const plain = textoPedido();
  const caret = offsetPedido();
  const next = plain ? marcaPedidoHtml(plain) : "";
  if (pedido.innerHTML === next) {
    ajustaAlturaPedido();
    return;
  }
  pedido.innerHTML = next;
  colocaOffsetPedido(Math.min(caret, plain.length));
  ajustaAlturaPedido();
}

// `/summarize` e `/compact` exatos não são mensagem: viram a ação `summarize`, sem envio
// otimista e sem bloco do usuário. A recusa (run em curso) volta em `document.error`.
function ehComandoResumo(text) {
  return /^\/(summarize|compact)$/.test(String(text || "").trim());
}

function enviaPedido(delivery) {
  const text = textoPedido();
  if (!text.trim()) return;
  if (ehComandoResumo(text)) {
    avisoInfo = "";
    desenhaAviso();
    post({ action: "summarize" });
    definePedido("", true);
    atualizaAcaoComposer();
    fechaMenus();
    return;
  }
  // Com pergunta aberta a run espera a resposta: enfileirar travaria o pedido.
  const modo = delivery || (agenteTrabalhando && !perguntaAberta ? "queue" : "steer");
  envioPendente = text;
  aguardandoEnvio = true;
  mostraEnvioOtimista(text, modo);
  post({ action: "send", text: text, delivery: modo });
  definePedido("", true);
  atualizaAcaoComposer();
  fechaMenus();
}
const ICONE_ENVIAR =
  '<svg viewBox="0 0 16 16" aria-hidden="true"><path fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" d="M8 12.25V3.75M4.75 7L8 3.75 11.25 7"></path></svg>';

function tetoAlturaPedido() {
  const porViewport = Math.round(window.innerHeight * 0.4);
  return Math.max(44, Math.min(280, porViewport || 280));
}

function ajustaAlturaPedido() {
  if (!pedido || pedido.hidden) return;
  const max = tetoAlturaPedido();
  pedido.style.maxHeight = max + "px";
  pedido.style.height = "auto";
  const next = Math.min(Math.max(pedido.scrollHeight, 44), max);
  pedido.style.height = next + "px";
  pedido.style.overflowY = pedido.scrollHeight > max + 1 ? "auto" : "hidden";
}

function atualizaAcaoComposer() {
  const mic = document.getElementById("btn-mic");
  mic.classList.toggle("on", ditando);
  mic.setAttribute("aria-label", ditando ? "Stop Voice Input" : "Voice Input");
  mic.title = ditando ? "Stop and insert text" : "Voice Input";
  parar.hidden = !agenteTrabalhando || ditando;
  ajustaAlturaPedido();
  if (ditando) {
    enviar.setAttribute("aria-label", "Confirm dictation");
    enviar.title = "Confirm dictation";
    enviar.innerHTML =
      '<svg viewBox="0 0 16 16" aria-hidden="true"><path fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" d="M3.75 8.25l2.75 2.75 5.75-5.75"></path></svg>';
    return;
  }
  enviar.setAttribute("aria-label", agenteTrabalhando ? "Enfileirar" : "Enviar");
  enviar.title = agenteTrabalhando ? "Enfileirar (Enter). Alt+Enter envia já." : "Enviar";
  enviar.innerHTML = ICONE_ENVIAR;
  atualizaMenuSlash();
}
