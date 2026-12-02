"""Janela em 127.0.0.1 e escuta da casa para o celular."""

from __future__ import annotations

import json
import re
import socket
import threading
from collections.abc import Callable
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from html import escape
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from workspace_agent.folders import Folders
from workspace_agent.keys import Confirm, PlatformKeys
from workspace_agent.phone import Phone
from workspace_agent.runs import Runs
from workspace_agent.tunnel import Tunnel

HOME_PORT = 8765

Pick = Callable[[], str | None]

_WINDOW_CSS = """
html, body { height: 100%; }
body { background: var(--bg); }
.screen { min-height: 100%; border: 0; border-radius: 0; }
"""


def design_stylesheet() -> bytes:
    source = Path(__file__).resolve().parents[2] / "docs" / "design" / "base.css"
    return source.read_bytes() + _WINDOW_CSS.encode("utf-8")


def render_page(folders: Folders, confirm: str | None = None) -> bytes:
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
        forms.append('<form id="cancelar" method="get" action="/" hidden></form>')
        forms.append(
            '<form id="confirmar-retirada" method="post" action="/pastas/retirar" hidden>'
            f'<input type="hidden" name="nome" value="{escape(confirm, quote=True)}">'
            "</form>"
        )
        mask = (
            '<div class="mask"><div class="dialog">'
            f"<h2>Retirar {escape(confirm)}?</h2>"
            "<p>O celular deixa de ver essa pasta. Os arquivos ficam neste computador.</p>"
            '<button class="btn" type="submit" form="cancelar">Cancelar</button>'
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
    screen = "screen scrim" if mask else "screen"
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
        '<a class="on" href="/">Pastas</a>'
        '<a href="/chave">Chave</a>'
        '<a href="/celular">Celular</a>'
        '<a href="/tunel">Túnel</a>'
        "</nav>"
        "</div>"
        '<div class="body">'
        '<p class="phrase">Escolha um diretório deste computador. '
        "O celular passa a ver o nome na lista.</p>"
        f"{''.join(items)}{empty}"
        '<button class="btn primary" type="submit" form="escolher">Escolher pasta</button>'
        "</div>"
        f"{notice}{mask}{''.join(forms)}"
        "</div></body></html>"
    )
    return html.encode("utf-8")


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


def render_key_page(keys: PlatformKeys) -> bytes:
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
            "<p>Ela sai deste computador. O celular continua com o segredo da página "
            "Celular, e uma run local só volta quando houver outra chave.</p>"
            '<button class="btn" type="submit" form="fechar">Cancelar</button>'
            '<button class="btn danger" type="submit" form="confirmar-apagar">Apagar</button>'
            "</div></div>"
        )
    elif record is not None and keys.dialog == "trocar":
        mask = (
            '<div class="mask"><form class="dialog" method="post" action="/chave">'
            "<h2>Trocar a chave</h2>"
            "<p>A chave atual continua até a nova ser aceita.</p>"
            '<div class="field"><label for="chave">Nova chave</label>'
            f'<input id="chave" name="chave" class="{field_class}" type="password" '
            'autocomplete="off" placeholder="crsr_…">'
            f"{help_html}</div>"
            '<button class="btn" type="submit" form="fechar">Cancelar</button>'
            '<button class="btn primary" type="submit">Validar e gravar</button>'
            "</form></div>"
        )
    if record is None:
        body = (
            '<form class="body" method="post" action="/chave">'
            '<p class="phrase">A chave é da sua conta e fica neste computador. '
            "O celular usa outro segredo, na página Celular. "
            "Sem chave gravada, uma run local não começa.</p>"
            '<div class="field"><label for="chave">Chave</label>'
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
            '<div class="body">'
            '<p class="phrase">Chave gravada neste computador.</p>'
            '<div class="item"><div>'
            f'<div class="name">{escape(record.name)}</div>'
            f"{email}</div></div>"
            f"{row}</div>"
        )
    screen = "screen scrim" if mask else "screen"
    html = (
        "<!DOCTYPE html>"
        '<html lang="pt">'
        "<head><meta charset=\"utf-8\">"
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        "<title>Chave — workspace-agent</title>"
        '<link rel="stylesheet" href="/base.css"></head>'
        "<body>"
        f'<div class="{screen}">'
        '<div class="topbar">'
        '<a class="brand" href="/"><span class="logo"></span>workspace-agent</a>'
        '<nav class="tabs">'
        '<a href="/">Pastas</a>'
        '<a class="on" href="/chave">Chave</a>'
        '<a href="/celular">Celular</a>'
        '<a href="/tunel">Túnel</a>'
        "</nav></div>"
        f"{body}"
        f"{notice}{mask}{''.join(forms)}{_KEY_SCRIPT}"
        "</div></body></html>"
    )
    return html.encode("utf-8")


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


def render_phone_page(phone: Phone, address: str | None) -> bytes:
    phone.ensure()
    secret = phone.secret or ""
    if address:
        address_field = (
            f'<input id="endereco" class="input mono" value="{escape(address, quote=True)}" readonly>'
        )
    else:
        address_field = (
            '<input id="endereco" class="input mono" value="" readonly>'
            '<div class="help err">O endereço da casa não está disponível.</div>'
        )
    forms = ['<form id="gerar" method="get" action="/celular" hidden>'
             '<input type="hidden" name="acao" value="gerar"></form>']
    mask = ""
    if phone.dialog:
        forms.append('<form id="cancelar" method="get" action="/celular" hidden></form>')
        mask = (
            '<div class="mask"><form class="dialog" method="post" action="/celular/gerar">'
            "<h2>Gerar outro segredo?</h2>"
            "<p>O celular para de falar com esta máquina até receber o novo. "
            "As pastas e a chave continuam.</p>"
            '<button class="btn" type="submit" form="cancelar">Cancelar</button>'
            '<button class="btn danger" type="submit">Gerar outro</button>'
            "</form></div>"
        )
    row = ""
    if not phone.dialog:
        row = (
            '<div class="row">'
            '<button id="copiar" class="btn" type="button">Copiar segredo</button>'
            '<button class="btn danger" type="submit" form="gerar">Gerar outro</button>'
            "</div>"
        )
    screen = "screen scrim" if mask else "screen"
    html = (
        "<!DOCTYPE html>"
        '<html lang="pt">'
        "<head><meta charset=\"utf-8\">"
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        "<title>Celular — workspace-agent</title>"
        '<link rel="stylesheet" href="/base.css"></head>'
        "<body>"
        f'<div class="{screen}">'
        '<div class="topbar">'
        '<a class="brand" href="/"><span class="logo"></span>workspace-agent</a>'
        '<nav class="tabs">'
        '<a href="/">Pastas</a>'
        '<a href="/chave">Chave</a>'
        '<a class="on" href="/celular">Celular</a>'
        '<a href="/tunel">Túnel</a>'
        "</nav></div>"
        '<div class="body">'
        '<p class="phrase">Em casa, informe este endereço no app. '
        "Fora de casa, ligue o túnel e use o endereço de lá. "
        "O segredo é este. Ele não é a chave da plataforma.</p>"
        '<div class="field"><label for="endereco">Endereço para o celular</label>'
        f"{address_field}</div>"
        '<div class="field"><label for="segredo">Segredo</label>'
        f'<input id="segredo" class="input mono fg" value="{escape(secret, quote=True)}" readonly>'
        "</div>"
        f"{row}</div>"
        f"{mask}{''.join(forms)}{_PHONE_SCRIPT}"
        "</div></body></html>"
    )
    return html.encode("utf-8")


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


def render_tunnel_page(tunnel: Tunnel) -> bytes:
    state = tunnel.view()
    forms: list[str] = []
    notice = ""
    if state.dialog and state.address:
        forms.append('<form id="cancelar" method="get" action="/tunel" hidden></form>')
        mask = (
            '<div class="mask"><form class="dialog" method="post" action="/tunel/desligar">'
            "<h2>Desligar o túnel?</h2>"
            "<p>O celular fora de casa para de falar com esta máquina. As pastas, a chave e o "
            "segredo continuam.</p>"
            '<button class="btn" type="submit" form="cancelar">Cancelar</button>'
            '<button class="btn danger" type="submit">Desligar</button>'
            "</form></div>"
        )
        body = (
            '<div class="body">'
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
            '<div class="body">'
            '<p class="phrase">No app, use este endereço quando estiver fora de casa. '
            "O segredo é o mesmo da página Celular. O computador precisa continuar ligado.</p>"
            '<div class="field"><label for="endereco">Endereço fora de casa</label>'
            f'<input id="endereco" class="input mono fg" value="{escape(state.address, quote=True)}" '
            "readonly></div>"
            '<div class="row">'
            '<button id="copiar" class="btn" type="button">Copiar endereço</button>'
            '<button class="btn danger" type="submit" form="desligar">Desligar</button>'
            "</div></div>"
        )
    elif state.down:
        mask = ""
        notice = '<div class="notice">O endereço de fora deixou de valer.</div>'
        body = (
            '<div class="body">'
            '<p class="phrase">O caminho de fora caiu. Em casa, o endereço da página Celular segue. '
            "Na rua, o celular volta a alcançar esta máquina quando o túnel ligar de novo.</p>"
            '<form method="post" action="/tunel/ligar">'
            '<button class="btn primary" type="submit">Ligar túnel</button>'
            "</form>"
            f"{_verify_form()}"
            "</div>"
        )
    else:
        mask = ""
        body = (
            '<div class="body">'
            '<p class="phrase">Ligar abre um caminho a partir deste computador. '
            "O celular na rua passa a falar com esta máquina. A chave da plataforma continua aqui. "
            "Em casa, o endereço da página Celular continua.</p>"
            '<form method="post" action="/tunel/ligar">'
            '<button class="btn primary" type="submit">Ligar túnel</button>'
            "</form>"
            f"{_verify_form()}"
            "</div>"
        )
    if state.confirm_install and not mask:
        forms.append('<form id="cancelar" method="get" action="/tunel" hidden></form>')
        mask = (
            '<div class="mask"><form class="dialog" method="post" action="/tunel/instalar">'
            "<h2>Instalar o cloudflared?</h2>"
            "<p>Ele não está neste computador. Instalar baixa o programa oficial. "
            "Não cria conta.</p>"
            '<button class="btn" type="submit" form="cancelar">Cancelar</button>'
            '<button class="btn primary" type="submit">Instalar</button>'
            "</form></div>"
        )
    if state.installed:
        notice += '<div class="notice">O cloudflared está instalado.</div>'
    elif state.install_failed:
        notice += '<div class="notice">Não foi possível instalar o cloudflared.</div>'
    screen = "screen scrim" if mask else "screen"
    html = (
        "<!DOCTYPE html>"
        '<html lang="pt">'
        "<head><meta charset=\"utf-8\">"
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        "<title>Túnel — workspace-agent</title>"
        '<link rel="stylesheet" href="/base.css"></head>'
        "<body>"
        f'<div class="{screen}">'
        '<div class="topbar">'
        '<a class="brand" href="/"><span class="logo"></span>workspace-agent</a>'
        '<nav class="tabs">'
        '<a href="/">Pastas</a>'
        '<a href="/chave">Chave</a>'
        '<a href="/celular">Celular</a>'
        '<a class="on" href="/tunel">Túnel</a>'
        "</nav></div>"
        f"{body}{notice}{mask}{''.join(forms)}{_TUNNEL_SCRIPT}"
        "</div></body></html>"
    )
    return html.encode("utf-8")


_RUN = re.compile(r"^/runs/([^/]+)/([^/]+)$")
_RUN_CANCEL = re.compile(r"^/runs/([^/]+)/([^/]+)/cancel$")
_AGENT = re.compile(r"^/runs/([^/]+)$")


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
    def __init__(self, phone: Phone, bind: tuple[str, int], runs: Runs | None = None) -> None:
        self.phone = phone
        self.runs = runs
        self.log: list[str] = []
        self._lock = threading.Lock()
        self._httpd = ThreadingHTTPServer(bind, self._handler())
        self._thread: threading.Thread | None = None

    def route(self, method: str, path: str, raw: bytes) -> tuple[int, str, str] | None:
        runs = self.runs
        if runs is None:
            return None
        with self._lock:
            if method == "GET" and path == "/pastas":
                outcome = runs.list_folders()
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
        return outcome.status, outcome.body, outcome.content_type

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
                routed = home.route(self.command, parsed.path, self._body())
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
    ) -> None:
        self.folders = folders
        self.pick = pick
        self.keys = keys
        self.confirm = confirm
        self.phone = phone
        self.address = address
        self.tunnel = tunnel
        self.home_port = home_port
        self._lock = threading.Lock()
        self._httpd = ThreadingHTTPServer(("127.0.0.1", 0), self._handler())
        self._thread: threading.Thread | None = None

    def _handler(self) -> type[BaseHTTPRequestHandler]:
        listener = self

        class _Handler(BaseHTTPRequestHandler):
            def do_GET(self) -> None:
                parsed = urlparse(self.path)
                if parsed.path == "/base.css":
                    body = design_stylesheet()
                    self._send(body, "text/css; charset=utf-8")
                    return
                if parsed.path == "/retirar":
                    query = parse_qs(parsed.query)
                    name = query.get("nome", [""])[0]
                    with listener._lock:
                        body = render_page(listener.folders, confirm=name)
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
                        body = render_key_page(listener.keys)
                    self._send(body)
                    return
                if parsed.path == "/celular":
                    query = parse_qs(parsed.query)
                    action = query.get("acao", [""])[0]
                    with listener._lock:
                        listener.phone.dialog = action == "gerar"
                        listener.phone.ensure()
                        body = render_phone_page(listener.phone, listener.address)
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
                        else:
                            listener.tunnel.cancel()
                        body = render_tunnel_page(listener.tunnel)
                    self._send(body)
                    return
                if parsed.path != "/":
                    self.send_error(404)
                    return
                with listener._lock:
                    body = render_page(listener.folders)
                self._send(body)

            def do_POST(self) -> None:
                parsed = urlparse(self.path)
                form = self._form()
                with listener._lock:
                    if parsed.path == "/pastas/escolher":
                        listener.folders.choose(listener.pick)
                    elif parsed.path == "/pastas":
                        listener.folders.register(
                            form.get("nome", ""),
                            form.get("caminho", ""),
                        )
                    elif parsed.path == "/pastas/retirar":
                        listener.folders.remove(form.get("nome", ""))
                    elif parsed.path == "/chave":
                        listener.keys.save(form.get("chave", ""), listener.confirm)
                    elif parsed.path == "/chave/apagar":
                        listener.keys.delete()
                    elif parsed.path == "/celular/gerar":
                        listener.phone.replace()
                    elif parsed.path == "/tunel/ligar":
                        listener.tunnel.connect(listener.home_port)
                    elif parsed.path == "/tunel/desligar":
                        listener.tunnel.disconnect()
                    elif parsed.path == "/tunel/instalar":
                        listener.tunnel.perform_install()
                    else:
                        self.send_error(404)
                        return
                    if parsed.path in {"/chave", "/chave/apagar"}:
                        body = render_key_page(listener.keys)
                    elif parsed.path == "/celular/gerar":
                        body = render_phone_page(listener.phone, listener.address)
                    elif parsed.path in {"/tunel/ligar", "/tunel/desligar", "/tunel/instalar"}:
                        body = render_tunnel_page(listener.tunnel)
                    else:
                        body = render_page(listener.folders)
                self._send(body)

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

    def close(self) -> None:
        self._httpd.shutdown()
        self._httpd.server_close()
        if self._thread is not None:
            self._thread.join(timeout=5)
            self._thread = None
