function consumoDe(uso) {
  if (uso.loading) return espera("Lendo o consumo da conta…");
  if (uso.unread) {
    return (
      '<p class="hint" style="margin:12px 0 0">' + esc(uso.text || "Não leu o consumo.") + "</p>"
    );
  }
  const meta = [
    uso.plan ? "<b>" + esc(uso.plan) + "</b>" : "",
    uso.price ? "<span>" + esc(uso.price) + "</span>" : "",
    uso.renews ? "<span>Renova em " + esc(uso.renews) + "</span>" : "",
  ].join("");
  let html =
    '<h3 class="uso-titulo">Visão geral</h3><div class="uso-card">' +
    (meta ? '<div class="uso-meta">' + meta + "</div>" : "") +
    linha(
      uso.auto,
      uso.autoLabel || "do Auto e Composer",
      uso.resets ? "Reinicia em " + uso.resets + " (UTC)" : "",
    ) +
    linha(uso.other, "dos outros modelos", "") +
    '<div class="uso-rodape">Uso mensal incluído</div></div>';
  const sob = uso.onDemand;
  if (sob && Number(sob.limit)) {
    const gasto = Number(sob.spent) || 0;
    const limite = Number(sob.limit) || 0;
    html +=
      '<h3 class="uso-titulo">Uso sob demanda</h3>' +
      (sob.period ? '<p class="uso-periodo">' + esc(sob.period) + "</p>" : "") +
      '<div class="uso-card"><div class="uso-linha" style="margin-top:0"><span class="uso-num">$' +
      esc(gasto.toFixed(2)) +
      "<small>/ $" +
      esc(limite.toFixed(2)) +
      "</small></span></div>" +
      barra(Math.round((gasto / limite) * 100), "do limite sob demanda") +
      '<div class="uso-total"><span>Subtotal</span><span>$' +
      esc(gasto.toFixed(2)) +
      "</span></div></div>";
  }
  return html;
}

// Espaço com extensão (D9): rótulo, a frase de «Account & Usage» e o botão. Sem chave, Trocar nem consumo.
function fichaExtensao(detail) {
  const info = detail.extension || {};
  return (
    '<div class="account"><div class="who"><span class="avatar" aria-hidden="true">' +
    esc(detail.initial || initial(detail.name)) +
    "</span><div><b>" +
    esc(detail.name) +
    "</b><small>" +
    esc(info.label || "Extensão do Claude") +
    "</small></div></div>" +
    '<p class="hint" id="extensao-frase">' +
    esc(info.text || "") +
    "</p>" +
    (info.warning ? '<p class="cfg-notice">' + esc(info.warning) + "</p>" : "") +
    '<div class="actions"><button class="acao" id="extensao-abrir" type="button"' +
    act({ action: info.openAction || "openClaudePanel" }) +
    ">" +
    esc(info.openLabel || "Abrir o painel do Claude") +
    "</button></div></div>"
  );
}

function ficha(detail) {
  if (detail.extension) return fichaExtensao(detail);
  const uso = detail.usage || {};
  const consumo = consumoDe(uso);
  const link = detail.link || {};
  const key = detail.key || {};
  return (
    '<div class="account"><div class="who"><span class="avatar" aria-hidden="true">' +
    esc(detail.initial || initial(detail.name)) +
    "</span><div><b>" +
    esc(detail.name) +
    "</b><small>" +
    esc(detail.email) +
    "</small></div>" +
    (detail.plan ? '<span class="plan">' + esc(detail.plan) + "</span>" : "") +
    "</div>" +
    consumo +
    '<p class="conta-site"><a href="' +
    esc(link.href || "https://cursor.com/dashboard") +
    '" target="_blank" rel="noopener noreferrer"><span>' +
    esc(link.text || "Abrir a conta no Cursor") +
    "</span>" +
    OUT +
    "</a></p>" +
    (!detail.fixed && open.editar
      ? '<div class="mcp-form"><label>Nome<input id="conta-editar-nome" type="text" value="' +
        esc(detail.name) +
        '" /></label>' +
        '<label>E-mail<input id="conta-editar-email" type="email" value="' +
        esc(detail.email || "") +
        '" /></label>' +
        '<button class="acao" id="conta-editar-gravar" type="button">Gravar</button></div>'
      : "") +
    (detail.fixed
      ? "</div>"
      : '<div class="actions"><button class="novo" type="button" data-open="editar">' +
        (open.editar ? "Cancelar" : "Editar") +
        '</button><button class="fechar" type="button"' +
        act({ action: "signOut", id: detail.id }) +
        ">Sair</button></div></div>") +
    "<h2>Chave</h2>" +
    '<p class="hint">' +
    (key.present === false
      ? "Nenhuma chave gravada para esta conta. O celular não a recebe."
      : "Gravada neste computador para esta conta. O celular não a recebe. A chave em si não aparece.") +
    "</p>" +
    (detail.keyNotice ? '<p class="cfg-notice">' + esc(detail.keyNotice) + "</p>" : "") +
    (open.chave
      ? '<div class="mcp-form"><label>Nova chave<input id="chave-nova" type="password" autocomplete="off" placeholder="crsr_" /></label>' +
        '<button class="acao" id="chave-gravar" type="button">' +
        (detail.keyAsk ? "Confirmar e gravar" : "Gravar") +
        "</button></div>"
      : "") +
    '<div class="actions"><button class="novo" type="button" data-open="chave">' +
    esc(key.replace || "Trocar") +
    "</button>" +
    (key.erase
      ? '<button class="fechar" type="button"' +
        act({ action: "clearKey", id: detail.id }) +
        ">" +
        esc(key.erase) +
        "</button>"
      : "") +
    "</div>"
  );
}

function conta() {
  if (doc.fixed) {
    // Detalhes da conta do espaço: não há lista de contas, troca, Adicionar, Sair nem Apagar.
    if (!doc.detail) {
      return '<p class="hint">' + esc(doc.noAccountText || "Este espaço está sem conta.") + "</p>";
    }
    return ficha(doc.detail);
  }
  if (doc.detail) {
    const back = doc.detail.back || {};
    return (
      '<button class="conta-voltar" type="button"' +
      act({ action: "back" }) +
      ">" +
      BACK +
      esc(back.text || "Contas") +
      "</button>" +
      ficha(doc.detail)
    );
  }
  const rows = (doc.accounts || [])
    .map(
      (item) =>
        '<div class="account conta-row' +
        (item.active ? " on" : "") +
        '"><button class="conta-switch" type="button"' +
        act({ action: "activate", id: item.id }) +
        '><span class="who"><span class="avatar" aria-hidden="true">' +
        esc(item.initial || initial(item.name)) +
        "</span><span><b>" +
        esc(item.name) +
        "</b><small>" +
        esc([item.label, item.email].filter(Boolean).join(" · ")) +
        '</small></span></span></button><span class="conta-uso">Em uso</span><button class="novo conta-detalhe" type="button"' +
        act({ action: "detail", id: item.id }) +
        ">Detalhes</button></div>",
    )
    .join("");
  const form = open.conta
    ? '<div class="mcp-form"><label>Nome<input id="conta-nome" type="text" /></label>' +
      '<label>E-mail<input id="conta-email" type="email" /></label>' +
      '<label>Chave<input id="conta-chave" type="password" autocomplete="off" placeholder="crsr_" /></label>' +
      '<button class="acao" id="conta-gravar" type="button">Adicionar</button></div>'
    : "";
  return (
    '<p class="hint">As contas ficam ligadas ao mesmo tempo. O clique troca a conta em uso, sem sair da outra.</p>' +
    rows +
    form +
    '<button class="acao" id="conta-adicionar" type="button" data-open="conta">Adicionar conta</button>'
  );
}

function loginsDaMaquina() {
  const machine = doc.machine || {};
  const tools = machine.tools || [];
  if (!tools.length) return "";
  const rows = (machine.logins || [])
    .map((item) =>
      cartao(
        item.host,
        item.user + " · " + item.tool,
        perigo("Sair", {
          action: "cliLogout",
          tool: item.tool,
          host: item.host,
          user: item.user,
        }),
      ),
    )
    .join("");
  return (
    '<section class="cfg-block"><h2>Nesta máquina</h2><p class="hint">Logins do gh e do glab, que o agente usa no terminal. Valem para todos os espaços e para o seu terminal.</p>' +
    (rows || '<p class="hint">Nenhum login lido.</p>') +
    '<div class="mcp-form">' +
    escolha(
      "cli-ferramenta",
      "Ferramenta",
      tools[0],
      tools.map((t) => [t, t]),
    ) +
    campo("cli-host", "Host", "", "text", "github.com ou gitlab.com") +
    '<button class="acao" id="cli-entrar" type="button">Entrar no terminal</button></div></section>'
  );
}
