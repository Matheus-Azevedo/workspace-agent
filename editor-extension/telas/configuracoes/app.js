const DESKTOP =
  "Verifica e instala o que este computador precisa para abrir o workspace-agent, e cria o atalho na área de trabalho e no menu de aplicações. Só faz o que falta.";

function app() {
  const data = doc.app || {};
  const on = data.tunnel === "on";
  return (
    '<section class="cfg-block"><h2>Cabo e Wi-Fi</h2><p class="hint">Em casa, informe este endereço no app. Fora de casa, ligue o túnel e use o endereço de lá. O segredo é este. Ele não é a chave da plataforma.</p>' +
    '<label class="cfg-field">Endereço para o celular<input readonly value="' +
    esc(data.address) +
    '" /></label><label class="cfg-field">Segredo<input readonly value="' +
    esc(data.secret) +
    '" /></label><div class="cfg-actions"><button class="novo" id="segredo-copiar" type="button">Copiar segredo</button>' +
    '<button class="fechar" type="button"' +
    act({ action: "replaceSecret" }) +
    ">Gerar outro</button></div></section>" +
    '<section class="cfg-block"><h2>Túnel</h2><p class="hint">' +
    (on
      ? "O túnel está ligado. O celular na rua fala com esta máquina por este endereço. O segredo é o mesmo de cima."
      : "Ligar abre um caminho a partir deste computador. O celular na rua passa a falar com esta máquina. A chave da plataforma continua aqui. O segredo é o mesmo de cima.") +
    "</p>" +
    (on
      ? '<label class="cfg-field">Endereço de fora<input readonly value="' +
        esc(data.tunnelAddress) +
        '" /></label>'
      : data.tunnelDown
        ? '<p class="cfg-notice">O caminho de fora caiu ou não abriu. O endereço de fora deixou de valer.</p>'
        : "") +
    '<div class="cfg-actions">' +
    (on ? '<button class="novo" id="tunel-copiar" type="button">Copiar endereço</button>' : "") +
    (on
      ? '<button class="fechar" type="button"' +
        act({ action: "tunnelOff" }) +
        ">Desligar túnel</button>"
      : '<button class="acao" type="button"' +
        act({ action: "tunnelOn" }) +
        ">Ligar túnel</button>") +
    '<button class="novo" type="button"' +
    act({ action: "tunnelCheck" }) +
    ">Verificar cloudflared</button>" +
    (data.cloudflared === "missing" || data.cloudflared === "failed"
      ? '<button class="novo" id="cloudflared-abrir" type="button">Instalar cloudflared</button>'
      : "") +
    "</div>" +
    cloudflared(data) +
    "</section>"
  );
}

function cloudflared(data) {
  const state = data.cloudflared;
  let html = "";
  if (state === "present") html = '<p class="hint cfg-status">O cloudflared está instalado.</p>';
  else if (state === "missing")
    html = '<p class="hint cfg-status">O cloudflared não está instalado. Nada foi baixado.</p>';
  else if (state === "installing") html = espera("A baixar o cloudflared…");
  else if (state === "failed")
    html =
      '<p class="cfg-notice cfg-status">Não foi possível instalar o cloudflared. Nada ficou no destino.</p>';
  if (open.cloudflared && (state === "missing" || state === "failed")) {
    html += modal(
      "cloudflared-titulo",
      '<h2 id="cloudflared-titulo">' +
        esc(data.cloudflaredAsk || "Instalar o cloudflared?") +
        '</h2><p class="hint">' +
        esc(data.cloudflaredText || "") +
        '</p><div class="cfg-actions"><button class="novo" id="cloudflared-nao" type="button">Não</button>' +
        '<button class="acao" id="cloudflared-sim" type="button">Sim</button></div>',
    );
  }
  return html;
}

function atalho() {
  if (doc.fixed) {
    const mine = doc.desktop || {};
    return (
      '<h2>Área de trabalho</h2><p class="hint">' +
      esc(mine.text || "Grava de novo o lançador que abre este espaço.") +
      '</p><button class="acao" type="button"' +
      act({ action: "recreateShortcut" }) +
      ">" +
      esc(mine.button || "Recriar atalho deste espaço") +
      "</button>"
    );
  }
  const data = doc.desktop || {};
  const run = data.install || {};
  const running = run.state === "running";
  if (running) open.installStarting = false;
  let html =
    '<h2>Área de trabalho</h2><p class="hint">' +
    esc(data.text || DESKTOP) +
    '</p><button class="acao" id="instalar-abrir" type="button"' +
    (running ? " disabled" : "") +
    ">" +
    esc(data.button || "Instalar") +
    "</button>";
  const view = running ? "run" : open.install;
  if (view === "ask") html += modal("instalar-titulo", pergunta(data));
  else if (view === "run") html += modal("instalar-titulo", progresso(data, run));
  return html;
}

function pergunta(data) {
  const steps = (data.steps || [])
    .map(
      (step) =>
        '<li><span class="mcp-dot off" aria-hidden="true"></span><span>' +
        esc(step.label) +
        (step.admin ? '<small class="admin">' + esc(data.admin) + "</small>" : "") +
        "</span></li>",
    )
    .join("");
  return (
    '<h2 id="instalar-titulo">' +
    esc(data.ask || "Instalar o que falta neste computador?") +
    '</h2><p class="hint">Cada passo verifica primeiro e só faz o que falta. A senha de administrador é pedida pelo diálogo do sistema, nunca aqui.</p><ol class="install-steps">' +
    steps +
    '</ol><div class="cfg-actions"><button class="novo" id="instalar-nao" type="button">Não</button>' +
    '<button class="acao" id="instalar-sim" type="button">Sim</button></div>'
  );
}

function progresso(data, run) {
  const starting = open.installStarting || !(run.steps || []).length;
  const steps = starting
    ? (data.steps || []).map((step) => ({ ...step, state: "todo", detail: "" }))
    : run.steps;
  const rows = steps
    .map((step) => {
      const state = step.state || "todo";
      const mark =
        state === "running"
          ? '<span class="giro" aria-hidden="true"></span>'
          : '<span class="mcp-dot' +
            (state === "todo" ? " off" : state === "failed" ? " fail" : "") +
            '" aria-hidden="true"></span>';
      return (
        "<li>" +
        mark +
        "<span>" +
        esc(step.label) +
        "<small" +
        (state === "failed" ? ' class="falhou"' : "") +
        ">" +
        esc(STEP[state] || state) +
        (step.detail ? " · " + esc(step.detail) : "") +
        "</small></span></li>"
      );
    })
    .join("");
  const finished = !starting && (run.state === "done" || run.state === "failed");
  const output = (run.output || []).join("\n");
  return (
    '<h2 id="instalar-titulo">' +
    (finished
      ? run.state === "done"
        ? "Instalação concluída"
        : "A instalação falhou"
      : "A instalar…") +
    '</h2><ol class="install-steps">' +
    rows +
    "</ol>" +
    (output && !starting ? '<pre class="install-out">' + esc(output) + "</pre>" : "") +
    (finished
      ? (run.state === "done"
          ? '<p class="hint">' + esc(run.result) + "</p>"
          : '<p class="cfg-notice">' + esc(run.result) + "</p>") +
        '<div class="cfg-actions"><button class="acao" id="instalar-fechar" type="button">Fechar</button></div>'
      : espera("A instalação corre neste computador. O modal acompanha cada passo."))
  );
}
