const STEP = {
  todo: "a fazer",
  running: "a correr",
  done: "feito",
  skipped: "já estava feito",
  failed: "falhou",
};
const SCOPE = {
  computer: "Este computador",
  project: "Este projeto",
  plugin: "Plugin",
  address: "Endereço",
};
const STATE = {
  connected: "conectado",
  next: "começa no próximo agente",
  login: "precisa entrar",
  checking: "lendo o servidor",
  error: "não respondeu",
  off: "desligado",
};
const ORIGIN = {
  marketplace: "Marketplace",
  repository: "Repositório",
  machine: "Desta máquina",
};

function mcp() {
  if (doc.extension) return mcpClaude();
  const servers = (doc.mcp || [])
    .filter((item) => matches("busca-mcp", item.name))
    .map((item) => {
      const scope = SCOPE[item.scope] || item.scope || "";
      const tools = item.state === "connected" ? (item.tools || 0) + " ferramentas" : "";
      const state = item.enabled ? STATE[item.state] || item.state || "" : "desligado";
      const dot = !item.enabled
        ? " off"
        : item.state === "login" || item.state === "checking"
          ? " wait"
          : item.state === "error"
            ? " fail"
            : "";
      const button =
        item.enabled && item.state === "login"
          ? '<button class="acao" type="button"' +
            act({ action: "enterServer", name: item.name }) +
            ">Entrar</button>"
          : '<button class="' +
            (item.enabled ? "fechar" : "novo") +
            '" type="button"' +
            act({ action: "toggleServer", name: item.name }) +
            ">" +
            (item.enabled ? "Desligar" : "Ligar") +
            "</button>";
      const remove = item.plugin
        ? ""
        : '<button class="fechar" type="button"' +
          act({ action: "removeServer", name: item.name }) +
          ">Remover</button>";
      return (
        '<div class="account mcp-row"><div class="who"><span class="mcp-dot' +
        dot +
        '" aria-hidden="true"></span><div><b>' +
        esc(item.name) +
        "</b><small>" +
        esc([scope, item.enabled ? tools : "", state].filter(Boolean).join(" · ")) +
        '</small></div></div><div class="actions">' +
        button +
        remove +
        "</div></div>"
      );
    })
    .join("");
  const plugins = (doc.plugins || [])
    .filter((item) => matches("busca-plugin", item.name))
    .map((item) => {
      const parts = [ORIGIN[item.origin] || item.origin || ""];
      if (item.state === "installing") parts.push("instalando");
      else parts.push(item.enabled ? "ligado" : "desligado");
      if (item.skills) parts.push(item.skills + " skills");
      if (item.servers) parts.push(item.servers + " servidores");
      return (
        '<div class="account mcp-row"><div class="who"><span class="avatar" aria-hidden="true">' +
        esc(initial(item.name)) +
        "</span><div><b>" +
        esc(item.name) +
        "</b><small>" +
        esc(parts.filter(Boolean).join(" · ")) +
        '</small></div></div><div class="actions">' +
        (item.state === "installing"
          ? ""
          : '<button class="' +
            (item.enabled ? "fechar" : "novo") +
            '" type="button"' +
            act({ action: "togglePlugin", name: item.name }) +
            ">" +
            (item.enabled ? "Desligar" : "Ligar") +
            '</button><button class="fechar" type="button"' +
            act({ action: "removePlugin", name: item.name }) +
            ">Remover</button>") +
        "</div></div>"
      );
    })
    .join("");
  const kind = open.mcpForm || "computer";
  const fields =
    kind === "computer"
      ? '<label>Comando<input id="mcp-comando" type="text" autocomplete="off" placeholder="npx -y pacote-do-servidor" /></label>' +
        '<label>Variáveis<input id="mcp-variaveis" type="password" autocomplete="off" placeholder="CHAVE=valor; OUTRA=valor" /></label>'
      : '<label>Endereço<input id="mcp-endereco" type="text" autocomplete="off" placeholder="https://" /></label>' +
        '<label>Cabeçalho<input id="mcp-cabecalho" type="password" autocomplete="off" placeholder="Authorization: Bearer ..." /></label>';
  const serverForm = open.mcp
    ? '<form class="mcp-form"><label>Nome<input id="mcp-nome" type="text" placeholder="Nome do servidor" value="' +
      esc(open.mcpNome || "") +
      '" /></label><div class="cfg-actions" style="margin-bottom:10px"><button class="novo' +
      (kind === "computer" ? " on" : "") +
      '" type="button" data-form="computer">Este computador</button><button class="novo' +
      (kind === "address" ? " on" : "") +
      '" type="button" data-form="address">Endereço</button></div>' +
      fields +
      '<button class="acao" id="mcp-adicionar" type="button">Adicionar</button></form>'
    : "";
  const origin = open.pluginOrigin || "";
  const market = doc.market || { hits: [] };
  let pluginForm = "";
  if (open.plugin) {
    let body = "";
    if (origin === "marketplace") {
      body =
        '<p class="hint">' +
        esc(market.label || "") +
        "</p>" +
        search("busca-marketplace", "Pesquisar no marketplace") +
        '<ul class="market-list">' +
        (market.hits || [])
          .map(function (hit) {
            const tags = [];
            if (hit.mcp) tags.push("MCP");
            if (hit.skills) tags.push("skills");
            const meta = tags.length ? "<small>" + esc(tags.join(" · ")) + "</small>" : "";
            return (
              "<li><div><b>" +
              esc(hit.name) +
              "</b><small>" +
              esc(hit.description || "") +
              "</small>" +
              meta +
              '</div><button class="novo" type="button"' +
              act({
                action: "addPlugin",
                origin: "marketplace",
                source: hit.source,
                gitUrl: hit.gitUrl || "",
                gitPath: hit.gitPath || "",
              }) +
              ">Adicionar</button></li>"
            );
          })
          .join("") +
        "</ul>";
    } else if (origin === "repository") {
      body =
        '<label>Repositório<input id="plugin-url" type="text" autocomplete="off" placeholder="dono/repositorio ou https://" /></label>' +
        '<button class="acao" id="plugin-clonar" type="button">Adicionar</button>';
    }
    pluginForm =
      '<div class="mcp-form"><p class="hint">Escolha de onde o plugin vem.</p><div class="cfg-actions" style="margin-bottom:10px">' +
      '<button class="novo' +
      (origin === "marketplace" ? " on" : "") +
      '" type="button" data-origin="marketplace">Do marketplace</button>' +
      '<button class="novo' +
      (origin === "repository" ? " on" : "") +
      '" type="button" data-origin="repository">De um repositório</button>' +
      '<button class="novo" type="button" data-origin="machine">Desta máquina</button></div>' +
      body +
      "</div>";
  }
  const others = doc.others || [];
  const bring = others.length
    ? '<div class="mcp-form"><p class="hint">Copia os servidores à mão e os plugins de outro espaço. Chegam desligados, sem segredo nem login: servidor de endereço pede Entrar.</p>' +
      '<label>Trazer de outro espaço<select id="trazer-espaco">' +
      others
        .map(
          (item) =>
            '<option value="' +
            esc(item.id) +
            '">' +
            esc(item.name) +
            " (" +
            (item.provider === "claude" ? "Claude (descontinuado)" : "Cursor") +
            ")</option>",
        )
        .join("") +
      '</select></label><button class="acao" id="trazer-confirmar" type="button">Trazer</button>' +
      (doc.bringNotice ? '<p class="hint">' + esc(doc.bringNotice) + "</p>" : "") +
      "</div>"
    : "";
  return (
    '<section class="cfg-block"><h2>MCP</h2><p class="hint">Os servidores que o agente pode chamar. O alcance é este computador, este projeto ou um plugin. O comando, o endereço e o segredo não aparecem.</p>' +
    search("busca-mcp", "Pesquisar servidores") +
    servers +
    '<button class="acao" type="button" data-open="mcp">Novo servidor MCP</button>' +
    serverForm +
    bring +
    '</section><section class="cfg-block"><h2>Plugins</h2><p class="hint">Um plugin pode trazer servidores MCP, regras e skills. A origem é o marketplace, um repositório ou esta máquina.</p>' +
    search("busca-plugin", "Pesquisar plugins") +
    plugins +
    '<button class="acao" type="button" data-open="plugin">Adicionar plugin</button>' +
    pluginForm +
    "</section>"
  );
}
