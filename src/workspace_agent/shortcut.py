"""Atalho na área de trabalho e no menu de aplicações. O domínio não grava esses arquivos.

`scripts/instalar` chama `python -m workspace_agent.shortcut` no passo `atalho`.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

ENTRY = "workspace-agent.desktop"
FAILURES = {
    "missing_script": "O script scripts/abrir-janela desta cópia não está no disco.",
    "write_failed": "Não foi possível gravar o atalho.",
    "untrusted": "O atalho foi gravado, mas o ambiente não o marcou como confiável.",
}


def repo_script() -> Path:
    return Path(__file__).resolve().parents[2] / "scripts" / "abrir-janela"


def repo_icon() -> Path:
    root = Path(__file__).resolve().parents[2] / "docs" / "design"
    png = root / "icone.png"
    if png.is_file():
        return png
    return root / "icone.jpg"


def default_desktop() -> Path:
    override = os.environ.get("WORKSPACE_AGENT_DESKTOP", "").strip()
    if override:
        return Path(override)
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


def default_applications() -> Path:
    base = os.environ.get("XDG_DATA_HOME", "").strip()
    return (Path(base) if base else Path.home() / ".local" / "share") / "applications"


def install_shortcut(desktop: Path, script: Path) -> str | None:
    if not script.is_file():
        return "missing_script"
    target = desktop / ENTRY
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


def install_entries(desktop: Path, applications: Path, script: Path) -> str | None:
    """O mesmo lançador na área de trabalho e no menu de aplicações, os dois confiáveis."""
    for folder in (desktop, applications):
        error = install_shortcut(folder, script)
        if error:
            return error
    return None


def entries_ready(desktop: Path, applications: Path, script: Path) -> bool:
    if not script.is_file() or not os.access(script, os.X_OK):
        return False
    expected = _entry(script)
    for folder in (desktop, applications):
        target = folder / ENTRY
        try:
            if target.read_text(encoding="utf-8") != expected:
                return False
        except OSError:
            return False
        if not _trusted(target):
            return False
    return True


def _trusted(target: Path) -> bool:
    try:
        completed = subprocess.run(
            ["gio", "info", "-a", "metadata::trusted", str(target)],
            check=False,
            capture_output=True,
            text=True,
        )
    except OSError:
        return True
    if completed.returncode != 0:
        return True
    return "metadata::trusted: true" in completed.stdout


def _entry(script: Path) -> str:
    icon = repo_icon()
    return (
        "[Desktop Entry]\n"
        "Name=workspace-agent\n"
        "Comment=Abre o aplicativo desta cópia\n"
        f"Exec={script}\n"
        "Terminal=false\n"
        "Type=Application\n"
        f"Icon={icon}\n"
        "Categories=Development;\n"
        "StartupNotify=true\n"
        "StartupWMClass=code-oss\n"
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


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    desktop, applications, script = default_desktop(), default_applications(), repo_script()
    if "--verificar" in args:
        return 0 if entries_ready(desktop, applications, script) else 1
    error = install_entries(desktop, applications, script)
    if error:
        print(FAILURES.get(error, "Não foi possível gravar o atalho."), file=sys.stderr)
        return 1
    print(f"Atalho gravado em {desktop / ENTRY} e {applications / ENTRY}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
