const vscode = acquireVsCodeApi();
const root = document.getElementById("lista");
window.addEventListener("message", (event) => {
  const rows = (event.data && event.data.entries) || [];
  root.textContent = "";
  if (!rows.length) {
    const empty = document.createElement("p");
    empty.className = "hint";
    empty.textContent = "Nenhuma ação registrada ainda.";
    root.append(empty);
    return;
  }
  rows.forEach((item) => {
    const line = document.createElement("div");
    line.className = item.error ? "log falha" : "log";
    const title = document.createElement("b");
    title.textContent = item.text || "";
    const small = document.createElement("small");
    small.textContent = [item.part, item.when].filter(Boolean).join(" · ");
    line.append(title, document.createElement("br"), small);
    root.append(line);
  });
});
vscode.postMessage({ action: "load" });
