import json
import os
import socket
from pathlib import Path
from urllib.parse import quote, urlencode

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


def _post(host: str, port: int, path: str, form: dict[str, str]) -> str:
    payload = urlencode(form).encode()
    raw = (
        f"POST {path} HTTP/1.1\r\n"
        "Host: 127.0.0.1\r\n"
        "Content-Type: application/x-www-form-urlencoded\r\n"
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
    running = _up(tmp_path)
    try:
        host, port = running.listener.host, running.listener.port
        _post(host, port, "/pastas", {"nome": "Neoron Core", "caminho": str(directory)})
        page = _post(host, port, "/pastas", {"nome": "Neoron Core", "caminho": str(directory)})
    finally:
        stop(running)

    assert "Nada foi gravado." in page
    saved = json.loads((tmp_path / "folders.json").read_text(encoding="utf-8"))
    assert saved["folders"] == [{"name": "Neoron Core", "path": str(directory)}]


def test_register_empty_name_keeps_list(tmp_path: Path) -> None:
    directory = tmp_path / "neoron-core"
    directory.mkdir()
    running = _up(tmp_path)
    try:
        page = _post(
            running.listener.host,
            running.listener.port,
            "/pastas",
            {"nome": "  ", "caminho": str(directory)},
        )
    finally:
        stop(running)

    assert "Nada foi gravado." in page
    assert not (tmp_path / "folders.json").exists()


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
    running = _up(tmp_path)
    try:
        host, port = running.listener.host, running.listener.port
        missing_page = _post(host, port, "/pastas", {"nome": "Nome", "caminho": str(missing)})
        file_page = _post(host, port, "/pastas", {"nome": "Arquivo", "caminho": str(archive)})
    finally:
        stop(running)

    assert "Nada foi gravado." in missing_page
    assert "Nada foi gravado." in file_page
    assert not (tmp_path / "folders.json").exists()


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
        page = _get(first.listener.host, first.listener.port)
    finally:
        stop(first)
    second = _up(tmp_path)
    try:
        again = _get(second.listener.host, second.listener.port)
    finally:
        stop(second)

    assert "Neoron Core" in page
    assert str(directory) in page
    assert "Neoron Core" in again
    assert str(directory) in again


def test_empty_list_says_none(tmp_path: Path) -> None:
    running = _up(tmp_path)
    try:
        page = _get(running.listener.host, running.listener.port)
    finally:
        stop(running)

    assert "Nenhuma pasta ainda." in page
    assert "Escolher pasta" in page


def test_choose_shows_path_and_suggests_name(tmp_path: Path) -> None:
    directory = tmp_path / "neoron-core"
    directory.mkdir()
    running = _up(tmp_path, pick=lambda: str(directory))
    try:
        page = _post(running.listener.host, running.listener.port, "/pastas/escolher", {})
    finally:
        stop(running)

    assert str(directory) in page
    assert 'value="neoron-core"' in page
    assert "Cadastrar pasta" in page


def test_choose_without_path_skips_register(tmp_path: Path) -> None:
    running = _up(tmp_path, pick=lambda: None)
    try:
        page = _post(running.listener.host, running.listener.port, "/pastas/escolher", {})
    finally:
        stop(running)

    assert "Cadastrar pasta" not in page
    assert not (tmp_path / "folders.json").exists()


def test_page_remove_confirmed(tmp_path: Path) -> None:
    directory = tmp_path / "neoron-core"
    directory.mkdir()
    running = _up(tmp_path)
    try:
        host, port = running.listener.host, running.listener.port
        _post(host, port, "/pastas", {"nome": "Neoron Core", "caminho": str(directory)})
        page = _post(host, port, "/pastas/retirar", {"nome": "Neoron Core"})
    finally:
        stop(running)

    assert "Neoron Core" not in page
    assert directory.is_dir()
    saved = json.loads((tmp_path / "folders.json").read_text(encoding="utf-8"))
    assert saved["folders"] == []


def _status(raw_head: bytes) -> bytes:
    parts = raw_head.split(b"\r\n", 1)[0].split(b" ")
    return parts[1] if len(parts) > 1 else b""


def test_stylesheet_is_the_design(tmp_path: Path) -> None:
    running = _up(tmp_path)
    try:
        raw = b"GET /base.css HTTP/1.1\r\nHost: 127.0.0.1\r\nConnection: close\r\n\r\n"
        with socket.create_connection(
            (running.listener.host, running.listener.port), timeout=2
        ) as conn:
            conn.sendall(raw)
            data = b""
            while True:
                chunk = conn.recv(4096)
                if not chunk:
                    break
                data += chunk
    finally:
        stop(running)

    head, _, body = data.partition(b"\r\n\r\n")
    text = body.decode("utf-8")
    assert _status(head) == b"200"
    assert ".topbar" in text
    assert ".screen { min-height: 100%" in text
    assert "animation: spin 0.7s linear infinite" in text
    assert "@keyframes spin" in text


def test_root_uses_design_screen(tmp_path: Path) -> None:
    running = _up(tmp_path)
    try:
        page = _get(running.listener.host, running.listener.port)
    finally:
        stop(running)

    assert 'class="screen"' in page
    assert 'class="topbar"' in page
    assert 'href="/base.css"' in page
    assert "workspace-agent" in page
    assert "Nenhuma pasta ainda." in page
    assert "Escolher pasta" in page
    assert '>Configurações</a>' in page
    assert '>Logs</a>' in page
    assert page.find("<h2>Chave</h2>") < page.find("<h2>Cabo e Wi-Fi</h2>")
    assert page.find("<h2>Cabo e Wi-Fi</h2>") < page.find("<h2>Túnel</h2>")
    assert page.find("<h2>Túnel</h2>") < page.find("<h2>Pastas</h2>")
    assert page.find("Ligar túnel") < page.find("Nenhuma pasta ainda.")


def test_register_dialog_uses_design_copy(tmp_path: Path) -> None:
    directory = tmp_path / "neoron-core"
    directory.mkdir()
    running = _up(tmp_path, pick=lambda: str(directory))
    try:
        page = _post(running.listener.host, running.listener.port, "/pastas/escolher", {})
    finally:
        stop(running)

    assert "Cadastrar pasta" in page
    assert "Único nesta máquina." in page
    assert "Escolhido no computador." in page
    assert str(directory) in page
    assert 'value="neoron-core"' in page


def test_duplicate_name_uses_design_error(tmp_path: Path) -> None:
    directory = tmp_path / "neoron-core"
    directory.mkdir()
    running = _up(tmp_path)
    try:
        host, port = running.listener.host, running.listener.port
        _post(host, port, "/pastas", {"nome": "Neoron Core", "caminho": str(directory)})
        page = _post(host, port, "/pastas", {"nome": "Neoron Core", "caminho": str(directory)})
    finally:
        stop(running)

    assert "Já existe uma pasta com esse nome." in page
    assert "Nada foi gravado." in page


def test_remove_dialog_uses_design_copy(tmp_path: Path) -> None:
    directory = tmp_path / "neoron-core"
    directory.mkdir()
    running = _up(tmp_path)
    try:
        host, port = running.listener.host, running.listener.port
        _post(host, port, "/pastas", {"nome": "Neoron Core", "caminho": str(directory)})
        page = _get(host, port, "/retirar?nome=" + quote("Neoron Core"))
    finally:
        stop(running)

    assert "Retirar Neoron Core?" in page
    assert "Cancelar" in page
    assert "O celular deixa de ver essa pasta." in page
