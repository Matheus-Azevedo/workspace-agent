const ICONE_PARAR_BALAO =
  '<svg viewBox="0 0 16 16" aria-hidden="true"><circle cx="8" cy="8" r="6.5" fill="none" stroke="currentColor" stroke-width="1.3"></circle><rect x="5.5" y="5.5" width="5" height="5" rx="1" fill="currentColor"></rect></svg>';

// Por que «Editar» está desabilitado agora (vazio: pode editar).
function motivoSemEditar() {
  if (agenteTrabalhando) return "Pare a run antes de editar";
  if (resumindo) return "Aguarde o resumo terminar";
  return "";
}

function ajustaCampoEdicao(campo) {
  campo.style.height = "auto";
  campo.style.height = Math.min(campo.scrollHeight + 2, 200) + "px";
}

// Com a run em curso, a última mensagem fora da fila ganha Parar dentro do balão, no lugar do
// «Editar». O botão que já está no balão certo fica: recriá-lo a cada documento comeria o clique.
function atualizaPararDoBalao() {
  const baloes = Array.from(fio.querySelectorAll("p.user")).filter(function (balao) {
    const marca = balao.previousElementSibling;
    return !(marca && marca.classList.contains("fila"));
  });
  const atual = agenteTrabalhando ? baloes[baloes.length - 1] : undefined;
  let parado = null;
  fio.querySelectorAll(".user-parar").forEach(function (botao) {
    if (botao.parentNode === atual) parado = botao;
    else botao.remove();
  });
  fio.querySelectorAll("p.user.em-curso").forEach(function (balao) {
    if (balao !== atual) balao.classList.remove("em-curso");
  });
  fio.querySelectorAll(".user-linha:not(.editando) .user-editar").forEach(function (botao) {
    botao.hidden = !!atual && botao.parentNode === atual.parentNode;
  });
  if (!atual || parado) return;
  const botao = document.createElement("button");
  botao.type = "button";
  botao.className = "user-parar";
  botao.setAttribute("data-parar", "");
  botao.setAttribute("aria-label", "Parar");
  botao.title = "Parar";
  botao.innerHTML = ICONE_PARAR_BALAO;
  atual.classList.add("em-curso");
  atual.appendChild(botao);
}

// Põe o fio de acordo com o estado: o botão «Editar» de cada mensagem (desabilitado com a run
// em curso ou durante o resumo) e o campo no lugar do balão da linha em edição. Roda depois de
// cada redesenho do fio, que recria os nós e perderia o campo.
function atualizaEdicao() {
  const motivo = motivoSemEditar();
  fio.querySelectorAll(".user-editar").forEach(function (botao) {
    botao.disabled = !!motivo;
    botao.title = motivo || "Editar mensagem";
  });
  atualizaPararDoBalao();
  fio.querySelectorAll(".user-linha.editando").forEach(function (linha) {
    if (edicao && Number(linha.getAttribute("data-line")) === edicao.line) return;
    const caixa = linha.querySelector(".user-edicao");
    if (caixa) linha.removeChild(caixa);
    linha.classList.remove("editando");
    const balao = linha.querySelector("p.user");
    if (balao) balao.hidden = false;
    const botao = linha.querySelector(".user-editar");
    if (botao) botao.hidden = false;
  });
  if (!edicao) return;
  const linha = fio.querySelector('.user-linha[data-line="' + edicao.line + '"]');
  if (!linha) return;
  let campo = linha.querySelector(".user-edit-campo");
  let dica = linha.querySelector(".user-edit-dica");
  const novo = !campo;
  if (novo) {
    const balao = linha.querySelector("p.user");
    if (balao) balao.hidden = true;
    const botao = linha.querySelector(".user-editar");
    if (botao) botao.hidden = true;
    linha.classList.add("editando");
    const caixa = document.createElement("div");
    caixa.className = "user-edicao";
    campo = document.createElement("textarea");
    campo.className = "user-edit-campo";
    campo.rows = 1;
    campo.placeholder = "Edit message...";
    campo.setAttribute("aria-label", "Editar mensagem");
    campo.value = edicao.texto;
    dica = document.createElement("p");
    dica.className = "user-edit-dica";
    caixa.appendChild(campo);
    caixa.appendChild(dica);
    linha.appendChild(caixa);
  }
  campo.disabled = edicao.enviando;
  const estado = edicao.enviando ? "enviando" : "livre";
  // Voltou de «Enviando…» (recusa ou falha de entrega): o campo reabre com o foco.
  const reabriu = estado === "livre" && dica.getAttribute("data-estado") === "enviando";
  if (dica.getAttribute("data-estado") !== estado) {
    dica.setAttribute("data-estado", estado);
    dica.textContent = "";
    if (edicao.enviando) {
      const giro = document.createElement("i");
      giro.className = "spin";
      dica.appendChild(giro);
      dica.appendChild(document.createTextNode("Enviando edição…"));
    } else {
      dica.textContent = "Enter envia · Esc cancela";
    }
  }
  ajustaCampoEdicao(campo);
  if ((novo || reabriu) && !edicao.enviando) {
    campo.focus();
    campo.setSelectionRange(campo.value.length, campo.value.length);
  }
}

function abreEdicao(linha) {
  if (motivoSemEditar()) return;
  const balao = linha.querySelector("p.user");
  const line = Number(linha.getAttribute("data-line"));
  if (!balao || !Number.isInteger(line)) return;
  avisoInfo = "";
  desenhaAviso();
  // O texto original vai junto no `edit`: o servidor só trunca se a linha do índice ainda
  // for essa (senão recusa com «O fio mudou»).
  const cru = linha.getAttribute("data-original");
  const original = cru === null ? balao.textContent : cru;
  edicao = {
    agente: focoDoFio,
    line: line,
    original: original,
    texto: original,
    enviando: false,
  };
  atualizaEdicao();
}

function cancelaEdicao() {
  edicao = null;
  avisoInfo = "";
  desenhaAviso();
  atualizaEdicao();
}

// Enter no campo: a ação `edit`. O servidor trunca o fio a partir da mensagem, inclusive ela, e
// recomeça a run com o texto novo; o agente muda, então o documento seguinte vem com outro
// `focused`. Sem envio otimista: um `edit` recusado deixa o campo aberto com o texto.
function enviaEdicao() {
  if (!edicao || edicao.enviando) return;
  const texto = edicao.texto.trim();
  if (!texto) return;
  const motivo = motivoSemEditar();
  if (motivo) {
    avisoInfo = motivo;
    desenhaAviso();
    return;
  }
  avisoInfo = "";
  desenhaAviso();
  edicao.enviando = true;
  // Parar continua aceito durante o envio da edição.
  agenteTrabalhando = true;
  atualizaAcaoComposer();
  atualizaEdicao();
  post({ action: "edit", line: edicao.line, original: edicao.original, text: texto });
}

// O documento fecha a edição: com o agente diferente do da edição (o `edit` troca o agente, e
// trocar de aba também) o estado cai; uma recusa tagueada `edit` reabre o campo com o texto.
function resolveEdicao(data) {
  if (!edicao) return;
  const foco = typeof data.focused === "string" ? data.focused : "";
  if (foco && foco !== edicao.agente) {
    edicao = null;
    return;
  }
  if (!edicao.enviando) return;
  if (data.error || data.refused) {
    edicao.enviando = false;
  } else if (data.acao === "edit") {
    edicao = null;
  }
}
