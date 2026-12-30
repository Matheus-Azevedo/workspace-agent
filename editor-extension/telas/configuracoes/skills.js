function skills() {
  if (doc.extension) return skillsClaude();
  const data = doc.skills || { groups: [] };
  const groups = (data.groups || [])
    .map((group) => {
      const rows = (group.items || [])
        .map(
          (item) =>
            '<div class="skill-row"><div><b>' +
            esc(item.name) +
            "</b><small>" +
            esc(item.summary) +
            '</small></div><div class="actions"><button class="' +
            (item.enabled ? "fechar" : "novo") +
            ' skill-toggle" type="button"' +
            act({ action: "toggleSkill", name: item.name }) +
            ">" +
            (item.enabled ? "Desligar" : "Ligar") +
            "</button></div></div>",
        )
        .join("");
      const personal = group.id === "personal";
      if (!rows && !personal) return "";
      const empty =
        personal && data.personalEmpty
          ? '<p class="hint" id="skill-vazia">' + esc(data.emptyText) + "</p>"
          : "";
      return '<p class="skill-group">' + esc(group.label || group.id) + "</p>" + empty + rows;
    })
    .join("");
  const form = open.skill
    ? '<form class="mcp-form"><label>Nome<input id="skill-nome" type="text" placeholder="Nome da skill" /></label>' +
      '<button class="acao" id="skill-adicionar" type="button">Adicionar</button></form>'
    : "";
  return (
    '<h2>Skills</h2><p class="hint">As skills que o agente pode usar. As do Cursor vêm com o editor. As de plugin vêm do plugin. A pasta sua começa vazia. Desligar não apaga o arquivo.</p>' +
    groups +
    '<div style="margin-top:12px"><button class="acao" id="skill-nova" type="button" data-open="skill">' +
    esc(data.add || "Adicionar skill") +
    "</button></div>" +
    form
  );
}
