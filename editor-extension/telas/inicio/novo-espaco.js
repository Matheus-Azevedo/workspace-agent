function novo() {
  const accounts = doc.accounts || [];
  const err = (name) => {
    const text = fieldError(name);
    return text ? '<span class="erro-texto">' + esc(text) + "</span>" : "";
  };
  const colors = (doc.palette || [])
    .map(
      (color) =>
        '<button type="button" data-color="' +
        esc(color) +
        '" class="' +
        (form.color === color ? "on" : "") +
        '" style="background:' +
        esc(color) +
        '" aria-label="Cor ' +
        esc(color) +
        '"></button>',
    )
    .join("");
  const options =
    '<option value="">Escolha a conta</option>' +
    accounts
      .filter((item) => !item.discontinued)
      .map(
        (item) =>
          '<option value="' +
          esc(item.id) +
          '"' +
          (form.account === item.id ? " selected" : "") +
          ">" +
          esc(accountLabel(item)) +
          "</option>",
      )
      .join("") +
    '<option value="__nova">Adicionar conta</option>';
  const adicionar = form.addKey
    ? '<div class="work">' +
      addAccountFields(
        form.provider,
        form.accountName,
        form.key,
        err("key"),
        err("name"),
        form.configKind,
      ) +
      '<div class="acts" style="margin-top:10px"><button class="acao" type="button" id="chave-gravar">Adicionar conta</button>' +
      '<button class="novo" type="button" id="chave-cancelar">Cancelar</button></div></div>'
    : "";
  const counts = doc.previous ? (doc.previous.bring || {})[form.account || ""] || {} : {};
  const total = (counts.servers || 0) + (counts.plugins || 0) + (counts.tokens || 0);
  const trazer = total
    ? '<label class="field" style="flex-direction:row;gap:8px;align-items:center"><input type="checkbox" id="trazer"' +
      (form.bringOld !== false ? " checked" : "") +
      " /> Trazer servidores, plugins e tokens antigos desta conta</label>" +
      '<p class="hint">' +
      esc(counts.servers || 0) +
      " servidores, " +
      esc(counts.plugins || 0) +
      " plugins, " +
      esc(counts.tokens || 0) +
      " tokens. É cópia: o que sobra continua guardado.</p>"
    : "";
  const hint = form.name.trim()
    ? "Grava o lançador <b>" + esc(form.name.trim()) + "</b> na área de trabalho e no menu."
    : "Grava o lançador do espaço na área de trabalho e no menu.";
  return (
    "<h2>Novo espaço</h2>" +
    '<label class="field">Nome <input id="nome" class="' +
    (fieldError("name") ? "erro" : "") +
    '" value="' +
    esc(form.name) +
    '" />' +
    err("name") +
    "</label>" +
    '<div class="field">Cor da barra<div class="cores">' +
    colors +
    "</div></div>" +
    '<div class="field">Conta<select id="conta" class="' +
    (fieldError("account") ? "erro" : "") +
    '">' +
    options +
    "</select>" +
    err("account") +
    "<small>A conta não muda depois. Para outra conta, crie outro espaço.</small></div>" +
    adicionar +
    trazer +
    '<div class="field">Diretórios' +
    err("folders") +
    dirRows(form.folders) +
    '<div><button class="novo" type="button" id="escolher">Escolher diretório</button></div></div>' +
    '<div class="foot"><p class="hint">' +
    hint +
    '</p><div class="acts"><button class="novo" type="button" id="cancelar">Cancelar</button>' +
    '<button class="acao" type="button" id="criar">Criar espaço</button></div></div>'
  );
}
