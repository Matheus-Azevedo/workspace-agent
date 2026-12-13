import json
import os
import socket
from pathlib import Path

import pytest

from workspace_agent.__main__ import start, stop
from workspace_agent.domain import Catalog, Folder
from workspace_agent.folders import Folders


def _recorder():
    calls: list[list[str]] = []

    def launch(args: list[str]) -> None:
        calls.append(list(args))

    return calls, launch


def _no_browser(_name: str) -> None:
    return None


def _request(host: str, port: int, raw: bytes) -> str:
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


def _get(host: str, port: int, path: str = "/") -> str:
    raw = f"GET {path} HTTP/1.1\r\nHost: 127.0.0.1\r\nConnection: close\r\n\r\n".encode()
    return _request(host, port, raw)


def _post(host: str, port: int, action: dict[str, str]) -> str:
    """Uma ação da aba Pastas, como a janela manda."""
    payload = json.dumps(action).encode()
    raw = (
        "POST /editor/configuracoes HTTP/1.1\r\n"
        "Host: 127.0.0.1\r\n"
        "Content-Type: application/json\r\n"
        f"Content-Length: {len(payload)}\r\n"
        "Connection: close\r\n\r\n"
    ).encode() + payload
    return _request(host, port, raw)


def _up(tmp_path: Path, pick=None):
    _calls, launch = _recorder()
    return start(
        launch=launch,
        which=_no_browser,
        profile_dir=tmp_path / "profile",
        folders_path=tmp_path / "folders.json",
        pick=pick if pick is not None else (lambda: None),
        key_path=tmp_path / "platform-key.json",
        phone_path=tmp_path / "phone-secret.json",
        home=("127.0.0.1", 0),
    )


def test_domain_rejects_duplicate_without_socket(monkeypatch: pytest.MonkeyPatch) -> None:
    def refuse_socket(*_args: object, **_kwargs: object) -> None:
        raise AssertionError("o domínio abriu um socket")

    def refuse_disk(*_args: object, **_kwargs: object) -> None:
        raise AssertionError("o domínio consultou o disco")

    monkeypatch.setattr(socket, "socket", refuse_socket)
    monkeypatch.setattr(Path, "exists", refuse_disk)
    monkeypatch.setattr(Path, "is_dir", refuse_disk)
    monkeypatch.setattr(Path, "stat", refuse_disk)
    monkeypatch.setattr(os, "stat", refuse_disk)
    catalog = Catalog((Folder("Neoron Direct", "/tmp/neoron-direct"),))

    assert catalog.add("Neoron Direct", "/tmp/outro") == "duplicate_name"
    assert catalog.list() == (Folder("Neoron Direct", "/tmp/neoron-direct"),)


def test_register_existing_directory(tmp_path: Path) -> None:
    directory = tmp_path / "neoron-core"
    directory.mkdir()
    stored = tmp_path / "folders.json"
    folders = Folders(Catalog(), stored)

    assert folders.register("Neoron Core", str(directory)) is None

    assert folders.list() == (Folder("Neoron Core", str(directory)),)
    saved = json.loads(stored.read_text(encoding="utf-8"))
    assert saved["folders"] == [{"name": "Neoron Core", "path": str(directory)}]


def test_register_duplicate_name_keeps_list(tmp_path: Path) -> None:
    directory = tmp_path / "neoron-core"
    directory.mkdir()
    stored = tmp_path / "folders.json"
    folders = Folders(Catalog(), stored)
    folders.register("Neoron Core", str(directory))

    assert folders.register("Neoron Core", str(directory)) == "duplicate_name"

    saved = json.loads(stored.read_text(encoding="utf-8"))
    assert saved["folders"] == [{"name": "Neoron Core", "path": str(directory)}]


def test_register_empty_name_keeps_list(tmp_path: Path) -> None:
    directory = tmp_path / "neoron-core"
    directory.mkdir()
    stored = tmp_path / "folders.json"

    assert Folders(Catalog(), stored).register("  ", str(directory)) == "empty_name"

    assert not stored.exists()


def test_register_relative_path_keeps_list(tmp_path: Path) -> None:
    stored = tmp_path / "folders.json"
    folders = Folders(Catalog(), stored)

    assert folders.register("Nome", "relativo/pasta") == "relative_path"

    assert folders.list() == ()
    assert not stored.exists()


def test_register_missing_path_keeps_list(tmp_path: Path) -> None:
    missing = tmp_path / "ausente"
    archive = tmp_path / "arquivo"
    archive.write_text("x", encoding="utf-8")
    stored = tmp_path / "folders.json"
    folders = Folders(Catalog(), stored)

    assert folders.register("Nome", str(missing)) == "missing_path"
    assert folders.register("Arquivo", str(archive)) == "missing_path"

    assert not stored.exists()


def test_remove_keeps_directory(tmp_path: Path) -> None:
    directory = tmp_path / "neoron-core"
    directory.mkdir()
    stored = tmp_path / "folders.json"
    folders = Folders(Catalog(), stored)
    folders.register("Neoron Core", str(directory))

    assert folders.remove("Neoron Core") is None

    assert folders.list() == ()
    assert directory.is_dir()


def test_list_survives_new_start(tmp_path: Path) -> None:
    directory = tmp_path / "neoron-core"
    directory.mkdir()
    stored = tmp_path / "folders.json"
    Folders(Catalog(), stored).register("Neoron Core", str(directory))

    first = _up(tmp_path)
    try:
        page = _get(first.listener.host, first.listener.port, "/editor/configuracoes")
    finally:
        stop(first)
    second = _up(tmp_path)
    try:
        again = _get(second.listener.host, second.listener.port, "/editor/configuracoes")
    finally:
        stop(second)

    assert "Neoron Core" in page
    assert str(directory) in page
    assert "Neoron Core" in again
    assert str(directory) in again


def test_empty_list_says_none(tmp_path: Path) -> None:
    running = _up(tmp_path)
    try:
        page = _get(running.listener.host, running.listener.port, "/editor/configuracoes")
    finally:
        stop(running)

    assert '"folders": []' in page
    assert "Escolher pasta" in page


def test_choose_registers_and_selects_the_folder(tmp_path: Path) -> None:
    directory = tmp_path / "neoron-core"
    directory.mkdir()
    running = _up(tmp_path, pick=lambda: str(directory))
    try:
        page = _post(running.listener.host, running.listener.port, {"action": "pickFolder"})
    finally:
        stop(running)

    assert json.loads(page)["folders"] == [{"name": "neoron-core", "path": str(directory), "chosen": True}]


def test_choose_without_path_skips_register(tmp_path: Path) -> None:
    running = _up(tmp_path, pick=lambda: None)
    try:
        page = _post(running.listener.host, running.listener.port, {"action": "pickFolder"})
    finally:
        stop(running)

    assert json.loads(page)["folders"] == []
    assert not (tmp_path / "folders.json").exists()


def test_remove_from_settings_keeps_directory(tmp_path: Path) -> None:
    directory = tmp_path / "neoron-core"
    directory.mkdir()
    Folders(Catalog(), tmp_path / "folders.json").register("Neoron Core", str(directory))
    running = _up(tmp_path)
    try:
        page = _post(running.listener.host, running.listener.port, {"action": "removeFolder", "name": "Neoron Core"})
    finally:
        stop(running)

    assert "Neoron Core" not in page
    assert directory.is_dir()
    saved = json.loads((tmp_path / "folders.json").read_text(encoding="utf-8"))
    assert saved["folders"] == []


def test_root_uses_design_screen(tmp_path: Path) -> None:
    running = _up(tmp_path)
    try:
        page = _get(running.listener.host, running.listener.port)
        settings = _get(running.listener.host, running.listener.port, "/editor/configuracoes")
    finally:
        stop(running)

    assert "A janela é o editor" in page
    assert 'class="topbar"' not in page
    assert ">Configurações</a>" not in page
    tabs = json.loads(settings)["tabs"]
    assert tabs == [
        "Conta",
        "Pastas",
        "Repositórios",
        "MCP e plugins",
        "Skills",
        "Temas",
        "App",
        "Área de trabalho",
    ]
