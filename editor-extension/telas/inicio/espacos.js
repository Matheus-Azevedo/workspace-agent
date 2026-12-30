function lista() {
  const rows = doc.spaces || [];
  if (!rows.length) {
    return (
      "<h2>Nenhum espaço ainda.</h2>" +
      '<p class="hint">Um espaço junta uma conta e os diretórios de um trabalho, por exemplo os repositórios de um cliente. Cada um abre a sua janela.</p>' +
      '<button class="acao" type="button" data-go="new">Novo espaço</button>' +
      migracao()
    );
  }
  return (
    '<div class="head-row"><div><h2>Espaços</h2><p class="hint">Cada espaço abre o editor com uma conta e os seus diretórios.</p></div>' +
    '<div class="acts"><button class="novo" type="button" data-post=\'{"action":"refresh"}\'>Atualizar</button>' +
    '<button class="acao" type="button" data-go="new">Novo espaço</button></div></div>' +
    '<div class="grade">' +
    rows.map(linha).join("") +
    "</div>" +
    limpeza() +
    migracao()
  );
}

const PRAZOS = [
  [0, "Guardar sempre"],
  [7, "Apagar após 7 dias"],
  [15, "Apagar após 15 dias"],
  [30, "Apagar após 30 dias"],
  [60, "Apagar após 60 dias"],
  [90, "Apagar após 90 dias"],
];

// O guia é quem limpa. Fora do ar, ou de antes desta versão, a linha não aparece.
function limpeza() {
  const now = (doc.celular || {}).retention;
  if (typeof now !== "number") return "";
  const list = PRAZOS.some((item) => item[0] === now)
    ? PRAZOS
    : [...PRAZOS, [now, "Apagar após " + now + " dias"]];
  return (
    '<section class="vazio" id="limpeza"><div><b>Conversas antigas</b><p class="hint">' +
    (now
      ? "Conversa sem atividade há mais de " + now + " dias é apagada sozinha, em todos os espaços."
      : "Nenhuma conversa é apagada por aqui. O Claude apaga as dele pelo prazo próprio, que costuma ser de 30 dias.") +
    '</p></div><select id="prazo" aria-label="Prazo das conversas antigas">' +
    list
      .map(
        (item) =>
          '<option value="' +
          item[0] +
          '"' +
          (item[0] === now ? " selected" : "") +
          ">" +
          esc(item[1]) +
          "</option>",
      )
      .join("") +
    "</select></section>"
  );
}

function confirmarLimpeza() {
  const count = view.count;
  return (
    '<div class="dialogo"><h2>Apagar conversas paradas há mais de ' +
    esc(view.days) +
    ' dias?</h2><p class="hint" style="margin-top:8px">' +
    (count
      ? count === 1
        ? "1 conversa já passou desse prazo e será apagada."
        : esc(count) + " conversas já passaram desse prazo e serão apagadas."
      : "Nenhuma conversa passou desse prazo ainda.") +
    ' Daqui em diante, a limpeza é automática e não pergunta de novo.</p><p class="hint" style="margin-top:8px">Vale para todos os espaços. Espaço aberto limpa quando for aberto de novo. Não dá para desfazer.</p>' +
    '<div class="acts"><button class="novo" type="button" id="cancelar">Cancelar</button>' +
    '<button class="fechar" type="button" id="confirmar-limpeza">Apagar e ligar</button></div></div>'
  );
}

function migracao() {
  const prev = doc.previous;
  if (!prev) return "";
  const pairs = prev.pairs || [];
  const rows = pairs
    .map(
      (pair, index) =>
        "<tr><td>" +
        esc(pair.accountLabel || "Sem conta") +
        '</td><td class="mono">' +
        esc(pair.folder) +
        "</td><td>" +
        esc(pair.conversations) +
        '</td><td><button class="acao" type="button" data-pair="' +
        index +
        '">Criar espaço</button></td></tr>',
    )
    .join("");
  // Sem conversa a trazer, uma linha basta: o bloco inteiro empurraria a página para fora da janela.
  if (!pairs.length) {
    return (
      '<section class="vazio" id="dados-antigos"><p class="hint">Dados da versão anterior: nenhuma conversa antiga ficou sem espaço.</p>' +
      '<button class="fechar" type="button" data-go="discardOld">Descartar dados antigos</button></section>'
    );
  }
  const table =
    '<table class="mig"><tr><th>Conta</th><th>Pasta</th><th>Conversas</th><th></th></tr>' +
    rows +
    "</table>";
  return (
    '<section class="bloco" id="dados-antigos"><h2>Dados da versão anterior</h2>' +
    '<p class="hint">As conversas de cada par de conta e pasta entram no espaço que você criar com eles. O que nenhum espaço trouxer continua guardado.</p>' +
    table +
    '<div class="acts"><button class="fechar" type="button" data-go="discardOld">Descartar dados antigos</button></div></section>'
  );
}

function descartarAntigos() {
  const prev = doc.previous;
  if (!prev) return lista();
  const kinds = {
    editor: "A janela antiga (layout, tema e extensões)",
    worktrees: "Worktrees antigas",
    model: "A escolha de modelo antiga",
    skills: "As skills ligadas e desligadas antigas",
  };
  const items = (prev.leftovers || [])
    .map((row) => {
      if (row.kind === "conversations")
        return (
          esc(row.count) +
          " conversas de " +
          esc(accountText(row.account)) +
          " em " +
          esc(row.folder)
        );
      if (row.kind === "account-data")
        return (
          "Servidores, plugins e tokens de " +
          esc(accountText(row.account)) +
          " (" +
          esc(row.servers || 0) +
          " servidores, " +
          esc(row.plugins || 0) +
          " plugins, " +
          esc(row.tokens || 0) +
          " tokens)"
        );
      if (row.kind === "worktrees") return "Worktrees de " + esc(row.folder);
      return esc(kinds[row.kind] || row.kind);
    })
    .map((text) => "<li>" + text + "</li>")
    .join("");
  return (
    '<div class="dialogo"><h2>Descartar os dados antigos?</h2><p class="hint" style="margin-top:8px">Saem deste computador, sem volta:</p>' +
    "<ul>" +
    (items || "<li>Nada além do índice.</li>") +
    "</ul>" +
    (prev.pending
      ? '<p class="hint">Uma adoção está pela metade. Espere a próxima subida do guia.</p>'
      : "") +
    '<div class="acts"><button class="novo" type="button" id="cancelar">Cancelar</button>' +
    '<button class="fechar" type="button" id="confirmar-descartar">Descartar dados antigos</button></div></div>'
  );
}

// O caminho inteiro fica no `title`.
function caminhoCurto(path) {
  return path.replace(/^\/home\/[^/]+(?=\/|$)/, "~");
}

function linha(item) {
  const first = item.folders[0] ? item.folders[0].path : "";
  const more = item.more
    ? " · mais " + item.more + (item.more === 1 ? " diretório" : " diretórios")
    : "";
  if (item.discontinued) return linhaDescontinuada(item, first + more);
  const account = item.noAccount
    ? '<small style="color: var(--falha)">Sem conta. A run não começa.</small>'
    : "<small>" + esc(accountLabel(item.account)) + "</small>";
  const state = item.noAccount
    ? ""
    : '<span class="estado"><i class="ponto' +
      (item.open ? "" : " off") +
      '"></i>' +
      esc(item.stateText || (item.open ? "Aberto" : "Fechado")) +
      "</span>";
  const main = item.noAccount
    ? '<button class="acao" type="button" data-go="chooseAccount" data-id="' +
      esc(item.id) +
      '">Escolher conta</button>'
    : '<button class="' +
      (item.open ? "novo" : "acao") +
      '" type="button" data-post=\'' +
      esc(JSON.stringify({ action: "openSpace", id: item.id })) +
      "'>" +
      (item.open ? "Trazer" : "Abrir") +
      "</button>";
  const stop =
    item.state === "headless"
      ? '<button class="fechar" type="button" data-post=\'' +
        esc(JSON.stringify({ action: "stopSpace", id: item.id })) +
        "'>Encerrar</button>"
      : "";
  const menuHtml =
    menu === item.id
      ? '<div class="menu" aria-label="Mais ações de ' +
        esc(item.name) +
        '">' +
        '<button type="button" data-go="folders" data-id="' +
        esc(item.id) +
        '">Editar diretórios</button>' +
        '<button type="button" data-go="rename" data-id="' +
        esc(item.id) +
        '">Renomear e cor</button>' +
        '<button type="button" data-post=\'' +
        esc(JSON.stringify({ action: "recreateShortcut", id: item.id })) +
        "'>Recriar atalho</button>" +
        '<button type="button" class="perigo" data-go="delete" data-id="' +
        esc(item.id) +
        '">Apagar espaço</button></div>'
      : "";
  return (
    '<div class="work espaco"><span class="cor" style="background:' +
    esc(item.color) +
    '"></span><div><b>' +
    esc(item.name) +
    "</b>" +
    account +
    '<small class="mono caminho" title="' +
    esc(first + more) +
    '"><span>' +
    esc(caminhoCurto(first)) +
    "</span><span>" +
    esc(more) +
    '</span></small></div><div class="acts">' +
    state +
    main +
    stop +
    '<button class="novo mais" type="button" data-menu="' +
    esc(item.id) +
    '" aria-label="Mais">⋯</button></div>' +
    menuHtml +
    "</div>"
  );
}

// Espaço de um provedor descontinuado: não abre, e nele só há Apagar espaço.
function linhaDescontinuada(item, path) {
  return (
    '<div class="work espaco"><span class="cor" style="background:' +
    esc(item.color) +
    '"></span><div><b>' +
    esc(item.name) +
    '</b><span class="tag">Descontinuado</span><small>' +
    esc(item.account ? accountLabel(item.account) : item.providerLabel) +
    "</small><small>" +
    esc(item.note) +
    '</small><small class="mono">' +
    esc(path) +
    '</small></div><div class="acts"><button class="fechar" type="button" data-go="delete" data-id="' +
    esc(item.id) +
    '">Apagar espaço</button></div></div>'
  );
}

function renomear() {
  const space = spaceById(view.id);
  if (!space) return lista();
  const colors = (doc.palette || [])
    .map(
      (color) =>
        '<button type="button" data-color="' +
        esc(color) +
        '" class="' +
        (view.color === color ? "on" : "") +
        '" style="background:' +
        esc(color) +
        '" aria-label="Cor ' +
        esc(color) +
        '"></button>',
    )
    .join("");
  const err = fieldError("name");
  return (
    "<h2>Renomear e cor</h2>" +
    '<label class="field">Nome <input id="nome" class="' +
    (err ? "erro" : "") +
    '" value="' +
    esc(view.name) +
    '" />' +
    (err ? '<span class="erro-texto">' + esc(err) + "</span>" : "") +
    "</label>" +
    '<div class="field">Cor da barra<div class="cores">' +
    colors +
    "</div></div>" +
    '<div class="foot"><p class="hint">O id e os dados do espaço não mudam. O lançador é regravado.</p>' +
    '<div class="acts"><button class="novo" type="button" id="cancelar">Cancelar</button>' +
    '<button class="acao" type="button" id="gravar-nome">Gravar</button></div></div>'
  );
}

function apagarEspaco() {
  const space = spaceById(view.id);
  if (!space) return lista();
  return (
    '<div class="dialogo"><h2>Apagar ' +
    esc(space.name) +
    '?</h2><p class="hint" style="margin-top:8px">Saem deste computador as conversas, os servidores MCP, os plugins, as conexões de repositório e o estado da janela deste espaço, e o lançador. Os diretórios no disco e a conta continuam. O celular deixa de ver este espaço.</p>' +
    '<div class="acts"><button class="novo" type="button" id="cancelar">Cancelar</button>' +
    '<button class="fechar" type="button" id="confirmar-apagar">Apagar espaço</button></div></div>'
  );
}

function escolherConta() {
  const space = spaceById(view.id);
  if (!space) return lista();
  const options =
    '<option value="">Escolha a conta</option>' +
    (space.choices || [])
      .map(
        (item) => '<option value="' + esc(item.id) + '">' + esc(accountLabel(item)) + "</option>",
      )
      .join("");
  return (
    "<h2>" +
    esc(space.name) +
    " — escolher conta</h2>" +
    '<p class="hint">Este espaço está sem conta. Escolher conta é a única troca de conta que existe, e a conta não muda depois. Só aparecem contas do ' +
    esc(space.providerLabel || "mesmo provedor") +
    ", o provedor deste espaço.</p>" +
    '<div class="field">Conta<select id="conta-escolhida">' +
    options +
    "</select></div>" +
    '<div class="foot"><p class="hint"></p><div class="acts"><button class="novo" type="button" id="cancelar">Cancelar</button>' +
    '<button class="acao" type="button" id="confirmar-conta">Escolher conta</button></div></div>'
  );
}

function confirmarConta() {
  const plural = view.count === 1 ? " conversa" : " conversas";
  const verb = view.count === 1 ? " deixa" : " deixam";
  return (
    '<div class="dialogo"><h2>Escolher esta conta?</h2><p class="hint" style="margin-top:8px">' +
    esc(view.count) +
    esc(plural) +
    " da conta " +
    esc(accountText(view.from)) +
    esc(verb) +
    " de aparecer neste espaço. Elas voltam se você escolher a conta original de novo. Nada é apagado.</p>" +
    '<div class="acts"><button class="novo" type="button" id="cancelar">Cancelar</button>' +
    '<button class="acao" type="button" id="confirmar-troca-conta">Escolher conta</button></div></div>'
  );
}
