function initial(name) {
  const text = String(name || "").trim();
  return text ? text[0].toUpperCase() : "?";
}

function field(id) {
  const input = document.getElementById(id);
  return input ? input.value.trim() : "";
}

function modal(id, body) {
  return (
    '<div class="cfg-mask"><div class="cfg-modal" role="dialog" aria-modal="true" aria-labelledby="' +
    id +
    '">' +
    body +
    "</div></div>"
  );
}

function bind(id, run) {
  const button = document.getElementById(id);
  if (button) button.addEventListener("click", run);
}

function espera(texto) {
  return (
    '<div class="espera" role="status"><span class="giro" aria-hidden="true"></span>' +
    esc(texto) +
    "</div>"
  );
}

function barra(valor, rotulo) {
  const numero = Math.max(0, Math.min(100, Number(valor) || 0));
  return (
    '<div class="uso-barra" role="img" aria-label="' +
    esc(numero + "% " + rotulo) +
    '"><i style="width:' +
    numero +
    '%"></i></div>'
  );
}

function linha(valor, rotulo, direita) {
  return (
    '<div class="uso-linha"><span class="uso-num">' +
    esc((Number(valor) || 0) + "%") +
    "<small>" +
    esc(rotulo) +
    "</small></span>" +
    (direita ? "<small>" + esc(direita) + "</small>" : "") +
    "</div>" +
    barra(valor, rotulo)
  );
}

function notice(text) {
  return text ? '<p class="cfg-notice">' + esc(text) + "</p>" : "";
}

function search(id, placeholder) {
  return (
    '<input class="cfg-search" id="' +
    id +
    '" type="search" placeholder="' +
    esc(placeholder) +
    '" value="' +
    esc(open[id] || "") +
    '" />'
  );
}

function matches(id, name) {
  const text = String(open[id] || "")
    .trim()
    .toLowerCase();
  return (
    !text ||
    String(name || "")
      .toLowerCase()
      .includes(text)
  );
}

// Ações destrutivas pedem um segundo clique no mesmo botão.
function botao(rotulo, action, classe) {
  return (
    '<button class="' +
    (classe || "novo") +
    '" type="button"' +
    act(action) +
    ">" +
    esc(rotulo) +
    "</button>"
  );
}

function perigo(rotulo, action) {
  const key = JSON.stringify(action);
  return open.confirma === key
    ? botao("Confirmar " + rotulo.toLowerCase(), action, "fechar")
    : '<button class="fechar" type="button" data-confirma="' +
        esc(key) +
        '">' +
        esc(rotulo) +
        "</button>";
}

function cartao(titulo, detalhe, botoes) {
  return (
    '<div class="account mcp-row"><div class="who"><div><b>' +
    esc(titulo) +
    "</b><small>" +
    esc(detalhe) +
    '</small></div></div><div class="actions">' +
    botoes +
    "</div></div>"
  );
}

function campo(id, rotulo, valor, tipo, dica) {
  return (
    "<label>" +
    esc(rotulo) +
    '<input id="' +
    id +
    '" type="' +
    (tipo || "text") +
    '" autocomplete="off" value="' +
    esc(valor || "") +
    '" placeholder="' +
    esc(dica || "") +
    '" /></label>'
  );
}

function escolha(id, rotulo, atual, opcoes) {
  return (
    "<label>" +
    esc(rotulo) +
    '<select id="' +
    id +
    '">' +
    opcoes
      .map(
        ([valor, texto]) =>
          '<option value="' +
          esc(valor) +
          '"' +
          (valor === atual ? " selected" : "") +
          ">" +
          esc(texto) +
          "</option>",
      )
      .join("") +
    "</select></label>"
  );
}

function valor(id) {
  const el = document.getElementById(id);
  return el ? el.value : "";
}

function pick(label, current, options, action) {
  const items = options
    .map(
      (name) =>
        '<li><button type="button" role="option"' +
        (name === current ? ' class="on" aria-selected="true"' : "") +
        act({ action, name }) +
        ">" +
        esc(name) +
        "</button></li>",
    )
    .join("");
  return (
    '<div class="theme-field"><span>' +
    esc(label) +
    '</span><div class="pick"><button class="pick-btn" type="button" aria-haspopup="listbox" aria-expanded="false"><span>' +
    esc(current) +
    '</span><i aria-hidden="true">▾</i></button><ul class="pick-list" role="listbox" hidden>' +
    items +
    "</ul></div></div>"
  );
}
