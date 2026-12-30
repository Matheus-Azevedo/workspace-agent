"""O servidor da escuta da casa: ela fica exposta à rede, então conexões, prazos e recusas têm teto."""

from __future__ import annotations

import socket
import threading
import time
from collections import OrderedDict, deque
from collections.abc import Callable
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

MAX_CONNECTIONS = 64
# Um só endereço não ocupa todas as vagas.
MAX_PER_PEER = 48
# O pedido inteiro, cabeçalho e corpo, chega neste prazo, mesmo que venha aos poucos.
READ_DEADLINE = 15.0
# A conversa inteira numa rede lenta demora a sair.
WRITE_TIMEOUT = 60.0

REFUSALS = 30
REFUSAL_WINDOW = 60.0
ORIGINS = 256


class HomeServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, bind: tuple[str, int], handler: type[BaseHTTPRequestHandler]) -> None:
        self.max_connections = MAX_CONNECTIONS
        self.max_per_peer = MAX_PER_PEER
        self.read_deadline = READ_DEADLINE
        self._open: dict[socket.socket, str] = {}
        self._deadlines: dict[socket.socket, float] = {}
        self._slots = threading.Lock()
        super().__init__(bind, handler)

    def process_request(self, request: socket.socket, client_address: tuple[str, int]) -> None:  # type: ignore[override]
        peer = str(client_address[0])
        with self._slots:
            full = len(self._open) >= self.max_connections
            if full or sum(1 for item in self._open.values() if item == peer) >= self.max_per_peer:
                refused = True
            else:
                refused = False
                self._open[request] = peer
                self._deadlines[request] = time.monotonic() + self.read_deadline
        if refused:
            self.shutdown_request(request)
            return
        try:
            request.settimeout(self.read_deadline)
            super().process_request(request, client_address)
        except BaseException:
            self._release(request)
            raise

    def process_request_thread(self, request: socket.socket, client_address: tuple[str, int]) -> None:  # type: ignore[override]
        try:
            super().process_request_thread(request, client_address)
        finally:
            self._release(request)

    def _release(self, request: socket.socket) -> None:
        with self._slots:
            self._open.pop(request, None)
            self._deadlines.pop(request, None)

    def request_read(self, request: socket.socket) -> None:
        """O pedido chegou inteiro: daqui em diante o prazo é o de quem responde."""
        with self._slots:
            self._deadlines.pop(request, None)
        request.settimeout(WRITE_TIMEOUT)

    def service_actions(self) -> None:
        """Corre a cada volta do servidor: derruba quem passou do prazo sem terminar o pedido."""
        now = time.monotonic()
        # Dentro da trava: fora dela o descritor podia já ser de outra conexão.
        with self._slots:
            for request in [item for item, limit in self._deadlines.items() if limit <= now]:
                del self._deadlines[request]
                try:
                    request.shutdown(socket.SHUT_RDWR)
                except OSError:
                    pass

    def handle_error(self, request: object, client_address: object) -> None:
        """Cliente que cai no meio é comum e não vai para o stderr do guia."""


class Refusals:
    """Conta as recusas de segredo por origem. O segredo certo passa sempre: o freio não tranca o dono fora."""

    def __init__(self, clock: Callable[[], float] = time.monotonic) -> None:
        self._seen: OrderedDict[str, deque[float]] = OrderedDict()
        self._clock = clock
        self._lock = threading.Lock()

    def count(self, origin: str) -> int:
        """Soma esta recusa e devolve quantas houve na janela, até uma acima do limite."""
        now = self._clock()
        with self._lock:
            times = self._seen.pop(origin, None)
            if times is None:
                times = deque(maxlen=REFUSALS + 1)
            while times and times[0] <= now - REFUSAL_WINDOW:
                times.popleft()
            times.append(now)
            self._seen[origin] = times
            while len(self._seen) > ORIGINS:
                self._seen.popitem(last=False)
            return len(times)
