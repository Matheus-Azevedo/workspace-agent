"""Change `chat-completo`, Fase 2, lado da tela (tasks 2.4 na tela, 2.17 e 2.17b).

`/summarize` e `/compact` no compositor, o item desabilitado no menu `/`, «Resumindo…», a linha `summary` no fio,
«Editar» e a edição no lugar do balão, e os prazos da extensão para `edit` e `summarize`. O HTML do fio sai de
`thread_view`; as funções do `chat.html` e do `extension.js` rodam em `node` com DOM e `vscode` falsos. Sem rede.
"""

from __future__ import annotations

import html
import inspect
import json
import math
import re
import shutil
import subprocess

import pytest

from test_chat import CHAT_HTML, DESIGN, EXTENSION, ROOT, _function_body, _tem
from workspace_agent.chat import thread_view
from workspace_agent.domain import RunLine
from workspace_agent.sdk_run import DEADLINES


def _node() -> str:
    node = shutil.which("node")
    if node is None:
        pytest.skip("sem node no PATH")
    return node


def _roda(funcoes: tuple[str, ...], prelude: str, passos: str, cenario: dict | None = None) -> dict:
    """Roda no `node` as funções reais do `chat.html` (`funcoes`), depois de `prelude`, e devolve o que `passos` retornou."""
    codigo = "\n".join(_function_body(CHAT_HTML, nome) for nome in funcoes)
    harness = r"""
const [prelude, codigo, passos, cenarioJson] = process.argv.slice(1);
const cenario = JSON.parse(cenarioJson);
const corpo = prelude + "\n" + codigo + "\nreturn (() => {" + passos + "})();";
process.stdout.write(JSON.stringify(new Function("cenario", corpo)(cenario)));
"""
    done = subprocess.run(
        [_node(), "-e", harness, prelude, codigo, passos, json.dumps(cenario or {})],
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def _blocos(*linhas: RunLine, status: str = "finished") -> list[str]:
    return list(thread_view(list(linhas), status)["blocks"])  # type: ignore[arg-type]


# -- 2.4 (tela): linha `summary` no fio --------------------------------------------------------------------------


def test_thread_view_linha_summary_recolhida_com_tokens() -> None:
    """[chat-do-editor] Resumir: a linha `summary` é um bloco recolhido «Resumo da conversa» com o markdown e «~N tokens»."""
    texto = "O pedido era um **health check** em `/health`.\n\n- a rota\n- o teste"
    blocos = _blocos(RunLine("user", text="oi"), RunLine("assistant", text="ola"), RunLine("summary", text=texto))
    resumo = blocos[2]
    assert resumo.startswith('<section class="resumo" data-resumo><button class="resumo-top" type="button"')
    assert 'aria-expanded="false"' in resumo
    assert "<b>Resumo da conversa</b>" in resumo
    assert f"<small>~{math.ceil(len(texto) / 4)} tokens</small>" in resumo
    assert '<div class="resumo-corpo md">' in resumo
    assert "<strong>health check</strong>" in resumo and "<li>a rota</li>" in resumo
    # É o mesmo tamanho (chars/4) que o Context Usage usa para «~Summarized conversation».
    assert len(blocos) == 3


def test_thread_view_summary_escapa_html_e_vazio_nao_desenha() -> None:
    perigoso = _blocos(RunLine("user", text="oi"), RunLine("summary", text="<script>alert(1)</script> resumo"))
    assert "<script>" not in perigoso[1]
    assert _blocos(RunLine("user", text="oi"), RunLine("summary", text="  ")) == _blocos(RunLine("user", text="oi"))


# -- 2.17: wrapper `data-line` e botão «Editar» ----------------------------------------------------------------------


def test_thread_view_wrapper_data_line_so_na_mensagem_editavel() -> None:
    """[chat-do-editor] Editar: só `user` com estado vazio ganha o wrapper com a posição da linha no fio."""
    linhas = (
        RunLine("user", text="primeira"),
        RunLine("assistant", text="resposta"),
        RunLine("user", text="direcionar", state="steer"),
        RunLine("user", text="depois", state="queued"),
        RunLine("user", text="solta", state="dropped"),
        RunLine("summary", text="resumo"),
        RunLine("user", text="segunda"),
    )
    blocos = _blocos(*linhas)
    wrappers = [
        (m.group(1), m.group(2))
        for b in blocos
        for m in re.finditer(r'<div class="user-linha" data-line="(\d+)" data-original="[^"]*">(.*?)</div>', b)
    ]
    assert [numero for numero, _ in wrappers] == ["0", "6"]
    for _, interior in wrappers:
        assert interior.startswith('<p class="user">') and '</p><button class="user-editar" type="button" data-editar' in interior
    # O índice nunca vai no `<p class="user">`: `fioTemPedido` e o envio otimista casam a string exata.
    assert not any(re.search(r'<p class="user"[^>]*data-line', b) for b in blocos)
    assert '<p class="user">primeira</p>' in blocos[0] and '<p class="user">segunda</p>' in blocos[-1]
    # Steer, fila e `dropped` ficam como antes: sem wrapper e sem botão.
    for bloco in blocos[2:5]:
        assert "user-linha" not in bloco and "Editar" not in bloco
    assert '<p class="user">direcionar</p>' in blocos[2] and "Direcionamento" in blocos[2]
    assert '<p class="user">solta</p>' in blocos[4]


def test_thread_view_data_line_estavel_com_fila_steer_e_erro() -> None:
    """[chat-do-editor] D-1: acrescentar fila, steer, erro e resumo no fim não muda o índice das linhas de antes."""
    base = [RunLine("user", text="alvo"), RunLine("assistant", text="resposta")]
    acrescimos = [
        RunLine("user", text="fila", state="queued"),
        RunLine("user", text="steer", state="steer"),
        RunLine("status", text="falhou", state="error"),
        RunLine("summary", text="resumo"),
    ]
    for quantas in range(len(acrescimos) + 1):
        bloco = _blocos(*base, *acrescimos[:quantas])[0]
        assert 'data-line="0"' in bloco, quantas
    com_fio_antes = _blocos(RunLine("assistant", text="a"), RunLine("user", text="alvo"))
    assert 'data-line="1"' in com_fio_antes[1]


def test_thread_view_data_original_leva_o_texto_cru_da_linha() -> None:
    """O `original` do `edit` sai do atributo `data-original` (texto cru, com quebras e CR), não do texto do balão."""
    texto = 'linha "um" & <dois>\r\ncom\ttab e\n/summarize https://x.dev'
    bloco = _blocos(RunLine("user", text=texto))[0]
    achado = re.search(r'data-original="([^"]*)"', bloco)
    assert achado is not None
    valor = achado.group(1)
    # Aspas e sinais escapados como atributo; o CR vira referência (o parser de HTML trocaria `\r\n` por `\n`).
    assert "&quot;um&quot;" in valor and "&amp;" in valor and "&lt;dois&gt;" in valor and "&#13;" in valor
    assert "\r" not in valor and "\n" in valor
    # Desfeito o escape, é exatamente o texto da linha.
    assert html.unescape(valor) == texto
    # O balão continua com o texto marcado (chip e link), e o wrapper é o único com o atributo.
    assert bloco.count("data-original") == 1 and '<p class="user">' in bloco and "slash-cmd" in bloco


def test_thread_view_status_seed_trimmed_vira_marca_discreta() -> None:
    """A linha `status` `seed_trimmed` («Conversa anterior cortada») aparece no fio como a marca de `queue_dropped`."""
    cortada = _blocos(RunLine("status", text="Conversa anterior cortada", state="seed_trimmed"), RunLine("user", text="oi"))
    assert cortada[0] == '<p class="steer-mark">Conversa anterior cortada</p>'
    sem_texto = _blocos(RunLine("status", text="", state="seed_trimmed"))
    assert sem_texto == ['<p class="steer-mark">Conversa anterior cortada</p>']
    fila = _blocos(RunLine("status", text="Fila descartada", state="queue_dropped"))
    assert fila == ['<p class="steer-mark">Fila descartada</p>']
    # Outras linhas `status` (erro da run) seguem sem desenho.
    assert _blocos(RunLine("status", text="falhou", state="error")) == []


def test_thread_view_editar_sai_igual_com_e_sem_run() -> None:
    """O botão sai igual com a run em curso ou não: a tela o desabilita, e o HTML (e o patch do fio) não muda a cada run."""
    linhas = (RunLine("user", text="oi"), RunLine("assistant", text="ola"))
    assert _blocos(*linhas, status="running")[0] == _blocos(*linhas, status="finished")[0]
    assert "disabled" not in _blocos(*linhas, status="running")[0]


def test_fio_tem_pedido_acha_o_texto_dentro_do_wrapper() -> None:
    """[chat-do-editor] O wrapper não prende o envio otimista: `fioTemPedido` ainda acha `<p class="user">texto</p>`."""
    blocos = _blocos(RunLine("user", text="oi"), RunLine("assistant", text="ola"))
    prelude = "let blocos = []; const marcaPedidoHtml = (texto) => texto;"
    visto = _roda(
        ("fioTemPedido",),
        prelude,
        """
        return {
          blocks: fioTemPedido({ blocks: cenario.blocos }, "oi"),
          patch: fioTemPedido({ patch: { blocks: cenario.blocos } }, "oi"),
          html: fioTemPedido({ threadHtml: cenario.blocos.join("") }, "oi"),
          outro: fioTemPedido({ blocks: cenario.blocos }, "outro"),
        };
        """,
        {"blocos": blocos},
    )
    assert visto == {"blocks": True, "patch": True, "html": True, "outro": False}
    # O envio otimista também casa por substring (`indexOf(blocoUsuario(text))`), que o wrapper preserva.
    assert _tem("String(item).indexOf(blocoUsuario(text)) !== -1", CHAT_HTML)


def test_fio_tem_pedido_ignora_sobra_de_espaco_e_quebra() -> None:
    """[chat-do-editor] O compositor termina com espaço/quebra e o servidor guarda o texto aparado: o eco ainda casa.

    Antes a comparação era pela string exata do HTML; o eco nunca batia e a tela descartava todo documento
    seguinte («Trabalhando» até recarregar a janela).
    """
    texto = "Projeto: @aznews.ai instale o postgres 19.0 & o \"banco\""
    blocos = _blocos(RunLine("user", text=texto), RunLine("assistant", text="ok"))
    prelude = "let blocos = []; const marcaPedidoHtml = (texto) => texto;"
    visto = _roda(
        ("fioTemPedido",),
        prelude,
        """
        const doc = { blocks: cenario.blocos };
        return {
          exato: fioTemPedido(doc, cenario.texto),
          espaco_e_quebra: fioTemPedido(doc, cenario.texto + " \\n"),
          nbsp: fioTemPedido(doc, cenario.texto + "\\u00a0"),
          miolo: fioTemPedido(doc, cenario.texto.replace(" instale ", "\\n instale  ")),
          outro: fioTemPedido(doc, cenario.texto + " e mais"),
          vazio: fioTemPedido(doc, " \\n "),
        };
        """,
        {"blocos": blocos, "texto": texto},
    )
    assert visto == {
        "exato": True,
        "espaco_e_quebra": True,
        "nbsp": True,
        "miolo": True,
        "outro": False,
        "vazio": False,
    }


# -- 2.4 (tela): compositor, menu `/` e «Resumindo…» ---------------------------------------------------------------


_PRELUDE_ENVIO = r"""
let compositor = cenario.compositor, agenteTrabalhando = !!cenario.trabalhando, avisoInfo = "x";
let envioPendente = "", aguardandoEnvio = false;
const posts = [], otimistas = [], pedidos = [];
const textoPedido = () => compositor;
const definePedido = (texto) => { pedidos.push(texto); compositor = texto; };
const post = (mensagem) => posts.push(mensagem);
const mostraEnvioOtimista = (...args) => otimistas.push(args);
const atualizaAcaoComposer = () => {};
const fechaMenus = () => {};
const desenhaAviso = () => {};
"""


def _envia(compositor: str, trabalhando: bool = False) -> dict:
    return _roda(
        ("ehComandoResumo", "enviaPedido"),
        _PRELUDE_ENVIO,
        "enviaPedido(); return { posts, otimistas, pedidos, envioPendente, aguardandoEnvio, avisoInfo, compositor };",
        {"compositor": compositor, "trabalhando": trabalhando},
    )


def test_envia_pedido_posta_summarize_sem_envio_otimista() -> None:
    """[chat-do-editor] Resumir (comando): `/summarize` e `/compact` exatos viram a ação `summarize`, sem mensagem."""
    for texto in ("/summarize", "/compact", "  /compact  "):
        visto = _envia(texto)
        assert visto["posts"] == [{"action": "summarize"}], texto
        assert visto["otimistas"] == [], texto
        assert visto["envioPendente"] == "" and visto["aguardandoEnvio"] is False, texto
        assert visto["pedidos"] == [""] and visto["compositor"] == "", texto
        assert visto["avisoInfo"] == "", texto
    # Run em curso: o pedido segue ao servidor, que recusa («Pare a run antes de resumir.») no aviso.
    assert _envia("/summarize", trabalhando=True)["posts"] == [{"action": "summarize"}]


def test_envia_pedido_nao_confunde_texto_parecido_com_o_comando() -> None:
    for texto in ("/summarize agora", "/Summarize", "resuma /summarize", "/summarizer"):
        visto = _envia(texto)
        assert [p["action"] for p in visto["posts"]] == ["send"], texto
        assert len(visto["otimistas"]) == 1, texto
    # O servidor só reconhece o texto exato (sem argumentos, caixa baixa): a tela segue a mesma regra.
    assert _tem(r"/^\/(summarize|compact)$/", _function_body(CHAT_HTML, "ehComandoResumo"))


def test_menu_slash_item_desabilitado_nao_e_escolhido() -> None:
    """[chat-do-editor] Summarize no Claude: `aria-disabled`, motivo no lugar da descrição, sem realce e sem escolha."""
    corpo = _function_body(CHAT_HTML, "desenhaMenuSlash")
    assert 'setAttribute("aria-disabled", "true")' in corpo
    assert "button.title = motivo" in corpo and "motivo || item.description" in corpo
    assert _tem("if (motivo) return", corpo[corpo.index('"mousedown"') :])
    # O item desabilitado nunca recebe `.on`, nem pelo hover do teclado.
    assert 'getAttribute("aria-disabled") !== "true"' in _function_body(CHAT_HTML, "marcaItemSlash")
    for pagina in (CHAT_HTML, DESIGN):
        assert '.slash-menu .menu-item[aria-disabled="true"]' in pagina
        css = pagina[pagina.index('.slash-menu .menu-item[aria-disabled="true"],') :]
        css = css[: css.index("}")]
        assert _tem("color: var(--muted)", css) and _tem("opacity: 0.75", css) and _tem("cursor: not-allowed", css)


def test_menu_slash_teclado_pula_o_item_desabilitado() -> None:
    itens = [
        {"name": "/a", "kind": "builtin"},
        {"name": "/summarize", "kind": "builtin", "disabled": "Não há resumo neste espaço."},
        {"name": "/b", "kind": "builtin"},
    ]
    visto = _roda(
        ("itemSlashAtual", "moveSlash"),
        "let slashVisivel = cenario.itens, slashIndice = 0; const marcaItemSlash = () => {};",
        """
        const trilha = [];
        moveSlash(1); trilha.push(slashIndice);
        moveSlash(1); trilha.push(slashIndice);
        moveSlash(-1); trilha.push(slashIndice);
        slashIndice = 1;
        const noDesabilitado = itemSlashAtual();
        slashIndice = 2;
        const noHabilitado = itemSlashAtual().name;
        slashVisivel = [cenario.itens[1]];
        slashIndice = 0;
        moveSlash(1);
        return { trilha, noDesabilitado, noHabilitado, soDesabilitado: slashIndice };
        """,
        {"itens": itens},
    )
    assert visto["trilha"] == [2, 0, 2]
    assert visto["noDesabilitado"] is None and visto["noHabilitado"] == "/b"
    assert visto["soDesabilitado"] == 0
    # Enter e Tab só escolhem item habilitado; com tudo desabilitado o Enter envia o texto e o servidor recusa.
    teclas = CHAT_HTML[CHAT_HTML.index('pedido.addEventListener("keydown"') :]
    assert teclas.count("itemSlashAtual()") == 2
    assert "escolheSlash(slashVisivel[slashIndice].name)" not in teclas


def test_resumindo_pelo_document_summarizing() -> None:
    """[chat-do-editor] Resumir: «Resumindo…» entra no fim do fio enquanto `summarizing` e sai quando acaba."""
    for pagina in (CHAT_HTML, DESIGN):
        assert '<p class="working"><i class="spin"></i>Resumindo…</p>' in pagina
    assert "data.summarizing" in _function_body(CHAT_HTML, "desenha")
    visto = _roda(
        ("blocoResumindo", "atualizaResumindo"),
        "let blocos = ['<p>a</p>', '<p>b</p>']; const sujos = []; const marcaFio = (n) => sujos.push(n);",
        """
        atualizaResumindo(true);
        atualizaResumindo(true);
        const ligado = blocos.slice();
        atualizaResumindo(false);
        atualizaResumindo(false);
        return { ligado, desligado: blocos.slice(), sujos };
        """,
    )
    resumindo = '<p class="working"><i class="spin"></i>Resumindo…</p>'
    assert visto["ligado"] == ["<p>a</p>", "<p>b</p>", resumindo]
    assert visto["desligado"] == ["<p>a</p>", "<p>b</p>"]
    assert visto["sujos"] == [2, 2]


_PRELUDE_AVISO = r"""
let runErro = cenario.runErro || null, avisoInfo = cenario.info || "", avisoLimite = cenario.limite || null;
let conexaoFalhas = 0, conexaoDispensada = false, modoAviso = "", copiadoTimer = 0, copiadoId = "";
const FALHAS_AVISO = 5;
const el = () => ({ hidden: false, textContent: "" });
const copiar = el(), primario = el(), titulo = el(), msg = el(), acoes = el();
const aviso = { hidden: true, classList: { toggle(nome, ligado) { this[nome] = ligado; } }, querySelector: () => acoes };
const document = { getElementById: (id) => ({ "aviso-copiar": copiar, "aviso-retry": primario, "aviso-titulo": titulo, "aviso-msg": msg })[id] };
"""


def test_aviso_info_e_o_mesmo_componente_sem_acao() -> None:
    """[chat-do-editor] A recusa de resumir/editar usa o aviso do limite, em modo `info`: só texto e X, sem botão."""
    passos = "desenhaAviso(); return { modo: modoAviso, oculto: aviso.hidden, msg: msg.textContent, titulo: titulo.textContent, primario: primario.hidden, acoes: acoes.hidden };"
    info = _roda(("desenhaAviso",), _PRELUDE_AVISO, passos, {"info": "Pare a run antes de resumir."})
    assert info == {"modo": "info", "oculto": False, "msg": "Pare a run antes de resumir.", "titulo": "", "primario": True, "acoes": True}
    # O limite e o erro da run seguem com a ação; o erro da run vence a recusa.
    limite = _roda(("desenhaAviso",), _PRELUDE_AVISO, passos, {"limite": {"text": "Limite", "link": "Mais uso"}})
    assert limite["modo"] == "limite" and limite["primario"] is False and limite["acoes"] is False
    erro = _roda(
        ("desenhaAviso",), _PRELUDE_AVISO, passos, {"info": "x", "runErro": {"title": "Falha", "message": "boom", "requestId": ""}}
    )
    assert erro["modo"] == "erro" and erro["primario"] is False
    body = _function_body(CHAT_HTML, "desenhaAviso")
    assert body.index("if (runErro)") < body.index("conexaoFalhas >= FALHAS_AVISO") < body.index("else if (avisoInfo)") < body.index("else if (avisoLimite)")
    # O X do aviso dispensa a recusa; ela não vira toast quando a resposta vem da própria ação.
    assert _tem('else if (modoAviso === "info") { avisoInfo = ""; }', CHAT_HTML)
    resto = _function_body(CHAT_HTML, "desenhaResto")
    recusa = resto[resto.index('data.acao === "summarize"') : resto.index("avisoInfo = String(data.error)")]
    assert 'data.acao === "edit"' in recusa


# -- 2.17: «Editar» e a edição no lugar do balão ------------------------------------------------------------------------


def test_editar_html_edicao_no_lugar_enter_envia_esc_cancela() -> None:
    """[chat-do-editor] Editar: campo «Edit message...» no lugar do balão, Enter envia, Shift+Enter quebra, Esc cancela."""
    for pagina in (CHAT_HTML, DESIGN):
        assert "Edit message..." in pagina
        for marca in ("user-linha", "user-editar", "user-edit-campo", "user-edit-dica", "Enter envia · Esc cancela", "Enviando edição…"):
            assert marca in pagina, marca
    teclas = CHAT_HTML[CHAT_HTML.index('fio.addEventListener("keydown"') :]
    teclas = teclas[: teclas.index('fio.addEventListener("click"')]
    assert 'event.key === "Escape"' in teclas and "cancelaEdicao()" in teclas
    assert _tem('event.key === "Enter" && !event.shiftKey && !event.isComposing', teclas) and "enviaEdicao()" in teclas
    # O clique em «Editar» abre a edição da linha do wrapper.
    assert _tem('closest("[data-editar]")', CHAT_HTML) and _tem('abreEdicao(editar.closest(".user-linha"))', CHAT_HTML)
    assert "setSelectionRange(campo.value.length, campo.value.length)" in _function_body(CHAT_HTML, "atualizaEdicao")


_PRELUDE_EDICAO = r"""
let edicao = cenario.edicao ? { ...cenario.edicao } : null;
let agenteTrabalhando = !!cenario.trabalhando, resumindo = !!cenario.resumindo, avisoInfo = "";
let focoDoFio = "a";
const posts = [], chamadas = [];
const post = (mensagem) => posts.push(mensagem);
const desenhaAviso = () => chamadas.push("aviso");
const atualizaAcaoComposer = () => chamadas.push("acao");
const atualizaEdicao = () => chamadas.push("edicao");
const ajustaCampoEdicao = () => {};
"""
_EDICAO = {"agente": "a", "line": 2, "original": " oi ", "texto": "  novo texto  ", "enviando": False}
_FUNCOES_EDICAO = ("motivoSemEditar", "abreEdicao", "cancelaEdicao", "enviaEdicao", "resolveEdicao")


def _edita(passos: str, **cenario: object) -> dict:
    return _roda(_FUNCOES_EDICAO, _PRELUDE_EDICAO, passos, {"edicao": _EDICAO, **cenario})


def test_editar_enter_posta_a_acao_edit_com_linha_original_e_texto() -> None:
    """[chat-do-editor] Editar e reenviar: a ação leva `line`, o texto original e o texto novo; o campo trava no envio."""
    visto = _edita("enviaEdicao(); return { posts, enviando: edicao.enviando, trabalhando: agenteTrabalhando, aviso: avisoInfo };")
    assert visto["posts"] == [{"action": "edit", "line": 2, "original": " oi ", "text": "novo texto"}]
    assert visto["enviando"] is True and visto["trabalhando"] is True and visto["aviso"] == ""
    # Um segundo Enter durante o envio não repete a ação.
    repetido = _edita("enviaEdicao(); enviaEdicao(); return posts.length;")
    assert repetido == 1
    # Texto vazio não envia.
    assert _edita("edicao.texto = '   '; enviaEdicao(); return posts;") == []


_PRELUDE_ABRE = _PRELUDE_EDICAO + r"""
const linha = {
  getAttribute: (nome) => ({ "data-line": "3", "data-original": cenario.cru })[nome] ?? null,
  querySelector: () => ({ textContent: cenario.balao }),
};
"""


def test_editar_abre_com_o_texto_cru_do_data_original() -> None:
    """[chat-do-editor] O `original` do post é o `data-original` (cru), não o `textContent` do balão (sem quebras, com chips)."""
    cru = "a\r\n/summarize  b\n"
    visto = _roda(
        _FUNCOES_EDICAO,
        _PRELUDE_ABRE,
        "abreEdicao(linha); const aberta = { ...edicao }; edicao.texto = ' novo '; enviaEdicao(); return { aberta, posts };",
        {"cru": cru, "balao": "a /summarize b"},
    )
    assert visto["aberta"]["original"] == cru and visto["aberta"]["texto"] == cru and visto["aberta"]["line"] == 3
    assert visto["posts"] == [{"action": "edit", "line": 3, "original": cru, "text": "novo"}]
    # Sem o atributo (HTML de um servidor antigo), cai no texto do balão.
    antigo = _roda(
        _FUNCOES_EDICAO,
        _PRELUDE_ABRE.replace('"data-original": cenario.cru', '"data-original": undefined'),
        "abreEdicao(linha); return edicao.original;",
        {"cru": "x", "balao": "do balão"},
    )
    assert antigo == "do balão"


def test_editar_esc_cancela_sem_enviar() -> None:
    visto = _edita("cancelaEdicao(); return { posts, edicao };")
    assert visto == {"posts": [], "edicao": None}


def test_editar_run_em_curso_ou_resumo_desabilita_e_nao_envia() -> None:
    """[chat-do-editor] Editar recusado: com a run em curso (ou durante o resumo) o botão fica desabilitado e nada sai."""
    em_curso = _edita("return { motivo: motivoSemEditar() };", trabalhando=True)
    assert em_curso["motivo"] == "Pare a run antes de editar"
    resumindo = _edita("return { motivo: motivoSemEditar() };", resumindo=True)
    assert resumindo["motivo"] == "Aguarde o resumo terminar"
    parado = _edita("return { motivo: motivoSemEditar() };")
    assert parado["motivo"] == ""
    for cenario, aviso in (({"trabalhando": True}, "Pare a run antes de editar"), ({"resumindo": True}, "Aguarde o resumo terminar")):
        visto = _edita("enviaEdicao(); return { posts, aviso: avisoInfo, enviando: edicao.enviando };", **cenario)
        assert visto == {"posts": [], "aviso": aviso, "enviando": False}
    # Abrir a edição também é barrado.
    assert _edita("abreEdicao({}); return edicao.line;", trabalhando=True) == 2
    # O botão do fio segue o mesmo motivo (título e `disabled`), em cada redesenho.
    corpo = _function_body(CHAT_HTML, "atualizaEdicao")
    assert "botao.disabled = !!motivo" in corpo and 'botao.title = motivo || "Editar mensagem"' in corpo


def test_editar_resposta_do_servidor_fecha_ou_reabre_o_campo() -> None:
    """[chat-do-editor] Editar recusado: «O fio mudou» e as recusas deixam o campo aberto com o texto; o agente novo fecha."""
    enviando = {**_EDICAO, "enviando": True}
    # Recusa (documento do mesmo agente com `error`): reabre com o texto.
    recusa = _roda(
        _FUNCOES_EDICAO,
        _PRELUDE_EDICAO,
        "resolveEdicao({ focused: 'a', error: 'O fio mudou', acao: 'edit' }); return edicao;",
        {"edicao": enviando},
    )
    assert recusa["enviando"] is False and recusa["texto"] == "  novo texto  "
    # Sucesso: o `edit` troca o agente, e o documento novo vem com outro `focused`.
    sucesso = _roda(
        _FUNCOES_EDICAO, _PRELUDE_EDICAO, "resolveEdicao({ focused: 'novo' }); return edicao;", {"edicao": enviando}
    )
    assert sucesso is None
    # Trocar de aba durante a edição também a descarta; um documento do mesmo agente sem erro não a mexe.
    assert _roda(_FUNCOES_EDICAO, _PRELUDE_EDICAO, "resolveEdicao({ focused: 'b' }); return edicao;", {"edicao": _EDICAO}) is None
    quieto = _roda(_FUNCOES_EDICAO, _PRELUDE_EDICAO, "resolveEdicao({ focused: 'a' }); return edicao;", {"edicao": enviando})
    assert quieto["enviando"] is True


def test_editar_refused_reabre_o_campo_e_mostra_o_aviso() -> None:
    """[chat-do-editor] Editar recusado: `document.refused` (409/422 do servidor) fica no aviso `info` e o campo reabre com o texto."""
    enviando = {**_EDICAO, "enviando": True}
    for recusa in ("O fio mudou.", "Pare a run antes de editar.", "Editar ainda não está disponível neste espaço."):
        visto = _roda(
            _FUNCOES_EDICAO,
            _PRELUDE_EDICAO,
            f"resolveEdicao({{ focused: 'a', refused: {json.dumps(recusa)}, acao: 'edit' }}); return edicao;",
            {"edicao": enviando},
        )
        assert visto["enviando"] is False and visto["texto"] == "  novo texto  ", recusa
    resto = _function_body(CHAT_HTML, "desenhaResto")
    # A recusa de `edit`/`summarize` vai ao aviso do compositor; a de outras ações segue como toast.
    bloco = resto[resto.index("data.refused &&") :]
    assert _tem('data.refused && (data.acao === "edit" || data.acao === "summarize")', bloco)
    assert "avisoInfo = erroAvisado" in bloco[: bloco.index("else if (data.refused)")]
    assert _tem('post({ action: "toast", text: texto, error: true })', bloco[bloco.index("else if (data.refused)") :])


def test_editar_botao_escondido_no_claude_e_visivel_no_cursor() -> None:
    """[chat-do-editor] No espaço Claude a edição não existe: a classe do fio esconde o botão; o HTML das mensagens não muda."""
    for pagina in (CHAT_HTML, DESIGN):
        css = pagina[pagina.index(".thread.sem-editar .user-editar") :]
        assert _tem("display: none", css[: css.index("}")])
    corpo = _function_body(CHAT_HTML, "atualizaEdicao")
    assert 'fio.classList.toggle("sem-editar", provedor === "claude")' in corpo
    # O mesmo critério que esconde o botão do Context Usage.
    assert _tem('getElementById("btn-contexto").hidden = provedor === "claude"', CHAT_HTML)
    for provedor, escondido in (("claude", True), ("", False), ("cursor", False)):
        visto = _roda(
            ("atualizaEdicao",),
            "const classes = {}; const fio = { classList: { toggle: (n, on) => { classes[n] = on; } }, querySelectorAll: () => [], querySelector: () => null };"
            f"let provedor = {json.dumps(provedor)}, edicao = null, agenteTrabalhando = false, resumindo = false;"
                "const motivoSemEditar = () => ''; const atualizaRestaura = () => {};",
                "atualizaEdicao(); return classes;",
        )
        assert visto == {"sem-editar": escondido}, provedor
    # O HTML do servidor é o mesmo nos dois provedores (o patch por sufixo não se invalida).
    assert "provedor" not in inspect.getsource(thread_view)


def test_editar_nao_passa_pelo_compositor_nem_pelo_envio_otimista() -> None:
    """A edição vive no próprio estado: não toca o compositor, o rascunho nem `envioPendente`."""
    for nome in ("abreEdicao", "cancelaEdicao", "enviaEdicao", "resolveEdicao", "atualizaEdicao"):
        corpo = _function_body(CHAT_HTML, nome)
        for proibido in ("definePedido", "textoPedido", "composerDraft", "agendaRascunho", "envioPendente", "aguardandoEnvio", "mostraEnvioOtimista"):
            assert proibido not in corpo, (nome, proibido)
    assert _tem('post({ action: "edit", line: edicao.line, original: edicao.original, text: texto })', CHAT_HTML)


def test_nao_entregue_edit_e_summarize_so_avisam() -> None:
    """[chat-do-editor] `edit` perdido reabre o campo; `summarize` perdido só avisa. Nada vai ao compositor."""
    prelude = _PRELUDE_EDICAO + "let compositor = 'rascunho'; let blocos = [], antesDoEnvio = null, envioPendente = '', aguardandoEnvio = false;"
    funcoes = ("naoEntregue",)
    edit = _roda(
        funcoes,
        prelude,
        "naoEntregue({ action: 'naoEntregue', acao: 'edit' }); return { posts, enviando: edicao.enviando, chamadas, compositor };",
        {"edicao": {**_EDICAO, "enviando": True}},
    )
    assert edit["posts"] == [{"action": "toast", "text": "A edição não foi enviada.", "error": True}]
    assert edit["enviando"] is False and "edicao" in edit["chamadas"] and edit["compositor"] == "rascunho"
    resumo = _roda(
        funcoes, prelude, "naoEntregue({ action: 'naoEntregue', acao: 'summarize' }); return { posts, compositor };"
    )
    assert resumo["posts"] == [{"action": "toast", "text": "O pedido de resumo não foi enviado.", "error": True}]
    assert resumo["compositor"] == "rascunho"


def test_resumo_aberto_sobrevive_ao_redesenho_do_fio() -> None:
    """O clique recolhe e expande a linha `summary`, e o estado aberto volta quando os nós do fio são recriados."""
    assert _tem('event.target.closest(".atividade-top, .resumo-top")', CHAT_HTML)
    corpo = _function_body(CHAT_HTML, "sincronizaFio")
    assert 'fio.querySelectorAll(".resumo-top")' in corpo and "resumos[index]" in corpo and "atualizaEdicao()" in corpo
    for pagina in (CHAT_HTML, DESIGN):
        for marca in (".resumo-top::after", 'content: "⌄"', ".resumo-corpo"):
            assert marca in pagina, marca


# -- 2.17b: prazos da extensão ---------------------------------------------------------------------------------------------


_EXT_PREAMBULO = r"""
const Module = require("module");
const http = require("http");
const seen = { messages: [] };
const noop = () => ({ dispose() {} });
const providers = {};
const vscode = {
  StatusBarAlignment: { Left: 1 }, ViewColumn: { One: 1 }, ConfigurationTarget: { Global: 1 },
  Uri: { file: (v) => ({ fsPath: v }), parse: (v) => v }, Range: class {},
  env: { clipboard: { writeText: async () => {} }, openExternal: () => {} },
  workspace: { getConfiguration: () => ({ inspect: () => undefined, update: () => undefined, get: () => undefined }), workspaceFolders: [], name: "" },
  window: {
    tabGroups: { all: [], onDidChangeTabs: noop, onDidChangeTabGroups: noop },
    registerWebviewViewProvider: (id, provider) => { providers[id] = provider; return noop(); },
    createWebviewPanel: () => ({ webview: { postMessage() {}, onDidReceiveMessage() {} } }),
    createStatusBarItem: () => ({ text: "", show() {}, dispose() {} }),
    showInformationMessage: () => undefined, showErrorMessage: () => undefined, showTextDocument: () => undefined,
  },
  commands: { registerCommand: noop, executeCommand: () => Promise.resolve() },
};
const load = Module._load;
Module._load = function (request) {
  if (request === "vscode") return vscode;
  if (request === "child_process") return { spawn: () => ({ unref() {} }) };
  return load.apply(this, arguments);
};
"""

_PROBE_PRAZOS = (
    _EXT_PREAMBULO
    + r"""
const extension = require(process.argv[1]);
const out = {};
for (const acao of ["send", "retry", "build", "stop", "answer", "edit", "summarize", "model"]) out[acao] = extension.prazoDe(acao);
out.prazos = { ...extension.CONEXAO.prazos };
process.stdout.write(JSON.stringify(out));
"""
)

_PROBE_ACOES = (
    _EXT_PREAMBULO
    + r"""
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
const DOC = { rev: "e.1", focused: "a", tabs: [], blocks: [], working: false, error: "O fio mudou" };
const state = { hang: false };
const server = http.createServer((req, res) => {
  req.on("data", () => {});
  req.on("end", () => {
    if (req.method === "POST" && req.url.includes("editor/chat") && state.hang) return;
    res.setHeader("Content-Type", "application/json");
    if (req.url.includes("wait=1")) setTimeout(() => res.end(JSON.stringify(DOC)), 60);
    else res.end(JSON.stringify(DOC));
  });
});
server.listen(0, "127.0.0.1", async () => {
  process.env.WORKSPACE_AGENT_LISTENER = "http://127.0.0.1:" + server.address().port + "/";
  process.env.WORKSPACE_AGENT_CREDENTIAL = "wsi_probe";
  process.env.WORKSPACE_AGENT_ESPACO = "neoron";
  const extension = require(process.argv[1]);
  Object.assign(extension.CONEXAO.prazos, { send: 250, summarize: 450, stop: 250, answer: 250, padrao: 2500, poll: 800 });
  extension.activate({ subscriptions: [], globalStorageUri: { fsPath: "/tmp/x/User/globalStorage/workspace-agent.workspace-agent" } });
  let receive = null;
  const view = {
    visible: true, onDidDispose() {}, onDidChangeVisibility() {},
    webview: { options: {}, html: "", postMessage(m) { seen.messages.push(m); }, onDidReceiveMessage(fn) { receive = fn; } },
  };
  providers["workspaceAgent.chat"].resolveWebviewView(view);
  await receive({ action: "load" });
  await sleep(150);
  const out = {};
  // Resposta normal: o documento volta marcado com a ação, para a tela mostrar a recusa no aviso.
  for (const acao of ["edit", "summarize", "send"]) {
    seen.messages.length = 0;
    await receive({ action: acao, text: "oi", line: 0, original: "a" });
    out["resposta_" + acao] = seen.messages.filter((m) => m.rev).map((m) => m.acao || null);
  }
  // Processo pendurado: cada ação espera o prazo dela (e não os 2,5 s do padrão) e avisa «não entregue».
  state.hang = true;
  for (const acao of ["edit", "summarize"]) {
    seen.messages.length = 0;
    const antes = Date.now();
    await receive({ action: acao, text: "oi", line: 0, original: "a" });
    out["perdida_" + acao] = { ms: Date.now() - antes, avisos: seen.messages.filter((m) => m.action === "naoEntregue") };
  }
  process.stdout.write(JSON.stringify(out));
  process.exit(0);
});
"""
)


def _ext(probe: str, *args: str) -> dict:
    done = subprocess.run(
        [_node(), "-e", probe, str(ROOT / "editor-extension" / "extension.js"), *args],
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def test_extensao_prazos_do_edit_e_do_summarize_maiores_que_o_backend() -> None:
    """[chat-do-editor] Prazo: `edit` e `summarize` não caem em 15 s e passam do pior caso do backend."""
    prazos = _ext(_PROBE_PRAZOS)
    assert prazos["edit"] == prazos["send"] == 150000
    assert prazos["summarize"] == prazos["prazos"]["summarize"] == 180000
    assert prazos["edit"] != prazos["prazos"]["padrao"] and prazos["summarize"] != prazos["prazos"]["padrao"]
    # `edit` abre um agente novo (launch + open); `summarize` acorda o agente e espera o resumo.
    assert prazos["edit"] > (DEADLINES["launch"] + DEADLINES["open"]) * 1000
    assert prazos["summarize"] > (DEADLINES["launch"] + DEADLINES["summarize"]) * 1000
    # Os dois entram nas ações cuja perda a pessoa vê.
    assert _tem('edit: "send", summarize: "summarize"', EXTENSION)


def test_extensao_edit_e_summarize_marcam_a_resposta_e_avisam_quando_perdidos() -> None:
    saida = _ext(_PROBE_ACOES)
    # Entre os documentos que chegam durante o POST há também os do long-poll (sem a marca): basta que a resposta a tenha.
    assert "edit" in saida["resposta_edit"] and "summarize" not in saida["resposta_edit"]
    assert "summarize" in saida["resposta_summarize"] and "edit" not in saida["resposta_summarize"]
    assert set(saida["resposta_send"]) == {None}
    for acao, prazo in (("edit", 250), ("summarize", 450)):
        perdida = saida["perdida_" + acao]
        assert prazo - 40 <= perdida["ms"] < 2000, perdida
        assert [aviso["acao"] for aviso in perdida["avisos"]] == [acao]
        assert perdida["avisos"][0].get("text") is None
