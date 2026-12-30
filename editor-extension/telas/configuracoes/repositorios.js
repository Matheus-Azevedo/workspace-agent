function pastas() {
  const rows = (doc.folders || [])
    .map(
      (item) =>
        '<div class="work folder-row' +
        (item.chosen ? " on" : "") +
        '"><button class="pasta-escolha" type="button"' +
        act({ action: "selectFolder", name: item.name }) +
        "><b>" +
        esc(item.name) +
        "</b><br /><small>" +
        esc(item.path) +
        '</small></button><button class="fechar" type="button"' +
        act({ action: "removeFolder", name: item.name }) +
        ">" +
        esc((doc.folderActions || {}).remove || "Retirar") +
        "</button></div>",
    )
    .join("");
  return (
    '<h2>Pastas</h2><p class="hint">A pasta escolhida é a que os arquivos e a worktree mostram. O celular continua vendo o nome.</p>' +
    rows +
    '<button class="novo" type="button"' +
    act({ action: "pickFolder" }) +
    ">" +
    esc((doc.folderActions || {}).pick || "Escolher pasta") +
    "</button>"
  );
}

function repoList(repos) {
  if (!repos) return "";
  if (repos.error) return '<p class="hint" style="margin:12px 0 0">' + esc(repos.error) + "</p>";
  const items = repos.items || [];
  if (!items.length) return '<p class="hint" style="margin:12px 0 0">Nenhum repositório.</p>';
  return (
    '<ul class="repo-list">' +
    items
      .map(
        (repo) =>
          "<li><span>" +
          esc(repo.name) +
          "</span>" +
          (repo.private ? "<small>privado</small>" : "") +
          "</li>",
      )
      .join("") +
    "</ul>"
  );
}

function repositorios() {
  const rows = (doc.repositories || [])
    .map((item) => {
      const mark = esc(initial(item.label === "GitLab" ? "L" : item.label));
      if (item.connected) {
        return (
          '<div class="account repo-row"><div class="who"><span class="avatar" aria-hidden="true">' +
          mark +
          "</span><div><b>" +
          esc(item.label) +
          "</b><small>" +
          esc(item.user ? item.user + " · conectada" : "conectada") +
          '</small></div></div><div class="actions"><button class="novo" type="button"' +
          act({ action: "repos", id: item.id }) +
          ">" +
          (item.repos ? "Ocultar repositórios" : "Repositórios") +
          '</button><button class="fechar" type="button"' +
          act({ action: "disconnect", id: item.id, host: item.host }) +
          ">" +
          esc(item.action) +
          "</button></div>" +
          repoList(item.repos) +
          "</div>"
        );
      }
      const host = esc(item.host);
      const setup = open["repo-setup-" + item.host]
        ? '<div class="mcp-form" style="margin:12px 0 0"><p class="hint">' +
          esc(item.clientHint || "") +
          (item.setupUrl
            ? ' <a href="' +
              esc(item.setupUrl) +
              '" target="_blank" rel="noreferrer">Criar OAuth App</a> (ative Device Flow).'
            : "") +
          '</p><label>Client ID<input id="client-' +
          host +
          '" type="text" autocomplete="off" /></label><button class="acao" type="button" data-repo="client" data-host="' +
          host +
          '">Gravar Client ID</button></div>'
        : "";
      const tokenForm = open["repo-" + item.host]
        ? '<div class="mcp-form" style="margin:12px 0 0"><p class="hint">' +
          (item.tokenUrl
            ? '<a href="' +
              esc(item.tokenUrl) +
              '" target="_blank" rel="noreferrer">Gerar token</a> e cole abaixo.'
            : "Cole o token abaixo.") +
          '</p><label>Token<input id="token-' +
          host +
          '" type="password" autocomplete="off" /></label><button class="acao" type="button" data-repo="token" data-host="' +
          host +
          '">Gravar</button></div>'
        : "";
      const status = item.entering
        ? "Aguardando autorização no navegador…"
        : item.more
          ? "Conectar outra conta"
          : "Não conectada";
      const enterBtn = item.entering
        ? ""
        : item.canEnter
          ? '<button class="acao" type="button" data-repo="enter" data-host="' +
            host +
            '">Entrar</button>'
          : '<button class="acao" type="button" data-open="repo-setup-' +
            host +
            '">Entrar</button>';
      return (
        '<div class="account"><div class="who"><span class="avatar" aria-hidden="true">' +
        mark +
        "</span><div><b>" +
        esc(item.label) +
        "</b><small>" +
        esc(status) +
        '</small></div></div><div class="actions">' +
        enterBtn +
        '<button class="novo" type="button" data-open="repo-' +
        host +
        '">' +
        esc(item.tokenAction || "Usar token") +
        "</button></div>" +
        setup +
        tokenForm +
        "</div>"
      );
    })
    .join("");
  const notice = doc.repoNotice
    ? '<p class="hint" style="margin:8px 0 12px">' + esc(doc.repoNotice) + "</p>"
    : "";
  return (
    '<h2>Repositórios</h2><p class="hint">Entre no GitHub ou GitLab pelo navegador (como no MCP), ou use um token. A chave da plataforma continua neste computador e não aparece aqui.</p>' +
    notice +
    rows +
    loginsDaMaquina()
  );
}
