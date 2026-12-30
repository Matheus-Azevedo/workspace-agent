// A página Atualizações: o que está instalado e o que há de novo. Procurar não instala nada.
const SITUACAO = {
  development: ["off", "Cópia de desenvolvimento"],
  failed: ["falha", "Não consegui procurar"],
  never: ["off", "Ainda não procurei"],
  new: ["nova", "Versão nova"],
  current: ["", "Em dia"],
};

function linhasDeVersao(rows) {
  return (
    '<table class="mig versoes">' +
    rows
      .map(
        ([name, now, next]) =>
          "<tr><td>" +
          esc(name) +
          "</td><td>" +
          esc(now) +
          (next && next !== now ? " → <b>" + esc(next) + "</b>" : "") +
          "</td></tr>",
      )
      .join("") +
    "</table>"
  );
}

function cartaoDeVersao(title, dot, state, hint, body, buttons) {
  return (
    '<section class="work cel"><h2>' +
    esc(title) +
    '</h2><div class="situacao"><i class="ponto ' +
    dot +
    '"></i>' +
    esc(state) +
    '</div><p class="hint">' +
    esc(hint) +
    "</p>" +
    body +
    (buttons ? '<div class="acts">' + buttons + "</div>" : "") +
    "</section>"
  );
}

const PASSOS = [
  ["baixar", "Baixar"],
  ["conferir", "Conferir o arquivo"],
  ["preparar", "Preparar ao lado da atual"],
];

function megas(bytes) {
  return Math.max(0, Math.round(bytes / 1e6));
}

// Os três passos: feito, em curso ou por fazer. A barra é só do download, o único que se mede.
function passosDaVersao(step, size) {
  const at = step.state === "ready" ? PASSOS.length : PASSOS.findIndex(([id]) => id === step.step);
  const rows = PASSOS.map(([, label], index) => {
    if (index < at)
      return "<tr><td>" + label + '</td><td><i class="ponto" title="Feito"></i></td></tr>';
    if (index > at) return '<tr class="depois"><td>' + label + "</td><td></td></tr>";
    const now = index === 0 ? megas(step.got) + " de " + megas(size) + " MB" : "Em curso";
    return "<tr><td><b>" + label + "</b></td><td>" + now + "</td></tr>";
  });
  const bar =
    at === 0
      ? '<progress aria-label="Download" max="' + size + '" value="' + step.got + '"></progress>'
      : "";
  return '<table class="mig versoes">' + rows.join("") + "</table>" + bar;
}

function cartaoPreparando() {
  const { latest, prepare: step } = atualiza;
  if (step.state === "switching")
    return cartaoDeVersao(
      "workspace-agent",
      "nova",
      "Trocando para a " + latest.version,
      "Esta janela fecha e o Início volta na versão nova. Pode levar um minuto.",
      "",
      "",
    );
  const ready = step.state === "ready";
  const windows = step.windows || [];
  const headless = step.headless || [];
  const wait = windows.length
    ? "Feche a janela destes espaços para reiniciar: " +
      windows.join(", ") +
      ". O editor pergunta pelo que não foi salvo, e uma run em curso termina antes."
    : headless.length && step.refused
      ? "O celular ou uma run está usando: " +
        headless.join(", ") +
        ". Espere um minuto e tente de novo."
      : "";
  return cartaoDeVersao(
    "workspace-agent",
    "nova",
    ready ? latest.version + " pronta" : "Preparando a " + latest.version,
    ready
      ? "Reiniciar fecha o Início e o guia, e abre a versão nova. Se ela não abrir, a " +
          atualiza.program +
          " volta sozinha. Com o túnel ligado, o endereço dele muda."
      : "Pode continuar trabalhando, e até fechar o Início. Nada em uso muda.",
    passosDaVersao(step, latest.size) +
      (step.failure
        ? '<div class="aviso falha" role="status">' + esc(step.failure) + "</div>"
        : "") +
      (wait ? '<div class="aviso leve" role="status">' + esc(wait) + "</div>" : ""),
    ready
      ? '<button class="acao" type="button" id="trocar-versao"' +
          (windows.length ? " disabled" : "") +
          ">Reiniciar e atualizar</button>"
      : '<button class="novo" type="button" id="cancelar-versao">Cancelar</button>',
  );
}

function cartaoPrograma() {
  const step = atualiza.prepare || { state: "idle" };
  if (["running", "ready", "switching"].includes(step.state)) return cartaoPreparando();
  const found = atualiza;
  const latest = found.latest;
  const development = found.status === "development";
  const rows = [
    [
      "Programa",
      found.program + (development ? " + mudanças" : ""),
      found.status === "new" ? latest.version : "",
    ],
    ["Editor", found.editor, found.status === "new" ? latest.editor : ""],
  ];
  if (found.status === "new") rows.push(["Para baixar", Math.max(1, megas(latest.size)) + " MB"]);
  else if (development || !latest)
    rows.push([
      "Última publicada",
      latest ? latest.version : found.when ? "Nenhuma ainda" : "Não conferida",
    ]);
  const notes = latest && (development || found.status === "new") ? latest.notes : "";
  const [dot, state] = SITUACAO[found.status] || SITUACAO.never;
  return cartaoDeVersao(
    "workspace-agent",
    dot,
    state,
    development
      ? "Esta cópia vem do código, com mudanças que não estão em versão publicada. Atualize pelo git e por scripts/instalar."
      : "Programa e editor vêm juntos, já testados um com o outro.",
    linhasDeVersao(rows) +
      (found.failure
        ? '<div class="aviso falha" role="status">' + esc(found.failure) + "</div>"
        : "") +
      (step.failure
        ? '<div class="aviso falha" role="status">' + esc(step.failure) + "</div>"
        : "") +
      '<button class="interruptor ' +
      (found.daily ? "on" : "") +
      '" type="button" role="switch" aria-checked="' +
      found.daily +
      '" id="procurar-diario"><i></i>Procurar todo dia</button>' +
      (notes && notasAbertas ? '<pre class="notas" tabindex="0">' + esc(notes) + "</pre>" : ""),
    (notes
      ? '<button class="novo" type="button" id="ver-notas" aria-expanded="' +
        notasAbertas +
        '">' +
        (notasAbertas ? "Esconder o que mudou" : "O que mudou") +
        "</button>"
      : "") +
      (found.status === "new"
        ? '<button class="acao" type="button" id="preparar-versao">' +
          (step.state === "failed" ? "Tentar de novo" : "Atualizar") +
          "</button>"
        : ""),
  );
}

function paginaAtualizacoes() {
  const head = '<div class="head-row"><div><h2>Atualizações</h2><p class="hint">';
  if (!atualiza)
    return (
      head +
      'Nada é instalado sem o seu clique.</p></div></div><div class="espera" role="status">Carregando…</div>'
    );
  const found = atualiza;
  const when = found.failure
    ? found.when
      ? "Última busca que deu certo: " + found.when + "."
      : "Nenhuma busca deu certo ainda."
    : found.when
      ? "Última busca: " + found.when + ". Nada é instalado sem o seu clique."
      : "Ainda não procurei. Nada é instalado sem o seu clique.";
  const claude = found.claude || [];
  return (
    head +
    esc(when) +
    '</p></div><button class="novo" type="button" id="procurar-agora"' +
    (found.searching ? " disabled" : "") +
    ">" +
    (found.searching ? "Procurando…" : "Procurar agora") +
    '</button></div><div class="grade larga">' +
    cartaoPrograma() +
    cartaoDeVersao(
      "Extensão do Claude",
      claude.length ? "" : "off",
      claude.length ? "Atualiza sozinha" : "Não instalada",
      claude.length
        ? "A versão nova entra quando um espaço Claude abre."
        : "Ela é instalada quando um espaço Claude abre pela primeira vez.",
      claude.length ? linhasDeVersao(claude.map((item) => [item.label, item.version])) : "",
      "",
    ) +
    cartaoDeVersao(
      "App do celular",
      "off",
      "Sem conferir",
      "O computador só avisa. A instalação é feita no celular.",
      linhasDeVersao([["Último a conectar", found.app || "Não informada"]]),
      '<a class="novo" href="' + esc(found.appPage) + '">Abrir página do app</a>',
    ) +
    "</div>"
  );
}

function naAtualizacoes() {
  return page === "Atualizações" && view.kind === "list";
}

// Como na API: a resposta redesenha só esta página, e o foco fica onde estava.
function chegouAtualizacoes(data) {
  const same = !foraDoAr && JSON.stringify(data) === JSON.stringify(atualiza);
  atualiza = data;
  if (same || !naAtualizacoes() || !doc) return;
  foraDoAr = false;
  redesenharAtualizacoes();
}

function redesenharAtualizacoes() {
  const id = document.activeElement && document.activeElement.id;
  draw();
  const node = id && document.getElementById(id);
  if (node) node.focus({ preventScroll: true });
}

function ligarAtualizacoes() {
  const ao = (id, run) => {
    const node = document.getElementById(id);
    if (node) node.addEventListener("click", run);
  };
  ao("procurar-agora", () => post({ action: "updatesSearch" }));
  ao("procurar-diario", () => post({ action: "updatesDaily", on: !atualiza.daily }));
  ao("preparar-versao", () => post({ action: "updatesPrepare" }));
  ao("trocar-versao", () => post({ action: "updatesSwitch" }));
  ao("cancelar-versao", () => post({ action: "updatesCancel" }));
  ao("ver-notas", () => {
    notasAbertas = !notasAbertas;
    redesenharAtualizacoes();
  });
}
