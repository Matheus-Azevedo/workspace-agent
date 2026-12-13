"""Janela em 127.0.0.1 e escuta da casa para o celular."""

from __future__ import annotations

import base64
import hashlib
import json
import re
import socket
import threading
import time
from collections.abc import Callable
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from html import escape
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from workspace_agent.editor_settings import EditorSettings, machine_skill_roots
from workspace_agent.folders import Folders
from workspace_agent.gallery import (
    EmptyGallery,
    fetch_vsix,
    gallery_view,
    icon_theme_paints,
    icon_theme_source,
)
from workspace_agent.journal import Journal
from workspace_agent.keys import Confirm, PlatformKeys, read_platform_key
from workspace_agent.models import (
    ModelChoice,
    ModelOption,
    choice_from_body,
    choice_from_form,
    default_model_path,
    describe,
    fetch_models,
    forget_choice,
    load_choice,
    models_document,
    save_choice,
)
from workspace_agent.shortcut import default_desktop, install_shortcut, repo_script
from workspace_agent.phone import Phone
from workspace_agent.runs import Outcome, Runs
from workspace_agent.tunnel import Tunnel

HOME_PORT = 8765
ROOT_PAGE = (
    "<!DOCTYPE html><html lang=\"pt\"><head><meta charset=\"utf-8\">"
    "<title>workspace-agent</title></head><body>"
    "<p>A janela é o editor.</p></body></html>"
).encode("utf-8")
_WEBSOCKET_GUID = "258EAFA5-E914-47DA-95CA-C5AB0DC85B11"

Pick = Callable[[], str | None]

_WINDOW_CSS = """
html, body { min-height: 100%; }
body { background: var(--bg); }
.screen { min-height: 100%; height: auto; overflow: visible; border: 0; border-radius: 0; }
.screen.scrim .mask { position: fixed; }
"""


def design_stylesheet() -> bytes:
    source = Path(__file__).resolve().parents[2] / "docs" / "design" / "base.css"
    return source.read_bytes() + _WINDOW_CSS.encode("utf-8")


class _Piece:
    def __init__(self, section: str, mask: str, forms: list[str]) -> None:
        self.section = section
        self.mask = mask
        self.forms = forms


_PAGE_SCRIPT = """
<script>
function bindCopy(buttonId, fieldId) {
  var copy = document.getElementById(buttonId);
  if (!copy) return;
  copy.addEventListener("click", function () {
    var field = document.getElementById(fieldId);
    if (field && navigator.clipboard) navigator.clipboard.writeText(field.value);
  });
}
bindCopy("copiar-segredo", "segredo");
bindCopy("copiar-tunel", "endereco");
var modelo = document.getElementById("modelo");
function showModelParams() {
  if (!modelo) return;
  document.querySelectorAll("[data-model]").forEach(function (block) {
    block.hidden = block.getAttribute("data-model") !== modelo.value;
  });
}
if (modelo) {
  modelo.addEventListener("change", showModelParams);
  showModelParams();
}
var leaving = false;
window.addEventListener("pagehide", function () { leaving = true; });
function hold() {
  if (leaving) return;
  var socket = new WebSocket((location.protocol === "https:" ? "wss://" : "ws://") + location.host + "/pulso");
  socket.addEventListener("close", function () {
    if (!leaving) setTimeout(hold, 500);
  });
}
hold();
document.querySelectorAll("form").forEach(function (form) {
  form.addEventListener("submit", function () {
    var button = form.querySelector("button.primary") || form.querySelector("button.danger");
    if (!button) return;
    button.disabled = true;
    button.classList.add("busy");
  });
});
</script>
"""


def _shell(active: str, pieces: list[_Piece]) -> bytes:
    mask = next((piece.mask for piece in pieces if piece.mask), "")
    forms = "".join(form for piece in pieces for form in piece.forms)
    sections = "".join(piece.section for piece in pieces)
    screen = "screen scrim" if mask else "screen"
    config = ' class="on"' if active == "config" else ""
    logs = ' class="on"' if active == "logs" else ""
    html = (
        "<!DOCTYPE html>"
        '<html lang="pt">'
        "<head><meta charset=\"utf-8\">"
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        "<title>workspace-agent</title>"
        '<link rel="stylesheet" href="/base.css"></head>'
        "<body>"
        f'<div class="{screen}">'
        '<div class="topbar">'
        '<a class="brand" href="/"><span class="logo"></span>workspace-agent</a>'
        '<nav class="tabs">'
        f'<a{config} href="/">Configurações</a>'
        f'<a{logs} href="/logs">Logs</a>'
        "</nav></div>"
        f'<div class="body">{sections}</div>'
        f"{mask}{forms}{_PAGE_SCRIPT}"
        "</div></body></html>"
    )
    return html.encode("utf-8")


def render_page(folders: Folders, confirm: str | None = None) -> _Piece:
    items: list[str] = []
    forms: list[str] = [
        '<form id="escolher" method="post" action="/pastas/escolher" hidden></form>'
    ]
    names: set[str] = set()
    for index, folder in enumerate(folders.list()):
        names.add(folder.name)
        form_id = f"retirar-{index}"
        items.append(
            '<div class="item">'
            "<div>"
            f'<div class="name">{escape(folder.name)}</div>'
            f'<div class="path">{escape(folder.path)}</div>'
            "</div>"
            f'<button class="btn danger" type="submit" form="{form_id}">Retirar</button>'
            "</div>"
        )
        forms.append(
            f'<form id="{form_id}" method="get" action="/retirar" hidden>'
            f'<input type="hidden" name="nome" value="{escape(folder.name, quote=True)}">'
            "</form>"
        )
    empty = '<p class="path">Nenhuma pasta ainda.</p>' if not items else ""
    notice = f'<div class="notice">{escape(folders.notice)}</div>' if folders.notice else ""
    name_class = "input err" if folders.reason in {"duplicate_name", "empty_name"} else "input"
    path_class = "input path err" if folders.reason == "missing_path" else "input path"
    if folders.reason == "duplicate_name":
        name_help = '<div class="help err">Já existe uma pasta com esse nome.</div>'
    else:
        name_help = '<div class="help">Único nesta máquina.</div>'
    mask = ""
    if confirm and confirm in names:
        forms.append('<form id="cancelar-pastas" method="get" action="/" hidden></form>')
        forms.append(
            '<form id="confirmar-retirada" method="post" action="/pastas/retirar" hidden>'
            f'<input type="hidden" name="nome" value="{escape(confirm, quote=True)}">'
            "</form>"
        )
        mask = (
            '<div class="mask"><div class="dialog">'
            f"<h2>Retirar {escape(confirm)}?</h2>"
            "<p>O celular deixa de ver essa pasta. Os arquivos ficam neste computador.</p>"
            '<button class="btn" type="submit" form="cancelar-pastas">Cancelar</button>'
            '<button class="btn danger" type="submit" form="confirmar-retirada">Retirar</button>'
            "</div></div>"
        )
    elif folders.pending:
        suggested = folders.form_name or ""
        mask = (
            '<div class="mask"><form class="dialog" method="post" action="/pastas">'
            "<h2>Cadastrar pasta</h2>"
            '<div class="field"><label for="nome">Nome</label>'
            f'<input id="nome" name="nome" class="{name_class}" '
            f'value="{escape(suggested, quote=True)}">'
            f"{name_help}</div>"
            '<div class="field"><label for="caminho">Caminho</label>'
            f'<input id="caminho" name="caminho" class="{path_class}" '
            f'value="{escape(folders.pending, quote=True)}" readonly>'
            '<div class="help">Escolhido no computador.</div></div>'
            '<button class="btn" type="submit" formaction="/pastas/escolher">'
            "Escolher outra</button>"
            '<button class="btn primary" type="submit">Cadastrar</button>'
            "</form></div>"
        )
    body = (
        '<section class="panel"><h2>Pastas</h2><div class="stack">'
        '<p class="phrase">Escolha um diretório deste computador. '
        "O celular passa a ver o nome na lista.</p>"
        f"{''.join(items)}{empty}"
        '<button class="btn primary" type="submit" form="escolher">Escolher pasta</button>'
        f"{notice}</div></section>"
    )
    return _Piece(body, mask, forms)


_KEY_HELP = {
    "rejected": "Essa chave não serve.",
    "forbidden": "Essa chave não tem permissão para agentes.",
    "offline": "Sem rede para confirmar a chave.",
    "unconfirmed": "Não foi possível confirmar a chave.",
    "empty": "Informe a chave.",
}

_KEY_SCRIPT = """
<script>
document.querySelectorAll("form").forEach(function (form) {
  form.addEventListener("submit", function () {
    var button = form.querySelector("button.primary");
    if (!button) return;
    button.disabled = true;
    button.classList.add("busy", "block");
  });
});
</script>
"""


def render_key_page(
    keys: PlatformKeys,
    models: list[ModelOption] | None = None,
    models_failed: bool = False,
    choice: ModelChoice | None = None,
    model_notice: str | None = None,
) -> _Piece:
    record = keys.gate.record
    help_text = _KEY_HELP.get(keys.reason or "", "")
    help_html = f'<div class="help err">{escape(help_text)}</div>' if help_text else ""
    notice = f'<div class="notice">{escape(keys.notice)}</div>' if keys.notice else ""
    field_class = "input mono err" if keys.reason else "input mono"
    forms = ['<form id="fechar" method="get" action="/chave" hidden></form>']
    mask = ""
    if record is not None and keys.dialog == "apagar":
        forms.append(
            '<form id="confirmar-apagar" method="post" action="/chave/apagar" hidden></form>'
        )
        mask = (
            '<div class="mask"><div class="dialog">'
            "<h2>Apagar a chave?</h2>"
            "<p>Ela sai deste computador. O celular continua com o segredo da seção "
            "Cabo e Wi-Fi, e uma run local só volta quando houver outra chave.</p>"
            '<button class="btn" type="submit" form="fechar">Cancelar</button>'
            '<button class="btn danger" type="submit" form="confirmar-apagar">Apagar</button>'
            "</div></div>"
        )
    elif record is not None and keys.dialog == "trocar":
        mask = (
            '<div class="mask"><form class="dialog" method="post" action="/chave">'
            "<h2>Trocar a chave</h2>"
            "<p>A chave atual continua até a nova ser aceita.</p>"
            '<div class="field"><label for="chave">Da conta</label>'
            f'<input id="chave" name="chave" class="{field_class}" type="password" '
            'autocomplete="off" placeholder="crsr_…">'
            f"{help_html}</div>"
            '<button class="btn" type="submit" form="fechar">Cancelar</button>'
            '<button class="btn primary" type="submit">Validar e gravar</button>'
            "</form></div>"
        )
    if record is None:
        body = (
            '<form class="stack" method="post" action="/chave">'
            '<p class="phrase">Fica neste computador e identifica a sua conta. '
            "O celular usa outro segredo. "
            "Sem ela gravada, uma run local não começa.</p>"
            '<div class="field"><label for="chave">Da conta</label>'
            f'<input id="chave" name="chave" class="{field_class}" type="password" '
            'autocomplete="off" placeholder="crsr_…">'
            f"{help_html}</div>"
            '<button class="btn primary" type="submit">Validar e gravar</button>'
            "</form>"
        )
    else:
        email = (
            f'<div class="path">{escape(record.email)}</div>' if record.email else ""
        )
        row = ""
        if keys.dialog is None:
            forms.append(
                '<form id="trocar" method="get" action="/chave" hidden>'
                '<input type="hidden" name="acao" value="trocar"></form>'
            )
            forms.append(
                '<form id="apagar" method="get" action="/chave" hidden>'
                '<input type="hidden" name="acao" value="apagar"></form>'
            )
            row = (
                '<div class="row">'
                '<button class="btn" type="submit" form="trocar">Trocar</button>'
                '<button class="btn danger" type="submit" form="apagar">Apagar</button>'
                "</div>"
            )
        body = (
            '<div class="stack">'
            '<p class="phrase">Gravada neste computador.</p>'
            '<div class="item"><div>'
            f'<div class="name">{escape(record.name)}</div>'
            f"{email}</div></div>"
            f"{row}</div>"
        )
    return _Piece(
        f'<section class="panel"><h2>Chave</h2>{body}{notice}</section>',
        mask,
        forms,
    )


_PHONE_SCRIPT = """
<script>
var copy = document.getElementById("copiar");
if (copy) {
  copy.addEventListener("click", function () {
    var field = document.getElementById("segredo");
    if (field && navigator.clipboard) navigator.clipboard.writeText(field.value);
  });
}
document.querySelectorAll("form").forEach(function (form) {
  form.addEventListener("submit", function () {
    var button = form.querySelector("button.danger");
    if (!button) return;
    button.disabled = true;
    button.classList.add("busy");
  });
});
</script>
"""


def lan_ipv4() -> str | None:
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.connect(("192.0.2.1", 9))
        host = sock.getsockname()[0]
    except OSError:
        return None
    finally:
        sock.close()
    if host.startswith("127."):
        return None
    return host


def render_phone_page(phone: Phone, address: str | None) -> _Piece:
    phone.ensure()
    secret = phone.secret or ""
    if address:
        address_field = (
            f'<input id="endereco-casa" class="input mono" value="{escape(address, quote=True)}" readonly>'
        )
    else:
        address_field = (
            '<input id="endereco-casa" class="input mono" value="" readonly>'
            '<div class="help err">O endereço da casa não está disponível.</div>'
        )
    forms = [
        '<form id="gerar" method="get" action="/celular" hidden>'
        '<input type="hidden" name="acao" value="gerar"></form>'
    ]
    mask = ""
    if phone.dialog:
        forms.append('<form id="cancelar-celular" method="get" action="/celular" hidden></form>')
        mask = (
            '<div class="mask"><form class="dialog" method="post" action="/celular/gerar">'
            "<h2>Gerar outro segredo?</h2>"
            "<p>O celular para de falar com esta máquina até receber o novo. "
            "As pastas e a chave continuam.</p>"
            '<button class="btn" type="submit" form="cancelar-celular">Cancelar</button>'
            '<button class="btn danger" type="submit">Gerar outro</button>'
            "</form></div>"
        )
    row = ""
    if not phone.dialog:
        row = (
            '<div class="row">'
            '<button id="copiar-segredo" class="btn" type="button">Copiar segredo</button>'
            '<button class="btn danger" type="submit" form="gerar">Gerar outro</button>'
            "</div>"
        )
    section = (
        '<section class="panel"><h2>Cabo e Wi-Fi</h2><div class="stack">'
        '<p class="phrase">Em casa, informe este endereço no app. '
        "Fora de casa, ligue o túnel e use o endereço de lá. "
        "Ele não é a chave da plataforma.</p>"
        '<div class="field"><label for="endereco-casa">Endereço em casa</label>'
        f"{address_field}</div>"
        '<div class="field"><label for="segredo">Segredo</label>'
        f'<input id="segredo" class="input mono fg" value="{escape(secret, quote=True)}" readonly>'
        "</div>"
        f"{row}</div></section>"
    )
    return _Piece(section, mask, forms)


_TUNNEL_SCRIPT = """
<script>
var copy = document.getElementById("copiar");
if (copy) {
  copy.addEventListener("click", function () {
    var field = document.getElementById("endereco");
    if (field && navigator.clipboard) navigator.clipboard.writeText(field.value);
  });
}
document.querySelectorAll("form").forEach(function (form) {
  form.addEventListener("submit", function () {
    var button = form.querySelector("button.primary") || form.querySelector("button.danger");
    if (!button) return;
    button.disabled = true;
    button.classList.add("busy");
  });
});
</script>
"""


def _verify_form() -> str:
    return (
        '<form method="get" action="/tunel">'
        '<input type="hidden" name="acao" value="verificar">'
        '<button class="btn" type="submit">Verificar cloudflared</button>'
        "</form>"
    )


def _tunnel_actions() -> str:
    return (
        '<div class="row">'
        '<form method="post" action="/tunel/ligar">'
        '<button class="btn primary" type="submit">Ligar túnel</button>'
        "</form>"
        f"{_verify_form()}"
        "</div>"
    )


def render_tunnel_page(tunnel: Tunnel) -> _Piece:
    state = tunnel.view()
    forms: list[str] = []
    notice = ""
    if state.dialog and state.address:
        forms.append('<form id="cancelar-tunel" method="get" action="/tunel" hidden></form>')
        mask = (
            '<div class="mask"><form class="dialog" method="post" action="/tunel/desligar">'
            "<h2>Desligar o túnel?</h2>"
            "<p>O celular fora de casa para de falar com esta máquina. As pastas, a chave e o "
            "segredo continuam.</p>"
            '<button class="btn" type="submit" form="cancelar-tunel">Cancelar</button>'
            '<button class="btn danger" type="submit">Desligar</button>'
            "</form></div>"
        )
        body = (
            '<div class="stack">'
            '<div class="field"><label for="endereco">Endereço fora de casa</label>'
            f'<input id="endereco" class="input mono fg" value="{escape(state.address, quote=True)}" '
            "readonly></div></div>"
        )
    elif state.address:
        forms.append(
            '<form id="desligar" method="get" action="/tunel" hidden>'
            '<input type="hidden" name="acao" value="desligar">'
            "</form>"
        )
        mask = ""
        body = (
            '<div class="stack">'
            '<p class="phrase">No app, use este endereço quando estiver fora de casa. '
            "O segredo é o mesmo da seção Cabo e Wi-Fi. O computador precisa continuar ligado.</p>"
            '<div class="field"><label for="endereco">Endereço fora de casa</label>'
            f'<input id="endereco" class="input mono fg" value="{escape(state.address, quote=True)}" '
            "readonly></div>"
            '<div class="row">'
            '<button id="copiar-tunel" class="btn" type="button">Copiar endereço</button>'
            '<button class="btn danger" type="submit" form="desligar">Desligar</button>'
            "</div></div>"
        )
    elif state.down:
        mask = ""
        notice = '<div class="notice">O endereço de fora deixou de valer.</div>'
        body = (
            '<div class="stack">'
            '<p class="phrase">O caminho de fora caiu. Em casa, o endereço da seção Cabo e Wi-Fi segue. '
            "Na rua, o celular volta a alcançar esta máquina quando o túnel ligar de novo.</p>"
            f"{_tunnel_actions()}"
            "</div>"
        )
    else:
        mask = ""
        body = (
            '<div class="stack">'
            '<p class="phrase">Ligar abre um caminho a partir deste computador. '
            "O celular na rua passa a falar com esta máquina. A chave da plataforma continua aqui. "
            "Em casa, o endereço da seção Cabo e Wi-Fi continua.</p>"
            f"{_tunnel_actions()}"
            "</div>"
        )
    if state.confirm_install and not mask:
        forms.append('<form id="cancelar-tunel" method="get" action="/tunel" hidden></form>')
        mask = (
            '<div class="mask"><form class="dialog" method="post" action="/tunel/instalar">'
            "<h2>Instalar o cloudflared?</h2>"
            "<p>Ele não está neste computador. Instalar baixa o programa oficial. "
            "Não cria conta.</p>"
            '<button class="btn" type="submit" form="cancelar-tunel">Cancelar</button>'
            '<button class="btn primary" type="submit">Instalar</button>'
            "</form></div>"
        )
    if state.installed:
        notice += '<div class="notice ok">O cloudflared está instalado.</div>'
    elif state.install_failed:
        notice += '<div class="notice">Não foi possível instalar o cloudflared.</div>'
    if notice and body.endswith("</div>"):
        body = body[: -len("</div>")] + notice + "</div>"
    section = f'<section class="panel" id="secao-tunel"><h2>Túnel</h2>{body}</section>'
    return _Piece(section, mask, forms)


def render_shortcut(notice: str | None, failed: bool) -> _Piece:
    shown = ""
    if notice:
        kind = "notice" if failed else "notice ok"
        shown = f'<div class="{kind}">{escape(notice)}</div>'
    section = (
        '<section class="panel" id="secao-atalho"><h2>Área de trabalho</h2>'
        '<div class="stack">'
        "<p class=\"phrase\">Grava um lançador que abre esta cópia. "
        "Uma alteração no código vale no próximo clique.</p>"
        '<form method="post" action="/atalho">'
        '<button class="btn primary" type="submit">Criar atalho</button>'
        "</form>"
        f"{shown}</div></section>"
    )
    return _Piece(section, "", [])


def render_settings(
    folders: Folders,
    keys: PlatformKeys,
    phone: Phone,
    address: str | None,
    tunnel: Tunnel,
    confirm: str | None = None,
    shortcut_notice: str | None = None,
    shortcut_failed: bool = False,
    models: list[ModelOption] | None = None,
    models_failed: bool = False,
    choice: ModelChoice | None = None,
    model_notice: str | None = None,
) -> bytes:
    return _shell(
        "config",
        [
            render_key_page(keys, models, models_failed, choice, model_notice),
            render_phone_page(phone, address),
            render_tunnel_page(tunnel),
            render_shortcut(shortcut_notice, shortcut_failed),
            render_page(folders, confirm),
        ],
    )


_LOGS_SCRIPT = """
<script>
(function () {
  var stack = document.getElementById("registros");
  if (!stack) return;
  var seq = Number(stack.getAttribute("data-seq") || "0");
  function line(item) {
    var row = document.createElement("div");
    row.className = item.error ? "logline err" : "logline";
    var meta = document.createElement("div");
    meta.className = "logmeta";
    meta.textContent = item.when + " · " + item.part;
    var text = document.createElement("div");
    text.textContent = item.text;
    row.appendChild(meta);
    row.appendChild(text);
    return row;
  }
  function apply(items) {
    if (!items.length) return;
    var quiet = document.getElementById("so-subida");
    if (quiet) quiet.remove();
    var empty = document.getElementById("sem-registro");
    if (empty) empty.remove();
    items.slice().reverse().forEach(function (item) {
      stack.insertBefore(line(item), stack.firstChild);
      if (item.seq > seq) seq = item.seq;
    });
    stack.setAttribute("data-seq", String(seq));
  }
  function follow() {
    fetch("/logs/novos?depois=" + seq)
      .then(function (response) { return response.json(); })
      .then(apply)
      .catch(function () { return new Promise(function (done) { setTimeout(done, 1000); }); })
      .then(follow);
  }
  follow();
})();
</script>
"""


def render_logs(journal: Journal) -> bytes:
    notes = journal.entries()
    seq = notes[0].seq if notes else 0
    if not notes:
        rows = '<p id="sem-registro" class="path">Nenhum registro ainda.</p>'
    else:
        rows = "".join(
            '<div class="logline{err}">'
            '<div class="logmeta">{when} · {part}</div>'
            "<div>{text}</div></div>".format(
                err=" err" if note.error else "",
                when=escape(note.when),
                part=escape(note.part),
                text=escape(note.text),
            )
            for note in notes
        )
        if len(notes) == 1 and notes[0].part == "Processo":
            rows += '<p id="so-subida" class="path">Nada além da subida.</p>'
    section = (
        '<section class="panel"><h2>Registros</h2>'
        f'<div id="registros" class="stack" data-seq="{seq}">{rows}</div></section>'
        f"{_LOGS_SCRIPT}"
    )
    return _shell("logs", [_Piece(section, "", [])])


def logs_after(journal: Journal, seq: int) -> bytes:
    notes = journal.after(seq, 20)
    payload = [
        {
            "seq": note.seq,
            "when": note.when,
            "part": note.part,
            "text": note.text,
            "error": note.error,
        }
        for note in notes
    ]
    return json.dumps(payload).encode("utf-8")

_RUN = re.compile(r"^/runs/([^/]+)/([^/]+)$")
_RUN_CANCEL = re.compile(r"^/runs/([^/]+)/([^/]+)/cancel$")
_AGENT = re.compile(r"^/runs/([^/]+)$")

_FOLDER_WHY = {
    "duplicate_name": "já existe uma pasta com esse nome",
    "empty_name": "o nome está vazio",
    "missing_path": "esse caminho não existe neste computador",
    "relative_path": "o caminho precisa ser absoluto",
    "missing_name": "essa pasta não está na lista",
}


def _folder_why(error: str) -> str:
    return _FOLDER_WHY.get(error, "a lista não mudou")


_TUNNEL_URL = re.compile(r"https://[^\s\"']*trycloudflare\.com[^\s\"']*")


def _hide(text: str, hidden: list[str]) -> str:
    cleaned = _TUNNEL_URL.sub("[endereço de fora]", text)
    for secret in hidden:
        if len(secret) >= 8:
            cleaned = cleaned.replace(secret, "")
    return cleaned.strip()


def _follow_note(raw: str, hidden: list[str]) -> tuple[str, bool] | None:
    try:
        item = json.loads(raw)
    except json.JSONDecodeError:
        return None
    if not isinstance(item, dict):
        return None
    kind = item.get("kind")
    if kind == "assistant":
        answer = item.get("text")
        if not isinstance(answer, str) or not answer.strip():
            return None
        shown = _hide(answer, hidden)
        if not shown:
            return None
        return f"Resposta da run:\n{shown}", False
    if kind == "tool":
        name = item.get("name") if isinstance(item.get("name"), str) else ""
        state = item.get("state") if isinstance(item.get("state"), str) else ""
        return (
            f"Retorno da ferramenta {name or 'sem nome'}: {state or 'sem estado'}.",
            False,
        )
    if kind == "status":
        state = item.get("state") if isinstance(item.get("state"), str) else ""
        failed = state in {"error", "failed", "cancelled"}
        return f"Retorno da run: {state or 'sem estado'}.", failed
    return None


def _json_fields(raw: bytes) -> tuple[str, str]:
    try:
        payload = json.loads(raw.decode("utf-8"))
    except (UnicodeError, json.JSONDecodeError):
        return "", ""
    if not isinstance(payload, dict):
        return "", ""
    folder = payload.get("folder", "")
    prompt = payload.get("prompt", "")
    return (folder if isinstance(folder, str) else "", prompt if isinstance(prompt, str) else "")


class HomeListener:
    def __init__(
        self,
        phone: Phone,
        bind: tuple[str, int],
        runs: Runs | None = None,
        journal: Journal | None = None,
        list_models: object | None = None,
        model_path: Path | None = None,
        read_key: Callable[[], str | None] | None = None,
    ) -> None:
        self.phone = phone
        self.runs = runs
        self.journal = journal
        self.list_models = list_models
        self.model_path = model_path
        self.read_key = read_key if read_key is not None else (lambda: None)
        self.log: list[str] = []
        self._logged_lines: dict[str, int] = {}
        self._logged_body: dict[str, str] = {}
        self._hidden: list[str] = []
        self._lock = threading.Lock()
        self._httpd = ThreadingHTTPServer(bind, self._handler())
        self._thread: threading.Thread | None = None

    def route(self, method: str, path: str, raw: bytes, query: str = "") -> tuple[int, str, str] | None:
        with self._lock:
            if method == "GET" and path == "/modelos":
                outcome = self._read_models()
                self._note_models(outcome)
                return outcome.status, outcome.body, outcome.content_type
            if method == "POST" and path == "/modelos":
                outcome = self._save_models(raw)
                self._note_models(outcome)
                return outcome.status, outcome.body, outcome.content_type
        runs = self.runs
        if runs is None:
            return None
        with self._lock:
            folder = ""
            prompt = ""
            if method == "GET" and path == "/pastas":
                outcome = runs.list_folders()
            elif method == "GET" and path == "/conversas":
                outcome = runs.list_conversations()
            elif method == "GET" and path == "/comandos":
                folder = parse_qs(query).get("pasta", [""])[0]
                outcome = runs.list_commands(folder)
            elif method == "POST" and path == "/runs":
                folder, prompt = _json_fields(raw)
                outcome = runs.create(folder, prompt)
            elif method == "GET" and (match := _RUN.fullmatch(path)):
                outcome = runs.follow(match.group(1), match.group(2))
            elif method == "POST" and (match := _RUN_CANCEL.fullmatch(path)):
                outcome = runs.cancel(match.group(1), match.group(2))
            elif method == "POST" and (match := _AGENT.fullmatch(path)):
                _folder, prompt = _json_fields(raw)
                outcome = runs.send(match.group(1), prompt)
            else:
                return None
            if prompt.strip():
                self._hidden.append(prompt.strip())
            self._note_run(method, path, outcome.status, outcome.body, folder)
        return outcome.status, outcome.body, outcome.content_type

    def _read_models(self) -> Outcome:
        secret = self.read_key()
        path = self.model_path
        choice = load_choice(path) if path is not None else ModelChoice(None, ())
        if secret is None or self.list_models is None:
            return Outcome(409, "Sem chave gravada, uma run local não começa.", "text/plain; charset=utf-8")
        try:
            listed = self.list_models(secret)  # type: ignore[operator]
        except Exception:
            listed = None
        failed = listed is None
        document = models_document(listed or [], choice, failed)
        return Outcome(200, json.dumps(document, ensure_ascii=False), "application/json; charset=utf-8")

    def _save_models(self, raw: bytes) -> Outcome:
        secret = self.read_key()
        path = self.model_path
        if secret is None or self.list_models is None or path is None:
            return Outcome(409, "Sem chave gravada, uma run local não começa.", "text/plain; charset=utf-8")
        try:
            data = json.loads(raw.decode("utf-8"))
        except (UnicodeError, json.JSONDecodeError):
            data = None
        try:
            listed = self.list_models(secret)  # type: ignore[operator]
        except Exception:
            listed = None
        if listed is None:
            return Outcome(502, "A lista de modelos não veio.", "text/plain; charset=utf-8")
        picked = choice_from_body(data, listed)
        if picked is None:
            return Outcome(400, "Esse modelo não está na lista.", "text/plain; charset=utf-8")
        save_choice(path, picked)
        self._model_note = f"Modelo definido: {describe(picked, listed)}."
        return Outcome(200, json.dumps({"id": picked.model_id or "auto"}, ensure_ascii=False), "application/json; charset=utf-8")

    def _note_models(self, outcome: Outcome) -> None:
        journal = self.journal
        if journal is None:
            return
        secret = self.read_key() or ""
        if secret and secret in outcome.body:
            return
        note = getattr(self, "_model_note", None)
        self._model_note = None
        if outcome.status == 200 and note:
            journal.record(note, part="Chave")
        elif outcome.status >= 400 and outcome.status != 409:
            journal.record(f"Modelo recusado. Retorno {outcome.status}: {outcome.body}", error=True, part="Chave")

    def _note_run(self, method: str, path: str, status: int, text: str, folder: str = "") -> None:
        journal = self.journal
        if journal is None or status == 401:
            return
        secret = self.phone.secret or ""
        hidden = [*self._hidden, secret] if secret else list(self._hidden)
        if method == "GET" and _RUN.fullmatch(path) and status == 200:
            lines = text.splitlines()
            start = self._logged_lines.get(path, 0)
            for raw in lines[start:]:
                noted = _follow_note(raw, hidden)
                if noted is None:
                    continue
                message, failed = noted
                journal.record(message, error=failed, part="Run")
            self._logged_lines[path] = len(lines)
            return
        shown = _hide(text, hidden)
        where = f" na pasta {folder.strip()}" if folder.strip() else ""
        if status >= 400:
            if shown and "\n" not in shown:
                journal.record(
                    f"Run{where} recusada. Retorno {status}: {shown}",
                    error=True,
                    part="Run",
                )
            return
        if method == "POST" and path == "/runs" and status == 201:
            journal.record(
                f"Run aberta{where}. O prompt não entra neste log. Retorno {status}: {shown}",
                part="Run",
            )
        elif method == "POST" and _AGENT.fullmatch(path) and status == 201:
            journal.record(
                f"Run continuada no mesmo agente. O prompt não entra neste log. Retorno {status}: {shown}",
                part="Run",
            )
        elif method == "POST" and _RUN_CANCEL.fullmatch(path) and status == 200:
            journal.record(f"Run cancelada. Retorno {status}: {shown}", part="Run")
        elif method == "GET" and path == "/pastas" and status == 200:
            if self._logged_body.get(path) == shown:
                return
            self._logged_body[path] = shown
            journal.record(f"Lista de pastas. Retorno {status}: {shown}", part="Pastas")

    def _handler(self) -> type[BaseHTTPRequestHandler]:
        home = self

        class _Handler(BaseHTTPRequestHandler):
            def do_GET(self) -> None:
                self._reply()

            def do_POST(self) -> None:
                self._reply()

            def _reply(self) -> None:
                parsed = urlparse(self.path)
                header = self.headers.get("Authorization", "")
                presented = header[7:] if header.startswith("Bearer ") else ""
                accepted = presented != "" and home.phone.accepts(presented)
                if not accepted:
                    self._finish(parsed.path, 401, "Pedido recusado.".encode("utf-8"))
                    return
                routed = home.route(self.command, parsed.path, self._body(), parsed.query)
                if routed is None:
                    self._finish(parsed.path, 204, b"")
                    return
                status, text, content_type = routed
                self._finish(parsed.path, status, text.encode("utf-8"), content_type)

            def _body(self) -> bytes:
                length = int(self.headers.get("Content-Length", "0") or "0")
                if length <= 0:
                    return b""
                return self.rfile.read(length)

            def _finish(
                self,
                path: str,
                status: int,
                body: bytes,
                content_type: str = "text/plain; charset=utf-8",
            ) -> None:
                with home._lock:
                    home.log.append(f"{self.command} {path} {status}")
                    if status == 401 and home.journal is not None:
                        home.journal.record(
                            "Pedido recusado. O valor apresentado não é o segredo atual e não entra neste log.",
                            error=True,
                            part="Casa",
                        )
                self.send_response(status)
                self.send_header("Content-Type", content_type)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                if body:
                    self.wfile.write(body)

            def log_message(self, format: str, *args: object) -> None:
                return

        return _Handler

    @property
    def host(self) -> str:
        return str(self._httpd.server_address[0])

    @property
    def port(self) -> int:
        return int(self._httpd.server_address[1])

    def serve(self) -> None:
        self._thread = threading.Thread(
            target=self._httpd.serve_forever,
            name="workspace-agent-home",
            daemon=True,
        )
        self._thread.start()

    def close(self) -> None:
        self._httpd.shutdown()
        self._httpd.server_close()
        if self._thread is not None:
            self._thread.join(timeout=5)
            self._thread = None


class Listener:
    def __init__(
        self,
        folders: Folders,
        pick: Pick,
        keys: PlatformKeys,
        confirm: Confirm,
        phone: Phone,
        address: str | None,
        tunnel: Tunnel,
        home_port: int | None,
        journal: Journal | None = None,
        desktop: Path | None = None,
        shortcut_script: Path | None = None,
        list_models: object | None = None,
        model_path: Path | None = None,
    ) -> None:
        self.folders = folders
        self.pick = pick
        self.keys = keys
        self.confirm = confirm
        self.phone = phone
        self.address = address
        self.tunnel = tunnel
        self.home_port = home_port
        self.journal = journal if journal is not None else Journal()
        self.desktop = desktop
        self.shortcut_script = shortcut_script
        self.shortcut_notice: str | None = None
        self.shortcut_failed = False
        self.list_models = list_models if list_models is not None else fetch_models
        self.model_path = model_path if model_path is not None else default_model_path(keys.path)
        self._models: list[ModelOption] | None = None
        self._models_failed = False
        self._models_loading = False
        self.model_notice: str | None = None
        self.editor_settings = EditorSettings(
            self.keys.path.parent,
            skill_roots=machine_skill_roots(),
        )
        self.extensions_dir = self.editor_settings.extensions_dir
        self.gallery_client = EmptyGallery()
        self.gallery_home = Path.home()
        self.last_pulse: float | None = None
        self._holds = 0
        self._holds_lock = threading.Lock()
        self._lock = threading.Lock()
        self._httpd = ThreadingHTTPServer(("127.0.0.1", 0), self._handler())
        self._thread: threading.Thread | None = None
        self.on_close: Callable[[], None] | None = None
        self.chat_runs = None
        self._wire_network()

    def _wire_network(self) -> None:
        """A rede real das Configurações. Fora daqui, a classe não valida nem sai para a rede."""
        from workspace_agent import mcp_servers, plugins, repos, usage

        settings = self.editor_settings
        settings.usage = usage.PeriodCache(settings.key_of)
        settings.whoami = lambda host, token: repos.whoami(host, token)
        settings.list_repos = lambda host, token: repos.list_repos(host, token)
        settings.probe = lambda item: mcp_servers.probe(item)
        settings.probe_http = lambda url, headers: mcp_servers.probe_http(url, headers)
        settings.logins = mcp_servers.Logins()
        settings.open_url = mcp_servers.open_in_profile
        settings.redirect = self.url + "mcp/retorno"
        settings.fetch_index = plugins.fetch_index
        settings.note = lambda text, part, error: self.journal.record(text, error=error, part=part)

    def chat_document(self) -> dict[str, object]:
        runs = self.chat_runs
        if runs is None:
            return {"tabs": [], "history": [], "threadHtml": "", "empty": True}
        self._kick_models()
        document = runs.editor_document()
        document["modelsPending"] = self._models is None
        return document

    def chat_act(self, action: dict[str, object]) -> dict[str, object]:
        runs = self.chat_runs
        if runs is None:
            return self.chat_document()
        return runs.editor_act(action)

    def gallery_document(self) -> dict[str, object]:
        return gallery_view(self.extensions_dir, self.gallery_client, {"action": "load"}, self.gallery_home)

    def gallery_act(self, action: dict[str, object]) -> dict[str, object]:
        return gallery_view(self.extensions_dir, self.gallery_client, action, self.gallery_home)

    def logs_document(self) -> dict[str, object]:
        hidden: list[str] = []
        secret = self.phone.secret or ""
        if secret:
            hidden.append(secret)
        key = read_platform_key(self.keys.path) or ""
        if key:
            hidden.append(key)
        address = self.tunnel.view().address
        if address:
            hidden.append(address)
        entries = []
        for note in self.journal.entries():
            text = _hide(note.text, hidden)
            if not text:
                continue
            entries.append(
                {
                    "when": note.when,
                    "part": note.part,
                    "text": text,
                    "error": note.error,
                }
            )
        return {"title": "Logs", "entries": entries}

    def settings_document(self) -> dict[str, object]:
        return self.editor_settings.document(
            self.folders,
            self.phone,
            self.address,
            self.tunnel,
        )

    def apply_settings(self, action: dict[str, object]) -> dict[str, object]:
        self.editor_settings.apply(
            action,
            folders=self.folders,
            phone=self.phone,
            tunnel=self.tunnel,
            pick=self.pick,
            desktop=self.desktop if self.desktop is not None else default_desktop(),
            script=self.shortcut_script if self.shortcut_script is not None else repo_script(),
            home_port=self.home_port,
        )
        self._refresh_gate()
        document = self.settings_document()
        package = self._icon_package(action)
        if package:
            document["installVsix"] = package
        return document

    def _icon_package(self, action: dict[str, object]) -> str:
        """O tema de ícone que vem de pacote desce do Open VSX para a janela instalar."""
        if action.get("action") != "fileIcon":
            return ""
        name = str(action.get("name") or "")
        source = icon_theme_source(name)
        if source is None or icon_theme_paints(name, self.extensions_dir):
            return ""
        blob = fetch_vsix(source[0], source[1], self.gallery_client)
        if isinstance(blob, str) or not blob:
            self.journal.record(f"O tema {name} não desceu do Open VSX.", part="Temas", error=True)
            return ""
        folder = self.editor_settings.root / "editor" / "vsix"
        folder.mkdir(parents=True, exist_ok=True)
        package = folder / f"{source[0]}.{source[1]}.vsix"
        package.write_bytes(blob)
        return str(package)

    def _refresh_gate(self) -> None:
        from workspace_agent.keys import load_gate

        record = load_gate(self.keys.path).record
        if record is None:
            self.keys.gate.forget()
            return
        self.keys.gate.remember(record.name, record.email)

    def _view(self, confirm: str | None = None) -> bytes:
        return render_settings(
            self.folders,
            self.keys,
            self.phone,
            self.address,
            self.tunnel,
            confirm,
            self.shortcut_notice,
            self.shortcut_failed,
            self._models,
            self._models_failed,
            load_choice(self.model_path),
            self.model_notice,
        )

    def _kick_models(self) -> None:
        if self._models is not None or self._models_loading:
            return
        self._models_loading = True

        def work() -> None:
            try:
                self._load_models()
            finally:
                self._models_loading = False

        threading.Thread(target=work, daemon=True).start()

    def _ensure_models(self) -> None:
        if self._models is not None:
            return
        self._load_models()

    def _load_models(self) -> None:
        secret = read_platform_key(self.keys.path)
        if secret is None:
            self._models = []
            self._models_failed = True
            self.model_notice = "A lista de modelos não veio. A run local continua em Auto."
            return
        try:
            listed = self.list_models(secret)  # type: ignore[operator]
        except Exception:
            listed = None
        if listed is None:
            self._models = []
            self._models_failed = True
            self.model_notice = "A lista de modelos não veio. A run local continua em Auto."
            return
        self._models = listed
        self._models_failed = False

    def _remember(self, text: str, error: bool = False, part: str = "Processo") -> None:
        self.journal.record(text, error=error, part=part)

    def _handler(self) -> type[BaseHTTPRequestHandler]:
        listener = self

        class _Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def do_GET(self) -> None:
                parsed = urlparse(self.path)
                if parsed.path == "/editor/chat":
                    query = parse_qs(parsed.query)
                    wait = query.get("wait", [""])[0] in {"1", "true", "yes"}

                    def _chat_snap() -> tuple[dict[str, object], str]:
                        with listener._lock:
                            doc = listener.chat_document()
                        mark = (
                            f"{doc.get('working')}|{doc.get('modelsPending')}|"
                            f"{len(str(doc.get('threadHtml') or ''))}|{doc.get('focused')}|"
                            f"{doc.get('asking')}|{doc.get('error')}|{doc.get('refused')}"
                        )
                        return doc, mark

                    document, baseline = _chat_snap()
                    if wait and document.get("working"):
                        deadline = time.monotonic() + 1.5
                        while time.monotonic() < deadline:
                            time.sleep(0.016)
                            document, mark = _chat_snap()
                            if mark != baseline or not document.get("working"):
                                break
                    body = json.dumps(document, ensure_ascii=False).encode("utf-8")
                    self._send(body, "application/json; charset=utf-8")
                    return
                if parsed.path == "/editor/extensoes":
                    with listener._lock:
                        body = json.dumps(listener.gallery_document(), ensure_ascii=False).encode("utf-8")
                    self._send(body, "application/json; charset=utf-8")
                    return
                if parsed.path.startswith("/editor/imagem/"):
                    runs = listener.chat_runs
                    tail = parsed.path.rsplit("/", 1)[-1]
                    image = runs.image_file(int(tail)) if runs is not None and tail.isdigit() else None
                    kinds = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp", ".gif": "image/gif"}
                    if image is None or image.suffix.lower() not in kinds:
                        self.send_error(404)
                        return
                    self._send(image.read_bytes(), kinds[image.suffix.lower()])
                    return
                if parsed.path == "/mcp/retorno":
                    query = parse_qs(parsed.query)
                    entered = listener.editor_settings.finish_login(
                        query.get("state", [""])[0],
                        query.get("code", [""])[0],
                    )
                    text = "Pronto. O servidor entrou. Pode fechar esta aba." if entered else "O login não terminou. Volte à janela e tente Entrar de novo."
                    self._send(f"<!doctype html><meta charset=utf-8><p>{escape(text)}</p>".encode("utf-8"))
                    return
                if parsed.path == "/editor/logs":
                    body = json.dumps(listener.logs_document(), ensure_ascii=False).encode("utf-8")
                    self._send(body, "application/json; charset=utf-8")
                    return
                if parsed.path == "/editor/configuracoes":
                    with listener._lock:
                        body = json.dumps(
                            listener.settings_document(),
                            ensure_ascii=False,
                        ).encode("utf-8")
                    self._send(body, "application/json; charset=utf-8")
                    return
                if parsed.path == "/pulso":
                    self._hold_pulse()
                    return
                if parsed.path == "/base.css":
                    body = design_stylesheet()
                    self._send(body, "text/css; charset=utf-8")
                    return
                if parsed.path == "/retirar":
                    query = parse_qs(parsed.query)
                    name = query.get("nome", [""])[0]
                    with listener._lock:
                        body = listener._view(confirm=name)
                    self._send(body)
                    return
                if parsed.path == "/logs/novos":
                    query = parse_qs(parsed.query)
                    raw = query.get("depois", ["0"])[0]
                    try:
                        depois = int(raw)
                    except ValueError:
                        depois = 0
                    body = logs_after(listener.journal, max(depois, 0))
                    self._send(body, "application/json; charset=utf-8")
                    return
                if parsed.path == "/logs":
                    with listener._lock:
                        body = render_logs(listener.journal)
                    self._send(body)
                    return
                if parsed.path == "/chave":
                    query = parse_qs(parsed.query)
                    action = query.get("acao", [""])[0]
                    with listener._lock:
                        if action:
                            listener.keys.ask(action)
                        else:
                            listener.keys.dialog = None
                            listener.keys.reason = None
                            listener.keys.notice = None
                        body = listener._view()
                    self._send(body)
                    return
                if parsed.path == "/celular":
                    query = parse_qs(parsed.query)
                    action = query.get("acao", [""])[0]
                    with listener._lock:
                        listener.phone.dialog = action == "gerar"
                        listener.phone.ensure()
                        body = listener._view()
                    self._send(body)
                    return
                if parsed.path == "/tunel":
                    query = parse_qs(parsed.query)
                    action = query.get("acao", [""])[0]
                    with listener._lock:
                        if action == "desligar":
                            listener.tunnel.ask()
                        elif action == "verificar":
                            listener.tunnel.check()
                            state = listener.tunnel.view()
                            if state.installed:
                                listener._remember(
                                    "O cloudflared está instalado. A conferência achou o binário no PATH ou em ~/.local/bin.",
                                    part="Túnel",
                                )
                            else:
                                listener._remember(
                                    "O cloudflared não está instalado. Nenhum download começou; a página espera confirmação.",
                                    error=True,
                                    part="Túnel",
                                )
                        else:
                            listener.tunnel.cancel()
                        body = listener._view()
                    self._send(body)
                    return
                if parsed.path != "/":
                    self.send_error(404)
                    return
                self._send(ROOT_PAGE)

            def do_POST(self) -> None:
                parsed = urlparse(self.path)
                if parsed.path == "/aplicativo/fechar":
                    self._send(b"", "text/plain; charset=utf-8", 204)
                    closer = listener.on_close
                    if closer is not None:
                        closer()
                    return
                if parsed.path == "/pulso":
                    self._pulse()
                    return
                if parsed.path == "/editor/chat":
                    length = int(self.headers.get("Content-Length", "0") or "0")
                    raw = self.rfile.read(length)
                    try:
                        action = json.loads(raw.decode("utf-8"))
                    except (UnicodeError, json.JSONDecodeError):
                        action = {}
                    if not isinstance(action, dict):
                        action = {}
                    with listener._lock:
                        body = json.dumps(
                            listener.chat_act(action),
                            ensure_ascii=False,
                        ).encode("utf-8")
                    self._send(body, "application/json; charset=utf-8")
                    return
                if parsed.path == "/editor/transcribe":
                    length = int(self.headers.get("Content-Length", "0") or "0")
                    raw = self.rfile.read(length)
                    try:
                        action = json.loads(raw.decode("utf-8"))
                    except (UnicodeError, json.JSONDecodeError):
                        action = {}
                    if not isinstance(action, dict):
                        action = {}
                    from workspace_agent.speech import transcribe_request

                    body = json.dumps(transcribe_request(action), ensure_ascii=False).encode("utf-8")
                    self._send(body, "application/json; charset=utf-8")
                    return
                if parsed.path == "/editor/extensoes":
                    length = int(self.headers.get("Content-Length", "0") or "0")
                    raw = self.rfile.read(length)
                    try:
                        action = json.loads(raw.decode("utf-8"))
                    except (UnicodeError, json.JSONDecodeError):
                        action = {}
                    if not isinstance(action, dict):
                        action = {}
                    with listener._lock:
                        body = json.dumps(
                            listener.gallery_act(action),
                            ensure_ascii=False,
                        ).encode("utf-8")
                    self._send(body, "application/json; charset=utf-8")
                    return
                if parsed.path == "/editor/configuracoes":
                    length = int(self.headers.get("Content-Length", "0") or "0")
                    raw = self.rfile.read(length)
                    try:
                        action = json.loads(raw.decode("utf-8"))
                    except (UnicodeError, json.JSONDecodeError):
                        action = {}
                    if not isinstance(action, dict):
                        action = {}
                    with listener._lock:
                        body = json.dumps(
                            listener.apply_settings(action),
                            ensure_ascii=False,
                        ).encode("utf-8")
                    if action.get("action") == "erase":
                        runs = listener.chat_runs
                        if runs is not None:
                            runs.drop_account(str(action.get("id") or ""))
                    self._send(body, "application/json; charset=utf-8")
                    return
                form = self._form()
                with listener._lock:
                    if parsed.path == "/pastas/escolher":
                        chosen = listener.folders.choose(listener.pick)
                        if chosen:
                            listener._remember(
                                f"Diretório escolhido: {chosen}. A página pediu o nome antes de cadastrar.",
                                part="Pastas",
                            )
                    elif parsed.path == "/pastas":
                        name = form.get("nome", "").strip()
                        path_value = form.get("caminho", "").strip()
                        error = listener.folders.register(name, path_value)
                        if error:
                            listener._remember(
                                f"Nada foi gravado. Pasta {name or 'sem nome'} não entrou: {_folder_why(error)}.",
                                error=True,
                                part="Pastas",
                            )
                        else:
                            listener._remember(
                                f"Pasta {name} cadastrada em {path_value}.",
                                part="Pastas",
                            )
                    elif parsed.path == "/pastas/retirar":
                        name = form.get("nome", "")
                        error = listener.folders.remove(name)
                        if error:
                            listener._remember(
                                f"Nada foi gravado. Pasta {name} não saiu da lista: {_folder_why(error)}.",
                                error=True,
                                part="Pastas",
                            )
                        else:
                            listener._remember(
                                f"Pasta {name} retirada da lista. Os arquivos continuam neste computador.",
                                part="Pastas",
                            )
                    elif parsed.path == "/chave":
                        reason = listener.keys.save(form.get("chave", ""), listener.confirm)
                        if reason:
                            listener._remember(
                                f"Chave não foi gravada. {_KEY_HELP.get(reason, 'Nada foi gravado.')}",
                                error=True,
                                part="Chave",
                            )
                        else:
                            record = listener.keys.gate.record
                            who = record.name if record is not None else "a conta"
                            email = f" E-mail visível: {record.email}." if record and record.email else ""
                            listener._models = None
                            listener.model_notice = None
                            listener._remember(f"Chave gravada para {who}.{email}", part="Chave")
                    elif parsed.path == "/chave/apagar":
                        listener.keys.delete()
                        forget_choice(listener.model_path)
                        listener._models = None
                        listener._models_failed = False
                        listener.model_notice = None
                        listener._remember(
                            "Chave apagada deste computador. Uma run local só volta com outra chave.",
                            part="Chave",
                        )
                    elif parsed.path == "/celular/gerar":
                        listener.phone.replace()
                        listener._remember(
                            "Segredo novo gerado. O anterior deixou de valer. O valor não entra neste log.",
                            part="Cabo e Wi-Fi",
                        )
                    elif parsed.path == "/tunel/ligar":
                        listener.tunnel.connect(listener.home_port)
                        if listener.tunnel.view().address:
                            listener._remember(
                                "Túnel ligado. O endereço público não entra neste log.",
                                part="Túnel",
                            )
                        else:
                            listener._remember(
                                "O endereço de fora deixou de valer. A ligação não devolveu URL.",
                                error=True,
                                part="Túnel",
                            )
                    elif parsed.path == "/tunel/desligar":
                        listener.tunnel.disconnect()
                        listener._remember(
                            "Túnel desligado. A escuta da casa continua.",
                            part="Túnel",
                        )
                    elif parsed.path == "/chave/modelo":
                        listener._ensure_models()
                        catalog = listener._models or []
                        picked = choice_from_form(form, catalog)
                        if picked is None:
                            listener._models_failed = True
                            listener.model_notice = "Nada foi gravado. Esse modelo não está na lista."
                            listener._remember(
                                "Nada foi gravado. Esse modelo não está na lista da conta.",
                                error=True,
                                part="Chave",
                            )
                        else:
                            save_choice(listener.model_path, picked)
                            listener._models_failed = False
                            listener.model_notice = "Modelo definido."
                            listener._remember(
                                f"Modelo definido: {describe(picked, catalog)}.",
                                part="Chave",
                            )
                    elif parsed.path == "/chave/modelos":
                        listener._models = None
                        listener._load_models()
                        if listener._models_failed:
                            listener._remember(
                                "A lista de modelos não veio. A run local continua em Auto.",
                                error=True,
                                part="Chave",
                            )
                        else:
                            count = len(listener._models or [])
                            listener.model_notice = "Lista de modelos atualizada."
                            listener._remember(
                                f"Lista de modelos atualizada. A conta devolveu {count}.",
                                part="Chave",
                            )
                    elif parsed.path == "/atalho":
                        script = (
                            listener.shortcut_script
                            if listener.shortcut_script is not None
                            else repo_script()
                        )
                        desktop = listener.desktop if listener.desktop is not None else default_desktop()
                        error = install_shortcut(desktop, script)
                        if error == "untrusted":
                            listener.shortcut_failed = True
                            listener.shortcut_notice = "Atalho gravado na área de trabalho. O ambiente não marcou o lançador como confiável."
                            listener.journal.record(listener.shortcut_notice, part="Área de trabalho", error=True)
                        elif error:
                            listener.shortcut_failed = True
                            listener.shortcut_notice = "Não foi possível criar o atalho."
                            listener._remember(
                                "Não foi possível criar o atalho. O arquivo da área de trabalho não foi gravado.",
                                error=True,
                                part="Atalho",
                            )
                        else:
                            listener.shortcut_failed = False
                            listener.shortcut_notice = "Atalho criado na área de trabalho."
                            listener._remember(
                                "Atalho criado na área de trabalho. Ele abre esta cópia do projeto.",
                                part="Atalho",
                            )
                    elif parsed.path == "/tunel/instalar":
                        pending = listener.tunnel.view().confirm_install
                        listener.tunnel.perform_install()
                        if pending and listener.tunnel.view().install_failed:
                            listener._remember(
                                "Não foi possível instalar o cloudflared. Nenhum arquivo ficou no destino.",
                                error=True,
                                part="Túnel",
                            )
                        elif pending:
                            listener._remember(
                                "O cloudflared foi gravado em ~/.local/bin e não foi executado nesta instalação.",
                                part="Túnel",
                            )
                    else:
                        self.send_error(404)
                        return
                    body = listener._view()
                self._send(body)

            def _pulse(self) -> None:
                listener.note_pulse()
                self._send(b"", status=204)

            def _hold_pulse(self) -> None:
                key = self.headers.get("Sec-WebSocket-Key", "").strip()
                if key == "":
                    self.close_connection = True
                    self._send(b"", status=204)
                    return
                accept = base64.b64encode(
                    hashlib.sha1((key + _WEBSOCKET_GUID).encode("ascii")).digest()
                ).decode("ascii")
                self.send_response(101, "Switching Protocols")
                self.send_header("Upgrade", "websocket")
                self.send_header("Connection", "Upgrade")
                self.send_header("Sec-WebSocket-Accept", accept)
                self.end_headers()
                self.close_connection = True
                listener.begin_hold()
                try:
                    sock = self.connection
                    while True:
                        try:
                            chunk = sock.recv(4096)
                        except OSError:
                            break
                        if not chunk:
                            break
                finally:
                    listener.end_hold()

            def _form(self) -> dict[str, str]:
                length = int(self.headers.get("Content-Length", "0") or "0")
                raw = self.rfile.read(length).decode("utf-8")
                parsed = parse_qs(raw, keep_blank_values=True)
                return {key: values[0] for key, values in parsed.items()}

            def _send(
                self,
                body: bytes,
                content_type: str = "text/html; charset=utf-8",
                status: int = 200,
            ) -> None:
                self.send_response(status)
                self.send_header("Content-Type", content_type)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, format: str, *args: object) -> None:
                return

        return _Handler

    @property
    def host(self) -> str:
        return str(self._httpd.server_address[0])

    @property
    def port(self) -> int:
        return int(self._httpd.server_address[1])

    @property
    def url(self) -> str:
        return f"http://{self.host}:{self.port}/"

    def serve(self) -> None:
        self._thread = threading.Thread(
            target=self._httpd.serve_forever,
            name="workspace-agent-http",
            daemon=True,
        )
        self._thread.start()

    def note_pulse(self) -> None:
        self.last_pulse = time.monotonic()

    def begin_hold(self) -> None:
        with self._holds_lock:
            self._holds += 1
            self.last_pulse = time.monotonic()

    def end_hold(self) -> None:
        with self._holds_lock:
            self._holds = max(0, self._holds - 1)
            self.last_pulse = time.monotonic()

    def window_left(self) -> bool:
        with self._holds_lock:
            if self._holds > 0 or self.last_pulse is None:
                return False
            return time.monotonic() - self.last_pulse > 5

    def close(self) -> None:
        self._httpd.shutdown()
        self._httpd.server_close()
        if self._thread is not None:
            self._thread.join(timeout=5)
            self._thread = None
