// O que Início e Configurações dividem. Carregado antes do código da tela.
function esc(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

function post(action) {
  vscode.postMessage(action);
}
