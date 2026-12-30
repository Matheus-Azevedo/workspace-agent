function blocoUsuario(text, delivery) {
  const mark =
    delivery === "queue"
      ? '<p class="steer-mark fila">Na fila</p>'
      : delivery === "steer" && agenteTrabalhando
        ? '<p class="steer-mark">Direcionamento</p>'
        : "";
  return (
    mark + '<p class="user">' + marcaPedidoHtml(String(text || "").replace(/\n/g, "\n")) + "</p>"
  );
}

function blocoTrabalhando() {
  return '<p class="working"><i class="spin"></i>Trabalhando</p>';
}

function blocoReconectando() {
  return '<p class="working reconectando"><i class="spin"></i>Reconectando…</p>';
}

function blocoResumindo() {
  return '<p class="working"><i class="spin"></i>Resumindo…</p>';
}

// «Resumindo…» não vem do fio do servidor (não há run): entra no fim enquanto
// `document.summarizing` é verdadeiro e sai quando acaba.
function atualizaResumindo(ativo) {
  const marca = blocoResumindo();
  const indice = blocos.lastIndexOf(marca);
  if (ativo && indice === -1) {
    blocos = blocos.concat([marca]);
    marcaFio(blocos.length - 1);
  } else if (!ativo && indice !== -1) {
    blocos = blocos.filter(function (item) {
      return item !== marca;
    });
    marcaFio(indice);
  }
}

function ehWorking(item) {
  return /class="working( reconectando)?"/.test(String(item));
}

// «Reconectando…» toma o lugar do último «Trabalhando» enquanto a extensão não alcança o
// processo; ao voltar, devolve o bloco que o fio tinha (o próximo documento corrige o resto).
let workingSubstituido = null;

function atualizaReconectando() {
  const reconectando = conexaoFalhas >= 1 && agenteTrabalhando;
  let indice = -1;
  for (let i = blocos.length - 1; i >= 0; i -= 1) {
    if (ehWorking(blocos[i])) {
      indice = i;
      break;
    }
  }
  if (reconectando) {
    if (indice === -1) {
      blocos = blocos.concat([blocoReconectando()]);
      workingSubstituido = { original: "", indice: blocos.length - 1 };
      marcaFio(blocos.length - 1);
    } else if (blocos[indice] !== blocoReconectando()) {
      workingSubstituido = { original: blocos[indice], indice: indice };
      blocos[indice] = blocoReconectando();
      marcaFio(indice);
    }
    return;
  }
  if (workingSubstituido && blocos[workingSubstituido.indice] === blocoReconectando()) {
    const volta = workingSubstituido;
    if (volta.original) blocos[volta.indice] = volta.original;
    else blocos = blocos.slice(0, volta.indice);
    marcaFio(volta.indice);
  }
  workingSubstituido = null;
}

function fioTemPedido(data, text) {
  if (!text) return false;
  // Compara o TEXTO das bolhas do usuário, não o HTML exato: o servidor guarda a mensagem
  // aparada e não troca `\n` por `<br>`, e o compositor costuma terminar com espaço ou quebra
  // (depois de uma menção, por exemplo). Com a string exata o eco nunca batia e a tela
  // descartava todo documento seguinte («Trabalhando» até recarregar a janela).
  const normaliza = function (valor) {
    return String(valor || "")
      .replace(/<br\s*\/?>/gi, " ")
      .replace(/<[^>]*>/g, "")
      .replace(/&lt;/g, "<")
      .replace(/&gt;/g, ">")
      .replace(/&quot;/g, '"')
      .replace(/&#x27;|&#39;/g, "'")
      .replace(/&amp;/g, "&")
      .replace(/\u00a0/g, " ")
      .replace(/\s+/g, " ")
      .trim();
  };
  const alvo = normaliza(text);
  if (!alvo) return false;
  const bolhas = /<p class="user">([\s\S]*?)<\/p>/g;
  const lista = [];
  if (Array.isArray(data.blocks)) lista.push.apply(lista, data.blocks);
  if (data.patch && Array.isArray(data.patch.blocks)) lista.push.apply(lista, data.patch.blocks);
  if (typeof data.threadHtml === "string" && data.threadHtml) lista.push(data.threadHtml);
  if (!lista.length && blocos.length) lista.push.apply(lista, blocos);
  return lista.some(function (item) {
    const html = String(item);
    bolhas.lastIndex = 0;
    let achou;
    while ((achou = bolhas.exec(html))) {
      if (normaliza(achou[1]) === alvo) return true;
    }
    return false;
  });
}

function mostraEnvioOtimista(text, delivery) {
  antesDoEnvio = { blocos: blocos.slice(), trabalhando: agenteTrabalhando };
  const user = blocoUsuario(text, delivery);
  const working = blocoTrabalhando();
  const semWorking = blocos.filter(function (item) {
    return !ehWorking(item);
  });
  const jaTem = semWorking.some(function (item) {
    return item === user || String(item).indexOf(blocoUsuario(text)) !== -1;
  });
  const base = jaTem ? semWorking : semWorking.concat([user]);
  const desde = Math.min(blocos.length, base.length - (jaTem ? 0 : 1));
  blocos = base.concat([working]);
  marcaFio(Math.max(0, desde));
  agenteTrabalhando = true;
  atualizaReconectando();
  atualizaAcaoComposer();
  vazio.hidden = true;
}

function distanciaAoFim() {
  return fio.scrollHeight - fio.scrollTop - fio.clientHeight;
}

function atualizaIrFim() {
  irFim.hidden = distanciaAoFim() < 40;
}

function seguirFim() {
  if (seguindo) {
    fio.scrollTop = fio.scrollHeight;
    topoPosto = fio.scrollTop;
  }
  atualizaIrFim();
}

function aoRolarFio() {
  const topo = fio.scrollTop;
  if (distanciaAoFim() < 40) {
    seguindo = true;
    descendo = false;
  } else if (!descendo && topo < topoPosto) {
    // Só subir desliga: o evento de uma rolagem para o fim pode chegar com o fio já menor.
    seguindo = false;
  }
  topoPosto = topo;
  atualizaIrFim();
}

function aoRedimensionarFio() {
  // O campo que encolhe pode trazer o fim à vista: volta a seguir.
  if (!seguindo) seguindo = distanciaAoFim() < 40;
  seguirFim();
}

function recalculaSeguindo() {
  descendo = false;
  seguindo = distanciaAoFim() < 40;
  atualizaIrFim();
}

function voltaASeguir() {
  seguindo = true;
  descendo = false;
}

function cancelaDescida() {
  if (descendo) recalculaSeguindo();
}

function descerAoFim() {
  seguindo = true;
  descendo = true;
  const calmo = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  fio.scrollTo({ top: fio.scrollHeight, behavior: calmo ? "auto" : "smooth" });
}

function marcaFio(desde) {
  if (desde < sujoDesde) sujoDesde = desde;
  if (!quadroFio) quadroFio = requestAnimationFrame(sincronizaFio);
}

function aplicaFio(data) {
  if (data.patch && Array.isArray(data.patch.blocks)) {
    // Só o sufixo que mudou desde a revisão que este webview mostra.
    const from = Math.max(0, Math.min(Number(data.patch.from) || 0, blocos.length));
    if (from === blocos.length && !data.patch.blocks.length) return;
    blocos = blocos.slice(0, from).concat(data.patch.blocks);
    marcaFio(from);
    return;
  }
  let novos = null;
  if (Array.isArray(data.blocks)) novos = data.blocks;
  else if (typeof data.threadHtml === "string") novos = data.threadHtml ? [data.threadHtml] : [];
  if (!novos) return;
  let igual = 0;
  while (igual < novos.length && igual < blocos.length && novos[igual] === blocos[igual]) {
    igual += 1;
  }
  if (igual === novos.length && igual === blocos.length) return;
  blocos = novos.slice();
  marcaFio(igual);
}

function sincronizaFio() {
  if (quadroFio) cancelAnimationFrame(quadroFio);
  quadroFio = 0;
  if (sujoDesde === Infinity) return;
  const desde = Math.min(sujoDesde, nodosBlocos.length);
  sujoDesde = Infinity;
  const abertos = Array.from(fio.querySelectorAll('.think[aria-expanded="true"]')).map(
    function (item) {
      return item.getAttribute("data-think");
    },
  );
  const atividades = Array.from(fio.querySelectorAll('.atividade-top[aria-expanded="true"]')).map(
    function (item) {
      const box = item.closest(".atividade");
      return box ? box.getAttribute("data-atividade") : "";
    },
  );
  const planos = Array.from(fio.querySelectorAll(".plano-doc")).map(function (item) {
    return item.open;
  });
  const resumos = Array.from(fio.querySelectorAll(".resumo-top")).map(function (item) {
    return item.getAttribute("aria-expanded") === "true";
  });
  const subagentes = Array.from(fio.querySelectorAll("details[data-sub][open]")).map(
    function (item) {
      return item.getAttribute("data-sub");
    },
  );
  // Saída de terminal que a pessoa rolou para cima (`column-reverse`: o fim é 0).
  const rolagens = new Map();
  fio.querySelectorAll("details.terminal[data-call]").forEach(function (item) {
    const saida = item.querySelector(".term-saida");
    if (saida && saida.scrollTop) rolagens.set(item.getAttribute("data-call"), saida.scrollTop);
  });
  const topo = fio.scrollTop;
  nodosBlocos.slice(desde).forEach(function (nodes) {
    nodes.forEach(function (node) {
      if (node.parentNode === fio) fio.removeChild(node);
    });
  });
  nodosBlocos.length = desde;
  const molde = document.createElement("template");
  const pedaco = document.createDocumentFragment();
  for (let index = desde; index < blocos.length; index += 1) {
    molde.innerHTML = blocos[index];
    const nodes = Array.from(molde.content.childNodes);
    nodosBlocos.push(nodes);
    nodes.forEach(function (node) {
      pedaco.appendChild(node);
    });
  }
  fio.appendChild(pedaco);
  abertos.forEach(function (key) {
    const item = fio.querySelector('.think[data-think="' + key + '"]');
    if (item) item.setAttribute("aria-expanded", "true");
  });
  atividades.forEach(function (key) {
    if (!key) return;
    const box = fio.querySelector('.atividade[data-atividade="' + key + '"] .atividade-top');
    if (box) box.setAttribute("aria-expanded", "true");
  });
  fio.querySelectorAll(".plano-doc").forEach(function (item, index) {
    if (planos[index]) item.open = true;
  });
  fio.querySelectorAll(".resumo-top").forEach(function (item, index) {
    if (resumos[index]) item.setAttribute("aria-expanded", "true");
  });
  fio.querySelectorAll("details[data-sub]").forEach(function (item) {
    if (subagentes.indexOf(item.getAttribute("data-sub")) !== -1) item.open = true;
  });
  fio.querySelectorAll("details.terminal[data-call]").forEach(function (item) {
    const call = item.getAttribute("data-call");
    if (escolhaTerminal.has(call)) item.open = escolhaTerminal.get(call);
    if (rolagens.has(call)) item.querySelector(".term-saida").scrollTop = rolagens.get(call);
  });
  atualizaEdicao();
  if (!seguindo && fio.scrollTop !== topo) fio.scrollTop = topo;
  seguirFim();
}

function respostas(form) {
  return Array.from(form.querySelectorAll(".ask-item")).map(function (item) {
    const other = item.querySelector(".ask-other");
    return Array.from(item.querySelectorAll("input:checked"))
      .map(function (input) {
        return input.value === "outro" ? (other ? other.value.trim() : "") : input.value;
      })
      .filter(Boolean)
      .join(", ");
  });
}
