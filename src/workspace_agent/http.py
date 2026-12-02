"""Escuta só em 127.0.0.1 e serve a página de pastas."""

from __future__ import annotations

import threading
from collections.abc import Callable
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from html import escape
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from workspace_agent.folders import Folders
from workspace_agent.keys import Confirm, PlatformKeys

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


class Listener:
    def __init__(self, folders: Folders, pick: Pick, keys: PlatformKeys, confirm: Confirm) -> None:
        self.folders = folders
        self.pick = pick
        self.keys = keys
        self.confirm = confirm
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
                    else:
                        self.send_error(404)
                        return
                    if parsed.path in {"/chave", "/chave/apagar"}:
                        body = render_key_page(listener.keys)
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
