terminaisTopo.addEventListener("click", function () {
  terminaisTopo.setAttribute(
    "aria-expanded",
    String(terminaisTopo.getAttribute("aria-expanded") !== "true"),
  );
});
terminaisLista.addEventListener("click", function (event) {
  const botao = event.target.closest("[data-parar-terminal]");
  if (!botao || botao.disabled) return;
  const id = botao.getAttribute("data-parar-terminal");
  parandoTerminais.add(id);
  desenhaTerminais(listaTerminais);
  post({ action: "stopTerminal", id: id });
});

window.addEventListener("message", function (event) {
  const data = event.data;
  if (data && data.action === "attached" && Array.isArray(data.paths)) {
    const names = data.paths
      .map(function (path) {
        return String(path || "")
          .split(/[/\\]/)
          .pop();
      })
      .filter(Boolean);
    if (names.length) {
      const prefix = names
        .map(function (name) {
          return "@" + name;
        })
        .join(" ");
      definePedido((textoPedido() ? textoPedido().replace(/\s+$/, "") + " " : "") + prefix + " ");
      pedido.focus();
      atualizaAcaoComposer();
    }
    return;
  }
  if (data && data.action === "transcript") {
    if (!data.ok) {
      post({
        action: "toast",
        text: data.text || "Não foi possível transcrever a voz.",
        error: true,
      });
      return;
    }
    const fala = String(data.text || "").trim();
    if (!fala) return;
    definePedido((textoPedido() ? textoPedido().replace(/\s+$/, "") + " " : "") + fala);
    pedido.focus();
    atualizaAcaoComposer();
    return;
  }
  if (data && data.action === "naoEntregue") {
    naoEntregue(data);
    return;
  }
  if (data && typeof data.offline === "boolean") {
    conexaoMudou(data);
    return;
  }
  desenha(data);
});
document.getElementById("chat-novo").addEventListener("click", function () {
  const tabs = abasAtuais.tabs.filter(function (tab) {
    return tab.id !== ABA_PROVISORIA;
  });
  desenhaAbasOtimistas(tabs.concat(abaProvisoria()), ABA_PROVISORIA);
  vazio.hidden = true;
  // Sem `tabs`: nenhum rascunho é descartado antes de o servidor confirmar a lista.
  trocaRascunho({ focused: ABA_PROVISORIA });
  post({ action: "new" });
});
document.getElementById("chat-hist").addEventListener("click", function () {
  historico.hidden = !historico.hidden;
  document.getElementById("chat-hist").setAttribute("aria-expanded", String(!historico.hidden));
});
document.addEventListener("click", function (event) {
  if (!event.target.closest(".menu, .chip, .context-btn, #pedido, #chat-enviar")) fechaMenus();
  if (!event.target.closest("#chat-history, #chat-hist")) {
    historico.hidden = true;
    document.getElementById("chat-hist").setAttribute("aria-expanded", "false");
  }
});
window.addEventListener("resize", function () {
  ajustaAlturaPedido();
  if (!document.getElementById("menu-modelo").hidden) posicionaMenuModelo();
  if (!document.getElementById("menu-modo").hidden) posicionaMenuModo();
});
document.getElementById("btn-contexto").addEventListener("click", function (event) {
  event.stopPropagation();
  const menu = document.getElementById("menu-contexto");
  const abrir = menu.hidden;
  fechaMenus();
  if (abrir) {
    if (contextoCache) desenhaContexto(contextoCache);
    menu.hidden = false;
    document.getElementById("btn-contexto").setAttribute("aria-expanded", "true");
  }
});
document.getElementById("contexto-fechar").addEventListener("click", function (event) {
  event.stopPropagation();
  document.getElementById("menu-contexto").hidden = true;
  document.getElementById("btn-contexto").setAttribute("aria-expanded", "false");
});
document.getElementById("contexto-report").addEventListener("click", function (event) {
  event.preventDefault();
  post({ action: "openLink", href: document.getElementById("contexto-report").href });
});
document.getElementById("btn-anexo").addEventListener("click", function (event) {
  event.stopPropagation();
  post({ action: "attach" });
});
document.getElementById("btn-mic").addEventListener("click", function (event) {
  event.stopPropagation();
  iniciaDictacao();
});
document.getElementById("dictacao-cancelar").addEventListener("click", function (event) {
  event.stopPropagation();
  cancelaDictacao();
});
document.getElementById("dictacao-confirmar").addEventListener("click", function (event) {
  event.stopPropagation();
  confirmaDictacao();
});
// O «Desfazer» do editor chega como `execCommand`, que não dispara `beforeinput`.
const execNativo = document.execCommand;
document.execCommand = function (comando) {
  const nome = String(comando).toLowerCase();
  if ((nome === "undo" || nome === "redo") && document.activeElement === pedido) {
    if (!pedindoComposicao) andaDesfazer(nome === "undo" ? -1 : 1);
    return true;
  }
  return execNativo.apply(document, arguments);
};
pedido.addEventListener("beforeinput", function (event) {
  if (event.inputType === "historyUndo" || event.inputType === "historyRedo") {
    event.preventDefault();
    if (!pedindoComposicao) andaDesfazer(event.inputType === "historyUndo" ? -1 : 1);
    return;
  }
  if (!pedindoComposicao) anotaCursorDesfazer();
});
pedido.addEventListener("compositionstart", function () {
  anotaCursorDesfazer();
  pedindoComposicao = true;
});
pedido.addEventListener("compositionend", function (event) {
  pedindoComposicao = false;
  slashIndice = 0;
  pintaPedido();
  registraDigitacao("insertText", event.data);
  atualizaAcaoComposer();
  agendaRascunho();
});
pedido.addEventListener("input", function (event) {
  slashIndice = 0;
  if (!pedindoComposicao) {
    pintaPedido();
    registraDigitacao(event.inputType, event.data);
  }
  atualizaAcaoComposer();
  agendaRascunho();
});
pedido.addEventListener("keyup", function () {
  atualizaMenuSlash();
});
pedido.addEventListener("click", function (event) {
  if (event.target && event.target.closest && event.target.closest(".composer-link")) {
    event.preventDefault();
  }
  atualizaMenuSlash();
});
pedido.addEventListener("keydown", function (event) {
  const tecla = String(event.key || "").toLowerCase();
  const desfaz = tecla === "z" && !event.shiftKey;
  const refaz = (tecla === "z" && event.shiftKey) || (tecla === "y" && event.ctrlKey);
  if ((event.ctrlKey || event.metaKey) && !event.altKey && (desfaz || refaz)) {
    if (pedindoComposicao || event.isComposing) return;
    event.preventDefault();
    // Sem isto o editor também recebe a tecla e desfaz uma segunda vez.
    event.stopPropagation();
    andaDesfazer(desfaz ? -1 : 1);
    return;
  }
  const menuAberto = !document.getElementById("menu-slash").hidden;
  if (menuAberto && event.key === "ArrowDown") {
    event.preventDefault();
    if (!slashVisivel.length) return;
    slashIndice = (slashIndice + 1) % slashVisivel.length;
    marcaItemSlash();
    return;
  }
  if (menuAberto && event.key === "ArrowUp") {
    event.preventDefault();
    if (!slashVisivel.length) return;
    slashIndice = (slashIndice - 1 + slashVisivel.length) % slashVisivel.length;
    marcaItemSlash();
    return;
  }
  if (menuAberto && event.key === "Escape") {
    event.preventDefault();
    fechaMenuSlash();
    return;
  }
  if (menuAberto && event.key === "Tab" && slashVisivel.length) {
    event.preventDefault();
    escolheSlash(slashVisivel[slashIndice].name);
    return;
  }
  if (event.key !== "Enter" || event.shiftKey || event.isComposing) return;
  event.preventDefault();
  if (ditando) {
    confirmaDictacao();
    return;
  }
  if (menuAberto && slashVisivel.length) {
    escolheSlash(slashVisivel[slashIndice].name);
    return;
  }
  if (event.altKey && agenteTrabalhando) {
    enviaPedido("steer");
    return;
  }
  enviaPedido();
});
window.addEventListener("keydown", function (event) {
  if (ditando && event.key === "Escape") {
    event.preventDefault();
    cancelaDictacao();
    return;
  }
  if (!(event.ctrlKey || event.metaKey) || !event.shiftKey || event.code !== "Space") return;
  const tag = (event.target && event.target.tagName) || "";
  if (tag === "INPUT" && event.target.type !== "text") return;
  if (tag === "TEXTAREA") return;
  event.preventDefault();
  iniciaDictacao();
});
chipModo.addEventListener("click", function () {
  abreMenu("menu-modo", chipModo);
});
document.getElementById("menu-modo").addEventListener("click", function (event) {
  const button = event.target.closest("[data-mode]");
  if (!button) return;
  post({ action: "mode", mode: button.getAttribute("data-mode") });
  document.getElementById("menu-modo").hidden = true;
});
chipModelo.addEventListener("click", function () {
  const menu = document.getElementById("menu-modelo");
  const abrir = menu.hidden;
  fechaMenus();
  if (abrir) {
    desenhaHomeModelo();
    fechaPainelModelo();
    menu.hidden = false;
    chipModelo.setAttribute("aria-expanded", "true");
    posicionaMenuModelo();
  }
});
document.getElementById("modelo-busca").addEventListener("input", filtraModelos);
document.getElementById("modelo-panel").addEventListener("mouseenter", function () {
  clearTimeout(esperaPainel);
});
document.getElementById("uso-dispensar").addEventListener("click", function () {
  if (modoAviso === "erro") {
    runErro = null;
    post({ action: "dismissError" });
  } else if (modoAviso === "conexao") {
    conexaoDispensada = true;
  } else if (modoAviso === "info") {
    avisoInfo = "";
  } else {
    avisoLimite = null;
    post({ action: "dismiss" });
  }
  desenhaAviso();
});
document.getElementById("aviso-copiar").addEventListener("click", function () {
  if (!runErro || !runErro.requestId) return;
  post({ action: "copy", text: runErro.requestId });
  copiadoId = runErro.requestId;
  const botao = this;
  botao.textContent = "Copiado!";
  clearTimeout(copiadoTimer);
  copiadoTimer = setTimeout(function () {
    copiadoTimer = 0;
    desenhaAviso();
  }, 2000);
});
document.getElementById("aviso-retry").addEventListener("click", function () {
  if (modoAviso === "erro") {
    post({ action: "retry" });
  } else if (modoAviso === "conexao") {
    post({ action: "reconectar" });
  } else if (modoAviso === "limite" && avisoLimite && avisoLimite.href) {
    post({ action: "openLink", href: String(avisoLimite.href) });
  }
});
parar.addEventListener("click", function (event) {
  event.stopPropagation();
  if (parar.hidden) return;
  post({ action: "stop" });
});
enviar.addEventListener("click", function () {
  const label = enviar.getAttribute("aria-label");
  if (label === "Confirm dictation") {
    confirmaDictacao();
    return;
  }
  enviaPedido();
});
fio.addEventListener("change", function (event) {
  const name = event.target.name || "";
  if (name.indexOf("alternativa") !== 0) return;
  const item = event.target.closest(".ask-item") || event.target.closest(".ask");
  const other = item.querySelector(".ask-other");
  const outro = item.querySelector('input[value="outro"]');
  if (other) other.hidden = !(outro && outro.checked);
});
fio.addEventListener("input", function (event) {
  if (!edicao || !event.target.classList.contains("user-edit-campo")) return;
  edicao.texto = event.target.value;
  ajustaCampoEdicao(event.target);
});
fio.addEventListener("keydown", function (event) {
  if (!edicao || !event.target.classList.contains("user-edit-campo")) return;
  if (event.key === "Escape") {
    event.preventDefault();
    cancelaEdicao();
  } else if (event.key === "Enter" && !event.shiftKey && !event.isComposing) {
    event.preventDefault();
    enviaEdicao();
  }
});
fio.addEventListener("click", function (event) {
  if (event.target.closest("[data-parar]")) {
    post({ action: "stop" });
    return;
  }
  const agora = event.target.closest("[data-send-now]");
  if (agora) {
    post({ action: "sendNow", text: agora.getAttribute("data-send-now") });
    return;
  }
  const editar = event.target.closest("[data-editar]");
  if (editar) {
    abreEdicao(editar.closest(".user-linha"));
    return;
  }
  const atividade = event.target.closest(".atividade-top, .resumo-top");
  if (atividade) {
    atividade.setAttribute(
      "aria-expanded",
      String(atividade.getAttribute("aria-expanded") !== "true"),
    );
    return;
  }
  const terminal = event.target.closest(".terminal > summary");
  if (terminal) {
    // O clique vem antes de o `<details>` virar: guarda o estado que ele vai ter.
    const bloco = terminal.parentNode;
    escolhaTerminal.set(bloco.getAttribute("data-call"), !bloco.open);
    return;
  }
  const think = event.target.closest(".think");
  if (think) {
    think.setAttribute("aria-expanded", String(think.getAttribute("aria-expanded") !== "true"));
    return;
  }
  const copy = event.target.closest("[data-copy]");
  if (copy) {
    const code = copy.closest(".codeblock").querySelector("pre");
    post({ action: "copy", text: code ? code.textContent || "" : "" });
    copy.textContent = "Copiado";
    setTimeout(function () {
      copy.textContent = "Copiar";
    }, 1500);
    return;
  }
  const cite = event.target.closest(".cite");
  if (cite) {
    post({
      action: "openFile",
      path: cite.getAttribute("data-path"),
      line: cite.getAttribute("data-line"),
    });
    return;
  }
  const link = event.target.closest("a[data-link]");
  if (link) {
    event.preventDefault();
    post({ action: "openLink", href: link.getAttribute("href") });
    return;
  }
  if (event.target.closest("[data-build]")) {
    post({ action: "build" });
    return;
  }
  const ask = event.target.closest("[data-ask]");
  if (!ask) return;
  if (ask.getAttribute("data-ask") === "skip") {
    post({ action: "skip" });
    return;
  }
  const answers = respostas(ask.closest(".ask"));
  if (!answers.some(Boolean)) return;
  post({ action: "answer", answers: answers, option: answers[0] || "", other: "" });
});
fio.addEventListener("scroll", aoRolarFio, { passive: true });
// Imagem que carrega depois faz o fio crescer sem passar por `sincronizaFio`.
fio.addEventListener("load", seguirFim, true);
// Abrir ou fechar um bloco muda a altura: decide de novo se segue, depois que ele virar.
fio.addEventListener("click", function (event) {
  if (!event.target.closest("summary, .think, .atividade-top, .resumo-top")) return;
  seguindo = false;
  requestAnimationFrame(recalculaSeguindo);
});
irFim.addEventListener("click", descerAoFim);
fio.addEventListener("wheel", cancelaDescida, { passive: true });
fio.addEventListener("touchstart", cancelaDescida, { passive: true });
fio.addEventListener("pointerdown", function (event) {
  // O alvo é o próprio fio na barra de rolagem.
  if (event.target === fio) cancelaDescida();
});
window.addEventListener("keydown", function (event) {
  if (/^(ArrowUp|ArrowDown|PageUp|PageDown|Home|End| )$/.test(event.key)) cancelaDescida();
});
// O campo, o aviso e a faixa de terminais encolhem o fio sem mexer no `scrollTop`.
if (typeof ResizeObserver !== "undefined") {
  new ResizeObserver(aoRedimensionarFio).observe(fio);
}
atualizaAcaoComposer();
// Um webview oculto é destruído: grava o rascunho antes que o debounce dispare.
document.addEventListener("visibilitychange", function () {
  if (document.visibilityState === "hidden") gravaRascunhos();
});
window.addEventListener("pagehide", gravaRascunhos);
iniciaRascunhos();
post({ action: "load" });
