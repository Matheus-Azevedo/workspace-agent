import json
import socket
from pathlib import Path

from workspace_agent.__main__ import start, stop
from workspace_agent.shortcut import install_shortcut, repo_icon, repo_script


def _launch(_args: list[str]) -> None:
    return None


def _get(host: str, port: int) -> str:
    raw = "GET /editor/configuracoes HTTP/1.1\r\nHost: 127.0.0.1\r\nConnection: close\r\n\r\n".encode()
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


def test_settings_offers_install_after_app(tmp_path: Path) -> None:
    running = start(
        launch=_launch,
        which=lambda _name: None,
        profile_dir=tmp_path / "profile",
        folders_path=tmp_path / "folders.json",
        pick=lambda: None,
        key_path=tmp_path / "platform-key.json",
        phone_path=tmp_path / "phone-secret.json",
        home=("127.0.0.1", 0),
    )
    try:
        page = _get(running.listener.host, running.listener.port)
    finally:
        stop(running)

    payload = json.loads(page)
    tabs = payload["tabs"]
    assert tabs.index("App") < tabs.index("Área de trabalho")
    assert payload["desktop"]["text"].startswith("Verifica e instala o que este computador precisa")
    assert payload["desktop"]["button"] == "Instalar"
    assert payload["desktop"]["install"]["state"] == "idle"


def test_shortcut_points_at_this_copy(tmp_path: Path) -> None:
    script = tmp_path / "abrir-janela"
    script.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    desktop = tmp_path / "mesa"

    assert install_shortcut(desktop, script) in {None, "untrusted"}

    text = (desktop / "workspace-agent.desktop").read_text(encoding="utf-8")
    assert f"Exec={script}" in text
    assert f"Icon={repo_icon()}" in text
    assert repo_icon().suffix == ".png"
    assert "Terminal=false" in text
    assert "StartupWMClass=code-oss" in text
    assert script.stat().st_mode & 0o111
    assert repo_script().name == "abrir-janela"


def test_shortcut_reports_missing_script(tmp_path: Path) -> None:
    assert install_shortcut(tmp_path / "mesa", tmp_path / "ausente") == "missing_script"
    assert not (tmp_path / "mesa" / "workspace-agent.desktop").exists()
