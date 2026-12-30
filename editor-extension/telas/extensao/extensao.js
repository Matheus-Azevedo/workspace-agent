const vscode = acquireVsCodeApi();
const retry = document.getElementById("retry");
const title = document.getElementById("title");
const detail = document.getElementById("detail");
retry.addEventListener("click", () => {
  retry.disabled = true;
  vscode.postMessage({ action: "retry" });
});
window.addEventListener("message", (event) => {
  const data = event.data || {};
  retry.disabled = false;
  if (data.state === "unsupported") {
    title.textContent = "A extensão do Claude não tem pacote para esta máquina.";
    detail.textContent = "O Claude fica fora deste espaço até haver um pacote.";
    retry.hidden = true;
  } else if (data.state === "installed") {
    title.textContent = "A extensão do Claude foi instalada.";
    detail.textContent = "A janela recarrega para mostrar o painel.";
    retry.hidden = true;
  }
});
