function limpaEscopo() {
  chaveAbas = "";
  abasAtuais = { tabs: [], focused: "" };
  chaveHistorico = "";
  aguardandoEnvio = false;
  envioPendente = "";
  antesDoEnvio = null;
  runErro = null;
  avisoLimite = null;
  avisoInfo = "";
  edicao = null;
  perguntaAberta = false;
  desenhaAviso();
  parandoTerminais.clear();
  escolhaTerminal.clear();
  desenhaTerminais([]);
  abas.textContent = "";
  historico.textContent = "";
  historico.hidden = true;
  fio.textContent = "";
  voltaASeguir();
  irFim.hidden = true;
  blocos = [];
  nodosBlocos = [];
  sujoDesde = Infinity;
  if (quadroFio) cancelAnimationFrame(quadroFio);
  quadroFio = 0;
}

function mostraTrocaConta() {
  limpaEscopo();
  vazio.hidden = true;
  carregando.hidden = false;
}

function desenha(data) {
  if (!data) return;
  if (data.action === "accountSwitch") {
    mostraTrocaConta();
    return;
  }
  const conta = String(data.account || "");
  const pasta = String(data.folder || "");
  if (
    (contaAtual && conta && conta !== contaAtual) ||
    (pastaAtual && pasta && pasta !== pastaAtual)
  ) {
    limpaEscopo();
  }
  if (conta) contaAtual = conta;
  if (pasta) pastaAtual = pasta;
  carregando.hidden = true;
  trocaRascunho(data);
  resolveEdicao(data);
  if (typeof data.focused === "string" && data.focused !== focoDoFio) {
    focoDoFio = data.focused;
    voltaASeguir();
  }
  fio.style.visibility = "";
  abasAtuais = { tabs: data.tabs || [], focused: data.focused || "" };
  const novaChaveAbas = JSON.stringify([abasAtuais.tabs, abasAtuais.focused]);
  if (novaChaveAbas !== chaveAbas) {
    chaveAbas = novaChaveAbas;
    desenhaAbas(data);
  }
  const novaChaveHistorico = JSON.stringify(data.history || []);
  if (novaChaveHistorico !== chaveHistorico) {
    chaveHistorico = novaChaveHistorico;
    desenhaHistorico(data);
  }
  if (data.error || data.refused) liberaPararTerminal();
  if (Array.isArray(data.terminals)) desenhaTerminais(data.terminals);
  if (aguardandoEnvio && envioPendente && !data.error && !fioTemPedido(data, envioPendente)) {
    desenhaResto(data, true);
    return;
  }
  vazio.hidden = !data.empty;
  aplicaFio(data);
  resumindo = !!data.summarizing;
  atualizaResumindo(resumindo);
  desenhaResto(data, false);
  atualizaEdicao();
}

function desenhaAbas(data) {
  abas.textContent = "";
  (data.tabs || []).forEach(function (tab) {
    const button = document.createElement("button");
    const on = tab.id === data.focused;
    button.type = "button";
    button.setAttribute("role", "tab");
    button.setAttribute("aria-selected", String(on));
    if (on) button.className = "on";
    const title = document.createElement("span");
    title.textContent = tab.title || "";
    button.appendChild(title);
    button.addEventListener("click", function () {
      post({ action: "select", id: tab.id });
    });
    const close = document.createElement("i");
    close.className = "x";
    close.setAttribute("aria-label", "Fechar");
    close.innerHTML =
      '<svg viewBox="0 0 16 16" aria-hidden="true"><path fill="currentColor" d="M13.85 13.1502C14.05 13.3502 14.05 13.6602 13.85 13.8602C13.75 13.9602 13.62 14.0102 13.5 14.0102C13.38 14.0102 13.24 13.9602 13.15 13.8602L8 8.71023L2.85 13.8602C2.75 13.9602 2.62 14.0102 2.5 14.0102C2.38 14.0102 2.24 13.9602 2.15 13.8602C1.95 13.6602 1.95 13.3502 2.15 13.1502L7.3 8.00023L2.15 2.85023C1.95 2.65023 1.95 2.34023 2.15 2.14023C2.35 1.94023 2.66 1.94023 2.86 2.14023L8.01 7.29023L13.16 2.14023C13.36 1.94023 13.67 1.94023 13.87 2.14023C14.07 2.34023 14.07 2.65023 13.87 2.85023L8.72 8.00023L13.87 13.1502H13.85Z"></path></svg>';
    close.addEventListener("click", function (event) {
      event.stopPropagation();
      fechaAbaNaTela(tab.id);
      post({ action: "close", id: tab.id });
    });
    button.appendChild(close);
    if (tab.id === ABA_PROVISORIA) button.style.pointerEvents = "none";
    abas.appendChild(button);
  });
}

// Antecipa o clique sem esperar o servidor. `chaveAbas` vazia faz o próximo documento
// redesenhar as abas, mesmo que seja igual ao anterior (pedido recusado ou perdido).
function desenhaAbasOtimistas(tabs, focused) {
  if (focused !== abasAtuais.focused) fio.style.visibility = "hidden";
  abasAtuais = { tabs: tabs, focused: focused };
  chaveAbas = "";
  desenhaAbas(abasAtuais);
}

function abaProvisoria() {
  return { id: ABA_PROVISORIA, title: "Novo chat" };
}

// O foco segue o servidor: sai a aba em foco, entra a última aberta; sem nenhuma, um chat novo.
function fechaAbaNaTela(id) {
  const tabs = abasAtuais.tabs.filter(function (tab) {
    return tab.id !== id;
  });
  if (!tabs.length) tabs.push(abaProvisoria());
  const segue = tabs.some(function (tab) {
    return tab.id === abasAtuais.focused;
  });
  desenhaAbasOtimistas(tabs, segue ? abasAtuais.focused : tabs[tabs.length - 1].id);
}

function desenhaHistorico(data) {
  historico.textContent = "";
  (data.history || []).forEach(function (item) {
    const button = document.createElement("button");
    button.type = "button";
    button.textContent = item.title || "";
    const where = document.createElement("small");
    where.textContent = [item.folder, item.account, item.open ? "salva" : "a aba foi fechada"]
      .filter(Boolean)
      .join(" · ");
    button.appendChild(where);
    button.addEventListener("click", function () {
      post({ action: "open", id: item.id });
      historico.hidden = true;
    });
    historico.appendChild(button);
  });
}

function desenhaResto(data, soMeta) {
  chipModo.textContent = data.mode || "Agente";
  desenhaChipModelo(data);
  document.querySelectorAll("#menu-modo [data-mode]").forEach(function (item) {
    item.classList.toggle("on", item.getAttribute("data-mode") === chipModo.textContent);
  });
  modelosCache = data.models || [];
  const semComandos = !slashCache.length;
  slashCache = Array.isArray(data.slash) ? data.slash : [];
  // O rascunho é restaurado antes de a lista chegar.
  if (semComandos && slashCache.length) pintaPedido();
  desenhaContexto(data.contextUsage || null);
  atualizaMenuSlash();
  const working = soMeta ? true : !!data.working;
  const mudou = working !== agenteTrabalhando;
  agenteTrabalhando = working;
  perguntaAberta = !!data.asking;
  atualizaAcaoComposer();
  if (mudou) atualizaEdicao();
  avisoLimite = data.notice && data.notice.text ? data.notice : null;
  runErro =
    data.runError && data.runError.message
      ? {
          title: String(data.runError.title || "Falha na run"),
          message: String(data.runError.message),
          requestId: String(data.runError.requestId || ""),
        }
      : null;
  desenhaAviso();
  if (data.error) {
    if (envioPendente && !textoPedido().trim()) {
      definePedido(envioPendente);
    }
    envioPendente = "";
    aguardandoEnvio = false;
    antesDoEnvio = null;
    // O aviso de uso já cobre "Não há consumo."; não repetir abaixo do composer.
    const noticeText = data.notice && data.notice.text ? String(data.notice.text) : "";
    if (data.acao === "summarize" || data.acao === "edit") {
      // Recusa de uma ação sem texto a devolver: o aviso do compositor, e não o toast.
      avisoInfo = String(data.error);
      erroAvisado = String(data.error);
      desenhaAviso();
    } else if (String(data.error) !== noticeText && erroAvisado !== String(data.error)) {
      erroAvisado = String(data.error);
      post({ action: "toast", text: String(data.error), error: true });
    } else {
      erroAvisado = String(data.error);
    }
    atualizaAcaoComposer();
  } else if (!soMeta && (!envioPendente || fioTemPedido(data, envioPendente))) {
    envioPendente = "";
    aguardandoEnvio = false;
    antesDoEnvio = null;
    erroAvisado = "";
  }
  if (data.refused && (data.acao === "edit" || data.acao === "summarize")) {
    // Recusa por regra de uma ação própria («O fio mudou.», «Pare a run antes de editar.»): o
    // aviso do compositor, e o campo da edição reabre com o texto.
    erroAvisado = String(data.refused);
    avisoInfo = erroAvisado;
    desenhaAviso();
  } else if (data.refused) {
    const texto = String(data.refused);
    if (erroAvisado !== texto) {
      erroAvisado = texto;
      post({ action: "toast", text: texto, error: true });
    }
  } else if (!data.error) {
    // Liberar o toast da recusa para o próximo steer falho.
    if (erroAvisado === "A mensagem não entrou.") erroAvisado = "";
  }
  // Os menus de modelo só se refazem quando a lista ou a escolha mudam, não a cada token.
  const novaChaveModelos = JSON.stringify([
    data.models || [],
    data.model || "",
    data.modelId || "",
  ]);
  if (novaChaveModelos === chaveModelos) return;
  chaveModelos = novaChaveModelos;
  const openMenu = !document.getElementById("menu-modelo").hidden;
  const openPanel = painelAtual;
  desenhaHomeModelo();
  if (openMenu && openPanel === "model") {
    abreListaModelos();
  } else if (openMenu && openPanel.indexOf("param:") === 0) {
    const paramId = openPanel.slice(6);
    const marked = modeloAtivo();
    const param = ((marked && marked.parameters) || []).find(function (item) {
      return item.id === paramId;
    });
    if (param) abreParametro(param);
    else fechaPainelModelo();
  } else if (openMenu) {
    fechaPainelModelo();
  }
  if (openMenu) posicionaMenuModelo();
}
