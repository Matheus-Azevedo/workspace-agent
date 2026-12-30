const vscode = acquireVsCodeApi();
const busca = document.getElementById("busca");

function escapeText(value) {
  return String(value || "").replace(
    /[&<>"]/g,
    (ch) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[ch],
  );
}

function row(item) {
  const action = item.state === "active" ? "uninstall" : "install";
  const label = action === "uninstall" ? "Desinstalar" : "Instalar";
  const tail =
    '<button class="novo" type="button" data-action="' +
    action +
    '" data-namespace="' +
    escapeText(item.namespace) +
    '" data-extension="' +
    escapeText(item.extension) +
    '">' +
    label +
    "</button>";
  const icon = item.icon ? '<img alt="" src="' + escapeText(item.icon) + '">' : "";
  return (
    '<div class="ext-row"><span class="ext-mark" aria-hidden="true">' +
    icon +
    "</span><div><b>" +
    escapeText(item.name) +
    "</b><p>" +
    escapeText(item.summary) +
    "</p></div>" +
    tail +
    "</div>"
  );
}

function fill(id, items) {
  document.getElementById(id).innerHTML = (items || []).map(row).join("");
}

function paint(data) {
  if (!data) return;
  if (data.placeholder) busca.placeholder = data.placeholder;
  const aviso = document.getElementById("aviso");
  aviso.hidden = !data.notice;
  aviso.textContent = data.notice || "";
  fill("instaladas", data.installed);
  fill("recomendadas", data.recommended);
}

function markBusy(button, verb) {
  const name =
    button.closest(".ext-row")?.querySelector("b")?.textContent?.trim() ||
    button.getAttribute("data-extension") ||
    "";
  button.disabled = true;
  button.textContent = verb + "…";
  button.removeAttribute("data-action");
  button.removeAttribute("data-namespace");
  button.removeAttribute("data-extension");
  const aviso = document.getElementById("aviso");
  aviso.hidden = false;
  aviso.textContent = name ? verb + " " + name + "…" : verb + "…";
  for (const other of document.querySelectorAll("button.novo[data-namespace]")) {
    other.disabled = true;
  }
}

window.addEventListener("message", (event) => paint(event.data));
busca.addEventListener("input", () => {
  vscode.postMessage({ action: "search", query: busca.value });
});
document.body.addEventListener("click", (event) => {
  const button = event.target.closest("button.novo[data-namespace]");
  if (!button || button.disabled) return;
  const action = button.getAttribute("data-action") || "install";
  const namespace = button.getAttribute("data-namespace");
  const extension = button.getAttribute("data-extension");
  markBusy(button, action === "uninstall" ? "Desinstalando" : "Instalando");
  vscode.postMessage({
    action,
    namespace,
    extension,
  });
});
vscode.postMessage({ action: "load" });
