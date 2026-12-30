"""Change `chat-completo`, Fase 1, lado da tela (tasks 1.4, 1.8, 1.9 e 1.10).

Menu Context Usage honesto e rascunho por aba (`composerDraft`). As funções do `chat.html` rodam em
`node` com o `vscode` do webview falso (`getState`/`setState`) e sem DOM. Sem rede.
"""

from __future__ import annotations

import json
import logging
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from test_chat import CHAT_HTML, DESIGN, EXTENSION, HTTP, ROOT, _function_body, _hold, _runs, _tem
from workspace_agent.core.copy_store import write_conversations

AGORA = 1_700_000_000_000
NOMES_DO_RASCUNHO = (
    "podaRascunhos",
    "iniciaRascunhos",
    "guardaRascunho",
    "agendaRascunho",
    "gravaRascunhos",
    "trocaRascunho",
    "descartaRascunho",
)


def _node() -> str:
    node = shutil.which("node")
    if node is None:
        pytest.skip("sem node no PATH")
    return node


def _rodar(corpo_extra: str, passos: str, cenario: dict) -> dict:
    """Executa em node `corpo_extra` + `passos` com o webview falso; devolve o que `passos` retornou e o estado."""
    harness = r"""
const [codigo, passos, cenarioJson] = process.argv.slice(1);
const cenario = JSON.parse(cenarioJson);
const corpo = `
  let agora = cenario.agora;
  const Date = { now: () => agora };
  let estadoSalvo = cenario.estado === null ? undefined : cenario.estado;
  let setStates = 0;
  const vscode = {
    getState: () => (estadoSalvo === undefined ? undefined : JSON.parse(JSON.stringify(estadoSalvo))),
    setState: (estado) => { setStates += 1; estadoSalvo = JSON.parse(JSON.stringify(estado)); return estado; },
  };
  const posts = [];
  const post = (mensagem) => posts.push(mensagem);
  const timers = [];
  const setTimeout = (fn) => { timers.push(fn); return timers.length; };
  const clearTimeout = (id) => { if (id) timers[id - 1] = null; };
  const dispara = () => timers.forEach((fn, i) => { if (fn) { timers[i] = null; fn(); } });
  let compositor = "";
  const textoPedido = () => compositor;
  const definePedido = (texto) => { compositor = String(texto || ""); agendaRascunho(); };
  const digita = (texto) => { compositor = texto; agendaRascunho(); };
  const doc = (focused, tabs, rev) => ({ focused, tabs: tabs.map((id) => ({ id })), rev });
  let composerDraft = {};
  let focoAtual;
  let epocaAtual = "";
  let rascunhoTimer = 0;
  ${codigo}
  const resultado = (() => { ${passos} })();
  return {
    resultado, compositor, setStates, posts, composerDraft, focoAtual,
    estado: estadoSalvo === undefined ? null : estadoSalvo,
    pendentes: timers.filter(Boolean).length,
  };
`;
process.stdout.write(JSON.stringify(new Function("cenario", corpo)(cenario)));
"""
    done = subprocess.run(
        [_node(), "-e", harness, corpo_extra, passos, json.dumps(cenario)],
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def _constantes() -> str:
    """As constantes `RASCUNHO_*` do `chat.html` (os testes usam os valores de verdade)."""
    linhas = re.findall(r"^      (const RASCUNHO_\w+ = .+;)$", CHAT_HTML, re.M)
    assert len(linhas) == 3, linhas
    return "\n".join(linhas)


def _roda_rascunho(passos: str, estado: dict | None = None, agora: int = AGORA) -> dict:
    """Roda as funções reais do rascunho do `chat.html`. `estado` é o `setState` de uma execução anterior."""
    codigo = _constantes() + "\n" + "\n".join(_function_body(CHAT_HTML, nome) for nome in NOMES_DO_RASCUNHO)
    return _rodar(codigo, passos, {"estado": estado, "agora": agora})


# -- 1.8 e 1.10: rascunho por aba ----------------------------------------------------------------


def test_rascunho_troca_de_aba_nao_vaza() -> None:
    """[chat-do-editor] Rascunho por aba › Troca de aba não vaza."""
    saida = _roda_rascunho(
        """
        trocaRascunho(doc("A", ["A", "B"], "e1.1"));
        digita("abc");
        trocaRascunho(doc("B", ["A", "B"], "e1.2"));
        const emB = compositor;
        digita("xyz");
        trocaRascunho(doc("A", ["A", "B"], "e1.3"));
        const emA = compositor;
        trocaRascunho(doc("B", ["A", "B"], "e1.4"));
        return { emB, emA, deNovoEmB: compositor };
        """
    )
    assert saida["resultado"] == {"emB": "", "emA": "abc", "deNovoEmB": "xyz"}


def test_rascunho_nao_sai_do_webview() -> None:
    """[chat-do-editor] Rascunho por aba › Rascunho não sai do webview: nenhum `post` leva o texto."""
    saida = _roda_rascunho(
        """
        trocaRascunho(doc("A", ["A", "B"], "e1.1"));
        digita("SEGREDO-COLADO");
        dispara();
        trocaRascunho(doc("B", ["A", "B"], "e1.2"));
        descartaRascunho("B");
        return null;
        """
    )
    assert saida["posts"] == []
    assert list(saida["estado"]) == ["composerDraft"]
    assert saida["estado"]["composerDraft"]["A"]["t"] == "SEGREDO-COLADO"


def test_rascunho_fechar_aba_descarta() -> None:
    """[chat-do-editor] Rascunho por aba › Fechar a aba descarta; reabrir pelo histórico começa vazio."""
    saida = _roda_rascunho(
        """
        trocaRascunho(doc("A", ["A", "B"], "e1.1"));
        digita("abc");
        trocaRascunho(doc("B", ["B"], "e1.2"));
        const guardado = JSON.stringify(vscode.getState().composerDraft);
        const emB = compositor;
        trocaRascunho(doc("A", ["A", "B"], "e1.3"));
        return { guardado, emB, reaberta: compositor };
        """
    )
    assert saida["resultado"] == {"guardado": "{}", "emB": "", "reaberta": ""}
    assert "A" not in saida["estado"]["composerDraft"]


def test_rascunho_fechar_aba_sem_foco_descarta() -> None:
    """Fechar uma aba que não está em foco também leva o rascunho dela, sem mexer no compositor da aba em foco."""
    saida = _roda_rascunho(
        """
        trocaRascunho(doc("A", ["A", "B"], "e1.1"));
        digita("abc");
        trocaRascunho(doc("B", ["A", "B"], "e1.2"));
        digita("xyz");
        trocaRascunho(doc("B", ["B"], "e1.3"));
        return { estado: JSON.stringify(vscode.getState().composerDraft), compositor };
        """
    )
    restantes = json.loads(saida["resultado"]["estado"])
    assert "A" not in restantes and restantes["B"]["t"] == "xyz"
    assert saida["resultado"]["compositor"] == "xyz"


def test_rascunho_fechamento_recusado_nao_apaga() -> None:
    """O `×` não apaga nada no clique: se o servidor mantém a aba na lista, o texto continua lá."""
    saida = _roda_rascunho(
        """
        trocaRascunho(doc("A", ["A", "B"], "e1.1"));
        digita("abc");
        trocaRascunho(doc("A", ["A", "B"], "e1.2"));
        return compositor;
        """
    )
    assert saida["resultado"] == "abc"


def test_rascunho_ultima_aba_fechada_passa_o_texto_para_a_proxima() -> None:
    """Fechar a última aba com texto digitado: o texto fica na tela e vai para a próxima aba aberta."""
    saida = _roda_rascunho(
        """
        trocaRascunho(doc("A", ["A"], "e1.1"));
        digita("abc");
        trocaRascunho(doc("", [], "e1.2"));
        const naTela = compositor;
        trocaRascunho(doc("B", ["B"], "e1.3"));
        return { naTela, emB: compositor, guardado: composerDraft.B ? composerDraft.B.t : null, deA: "A" in composerDraft };
        """
    )
    assert saida["resultado"] == {"naTela": "abc", "emB": "abc", "guardado": "abc", "deA": False}


def test_rascunho_prazo_nao_renova_ao_trocar_de_aba() -> None:
    """Trocar de aba ou restaurar o rascunho não renova o TTL; só digitar renova."""
    saida = _roda_rascunho(
        """
        trocaRascunho(doc("A", ["A", "B"], "e1.1"));
        digita("abc");
        const criado = composerDraft.A.em;
        agora += 3600000;
        trocaRascunho(doc("B", ["A", "B"], "e1.2"));
        trocaRascunho(doc("A", ["A", "B"], "e1.3"));
        const depoisDaTroca = composerDraft.A.em;
        agora += 3600000;
        digita("abcd");
        return { criado, depoisDaTroca, depoisDeDigitar: composerDraft.A.em, agora };
        """
    )
    r = saida["resultado"]
    assert r["depoisDaTroca"] == r["criado"]
    assert r["depoisDeDigitar"] == r["agora"] > r["criado"]


def test_rascunho_sobrevive_a_recarregar_o_webview() -> None:
    """[chat-do-editor] Rascunho por aba › o rascunho sobrevive a recarregar o webview."""
    primeira = _roda_rascunho(
        """
        trocaRascunho(doc("A", ["A", "B"], "e1.1"));
        digita("abc");
        gravaRascunhos();
        return null;
        """
    )
    assert primeira["estado"]["composerDraft"]["A"]["t"] == "abc"
    segunda = _roda_rascunho(
        """
        iniciaRascunhos();
        trocaRascunho(doc("A", ["A", "B"], "e1.9"));
        return compositor;
        """,
        estado=primeira["estado"],
        agora=AGORA + 60_000,
    )
    assert segunda["resultado"] == "abc"


def test_rascunho_texto_vazio_remove_a_entrada() -> None:
    """[chat-do-editor] Rascunho por aba › Enviar descarta; o texto devolvido por um envio perdido volta."""
    saida = _roda_rascunho(
        """
        trocaRascunho(doc("A", ["A"], "e1.1"));
        digita("abc");
        gravaRascunhos();
        const antes = Object.keys(vscode.getState().composerDraft);
        definePedido("");
        gravaRascunhos();
        const depoisDoEnvio = Object.keys(vscode.getState().composerDraft);
        definePedido("abc");
        gravaRascunhos();
        return { antes, depoisDoEnvio, devolvido: Object.keys(vscode.getState().composerDraft) };
        """
    )
    assert saida["resultado"] == {"antes": ["A"], "depoisDoEnvio": [], "devolvido": ["A"]}


def test_rascunho_debounce_grava_uma_vez() -> None:
    """Cinco digitações seguidas gravam uma vez, quando o debounce dispara."""
    saida = _roda_rascunho(
        """
        trocaRascunho(doc("A", ["A"], "e1.1"));
        for (const texto of ["a", "ab", "abc", "abcd", "abcde"]) digita(texto);
        const antes = vscode.getState() === undefined ? 0 : 1;
        const setStatesAntes = setStates;
        dispara();
        return { antes, setStatesAntes, setStatesDepois: setStates };
        """
    )
    assert saida["resultado"] == {"antes": 0, "setStatesAntes": 0, "setStatesDepois": 1}
    assert saida["estado"]["composerDraft"]["A"]["t"] == "abcde"
    assert saida["pendentes"] == 0


def test_rascunho_draft_de_outro_processo_descartado() -> None:
    """`draft-N` reinicia a cada processo: a entrada de outra época não vale; a de agente real vale."""
    estado = {
        "composerDraft": {
            "draft-1": {"t": "texto de outro processo", "em": AGORA - 1000, "ep": "antiga"},
            "agent-9": {"t": "conversa real", "em": AGORA - 1000, "ep": "antiga"},
        }
    }
    saida = _roda_rascunho(
        """
        iniciaRascunhos();
        trocaRascunho(doc("draft-1", ["draft-1", "agent-9"], "nova.3"));
        const emDraft = compositor;
        trocaRascunho(doc("agent-9", ["draft-1", "agent-9"], "nova.4"));
        return { emDraft, emAgente: compositor };
        """,
        estado=estado,
    )
    assert saida["resultado"] == {"emDraft": "", "emAgente": "conversa real"}


def test_rascunho_expirado_descartado() -> None:
    """O TTL vale: a entrada vencida some ao iniciar, do mapa e do estado gravado."""
    saida = _roda_rascunho(
        """
        estadoSalvo = { composerDraft: {
          velho: { t: "vencido", em: agora - RASCUNHO_TTL - 1000, ep: "e1" },
          novo: { t: "recente", em: agora - 1000, ep: "e1" },
          torto: { t: 7, em: agora, ep: "e1" },
        } };
        iniciaRascunhos();
        return { mapa: Object.keys(composerDraft), estado: Object.keys(vscode.getState().composerDraft) };
        """
    )
    assert saida["resultado"] == {"mapa": ["novo"], "estado": ["novo"]}


def test_rascunho_limite_de_entradas() -> None:
    """Passou do limite de entradas, ficam as mais recentes."""
    saida = _roda_rascunho(
        """
        const entradas = {};
        for (let i = 0; i < RASCUNHO_MAX + 5; i += 1) {
          entradas["agent-" + i] = { t: "texto " + i, em: agora - 1000 * (RASCUNHO_MAX + 5 - i), ep: "e1" };
        }
        estadoSalvo = { composerDraft: entradas };
        iniciaRascunhos();
        const chaves = Object.keys(composerDraft);
        return { total: chaves.length, max: RASCUNHO_MAX, temOMaisNovo: chaves.includes("agent-" + (RASCUNHO_MAX + 4)), temOMaisVelho: chaves.includes("agent-0") };
        """
    )
    resultado = saida["resultado"]
    assert resultado["total"] == resultado["max"]
    assert resultado["temOMaisNovo"] is True and resultado["temOMaisVelho"] is False


def test_rascunho_aba_que_some_apos_envio_nao_regrava() -> None:
    """O envio de `draft-N` religa a aba ao agente real: nada fica sob `draft-N` e o texto novo é da aba nova."""
    saida = _roda_rascunho(
        """
        trocaRascunho(doc("draft-1", ["draft-1"], "e1.1"));
        digita("abc");
        definePedido("");
        trocaRascunho(doc("agent-1", ["agent-1"], "e1.2"));
        const semTexto = { chaves: Object.keys(composerDraft), compositor };
        digita("depois do envio");
        gravaRascunhos();
        return { semTexto, chaves: Object.keys(vscode.getState().composerDraft) };
        """
    )
    assert saida["resultado"]["semTexto"] == {"chaves": [], "compositor": ""}
    assert saida["resultado"]["chaves"] == ["agent-1"]


def test_rascunho_texto_digitado_depois_do_envio_vai_para_a_aba_nova() -> None:
    """Texto digitado entre o envio e a resposta do servidor é adotado pela aba que religou `draft-N`."""
    saida = _roda_rascunho(
        """
        trocaRascunho(doc("draft-1", ["draft-1"], "e1.1"));
        digita("abc");
        definePedido("");
        digita("segunda ideia");
        trocaRascunho(doc("agent-1", ["agent-1"], "e1.2"));
        return { compositor, chaves: Object.keys(composerDraft) };
        """
    )
    assert saida["resultado"] == {"compositor": "segunda ideia", "chaves": ["agent-1"]}


def test_rascunho_sem_foco_novo_nao_mexe_no_compositor() -> None:
    """Documento sem `focused` (campo ausente) e documento da mesma aba não trocam nem apagam o texto."""
    saida = _roda_rascunho(
        """
        trocaRascunho(doc("A", ["A"], "e1.1"));
        digita("abc");
        trocaRascunho({ tabs: [{ id: "A" }], rev: "e1.2" });
        trocaRascunho(doc("A", ["A"], "e1.3"));
        return compositor;
        """
    )
    assert saida["resultado"] == "abc"


# -- 1.8 e 1.9: nada do rascunho vai ao processo ---------------------------------------------------


def test_conversations_json_sem_rascunho(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    """[chat-do-editor] Rascunho não sai do webview: nem `conversations.json` nem log; a ação é desconhecida."""
    marcador = "SEGREDO-NO-RASCUNHO"
    runs, _port = _runs()
    _hold(runs, "agent-1", "repo", "pessoal", "um pedido")
    with caplog.at_level(logging.DEBUG):
        runs.editor_act({"action": "composerDraft", "id": "agent-1", "text": marcador})
        document = runs.editor_document()
    write_conversations(tmp_path, runs, "pessoal", ())
    arquivos = list(tmp_path.rglob("*.json"))
    assert arquivos
    for arquivo in arquivos:
        texto = arquivo.read_text(encoding="utf-8")
        assert marcador not in texto
        assert "composerDraft" not in texto and "rascunho" not in texto.lower()
    assert marcador not in json.dumps(document)
    assert marcador not in caplog.text


def test_extensao_e_backend_sem_rascunho() -> None:
    """A extensão e o processo não conhecem o rascunho; as funções dele não falam com o processo."""
    for fonte in (EXTENSION, HTTP):
        assert "composerDraft" not in fonte
    for nome in ("agent/runs.py", "core/copy_store.py", "agent/chat.py", "core/domain.py"):
        assert "composerDraft" not in (ROOT / "src" / "workspace_agent" / nome).read_text(encoding="utf-8")
    for nome in NOMES_DO_RASCUNHO:
        corpo = _function_body(CHAT_HTML, nome)
        for proibido in ("post(", "fetch(", "XMLHttpRequest", "localStorage", "sessionStorage", "postMessage"):
            assert proibido not in corpo, (nome, proibido)
    # Nenhum `post({...})` do chat leva o mapa de rascunhos.
    assert not re.search(r"post\(\{[^}]*(composerDraft|rascunho)", CHAT_HTML)
    # O estado do webview só guarda o mapa; e a view do chat continua sem `retainContextWhenHidden`.
    assert _tem("vscode.setState({ composerDraft: composerDraft })", CHAT_HTML)
    assert 'registerWebviewViewProvider("workspaceAgent.chat", new ChatPage())' in EXTENSION


def test_chat_html_rascunho_ligacoes() -> None:
    """As ligações do rascunho na tela: ganchos, `×`, ordem em `desenha` e `iniciaRascunhos` antes do `load`."""
    assert CHAT_HTML.count("acquireVsCodeApi()") == 1
    assert "vscode.getState()" in CHAT_HTML and "vscode.setState(" in CHAT_HTML
    assert "agendaRascunho()" in _function_body(CHAT_HTML, "definePedido")
    assert "agendaRascunho()" in _function_body(CHAT_HTML, "escolheSlash")
    entrada = CHAT_HTML[CHAT_HTML.index('pedido.addEventListener("input"') : CHAT_HTML.index('pedido.addEventListener("keyup"')]
    assert "agendaRascunho()" in entrada
    composicao = CHAT_HTML[
        CHAT_HTML.index('pedido.addEventListener("compositionend"') : CHAT_HTML.index('pedido.addEventListener("input"')
    ]
    assert "agendaRascunho()" in composicao
    abas = _function_body(CHAT_HTML, "desenhaAbas")
    # O `×` só pede o fechamento: o rascunho some quando o servidor tira a aba da lista.
    assert "descartaRascunho" not in abas and 'post({ action: "close", id: tab.id })' in abas
    desenha = _function_body(CHAT_HTML, "desenha")
    assert desenha.index("trocaRascunho(data)") < desenha.index("aguardandoEnvio && envioPendente")
    assert desenha.index("trocaRascunho(data)") < desenha.index("aplicaFio(data)")
    # A extensão e o servidor só mandam o documento: a tela decide a troca por `data.focused`, não pelo clique.
    assert 'post({ action: "select", id: tab.id })' in abas
    assert "trocaRascunho" not in abas
    assert "visibilitychange" in CHAT_HTML and "pagehide" in CHAT_HTML
    assert CHAT_HTML.index("      iniciaRascunhos();") < CHAT_HTML.rindex('post({ action: "load" })')


def test_design_rascunho_por_aba() -> None:
    """[1.7] A maquete guarda o texto por aba (`rascunhos`) e o usa na troca de aba e no `×`."""
    assert "var rascunhos = {}" in DESIGN
    assert "rascunhos[focoDoRascunho]" in DESIGN
    assert "delete rascunhos[fechada]" in DESIGN
    assert "trocaRascunho();" in DESIGN


# -- 1.4: menu Context Usage honesto ---------------------------------------------------------------


def test_chat_html_context_usage_honesto() -> None:
    """[chat-do-editor] Context Usage só com o que se conta: sem 256K fixo, sem linhas sem fonte, com «~»."""
    inicio = CHAT_HTML.index('id="menu-contexto"')
    inicial = CHAT_HTML[inicio : CHAT_HTML.index('class="composer-row"', inicio)]
    assert "256" not in re.sub(r"<!--.*?-->", "", inicial, flags=re.S)
    assert re.search(r'<span id="contexto-tokens">\s*</span>', inicial)
    corpo = _function_body(CHAT_HTML, "desenhaContexto")
    assert "256" not in corpo
    assert '" tokens"' in corpo and '% Full"' in corpo  # sem e com limite
    assert _tem('getElementById("contexto-vazio").hidden = !!usage', corpo)
    assert "typeof usage.percent" in corpo
    for sem_fonte in ("System prompt", "Tool definitions", "Subagent definitions"):
        assert sem_fonte not in corpo  # os rótulos vêm do documento, não da tela
    assert "256000" not in DESIGN
    rotulos = ("System prompt", "Tool definitions", "Rules", "Skills", "MCP & dynamic tools", "Subagent definitions", "Conversation")
    posicoes = [DESIGN.index(f'label: "{rotulo}"') for rotulo in rotulos]
    assert posicoes == sorted(posicoes)
    assert "Summarized conversation" not in DESIGN


def _roda_desenha_contexto(casos: list[dict | None]) -> list[dict]:
    """Roda o `desenhaContexto` real do `chat.html` em node com um DOM mínimo; um resultado por caso."""
    codigo = "\n".join(_function_body(CHAT_HTML, nome) for nome in ("circunferencia", "desenhaContexto"))
    harness = r"""
const [codigo, casosJson] = process.argv.slice(1);
const corpo = `
  class No {
    constructor() { this.hidden = false; this.attrs = {}; this.style = {}; this.filhos = []; this.texto = ""; this.href = ""; this.className = ""; }
    get textContent() { return this.texto; }
    set textContent(valor) { this.texto = valor; this.filhos = []; }
    setAttribute(nome, valor) { this.attrs[nome] = valor; }
    appendChild(filho) { this.filhos.push(filho); }
  }
  const nos = {};
  const document = {
    getElementById: (id) => (nos[id] = nos[id] || new No()),
    createElement: () => new No(),
  };
  let contextoCache = null;
  ${codigo}
  return JSON.parse(casos).map((usage) => {
    desenhaContexto(usage);
    const anel = nos["contexto-anel"];
    return {
      vazioOculto: nos["contexto-vazio"].hidden,
      resumoOculto: nos["contexto-resumo"].hidden,
      pctOculto: nos["contexto-pct"].hidden,
      pct: nos["contexto-pct"].textContent,
      tokens: nos["contexto-tokens"].textContent,
      barraOculta: nos["contexto-barra"].hidden,
      fatiasDaBarra: nos["contexto-barra"].filhos.length,
      linhas: nos["contexto-partes"].filhos.map((linha) => linha.filhos[1].textContent),
      deslocamento: Number(anel.attrs["stroke-dashoffset"]),
      circunferencia: Number(anel.attrs["stroke-dasharray"]),
    };
  });
`;
process.stdout.write(JSON.stringify(new Function("casos", corpo)(casosJson)));
"""
    done = subprocess.run(
        [_node(), "-e", harness, codigo, json.dumps(casos)], capture_output=True, text=True, timeout=30, check=False
    )
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def test_desenha_contexto_sem_limite_em_node() -> None:
    """[chat-do-editor] Modelo sem limite: «~N tokens», sem percentual, barra oculta, anel vazio, linhas mantidas."""
    parte = {"id": "conversation", "label": "~Conversation", "tokens": 1200, "display": "1.2K", "color": "#f0883e"}
    habilidades = {"id": "skills", "label": "~Skills", "tokens": 300, "display": "300", "color": "#e2c541"}
    sem_limite = {
        "percent": None,
        "limit": None,
        "used": 1500,
        "usedDisplay": "~1.5K",
        "limitDisplay": None,
        "parts": [habilidades, parte],
    }
    com_limite = {
        "percent": 10,
        "limit": 200000,
        "used": 20000,
        "usedDisplay": "~20K",
        "limitDisplay": "200K",
        "parts": [parte],
    }
    reais = {**com_limite, "percent": 15, "used": 30000, "usedDisplay": "30K", "real": True}
    sem_uso, sem, com, real = _roda_desenha_contexto([None, sem_limite, com_limite, reais])

    assert sem_uso["vazioOculto"] is False and sem_uso["resumoOculto"] is True and sem_uso["barraOculta"] is True
    assert sem_uso["deslocamento"] == sem_uso["circunferencia"] and sem_uso["linhas"] == []

    assert sem["vazioOculto"] is True and sem["resumoOculto"] is False
    assert sem["tokens"] == "~1.5K tokens" and " / " not in sem["tokens"] and "%" not in sem["tokens"]
    assert sem["pctOculto"] is True and sem["pct"] == "" and sem["barraOculta"] is True
    assert sem["deslocamento"] == sem["circunferencia"]
    assert sem["linhas"] == ["~Skills", "~Conversation"]

    assert com["pctOculto"] is False and com["pct"] == "10% Full"
    assert com["tokens"] == "~20K / 200K Tokens"
    assert com["barraOculta"] is False and com["fatiasDaBarra"] == 2  # a parte e o espaço livre
    assert com["deslocamento"] == pytest.approx(com["circunferencia"] * 0.9)

    assert real["pct"] == "15% Full" and real["tokens"] == "30K / 200K Tokens" and "~" not in real["tokens"]
