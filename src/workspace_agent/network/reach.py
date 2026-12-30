"""Confere se o endereço de fora já responde na internet.

A Cloudflare devolve o endereço em segundos, mas o nome pode levar minutos para ser publicado. A
pergunta do nome vai por HTTPS a um resolvedor público: feita pelo da rede, um "não existe" ficaria
guardado no roteador e atrasaria o próprio celular.
"""

from __future__ import annotations

import http.client
import json
import socket
import ssl
import urllib.error
import urllib.parse
import urllib.request

RESOLVER = "https://cloudflare-dns.com/dns-query"
READY_PATH = "/pronto"
READY_HEADER = "X-Workspace-Agent-Pronto"
LIMIT = 6.0


class _Pinned(http.client.HTTPSConnection):
    """HTTPS para um IP já conhecido, com o certificado conferido pelo nome."""

    def __init__(self, host: str, address: str) -> None:
        self._context_tls = ssl.create_default_context()
        super().__init__(host, timeout=LIMIT, context=self._context_tls)
        self._address = address

    def connect(self) -> None:
        raw = socket.create_connection((self._address, 443), timeout=LIMIT)
        try:
            self.sock = self._context_tls.wrap_socket(raw, server_hostname=self.host)
        except BaseException:
            raw.close()
            raise


def resolve(host: str) -> str | None:
    query = urllib.parse.urlencode({"name": host, "type": "A"})
    request = urllib.request.Request(f"{RESOLVER}?{query}", headers={"Accept": "application/dns-json"})
    try:
        with urllib.request.urlopen(request, timeout=LIMIT) as response:
            data = json.loads(response.read(65536).decode("utf-8"))
    except (urllib.error.URLError, http.client.HTTPException, OSError, ValueError):
        # Rede que bloqueia o resolvedor público: resta o da própria rede.
        try:
            return str(socket.getaddrinfo(host, 443, socket.AF_INET, socket.SOCK_STREAM)[0][4][0])
        except OSError:
            return None
    answers = data.get("Answer") if isinstance(data, dict) else None
    for item in answers if isinstance(answers, list) else []:
        if isinstance(item, dict) and item.get("type") == 1 and isinstance(item.get("data"), str):
            return str(item["data"])
    return None


def reachable(address: str, token: str) -> bool:
    """Verdadeiro quando o pedido dá a volta por fora e chega à escuta deste guia."""
    host = urllib.parse.urlparse(address).hostname or ""
    found = resolve(host) if host else None
    if found is None:
        return False
    connection = _Pinned(host, found)
    try:
        connection.request("GET", "/v1" + READY_PATH, headers={READY_HEADER: token})
        return connection.getresponse().status == 204
    except (OSError, http.client.HTTPException):
        return False
    finally:
        connection.close()
