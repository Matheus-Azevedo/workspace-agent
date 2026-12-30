const vscode = acquireVsCodeApi();
const fio = document.getElementById("chat-fio");
const irFim = document.getElementById("chat-ir-fim");
// `seguindo`: a pessoa está no fim do fio e ele acompanha o que muda; quem lê acima não é
// movido. `descendo`: a rolagem suave da seta está em curso. `topoPosto`: o último `scrollTop`
// visto, para saber se a pessoa subiu.
let seguindo = true;
let descendo = false;
let topoPosto = 0;
const abas = document.getElementById("chat-abas");
const historico = document.getElementById("chat-history");
const vazio = document.getElementById("chat-vazio");
const carregando = document.getElementById("chat-loading");
const aviso = document.getElementById("uso-aviso");
const chipModo = document.getElementById("chip-modo");
const chipModelo = document.getElementById("chip-modelo");
const enviar = document.getElementById("chat-enviar");
const parar = document.getElementById("chat-parar");
const pedido = document.getElementById("pedido");

// O fio é uma lista de blocos (um por linha do fio). Cada bloco guarda os nós que criou,
// para trocar só o sufixo que mudou, uma vez por frame.
let blocos = [];
let nodosBlocos = [];
let sujoDesde = Infinity;
let quadroFio = 0;
let chaveAbas = "";
let abasAtuais = { tabs: [], focused: "" };
// O prefixo `draft-` faz o texto digitado nela passar para a aba que o servidor criar.
const ABA_PROVISORIA = "draft-provisoria";
let chaveHistorico = "";
let chaveModelos = "";
let modelosCache = [];
let slashCache = [];
let slashVisivel = [];
let slashIndice = 0;
let modeloMarcado = null;
let esperaPainel = 0;
let painelAtual = "";
let contextoCache = null;
// Rascunho por aba (chat-completo 1.8): id do agente -> {t: texto, em: instante em ms, ep:
// época do processo}. Vive só no webview (getState/setState); nada disto vai ao processo.
// `draft-N` reinicia a cada processo: a época (parte de `rev` antes do ponto) separa os de
// processos diferentes. O estado do webview pode ir a disco, então há TTL e limite de
// entradas: um segredo colado no compositor fica, no máximo, até o TTL.
const RASCUNHO_TTL = 24 * 60 * 60 * 1000;
const RASCUNHO_MAX = 20;
const RASCUNHO_DEBOUNCE = 300;
let composerDraft = {};
let focoAtual;
let epocaAtual = "";
let rascunhoTimer = 0;
let gravacao = null;
let ditando = false;
let agenteTrabalhando = false;
// `document.asking`: há pergunta da run esperando resposta.
let perguntaAberta = false;
let envioPendente = "";
let aguardandoEnvio = false;
let contaAtual = "";
let pastaAtual = "";
let erroAvisado = "";
let pedindoComposicao = false;
// Desfazer próprio do compositor: repintar o innerHTML inutiliza a pilha nativa.
const DESFAZER_MAX = 200;
const DESFAZER_PAUSA = 500;
let passosDesfazer = [{ texto: "", cursor: 0 }];
let passoAtual = 0;
// `inputType` e hora da digitação que o próximo caractere pode continuar; "" fecha o grupo.
let tipoDesfazer = "";
let quandoDesfazer = 0;
let selecaoAntes = false;
const terminais = document.getElementById("terminais");
const terminaisTopo = document.getElementById("terminais-topo");
const terminaisLista = document.getElementById("terminais-lista");
let listaTerminais = [];
let chaveTerminais = "";
// Ids com «Parar» pedido: o botão fica desligado até a resposta.
const parandoTerminais = new Set();
// O que a pessoa abriu ou fechou nos blocos de terminal do fio, por `data-call`.
const escolhaTerminal = new Map();
// O aviso acima do compositor é um só. Prioridade: erro da run, falha de conexão, limite.
let runErro = null;
let avisoLimite = null;
let conexaoFalhas = 0;
let conexaoDispensada = false;
let modoAviso = "";
// Aviso curto sem ação (recusa de resumir ou de editar), o quarto uso do mesmo componente.
let avisoInfo = "";
// Resumir não abre run: `document.summarizing` liga «Resumindo…» e desabilita «Editar».
let resumindo = false;
// A aba em foco no último documento. A edição no lugar do balão vale para uma só aba.
let focoDoFio = "";
// Edição no lugar do balão: {agente, line, original, texto, enviando}. Vive aqui, e não no
// rascunho do compositor: o fio é redesenhado por patch e o campo é remontado em cima dele.
let edicao = null;
let copiadoTimer = 0;
let copiadoId = "";
// Falhas seguidas da extensão com o processo: a partir de 1 o fio mostra «Reconectando…»,
// a partir de 5 (cerca de 8 s: recuo de 0,5, 1, 2 e 4 s) abre o aviso «Falha de conexão».
const FALHAS_AVISO = 5;
// O fio antes do envio otimista, para devolvê-lo se o pedido não chegar.
let antesDoEnvio = null;

function post(message) {
  vscode.postMessage(message);
}
