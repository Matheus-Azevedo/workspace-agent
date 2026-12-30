// A página API: só o que o guia contou dos pedidos. Pedido, resposta e segredo não chegam aqui.
function haQuanto(seconds) {
  const unit = (n, one, many) => "há " + n + " " + (n === 1 ? one : many);
  if (seconds < 1) return "agora";
  if (seconds < 60) return unit(seconds, "segundo", "segundos");
  if (seconds < 3600) return unit(Math.floor(seconds / 60), "minuto", "minutos");
  if (seconds < 86400) return unit(Math.floor(seconds / 3600), "hora", "horas");
  return unit(Math.floor(seconds / 86400), "dia", "dias");
}

function rotaCurta(route) {
  return String(route).replace(/\{\w+\}/g, "…");
}

function metodo(name) {
  return '<span class="metodo' + (name === "POST" ? " post" : "") + '">' + esc(name) + "</span>";
}

function retorno(status, failed) {
  if (!status) return '<span class="retorno nada">–</span>';
  return '<span class="retorno' + (failed ? " falha" : "") + '">' + esc(status) + "</span>";
}

function etiqueta(name) {
  return '<span class="agente">' + esc(name) + "</span>";
}

// Um guia anterior aos grupos não os manda: a lista sai corrida, como antes.
function grupoApi(item, before) {
  if (!item.group || (before && before.group === item.group)) return "";
  return (
    '<tr class="api-grupo"><th colspan="4" scope="colgroup"><div><span>' +
    esc(item.group) +
    '</span><span class="agentes">' +
    (item.agents || []).map(etiqueta).join("") +
    "</span></div></th></tr>"
  );
}

function cartaoApi(title, value, note, dot, id) {
  return (
    '<div class="work"><small>' +
    esc(title) +
    "</small><b" +
    (id ? ' id="' + id + '"' : "") +
    ">" +
    (dot ? '<i class="ponto ' + dot + '"></i>' : "") +
    esc(value) +
    "</b><small>" +
    esc(note) +
    "</small></div>"
  );
}

// O detalhe abre logo abaixo da linha: com 200 linhas, no fim da lista ficaria fora da vista.
function detalheApi(chosen) {
  return (
    '<tr class="api-abre"><td colspan="7">' +
    '<div class="api-det"><b>' +
    esc(chosen.status + " em " + chosen.method + " " + rotaCurta(chosen.route)) +
    "</b><br />" +
    esc(
      chosen.failed
        ? chosen.reason || "A resposta não trouxe o motivo em texto."
        : "Atendido sem falha.",
    ) +
    (chosen.count > 1
      ? "<br />" + esc(chosen.count) + " pedidos iguais. A hora e o tempo são do último."
      : "") +
    "<small>O pedido, a resposta do agente e o segredo não aparecem aqui.</small></div>" +
    "</td></tr>"
  );
}

function paginaApi() {
  const head =
    '<div class="head-row"><div><h2>API</h2><p class="hint">O que o celular pede a este computador e o que ele responde.</p></div>';
  if (!api) return head + '</div><div class="espera" role="status">Carregando…</div>';
  if (!api.guide) {
    return (
      head +
      '</div><div class="aviso ' +
      (api.old ? "leve" : "falha") +
      '" role="status">' +
      esc(api.text || "O guia não está no ar.") +
      "</div>" +
      (api.old
        ? ""
        : '<div class="acts">' + acao("Subir o guia", { action: "startGuide" }, "acao") + "</div>")
    );
  }
  const last = api.last;
  const tunnel = {
    on: ["Túnel ligado", "O endereço está em Celular", "on"],
    down: ["Túnel caiu", "Ligue de novo em Celular", "falha"],
    off: ["Túnel desligado", "Ligue em Celular", "off"],
  }[api.tunnel] || ["Túnel desligado", "Ligue em Celular", "off"];
  const cards =
    '<div class="api-estado">' +
    cartaoApi(
      "Em casa",
      api.home ? "No ar" : "Fora do ar",
      api.home ? api.address || "Sem endereço de rede" : api.homeText,
      api.home ? "on" : "falha",
    ) +
    cartaoApi("Na rua", tunnel[0], tunnel[1], tunnel[2]) +
    cartaoApi(
      "Último pedido",
      last ? haQuanto(last.ago) : "Nenhum",
      last
        ? last.method + " " + rotaCurta(last.route) + " · " + last.origin
        : "Abra o app no celular",
      "",
      "api-ago",
    ) +
    cartaoApi(
      "Desde que o guia subiu",
      api.total + (api.total === 1 ? " pedido" : " pedidos"),
      api.failures ? api.failures + " com falha" : "Nenhuma falha",
    ) +
    "</div>";
  const entries = api.entries || [];
  const rows = entries
    .map(
      (item) =>
        '<tr tabindex="0" data-seq="' +
        esc(item.seq) +
        '" aria-selected="' +
        (item.seq === apiSeq) +
        '" class="' +
        (item.seq === apiSeq ? "on" : "") +
        '"><td class="mono">' +
        esc(item.when) +
        "</td><td>" +
        metodo(item.method) +
        '</td><td class="mono">' +
        esc(rotaCurta(item.route)) +
        (item.count > 1 ? '<span class="tag">' + esc(item.count) + "×</span>" : "") +
        "</td><td>" +
        esc(item.space || "–") +
        (item.agent ? etiqueta(item.agent) : "") +
        "</td><td>" +
        esc(item.origin) +
        "</td><td>" +
        retorno(item.status, item.failed) +
        '</td><td class="mono">' +
        esc(item.ms) +
        " ms</td></tr>" +
        (item.seq === apiSeq ? detalheApi(item) : ""),
    )
    .join("");
  const recent =
    '<div class="work"><h2>Pedidos recentes</h2>' +
    (rows
      ? '<div class="api-rola"><table class="api-tab"><thead><tr><th>Hora</th><th></th><th>Rota</th><th>Espaço</th><th>Por</th><th>Retorno</th><th>Tempo</th></tr></thead><tbody>' +
        rows +
        "</tbody></table></div>" +
        '<p class="hint" style="margin:12px 0 0">Clique num pedido para ver o motivo.</p>'
      : '<p class="hint" style="margin:8px 0 0">Nenhum pedido na lista. O que o celular pedir aparece aqui.</p>') +
    "</div>";
  const routes = (api.routes || [])
    .map(
      (item, index, all) =>
        grupoApi(item, all[index - 1]) +
        "<tr><td>" +
        metodo(item.method) +
        "</td><td>" +
        esc(item.label) +
        '<small class="mono">' +
        esc(item.route) +
        "</small></td><td>" +
        retorno(item.status, item.status >= 400) +
        "</td><td>" +
        (item.testable
          ? '<button class="novo" type="button" data-teste="' +
            esc(item.route) +
            '" aria-label="Testar ' +
            esc(item.route) +
            '"' +
            (apiBusy ? " disabled" : "") +
            ">Testar</button>"
          : "") +
        "</td></tr>",
    )
    .join("");
  return (
    head +
    '<div class="acts"><button class="novo" type="button" id="api-limpar"' +
    (entries.length ? "" : " disabled") +
    ">Limpar lista</button>" +
    '<button class="acao" type="button" data-teste="/pastas" id="api-testar"' +
    (apiBusy ? " disabled" : "") +
    ">Testar conexão</button></div></div>" +
    (apiToast
      ? '<div class="aviso' +
        (apiToast.error ? " falha" : "") +
        '" role="status">' +
        esc(apiToast.text) +
        "</div>"
      : "") +
    cards +
    '<div class="api-duas">' +
    recent +
    '<div class="work"><h2>Rotas</h2><div class="api-rola"><table class="api-tab api-rotas"><thead><tr><th></th><th>O que faz</th><th>Último</th><th></th></tr></thead><tbody>' +
    routes +
    "</tbody></table></div></div></div>"
  );
}

// Redesenhar não tira a lista do lugar: a primeira linha à vista continua onde estava.
function rolagemApi() {
  const old = [...corpo.querySelectorAll(".api-rola")].map((box) => {
    const top = box.scrollTop;
    const row =
      top && [...box.querySelectorAll("[data-seq]")].find((item) => item.offsetTop >= top);
    return { top, seq: row && row.getAttribute("data-seq"), at: row ? row.offsetTop : 0 };
  });
  return () =>
    corpo.querySelectorAll(".api-rola").forEach((box, index) => {
      const was = old[index];
      if (!was || !was.top) return;
      const row = was.seq && box.querySelector('[data-seq="' + was.seq + '"]');
      box.scrollTop = was.top + (row ? row.offsetTop - was.at : 0);
    });
}

function naApi() {
  return page === "API" && view.kind === "list";
}

// A resposta da API troca só esta página: um formulário aberto noutra não se perde.
function chegouApi(data) {
  const quiet = (value) =>
    JSON.stringify({ ...value, toast: null, last: value.last && { ...value.last, ago: 0 } });
  const same = api && !apiBusy && !data.toast && quiet(api) === quiet(data);
  api = data;
  if (data.toast) apiToast = data.toast;
  apiBusy = false;
  if (!naApi() || !doc) return;
  const ago = document.getElementById("api-ago");
  if (same && (ago || !api.guide) && !foraDoAr) {
    if (ago && api.last) ago.textContent = haQuanto(api.last.ago);
    return;
  }
  foraDoAr = false;
  const held = document.activeElement;
  const key = held && ["data-seq", "data-teste"].find((name) => held.hasAttribute(name));
  const back = key && "[" + key + '="' + held.getAttribute(key) + '"]';
  const id = held && held.id;
  draw();
  const node = (id && document.getElementById(id)) || (back && corpo.querySelector(back));
  if (node) node.focus({ preventScroll: true });
}

function ligarApi() {
  const limpar = document.getElementById("api-limpar");
  if (limpar) {
    limpar.addEventListener("click", () => {
      apiToast = null;
      apiSeq = 0;
      post({ action: "apiClear" });
    });
  }
  corpo.querySelectorAll("[data-teste]").forEach((button) => {
    button.addEventListener("click", () => {
      apiToast = null;
      apiBusy = true;
      post({ action: "apiTest", route: button.getAttribute("data-teste") });
      draw();
    });
  });
  corpo.querySelectorAll("[data-seq]").forEach((row) => {
    const choose = () => {
      const seq = Number(row.getAttribute("data-seq"));
      apiSeq = apiSeq === seq ? 0 : seq;
      draw();
      const again = corpo.querySelector('[data-seq="' + seq + '"]');
      if (again) again.focus({ preventScroll: true });
      const open = corpo.querySelector(".api-abre");
      if (open) open.scrollIntoView({ block: "nearest" });
    };
    row.addEventListener("click", choose);
    row.addEventListener("keydown", (event) => {
      if (event.key !== "Enter" && event.key !== " ") return;
      event.preventDefault();
      choose();
    });
  });
}
