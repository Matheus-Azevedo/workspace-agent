function cartaoCelular(title, dot, state, hint, body, buttons) {
  return (
    '<section class="work cel"><h2>' +
    esc(title) +
    "</h2>" +
    (state
      ? '<div class="situacao"><i class="ponto ' + dot + '"></i>' + esc(state) + "</div>"
      : "") +
    '<p class="hint">' +
    esc(hint) +
    "</p>" +
    body +
    '<div class="acts">' +
    buttons +
    "</div></section>"
  );
}

function campoCopia(label, id, value, button, name) {
  return (
    '<div class="field"><label for="' +
    id +
    '">' +
    esc(label) +
    '</label><div class="copia"><input id="' +
    id +
    '" value="' +
    esc(value) +
    '" readonly /><button class="novo" type="button" id="' +
    button +
    '" aria-label="' +
    esc(name) +
    '">Copiar</button></div></div>'
  );
}

// O clique no cartão Túnel que ainda espera resposta, e a hora da última conferência do cloudflared.
let pedidoTunel = "";
let conferido = "";

function pediuTunel(action) {
  if (!["tunnelOn", "tunnelOff", "tunnelCheck"].includes(action)) return;
  pedidoTunel = action;
  conferido = "";
  draw();
}

function respondeuTunel() {
  if (pedidoTunel === "tunnelCheck") conferido = new Date().toLocaleTimeString("pt-BR");
  pedidoTunel = "";
}

// Enquanto o endereço não responde, a página pergunta de novo sozinha.
function preparandoTunel() {
  const cel = (doc && doc.celular) || {};
  return page === "Celular" && !pedidoTunel && cel.tunnel === "on" && cel.tunnelReady === false;
}

// Logo acima dos botões: o que o último clique fez. Um guia de antes desta versão não manda
// `tunnelReady`, e o cartão fica só com o endereço.
function avisosTunel(cel, cloudflared) {
  if (pedidoTunel === "tunnelOn") return avisoCelular("leve", "Ligando o túnel…");
  if (pedidoTunel === "tunnelOff") return avisoCelular("leve", "Desligando o túnel…");
  if (pedidoTunel === "tunnelCheck") return avisoCelular("leve", "Verificando…");
  let html = "";
  if (cel.tunnel === "on" && cel.tunnelReady === true)
    html += avisoCelular("", "Pronto para usar no celular.");
  else if (cel.tunnel === "on" && cel.tunnelReady === false)
    html += avisoCelular(
      "leve",
      cel.tunnelLate
        ? "O endereço está demorando mais que o normal. Se o celular não conectar, desligue o túnel e ligue de novo."
        : "Preparando o endereço. Pode levar alguns minutos. Não desligue o túnel.",
    );
  else if (cel.tunnelDown)
    html += avisoCelular("falha", "O caminho de fora caiu. O endereço de fora deixou de valer.");
  return html + (cloudflared ? avisoCelular(cloudflared[0], cloudflared[1]) : "");
}

function avisoCelular(kind, text) {
  return '<div class="aviso ' + kind + '" role="status">' + esc(text) + "</div>";
}

// Só depois que a busca achou uma versão publicada do app: antes disso o endereço não existe.
function baixarApp() {
  if (!doc.appVersion) return "";
  return cartaoCelular(
    "App do celular",
    "",
    "",
    "Aponte a câmera do celular para baixar o app. Ao abrir o arquivo, o Android pede para permitir a instalação pelo navegador.",
    '<div class="qr">' + QR_DO_APP + "</div>",
    '<button class="novo" type="button" id="copiar-app">Copiar link</button>',
  );
}

function celular() {
  const cel = doc.celular || {};
  const page =
    '<div class="head-row"><div><h2>Celular</h2><p class="hint">Como o app alcança este computador, em casa e na rua. O endereço e o segredo vão na tela Conectar do app.</p></div></div>' +
    '<div class="grade larga">';
  if (!cel.guide) {
    return (
      page +
      cartaoCelular(
        "Guia",
        "falha",
        "Fora do ar",
        "O guia atende o celular por todos os espaços, abertos ou fechados.",
        avisoCelular("falha", cel.text || "O guia não está no ar."),
        acao("Subir o guia", { action: "startGuide" }, "acao"),
      ) +
      cartaoCelular(
        "Este computador",
        "",
        "",
        (doc.desktop || {}).text || "",
        instalarProgresso(),
        '<button class="novo" type="button" data-go="installComputer">Instalar este computador</button>',
      ) +
      "</div>"
    );
  }
  const casa = cartaoCelular(
    "Cabo e Wi-Fi",
    cel.homeBusy || !cel.address ? "falha" : "",
    cel.homeBusy ? "Fora do ar" : cel.address ? "No ar" : "Sem endereço de rede",
    "Em casa, informe este endereço e este segredo no app. O segredo vale para todos os espaços e não é a chave da plataforma.",
    (cel.homeBusy
      ? avisoCelular(
          "falha",
          cel.homeText + " O endereço da casa não está disponível. Os espaços continuam abrindo.",
        )
      : cel.address
        ? campoCopia(
            "Endereço para o celular",
            "endereco-casa",
            cel.address,
            "copiar-casa",
            "Copiar endereço da casa",
          )
        : avisoCelular("leve", cel.homeText)) +
      campoCopia("Segredo", "segredo", cel.secret, "copiar-segredo", "Copiar segredo"),
    '<button class="fechar" type="button" data-go="replaceSecret">Gerar outro</button>',
  );
  const ligado = cel.tunnel === "on";
  const caiu = !ligado && cel.tunnelDown;
  const ligando = pedidoTunel === "tunnelOn";
  const preparando = ligado && cel.tunnelReady === false;
  const cloudflared = {
    present:
      conferido || !(ligado || caiu)
        ? [
            "",
            "O cloudflared está instalado neste computador." +
              (conferido ? " Verificado às " + conferido + "." : ""),
          ]
        : null,
    missing: ["leve", "O cloudflared não está neste computador. Nada foi baixado."],
    installing: ["leve", "Instalando o cloudflared…"],
    failed: ["falha", "O cloudflared não foi instalado. Nada ficou pela metade."],
  }[cel.cloudflared];
  const tunel = cartaoCelular(
    "Túnel",
    ligando || preparando ? "nova" : ligado ? "" : caiu ? "falha" : "off",
    ligando
      ? "Ligando"
      : preparando
        ? "Preparando"
        : ligado
          ? "Ligado"
          : caiu
            ? "Caiu"
            : "Desligado",
    "Abre um caminho deste computador para o celular na rua. Fechar a janela de um espaço não desliga o túnel.",
    (ligado && (!preparando || cel.tunnelLate)
      ? campoCopia(
          "Endereço de fora",
          "endereco-tunel",
          cel.tunnelAddress,
          "copiar-endereco",
          "Copiar endereço de fora",
        )
      : "") + avisosTunel(cel, cloudflared),
    acao(
      "Verificar cloudflared",
      { action: "tunnelCheck" },
      "novo",
      pedidoTunel ? "disabled" : "",
    ) +
      (cel.cloudflared === "missing"
        ? '<button class="novo" type="button" data-go="tunnelInstall">Instalar cloudflared</button>'
        : "") +
      (ligado
        ? acao("Desligar túnel", { action: "tunnelOff" }, "fechar", pedidoTunel ? "disabled" : "")
        : acao("Ligar túnel", { action: "tunnelOn" }, "acao", pedidoTunel ? "disabled" : "")),
  );
  const guia = cartaoCelular(
    "Guia",
    "",
    "No ar",
    "Atende o celular por todos os espaços. Um espaço fechado sobe sem janela quando o celular pede.",
    '<button class="interruptor' +
      (cel.autostart ? " on" : "") +
      '" type="button" role="switch" aria-checked="' +
      (cel.autostart ? "true" : "false") +
      "\" data-post='" +
      esc(JSON.stringify({ action: "autostart", on: !cel.autostart })) +
      "'><i></i>Subir com a sessão</button>" +
      instalarProgresso(),
    '<button class="novo" type="button" data-go="installComputer">Instalar este computador</button>' +
      '<button class="fechar" type="button" data-go="stopGuide">Encerrar o guia</button>',
  );
  return (
    page +
    baixarApp() +
    casa +
    (cel.homeBusy ? "" : tunel) +
    claudePeloCelular(cel) +
    guia +
    "</div>"
  );
}

// Um guia de antes desta versão não manda o campo: o cartão não aparece.
function claudePeloCelular(cel) {
  if (typeof cel.claudePhone !== "boolean") return "";
  const on = cel.claudePhone;
  return cartaoCelular(
    "Claude pelo celular",
    on ? "" : "off",
    on ? "Ligado" : "Desligado",
    "Com isto ligado, o celular envia mensagens, responde perguntas, permite ações e para o Claude nos espaços Claude. Desligado, ele só lê.",
    (on
      ? avisoCelular(
          "leve",
          "Espaços abertos passam a aceitar o celular depois de fechados e abertos de novo.",
        )
      : "") +
      '<button class="interruptor' +
      (on ? " on" : "") +
      '" type="button" role="switch" aria-checked="' +
      on +
      '" ' +
      (on
        ? "data-post='" + esc(JSON.stringify({ action: "claudePhone", on: false })) + "'"
        : 'data-go="claudePhone"') +
      "><i></i>Aceitar pedidos do celular</button>",
    "",
  );
}

function ligarClaude() {
  return (
    '<div class="dialogo"><h2>Ligar o Claude pelo celular?</h2>' +
    '<p class="hint" style="margin-top:8px">Quem tem o segredo do celular passa a poder pedir ao Claude que mexa nos arquivos e rode comandos neste computador, com o seu plano.</p>' +
    '<p class="hint" style="margin-top:8px">O login continua só na extensão do Claude. Esta função não é da Anthropic, e as regras dela não deixam claro se este uso é permitido. Ligue por sua conta.</p>' +
    '<div class="acts"><button class="novo" type="button" id="cancelar">Cancelar</button>' +
    '<button class="acao" type="button" id="confirmar-claude">Ligar</button></div></div>'
  );
}

function instalarProgresso() {
  const install = (doc.desktop || {}).install || {};
  if (!install.state || install.state === "idle") return "";
  const steps = (install.steps || [])
    .map((step) => "<li>" + esc(step.label) + " — " + esc(step.state) + "</li>")
    .join("");
  return (
    '<ol class="passos">' +
    steps +
    "</ol>" +
    (install.result ? '<p class="hint">' + esc(install.result) + "</p>" : "")
  );
}

function gerarOutro() {
  return (
    '<div class="dialogo"><h2>Gerar outro segredo?</h2><p class="hint" style="margin-top:8px">O segredo atual deixa de valer. O celular precisa do novo para alcançar os espaços.</p>' +
    '<div class="acts"><button class="novo" type="button" id="cancelar">Cancelar</button>' +
    '<button class="fechar" type="button" id="confirmar-segredo">Gerar outro</button></div></div>'
  );
}

function encerrarGuia() {
  return (
    '<div class="dialogo"><h2>Encerrar o guia?</h2><p class="hint" style="margin-top:8px">A escuta da casa e o túnel fecham. O celular deixa de alcançar os espaços até o guia subir de novo. Os espaços abertos continuam.</p>' +
    '<div class="acts"><button class="novo" type="button" id="cancelar">Cancelar</button>' +
    '<button class="fechar" type="button" id="confirmar-encerrar">Encerrar o guia</button></div></div>'
  );
}

function instalarComputador() {
  const desktop = doc.desktop || {};
  const steps = (desktop.steps || [])
    .map(
      (step) =>
        "<li>" + esc(step.label) + (step.admin ? " (" + esc(desktop.admin) + ")" : "") + "</li>",
    )
    .join("");
  return (
    '<div class="dialogo"><h2>' +
    esc(desktop.ask || "Instalar o que falta neste computador?") +
    '</h2><p class="hint" style="margin-top:8px">' +
    esc(desktop.text || "") +
    '</p><ol class="passos">' +
    steps +
    '</ol><div class="acts"><button class="novo" type="button" id="cancelar">Cancelar</button>' +
    '<button class="acao" type="button" id="confirmar-instalar">' +
    esc(desktop.button || "Instalar") +
    "</button></div></div>"
  );
}

function instalarCloudflared() {
  const cel = doc.celular || {};
  return (
    '<div class="dialogo"><h2>' +
    esc(cel.cloudflaredAsk || "Instalar o cloudflared?") +
    '</h2><p class="hint" style="margin-top:8px">' +
    esc(cel.cloudflaredText || "") +
    '</p><div class="acts"><button class="novo" type="button" id="cancelar">Cancelar</button>' +
    '<button class="acao" type="button" id="confirmar-cloudflared">Instalar</button></div></div>'
  );
}

function copiar(id) {
  const input = document.getElementById(id);
  if (!input) return;
  input.select();
  if (navigator.clipboard) navigator.clipboard.writeText(input.value).catch(() => {});
}
