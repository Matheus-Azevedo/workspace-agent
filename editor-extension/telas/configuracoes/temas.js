const ICONS = ["None", "Minimal (Cursor)", "Seti (Cursor)", "Material Icon Theme", "VSCode Icons"];

function temas() {
  const theme = doc.themes || {};
  const cards = (theme.options || [])
    .map(
      (item) =>
        '<button class="theme-card' +
        (item.id === theme.current ? " on" : "") +
        '" type="button" role="radio" aria-checked="' +
        String(item.id === theme.current) +
        '"' +
        act({ action: "theme", id: item.id }) +
        '><span class="swatch ' +
        esc(item.id) +
        '" aria-hidden="true"><i></i><b></b><u></u></span>' +
        esc(item.label) +
        "</button>",
    )
    .join("");
  return (
    '<h2>Temas</h2><p class="hint">As três personalizações desta máquina. A janela usa o ' +
    esc(theme.label || "Dark+") +
    '.</p><div class="theme-row" role="radiogroup" aria-label="Tema">' +
    cards +
    "</div>" +
    pick(
      "File Icon Theme",
      theme.fileIcon || "Material Icon Theme",
      theme.fileIcons || ICONS,
      "fileIcon",
    ) +
    pick(
      "Product Icon Theme",
      theme.productIcon || "Default",
      theme.productIcons || ["Default"],
      "productIcon",
    )
  );
}
