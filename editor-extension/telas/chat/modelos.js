function circunferencia() {
  return 2 * Math.PI * 6;
}

function desenhaContexto(usage) {
  contextoCache = usage || null;
  // Sem uso (conversa sem mensagem do usuário) o menu não mostra consumo.
  document.getElementById("contexto-vazio").hidden = !!usage;
  ["contexto-resumo", "contexto-barra", "contexto-partes"].forEach(function (id) {
    document.getElementById(id).hidden = !usage;
  });
  // O limite vem só do parâmetro `context` do modelo. Sem ele não há percentual, a barra
  // não tem escala e o anel fica vazio; o total fica como «~N tokens».
  const total = usage && typeof usage.limit === "number" && usage.limit > 0 ? usage.limit : 0;
  const pct = total && typeof usage.percent === "number" ? usage.percent : 0;
  const ring = document.getElementById("contexto-anel");
  const full = circunferencia();
  ring.setAttribute("stroke-dasharray", String(full));
  ring.setAttribute(
    "stroke-dashoffset",
    String(full * (1 - Math.min(100, Math.max(0, pct)) / 100)),
  );
  const used = usage && usage.usedDisplay ? usage.usedDisplay : "~0";
  const pctEl = document.getElementById("contexto-pct");
  pctEl.hidden = !total;
  pctEl.textContent = total ? pct + "% Full" : "";
  document.getElementById("contexto-tokens").textContent = total
    ? used + " / " + (usage.limitDisplay || String(total)) + " Tokens"
    : used + " tokens";
  const report = document.getElementById("contexto-report");
  if (usage && usage.reportHref) report.href = usage.reportHref;
  const bar = document.getElementById("contexto-barra");
  const parts = document.getElementById("contexto-partes");
  bar.hidden = !usage || !total;
  bar.textContent = "";
  parts.textContent = "";
  ((usage && usage.parts) || []).forEach(function (part) {
    if (typeof part.tokens === "number" && part.tokens <= 0) return;
    const slice = document.createElement("span");
    slice.style.background = part.color || "#888";
    slice.style.flex = String(Math.max(part.tokens || 0, 0));
    bar.appendChild(slice);
    const row = document.createElement("div");
    row.className = "context-part";
    const swatch = document.createElement("i");
    swatch.style.background = part.color || "#888";
    const label = document.createElement("span");
    label.textContent = part.label || "";
    const value = document.createElement("b");
    value.textContent = part.display || "0";
    row.appendChild(swatch);
    row.appendChild(label);
    row.appendChild(value);
    parts.appendChild(row);
  });
  if (total) {
    const empty = document.createElement("span");
    empty.style.flex = String(Math.max(total - ((usage && usage.used) || 0), 0));
    bar.appendChild(empty);
  }
}

function modeloAtivo() {
  return (
    modelosCache.find(function (model) {
      return model.on;
    }) || null
  );
}

function fechaPainelModelo() {
  clearTimeout(esperaPainel);
  document.getElementById("modelo-panel").hidden = true;
  painelAtual = "";
  marcaLinhaAberta("");
}

function marcaLinhaAberta(seletor) {
  document.querySelectorAll("#modelo-home .model-row").forEach(function (row) {
    row.classList.toggle("open", !!seletor && row.matches(seletor));
  });
}

function posicionaMenuChip(menu, chip) {
  const composer = menu.closest(".composer");
  if (!composer || menu.hidden) return;
  const chipRect = chip.getBoundingClientRect();
  const box = composer.getBoundingClientRect();
  const gap = 8;
  menu.style.bottom = Math.max(0, Math.round(box.bottom - chipRect.top + gap)) + "px";
  menu.style.left = Math.max(0, Math.round(chipRect.left - box.left)) + "px";
  menu.style.right = "auto";
  const menuRect = menu.getBoundingClientRect();
  const overflow = menuRect.right - box.right + 8;
  if (overflow > 0) {
    menu.style.left = Math.max(0, Math.round(chipRect.left - box.left - overflow)) + "px";
  }
}

function posicionaMenuModelo() {
  posicionaMenuChip(document.getElementById("menu-modelo"), chipModelo);
  posicionaPainelModelo();
}

// O primeiro item do painel lateral fica na altura da linha que o abriu, como no Cursor.
function posicionaPainelModelo() {
  const menu = document.getElementById("menu-modelo");
  const painel = document.getElementById("modelo-panel");
  const linha = menu.querySelector(".model-row.open");
  if (menu.hidden || painel.hidden || !linha) return;
  const caixa = menu.getBoundingClientRect();
  const alvo = linha.getBoundingClientRect();
  const item = painel.querySelector(".menu-item");
  const largura = painel.offsetWidth;
  const altura = painel.offsetHeight;
  const folga = painelAtual === "tip" ? 7 : -3;
  let left = caixa.right + folga;
  let top = alvo.top - 1 - (item ? item.offsetTop : 0);
  if (left + largura > window.innerWidth - 8) {
    if (caixa.left - folga - largura >= 8) left = caixa.left - folga - largura;
    else {
      left = Math.max(8, window.innerWidth - 8 - largura);
      // Sem lado livre, a dica fica acima da linha para não cobrir a chave.
      if (painelAtual === "tip") top = alvo.top - altura - 4;
    }
  }
  top = Math.max(8, Math.min(top, window.innerHeight - 8 - altura));
  painel.style.left = Math.round(left - caixa.left) + "px";
  painel.style.top = Math.round(top - caixa.top) + "px";
}

function posicionaMenuModo() {
  posicionaMenuChip(document.getElementById("menu-modo"), chipModo);
}

function mostraPainelModelo(kind, seletor) {
  const painel = document.getElementById("modelo-panel");
  painelAtual = kind;
  marcaLinhaAberta(seletor);
  painel.hidden = false;
  painel.classList.toggle("model-list", kind === "model");
  painel.classList.toggle("model-tip", kind === "tip");
  document.getElementById("modelo-busca-caixa").hidden = kind !== "model";
  document.getElementById("modelos").scrollTop = 0;
  posicionaPainelModelo();
}

// Como no Cursor, a linha abre o painel ao passar o mouse; a espera deixa o mouse atravessar até ele.
function esperaEAbre(abrir) {
  clearTimeout(esperaPainel);
  esperaPainel = setTimeout(abrir, 100);
}

// Sem lado livre o painel cobre a linha: aí só o clique abre, para não escolher sem querer.
function cabeAoLado() {
  const caixa = document.getElementById("menu-modelo").getBoundingClientRect();
  return caixa.right + 235 <= window.innerWidth || caixa.left >= 235;
}

function ligaLinhaPainel(row, kind, abrir) {
  row.addEventListener("mouseenter", function () {
    esperaEAbre(function () {
      if (painelAtual !== kind && cabeAoLado()) abrir();
    });
  });
  row.addEventListener("click", function (event) {
    event.stopPropagation();
    clearTimeout(esperaPainel);
    if (painelAtual !== kind) abrir();
  });
}

function linhaModelo(atributo, nome, valor) {
  const row = document.createElement("button");
  row.type = "button";
  row.className = "model-row";
  row.setAttribute(atributo[0], atributo[1]);
  row.title = valor;
  const label = document.createElement("span");
  label.textContent = nome;
  const value = document.createElement("span");
  value.className = "model-row-value";
  const texto = document.createElement("span");
  texto.textContent = valor;
  const chev = document.createElement("i");
  chev.className = "chev";
  chev.setAttribute("aria-hidden", "true");
  value.appendChild(texto);
  value.appendChild(chev);
  row.appendChild(label);
  row.appendChild(value);
  return row;
}

function textoModelo(texto) {
  const paragrafo = document.createElement("p");
  paragrafo.className = "model-desc";
  paragrafo.textContent = texto;
  return paragrafo;
}

function desenhaHomeModelo() {
  const home = document.getElementById("modelo-home");
  home.textContent = "";
  const marked = modeloAtivo();
  modeloMarcado = marked;
  if (marked && marked.detail) home.appendChild(textoModelo(marked.detail));
  const params = (marked && marked.parameters) || [];
  params.forEach(function (param) {
    if (param.kind === "toggle") {
      const row = document.createElement("button");
      row.type = "button";
      row.className = "model-row";
      row.setAttribute("data-toggle", param.id);
      const label = document.createElement("span");
      label.textContent = param.displayName || param.id;
      const sw = document.createElement("i");
      sw.className = "switch" + (param.value === "true" ? " on" : "");
      sw.setAttribute("aria-hidden", "true");
      row.appendChild(label);
      row.appendChild(sw);
      row.addEventListener("mouseenter", function () {
        esperaEAbre(param.id === "fast" ? abreDicaFast : fechaPainelModelo);
      });
      row.addEventListener("mouseleave", function () {
        clearTimeout(esperaPainel);
        if (painelAtual === "tip") fechaPainelModelo();
      });
      row.addEventListener("click", function (event) {
        event.stopPropagation();
        fechaPainelModelo();
        const next = param.value === "true" ? "false" : "true";
        post({ action: "param", id: param.id, value: next });
      });
      home.appendChild(row);
      return;
    }
    const row = linhaModelo(
      ["data-param", param.id],
      param.displayName || param.id,
      param.displayValue || param.value || "",
    );
    ligaLinhaPainel(row, "param:" + param.id, function () {
      abreParametro(param);
    });
    home.appendChild(row);
  });
  if (home.childElementCount) {
    const divisor = document.createElement("div");
    divisor.className = "model-divider";
    home.appendChild(divisor);
  }
  const modelRow = linhaModelo(
    ["data-open-models", "1"],
    "Model",
    marked && marked.id !== "auto" ? marked.displayName || marked.id : "Auto",
  );
  ligaLinhaPainel(modelRow, "model", abreListaModelos);
  home.appendChild(modelRow);
}

function abreDicaFast() {
  const box = document.getElementById("modelos");
  box.textContent = "";
  box.appendChild(textoModelo("Significantly faster but consumes more usage"));
  mostraPainelModelo("tip", '[data-toggle="fast"]');
}

function abreParametro(param) {
  const box = document.getElementById("modelos");
  box.textContent = "";
  (param.values || []).forEach(function (item) {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "menu-item";
    button.textContent = item.displayName || item.value;
    if (item.value === param.value) button.classList.add("on");
    button.addEventListener("click", function () {
      post({ action: "param", id: param.id, value: item.value });
    });
    box.appendChild(button);
  });
  mostraPainelModelo("param:" + param.id, '[data-param="' + param.id + '"]');
}

function abreListaModelos() {
  const box = document.getElementById("modelos");
  box.textContent = "";
  let secao = box;
  let grupo = "";
  modelosCache.forEach(function (model) {
    if (model.group && model.group !== grupo) {
      grupo = model.group;
      secao = document.createElement("div");
      secao.className = "model-group";
      const titulo = document.createElement("div");
      titulo.className = "model-group-title";
      titulo.textContent = grupo;
      secao.appendChild(titulo);
      box.appendChild(secao);
    }
    const button = document.createElement("button");
    button.type = "button";
    button.className = "menu-item";
    button.setAttribute("data-model", model.displayName || model.id);
    const nome = document.createElement("span");
    nome.className = "model-name";
    nome.textContent = model.displayName || model.id;
    button.appendChild(nome);
    if (model.suffix) {
      const sufixo = document.createElement("span");
      sufixo.className = "model-suffix";
      sufixo.textContent = model.suffix;
      button.appendChild(sufixo);
    }
    if (model.on) button.classList.add("on");
    button.addEventListener("click", function () {
      const params = (model.parameters || []).map(function (param) {
        return { id: param.id, value: param.value };
      });
      post({ action: "model", id: model.id, params: params });
    });
    secao.appendChild(button);
  });
  const busca = document.getElementById("modelo-busca");
  busca.value = "";
  filtraModelos();
  mostraPainelModelo("model", "[data-open-models]");
  busca.focus();
}

// O nome em claro e os parâmetros apagados, como no Cursor.
function desenhaChipModelo(data) {
  const rotulo = data.model || "Auto";
  const marcado = (data.models || []).find(function (model) {
    return model.on;
  });
  const nome =
    marcado && rotulo.indexOf(marcado.displayName + " ") === 0 ? marcado.displayName : rotulo;
  chipModelo.textContent = nome;
  if (nome === rotulo) return;
  const sufixo = document.createElement("span");
  sufixo.className = "chip-suffix";
  sufixo.textContent = rotulo.slice(nome.length);
  chipModelo.appendChild(sufixo);
}

function filtraModelos() {
  const busca = document.getElementById("modelo-busca");
  const query = busca ? busca.value.trim().toLowerCase() : "";
  document.querySelectorAll("#modelos .menu-item").forEach(function (item) {
    const name = (item.getAttribute("data-model") || item.textContent || "").toLowerCase();
    item.hidden = query.length > 0 && name.indexOf(query) === -1;
  });
  document.querySelectorAll("#modelos .model-group").forEach(function (group) {
    group.hidden = !group.querySelector(".menu-item:not([hidden])");
  });
}

function abreMenu(menuId, chip) {
  const menu = document.getElementById(menuId);
  const abrir = menu.hidden;
  fechaMenus();
  menu.hidden = !abrir;
  chip.setAttribute("aria-expanded", String(abrir));
  if (abrir) {
    if (menuId === "menu-modo") posicionaMenuModo();
    if (menuId === "menu-modelo") posicionaMenuModelo();
  }
}

function fechaMenus() {
  document.getElementById("menu-modo").hidden = true;
  document.getElementById("menu-modelo").hidden = true;
  document.getElementById("menu-contexto").hidden = true;
  fechaMenuSlash();
  chipModo.setAttribute("aria-expanded", "false");
  chipModelo.setAttribute("aria-expanded", "false");
  document.getElementById("btn-contexto").setAttribute("aria-expanded", "false");
  fechaPainelModelo();
}
