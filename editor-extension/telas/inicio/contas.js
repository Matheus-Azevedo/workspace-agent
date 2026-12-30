function accountText(id) {
  const item = (doc.accounts || []).find((entry) => entry.id === id);
  return item ? accountLabel(item) : id || "Sem conta";
}

function contas() {
  const rows = (doc.accounts || [])
    .map((item) => {
      const used =
        item.usedBy && item.usedBy.length
          ? "Usada por " + item.usedBy.join(", ")
          : "Nenhum espaço usa esta conta.";
      if (view.kind === "renameAccount" && view.id === item.id) {
        const err = fieldError("name");
        return (
          '<div class="work conta"><label class="field" style="margin-top:0">Nome da conta<input id="nome-conta" maxlength="80" value="' +
          esc(item.name) +
          '" /></label>' +
          (err
            ? '<span class="erro-texto" style="color:var(--falha)">' + esc(err) + "</span>"
            : "") +
          '<div class="acts"><button class="acao" type="button" id="salvar-nome-conta" data-id="' +
          esc(item.id) +
          '">Salvar</button><button class="novo" type="button" id="cancelar">Cancelar</button></div></div>'
        );
      }
      return (
        '<div class="work conta"><div class="who"><span class="avatar" aria-hidden="true">' +
        esc(item.initial) +
        "</span><span><b>" +
        esc(item.name) +
        "</b><small>" +
        esc(
          [item.providerLabel, item.configLabel, item.label, item.email]
            .filter(Boolean)
            .join(" · "),
        ) +
        '</small></span></div><div class="acts">' +
        (item.discontinued
          ? ""
          : '<button class="novo" type="button" data-go="renameAccount" data-id="' +
            esc(item.id) +
            '">Renomear</button>') +
        (item.extension
          ? ""
          : '<button class="novo" type="button" data-post=\'' +
            esc(JSON.stringify({ action: "signOut", id: item.id })) +
            "'>Sair</button>") +
        '<button class="fechar" type="button" data-go="eraseAccount" data-id="' +
        esc(item.id) +
        '">Apagar</button></div><small class="sub">' +
        esc(used) +
        "</small>" +
        (item.extension ? '<small class="sub">' + esc(item.configNote) + "</small>" : "") +
        (item.discontinued ? '<small class="sub">' + esc(item.note) + "</small>" : "") +
        "</div>"
      );
    })
    .join("");
  const err = fieldError("key");
  const form2 = faltaMais
    ? '<div class="work form-largo">' +
      addAccountFields(
        addProvider,
        addName,
        "",
        err ? '<span class="erro-texto" style="color:var(--falha)">' + esc(err) + "</span>" : "",
        fieldError("name")
          ? '<span class="erro-texto" style="color:var(--falha)">' +
              esc(fieldError("name")) +
              "</span>"
          : "",
        addKind,
      ) +
      '<div class="acts" style="margin-top:10px"><button class="acao" type="button" id="chave-gravar-conta">Adicionar conta</button>' +
      '<button class="novo" type="button" id="chave-cancelar-conta">Cancelar</button></div></div>'
    : "";
  return (
    '<div class="head-row"><div><h2>Contas</h2><p class="hint">A chave fica neste computador e não aparece de novo. Não há conta «em uso». Cada conta é da Extensão do Claude (sem chave) ou do Cursor, e o espaço usa o método da conta que você escolhe.</p></div>' +
    '<button class="acao" type="button" id="adicionar-conta">Adicionar conta</button></div>' +
    form2 +
    (rows ? '<div class="grade">' + rows + "</div>" : '<p class="hint">Nenhuma conta ainda.</p>')
  );
}

function apagarConta() {
  const account = ((doc && doc.accounts) || []).find((item) => item.id === view.id);
  if (!account) return contas();
  const used = account.usedBy || [];
  return (
    '<div class="dialogo"><h2>Apagar a conta ' +
    esc(account.email || account.name) +
    '?</h2><p class="hint" style="margin-top:8px">' +
    (account.extension
      ? "A conta sai só da lista. A pasta dela e o login continuam neste computador: " +
        (account.configKind === "default"
          ? "a conta padrão é a pasta ~/.claude, que não é tocada."
          : "a pasta fica em contas-claude/, na pasta de dados do app, com o que a extensão gravou.")
      : account.discontinued
        ? "A chave desta conta e, se houver, a chave Admin saem deste computador."
        : "A chave e o login do navegador desta conta saem deste computador.") +
    (used.length
      ? account.discontinued
        ? " Estes espaços descontinuados continuam no disco, sem conta:"
        : " Estes espaços ficam, sem conta, e não abrem run até você escolher outra conta para eles:"
      : "") +
    "</p>" +
    (used.length
      ? '<div class="work" style="margin:0">' +
        used.map((name) => "<small>" + esc(name) + "</small>").join("") +
        "</div>"
      : "") +
    '<div class="acts"><button class="novo" type="button" id="cancelar">Cancelar</button>' +
    '<button class="fechar" type="button" id="confirmar-apagar-conta">Apagar conta</button></div></div>'
  );
}
