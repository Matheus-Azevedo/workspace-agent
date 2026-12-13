import json
from pathlib import Path

from workspace_agent.__main__ import start, stop
from workspace_agent.keys import Account, Confirmation, write_key
from workspace_agent.models import ModelOption, ModelParam, ModelValue
from workspace_agent.runs import Opened


def _launch(_args: list[str]) -> None:
    return None


def _grok() -> ModelOption:
    return ModelOption(
        "grok-4.7",
        "Grok 4.7",
        (
            ModelParam(
                "effort",
                "Effort",
                (
                    ModelValue("low", "Low"),
                    ModelValue("medium", "Medium"),
                    ModelValue("high", "High"),
                ),
            ),
        ),
        {"effort": "medium"},
    )


def _up(tmp_path: Path, models: list[ModelOption] | None, calls: list[str]):
    def list_models(secret: str) -> list[ModelOption] | None:
        calls.append(secret)
        return models

    write_key(tmp_path / "platform-key.json", "chave-da-conta-123456", "Ana", None)
    return start(
        launch=_launch,
        which=lambda _name: None,
        profile_dir=tmp_path / "profile",
        folders_path=tmp_path / "folders.json",
        pick=lambda: None,
        key_path=tmp_path / "platform-key.json",
        confirm=lambda _secret: Confirmation("accepted", Account("Ana", None)),
        phone_path=tmp_path / "phone-secret.json",
        home=("127.0.0.1", 0),
        list_models=list_models,
    )


def _exchange(host: str, port: int, raw: bytes) -> str:
    import socket

    with socket.create_connection((host, port), timeout=2) as conn:
        conn.sendall(raw)
        data = b""
        while True:
            chunk = conn.recv(4096)
            if not chunk:
                break
            data += chunk
    _head, _, body = data.partition(b"\r\n\r\n")
    return body.decode("utf-8")


def _get(host: str, port: int) -> str:
    raw = b"GET /editor/configuracoes HTTP/1.1\r\nHost: 127.0.0.1\r\nConnection: close\r\n\r\n"
    return _exchange(host, port, raw)


def _phone(
    host: str,
    port: int,
    method: str,
    path: str,
    secret: str,
    payload: dict[str, object] | None = None,
) -> tuple[int, str]:
    import socket

    body = b"" if payload is None else json.dumps(payload).encode("utf-8")
    length = f"Content-Length: {len(body)}\r\n" if payload is not None else ""
    raw = (
        f"{method} {path} HTTP/1.1\r\nHost: 127.0.0.1\r\n"
        f"Authorization: Bearer {secret}\r\n{length}"
        "Connection: close\r\n\r\n"
    ).encode() + body
    with socket.create_connection((host, port), timeout=2) as conn:
        conn.sendall(raw)
        data = b""
        while True:
            chunk = conn.recv(4096)
            if not chunk:
                break
            data += chunk
    head, _, text = data.partition(b"\r\n\r\n")
    status = int(head.split(b" ", 2)[1])
    return status, text.decode("utf-8")


def _post(host: str, port: int, path: str, form: str = "") -> str:
    payload = form.encode()
    raw = (
        f"POST {path} HTTP/1.1\r\nHost: 127.0.0.1\r\n"
        "Content-Type: application/x-www-form-urlencoded\r\n"
        f"Content-Length: {len(payload)}\r\nConnection: close\r\n\r\n"
    ).encode() + payload
    return _exchange(host, port, raw)


def test_models_stay_hidden_without_account(tmp_path: Path) -> None:
    running = start(
        launch=_launch,
        which=lambda _name: None,
        profile_dir=tmp_path / "profile",
        folders_path=tmp_path / "folders.json",
        pick=lambda: None,
        key_path=tmp_path / "platform-key.json",
        phone_path=tmp_path / "phone-secret.json",
        home=("127.0.0.1", 0),
        list_models=lambda _secret: [_grok()],
    )
    try:
        page = _get(running.listener.host, running.listener.port)
    finally:
        stop(running)

    payload = json.loads(page)
    assert payload["accounts"] == []
    assert "models" not in payload
    assert "crsr_" not in page


def test_window_does_not_offer_models(tmp_path: Path) -> None:
    calls: list[str] = []
    running = _up(tmp_path, [_grok()], calls)
    try:
        page = _get(running.listener.host, running.listener.port)
    finally:
        stop(running)

    payload = json.loads(page)
    assert payload["accounts"][0]["name"] == "Ana"
    assert "chave-da-conta-123456" not in page
    assert "models" not in payload
    assert calls == []


def test_phone_reads_models_without_the_key(tmp_path: Path) -> None:
    calls: list[str] = []
    running = _up(tmp_path, [_grok()], calls)
    try:
        assert running.home is not None
        secret = running.listener.phone.secret or ""
        status, body = _phone(running.home.host, running.home.port, "GET", "/modelos", secret)
    finally:
        stop(running)

    payload = json.loads(body)
    assert status == 200
    assert payload["models"][0]["displayName"] == "Grok 4.7"
    assert payload["models"][0]["parameters"][0]["displayName"] == "Effort"
    assert payload["choice"]["id"] == "auto"
    assert "chave-da-conta-123456" not in body
    assert calls == ["chave-da-conta-123456"]


def test_chat_menu_lists_the_account_models(tmp_path: Path) -> None:
    import time

    calls: list[str] = []
    running = _up(tmp_path, [_grok()], calls)
    try:
        names: list[str] = []
        page = ""
        for _ in range(40):
            raw = b"GET /editor/chat HTTP/1.1\r\nHost: 127.0.0.1\r\nConnection: close\r\n\r\n"
            page = _exchange(running.listener.host, running.listener.port, raw)
            names = [item["displayName"] for item in json.loads(page)["models"]]
            if "Grok 4.7" in names:
                break
            time.sleep(0.05)
    finally:
        stop(running)

    assert names == ["Auto", "Grok 4.7"]
    assert "chave-da-conta-123456" not in page
    assert calls == ["chave-da-conta-123456"]


def test_chosen_model_is_used_by_the_run(tmp_path: Path) -> None:
    class _Port:
        def __init__(self) -> None:
            self.model: object = None

        def open(self, request: object) -> Opened:
            self.model = request.model  # type: ignore[attr-defined]
            return Opened("agent-local", "run-1")

        def pull(self, *_args: object) -> list[object]:
            return []

        def send(self, *_args: object) -> str:
            return "run-2"

        def cancel(self, *_args: object) -> None:
            return None

        def close(self) -> None:
            return None

    folder = tmp_path / "repo"
    folder.mkdir()
    (tmp_path / "folders.json").write_text(
        json.dumps({"folders": [{"name": "Repo", "path": str(folder)}]}),
        encoding="utf-8",
    )
    calls: list[str] = []
    port = _Port()
    running = _up(tmp_path, [_grok()], calls)
    running.runs.port = port
    try:
        assert running.home is not None
        secret = running.listener.phone.secret or ""
        _phone(
            running.home.host,
            running.home.port,
            "POST",
            "/modelos",
            secret,
            {"id": "grok-4.7", "params": [{"id": "effort", "value": "medium"}]},
        )
        payload = json.dumps({"folder": "Repo", "prompt": "um prompt"}).encode()
        raw = (
            "POST /runs HTTP/1.1\r\nHost: 127.0.0.1\r\n"
            f"Authorization: Bearer {secret}\r\n"
            f"Content-Length: {len(payload)}\r\nConnection: close\r\n\r\n"
        ).encode() + payload
        _exchange(running.home.host, running.home.port, raw)
        stored = (tmp_path / "model.json").read_text(encoding="utf-8")
    finally:
        stop(running)

    assert port.model == {"id": "grok-4.7", "params": [{"id": "effort", "value": "medium"}]}
    assert "chave-da-conta-123456" not in stored
