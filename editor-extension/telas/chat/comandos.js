function slashNoPedido(prompt, caret) {
  if (ditando) return null;
  const text = String(prompt || "");
  const pos = typeof caret === "number" && caret >= 0 && caret <= text.length ? caret : text.length;
  const before = text.slice(0, pos);
  const match = /(^|[\s])(\/[^\s]*)$/.exec(before);
  if (!match) return null;
  const token = match[2];
  const start = before.length - token.length;
  if (
    slashCache.some(function (item) {
      return item.name === token;
    })
  ) {
    return null;
  }
  return { filter: token.slice(1), start: start, end: pos };
}

function filtroSlash(prompt) {
  const info = slashNoPedido(prompt);
  return info ? info.filter : null;
}

function fechaMenuSlash() {
  const menu = document.getElementById("menu-slash");
  if (menu) menu.hidden = true;
  slashVisivel = [];
  slashIndice = 0;
}

function escolheSlash(name) {
  const plain = textoPedido();
  const caret = offsetPedido();
  const info = slashNoPedido(plain, caret);
  let next;
  let pos;
  if (info) {
    next = plain.slice(0, info.start) + name + plain.slice(info.end);
    pos = info.start + name.length;
  } else {
    next = name;
    pos = name.length;
  }
  pedido.innerHTML = next ? marcaPedidoHtml(next) : "";
  colocaOffsetPedido(pos);
  fechaMenuSlash();
  pedido.focus();
  atualizaAcaoComposer();
  agendaRascunho();
  registraDesfazer(next, pos);
}

function marcaItemSlash() {
  const menu = document.getElementById("menu-slash");
  if (!menu || menu.hidden) return;
  const items = menu.querySelectorAll(".menu-item");
  if (!items.length) return;
  if (slashIndice < 0 || slashIndice >= items.length) {
    slashIndice = Math.max(0, Math.min(slashIndice, items.length - 1));
  }
  items.forEach(function (button, index) {
    const on = index === slashIndice;
    button.classList.toggle("on", on);
    button.setAttribute("aria-selected", String(on));
    if (on && typeof button.scrollIntoView === "function") {
      button.scrollIntoView({ block: "nearest" });
    }
  });
}

function desenhaMenuSlash() {
  const menu = document.getElementById("menu-slash");
  if (!menu) return;
  const caret = offsetPedido();
  const info = slashNoPedido(textoPedido(), caret);
  if (!info) {
    fechaMenuSlash();
    return;
  }
  const filter = info.filter;
  slashVisivel = slashCache.filter(function (item) {
    const token = String(item.name || "").replace(/^\//, "");
    return !filter || token.toLowerCase().indexOf(filter.toLowerCase()) !== -1;
  });
  if (slashIndice >= slashVisivel.length) slashIndice = Math.max(0, slashVisivel.length - 1);
  menu.textContent = "";
  if (!slashVisivel.length) {
    const notice = document.createElement("div");
    notice.className = "slash-notice";
    notice.textContent = slashCache.length
      ? "Nenhum comando ou skill com esse nome."
      : "Nenhum comando ou skill.";
    menu.appendChild(notice);
  } else {
    slashVisivel.forEach(function (item) {
      const button = document.createElement("button");
      button.type = "button";
      button.className = "menu-item";
      button.setAttribute("role", "option");
      button.setAttribute("aria-selected", "false");
      const main = document.createElement("span");
      main.className = "slash-main";
      const name = document.createElement("span");
      name.className = "slash-name";
      name.textContent = item.name || "";
      main.appendChild(name);
      if (item.description) {
        const small = document.createElement("small");
        small.textContent = item.description;
        main.appendChild(small);
      }
      button.appendChild(main);
      if (item.kind === "skill") {
        const kind = document.createElement("span");
        kind.className = "slash-kind";
        kind.textContent = "skill";
        button.appendChild(kind);
      }
      button.addEventListener("mousedown", function (event) {
        event.preventDefault();
        escolheSlash(item.name);
      });
      menu.appendChild(button);
    });
  }
  menu.hidden = false;
  marcaItemSlash();
}

function atualizaMenuSlash() {
  const caret = offsetPedido();
  if (!slashNoPedido(textoPedido(), caret)) {
    fechaMenuSlash();
    return;
  }
  desenhaMenuSlash();
}
