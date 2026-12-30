"""O que o celular pediu ao guia, para a página API do Início. Só na memória, sem corpo, segredo nem id."""

from __future__ import annotations

import re
import threading
import time
from collections import deque
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import datetime

LIMIT = 200
# Acompanhar uma run repete o mesmo pedido, às vezes alternado com o da pergunta: junta com as linhas mais novas.
JOIN_WITHIN = 4
REASON_MAX = 200
SECRET_REFUSED = {401, 429}
UNKNOWN_ROUTE = "Rota desconhecida"
ALL_SPACES = "todos"

ORIGIN_WIFI = "Wi-Fi"
ORIGIN_WIFI_PLAIN = "Wi-Fi sem cifra"
ORIGIN_CABLE = "Cabo"
ORIGIN_TUNNEL = "Túnel"
ORIGIN_TEST = "Teste"
TEST_HEADER = "X-Workspace-Agent-Teste"
# O cloudflared entrega em 127.0.0.1 com este cabeçalho; o `adb reverse` do cabo, sem ele.
TUNNEL_HEADER = "Cf-Ray"


CURSOR = "Cursor"
CLAUDE = "Claude"
# Os grupos da página API, na ordem em que aparecem, e os agentes que cada um atende.
GROUPS = {
    "Espaços e conversas": (CURSOR, CLAUDE),
    "Conversa": (CURSOR, CLAUDE),
    "Perguntas": (CURSOR, CLAUDE),
    "Permissões": (CLAUDE,),
    "Modelos e comandos": (CURSOR,),
}


@dataclass(frozen=True)
class Route:
    method: str
    template: str
    pattern: re.Pattern[str]
    label: str
    group: str
    testable: bool = False


def _route(method: str, template: str, label: str, group: str, testable: bool = False) -> Route:
    pattern = re.sub(r"\\\{\w+\\\}", "[^/]+", re.escape(template))
    return Route(method, template, re.compile(pattern), label, group, testable)


# Na ordem em que casam: `pergunta` e `permissao` vêm antes de `{run}`.
ROUTES = (
    _route("GET", "/pastas", "Lista os espaços", "Espaços e conversas", True),
    _route("GET", "/conversas", "Lista as conversas", "Espaços e conversas", True),
    _route("GET", "/modelos", "Modelos e o escolhido", "Modelos e comandos", True),
    _route("POST", "/modelos", "Escolhe o modelo", "Modelos e comandos"),
    _route("GET", "/comandos", "Comandos do espaço", "Modelos e comandos", True),
    _route("POST", "/runs", "Abre uma conversa", "Conversa"),
    _route("POST", "/runs/{conversa}", "Continua a conversa", "Conversa"),
    _route("GET", "/runs/{conversa}/pergunta", "Pergunta pendente", "Perguntas"),
    _route("POST", "/runs/{conversa}/pergunta", "Responde à pergunta", "Perguntas"),
    _route("GET", "/runs/{conversa}/permissao", "Permissão pendente", "Permissões"),
    _route("POST", "/runs/{conversa}/permissao", "Permite ou nega", "Permissões"),
    _route("GET", "/runs/{conversa}/{run}", "Acompanha a run", "Conversa"),
    _route("POST", "/runs/{conversa}/{run}/cancel", "Para a run", "Conversa"),
)


def route_of(method: str, path: str) -> Route | None:
    return next((item for item in ROUTES if item.method == method and item.pattern.fullmatch(path)), None)


def is_loopback(peer: str) -> bool:
    return peer.startswith("127.")


def allowed_methods(path: str) -> list[str]:
    """Os métodos de um caminho que existe; vazio se a rota é desconhecida."""
    return sorted({item.method for item in ROUTES if item.pattern.fullmatch(path)})


def origin_of(peer: str, headers: Mapping[str, str], secure: bool = False) -> str:
    """Por onde o pedido veio. Só informa: quem decide a entrada é o segredo."""
    if not is_loopback(peer):
        return ORIGIN_WIFI if secure else ORIGIN_WIFI_PLAIN
    return ORIGIN_TUNNEL if headers.get(TUNNEL_HEADER) else ORIGIN_CABLE


@dataclass
class Entry:
    seq: int
    when: str
    at: float
    method: str
    route: str
    space: str
    origin: str
    status: int
    ms: int
    failed: bool
    reason: str
    count: int = 1


class ApiLog:
    def __init__(self, limit: int = LIMIT, clock: Callable[[], float] = time.monotonic) -> None:
        self._entries: deque[Entry] = deque(maxlen=limit)
        self._last: dict[tuple[str, str], int] = {}
        self._latest: Entry | None = None
        self._total = 0
        self._failures = 0
        self._seq = 0
        self._clock = clock
        self._lock = threading.Lock()

    def record(self, method: str, path: str, status: int, ms: int, origin: str, space: str = "", reason: str = "") -> None:
        found = route_of(method, path)
        # Caminho que não casa pode trazer qualquer coisa: não entra na lista.
        route = found.template if found is not None else UNKNOWN_ROUTE
        shown = method if method in {"GET", "POST"} else "?"
        failed = status >= 400 or found is None
        with self._lock:
            self._seq += 1
            entry = Entry(
                self._seq,
                datetime.now().strftime("%H:%M:%S"),
                self._clock(),
                shown,
                route,
                space,
                origin,
                status,
                ms,
                failed,
                " ".join(reason.split())[:REASON_MAX] if failed else "",
            )
            self._total += 1
            self._failures += int(failed)
            self._latest = entry
            if found is not None and status not in SECRET_REFUSED:
                self._last[(shown, route)] = status
            joined = self._repeated(entry)
            if joined is not None:
                entry.count = joined.count + 1
                entry.seq = joined.seq
                self._entries.remove(joined)
            self._entries.appendleft(entry)

    def _repeated(self, entry: Entry) -> Entry | None:
        # Um envio repetido é outro envio; só consulta e recusa de segredo se juntam.
        if entry.method != "GET" and entry.status not in SECRET_REFUSED:
            return None
        key = (entry.method, entry.route, entry.space, entry.origin, entry.status, entry.reason)
        for item in list(self._entries)[:JOIN_WITHIN]:
            if (item.method, item.route, item.space, item.origin, item.status, item.reason) == key:
                return item
        return None

    def clear(self) -> None:
        """Limpa a lista; os totais continuam desde que o guia subiu."""
        with self._lock:
            self._entries.clear()

    def document(self, agents: Mapping[str, str] | None = None) -> dict[str, object]:
        """`agents` diz o agente de cada espaço pelo nome; o que não está nele fica sem agente."""
        known = agents or {}
        with self._lock:
            latest = self._latest
            return {
                "total": self._total,
                "failures": self._failures,
                "last": (
                    {
                        "ago": max(0, int(self._clock() - latest.at)),
                        "method": latest.method,
                        "route": latest.route,
                        "origin": latest.origin,
                    }
                    if latest is not None
                    else None
                ),
                "entries": [
                    {
                        "seq": item.seq,
                        "when": item.when,
                        "method": item.method,
                        "route": item.route,
                        "space": item.space,
                        "agent": known.get(item.space, ""),
                        "origin": item.origin,
                        "status": item.status,
                        "ms": item.ms,
                        "failed": item.failed,
                        "reason": item.reason,
                        "count": item.count,
                    }
                    for item in self._entries
                ],
                "routes": [
                    {
                        "method": item.method,
                        "route": item.template,
                        "label": item.label,
                        "group": item.group,
                        "agents": list(GROUPS[item.group]),
                        "status": self._last.get((item.method, item.template)),
                        "testable": item.testable,
                    }
                    for item in sorted(ROUTES, key=lambda route: list(GROUPS).index(route.group))
                ],
            }
