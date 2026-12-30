from conftest import space_args
import json
import socket
from pathlib import Path

import pytest

from workspace_agent.__main__ import start, stop
from workspace_agent.core.domain import Catalog, KeyGate, Process
from workspace_agent.core.journal import Journal
from workspace_agent.network.tunnel import Link
from conftest import with_credential


PUBLIC = "https://exemplo.trycloudflare.com"


def _launch(_args: list[str]) -> None:
    return None


def _exchange(host: str, port: int, raw: bytes) -> tuple[int, str]:
    with socket.create_connection((host, port), timeout=2) as conn:
        conn.sendall(with_credential(raw))
        data = b""
        while True:
            chunk = conn.recv(4096)
            if not chunk:
                break
            data += chunk
    head, _, body = data.partition(b"\r\n\r\n")
    status = int(head.split()[1])
    return status, body.decode("utf-8")


def _get(host: str, port: int, path: str) -> tuple[int, str]:
    raw = f"GET {path} HTTP/1.1\r\nHost: 127.0.0.1\r\nConnection: close\r\n\r\n".encode()
    return _exchange(host, port, raw)


def _settings(running, action: dict) -> dict:
    payload = json.dumps(action).encode()
    raw = (
        "POST /editor/configuracoes HTTP/1.1\r\nHost: 127.0.0.1\r\n"
        f"Content-Type: application/json\r\nContent-Length: {len(payload)}\r\nConnection: close\r\n\r\n"
    ).encode() + payload
    status, body = _exchange(running.listener.host, running.listener.port, raw)
    assert status == 200
    return json.loads(body)


def _logs(running) -> tuple[int, str]:
    return _get(running.listener.host, running.listener.port, "/editor/logs")


def _up(tmp_path: Path, **kwargs: object):
    return start(
        launch=_launch,
        which=lambda _name: None,
        profile_dir=tmp_path / "profile",
        **space_args(tmp_path),
        pick=lambda: None,
        key_path=tmp_path / "platform-key.json",
        phone_path=tmp_path / "phone-secret.json",
        **kwargs,
    )


def _link(address: str | None):
    def opener(_port: int, _drop: object) -> Link:
        return Link(address, lambda: None, lambda: address is not None)

    return opener


def test_logs_empty_shows_startup(tmp_path: Path) -> None:
    running = _up(tmp_path)
    try:
        status, body = _logs(running)
    finally:
        stop(running)

    assert status == 200
    entries = json.loads(body)["entries"]
    assert [entry["text"] for entry in entries] == ["Processo no ar. A janela e a escuta local subiram."]
    assert entries[0]["part"] == "Processo"


# O túnel e o segredo do celular são do guia: as ações e o log delas ficam no guia (etapa 3 de `espacos`).


def _guide_logs(tmp_path: Path, opener, action: dict[str, object]) -> tuple[object, list[dict[str, object]], str]:
    from test_guia import _guide
    from workspace_agent.machine.guide import GuideLink

    guide = _guide(tmp_path, opener=opener)
    try:
        old = guide.phone.secret or ""
        link = GuideLink(tmp_path)
        assert link.act(action) is not None
        logs = link.logs()
        assert logs is not None
    finally:
        guide.stop()
    return guide, logs["entries"], old  # type: ignore[return-value]


def test_logs_action_is_newest_first(tmp_path: Path) -> None:
    _guide, entries, _old = _guide_logs(tmp_path, _link(PUBLIC), {"action": "tunnelOn"})
    texts = [entry["text"] for entry in entries]
    assert texts[0].startswith("Túnel ligado.")
    assert texts[-1].startswith("Guia no ar.")


def test_logs_marks_failure(tmp_path: Path) -> None:
    _guide, entries, _old = _guide_logs(tmp_path, _link(None), {"action": "tunnelOn"})
    first = entries[0]
    assert first["error"] is True
    assert first["part"] == "Túnel"
    assert "O endereço de fora deixou de valer." in str(first["text"])


def test_logs_omit_phone_secret(tmp_path: Path) -> None:
    guide, entries, old = _guide_logs(tmp_path, _link(PUBLIC), {"action": "replaceSecret"})
    new = guide.phone.secret or ""  # type: ignore[attr-defined]
    body = json.dumps(entries, ensure_ascii=False)
    assert "Segredo novo gerado." in body
    assert old != new
    assert old not in body
    assert new not in body


def test_logs_omit_tunnel_url(tmp_path: Path) -> None:
    _guide, entries, _old = _guide_logs(tmp_path, _link(PUBLIC), {"action": "tunnelOn"})
    body = json.dumps(entries, ensure_ascii=False)
    assert "Túnel ligado." in body
    assert PUBLIC not in body


def test_logs_run_failure_omits_prompt(tmp_path: Path) -> None:
    from conftest import phone_gateway

    running = phone_gateway(_up(tmp_path))
    try:
        assert running.home is not None
        secret = running.listener.phone.secret or ""
        payload = json.dumps({"folder": "repo", "prompt": "prompt-unico"}).encode()
        raw = (
            "POST /runs HTTP/1.1\r\nHost: 127.0.0.1\r\n"
            f"Authorization: Bearer {secret}\r\n"
            f"Content-Length: {len(payload)}\r\nConnection: close\r\n\r\n"
        ).encode() + payload
        _exchange(running.home.host, running.home.port, raw)
        status, body = _logs(running)
    finally:
        stop(running)

    assert status == 200
    assert "Sem chave gravada, uma run local não começa." in body
    assert "Retorno 409" in body
    assert "prompt-unico" not in body


def test_logs_include_run_return_and_response(tmp_path: Path) -> None:
    from workspace_agent.core.domain import RunLine
    from workspace_agent.accounts.keys import write_key
    from workspace_agent.agent.run_types import Opened

    class _Port:
        def open(self, _request: object) -> Opened:
            return Opened("agent-local", "run-1")

        def pull(self, _agent_id: str, _run_id: str) -> list[RunLine]:
            return [
                RunLine("assistant", text="resposta-"),
                RunLine("assistant", text="unica"),
                RunLine("tool", name="ler", state="concluida"),
                RunLine("status", state="finished"),
            ]

        def send(self, _agent_id: str, _prompt: str) -> str:
            return "run-2"

        def cancel(self, _agent_id: str, _run_id: str) -> None:
            return None

        def close(self) -> None:
            return None

    folder = tmp_path / "repo"
    folder.mkdir()
    write_key(tmp_path / "platform-key.json", "chave-de-teste-123456", "Ana", None)
    running = start(
        launch=_launch,
        which=lambda _name: None,
        profile_dir=tmp_path / "profile",
        **space_args(tmp_path, path=folder, name="Repo"),
        pick=lambda: None,
        key_path=tmp_path / "platform-key.json",
        phone_path=tmp_path / "phone-secret.json",
        run_port=_Port(),
    )
    from conftest import phone_gateway

    phone_gateway(running)
    try:
        assert running.home is not None
        secret = running.listener.phone.secret or ""
        payload = json.dumps({"folder": "Repo", "prompt": "prompt-unico"}).encode()
        opened = (
            "POST /runs HTTP/1.1\r\nHost: 127.0.0.1\r\n"
            f"Authorization: Bearer {secret}\r\n"
            f"Content-Length: {len(payload)}\r\nConnection: close\r\n\r\n"
        ).encode() + payload
        _exchange(running.home.host, running.home.port, opened)
        follow = (
            "GET /runs/agent-local/run-1 HTTP/1.1\r\nHost: 127.0.0.1\r\n"
            f"Authorization: Bearer {secret}\r\nConnection: close\r\n\r\n"
        ).encode()
        _exchange(running.home.host, running.home.port, follow)
        _exchange(running.home.host, running.home.port, follow)
        status, body = _logs(running)
    finally:
        stop(running)

    assert status == 200
    assert "Retorno 201" in body
    assert "agent-local" in body
    assert body.count("resposta-unica") == 1
    assert "Retorno da ferramenta ler: concluida." in body
    assert "Retorno da run: finished." in body
    assert "prompt-unico" not in body
    assert "chave-de-teste-123456" not in body


def test_journal_stays_out_of_domain(monkeypatch: pytest.MonkeyPatch) -> None:
    def refuse_socket(*_args: object, **_kwargs: object) -> None:
        raise AssertionError("o domínio abriu um socket")

    monkeypatch.setattr(socket, "socket", refuse_socket)
    text = "Pasta Repo cadastrada."
    Journal().record(text)
    assert text not in repr(Process())
    assert text not in repr(Catalog())
    assert text not in repr(KeyGate())
