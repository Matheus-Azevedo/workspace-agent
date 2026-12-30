// Tira o que venceu e o que passa do limite (as mais recentes ficam). Muda `composerDraft`.
function podaRascunhos() {
  const agora = Date.now();
  Object.keys(composerDraft).forEach(function (id) {
    const entrada = composerDraft[id];
    if (!entrada || agora - entrada.em > RASCUNHO_TTL) delete composerDraft[id];
  });
  Object.keys(composerDraft)
    .sort(function (a, b) {
      return composerDraft[b].em - composerDraft[a].em;
    })
    .slice(RASCUNHO_MAX)
    .forEach(function (id) {
      delete composerDraft[id];
    });
}

// Lê o estado guardado pelo editor (só o mapa de rascunhos) e descarta o que não vale mais.
function iniciaRascunhos() {
  composerDraft = {};
  let estado;
  try {
    estado = vscode.getState();
  } catch (_erro) {
    estado = null;
  }
  const salvo = estado && typeof estado === "object" ? estado.composerDraft : null;
  if (!salvo || typeof salvo !== "object") return;
  const agora = Date.now();
  let lidos = 0;
  Object.keys(salvo).forEach(function (id) {
    const entrada = salvo[id];
    lidos += 1;
    if (
      !entrada ||
      typeof entrada !== "object" ||
      typeof entrada.t !== "string" ||
      !entrada.t.trim() ||
      typeof entrada.em !== "number" ||
      entrada.em > agora + 60000
    )
      return;
    composerDraft[id] = {
      t: entrada.t,
      em: entrada.em,
      ep: typeof entrada.ep === "string" ? entrada.ep : "",
    };
  });
  podaRascunhos();
  // O que foi descartado não pode ficar no armazém do editor até a próxima digitação.
  if (Object.keys(composerDraft).length !== lidos) gravaRascunhos();
}

// O prazo (`em`) só renova quando o texto muda: trocar de aba ou restaurar o rascunho não o
// prolonga, senão um segredo colado nunca venceria.
function guardaRascunho(id, texto) {
  const atual = composerDraft[id];
  if (atual && atual.t === texto) return;
  composerDraft[id] = { t: texto, em: Date.now(), ep: epocaAtual };
}

// Guarda o texto do compositor sob a aba em foco; texto vazio apaga a entrada. A gravação no
// estado do webview espera o debounce.
function agendaRascunho() {
  if (typeof focoAtual !== "string" || !focoAtual) return;
  const texto = textoPedido();
  if (texto.trim()) guardaRascunho(focoAtual, texto);
  else delete composerDraft[focoAtual];
  clearTimeout(rascunhoTimer);
  rascunhoTimer = setTimeout(gravaRascunhos, RASCUNHO_DEBOUNCE);
}

function gravaRascunhos() {
  clearTimeout(rascunhoTimer);
  rascunhoTimer = 0;
  podaRascunhos();
  try {
    vscode.setState({ composerDraft: composerDraft });
  } catch (_erro) {
    // Sem estado do webview o rascunho só vive até recarregar.
  }
}

// A troca de aba vem do servidor (`data.focused`), não do clique: o texto do compositor é o
// da aba que sai até este ponto. Chamada no começo de `desenha`.
function trocaRascunho(data) {
  const novo = data && typeof data.focused === "string" ? data.focused : "";
  // Aba que saiu da lista (o servidor confirmou o fechamento) leva o rascunho junto. Descartar
  // no clique do `×` apagaria o texto de uma aba que o servidor recusou fechar.
  if (data && Array.isArray(data.tabs)) {
    const presentes = data.tabs.map(function (tab) {
      return tab.id;
    });
    let tirou = false;
    Object.keys(composerDraft).forEach(function (id) {
      if (presentes.indexOf(id) === -1 && id !== novo) {
        delete composerDraft[id];
        tirou = true;
      }
    });
    if (tirou) gravaRascunhos();
  }
  if (!novo) {
    // Sem aba aberta: o texto fica na tela e passa para a próxima aba que abrir.
    if (
      data &&
      Array.isArray(data.tabs) &&
      data.tabs.length === 0 &&
      typeof focoAtual === "string"
    ) {
      focoAtual = "";
    }
    return;
  }
  const epoca = String(data.rev || "").split(".")[0];
  if (epoca) epocaAtual = epoca;
  // `draft-N` de outro processo é outra aba com o mesmo nome.
  if (epoca) {
    Object.keys(composerDraft).forEach(function (id) {
      if (id.indexOf("draft-") === 0 && composerDraft[id].ep !== epoca) {
        delete composerDraft[id];
      }
    });
  }
  if (novo === focoAtual) return;
  const saiu = focoAtual;
  const abertas = Array.isArray(data.tabs)
    ? data.tabs.map(function (tab) {
        return tab.id;
      })
    : null;
  const saiuSumiu = typeof saiu === "string" && abertas !== null && abertas.indexOf(saiu) === -1;
  const texto = textoPedido();
  if (typeof saiu === "string" && saiu) {
    if (texto.trim() && !saiuSumiu) {
      guardaRascunho(saiu, texto);
    } else {
      delete composerDraft[saiu];
    }
    gravaRascunhos();
  }
  focoAtual = novo;
  const entrada = composerDraft[novo];
  // O envio de uma aba `draft-N` a troca pelo agente real: o texto digitado depois do envio
  // é da aba nova. O mesmo vale para o primeiro documento, se já havia texto.
  const adota =
    saiu === undefined || saiu === "" || (saiuSumiu && String(saiu).indexOf("draft-") === 0);
  if (entrada) definePedido(entrada.t, true);
  else if (adota && texto.trim()) agendaRascunho();
  else definePedido("", true);
}

// Apagar a conversa descarta o rascunho dela (fechar a aba é tratado em `trocaRascunho`, pela
// lista de abas do servidor).
function descartaRascunho(id) {
  delete composerDraft[id];
  if (id === focoAtual) focoAtual = null;
  gravaRascunhos();
}
