"""Janela em 127.0.0.1 e escuta da casa para o celular."""

from __future__ import annotations

import hmac
import json
import re
import socket
import ssl
import threading
import time
from collections import deque
from collections.abc import Callable
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from html import escape
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from workspace_agent.network.api_contract import API_HEADER, API_VERSION, IDENTITY, JSON_TYPE, app_version, error_body, split_version
from workspace_agent.network.api_log import ORIGIN_TEST, TEST_HEADER, ApiLog, allowed_methods, origin_of
from workspace_agent.space.editor_settings import EditorSettings
from workspace_agent.space.settings.skills import machine_skill_roots
from workspace_agent.core.folders import Folders
from workspace_agent.tools.gallery import (
    EmptyGallery,
    fetch_vsix,
    gallery_view,
    icon_theme_paints,
    icon_theme_source,
)
from workspace_agent.core.domain import EXTENSION_AGENT_PREFIX
from workspace_agent.claude.extension_runs import ExtensionReadOnly
from workspace_agent.claude.permission import PERMISSION_DONE
from workspace_agent.network.home_server import REFUSAL_WINDOW, REFUSALS, HomeServer, Refusals
from workspace_agent.network.house_tls import NONCE, HouseTls, proof
from workspace_agent.core.journal import Journal
from workspace_agent.core import spaces
from workspace_agent.network import api_log
from workspace_agent.core.copy_store import account_of, secrets_in
from workspace_agent.accounts.keys import PlatformKeys, confirm_account, read_platform_key
from workspace_agent.agent.chat import TOP_FIELDS, merge_model_choice
from workspace_agent.agent.models import (
    ModelChoice,
    ModelOption,
    fetch_models,
    load_choice,
    models_document,
)
from workspace_agent.network.phone import Phone
from workspace_agent.agent.run_types import Outcome
from workspace_agent.agent.runs import Runs
from workspace_agent.network.send_once import SEND_FIELD, SendOnce
from workspace_agent.network.reach import READY_HEADER, READY_PATH
from workspace_agent.network.tunnel import Tunnel

HOME_PORT = 8765
ROOT_PAGE = (
    "<!DOCTYPE html><html lang=\"pt\"><head><meta charset=\"utf-8\">"
    "<title>workspace-agent</title></head><body>"
    "<p>A janela é o editor.</p></body></html>"
).encode("utf-8")

Pick = Callable[[], str | None]
# O navegador desta máquina volta do login MCP sem cabeçalho; o `state` do OAuth amarra o retorno.
OPEN_ROUTES = frozenset({"/mcp/retorno"})
IMAGE_PREFIX = "/editor/imagem/"
REFUSED_BODY = "Pedido recusado.".encode("utf-8")
WRONG_SECRET = "O segredo apresentado não é o atual."
NO_ROUTE = "O computador não tem essa rota."
WRONG_METHOD = "Essa rota não aceita este método."
PLAIN_WIFI = "O Wi-Fi só atende com cifra. Atualize o app do celular."
TOO_MANY = "Muitos pedidos com o segredo errado. Espere um minuto."
BAD_REQUEST = "O pedido chegou incompleto ou malformado."
TOO_LARGE = "O pedido passa do tamanho aceito."
INTERNAL = "O computador não conseguiu atender este pedido."
# O maior pedido do app é um texto: 1 MB sobra.
MAX_BODY = 1024 * 1024
DISCARD_REFUSED = 64 * 1024
DISCARD_ACCEPTED = 8 * MAX_BODY
HOME_LOG = 500


def credential_accepted(expected: str, header: str, path: str, query: str) -> bool:
    """`Authorization: Bearer <credencial do runtime>`. A imagem do fio vem por `<img>`, sem cabeçalho:
    só ela aceita a credencial na query."""
    if path in OPEN_ROUTES:
        return True
    presented = header[7:] if header.startswith("Bearer ") else ""
    if not presented and path.startswith(IMAGE_PREFIX):
        presented = parse_qs(query).get("credencial", [""])[0]
    return bool(expected) and bool(presented) and hmac.compare_digest(
        presented.encode("utf-8", "replace"), expected.encode("utf-8")
    )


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


_RUN = re.compile(r"^/runs/([^/]+)/([^/]+)$")
_RUN_CANCEL = re.compile(r"^/runs/([^/]+)/([^/]+)/cancel$")
_QUESTION = re.compile(r"^/runs/([^/]+)/pergunta$")
_PERMISSION = re.compile(r"^/runs/([^/]+)/permissao$")
_AGENT = re.compile(r"^/runs/([^/]+)$")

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


def _json_payload(raw: bytes) -> dict[str, object]:
    try:
        payload = json.loads(raw.decode("utf-8"))
    except (UnicodeError, json.JSONDecodeError):
        return {}
    return payload if isinstance(payload, dict) else {}


def _still_sending() -> Outcome:
    return Outcome(409, "Enviando…", "text/plain; charset=utf-8")


def _json_delivery(raw: bytes) -> str:
    try:
        payload = json.loads(raw.decode("utf-8"))
    except (UnicodeError, json.JSONDecodeError):
        return "steer"
    if not isinstance(payload, dict):
        return "steer"
    delivery = payload.get("delivery", "steer")
    return delivery if isinstance(delivery, str) and delivery.strip() else "steer"


Router = Callable[[str, str, bytes, str], "tuple[int, str, str] | None"]
NO_KEY = "Sem chave gravada, uma run local não começa."
# Campos que só o guia põe no corpo encaminhado: o espaço do pedido e a escolha de modelo do celular.
SPACE_FIELD = "space"
PHONE_MODEL_FIELD = "phoneModel"


class PhoneRoutes:
    """As rotas do celular sobre o `Runs` de um runtime. O guia as alcança em `/celular/<rota>`.

    `GET /modelos` devolve a lista que este espaço leu da conta (o guia une as listas e guarda a
    escolha do celular). `POST /runs` usa a escolha do celular que o guia mandou, se o espaço tem o
    modelo; `POST /runs/{a}` usa o modelo gravado na conversa.
    """

    def __init__(
        self,
        runs: Runs | ExtensionReadOnly | None,
        journal: Journal | None = None,
        list_models: object | None = None,
        model_path: Path | None = None,
        read_key: Callable[[], str | None] | None = None,
        *,
        hidden: Callable[[], list[str]] | None = None,
        on_models: Callable[[list[ModelOption]], None] | None = None,
        space_models: Callable[[], list[ModelOption]] | None = None,
    ) -> None:
        self.runs = runs
        self.journal = journal
        self.list_models = list_models
        self.model_path = model_path
        self.read_key = read_key if read_key is not None else (lambda: None)
        # Segredos que não entram no log da run, além dos prompts.
        self.hidden = hidden if hidden is not None else (lambda: [])
        # A lista lida da conta vai para `modelos.json` do espaço.
        self.on_models = on_models
        # A lista do espaço para conferir a escolha do celular num chat novo.
        self.space_models = space_models
        self._logged_lines: dict[str, int] = {}
        self._logged_body: dict[str, str] = {}
        self._hidden: list[str] = []
        self._sends = SendOnce()
        self._lock = threading.Lock()

    def route(self, method: str, path: str, raw: bytes, query: str = "") -> tuple[int, str, str] | None:
        if method == "GET" and path == "/modelos":
            # A lista de modelos chama o SDK (até 10 s): fora do lock, para o diário das outras rotas não esperar.
            outcome = self._read_models()
            with self._lock:
                self._note_models(outcome)
            return outcome.status, outcome.body, outcome.content_type
        runs = self.runs
        if runs is None:
            return None
        if method in {"GET", "POST"} and (match := _QUESTION.fullmatch(path)):
            # Antes de `/runs/{a}/{r}`, que também casa. Fora do diário comum: o texto da pergunta não entra em Logs.
            return self._question(runs, method, match.group(1), raw)
        if method in {"GET", "POST"} and (match := _PERMISSION.fullmatch(path)):
            return self._permission(runs, method, match.group(1), raw)
        folder = ""
        prompt = ""
        if method == "GET" and path == "/pastas":
            outcome = runs.list_folders()
        elif method == "GET" and path == "/conversas":
            outcome = runs.list_conversations()
        elif method == "GET" and path == "/comandos":
            asked = parse_qs(query)
            folder = self._own_name(asked.get("espaco", [""])[0]) or asked.get("pasta", [""])[0]
            outcome = runs.list_commands(folder)
        elif method == "POST" and path == "/runs":
            folder, prompt = _json_fields(raw)
            payload = _json_payload(raw)
            folder = self._own_name(payload.get(SPACE_FIELD)) or folder
            choice = self._phone_model(payload.get(PHONE_MODEL_FIELD))
            outcome = self._sends.run(
                payload.get(SEND_FIELD),
                (path, folder, prompt),
                lambda: runs.create(folder, prompt, phone_choice=choice),
                _still_sending,
            )
        elif method == "GET" and (match := _RUN.fullmatch(path)):
            outcome = runs.follow(match.group(1), match.group(2))
        elif method == "POST" and (match := _RUN_CANCEL.fullmatch(path)):
            outcome = runs.cancel(match.group(1), match.group(2))
        elif method == "POST" and (match := _AGENT.fullmatch(path)):
            _folder, prompt = _json_fields(raw)
            agent = match.group(1)
            outcome = self._sends.run(
                _json_payload(raw).get(SEND_FIELD),
                (path, prompt),
                lambda: runs.send(agent, prompt, delivery=_json_delivery(raw), own_model=True),
                _still_sending,
            )
        else:
            return None
        # O lock do celular guarda só o diário. O `Runs` tem a trava própria: uma chamada pendurada ao SDK não segura as outras.
        with self._lock:
            if prompt.strip() and prompt.strip() not in self._hidden:
                self._hidden.append(prompt.strip())
            self._note_run(method, path, outcome.status, outcome.body, folder)
        return outcome.status, outcome.body, outcome.content_type

    def _question(self, runs: Runs | ExtensionReadOnly, method: str, agent_id: str, raw: bytes) -> tuple[int, str, str]:
        if method == "GET":
            outcome = runs.pending_question(agent_id)
        else:
            payload = _json_payload(raw)
            outcome = runs.answer_question(agent_id, payload)
            if outcome.status == 200 and self.journal is not None:
                done = "pulada" if payload.get("skip") is True else "respondida"
                self.journal.record(f"Pergunta {done} pelo celular.", part="Run")
        return outcome.status, outcome.body, outcome.content_type

    def _permission(self, runs: Runs | ExtensionReadOnly, method: str, agent_id: str, raw: bytes) -> tuple[int, str, str]:
        """O pedido de licença do Claude. O texto dele não entra em Logs. O Cursor não pede: responde sempre que não há."""
        if not isinstance(runs, ExtensionReadOnly):
            outcome = Outcome(204, "", "text/plain; charset=utf-8") if method == "GET" else Outcome(409, PERMISSION_DONE, "text/plain; charset=utf-8")
        elif method == "GET":
            outcome = runs.pending_permission(agent_id)
        else:
            payload = _json_payload(raw)
            outcome = runs.answer_permission(agent_id, payload)
            if outcome.status == 200 and self.journal is not None:
                self.journal.record(f"Ação {'permitida' if payload.get('allow') is True else 'negada'} pelo celular.", part="Run")
        return outcome.status, outcome.body, outcome.content_type

    def _own_name(self, space_id: object) -> str:
        """O guia nomeia o espaço pelo id; o runtime responde pelo nome com que subiu."""
        runs = self.runs
        if runs is None or not isinstance(space_id, str) or not space_id:
            return ""
        scope = runs.scope()
        return scope.space_name if scope.space_id and scope.space_id == space_id else ""

    def _phone_model(self, raw: object) -> object | None:
        """A escolha do celular vale se o espaço tem o modelo. Auto vale em qualquer espaço."""
        if raw is None:
            return None
        if raw == "auto" or (isinstance(raw, dict) and raw.get("id") in {"auto", "", None}):
            return "auto"
        if not isinstance(raw, dict) or not isinstance(raw.get("id"), str):
            return None
        listed = self.space_models() if self.space_models is not None else []
        if not any(getattr(item, "id", None) == raw["id"] for item in listed):
            return None
        return merge_model_choice(raw["id"], raw.get("params"), listed)

    def _read_models(self) -> Outcome:
        secret = self.read_key()
        path = self.model_path
        choice = load_choice(path) if path is not None else ModelChoice(None, ())
        if secret is None or self.list_models is None:
            return Outcome(409, NO_KEY, "text/plain; charset=utf-8")
        try:
            listed = self.list_models(secret)  # type: ignore[operator]
        except Exception:
            listed = None
        failed = listed is None
        if listed is not None and self.on_models is not None:
            try:
                self.on_models(listed)
            except OSError:
                pass
        document = models_document(listed or [], choice, failed)
        return Outcome(200, json.dumps(document, ensure_ascii=False), "application/json; charset=utf-8")

    def _note_models(self, outcome: Outcome) -> None:
        journal = self.journal
        if journal is None:
            return
        secret = self.read_key() or ""
        if secret and secret in outcome.body:
            return
        if outcome.status >= 400 and outcome.status != 409:
            journal.record(f"Modelo recusado. Retorno {outcome.status}: {outcome.body}", error=True, part="Chave")

    def _note_run(self, method: str, path: str, status: int, text: str, folder: str = "") -> None:
        journal = self.journal
        if journal is None or status == 401:
            return
        hidden = [*self._hidden, *[item for item in self.hidden() if item]]
        if method == "GET" and (followed := _RUN.fullmatch(path)) and status == 200:
            if followed.group(1).startswith(EXTENSION_AGENT_PREFIX):
                # O fio de uma conversa da extensão é texto do assistente lido do disco: não entra em Logs.
                return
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


class HomeListener:
    """A escuta da casa: confere o segredo do celular e entrega o pedido ao roteador.

    Sem o segredo atual, 401, sem ler o corpo; insistir leva a 429. Rota desconhecida, 404;
    método errado, 405. Com `tls`, a mesma porta atende HTTPS. O log guarda só método, caminho e status.
    """

    def __init__(
        self,
        phone: Phone,
        bind: tuple[str, int],
        router: Router | None = None,
        journal: Journal | None = None,
        *,
        api: ApiLog | None = None,
        space_label: Callable[[str, str, bytes, str], str] | None = None,
        hidden: Callable[[], list[str]] | None = None,
        tls: HouseTls | None = None,
        wifi_locked: Callable[[], bool] | None = None,
        lock_wifi: Callable[[], None] | None = None,
        note_app: Callable[[str], None] | None = None,
    ) -> None:
        self.tls = tls
        # Depois do primeiro pedido cifrado pelo Wi-Fi, o Wi-Fi sem cifra deixa de ser atendido.
        self.wifi_locked = wifi_locked if wifi_locked is not None else (lambda: False)
        self.lock_wifi = lock_wifi if lock_wifi is not None else (lambda: None)
        self.note_app = note_app if note_app is not None else (lambda _version: None)
        self.phone = phone
        self.router = router
        self.journal = journal
        # A página API do Início: sem ela, a escuta só guarda o log de sempre.
        self.api = api
        self.space_label = space_label
        self.hidden = hidden if hidden is not None else (lambda: [])
        # Só o guia conhece este valor: marca o pedido que o botão Testar fez.
        self.test_token = spaces.new_credential()
        # E este prova que o endereço de fora já chega até aqui. Não abre rota nenhuma.
        self.ready_token = spaces.new_credential()
        self.log: deque[str] = deque(maxlen=HOME_LOG)
        self.refusals = Refusals()
        self._lock = threading.Lock()
        self._httpd = HomeServer(bind, self._handler(), tls.context if tls is not None else None)
        self._thread: threading.Thread | None = None

    def route(self, method: str, path: str, raw: bytes, query: str = "") -> tuple[int, str, str] | None:
        router = self.router
        return router(method, path, raw, query) if router is not None else None

    def note_client(self, agent: str) -> None:
        """Guarda a versão do app. Um defeito ao gravar não muda a resposta ao celular."""
        version = app_version(agent)
        if version:
            try:
                self.note_app(version)
            except OSError:
                return

    def _note_api(
        self, method: str, path: str, status: int, started: float, origin: str, raw: bytes, query: str, reason: str
    ) -> None:
        """Um defeito no registro não muda a resposta ao celular."""
        api = self.api
        if api is None:
            return
        try:
            known = status != 401 and self.space_label is not None
            space = self.space_label(method, path, raw, query) if known and self.space_label is not None else ""
            ms = int((time.monotonic() - started) * 1000)
            api.record(method, path, status, ms, origin, space, _hide(reason, self.hidden()) if reason else "")
        except Exception:  # noqa: BLE001
            return

    def _handler(self) -> type[BaseHTTPRequestHandler]:
        home = self

        class _Handler(BaseHTTPRequestHandler):
            def do_GET(self) -> None:
                self._reply()

            def do_POST(self) -> None:
                self._reply()

            def _origin(self) -> str:
                if hmac.compare_digest(self.headers.get(TEST_HEADER, "").encode("utf-8", "replace"), home.test_token.encode()):
                    return ORIGIN_TEST
                return origin_of(str(self.client_address[0]), self.headers, self._secure())

            def _ready(self) -> bool:
                shown = self.headers.get(READY_HEADER, "").encode("utf-8", "replace")
                return hmac.compare_digest(shown, home.ready_token.encode())

            def _secure(self) -> bool:
                return isinstance(self.connection, ssl.SSLSocket)

            def do_PUT(self) -> None:
                self._reply()

            do_PATCH = do_DELETE = do_HEAD = do_OPTIONS = do_PUT

            def version_string(self) -> str:
                return "workspace-agent"

            def _reply(self) -> None:
                started = time.monotonic()
                parsed = urlparse(self.path)
                self.versioned, path = split_version(parsed.path)
                if self.versioned and path == IDENTITY and self.command == "GET" and self._secure():
                    self._identify(parsed.query)
                    return
                if path == READY_PATH and self.command == "GET" and self._ready():
                    self._read_done()
                    self.send_response(204)
                    self.end_headers()
                    return
                outside = not api_log.is_loopback(str(self.client_address[0]))
                if outside and not self._secure() and home.wifi_locked():
                    self._reject(path, started, 426, PLAIN_WIFI, 0)
                    return
                header = self.headers.get("Authorization", "")
                presented = header[7:] if header.startswith("Bearer ") else ""
                length = self._length()
                # O segredo vem antes do corpo: quem não o tem não faz o guia guardar nada.
                if presented == "" or not home.phone.accepts(presented):
                    self._refuse(path, started, length)
                    return
                if outside and self._secure() and not home.wifi_locked():
                    home.lock_wifi()
                home.note_client(self.headers.get("User-Agent", ""))
                if length is None:
                    self._reject(path, started, 400, BAD_REQUEST, 0)
                    return
                if length > MAX_BODY:
                    self._reject(path, started, 413, TOO_LARGE, length)
                    return
                raw = self.rfile.read(length) if length else b""
                self._read_done()
                if len(raw) < length:
                    self._reject(path, started, 400, BAD_REQUEST, 0)
                    return
                try:
                    routed = home.route(self.command, path, raw, parsed.query)
                except Exception as error:  # noqa: BLE001
                    if home.journal is not None:
                        # Só o tipo: a mensagem do erro pode trazer o pedido.
                        home.journal.record(f"Pedido do celular falhou: {type(error).__name__}.", error=True, part="Casa")
                    self._reject(path, started, 500, INTERNAL, 0)
                    return
                if routed is None:
                    status, text = (405, WRONG_METHOD) if allowed_methods(path) else (404, NO_ROUTE)
                    self._reject(path, started, status, text, 0)
                    return
                status, text, content_type = routed
                # Só o motivo da recusa, em texto. O corpo de uma resposta boa nunca vai para a lista.
                reason = text if status >= 400 and content_type.startswith("text/plain") else ""
                home._note_api(self.command, path, status, started, self._origin(), raw, parsed.query, reason)
                self._finish(path, status, text.encode("utf-8"), content_type)

            def _identify(self, query: str) -> None:
                """Sem segredo no pedido: é o computador que prova ao app que o conhece."""
                self._read_done()
                nonce = parse_qs(query).get("n", [""])[0]
                secret = home.phone.secret
                if home.tls is None or secret is None or not NONCE.fullmatch(nonce):
                    self._finish(IDENTITY, 400, BAD_REQUEST.encode("utf-8"))
                    return
                body = json.dumps({"proof": proof(secret, nonce, home.tls.fingerprint)})
                self._finish(IDENTITY, 200, body.encode("ascii"), JSON_TYPE)

            def _length(self) -> int | None:
                """O tamanho anunciado do corpo, ou `None` se o cabeçalho não é um número."""
                text = self.headers.get("Content-Length", "0").strip() or "0"
                return int(text) if len(text) <= 18 and text.isascii() and text.isdigit() else None

            def _read_done(self) -> None:
                home._httpd.request_read(self.connection)

            def _refuse(self, path: str, started: float, length: int | None) -> None:
                peer = str(self.client_address[0])
                # Pelo túnel todos chegam de 127.0.0.1; o cloudflared diz quem pediu.
                outside = self.headers.get("Cf-Connecting-Ip", "")[:64] if peer.startswith("127.") else ""
                count = home.refusals.count(f"{peer} {outside}")
                if count > REFUSALS:
                    home._note_api(self.command, path, 429, started, self._origin(), b"", "", TOO_MANY)
                    self._finish(path, 429, TOO_MANY.encode("utf-8"))
                    return
                if home.journal is not None:
                    home.journal.record(
                        "Pedido recusado. O valor apresentado não é o segredo atual e não entra neste log.",
                        error=True,
                        part="Casa",
                    )
                home._note_api(self.command, path, 401, started, self._origin(), b"", "", WRONG_SECRET)
                self._finish(path, 401, REFUSED_BODY)
                self._discard(min(length or 0, DISCARD_REFUSED))

            def _reject(self, path: str, started: float, status: int, text: str, length: int) -> None:
                home._note_api(self.command, path, status, started, self._origin(), b"", "", text)
                self._finish(path, status, text.encode("utf-8"))
                self._discard(min(length, DISCARD_ACCEPTED))

            def _discard(self, length: int) -> None:
                """Lê e joga fora: fechar com corpo por ler derruba a resposta antes de o app a ver."""
                while length > 0:
                    piece = self.rfile.read(min(length, 65536))
                    if not piece:
                        return
                    length -= len(piece)

            def _finish(
                self,
                path: str,
                status: int,
                body: bytes,
                content_type: str = "text/plain; charset=utf-8",
            ) -> None:
                if self.versioned and status >= 400 and content_type.startswith("text/plain"):
                    body = error_body(status, body.decode("utf-8")).encode("utf-8")
                    content_type = JSON_TYPE
                with home._lock:
                    home.log.append(f"{self.command} {path[:200]} {status}")
                self.send_response(status)
                self.send_header("Content-Type", content_type)
                self.send_header("Content-Length", str(len(body)))
                self.send_header(API_HEADER, API_VERSION)
                if status == 405:
                    self.send_header("Allow", ", ".join(allowed_methods(path)))
                if status == 429:
                    self.send_header("Retry-After", str(int(REFUSAL_WINDOW)))
                self.end_headers()
                if body and self.command != "HEAD":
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
            kwargs={"poll_interval": 0.1},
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
        phone: Phone,
        address: str | None,
        tunnel: Tunnel,
        home_port: int | None,
        journal: Journal | None = None,
        list_models: object | None = None,
        *,
        space_root: Path | None = None,
        machine_root: Path | None = None,
        account: str | None = None,
        credential: str | None = None,
    ) -> None:
        self.folders = folders
        self.pick = pick
        self.keys = keys
        self.phone = phone
        self.address = address
        self.tunnel = tunnel
        self.home_port = home_port
        self.journal = journal if journal is not None else Journal()
        self.list_models = list_models if list_models is not None else fetch_models
        self._models: list[ModelOption] | None = None
        self._models_loading = False
        self.editor_settings = EditorSettings(
            space_root if space_root is not None else self.keys.path.parent,
            machine_root=machine_root if machine_root is not None else self.keys.path.parent,
            account=account,
            skill_roots=machine_skill_roots(),
        )
        # Gerada na subida. Toda rota desta escuta a pede, salvo o retorno do login MCP.
        self.credential = credential if credential else spaces.new_credential()
        self.extensions_dir = self.editor_settings.extensions_dir
        self.gallery_client = EmptyGallery()
        self.gallery_home = Path.home()
        self._lock = threading.Lock()
        self._httpd = ThreadingHTTPServer(("127.0.0.1", 0), self._handler())
        self._thread: threading.Thread | None = None
        self.on_close: Callable[[], None] | None = None
        # O Início pediu que os diretórios novos valham já; devolve se valeram (sem run em curso).
        self.on_reload: Callable[[], bool] | None = None
        # As rotas do celular, em `/celular/<rota>`: quem chama é o guia, com a credencial deste runtime.
        self.phone_routes: PhoneRoutes | None = None
        # Cada pedido do guia conta para a ociosidade do runtime sem janela.
        self.on_phone: Callable[[], None] | None = None
        # `/controle/janela`: o runtime sem janela abre a dele; com janela, nada muda.
        self.on_window: Callable[[], dict[str, object]] | None = None
        # `/controle/celular`: o runtime sem janela que o celular deixou diz se vai encerrar.
        self.on_phone_check: Callable[[], dict[str, object]] | None = None
        # Espaço com extensão: o estado da instalação e o Tentar de novo da janela (`/extensao`).
        self.on_extension: Callable[[], dict[str, object]] | None = None
        self.read_extension: Callable[[], dict[str, object]] | None = None
        # Só no espaço com a extensão do Claude: a lista do botão Conversas.
        self.read_conversations: Callable[[], list[dict[str, object]]] | None = None
        # A lista de modelos lida da conta vai para `modelos.json` do espaço.
        self.on_models: Callable[[list[ModelOption]], None] | None = None
        self.chat_runs = None
        self._wire_network()

    def _wire_network(self) -> None:
        """A rede real das Configurações. Fora daqui, a classe não valida nem sai para a rede."""
        from workspace_agent.accounts import repos, usage
        from workspace_agent.tools import mcp_servers, plugins

        settings = self.editor_settings
        settings.usage = usage.PeriodCache(settings.key_of)
        settings.whoami = lambda host, token: repos.whoami(host, token)
        settings.list_repos = lambda host, token: repos.list_repos(host, token)
        settings.probe = lambda item: mcp_servers.probe(item)
        settings.probe_http = lambda url, headers: mcp_servers.probe_http(url, headers)
        settings.logins = mcp_servers.Logins()
        settings.repo_logins = repos.DeviceLogins()
        settings.open_url = mcp_servers.open_in_profile
        settings.redirect = self.url + "mcp/retorno"
        settings.fetch_index = plugins.fetch_index
        settings.note = lambda text, part, error: self.journal.record(text, error=error, part=part)
        settings.confirm = confirm_account

    def chat_document(self) -> dict[str, object]:
        runs = self.chat_runs
        if runs is None:
            return {"tabs": [], "history": [], "threadHtml": "", "empty": True}
        # O lock do listener é dos modelos e afins: não segura o `Runs`, que tem a trava própria.
        with self._lock:
            self._kick_models()
            pending = self._models is None
        document = runs.editor_document()
        document["modelsPending"] = pending
        return document

    def chat_act(self, action: dict[str, object]) -> dict[str, object]:
        runs = self.chat_runs
        if runs is None:
            return self.chat_document()
        return runs.editor_act(action)

    CHAT_WAIT = 10.0
    # Depois de acordar, o long-poll espera este tanto (fora da trava do `Runs`) para juntar os deltas que vêm atrás.
    # Lida como `Listener.CHAT_COALESCE`: os testes chamam `chat_wait` com outro objeto no lugar do listener.
    CHAT_COALESCE = 0.06

    def chat_payload(self, document: dict[str, object], since: str, agent: str) -> dict[str, object]:
        """O webview desenha por blocos. Com a revisão que ele mostra, vai só o sufixo que mudou.

        Dos campos do topo (`TOP_FIELDS`) vão só os que mudaram depois dessa revisão; o ausente vale o que o cliente tem.
        """
        runs = self.chat_runs
        if runs is None or "blocks" not in document:
            return document
        out = dict(document)
        out.pop("threadHtml", None)
        patch = runs.patch(agent, since) if since else None
        if patch is not None:
            out.pop("blocks", None)
            out["patch"] = patch
            reader = getattr(runs, "stale_fields", None)
            stale = reader(agent, since) if reader is not None else None
            if stale is not None:
                for field in TOP_FIELDS:
                    if field not in stale:
                        out.pop(field, None)
        return out

    def chat_wait(self, since: str, agent: str, wait: bool) -> dict[str, object]:
        """Long-poll: com o cliente em dia, segura até o documento mudar.

        Acorda no aviso da porta (on_delta, mensagens, fim da run), troca de conta/pasta ou
        outra ação — nunca por relógio. Cliente atrasado (revisão diferente) recebe na hora.
        """
        runs = self.chat_runs
        seen = runs.changes.count if runs is not None else 0
        document = self.chat_document()
        if runs is None or not wait or not since or document.get("rev") != since:
            return self.chat_payload(document, since, agent)
        mark = Listener._chat_mark(document)
        deadline = time.monotonic() + self.CHAT_WAIT
        while True:
            remaining = deadline - time.monotonic()
            if remaining > 0 and runs.changes.wait(seen, remaining) != seen:
                # Um delta raramente vem só: a janela junta os seguintes numa montagem e numa resposta.
                time.sleep(max(0.0, min(Listener.CHAT_COALESCE, deadline - time.monotonic())))
            seen = runs.changes.count
            document = self.chat_document()
            if remaining <= 0 or Listener._chat_mark(document) != mark:
                return self.chat_payload(document, since, agent)

    @staticmethod
    def _chat_mark(document: dict[str, object]) -> tuple[object, ...]:
        return (
            document.get("rev"),
            document.get("account"),
            document.get("folder"),
            document.get("focused"),
            document.get("working"),
            document.get("modelsPending"),
        )

    def gallery_document(self) -> dict[str, object]:
        return gallery_view(self.extensions_dir, self.gallery_client, {"action": "load"}, self.gallery_home)

    def gallery_act(self, action: dict[str, object]) -> dict[str, object]:
        return gallery_view(self.extensions_dir, self.gallery_client, action, self.gallery_home)

    def _hidden(self) -> list[str]:
        """Valores que não entram no log nem no modal: segredo, chave e endereço do túnel."""
        hidden: list[str] = []
        secret = self.phone.secret or ""
        if secret:
            hidden.append(secret)
        hidden.extend(key for key in secrets_in(self.keys.path) if key)
        if self.credential:
            hidden.append(self.credential)
        address = self.tunnel.view().address
        if address:
            hidden.append(address)
        return hidden

    def logs_document(self) -> dict[str, object]:
        hidden = self._hidden()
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
            home_port=self.home_port,
        )
        self._sources_changed()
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
        from workspace_agent.accounts.keys import load_gate

        record = load_gate(self.keys.path, self.keys.account).record
        if record is None:
            self.keys.gate.forget()
            return
        self.keys.gate.remember(record.name, record.email)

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

    def _load_models(self) -> None:
        secret = self._cursor_key()
        if secret is None:
            self._models = []
            return
        try:
            listed = self.list_models(secret)  # type: ignore[operator]
        except Exception:
            listed = None
        self._models = listed if listed is not None else []
        self._sources_changed()
        if listed is not None and self.on_models is not None:
            try:
                self.on_models(listed)
            except OSError:
                pass

    def _sources_changed(self) -> None:
        """Modelos, skills ou MCP mudaram: o chat relê as fontes na próxima montagem, sem esperar o prazo do cache."""
        invalidate = getattr(getattr(self, "chat_runs", None), "invalidate_sources", None)
        if invalidate is not None:
            invalidate()

    def _cursor_key(self) -> str | None:
        """A chave que vai a `api.cursor.com`: só a de conta do Cursor, nunca a de outro provedor."""
        account = self.keys.account
        if account is not None:
            found = account_of(self.keys.path, account)
            if found is None or found.provider != "cursor":
                return None
        return read_platform_key(self.keys.path, account)

    def models_now(self) -> list[ModelOption]:
        """A lista do espaço já, sem esperar a janela: confere a escolha do celular num chat novo."""
        if self._models is None:
            self._load_models()
        return list(self._models or [])

    def _remember(self, text: str, error: bool = False, part: str = "Processo") -> None:
        self.journal.record(text, error=error, part=part)

    def _handler(self) -> type[BaseHTTPRequestHandler]:
        listener = self

        class _Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def _allowed(self, parsed: object) -> bool:
                header = self.headers.get("Authorization", "")
                path = getattr(parsed, "path", "")
                query = getattr(parsed, "query", "")
                if credential_accepted(listener.credential, header, path, query):
                    return True
                length = int(self.headers.get("Content-Length", "0") or "0")
                if length > 0:
                    self.rfile.read(length)
                self._send(REFUSED_BODY, "text/plain; charset=utf-8", 401)
                return False

            def _phone(self, parsed: object) -> None:
                """`/celular/<rota>`: a rota do celular que o guia encaminhou, com a credencial deste runtime."""
                length = int(self.headers.get("Content-Length", "0") or "0")
                raw = self.rfile.read(length) if length > 0 else b""
                touch = listener.on_phone
                if touch is not None:
                    touch()
                path = getattr(parsed, "path", "")[len("/celular"):] or "/"
                routes = listener.phone_routes
                routed = routes.route(self.command, path, raw, getattr(parsed, "query", "")) if routes is not None else None
                if routed is None:
                    # O guia já responde 204 à rota desconhecida e não a encaminha; aqui ela não existe.
                    self.send_error(404)
                    return
                status, text, content_type = routed
                self._send(text.encode("utf-8"), content_type, status)

            def do_GET(self) -> None:
                parsed = urlparse(self.path)
                if not self._allowed(parsed):
                    return
                if parsed.path == "/celular" or parsed.path.startswith("/celular/"):
                    self._phone(parsed)
                    return
                if parsed.path == "/editor/chat":
                    query = parse_qs(parsed.query)
                    wait = query.get("wait", [""])[0] in {"1", "true", "yes"}
                    document = listener.chat_wait(
                        query.get("rev", [""])[0],
                        query.get("agent", [""])[0],
                        wait,
                    )
                    body = json.dumps(document, ensure_ascii=False).encode("utf-8")
                    self._send(body, "application/json; charset=utf-8")
                    return
                if parsed.path == "/extensao":
                    reader = listener.read_extension
                    answer = reader() if reader is not None else {"state": "missing", "version": ""}
                    self._send(json.dumps(answer).encode("utf-8"), "application/json; charset=utf-8")
                    return
                if parsed.path == "/editor/conversas" and listener.read_conversations is not None:
                    body = json.dumps({"conversations": listener.read_conversations()}, ensure_ascii=False).encode("utf-8")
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
                if parsed.path == "/espaco":
                    found = listener.editor_settings.space
                    body = json.dumps(dict(found) if found is not None else {}, ensure_ascii=False).encode("utf-8")
                    self._send(body, "application/json; charset=utf-8")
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
                if parsed.path != "/":
                    self.send_error(404)
                    return
                self._send(ROOT_PAGE)

            def do_POST(self) -> None:
                parsed = urlparse(self.path)
                if not self._allowed(parsed):
                    return
                if parsed.path == "/celular" or parsed.path.startswith("/celular/"):
                    self._phone(parsed)
                    return
                if parsed.path == "/controle/janela":
                    length = int(self.headers.get("Content-Length", "0") or "0")
                    if length > 0:
                        self.rfile.read(length)
                    window = listener.on_window
                    answer = window() if window is not None else {"opened": False, "window": False}
                    self._send(json.dumps(answer).encode("utf-8"), "application/json; charset=utf-8")
                    return
                if parsed.path == "/controle/celular":
                    length = int(self.headers.get("Content-Length", "0") or "0")
                    if length > 0:
                        self.rfile.read(length)
                    check = listener.on_phone_check
                    answer = check() if check is not None else {"stopped": False, "reason": ""}
                    self._send(json.dumps(answer).encode("utf-8"), "application/json; charset=utf-8")
                    if answer.get("stopped") and listener.on_close is not None:
                        listener.on_close()
                    return
                if parsed.path == "/extensao":
                    length = int(self.headers.get("Content-Length", "0") or "0")
                    raw = self.rfile.read(length) if length > 0 else b""
                    try:
                        action = json.loads(raw.decode("utf-8"))
                    except (UnicodeError, json.JSONDecodeError):
                        action = {}
                    retry = listener.on_extension
                    if not isinstance(action, dict) or action.get("action") != "retry" or retry is None:
                        self._send(json.dumps({"state": "missing", "version": ""}).encode("utf-8"), "application/json; charset=utf-8", 400)
                        return
                    self._send(json.dumps(retry()).encode("utf-8"), "application/json; charset=utf-8")
                    return
                if parsed.path == "/aplicativo/fechar":
                    self._send(b"", "text/plain; charset=utf-8", 204)
                    closer = listener.on_close
                    if closer is not None:
                        closer()
                    return
                if parsed.path == "/espaco/recarregar":
                    reload = listener.on_reload
                    applied = bool(reload()) if reload is not None else False
                    body = json.dumps({"applied": applied}).encode("utf-8")
                    self._send(body, "application/json; charset=utf-8")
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
                    query = parse_qs(parsed.query)
                    document = listener.chat_payload(
                        listener.chat_act(action),
                        query.get("rev", [""])[0],
                        query.get("agent", [""])[0],
                    )
                    body = json.dumps(document, ensure_ascii=False).encode("utf-8")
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
                    from workspace_agent.space.speech import transcribe_request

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
                    self._send(body, "application/json; charset=utf-8")
                    return
                self.send_error(404)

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
