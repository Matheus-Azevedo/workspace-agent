"""Os avisos do cartão Túnel: o endereço só vale depois de responder por fora."""

import http.client
import json
import re
import shutil
import subprocess
import time
import urllib.error
from pathlib import Path

import pytest

import telas
from test_tunel import PUBLIC, _Fake, _section
from workspace_agent.network import reach
from workspace_agent.network.tunnel import Tunnel


def _wait(check) -> None:
    for _ in range(200):
        if check():
            return
        time.sleep(0.01)
    raise AssertionError("não chegou a tempo")


def test_endereco_so_fica_pronto_quando_responde_por_fora() -> None:
    answers = [False, True]
    asked: list[str] = []
    notes: list[str] = []

    def probe(address: str) -> bool:
        asked.append(address)
        return answers[0]

    tunnel = Tunnel(_Fake(PUBLIC).open, reach=probe, pause=0.01)
    tunnel.on_note = lambda text, _error: notes.append(text)
    tunnel.connect(8765)
    _wait(lambda: len(asked) > 2)
    assert tunnel.view().address == PUBLIC
    assert tunnel.view().ready is False and notes == []
    answers.pop(0)
    _wait(lambda: tunnel.view().ready)
    _wait(lambda: notes)
    assert notes == ["O endereço de fora está pronto para o celular."]
    tunnel.disconnect()
    assert tunnel.view().ready is False


def test_desligar_encerra_a_conferencia() -> None:
    asked: list[str] = []

    def probe(address: str) -> bool:
        asked.append(address)
        raise OSError("sem rede")

    tunnel = Tunnel(_Fake(PUBLIC).open, reach=probe, pause=0.01)
    tunnel.connect(8765)
    _wait(lambda: len(asked) > 1)
    tunnel.disconnect()
    time.sleep(0.05)
    seen = len(asked)
    time.sleep(0.05)
    assert len(asked) == seen


def test_demora_fora_do_normal(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("workspace_agent.network.tunnel.REACH_LATE", -1.0)
    tunnel = Tunnel(_Fake(PUBLIC).open, reach=lambda _address: False, pause=0.01)
    assert tunnel.view().late is False
    tunnel.connect(8765)
    assert tunnel.view().late is True
    tunnel.disconnect()


def test_documento_diz_se_o_endereco_ja_vale(tmp_path: Path) -> None:
    from test_guia import _guide

    ready: list[bool] = []
    guide = _guide(tmp_path, opener=_Fake(PUBLIC).open, reach=lambda _address: bool(ready))
    try:
        doc = _section(guide, {"action": "tunnelOn"})
        assert (doc["tunnel"], doc["tunnelReady"], doc["tunnelLate"]) == ("on", False, False)
        assert doc["toast"] is None
    finally:
        guide.stop()


def _pronto(guide, token: str) -> int:
    connection = http.client.HTTPConnection("127.0.0.1", guide.home.port, timeout=5)
    try:
        connection.request("GET", "/v1/pronto", headers={reach.READY_HEADER: token})
        response = connection.getresponse()
        response.read()
        return response.status
    finally:
        connection.close()


def test_escuta_so_reconhece_o_valor_do_guia(tmp_path: Path) -> None:
    from test_guia import _guide

    guide = _guide(tmp_path)
    try:
        assert _pronto(guide, guide.home.ready_token) == 204
        assert list(guide.home.log) == [] and guide.api.document({})["entries"] == []
        assert _pronto(guide, "outro") == 401
        assert _pronto(guide, "") == 401
    finally:
        guide.stop()


class _Reply:
    def __init__(self, data: object) -> None:
        self.data = json.dumps(data).encode()

    def read(self, _limit: int) -> bytes:
        return self.data

    def __enter__(self) -> "_Reply":
        return self

    def __exit__(self, *_args: object) -> None:
        return None


def test_nome_vem_do_resolvedor_publico(monkeypatch: pytest.MonkeyPatch) -> None:
    def local(*_args: object) -> list:
        raise AssertionError("perguntou ao resolvedor da rede")

    monkeypatch.setattr(reach.socket, "getaddrinfo", local)
    found = {"Answer": [{"type": 5, "data": "x."}, {"type": 1, "data": "192.0.2.7"}]}
    monkeypatch.setattr(reach.urllib.request, "urlopen", lambda *_a, **_k: _Reply(found))
    assert reach.resolve("casa.trycloudflare.com") == "192.0.2.7"
    monkeypatch.setattr(reach.urllib.request, "urlopen", lambda *_a, **_k: _Reply({"Status": 3}))
    assert reach.resolve("casa.trycloudflare.com") is None
    assert reach.reachable(PUBLIC, "valor") is False


def test_sem_resolvedor_publico_vale_o_da_rede(monkeypatch: pytest.MonkeyPatch) -> None:
    def refuse(*_args: object, **_kwargs: object) -> None:
        raise urllib.error.URLError("bloqueado")

    monkeypatch.setattr(reach.urllib.request, "urlopen", refuse)
    monkeypatch.setattr(reach.socket, "getaddrinfo", lambda *_a: [(2, 1, 6, "", ("192.0.2.8", 443))])
    assert reach.resolve("casa.trycloudflare.com") == "192.0.2.8"


def _card(before: str, cel: dict) -> str:
    """O cartão Túnel desenhado pelo código da página, em node."""
    node = shutil.which("node")
    if node is None:
        pytest.skip("sem node no PATH")
    base = Path(telas.__file__).resolve().parents[1] / "editor-extension" / "telas" / "inicio"
    form = (base / "formulario.js").read_text(encoding="utf-8")
    acao = "function acao(" + form.split("function acao(", 1)[1].split("\n}\n", 1)[0] + "\n}\n"
    base_doc = {"guide": True, "address": "10.0.0.2:8765", "secret": "s", "cloudflared": "unknown"}
    script = (
        "const esc=(t)=>String(t??'');const QR_DO_APP='';let page='Celular';const draw=()=>{};let doc={celular:"
        + json.dumps({**base_doc, **cel})
        + "};"
        + (base / "celular.js").read_text(encoding="utf-8")
        + acao
        + before
        + ";console.log(celular())"
    )
    done = subprocess.run([node, "-e", script], capture_output=True, text=True, timeout=30, check=True)
    return done.stdout.split("<h2>Túnel</h2>", 1)[1].split("</section>", 1)[0]


def test_cartao_diz_o_resultado_de_verificar() -> None:
    busy = _card('pediuTunel("tunnelCheck")', {"tunnel": "off"})
    assert "Verificando…" in busy and busy.count("disabled") == 2
    done = _card('pediuTunel("tunnelCheck");respondeuTunel()', {"tunnel": "off", "cloudflared": "present"})
    assert re.search(r"O cloudflared está instalado neste computador\. Verificado às \d\d:\d\d:\d\d\.", done)
    assert done.index("está instalado") < done.index('<div class="acts">')
    assert "disabled" not in done


def test_cartao_acompanha_o_endereco() -> None:
    on = {"tunnel": "on", "tunnelAddress": PUBLIC, "tunnelLate": False}
    assert "Ligando o túnel…" in _card('pediuTunel("tunnelOn")', {"tunnel": "off"})
    preparing = _card("", {**on, "tunnelReady": False})
    assert "Preparando o endereço." in preparing and ">Ligado<" not in preparing
    assert PUBLIC not in preparing and "Desligar túnel" in preparing
    late = _card("", {**on, "tunnelReady": False, "tunnelLate": True})
    assert "demorando mais que o normal" in late and PUBLIC in late
    ready = _card("", {**on, "tunnelReady": True})
    assert "Pronto para usar no celular." in ready and PUBLIC in ready and "Ligado</div>" in ready
    # Guia de antes desta versão.
    old = _card("", on)
    assert PUBLIC in old and "Ligado</div>" in old and "Pronto" not in old
