const ALCANCE = {
  user: "Conta",
  local: "Só neste diretório, para você",
  project: "Diretório (.mcp.json)",
};

function cabecalhoClaude(titulo) {
  const data = doc.claude || {};
  return (
    "<h2>" +
    esc(titulo) +
    '</h2><p class="hint">' +
    esc(doc.extensionNotice || "") +
    "</p>" +
    (data.busy ? espera(data.busy + "…") : "") +
    (data.notice ? '<p class="cfg-notice">' + esc(data.notice) + "</p>" : "")
  );
}

function mcpClaude() {
  const data = doc.claude || {};
  const servers = (data.servers || [])
    .map((item) => {
      const alvo = { name: item.name, scope: item.scope, folder: item.folder };
      const remoto = item.transport !== "stdio";
      return cartao(
        item.name,
        [ALCANCE[item.scope], item.folder, item.transport, item.target].filter(Boolean).join(" · "),
        (remoto
          ? botao("Entrar", { action: "claudeLogin", ...alvo }) +
            botao("Sair", { action: "claudeLogout", ...alvo })
          : "") +
          '<button class="novo" type="button" data-editar="' +
          esc(JSON.stringify(item)) +
          '">Editar</button>' +
          perigo("Remover", { action: "claudeRemoveServer", ...alvo }),
      );
    })
    .join("");
  const form = open.servidor;
  let formulario = "";
  if (form) {
    const stdio = (form.transport || "stdio") === "stdio";
    formulario =
      '<div class="mcp-form">' +
      (form.editing
        ? '<p class="hint">Editando ' +
          esc(form.name) +
          ". Campo vazio mantém o valor atual, se o programa ou o host não mudarem.</p>"
        : campo("claude-nome", "Nome", form.name) +
          escolha("claude-alcance", "Alcance", form.scope || "user", Object.entries(ALCANCE)) +
          escolha(
            "claude-pasta",
            "Diretório (se o alcance for um diretório)",
            form.folder,
            (data.folders || []).map((n) => [n, n]),
          )) +
      escolha("claude-tipo", "Tipo", form.transport || "stdio", [
        ["stdio", "Este computador"],
        ["http", "Endereço (HTTP)"],
        ["sse", "Endereço (SSE)"],
      ]) +
      (stdio
        ? campo("claude-comando", "Comando", "", "text", "npx -y pacote-do-servidor") +
          campo("claude-segredos", "Variáveis", "", "password", "CHAVE=valor; OUTRA=valor")
        : campo("claude-url", "Endereço", "", "text", "https://") +
          campo("claude-segredos", "Cabeçalho", "", "password", "Authorization: Bearer ...")) +
      '<button class="acao" id="claude-gravar" type="button">Gravar</button></div>';
  }
  const plugins = (data.plugins || [])
    .map((item) => {
      const faz = (op) => ({ action: "claudePlugin", op, name: item.id });
      return cartao(
        item.id,
        item.enabled ? "ligado" : "desligado",
        botao(item.enabled ? "Desligar" : "Ligar", faz(item.enabled ? "disable" : "enable")) +
          botao("Atualizar", faz("update")) +
          perigo("Desinstalar", faz("uninstall")),
      );
    })
    .join("");
  const conectores = (data.connectors || []).length
    ? '<p class="hint">Conectores do claude.ai já usados: ' +
      esc(data.connectors.join(", ")) +
      '. <a href="https://claude.ai/settings/connectors" target="_blank" rel="noreferrer">Gerenciar no claude.ai</a></p>'
    : "";
  return (
    cabecalhoClaude("MCP e plugins") +
    '<section class="cfg-block"><h2>MCP</h2>' +
    (servers || '<p class="hint">Nenhum servidor configurado.</p>') +
    '<button class="acao" type="button" id="claude-novo">' +
    (form ? "Cancelar" : "Novo servidor MCP") +
    "</button>" +
    formulario +
    conectores +
    '</section><section class="cfg-block"><h2>Plugins</h2>' +
    (plugins || '<p class="hint">Nenhum plugin instalado.</p>') +
    '<div class="mcp-form">' +
    campo("claude-plugin", "Instalar plugin", "", "text", "nome@marketplace") +
    '<button class="acao" id="claude-instalar" type="button">Instalar</button>' +
    campo("claude-mercado", "Adicionar marketplace", "", "text", "dono/repositorio ou https://") +
    '<button class="novo" id="claude-mercado-gravar" type="button">Adicionar</button></div></section>'
  );
}
const GRUPO = {
  account: "Da conta",
  project: "Do diretório",
  synced: "Sincronizadas do claude.ai",
  plugin: "De plugin",
};

function skillsClaude() {
  const data = doc.claude || {};
  let anterior = "";
  const rows = (data.skills || [])
    .map((item) => {
      const titulo = GRUPO[item.group] + (item.folder ? " · " + item.folder : "");
      const cabecalho = titulo === anterior ? "" : '<p class="skill-group">' + esc(titulo) + "</p>";
      anterior = titulo;
      const alvo = { name: item.name, group: item.group, folder: item.folder };
      return (
        cabecalho +
        cartao(
          item.name,
          item.summary,
          item.editable
            ? botao("Editar", { action: "claudeReadSkill", ...alvo }) +
                perigo("Excluir", { action: "claudeDeleteSkill", ...alvo })
            : "",
        )
      );
    })
    .join("");
  const form = open.skillClaude;
  const destinos = [["account:", "Conta"]].concat(
    (data.folders || []).map((n) => ["project:" + n, "Diretório " + n]),
  );
  const formulario = form
    ? '<div class="mcp-form">' +
      (form.editing
        ? '<p class="hint">Editando ' + esc(form.name) + ".</p>"
        : campo("claude-skill-nome", "Nome", form.name, "text", "minha-skill") +
          escolha("claude-skill-destino", "Onde", "account:", destinos)) +
      '<label>SKILL.md<textarea id="claude-skill-texto" rows="12">' +
      esc(form.content) +
      "</textarea></label>" +
      '<button class="acao" id="claude-skill-gravar" type="button">Gravar</button></div>'
    : "";
  return (
    cabecalhoClaude("Skills") +
    (rows || '<p class="hint">Nenhuma skill.</p>') +
    '<div style="margin-top:12px"><button class="acao" type="button" id="claude-skill-nova">' +
    (form ? "Cancelar" : "Nova skill") +
    "</button></div>" +
    formulario
  );
}
