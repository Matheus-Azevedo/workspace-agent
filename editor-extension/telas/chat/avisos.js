// A faixa «N terminais em segundo plano» / «N terminais rodando», uma linha por terminal ativo.
function desenhaTerminais(lista) {
  listaTerminais = lista;
  parandoTerminais.forEach(function (id) {
    if (
      !lista.some(function (item) {
        return item.id === id;
      })
    )
      parandoTerminais.delete(id);
  });
  const chave = JSON.stringify([lista, Array.from(parandoTerminais)]);
  // Sem mudança não recria: um botão refeito entre o apertar e o soltar perde o clique.
  if (chave === chaveTerminais) return;
  chaveTerminais = chave;
  terminais.hidden = !lista.length;
  const fundo = lista.every(function (item) {
    return item.state === "background";
  });
  terminaisTopo.textContent =
    lista.length +
    (lista.length === 1 ? " terminal " : " terminais ") +
    (fundo ? "em segundo plano" : "rodando");
  terminaisLista.textContent = "";
  lista.forEach(function (item) {
    const linha = document.createElement("li");
    const icone = document.createElement("span");
    icone.className = "term-ico";
    icone.setAttribute("aria-hidden", "true");
    icone.textContent = ">_";
    const nome = document.createElement("span");
    nome.className = "terminais-nome";
    nome.textContent = item.title || "";
    nome.title = item.title || "";
    linha.append(icone, nome);
    if (!fundo && item.state === "background") {
      const nota = document.createElement("small");
      nota.textContent = "em segundo plano";
      linha.appendChild(nota);
    }
    const botao = document.createElement("button");
    botao.type = "button";
    botao.className = "terminais-parar";
    botao.setAttribute("data-parar-terminal", item.id);
    botao.title = item.state === "running" ? "Para a run" : "Encerra o processo";
    botao.disabled = parandoTerminais.has(item.id);
    botao.textContent = botao.disabled ? "Parando…" : "Parar";
    linha.appendChild(botao);
    terminaisLista.appendChild(linha);
  });
}

function liberaPararTerminal() {
  if (!parandoTerminais.size) return;
  parandoTerminais.clear();
  desenhaTerminais(listaTerminais);
}

// O aviso acima do compositor: erro da run, falha de conexão e limite no mesmo componente.
function desenhaAviso() {
  const copiar = document.getElementById("aviso-copiar");
  const primario = document.getElementById("aviso-retry");
  let titulo = "";
  let msg = "";
  let acao = "";
  modoAviso = "";
  copiar.hidden = true;
  if (runErro) {
    modoAviso = "erro";
    titulo = runErro.title;
    msg = runErro.message;
    acao = "Tentar de novo";
    if (runErro.requestId) {
      copiar.hidden = false;
      // Outro pedido durante os 2 s de «Copiado!»: o rótulo volta a mostrar o id novo.
      if (copiadoTimer && copiadoId !== runErro.requestId) {
        clearTimeout(copiadoTimer);
        copiadoTimer = 0;
      }
      if (!copiadoTimer) copiar.textContent = "Copiar pedido (" + runErro.requestId + ")";
    }
  } else if (conexaoFalhas >= FALHAS_AVISO && !conexaoDispensada) {
    modoAviso = "conexao";
    titulo = "Falha de conexão";
    msg = "Não foi possível alcançar o Workspace Agent. Verifique a rede e tente de novo.";
    acao = "Tentar de novo";
  } else if (avisoInfo) {
    // Recusa de resumir ou de editar: só o texto e o X, sem ação.
    modoAviso = "info";
    msg = avisoInfo;
  } else if (avisoLimite) {
    modoAviso = "limite";
    msg = String(avisoLimite.text);
    acao = String(avisoLimite.link || "Mais uso");
  }
  aviso.hidden = !modoAviso;
  if (!modoAviso) return;
  primario.hidden = !acao;
  aviso.querySelector(".aviso-acoes").hidden = !acao && copiar.hidden;
  aviso.classList.toggle("com-titulo", !!titulo);
  document.getElementById("aviso-titulo").textContent = titulo;
  document.getElementById("aviso-msg").textContent = msg;
  primario.textContent = acao;
}

// A extensão avisa a ligação com o processo: {offline:true, falhas} e {offline:false}.
// Não passa por `desenha`, que tomaria isso por um documento vazio e limparia o fio.
function conexaoMudou(data) {
  if (data.offline) {
    conexaoFalhas = Math.max(1, Number(data.falhas) || 1);
  } else {
    conexaoFalhas = 0;
    conexaoDispensada = false;
  }
  atualizaReconectando();
  desenhaAviso();
}

// O pedido não chegou ao processo: devolve o texto e o fio como estavam e avisa.
function naoEntregue(data) {
  const acao = String(data.acao || "");
  if (acao === "send") {
    // O texto exato do POST que falhou; `envioPendente` só se a extensão não o trouxe.
    const texto = String(data.text || envioPendente || "");
    // Aviso tardio: o pedido já está no fio (o poll trouxe a linha), então chegou. Não há o
    // que devolver nem motivo para dizer que falhou.
    if (!antesDoEnvio && fioTemPedido({}, texto)) return;
    if (texto) {
      // A pessoa pode ter digitado outra coisa na espera: o texto perdido vem antes.
      const atual = textoPedido();
      definePedido(atual.trim() ? texto + "\n" + atual : texto);
    }
    if (antesDoEnvio) {
      const antes = antesDoEnvio.blocos;
      let igual = 0;
      while (igual < antes.length && igual < blocos.length && antes[igual] === blocos[igual])
        igual += 1;
      blocos = antes;
      agenteTrabalhando = antesDoEnvio.trabalhando;
      marcaFio(igual);
      // O índice guardado era do fio de antes do rollback: recalcula pelo fio devolvido.
      workingSubstituido = null;
      const preso = blocos.indexOf(blocoReconectando());
      if (preso !== -1) workingSubstituido = { original: blocoTrabalhando(), indice: preso };
      atualizaReconectando();
    } else {
      agenteTrabalhando = false;
    }
    antesDoEnvio = null;
    envioPendente = "";
    aguardandoEnvio = false;
    atualizaAcaoComposer();
    post({ action: "toast", text: "A mensagem não foi enviada.", error: true });
    // Enquanto o envio estava pendente o `desenha` não aplicou o fio e a extensão já avançou a
    // revisão: o rollback usa um fio velho. Pede o fio inteiro de novo.
    post({ action: "load" });
  } else if (acao === "stop" || acao === "stopTerminal") {
    liberaPararTerminal();
    post({ action: "toast", text: "Não foi possível parar. Tente de novo.", error: true });
  } else if (acao === "answer") {
    post({ action: "toast", text: "A resposta não foi enviada.", error: true });
  } else if (acao === "edit") {
    // A edição não chegou: o campo reabre com o texto digitado.
    if (edicao) {
      edicao.enviando = false;
      atualizaEdicao();
    }
    post({ action: "toast", text: "A edição não foi enviada.", error: true });
  } else if (acao === "summarize") {
    post({ action: "toast", text: "O pedido de resumo não foi enviado.", error: true });
  } else if (acao === "retry" || acao === "build" || acao === "sendNow") {
    // Sem texto a devolver: a ação sai do botão do fio ou do aviso, que continuam lá.
    post({ action: "toast", text: "A mensagem não foi enviada.", error: true });
  }
}
