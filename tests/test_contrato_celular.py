"""O contrato do celular na versão 1: erros, métodos, envio repetido e o Wi-Fi cifrado."""

from __future__ import annotations

import gc
import hashlib
import http.client
import json
import os
import socket
import ssl
import threading
import time
from collections.abc import Iterator
from pathlib import Path

import pytest

from test_espacos import _close, _done_port, _machine, _open_space, _space
from test_guia import _ask, _guide
from workspace_agent.agent import chat, conversations, run_questions, run_types
from workspace_agent.agent.run_types import Outcome
from workspace_agent.claude import extension_runs
from workspace_agent.machine import guide as guide_module
from workspace_agent.network import api_contract, api_log
from workspace_agent.network.api_contract import error_code
from workspace_agent.network.house_tls import CERT_FILE, load_house_tls, proof
from workspace_agent.network.send_once import SendOnce
from workspace_agent.space import http as http_module

NONCE = "abcdefghijklmnopqrstuv"


def _send(guide, method: str, path: str, body: bytes = b"", *, tls: bool = False, secret: bool = True):
    context = ssl.create_default_context()
    context.check_hostname = False
    context.verify_mode = ssl.CERT_NONE
    where = (guide.home.host, guide.home.port)
    conn = (
        http.client.HTTPSConnection(*where, timeout=5, context=context)
        if tls
        else http.client.HTTPConnection(*where, timeout=5)
    )
    try:
        conn.connect()
        der = conn.sock.getpeercert(True) if tls else b""
        headers = {"Authorization": f"Bearer {guide.phone.secret}"} if secret else {}
        conn.request(method, path, body=body or None, headers=headers)
        reply = conn.getresponse()
        return reply.status, reply.read().decode(), dict(reply.getheaders()), hashlib.sha256(der).hexdigest()
    finally:
        conn.close()


@pytest.fixture
def guide(tmp_path: Path):
    machine = _machine(tmp_path)
    _space(machine, "pessoal", "ana", "loja")
    found = _guide(machine)
    yield found
    found.stop()


def test_v1_devolve_o_mesmo_corpo_e_o_erro_em_json(guide) -> None:
    assert _send(guide, "GET", "/v1/pastas")[:2] == _send(guide, "GET", "/pastas")[:2]
    status, body, headers, _ = _send(guide, "POST", "/v1/runs", b'{"folder": "outra", "prompt": "oi"}')
    assert (status, headers["X-Workspace-Agent-Api"]) == (404, "1")
    assert headers["Content-Type"].startswith("application/json")
    assert json.loads(body) == {"error": {"code": "space_not_found", "message": "Essa pasta não está na lista."}}
    # O app anterior continua a receber texto.
    assert _send(guide, "POST", "/runs", b'{"folder": "outra", "prompt": "oi"}')[:2] == (404, "Essa pasta não está na lista.")
    assert json.loads(_send(guide, "GET", "/v1/pastas", secret=False)[1])["error"]["code"] == "unauthorized"
    assert _send(guide, "GET", "/v1")[0] == 404
    assert _send(guide, "GET", "/v1/v1/pastas")[0] == 404


@pytest.fixture
def sem_coleta() -> Iterator[None]:
    """O corpo com 100 mil níveis esgota a pilha. Uma coleta nesse instante faria falhar o fim de objetos de outros testes."""
    gc.collect()
    gc.disable()
    yield
    gc.enable()


@pytest.mark.usefixtures("sem_coleta")
@pytest.mark.parametrize("prefix", ["", "/v1"])
def test_rota_metodo_e_corpo_invalidos(guide, prefix: str) -> None:
    assert _send(guide, "GET", f"{prefix}/outra")[0] == 404
    status, _body, headers, _ = _send(guide, "POST", f"{prefix}/pastas", b"{}")
    assert (status, headers["Allow"]) == (405, "GET")
    status, _body, headers, _ = _send(guide, "DELETE", f"{prefix}/modelos")
    assert (status, headers["Allow"]) == (405, "GET, POST")
    assert _send(guide, "DELETE", f"{prefix}/modelos", secret=False)[0] == 401
    status, body, headers, _ = _send(guide, "HEAD", f"{prefix}/pastas")
    assert (status, body) == (405, "")
    for path in ("/runs", "/runs/a1", "/runs/a1/pergunta", "/modelos"):
        for raw in (b"", b"{x", b"[1]", b"\xff", b"[" * 100_000):
            assert _send(guide, "POST", prefix + path, raw)[0] == 400, (path, raw[:5])
    # Cancelar não leva corpo.
    assert _send(guide, "POST", f"{prefix}/runs/a1/r1/cancel")[0] == 404


def test_codigos_seguem_as_frases_do_codigo() -> None:
    phrases = {
        guide_module.NOT_LISTED: "space_not_found",
        guide_module.NO_RUN: "conversation_not_found",
        guide_module.NOT_IN_LIST: "model_not_found",
        guide_module.NO_MODELS: "models_unavailable",
        guide_module.SPACE_FAILED: "space_unreachable",
        guide_module.RUN_FAILED: "run_not_started",
        http_module.NO_ROUTE: "route_not_found",
        http_module.NO_KEY: "no_key",
        extension_runs.READ_ONLY: "read_only",
        run_types.SENDING: "busy",
        run_types.CANCELLING: "busy",
        conversations.REATTACHING: "busy",
        run_questions.QUESTION_DONE: "question_done",
        run_questions.QUESTION_INCOMPLETE: "question_incomplete",
    }
    for text, code in phrases.items():
        assert error_code(418, text) == code
    source = "".join(path.read_text(encoding="utf-8") for path in Path(run_types.__file__).parent.glob("*.py"))
    for text in api_contract.BY_TEXT:
        if error_code(418, text) in {"prompt_required", "conversation_not_found", "not_running"}:
            assert f'"{text}"' in source
    assert error_code(403, chat.NOTICE_EMPTY) == "forbidden"
    assert error_code(599, "outra") == "error"


def test_envio_repetido_abre_uma_run_so(tmp_path: Path) -> None:
    machine = _machine(tmp_path)
    space = _space(machine, "pessoal", "ana", "loja")
    app = _open_space(machine, space, _done_port())
    guide = _guide(machine)
    made: list[str] = []
    real = app.running.listener.phone_routes.runs

    def create(_folder: str, prompt: str, phone_choice: object | None = None) -> Outcome:
        made.append(prompt)
        time.sleep(0.2)
        return Outcome(201, json.dumps({"agentId": f"a{len(made)}", "runId": "r"}), "application/json")

    try:
        real.create = create
        body = {"folder": "pessoal", "prompt": "oi", "sendId": "envio-0001"}
        replies: list[tuple[int, str]] = []
        workers = [threading.Thread(target=lambda: replies.append(_ask(guide, "POST", "/v1/runs", body))) for _ in range(4)]
        for item in workers:
            item.start()
        for item in workers:
            item.join(10)
        assert made == ["oi"]
        assert len(replies) == 4 and len(set(replies)) == 1 and replies[0][0] == 201
        assert _ask(guide, "POST", "/runs", body) == replies[0]
        # Texto diferente, id diferente ou sem id: é outro envio.
        for other in ({"prompt": "tchau"}, {"sendId": "envio-0002"}, {"sendId": None}, {"sendId": None}):
            assert _ask(guide, "POST", "/v1/runs", {**body, **other})[0] == 201
        assert len(made) == 5
    finally:
        guide.stop()
        _close(app)


def test_envio_recusado_pode_ser_refeito_e_a_memoria_tem_teto() -> None:
    once = SendOnce(limit=3)
    answers = [Outcome(502, "", ""), Outcome(201, "a", ""), Outcome(201, "b", "")]
    calls = iter(answers)

    def busy() -> Outcome:
        return Outcome(409, "", "")

    assert once.run("envio-0001", ("x",), lambda: next(calls), busy).status == 502
    assert once.run("envio-0001", ("x",), lambda: next(calls), busy).body == "a"
    assert once.run("envio-0001", ("x",), lambda: next(calls), busy).body == "a"

    def broken() -> Outcome:
        raise RuntimeError

    with pytest.raises(RuntimeError):
        once.run("envio-0009", ("x",), broken, busy)
    assert once.run("envio-0009", ("x",), lambda: next(calls), busy).body == "b"
    for number in range(20):
        once.run(f"envio-1{number:03}", ("x",), lambda: Outcome(201, "", ""), busy)
    assert len(once._sends) == 3


def test_a_mesma_porta_atende_https_com_prova(guide) -> None:
    status, body, _headers, seen = _send(guide, "GET", f"/v1/identidade?n={NONCE}", tls=True, secret=False)
    assert status == 200 and seen == guide.home.tls.fingerprint
    assert json.loads(body) == {"proof": proof(guide.phone.secret, NONCE, seen)}
    assert guide.phone.secret not in body
    assert _send(guide, "GET", "/v1/pastas", tls=True)[:2] == _send(guide, "GET", "/v1/pastas")[:2]
    assert _send(guide, "GET", "/v1/pastas", tls=True, secret=False)[0] == 401
    # Sem cifra não há prova, e um valor fora do formato não é assinado.
    assert _send(guide, "GET", f"/v1/identidade?n={NONCE}", secret=False)[0] == 401
    for bad in ("", "curto", "a" * 65, NONCE + "%0A"):
        assert _send(guide, "GET", f"/v1/identidade?n={bad}", tls=True, secret=False)[0] == 400


def test_prova_conhecida() -> None:
    """O mesmo vetor está no teste do app (`MachineIdentityTest`)."""
    assert proof("wsa_exemplo", NONCE, "ab" * 32) == VECTOR


VECTOR = "b03a37af6559e63896a5edca42acd323f63b28798ed1b8027891fc16434ab855"


def test_certificado_fica_so_para_a_pessoa_e_se_refaz(tmp_path: Path) -> None:
    first = load_house_tls(tmp_path)
    path = tmp_path / CERT_FILE
    assert os.stat(path).st_mode & 0o777 == 0o600
    assert load_house_tls(tmp_path).fingerprint == first.fingerprint
    path.write_text("estragado", encoding="utf-8")
    assert load_house_tls(tmp_path).fingerprint != first.fingerprint


def test_wifi_sem_cifra_para_depois_do_primeiro_pedido_cifrado(guide, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(api_log, "is_loopback", lambda _peer: False)
    assert _send(guide, "GET", "/pastas")[0] == 200
    # Quem não tem o segredo não tranca nada.
    assert _send(guide, "GET", "/v1/pastas", tls=True, secret=False)[0] == 401
    assert _send(guide, "GET", "/pastas")[0] == 200
    assert _send(guide, "GET", "/v1/pastas", tls=True)[0] == 200
    status, body, _headers, _ = _send(guide, "GET", "/pastas")
    assert status == 426 and "cifra" in body
    origins = [row["origin"] for row in guide.api_document()["entries"]]
    assert origins[0] == "Wi-Fi sem cifra" and "Wi-Fi" in origins
    # A trava sobrevive ao guia, e o cabo e o túnel não passam por ela.
    assert guide_module.GuideState(guide.root).wifi_locked() is True
    monkeypatch.undo()
    assert _send(guide, "GET", "/pastas")[0] == 200
    guide.act({"action": "replaceSecret"})
    assert guide.state.wifi_locked() is False


def test_aperto_de_mao_parado_cai_no_prazo(guide) -> None:
    server = guide.home._httpd
    server.read_deadline = 0.4
    with socket.create_connection((guide.home.host, guide.home.port), timeout=5) as conn:
        conn.sendall(b"\x16\x03\x01")
        assert conn.recv(100) == b""
    with socket.create_connection((guide.home.host, guide.home.port), timeout=5) as conn:
        conn.sendall(b"\x16lixo que nao e um aperto de mao")
        try:
            while conn.recv(100):
                pass
        except ConnectionResetError:
            pass
    end = time.monotonic() + 3
    while server._open and time.monotonic() < end:
        time.sleep(0.02)
    assert not server._open and not server._deadlines
    server.read_deadline = 15
    assert _send(guide, "GET", "/v1/pastas", tls=True)[0] == 200


def test_sem_certificado_o_guia_sobe_sem_cifra(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def broken(_root: Path) -> None:
        raise ImportError("sem cryptography")

    monkeypatch.setattr(guide_module, "load_house_tls", broken)
    guide = _guide(_machine(tmp_path))
    try:
        assert _send(guide, "GET", "/v1/pastas")[0] == 200
        assert any("sem cifra" in note.text for note in guide.journal.entries())
    finally:
        guide.stop()
