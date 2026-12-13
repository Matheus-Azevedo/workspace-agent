"""Atalho da área de trabalho. O domínio não grava esse arquivo."""

from __future__ import annotations

import subprocess
from pathlib import Path


def repo_script() -> Path:
    return Path(__file__).resolve().parents[2] / "scripts" / "abrir-janela"


def repo_icon() -> Path:
    return Path(__file__).resolve().parents[2] / "docs" / "design" / "icone.jpg"


def default_desktop() -> Path:
    try:
        completed = subprocess.run(
            ["xdg-user-dir", "DESKTOP"],
            check=False,
            capture_output=True,
            text=True,
        )
    except OSError:
        completed = None
    found = completed.stdout.strip() if completed is not None and completed.returncode == 0 else ""
    if found:
        return Path(found)
    return Path.home() / "Desktop"


def install_shortcut(desktop: Path, script: Path) -> str | None:
    if not script.is_file():
        return "missing_script"
    target = desktop / "workspace-agent.desktop"
    try:
        desktop.mkdir(parents=True, exist_ok=True)
        target.write_text(_entry(script), encoding="utf-8")
        target.chmod(0o755)
        script.chmod(script.stat().st_mode | 0o111)
    except OSError:
        return "write_failed"
    if not _trust(target):
        return "untrusted"
    return None


def _entry(script: Path) -> str:
    return (
        "[Desktop Entry]\n"
        "Name=workspace-agent\n"
        "Comment=Abre o aplicativo desta cópia\n"
        f"Exec={script}\n"
        "Terminal=false\n"
        "Type=Application\n"
        f"Icon={repo_icon()}\n"
        "Categories=Development;\n"
        "StartupNotify=true\n"
    )


def _trust(target: Path) -> bool:
    """O GNOME só abre o lançador se ele estiver marcado como confiável."""
    try:
        completed = subprocess.run(
            ["gio", "set", "-t", "string", str(target), "metadata::trusted", "true"],
            check=False,
            capture_output=True,
        )
    except OSError:
        return True
    return completed.returncode == 0
