"""Lançadores na área de trabalho e no menu de aplicações. O domínio não grava esses arquivos.

O lançador geral `workspace-agent.desktop` abre o Início. O de um espaço, `workspace-agent-<id>.desktop`,
abre o editor direto naquele espaço. `scripts/instalar` chama `python -m workspace_agent.desktop.shortcut` no
passo `atalho`: grava o geral e repara os lançadores de espaço que já existem, sem criar nenhum.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

from workspace_agent.core.domain import Space

ENTRY = "workspace-agent.desktop"
# Onde ficam as versões instaladas, na pasta de dados, e o atalho para a que está em uso.
VERSIONS = "versoes"
CURRENT = "atual"
GENERAL_NAME = "workspace-agent"
GENERAL_COMMENT = "Abre o Início do workspace-agent"
SPACE_COMMENT = "Abre este espaço do workspace-agent"
FAILURES = {
    "missing_script": "O script scripts/abrir-janela desta cópia não está no disco.",
    "write_failed": "Não foi possível gravar o atalho.",
    "untrusted": "O atalho foi gravado, mas o ambiente não o marcou como confiável.",
}


def stable_root() -> Path:
    """A raiz desta cópia. Numa versão instalada, passa pelo atalho `atual`: os lançadores valem depois da troca."""
    root = Path(__file__).resolve().parents[3]
    link = root.parent / CURRENT
    return link if root.parent.name == VERSIONS and link.is_symlink() else root


def repo_script() -> Path:
    return stable_root() / "scripts" / "abrir-janela"


def repo_icon() -> Path:
    root = stable_root() / "docs" / "design"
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


def space_entry(space_id: str) -> str:
    """O nome do arquivo do lançador de um espaço."""
    return f"workspace-agent-{space_id}.desktop"


def _target(folder: Path, space: Space | None) -> Path:
    return folder / (space_entry(space.id) if space is not None else ENTRY)


def install_shortcut(desktop: Path, script: Path, space: Space | None = None) -> str | None:
    if not script.is_file():
        return "missing_script"
    target = _target(desktop, space)
    try:
        desktop.mkdir(parents=True, exist_ok=True)
        target.write_text(_entry(script, space), encoding="utf-8")
        target.chmod(0o755)
        script.chmod(script.stat().st_mode | 0o111)
    except OSError:
        return "write_failed"
    if not _trust(target):
        return "untrusted"
    return None


def install_entries(
    desktop: Path,
    applications: Path,
    script: Path,
    space: Space | None = None,
) -> str | None:
    """O mesmo lançador na área de trabalho e no menu de aplicações, os dois confiáveis.

    Sem `space`, o geral (abre o Início). Com `space`, o do espaço. `untrusted` não desfaz nada: o arquivo
    já foi gravado nas duas pastas quando ele volta.
    """
    result: str | None = None
    for folder in (desktop, applications):
        error = install_shortcut(folder, script, space)
        if error == "untrusted":
            result = error
            continue
        if error:
            return error
    return result


def remove_space_entries(desktop: Path, applications: Path, space_id: str) -> None:
    """Apagar o espaço tira o lançador das duas pastas."""
    for folder in (desktop, applications):
        try:
            (folder / space_entry(space_id)).unlink(missing_ok=True)
        except OSError:
            continue


def entries_ready(
    desktop: Path,
    applications: Path,
    script: Path,
    space: Space | None = None,
) -> bool:
    if not script.is_file() or not os.access(script, os.X_OK):
        return False
    expected = _entry(script, space)
    for folder in (desktop, applications):
        target = _target(folder, space)
        try:
            if target.read_text(encoding="utf-8") != expected:
                return False
        except OSError:
            return False
        if not _trusted(target):
            return False
    return True


def space_entries_stale(
    desktop: Path,
    applications: Path,
    script: Path,
    spaces: list[Space],
) -> list[Space]:
    """Os espaços cujo lançador existe numa das pastas e não é o desta cópia. Não cria lançador novo."""
    stale: list[Space] = []
    for space in spaces:
        expected = _entry(script, space)
        for folder in (desktop, applications):
            target = _target(folder, space)
            if not target.is_file():
                continue
            try:
                if target.read_text(encoding="utf-8") != expected:
                    stale.append(space)
                    break
            except OSError:
                stale.append(space)
                break
    return stale


def repair_space_entries(
    desktop: Path,
    applications: Path,
    script: Path,
    spaces: list[Space],
) -> str | None:
    """Regrava, onde já existe, o lançador de espaço que aponta para outro caminho ou nome."""
    result: str | None = None
    for space in space_entries_stale(desktop, applications, script, spaces):
        for folder in (desktop, applications):
            if not _target(folder, space).is_file():
                continue
            error = install_shortcut(folder, script, space)
            if error == "untrusted":
                result = result or error
            elif error:
                return error
    return result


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


def _entry(script: Path, space: Space | None = None) -> str:
    icon = repo_icon()
    if space is None:
        name, comment, command = GENERAL_NAME, GENERAL_COMMENT, str(script)
    else:
        name = " ".join(space.name.split()) or space.id
        comment, command = SPACE_COMMENT, f"{script} --espaco {space.id}"
    return (
        "[Desktop Entry]\n"
        f"Name={name}\n"
        f"Comment={comment}\n"
        f"Exec={command}\n"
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


def launcher_for(space: Space) -> str | None:
    """Criar espaço e Recriar atalho: grava o lançador do espaço nas duas pastas. `None` se deu certo."""
    return install_entries(default_desktop(), default_applications(), repo_script(), space)


def main(argv: list[str] | None = None) -> int:
    from workspace_agent.core.copy_store import data_home
    from workspace_agent.core.spaces import list_spaces

    args = sys.argv[1:] if argv is None else argv
    desktop, applications, script = default_desktop(), default_applications(), repo_script()
    existing = list_spaces(data_home())
    if "--verificar" in args:
        ready = entries_ready(desktop, applications, script)
        return 0 if ready and not space_entries_stale(desktop, applications, script, existing) else 1
    error = install_entries(desktop, applications, script)
    repaired = repair_space_entries(desktop, applications, script, existing) if error in {None, "untrusted"} else None
    error = error or repaired
    if error and error != "untrusted":
        print(FAILURES.get(error, "Não foi possível gravar o atalho."), file=sys.stderr)
        return 1
    if error:
        print(FAILURES["untrusted"], file=sys.stderr)
        return 1
    print(f"Lançador do Início gravado em {desktop / ENTRY} e {applications / ENTRY}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
