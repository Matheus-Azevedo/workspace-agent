"""A escuta da casa fica exposta à rede: tetos de corpo, prazo, conexões, recusas e registros."""

from __future__ import annotations

import socket
import threading
import time
from collections.abc import Iterator
from pathlib import Path

import pytest

from workspace_agent.core.journal import LIMIT, Journal
from workspace_agent.network.home_server import ORIGINS, REFUSAL_WINDOW, REFUSALS, Refusals
from workspace_agent.network.phone import Phone
from workspace_agent.space.http import HOME_LOG, MAX_BODY, HomeListener

SECRET = "wsa_segredo-de-teste"
JSON = "application/json; charset=utf-8"


class _House:
    def __init__(self, tmp_path: Path) -> None:
        self.seen: list[bytes] = []
        self.journal = Journal()
        self.home = HomeListener(Phone(tmp_path / "s.json", SECRET), ("127.0.0.1", 0), self.route, self.journal)
        self.server = self.home._httpd

    def route(self, _method: str, path: str, raw: bytes, _query: str) -> tuple[int, str, str]:
        if path == "/quebra":
            raise RuntimeError("texto-sigiloso")
        self.seen.append(raw)
        return 200, "{}", JSON

    def connect(self) -> socket.socket:
        return socket.create_connection((self.home.host, self.home.port), timeout=5)

    def ask(self, head: str, body: bytes = b"", secret: str | None = SECRET) -> bytes:
        auth = f"Authorization: Bearer {secret}\r\n" if secret is not None else ""
        with self.connect() as conn:
            conn.sendall(f"POST /pastas HTTP/1.1\r\n{auth}{head}\r\n".encode("latin-1") + body)
            return _all(conn)


def _all(conn: socket.socket) -> bytes:
    data = b""
    while piece := conn.recv(65536):
        data += piece
    return data


def _status(reply: bytes) -> int:
    return int(reply.split(b" ", 2)[1])


def _until(check, limit: float = 5.0) -> bool:
    end = time.monotonic() + limit
    while time.monotonic() < end:
        if check():
            return True
        time.sleep(0.02)
    return False


@pytest.fixture
def house(tmp_path: Path) -> Iterator[_House]:
    found = _House(tmp_path)
    found.home.serve()
    yield found
    found.home.close()


def test_sem_segredo_a_resposta_sai_sem_esperar_o_corpo(house: _House) -> None:
    with house.connect() as conn:
        conn.sendall(b"POST /runs HTTP/1.1\r\nContent-Length: 999999999\r\n\r\n")
        assert _status(conn.recv(4096)) == 401
    assert house.seen == []


def test_corpo_no_limite_passa_e_acima_nao(house: _House) -> None:
    assert _status(house.ask(f"Content-Length: {MAX_BODY}\r\n", b"a" * MAX_BODY)) == 200
    assert len(house.seen[0]) == MAX_BODY
    reply = house.ask(f"Content-Length: {MAX_BODY + 1}\r\n", b"a" * (MAX_BODY + 1))
    assert _status(reply) == 413
    assert len(house.seen) == 1


@pytest.mark.parametrize("length", ["abc", "-5", "+5", "1_0", "²", "9" * 30])
def test_tamanho_invalido_tem_resposta(house: _House, length: str) -> None:
    assert _status(house.ask(f"Content-Length: {length}\r\n")) == 400
    assert _status(house.ask(f"Content-Length: {length}\r\n", secret="errado")) == 401
    assert house.seen == []


def test_corpo_cortado_nao_chega_ao_roteador(house: _House) -> None:
    with house.connect() as conn:
        conn.sendall(f"POST /runs HTTP/1.1\r\nAuthorization: Bearer {SECRET}\r\nContent-Length: 10\r\n\r\nabc".encode())
        conn.shutdown(socket.SHUT_WR)
        assert _status(_all(conn)) == 400
    assert house.seen == []


def test_segredo_com_acento_e_recusado(house: _House) -> None:
    assert _status(house.ask("", secret="ségrêdo")) == 401


def test_defeito_da_rota_responde_500_sem_o_texto(house: _House) -> None:
    with house.connect() as conn:
        conn.sendall(f"GET /quebra HTTP/1.1\r\nAuthorization: Bearer {SECRET}\r\n\r\n".encode())
        reply = _all(conn)
    assert _status(reply) == 500
    assert b"texto-sigiloso" not in reply
    assert "texto-sigiloso" not in " ".join(note.text for note in house.journal.entries())


def test_cabecalho_nao_diz_a_versao_do_python(house: _House) -> None:
    head = house.ask("").split(b"\r\n\r\n")[0]
    assert b"Server: workspace-agent\r\n" in head and b"Python" not in head


@pytest.mark.parametrize("drip", [False, True])
def test_pedido_que_nao_termina_e_derrubado(house: _House, drip: bool) -> None:
    house.server.read_deadline = 0.5
    with house.connect() as conn:
        conn.sendall(b"GET /pastas HTTP/1.1\r\n")
        began = time.monotonic()
        while drip and time.monotonic() - began < 3 and house.server._open:
            try:
                conn.sendall(b"X-A: b\r\n")
            except OSError:
                break
            time.sleep(0.05)
        assert _until(lambda: not house.server._open)
        assert time.monotonic() - began < 2.5
    assert house.seen == []


def test_rota_demorada_nao_cai_no_prazo_de_leitura(house: _House) -> None:
    house.server.read_deadline = 0.3

    def slow(*_args: object) -> tuple[int, str, str]:
        time.sleep(0.9)
        return 200, "{}", JSON

    house.home.router = slow
    assert _status(house.ask("Content-Length: 2\r\n", b"{}")) == 200


def test_teto_de_conexoes_e_vaga_devolvida(house: _House) -> None:
    house.server.max_per_peer = 3
    held = [house.connect() for _ in range(3)]
    assert _until(lambda: len(house.server._open) == 3)
    with house.connect() as extra:
        assert extra.recv(10) == b""
    assert len(house.server._open) == 3
    for conn in held:
        conn.close()
    assert _until(lambda: not house.server._open)
    assert _status(house.ask("")) == 200


def test_freio_de_recusas_nao_tranca_o_segredo_certo(house: _House) -> None:
    statuses = [_status(house.ask("", secret="errado")) for _ in range(REFUSALS + 5)]
    assert statuses == [401] * REFUSALS + [429] * 5
    assert b"Retry-After:" in house.ask("", secret="errado")
    assert len(house.journal.entries()) == REFUSALS
    assert _status(house.ask("")) == 200
    # Pelo túnel cada endereço de fora tem a sua conta.
    assert _status(house.ask("Cf-Connecting-Ip: 203.0.113.9\r\n", secret="errado")) == 401


def test_recusas_vencem_e_as_origens_tem_teto() -> None:
    now = [0.0]
    refusals = Refusals(lambda: now[0])
    assert [refusals.count("a") for _ in range(REFUSALS + 3)][-1] == REFUSALS + 1
    now[0] = REFUSAL_WINDOW + 1
    assert refusals.count("a") == 1
    for number in range(ORIGINS + 50):
        refusals.count(str(number))
    assert len(refusals._seen) == ORIGINS


def test_registros_tem_teto(house: _House) -> None:
    for number in range(LIMIT + 10):
        house.journal.record(str(number))
    notes = house.journal.entries()
    assert len(notes) == LIMIT and notes[0].text == str(LIMIT + 9)
    assert [note.text for note in house.journal.after(notes[0].seq - 1, 0)] == [str(LIMIT + 9)]
    assert house.home.log.maxlen == HOME_LOG
    house.ask("", secret=None)
    with house.connect() as conn:
        conn.sendall(b"GET /" + b"a" * 5000 + b" HTTP/1.1\r\n\r\n")
        _all(conn)
    assert max(len(line) for line in house.home.log) < 220


def test_pedidos_ao_mesmo_tempo_nao_se_perdem(house: _House) -> None:
    results: list[int] = []
    workers = [threading.Thread(target=lambda: results.extend(_status(house.ask("")) for _ in range(20))) for _ in range(8)]
    for item in workers:
        item.start()
    for item in workers:
        item.join(20)
    assert results == [200] * 160
    assert _until(lambda: not house.server._open and not house.server._deadlines)
