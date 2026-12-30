// Os campos de Adicionar conta pedem o método primeiro. Extensão do Claude: nome e pasta, sem chave, e-mail nem login.
function addAccountFields(provider, name, key, errKey, errName, kind) {
  const picker =
    '<label class="field" style="margin-top:0">Método<select id="provedor">' +
    [
      ["claude-extension", "Extensão do Claude"],
      ["cursor", "Cursor"],
    ]
      .map(
        (item) =>
          '<option value="' +
          item[0] +
          '"' +
          (provider === item[0] ? " selected" : "") +
          ">" +
          item[1] +
          "</option>",
      )
      .join("") +
    "</select></label>";
  if (provider === "claude-extension") {
    // Só uma conta padrão por máquina: com ela já registrada, a opção some e a nova conta tem pasta própria.
    const hasDefault = !!(doc && doc.hasDefaultAccount);
    const kindError = fieldError("configKind");
    const where = hasDefault
      ? "<small>Nova conta, com pasta própria. A conta padrão da máquina (~/.claude) já está registrada.</small>"
      : '<label class="field">Qual conta<select id="config-kind">' +
        [
          ["default", "Conta padrão da máquina (~/.claude)"],
          ["own", "Nova conta (pasta própria)"],
        ]
          .map(
            (item) =>
              '<option value="' +
              item[0] +
              '"' +
              ((kind || "default") === item[0] ? " selected" : "") +
              ">" +
              item[1] +
              "</option>",
          )
          .join("") +
        "</select></label>";
    return (
      picker +
      '<label class="field">Nome da conta<input id="nome-conta-nova" maxlength="80" value="' +
      esc(name) +
      '" /></label>' +
      errName +
      where +
      (kindError
        ? '<span class="erro-texto" style="color:var(--falha)">' + esc(kindError) + "</span>"
        : "") +
      "<small>O login é feito no painel da extensão, dentro do espaço. Aqui não há chave, e-mail nem senha, e nada é enviado à Anthropic.</small>"
    );
  }
  return (
    picker +
    '<label class="field">Chave da plataforma<input id="chave" type="password" autocomplete="off" placeholder="crsr_" value="' +
    esc(key) +
    '" /></label><small>Conferida na conta antes de gravar. Fica neste computador e não aparece de novo.</small>' +
    errKey
  );
}

function uniqueName(base, taken) {
  const names = new Set(taken.map((item) => item.name));
  let name = base || "diretório";
  let number = 2;
  while (names.has(name)) name = (base || "diretório") + "-" + number++;
  return name;
}

function fieldError(name) {
  const list = doc.notices && doc.notices.length ? doc.notices : doc.notice ? [doc.notice] : [];
  const found = list.find((item) => item && item.field === name);
  return found ? found.text : "";
}

function dirRows(list) {
  return list
    .map(
      (item, index) =>
        '<div class="work dir"><div><input data-fname="' +
        index +
        '" value="' +
        esc(item.name) +
        '" aria-label="Nome do diretório" />' +
        (index === 0 ? '<span class="tag">Principal</span>' : "") +
        '<small class="mono">' +
        esc(item.path) +
        '</small></div><div class="acts">' +
        (index > 0
          ? '<button class="novo mais" type="button" data-move="' +
            index +
            '" data-by="-1" aria-label="Subir">↑</button>'
          : "") +
        (index < list.length - 1
          ? '<button class="novo mais" type="button" data-move="' +
            index +
            '" data-by="1" aria-label="Descer">↓</button>'
          : "") +
        '<button class="fechar" type="button" data-drop="' +
        index +
        '">Retirar</button></div></div>',
    )
    .join("");
}

function pastas() {
  const space = spaceById(view.id);
  if (!space) return lista();
  const err = fieldError("folders");
  return (
    "<h2>" +
    esc(space.name) +
    " — diretórios</h2>" +
    '<p class="hint">Acrescentar, retirar e reordenar. Retirar não apaga o diretório.</p>' +
    dirRows(view.folders) +
    (err ? '<span class="erro-texto" style="color:var(--falha)">' + esc(err) + "</span>" : "") +
    '<div><button class="novo" type="button" id="escolher">Escolher diretório</button></div>' +
    '<div class="foot"><p class="hint">Conta: ' +
    esc(space.account ? accountLabel(space.account) : "sem conta") +
    ' (fixa).</p><div class="acts"><button class="novo" type="button" id="cancelar">Cancelar</button>' +
    '<button class="acao" type="button" id="gravar-pastas">Gravar</button></div></div>'
  );
}

function acao(label, action, kind, extra) {
  return (
    '<button class="' +
    (kind || "novo") +
    '" type="button" data-post=\'' +
    esc(JSON.stringify(action)) +
    "' " +
    (extra || "") +
    ">" +
    esc(label) +
    "</button>"
  );
}

function value(id) {
  const input = document.getElementById(id);
  return input ? input.value : "";
}

function syncFormFields() {
  if (view.kind === "new") {
    const name = document.getElementById("nome");
    if (name) form.name = name.value;
    const account = document.getElementById("conta");
    if (account && account.value !== "__nova") form.account = account.value;
    const trazer = document.getElementById("trazer");
    if (trazer) form.bringOld = trazer.checked;
    const provider = document.getElementById("provedor");
    if (provider) form.provider = provider.value;
    const accountName = document.getElementById("nome-conta-nova");
    if (accountName) form.accountName = accountName.value;
    const kind = document.getElementById("config-kind");
    if (kind) form.configKind = kind.value;
  }
  if (view.kind === "rename") {
    const name = document.getElementById("nome");
    if (name) view.name = name.value;
  }
  const list = view.kind === "folders" ? view.folders : form.folders;
  document.querySelectorAll("[data-fname]").forEach((input) => {
    const item = list[Number(input.getAttribute("data-fname"))];
    if (item) item.name = input.value;
  });
  const key = document.getElementById("chave");
  if (key) form.key = key.value;
}
