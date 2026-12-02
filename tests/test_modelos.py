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
    raw = b"GET / HTTP/1.1\r\nHost: 127.0.0.1\r\nConnection: close\r\n\r\n"
    return _exchange(host, port, raw)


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

    assert "Validar e gravar" in page
    assert "Atualizar" not in page
    assert 'id="modelo"' not in page


def test_models_appear_below_the_account(tmp_path: Path) -> None:
    calls: list[str] = []
    running = _up(tmp_path, [_grok()], calls)
    try:
        page = _get(running.listener.host, running.listener.port)
    finally:
        stop(running)

    assert page.find("Ana") < page.find('id="modelo"')
    assert "Grok 4.7" in page
    assert "Effort" in page
    assert "Medium" in page
    assert "Atualizar" in page
    assert "chave-da-conta-123456" not in page
    assert calls == ["chave-da-conta-123456"]


def test_refresh_asks_the_list_again(tmp_path: Path) -> None:
    calls: list[str] = []
    running = _up(tmp_path, [_grok()], calls)
    try:
        host, port = running.listener.host, running.listener.port
        _get(host, port)
        page = _post(host, port, "/chave/modelos")
    finally:
        stop(running)

    assert len(calls) == 2
    assert "Lista de modelos atualizada." in page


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
        host, port_no = running.listener.host, running.listener.port
        _post(host, port_no, "/chave/modelo", "modelo=grok-4.7&p-0-0=medium")
        assert running.home is not None
        secret = running.listener.phone.secret or ""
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
