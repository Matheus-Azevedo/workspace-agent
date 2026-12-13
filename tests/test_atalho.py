import json
import socket
from pathlib import Path

from workspace_agent.__main__ import start, stop
from workspace_agent.shortcut import repo_icon, repo_script


def _launch(_args: list[str]) -> None:
    return None


def _exchange(host: str, port: int, raw: bytes) -> str:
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
    raw = f"GET /editor/configuracoes HTTP/1.1\r\nHost: 127.0.0.1\r\nConnection: close\r\n\r\n".encode()
    return _exchange(host, port, raw)


def _post(host: str, port: int) -> str:
    raw = (
        "POST /atalho HTTP/1.1\r\nHost: 127.0.0.1\r\n"
        "Content-Length: 0\r\nConnection: close\r\n\r\n"
    ).encode()
    return _exchange(host, port, raw)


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
        desktop=tmp_path / "mesa",
        **kwargs,
    )


def test_settings_offers_desktop_shortcut(tmp_path: Path) -> None:
    running = _up(tmp_path)
    try:
        page = _get(running.listener.host, running.listener.port)
    finally:
        stop(running)

    payload = json.loads(page)
    tabs = payload["tabs"]
    assert tabs.index("App") < tabs.index("Área de trabalho")
    assert payload["desktop"]["text"].startswith("Grava um lançador que abre esta cópia.")
    assert payload["desktop"]["button"] == "Criar atalho"


def test_shortcut_button_writes_this_copy(tmp_path: Path) -> None:
    running = _up(tmp_path)
    try:
        page = _post(running.listener.host, running.listener.port)
    finally:
        stop(running)

    target = tmp_path / "mesa" / "workspace-agent.desktop"
    assert target.is_file()
    text = target.read_text(encoding="utf-8")
    assert f"Exec={repo_script()}" in text
    assert f"Icon={repo_icon()}" in text
    assert "Atalho criado na área de trabalho." in page


def test_settings_shortcut_announces_without_the_path(tmp_path: Path) -> None:
    from workspace_agent.domain import Catalog
    from workspace_agent.editor_settings import EditorSettings
    from workspace_agent.folders import Folders
    from workspace_agent.phone import Phone
    from workspace_agent.tunnel import Tunnel

    script = tmp_path / "abrir-janela"
    script.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    script.chmod(0o755)
    board = EditorSettings(tmp_path)
    folders = Folders(Catalog(), tmp_path / "folders.json")
    phone = Phone(tmp_path / "phone.json")
    desktop = tmp_path / "mesa"
    assert (
        board.apply(
            {"action": "shortcut"},
            folders=folders,
            phone=phone,
            tunnel=Tunnel(lambda *_args: None),
            pick=lambda: None,
            desktop=desktop,
            script=script,
        )
        is None
    )
    shown = board.document(folders, phone, None, Tunnel(lambda *_args: None))
    assert shown["toast"] == {"text": "Atalho criado na área de trabalho.", "error": False}
    assert "Desktop" not in str(shown["toast"]["text"])
    assert "/" not in str(shown["toast"]["text"])
    again = board.document(folders, phone, None, Tunnel(lambda *_args: None))
    assert again["toast"] is None
    assert (desktop / "workspace-agent.desktop").is_file()


def test_shortcut_button_reports_missing_script(tmp_path: Path) -> None:
    running = _up(tmp_path, shortcut_script=tmp_path / "ausente")
    try:
        page = _post(running.listener.host, running.listener.port)
    finally:
        stop(running)

    assert not (tmp_path / "mesa" / "workspace-agent.desktop").exists()
    assert "Não foi possível criar o atalho." in page
