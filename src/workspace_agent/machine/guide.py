"""O guia: um processo por máquina, sem janela, dono da escuta da casa, do segredo do celular e do túnel.

`python -m workspace_agent.guia` sobe o guia; com `--garantir`, só confere se ele está no ar e o sobe
se não estiver. O guia responde `GET /pastas`, `GET /conversas` e `/modelos` sem subir runtime. As
outras rotas do celular vão ao runtime do espaço, em `127.0.0.1`, com a credencial interna dele no
lugar do segredo do celular. O espaço fechado sobe sem janela. O guia não lê `accounts.json`.
"""

from __future__ import annotations

import http.client
import json
import os
import signal
import subprocess
import sys
import threading
import time
from collections.abc import Callable
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlparse

from workspace_agent.core import retention, spaces
from workspace_agent.machine import migration
from workspace_agent.network.api_log import ALL_SPACES, CLAUDE, CURSOR, ROUTES, TEST_HEADER, ApiLog, route_of
from workspace_agent.claude.extension_account import CONFIG_ROOT
from workspace_agent.claude.extension_sessions import scrub
from workspace_agent.core.copy_store import adopted_key_path, data_home, read_conversations
from workspace_agent.core.domain import RETIRED_NOTE, Space, is_extension, is_retired
from workspace_agent.space.settings.texts import CLOUDFLARED_ASK, CLOUDFLARED_COPY
from workspace_agent.space.http import (
    _AGENT,
    _PERMISSION,
    _QUESTION,
    _RUN,
    _RUN_CANCEL,
    BAD_REQUEST,
    HOME_PORT,
    NO_KEY,
    PHONE_MODEL_FIELD,
    REFUSED_BODY,
    SPACE_FIELD,
    HomeListener,
    _hide,
    credential_accepted,
    lan_ipv4,
)
from workspace_agent.network.house_tls import HouseTls, load_house_tls
from workspace_agent.core.journal import Journal
from workspace_agent.agent.models import (
    MODEL_LIST,
    ModelChoice,
    ModelOption,
    choice_from_body,
    describe,
    models_document,
    options_from_document,
    read_model_list,
    unite_models,
)
from workspace_agent.network.phone import Phone, load_phone
from workspace_agent.core.spaces import SpaceLock
from workspace_agent.network.reach import reachable
from workspace_agent.network.tunnel import Opener, Reach, Tunnel, open_cloudflared

GUIDE_LOCK = "guia.lock"
GUIDE_FILE = spaces.GUIDE_FILE
GUIDE_CREDENTIAL = "guia-credencial.json"
PHONE_FILE = "phone-secret.json"
# Lido na hora de subir: os testes trocam por `127.0.0.1` e porta 0.
HOME_BIND: tuple[str, int] = ("0.0.0.0", HOME_PORT)
HOME_BUSY = "A porta 8765 está ocupada por outro programa."
NO_HOME = "O endereço da casa não está disponível."
SECRET_HINT = "O segredo vale para todos os espaços. Ele não é a chave da plataforma."
START_LIMIT = 10.0
TIDY_EVERY = 6 * 3600.0
# Dias sem atividade; 0 guarda sempre.
RETENTION_CHOICES = (0, 7, 15, 30, 60, 90)
FORWARD_TIMEOUT = 30.0
# Menor que o prazo do `GuideLink`, para a falha voltar com texto.
TEST_TIMEOUT = 8.0
NOT_LISTED = "Essa pasta não está na lista."
NO_RUN = "Essa run não existe."
RUN_FAILED = "A run não começou."
SPACE_FAILED = "O espaço não respondeu."
NO_MODELS = "A lista de modelos não veio."
NOT_IN_LIST = "Esse modelo não está na lista."
AUTOSTART_FILE = "workspace-agent-guia.desktop"
TEXT = "text/plain; charset=utf-8"
JSON = "application/json"

Reply = tuple[int, str, str]
Spawn = Callable[[str], object]


class GuideBusy(Exception):
    """Outro guia já segura `guia.lock`."""


def _described(item: dict[str, object]) -> dict[str, object]:
    """O que a lista do celular mostra além do estado. O que não veio fica de fora."""
    found: dict[str, object] = {}
    for key in ("title", "updatedAt"):
        value = item.get(key)
        if isinstance(value, str) and value.strip():
            found[key] = scrub(" ".join(value.split()))
    if isinstance(item.get("open"), bool):
        found["open"] = item["open"]
    return found


def _text(status: int, body: str) -> Reply:
    return status, body, TEXT


def _json(status: int, payload: dict[str, object]) -> Reply:
    return status, json.dumps(payload, ensure_ascii=False), JSON


def _source_root() -> str:
    return str(Path(__file__).resolve().parents[2])


def _child_env() -> dict[str, str]:
    env = dict(os.environ)
    source = _source_root()
    current = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = source if not current else f"{source}{os.pathsep}{current}"
    for name in ("WORKSPACE_AGENT_LISTENER", "WORKSPACE_AGENT_CREDENTIAL", "WORKSPACE_AGENT_ESPACO", "WORKSPACE_AGENT_JOINED"):
        env.pop(name, None)
    return env


def spawn_runtime(space_id: str) -> object:
    """O runtime do espaço sem janela, desligado do guia: `--espaco <id> --sem-janela`."""
    return subprocess.Popen(
        [sys.executable, "-m", "workspace_agent", "--espaco", space_id, "--sem-janela"],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
        env=_child_env(),
    )


def spawn_guide() -> object:
    """O guia num processo próprio, desligado de quem o subiu."""
    return subprocess.Popen(
        [sys.executable, "-m", "workspace_agent.guia"],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
        env=_child_env(),
    )


# --- arquivos do guia ------------------------------------------------------------------------------


def _read_json(path: Path) -> dict[str, object]:
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError):
        return {}
    return data if isinstance(data, dict) else {}


def _write_json(path: Path, payload: dict[str, object]) -> None:
    spaces._atomic(path, (json.dumps(payload, ensure_ascii=False) + "\n").encode("utf-8"), 0o600)


def read_app_version(root: Path) -> str:
    """A versão do último app que conectou, para a página Atualizações."""
    found = _read_json(root / GUIDE_FILE).get("app")
    return found if isinstance(found, str) else ""


def read_phone_choice(root: Path) -> ModelChoice | None:
    """A escolha de modelo do celular, gravada em `guia.json`. `None` se o celular nunca escolheu."""
    raw = _read_json(root / GUIDE_FILE).get("modelo")
    if not isinstance(raw, dict) or not isinstance(raw.get("id"), str):
        return None
    if raw["id"].strip() in {"", "auto"}:
        return ModelChoice(None, ())
    params = tuple(
        (item["id"], item["value"])
        for item in raw.get("params") or []
        if isinstance(item, dict) and isinstance(item.get("id"), str) and isinstance(item.get("value"), str)
    )
    return ModelChoice(raw["id"].strip(), params)


def guide_info(root: Path | None = None, timeout: float = 1.0) -> dict[str, object] | None:
    """O guia no ar: a porta de controle e a credencial, se ele responde. `None` sem guia."""
    machine = root if root is not None else data_home()
    stored = _read_json(machine / GUIDE_FILE)
    credential = _read_json(machine / GUIDE_CREDENTIAL).get("credential")
    port = stored.get("port")
    if not isinstance(port, int) or not isinstance(credential, str) or not credential:
        return None
    try:
        status, _body = _request(port, "GET", "/guia", credential, b"", timeout)
    except (OSError, http.client.HTTPException):
        return None
    if status != 200:
        return None
    return {**stored, "credential": credential}


def ensure_guide(
    root: Path | None = None,
    *,
    spawn: Callable[[], object] | None = None,
    wait: float = 5.0,
    sleep: Callable[[float], None] = time.sleep,
    clock: Callable[[], float] = time.monotonic,
) -> dict[str, object] | None:
    """Sobe o guia se ele não responde e espera ele responder. Dois guias não sobem: o lock decide."""
    machine = root if root is not None else data_home()
    found = guide_info(machine)
    if found is not None:
        return found
    starter = spawn if spawn is not None else spawn_guide
    try:
        starter()
    except Exception:
        return None
    deadline = clock() + wait
    while True:
        found = guide_info(machine)
        if found is not None:
            return found
        if clock() >= deadline:
            return None
        sleep(0.1)


def _request(port: int, method: str, target: str, credential: str, body: bytes, timeout: float) -> tuple[int, bytes]:
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=timeout)
    try:
        headers = {"Authorization": f"Bearer {credential}", "Connection": "close"}
        if method == "POST":
            headers["Content-Type"] = "application/json"
            headers["Content-Length"] = str(len(body))
        connection.request(method, target, body=body if method == "POST" else None, headers=headers)
        response = connection.getresponse()
        return response.status, response.read()
    finally:
        connection.close()


TUNNEL_TIMEOUT = 30.0


class GuideLink:
    """O Início fala com o guia pela porta de controle, com a credencial do guia."""

    def __init__(self, root: Path | None = None, timeout: float = 10.0) -> None:
        self.root = root if root is not None else data_home()
        self.timeout = timeout

    def _call(
        self, method: str, path: str, payload: dict[str, object] | None = None, timeout: float | None = None
    ) -> dict[str, object] | None:
        found = guide_info(self.root)
        if found is None:
            return None
        body = json.dumps(payload or {}, ensure_ascii=False).encode("utf-8") if method == "POST" else b""
        try:
            status, raw = _request(int(found["port"]), method, path, str(found["credential"]), body, timeout or self.timeout)  # type: ignore[arg-type]
            data = json.loads(raw.decode("utf-8")) if status == 200 else None
        except (OSError, http.client.HTTPException, UnicodeError, json.JSONDecodeError, ValueError):
            return None
        return data if isinstance(data, dict) else None

    def document(self) -> dict[str, object] | None:
        return self._call("GET", "/guia/celular")

    def act(self, action: dict[str, object]) -> dict[str, object] | None:
        # Ligar espera o cloudflared por até 20 s.
        limit = max(self.timeout, TUNNEL_TIMEOUT) if action.get("action") == "tunnelOn" else None
        return self._call("POST", "/guia/celular", action, limit)

    def logs(self) -> dict[str, object] | None:
        return self._call("GET", "/guia/logs")

    def api(self) -> dict[str, object] | None:
        return self._call("GET", "/guia/api")

    def api_act(self, action: dict[str, object]) -> dict[str, object] | None:
        return self._call("POST", "/guia/api", action)


# --- autostart (Subir com a sessão) ----------------------------------------------------------------


def autostart_path() -> Path:
    base = os.environ.get("XDG_CONFIG_HOME")
    return (Path(base) if base else Path.home() / ".config") / "autostart" / AUTOSTART_FILE


def _autostart_entry(script: Path) -> str:
    command = f'"{script}" --guia' if any(char.isspace() for char in str(script)) else f"{script} --guia"
    return (
        "[Desktop Entry]\n"
        "Type=Application\n"
        "Name=workspace-agent (guia)\n"
        "Comment=Sobe o guia do workspace-agent com a sessão, para o celular alcançar os espaços\n"
        f"Exec={command}\n"
        "Terminal=false\n"
        "NoDisplay=true\n"
        "X-GNOME-Autostart-enabled=true\n"
    )


# --- os runtimes dos espaços vistos pelo guia ------------------------------------------------------


class Runtimes:
    """`runtime.json` de cada espaço, o encaminhamento em `127.0.0.1` e a subida sem janela."""

    def __init__(
        self,
        root: Path,
        spawn: Spawn,
        *,
        start_limit: float = START_LIMIT,
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], float] = time.monotonic,
        timeout: float = FORWARD_TIMEOUT,
    ) -> None:
        self.root = root
        self.spawn = spawn
        self.start_limit = start_limit
        self.sleep = sleep
        self.clock = clock
        self.timeout = timeout
        self._starting: dict[str, threading.Lock] = {}
        self._guard = threading.Lock()

    def info(self, space_id: str) -> dict[str, object] | None:
        try:
            stored = spaces.read_runtime(spaces.space_dir(self.root, space_id) / spaces.RUNTIME_FILE)
        except ValueError:
            return None
        if stored is None or not isinstance(stored.get("port"), int) or not isinstance(stored.get("credential"), str):
            return None
        return stored

    def _answers(self, stored: dict[str, object]) -> bool:
        try:
            status, _body = _request(int(stored["port"]), "GET", "/espaco", str(stored["credential"]), b"", 1.0)  # type: ignore[arg-type]
        except (OSError, http.client.HTTPException):
            return False
        return status == 200

    def _lock_for(self, space_id: str) -> threading.Lock:
        with self._guard:
            return self._starting.setdefault(space_id, threading.Lock())

    def ensure(self, space_id: str) -> dict[str, object] | None:
        """O runtime no ar; se não está, sobe sem janela e espera até `start_limit`. `None` se não subiu."""
        stored = self.info(space_id)
        if stored is not None and self._answers(stored):
            return stored
        with self._lock_for(space_id):
            stored = self.info(space_id)
            if stored is not None and self._answers(stored):
                return stored
            deadline = self.clock() + self.start_limit
            child: object | None = None
            spawned = 0
            while True:
                stored = self.info(space_id)
                if stored is not None and self._answers(stored):
                    return stored
                poll = getattr(child, "poll", None)
                # Um segundo processo só se o primeiro já saiu (o runtime velho ainda encerrava).
                if spawned == 0 or (spawned < 2 and callable(poll) and poll() is not None):
                    spawned += 1
                    try:
                        child = self.spawn(space_id)
                    except Exception:
                        child = None
                if self.clock() >= deadline:
                    return None
                self.sleep(0.05)

    def forward(
        self,
        space_id: str,
        method: str,
        path: str,
        query: str = "",
        body: bytes = b"",
        *,
        ensure: bool = True,
    ) -> Reply | None:
        """O pedido do celular em `/celular/<rota>` do runtime, com a credencial dele. `None` se não alcançou."""
        stored = self.ensure(space_id) if ensure else self.info(space_id)
        if stored is None:
            return None
        target = "/celular" + path + (f"?{query}" if query else "")
        connection = http.client.HTTPConnection("127.0.0.1", int(stored["port"]), timeout=self.timeout)  # type: ignore[arg-type]
        try:
            headers = {"Authorization": f"Bearer {stored['credential']}", "Connection": "close"}
            if method == "POST":
                headers["Content-Type"] = "application/json"
                headers["Content-Length"] = str(len(body))
            connection.request(method, target, body=body if method == "POST" else None, headers=headers)
            response = connection.getresponse()
            raw = response.read()
            return response.status, raw.decode("utf-8", "replace"), response.getheader("Content-Type") or TEXT
        except (OSError, http.client.HTTPException):
            return None
        finally:
            connection.close()


# --- as rotas do celular no guia -------------------------------------------------------------------


class GuideRoutes:
    """O contrato do celular de hoje, com os espaços no lugar das pastas."""

    def __init__(self, root: Path, runtimes: Runtimes, journal: Journal, state: "GuideState") -> None:
        self.root = root
        self.runtimes = runtimes
        self.journal = journal
        self.state = state
        self._agents: dict[str, str] = {}
        self._lock = threading.Lock()

    def route(self, method: str, path: str, raw: bytes, query: str = "") -> Reply | None:
        if method == "POST" and not _RUN_CANCEL.fullmatch(path) and route_of(method, path) is not None:
            try:
                body = json.loads(raw.decode("utf-8"))
            except (ValueError, RecursionError):
                body = None
            if not isinstance(body, dict):
                return _text(400, BAD_REQUEST)
        if method == "GET" and path == "/pastas":
            return self._folders()
        if method == "GET" and path == "/conversas":
            return self._conversations()
        if method == "GET" and path == "/modelos":
            return self._models()
        if method == "POST" and path == "/modelos":
            return self._choose(raw)
        if method == "GET" and path == "/comandos":
            return self._commands(query)
        if method == "POST" and path == "/runs":
            return self._create(raw)
        if method in {"GET", "POST"} and (match := _QUESTION.fullmatch(path) or _PERMISSION.fullmatch(path)):
            return self._agent(match.group(1), method, path, query, raw, SPACE_FAILED)
        if method == "GET" and (match := _RUN.fullmatch(path)):
            return self._agent(match.group(1), method, path, query, raw, SPACE_FAILED)
        if method == "POST" and (match := _RUN_CANCEL.fullmatch(path)):
            return self._agent(match.group(1), method, path, query, raw, SPACE_FAILED)
        if method == "POST" and (match := _AGENT.fullmatch(path)):
            return self._agent(match.group(1), method, path, query, raw, RUN_FAILED)
        return None

    def _spaces(self) -> list[Space]:
        return spaces.list_spaces(self.root)

    def _visible(self) -> list[Space]:
        """O que o celular vê: o espaço descontinuado não entra nas listas."""
        return [item for item in self._spaces() if not is_retired(item.provider)]

    def _named(self, name: str) -> Space | None:
        cleaned = name.strip()
        if not cleaned:
            return None
        return next((item for item in self._spaces() if item.name == cleaned), None)

    def _folders(self) -> Reply:
        return _json(200, {"folders": [{"name": item.name, "path": item.main.path, **self._can_send(item)} for item in self._visible()]})

    def _can_send(self, space: Space) -> dict[str, object]:
        """Só no espaço Claude: falso com «Claude pelo celular» desligado, e o app mostra só a leitura."""
        return {"canSend": spaces.claude_phone_on(self.root)} if is_extension(space.provider) else {}

    def _space_conversations(self, space: Space) -> list[dict[str, object]]:
        """O runtime no ar responde pelo quadro dele; o espaço fechado, pelo `conversations.json`.

        O espaço com extensão não tem `conversations.json`: as sessões estão no disco da conta, e só o runtime as lê.
        Com o espaço fechado o guia sobe o runtime sem janela, como já faz em `POST /runs`.
        """
        extension = is_extension(space.provider)
        # Do descontinuado só se lê o índice, para as rotas de um agente dele responderem 409.
        if not is_retired(space.provider) and (extension or self.runtimes.info(space.id) is not None):
            reply = self.runtimes.forward(space.id, "GET", "/conversas", ensure=extension)
            if reply is not None and reply[0] == 200:
                try:
                    listed = json.loads(reply[1]).get("conversations")
                except (json.JSONDecodeError, AttributeError):
                    listed = None
                if isinstance(listed, list):
                    return [item for item in listed if isinstance(item, dict)]
        found: list[dict[str, object]] = []
        for item in read_conversations(spaces.space_dir(self.root, space.id) / "conversations.json", threads=False):
            agent = item.get("agentId")
            if not isinstance(agent, str) or not agent or agent.startswith("draft-"):
                continue
            run = item.get("runId") if isinstance(item.get("runId"), str) and item.get("runId") else agent
            status = item.get("status") if isinstance(item.get("status"), str) else "finished"
            # Sem runtime no ar, nada está em curso. Quando o runtime sobe, `Runs.restore` marca a run com `offset` «a
            # reanexar» e `Runs.reattach` diz o estado real; aqui, sem ele, `running` vira `finished`.
            found.append({"agentId": agent, "runId": run, "status": "finished" if status == "running" else status})
        return found

    def _collect(self) -> list[tuple[Space, list[dict[str, object]]]]:
        collected = [(space, self._space_conversations(space)) for space in self._spaces()]
        with self._lock:
            for space, listed in collected:
                for item in listed:
                    agent = item.get("agentId")
                    if isinstance(agent, str) and agent:
                        self._agents[agent] = space.id
        return collected

    def _details(self, space: Space, listed: list[dict[str, object]]) -> dict[str, dict[str, object]]:
        """Título, hora e se a aba está aberta, das conversas do Cursor. Sem janela, nenhuma está."""
        folder = spaces.space_dir(self.root, space.id)
        stored = {str(item.get("agentId")): item for item in read_conversations(folder / "conversations.json", threads=False)}
        info = self.runtimes.info(space.id)
        window = info is not None and info.get("window") is not False
        found: dict[str, dict[str, object]] = {}
        for item in listed:
            agent = str(item.get("agentId"))
            # Um runtime de antes desta versão não manda título nem aba: vale o que ele gravou.
            merged = {**stored.get(agent, {}), **item}
            moment = retention.last_activity(folder, merged)
            if moment is not None:
                merged["updatedAt"] = moment.isoformat(timespec="seconds")
            found[agent] = {**_described(merged), "open": window and merged.get("open") is not False}
        return found

    def old_conversations(self, days: int) -> int:
        """Quantas conversas, do Cursor e do Claude, já passam do prazo."""
        limit = datetime.now(timezone.utc) - timedelta(days=days)
        count = 0
        for item in json.loads(self._conversations()[1])["conversations"]:
            try:
                count += item.get("status") != "running" and datetime.fromisoformat(item["updatedAt"]) < limit
            except (KeyError, TypeError, ValueError):
                continue
        return count

    def _conversations(self) -> Reply:
        rows: list[dict[str, object]] = []
        for space, listed in self._collect():
            if is_retired(space.provider):
                continue
            details = {} if is_extension(space.provider) else self._details(space, listed)
            for item in listed:
                rows.append(
                    {
                        "agentId": item.get("agentId"),
                        "runId": item.get("runId"),
                        "folder": space.name,
                        "status": item.get("status"),
                        **(details.get(str(item.get("agentId"))) or _described(item)),
                    }
                )
        return _json(200, {"conversations": rows})

    def _commands(self, query: str) -> Reply:
        name = parse_qs(query).get("pasta", [""])[0]
        space = self._named(name)
        if space is None:
            return _text(404, NOT_LISTED)
        if is_retired(space.provider):
            return _text(409, RETIRED_NOTE)
        forwarded = urlencode({"pasta": name, "espaco": space.id})
        reply = self.runtimes.forward(space.id, "GET", "/comandos", forwarded)
        return reply if reply is not None else _text(502, SPACE_FAILED)

    def _create(self, raw: bytes) -> Reply:
        try:
            payload = json.loads(raw.decode("utf-8"))
        except (UnicodeError, json.JSONDecodeError):
            payload = {}
        if not isinstance(payload, dict):
            payload = {}
        folder = payload.get("folder") if isinstance(payload.get("folder"), str) else ""
        space = self._named(folder)  # type: ignore[arg-type]
        if space is None:
            return _text(404, NOT_LISTED)
        if is_retired(space.provider):
            return _text(409, RETIRED_NOTE)
        payload[SPACE_FIELD] = space.id
        payload.pop(PHONE_MODEL_FIELD, None)
        choice = self.state.phone_choice()
        if choice is not None:
            payload[PHONE_MODEL_FIELD] = choice.for_run()
        reply = self.runtimes.forward(space.id, "POST", "/runs", body=json.dumps(payload, ensure_ascii=False).encode("utf-8"))
        if reply is None:
            return _text(502, RUN_FAILED)
        if reply[0] == 201:
            try:
                agent = json.loads(reply[1]).get("agentId")
            except (json.JSONDecodeError, AttributeError):
                agent = None
            if isinstance(agent, str) and agent:
                with self._lock:
                    self._agents[agent] = space.id
        return reply

    def _owner(self, agent: str) -> Space | None:
        with self._lock:
            found = self._agents.get(agent)
        space = spaces.read_space(self.root, found) if found is not None else None
        if space is not None:
            return space
        # O índice pode estar velho: relê as conversas antes do 404.
        self._collect()
        with self._lock:
            found = self._agents.get(agent)
        return spaces.read_space(self.root, found) if found is not None else None

    def _agent(self, agent: str, method: str, path: str, query: str, raw: bytes, failure: str) -> Reply:
        owner = self._owner(agent)
        if owner is None:
            return _text(404, NO_RUN)
        if is_retired(owner.provider):
            return _text(409, RETIRED_NOTE)
        reply = self.runtimes.forward(owner.id, method, path, query, raw)
        return reply if reply is not None else _text(502, failure)

    # Página API do Início

    def space_label(self, method: str, path: str, raw: bytes, query: str) -> str:
        """O espaço de um pedido já respondido, pelo cadastro: nome que não existe não aparece."""
        if path in {"/pastas", "/conversas", "/modelos"}:
            return ALL_SPACES
        if path == "/comandos":
            space = self._named(parse_qs(query).get("pasta", [""])[0])
        elif path == "/runs":
            try:
                folder = json.loads(raw.decode("utf-8")).get("folder")
            except (UnicodeError, json.JSONDecodeError, AttributeError):
                folder = None
            space = self._named(folder) if isinstance(folder, str) else None
        else:
            with self._lock:
                found = self._agents.get(path.split("/")[2] if path.count("/") >= 2 else "")
            space = spaces.read_space(self.root, found) if found is not None else None
        return space.name if space is not None else ""

    def agent_labels(self) -> dict[str, str]:
        """O agente de cada espaço, pelo nome. O descontinuado e o nome igual a «todos» ficam sem."""
        return {item.name: CLAUDE if is_extension(item.provider) else CURSOR for item in self._visible() if item.name != ALL_SPACES}

    def _on_air(self, space: Space) -> bool:
        stored = self.runtimes.info(space.id)
        return stored is not None and self.runtimes._answers(stored)

    def test_target(self, path: str) -> tuple[str, str]:
        """O alvo do teste, ou por que ele não corre. O teste nunca sobe o runtime de um espaço fechado."""
        visible = self._visible()
        if path == "/conversas":
            closed = next((item for item in visible if is_extension(item.provider) and not self._on_air(item)), None)
            if closed is not None:
                return "", f"Este teste abriria o espaço {closed.name} sem janela. Abra o espaço antes."
        if path == "/modelos" and not self._stored_lists():
            return "", "Nenhum espaço leu a lista de modelos ainda. Abra um espaço do Cursor antes."
        if path == "/comandos":
            opened = next((item for item in visible if self._on_air(item)), None)
            if opened is None:
                return "", "Nenhum espaço está aberto. Este teste abriria um sem janela."
            return f"{path}?{urlencode({'pasta': opened.name})}", ""
        return path, ""

    # Modelos (D11): a lista unida dos espaços e a escolha do celular, sem mexer no `model.json` deles.

    def _stored_lists(self) -> list[list[ModelOption]]:
        found: list[list[ModelOption]] = []
        for space in self._visible():
            listed = read_model_list(spaces.space_dir(self.root, space.id) / MODEL_LIST)
            if listed is not None:
                found.append(listed)
        return found

    def _united(self) -> tuple[list[ModelOption] | None, bool, Reply | None]:
        """A lista unida e se ela falhou. Sem lista guardada, pede ao primeiro espaço com conta, sem janela."""
        stored = self._stored_lists()
        if stored:
            return unite_models(stored), False, None
        failure: Reply | None = None
        for space in self._visible():
            # O espaço com extensão não tem modelos: não vale subir o runtime dele só para ouvir o 409.
            if not space.account or is_extension(space.provider):
                continue
            reply = self.runtimes.forward(space.id, "GET", "/modelos")
            if reply is None:
                failure = failure or _text(502, NO_MODELS)
                continue
            if reply[0] == 409:
                continue
            if reply[0] != 200:
                failure = failure or _text(502, NO_MODELS)
                continue
            try:
                document = json.loads(reply[1])
            except json.JSONDecodeError:
                failure = failure or _text(502, NO_MODELS)
                continue
            if not isinstance(document, dict):
                continue
            if document.get("failed") is True:
                # A conta não devolveu a lista: a resposta de hoje, com `failed`.
                return [], True, None
            return options_from_document(document.get("models") or []), False, None
        return None, False, failure or _text(409, NO_KEY)

    def _models(self) -> Reply:
        listed, failed, failure = self._united()
        if listed is None:
            return failure or _text(409, NO_KEY)
        choice = self.state.phone_choice() or ModelChoice(None, ())
        document = models_document(listed, choice, failed)
        return 200, json.dumps(document, ensure_ascii=False), "application/json; charset=utf-8"

    def _choose(self, raw: bytes) -> Reply:
        listed, failed, failure = self._united()
        if listed is None:
            return failure or _text(409, NO_KEY)
        if failed:
            return _text(502, NO_MODELS)
        try:
            data = json.loads(raw.decode("utf-8"))
        except (UnicodeError, json.JSONDecodeError):
            data = None
        picked = choice_from_body(data, listed)
        if picked is None:
            self.journal.record(f"Modelo do celular recusado. Retorno 400: {NOT_IN_LIST}", error=True, part="Celular")
            return _text(400, NOT_IN_LIST)
        # A escolha do celular fica no guia: o `model.json` dos espaços é do editor.
        self.state.save_phone_choice(picked)
        self.journal.record(f"Modelo do celular definido: {describe(picked, listed)}.", part="Celular")
        return 200, json.dumps({"id": picked.model_id or "auto"}, ensure_ascii=False), "application/json; charset=utf-8"


class GuideState:
    """`guia.json`: pid, porta de controle, porta da casa e a escolha de modelo do celular."""

    def __init__(self, root: Path) -> None:
        self.path = root / GUIDE_FILE
        self._wifi_locked: bool | None = None
        self._app = ""
        self._lock = threading.Lock()

    def update(self, **fields: object) -> None:
        with self._lock:
            current = _read_json(self.path)
            for key, value in fields.items():
                if value is None:
                    current.pop(key, None)
                else:
                    current[key] = value
            _write_json(self.path, current)

    def wifi_locked(self) -> bool:
        if self._wifi_locked is None:
            self._wifi_locked = _read_json(self.path).get("wifiCifrado") is True
        return self._wifi_locked

    def lock_wifi(self, on: bool) -> None:
        self._wifi_locked = on
        self.update(wifiCifrado=True if on else None)

    def note_app(self, version: str) -> None:
        """A versão do último app a conectar. Só grava quando muda: o app pede a toda hora."""
        if version != self._app:
            self.update(app=version)
            self._app = version

    def phone_choice(self) -> ModelChoice | None:
        return read_phone_choice(self.path.parent)

    def save_phone_choice(self, choice: ModelChoice) -> None:
        self.update(modelo={"id": choice.model_id or "auto", "params": [{"id": key, "value": value} for key, value in choice.params]})


# --- o guia ----------------------------------------------------------------------------------------


class Guide:
    """Lock, arquivos de descoberta, escuta da casa, escuta de controle e túnel."""

    def __init__(
        self,
        root: Path | None = None,
        *,
        home_bind: tuple[str, int] | None = None,
        lan: Callable[[], str | None] | None = None,
        opener: Opener | None = None,
        locate: Callable[[], str | None] | None = None,
        install: Callable[[], str | None] | None = None,
        reach: Reach | None = None,
        spawn: Spawn | None = None,
        start_limit: float = START_LIMIT,
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], float] = time.monotonic,
        script: Path | None = None,
    ) -> None:
        self.root = root if root is not None else data_home()
        self.home_bind = home_bind
        self.lan = lan if lan is not None else lan_ipv4
        self.journal = Journal()
        # Um abridor injetado não publica endereço: só o de verdade precisa da conferência por fora.
        if opener is None and reach is None:
            reach = self._reachable
        self.tunnel = Tunnel(opener if opener is not None else open_cloudflared, locate, install, reach)
        self.tunnel.on_note = lambda text, error=False: self.journal.record(text, error=error, part="Túnel")
        self.state = GuideState(self.root)
        self.runtimes = Runtimes(
            self.root,
            spawn if spawn is not None else spawn_runtime,
            start_limit=start_limit,
            sleep=sleep,
            clock=clock,
        )
        self.routes = GuideRoutes(self.root, self.runtimes, self.journal, self.state)
        self.api = ApiLog()
        self.script = script
        self.phone: Phone = load_phone(self.root / PHONE_FILE)
        self.lock = SpaceLock(self.root / GUIDE_LOCK)
        self.credential = ""
        self.home: HomeListener | None = None
        self.home_busy = False
        self.control: _Control | None = None
        self.stopped = threading.Event()
        self.cloudflared = ""
        self.toast: dict[str, object] | None = None
        self._stop_lock = threading.Lock()
        self._down = False

    # subida e descida

    def start(self) -> "Guide":
        if not self.lock.acquire():
            raise GuideBusy(str(self.root))
        try:
            self.root.mkdir(parents=True, exist_ok=True)
            self._migrate()
            self.credential = spaces.new_credential()
            self.phone.ensure()
            bind = self.home_bind if self.home_bind is not None else HOME_BIND
            try:
                self.home = HomeListener(
                    self.phone,
                    bind,
                    self.routes.route,
                    self.journal,
                    api=self.api,
                    space_label=self.routes.space_label,
                    hidden=self.hidden,
                    tls=self._house_tls(),
                    wifi_locked=self.state.wifi_locked,
                    lock_wifi=self._lock_wifi,
                    note_app=self.state.note_app,
                )
            except OSError:
                # A porta está com outro programa: o guia avisa e continua para o Início.
                self.home = None
                self.home_busy = True
                self.journal.record(HOME_BUSY, error=True, part="Casa")
            else:
                self.home.serve()
            self.control = _Control(self)
            self.control.serve()
            _write_json(self.root / GUIDE_CREDENTIAL, {"credential": self.credential})
            self.state.update(
                pid=os.getpid(),
                port=self.control.port,
                url=f"http://127.0.0.1:{self.control.port}/",
                homePort=self.home.port if self.home is not None else None,
                homeBusy=self.home_busy,
            )
            threading.Thread(target=self._keep_tidy, name="workspace-agent-limpeza", daemon=True).start()
            if self.home is not None:
                self.journal.record("Guia no ar. A escuta da casa atende o celular por todos os espaços.", part="Guia")
        except BaseException:
            self._close_sockets()
            (self.root / GUIDE_CREDENTIAL).unlink(missing_ok=True)
            self.lock.release()
            raise
        return self

    def _set_retention(self, days: object, confirmed: bool) -> dict[str, int] | None:
        """Muda o prazo das conversas. Um prazo que passa a apagar mais pede confirmação, com a conta do que sai."""
        if not isinstance(days, int) or isinstance(days, bool) or days not in RETENTION_CHOICES:
            self.toast = {"text": "Esse prazo não está na lista.", "error": True}
            return None
        before = retention.retention_days(self.root)
        if days == (before or 0):
            return None
        if days and (before is None or days < before) and not confirmed:
            return {"days": days, "count": self.routes.old_conversations(days)}
        self.state.update(conversasDias=days or None)
        for folder in self._claude_accounts():
            retention.set_claude_days(folder, days or None, before)
        if not days:
            self._announce("Limpeza das conversas desligada.", "Conversas")
            return None
        gone = self.tidy_conversations()
        done = f" {gone} apagada{'s' if gone != 1 else ''} agora." if gone else ""
        self._announce(f"Conversas paradas há mais de {days} dias passam a ser apagadas.{done}", "Conversas")
        return None

    def _claude_accounts(self) -> list[Path]:
        accounts = self.root / CONFIG_ROOT
        if not accounts.is_dir() or accounts.is_symlink():
            return []
        return [folder for folder in accounts.iterdir() if folder.is_dir() and not folder.is_symlink()]

    def _keep_tidy(self) -> None:
        """A limpeza das conversas antigas, na subida e a cada 6 horas."""
        while not self._down:
            try:
                self.tidy_conversations()
            except Exception as exc:  # noqa: BLE001 - limpar nunca derruba o guia
                self.journal.record(f"A limpeza das conversas não terminou ({type(exc).__name__}).", error=True, part="Conversas")
            if self.stopped.wait(TIDY_EVERY):
                return

    def tidy_conversations(self) -> int:
        """Apaga as conversas antigas dos espaços fechados. O espaço aberto faz a dele quando sobe."""
        days = retention.retention_days(self.root)
        if days is None:
            return 0
        for folder in self._claude_accounts():
            retention.set_claude_days(folder, days)
        total = 0
        for space in spaces.list_spaces(self.root):
            folder = spaces.space_dir(self.root, space.id)
            if is_extension(space.provider) or not retention.has_old(folder, days):
                continue
            lock = SpaceLock(folder / spaces.LOCK_FILE)
            if not lock.acquire():
                continue
            try:
                total += retention.tidy(folder, days)
            finally:
                lock.release()
        if total:
            self.journal.record(f"Conversas paradas há mais de {days} dias apagadas: {total}.", part="Conversas")
        return total

    def _house_tls(self) -> HouseTls | None:
        try:
            return load_house_tls(self.root)
        except Exception as exc:  # noqa: BLE001
            # O cabo e o túnel continuam. O app novo não manda o segredo pelo Wi-Fi sem cifra.
            self.journal.record(f"O Wi-Fi ficou sem cifra: {type(exc).__name__}.", error=True, part="Casa")
            return None

    def _lock_wifi(self) -> None:
        self.state.lock_wifi(True)
        self.journal.record("O celular conectou com cifra. O Wi-Fi sem cifra deixa de ser atendido.", part="Casa")

    def _migrate(self) -> None:
        """Primeira subida sem `espacos/`: os dados antigos vão para `migracao-<data>/` (D14).

        Uma falha não derruba o guia: o estado em disco é retomável e a próxima subida continua.
        """
        try:
            adopted_key_path(self.root)  # `platform-key.json` vira `accounts.json` antes de qualquer mudança
            migration.migrate(self.root)
        except Exception as exc:  # noqa: BLE001
            self.journal.record(f"A migração dos dados antigos não terminou ({exc}). Ela continua na próxima subida.", error=True, part="Guia")

    def _close_sockets(self) -> None:
        if self.home is not None:
            self.home.close()
        if self.control is not None:
            self.control.close()

    def stop(self) -> None:
        """Encerrar o guia: a escuta da casa e o túnel fecham. Os runtimes dos espaços continuam."""
        with self._stop_lock:
            if self._down:
                return
            self._down = True
        try:
            self.tunnel.disconnect()
            self._close_sockets()
            self.state.update(pid=None, port=None, url=None, homePort=None, homeBusy=None)
            (self.root / GUIDE_CREDENTIAL).unlink(missing_ok=True)
        finally:
            self.lock.release()
            self.stopped.set()

    # seção Celular do Início

    def address(self) -> str:
        if self.home is None:
            return ""
        try:
            host = self.lan()
        except OSError:
            host = None
        return f"{host}:{self.home.port}" if host else ""

    def _reachable(self, address: str) -> bool:
        home = self.home
        return home is not None and reachable(address, home.ready_token)

    def _cloudflared_state(self) -> str:
        if self.cloudflared in {"installing", "failed"}:
            return self.cloudflared
        installed = self.tunnel.view().installed
        if installed is None:
            return "unknown"
        return "present" if installed else "missing"

    def celular_document(self) -> dict[str, object]:
        view = self.tunnel.view()
        address = self.address()
        toast = self.toast
        self.toast = None
        return {
            "guide": True,
            "address": address,
            "homePort": self.home.port if self.home is not None else None,
            "homeBusy": self.home_busy,
            "homeText": HOME_BUSY if self.home_busy else ("" if address else NO_HOME),
            "secret": self.phone.ensure(),
            "secretHint": SECRET_HINT,
            "tunnel": "on" if view.address else "off",
            "tunnelAddress": view.address or "",
            "tunnelDown": view.down,
            "tunnelReady": view.ready,
            "tunnelLate": view.late,
            "cloudflared": self._cloudflared_state(),
            "cloudflaredAsk": CLOUDFLARED_ASK,
            "cloudflaredText": CLOUDFLARED_COPY,
            "autostart": autostart_path().is_file(),
            "claudePhone": spaces.claude_phone_on(self.root),
            "retention": retention.retention_days(self.root) or 0,
            "toast": toast,
        }

    def _announce(self, text: str, part: str, error: bool = False) -> None:
        self.toast = {"text": text, "error": error}
        self.journal.record(text, error=error, part=part)

    def act(self, action: dict[str, object]) -> dict[str, object]:
        kind = action.get("action")
        if kind == "replaceSecret":
            self.phone.replace()
            # Segredo novo é pareamento novo: um app anterior volta a poder conectar.
            self.state.lock_wifi(False)
            self._announce("Segredo novo gerado. O anterior deixou de valer. O valor não entra neste log.", "Cabo e Wi-Fi")
        elif kind == "tunnelOn":
            self.tunnel.connect(self.home.port if self.home is not None else None)
            if self.tunnel.view().address:
                # Na tela, quem conta é o cartão Túnel, que ainda espera o endereço responder.
                self.journal.record("Túnel ligado. O endereço público não entra neste log.", part="Túnel")
            else:
                self._announce("O túnel não ligou. O endereço de fora deixou de valer.", "Túnel", True)
        elif kind == "tunnelOff":
            if self.tunnel.view().address is not None:
                self.tunnel.disconnect()
                self._announce("Túnel desligado. A escuta da casa continua.", "Túnel")
        elif kind == "tunnelCheck":
            self.cloudflared = ""
            self.tunnel.check()
            found = self.tunnel.view().installed
            self.journal.record(
                "O cloudflared está instalado." if found else "O cloudflared não está instalado. Nada foi baixado.",
                error=not found,
                part="Túnel",
            )
        elif kind == "tunnelInstall":
            self._install_cloudflared()
        elif kind == "autostart":
            self._autostart(action.get("on") is True)
        elif kind == "claudePhone":
            if action.get("on") is not True:
                self.state.update(claudeNoCelular=None)
                self._announce("Claude pelo celular desligado. O celular só lê.", "Celular")
            elif action.get("confirm") is not True:
                self.toast = {"text": "Confirme para ligar o Claude pelo celular.", "error": False}
            else:
                self.state.update(claudeNoCelular=True)
                self._announce("Claude pelo celular ligado.", "Celular")
        elif kind == "retention":
            ask = self._set_retention(action.get("days"), action.get("confirm") is True)
            if ask is not None:
                return {**self.celular_document(), "retentionAsk": ask}
        elif kind == "stopGuide":
            if action.get("confirm") is not True:
                self.toast = {"text": "Confirme para encerrar o guia.", "error": False}
            else:
                document = self.celular_document()
                document["stopping"] = True
                return document
        return self.celular_document()

    def _install_cloudflared(self) -> None:
        """Só depois de Verificar dizer que falta. Corre fora da resposta."""
        if self.cloudflared == "installing" or self.tunnel.view().installed is not False:
            return
        self.cloudflared = "installing"

        def work() -> None:
            try:
                placed = self.tunnel.install()
            except Exception:
                placed = None
            if placed:
                self.tunnel.check()
                self.cloudflared = ""
                self._announce("O cloudflared foi gravado em ~/.local/bin e não correu nesta instalação.", "Túnel")
                return
            self.cloudflared = "failed"
            self._announce("O cloudflared não foi instalado. Nada ficou pela metade.", "Túnel", True)

        threading.Thread(target=work, name="workspace-agent-cloudflared", daemon=True).start()

    def _autostart(self, on: bool) -> None:
        path = autostart_path()
        if not on:
            path.unlink(missing_ok=True)
            self._announce("O guia deixa de subir com a sessão.", "Guia")
            return
        from workspace_agent.desktop.shortcut import repo_script

        script = self.script if self.script is not None else repo_script()
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(_autostart_entry(script), encoding="utf-8")
        except OSError:
            self._announce("Não foi possível gravar o início com a sessão.", "Guia", True)
            return
        self._announce("O guia passa a subir com a sessão.", "Guia")

    def hidden(self) -> list[str]:
        hidden = [self.credential]
        if self.phone.secret:
            hidden.append(self.phone.secret)
        address = self.tunnel.view().address
        if address:
            hidden.append(address)
        return [item for item in hidden if item]

    def logs_document(self) -> dict[str, object]:
        hidden = self.hidden()
        entries = []
        for note in self.journal.entries():
            text = _hide(note.text, hidden)
            if text:
                entries.append({"when": note.when, "part": note.part, "text": text, "error": note.error})
        return {"title": "Logs do guia", "entries": entries}

    # página API do Início

    def api_document(self, toast: dict[str, object] | None = None) -> dict[str, object]:
        view = self.tunnel.view()
        return {
            "guide": True,
            "address": self.address(),
            "homeText": HOME_BUSY if self.home_busy else ("" if self.home is not None else NO_HOME),
            "home": self.home is not None,
            "tunnel": "on" if view.address else "down" if view.down else "off",
            "toast": toast,
            **self.api.document(self.routes.agent_labels()),
        }

    def api_act(self, action: dict[str, object]) -> dict[str, object]:
        kind = action.get("action")
        if kind == "apiClear":
            self.api.clear()
        elif kind == "apiTest":
            text, error = self._test_route(action.get("route"))
            return self.api_document({"text": text, "error": error})
        return self.api_document()

    def _test_route(self, route: object) -> tuple[str, bool]:
        """Faz um GET pela escuta da casa, com o segredo, como o celular. O corpo da resposta é descartado."""
        path = route if isinstance(route, str) else "/pastas"
        if not any(item.testable and item.template == path for item in ROUTES):
            return "Essa rota não tem teste.", True
        if self.home is None:
            return HOME_BUSY if self.home_busy else NO_HOME, True
        target, blocked = self.routes.test_target(path)
        if blocked:
            return blocked, True
        began = time.monotonic()
        connection = http.client.HTTPConnection("127.0.0.1", self.home.port, timeout=TEST_TIMEOUT)
        try:
            headers = {"Authorization": f"Bearer {self.phone.ensure()}", TEST_HEADER: self.home.test_token}
            connection.request("GET", "/v1" + target, headers=headers)
            response = connection.getresponse()
            response.read()
        except (OSError, http.client.HTTPException):
            return f"GET {path} não respondeu.", True
        finally:
            connection.close()
        ms = int((time.monotonic() - began) * 1000)
        return f"GET {path} respondeu {response.status} em {ms} ms.", response.status >= 400


class _Control:
    """A escuta de controle em `127.0.0.1`, porta 0, com a credencial do guia. Serve o Início."""

    def __init__(self, guide: Guide) -> None:
        self.guide = guide
        self._httpd = ThreadingHTTPServer(("127.0.0.1", 0), self._handler())
        self._thread: threading.Thread | None = None

    @property
    def port(self) -> int:
        return int(self._httpd.server_address[1])

    def _handler(self) -> type[BaseHTTPRequestHandler]:
        control = self

        class _Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def _body(self) -> bytes:
                length = int(self.headers.get("Content-Length", "0") or "0")
                return self.rfile.read(length) if length > 0 else b""

            def _allowed(self, path: str) -> bool:
                if credential_accepted(control.guide.credential, self.headers.get("Authorization", ""), path, ""):
                    return True
                self._body()
                self._send(REFUSED_BODY, TEXT, 401)
                return False

            def do_GET(self) -> None:
                path = urlparse(self.path).path
                if not self._allowed(path):
                    return
                guide = control.guide
                if path == "/guia":
                    self._json({"pid": os.getpid(), "homePort": guide.home.port if guide.home else None, "homeBusy": guide.home_busy})
                elif path == "/guia/celular":
                    self._json(guide.celular_document())
                elif path == "/guia/logs":
                    self._json(guide.logs_document())
                elif path == "/guia/api":
                    self._json(guide.api_document())
                else:
                    self._send(b"", TEXT, 404)

            def do_POST(self) -> None:
                path = urlparse(self.path).path
                if not self._allowed(path):
                    return
                raw = self._body()
                if path not in {"/guia/celular", "/guia/api"}:
                    self._send(b"", TEXT, 404)
                    return
                try:
                    action = json.loads(raw.decode("utf-8"))
                except (UnicodeError, json.JSONDecodeError):
                    action = {}
                if path == "/guia/api":
                    self._json(control.guide.api_act(action if isinstance(action, dict) else {}))
                    return
                document = control.guide.act(action if isinstance(action, dict) else {})
                self._json(document)
                if document.get("stopping"):
                    # Encerrar o guia: a resposta já saiu.
                    threading.Thread(target=control.guide.stop, name="workspace-agent-guia-fim", daemon=True).start()

            def _json(self, payload: dict[str, object]) -> None:
                self._send(json.dumps(payload, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")

            def _send(self, body: bytes, content_type: str, status: int = 200) -> None:
                self.send_response(status)
                self.send_header("Content-Type", content_type)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                if body:
                    self.wfile.write(body)

            def log_message(self, format: str, *args: object) -> None:
                return

        return _Handler

    def serve(self) -> None:
        self._thread = threading.Thread(
            target=self._httpd.serve_forever, kwargs={"poll_interval": 0.1}, name="workspace-agent-guia", daemon=True
        )
        self._thread.start()

    def close(self) -> None:
        self._httpd.shutdown()
        self._httpd.server_close()
        if self._thread is not None and self._thread is not threading.current_thread():
            self._thread.join(timeout=5)
        self._thread = None


def start_guide(root: Path | None = None, **parts: object) -> Guide:
    """Sobe o guia. Um só por máquina: o segundo encontra o lock e levanta `GuideBusy`."""
    return Guide(root, **parts).start()  # type: ignore[arg-type]


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if "--garantir" in args:
        return 0 if ensure_guide() is not None else 1
    try:
        guide = start_guide()
    except GuideBusy:
        # Já há um guia: este sai sem abrir porta.
        return 0
    signal.signal(signal.SIGTERM, lambda *_args: threading.Thread(target=guide.stop, daemon=True).start())
    try:
        while not guide.stopped.wait(0.5):
            pass
    except KeyboardInterrupt:
        pass
    finally:
        guide.stop()
    return 0
