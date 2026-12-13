import json
import socket
from pathlib import Path

import pytest

from workspace_agent.__main__ import start, stop
from workspace_agent.domain import Catalog, KeyGate, Process
from workspace_agent.journal import Journal
from workspace_agent.tunnel import Link


PUBLIC = "https://exemplo.trycloudflare.com"


def _launch(_args: list[str]) -> None:
    return None


def _exchange(host: str, port: int, raw: bytes) -> tuple[int, str]:
    with socket.create_connection((host, port), timeout=2) as conn:
        conn.sendall(raw)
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
        folders_path=tmp_path / "folders.json",
        pick=lambda: None,
        key_path=tmp_path / "platform-key.json",
        phone_path=tmp_path / "phone-secret.json",
        home=("127.0.0.1", 0),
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
    assert [entry["text"] for entry in entries] == ["Processo no ar. A janela e a escuta da casa subiram."]
    assert entries[0]["part"] == "Processo"


def test_logs_action_is_newest_first(tmp_path: Path) -> None:
    running = _up(tmp_path, open_tunnel=_link(PUBLIC))
    try:
        _settings(running, {"action": "tunnelOn"})
        status, body = _logs(running)
    finally:
        stop(running)

    assert status == 200
    texts = [entry["text"] for entry in json.loads(body)["entries"]]
    assert texts[0].startswith("Túnel ligado.")
    assert texts[-1].startswith("Processo no ar.")


def test_logs_marks_failure(tmp_path: Path) -> None:
    running = _up(tmp_path, open_tunnel=_link(None))
    try:
        _settings(running, {"action": "tunnelOn"})
        status, body = _logs(running)
    finally:
        stop(running)

    assert status == 200
    first = json.loads(body)["entries"][0]
    assert first["error"] is True
    assert first["part"] == "Túnel"
    assert "O endereço de fora deixou de valer." in first["text"]


def test_logs_omit_phone_secret(tmp_path: Path) -> None:
    running = _up(tmp_path)
    try:
        old = running.listener.phone.secret or ""
        _settings(running, {"action": "replaceSecret"})
        new = running.listener.phone.secret or ""
        status, body = _logs(running)
    finally:
        stop(running)

    assert status == 200
    assert "Segredo novo gerado." in body
    assert old != new
    assert old not in body
    assert new not in body


def test_logs_omit_tunnel_url(tmp_path: Path) -> None:
    running = _up(tmp_path, open_tunnel=_link(PUBLIC))
    try:
        _settings(running, {"action": "tunnelOn"})
        status, body = _logs(running)
    finally:
        stop(running)

    assert status == 200
    assert "Túnel ligado." in body
    assert PUBLIC not in body


def test_logs_run_failure_omits_prompt(tmp_path: Path) -> None:
    running = _up(tmp_path)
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
    from workspace_agent.domain import RunLine
    from workspace_agent.keys import write_key
    from workspace_agent.runs import Opened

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
    (tmp_path / "folders.json").write_text(
        json.dumps({"folders": [{"name": "Repo", "path": str(folder)}]}),
        encoding="utf-8",
    )
    write_key(tmp_path / "platform-key.json", "chave-de-teste-123456", "Ana", None)
    running = start(
        launch=_launch,
        which=lambda _name: None,
        profile_dir=tmp_path / "profile",
        folders_path=tmp_path / "folders.json",
        pick=lambda: None,
        key_path=tmp_path / "platform-key.json",
        phone_path=tmp_path / "phone-secret.json",
        home=("127.0.0.1", 0),
        run_port=_Port(),
    )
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
