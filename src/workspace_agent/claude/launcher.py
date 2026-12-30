"""O lançador da ponte: o programa que a extensão do Claude chama, gravado na pasta do espaço (ADR-011)."""

from __future__ import annotations

import os
import shlex
import sys
from pathlib import Path

from workspace_agent.claude import bridge
from workspace_agent.core.copy_store import CLAUDE_LAUNCHER

BRIDGES = "ponte"


def bridges_dir(space_root: Path) -> Path:
    return space_root / BRIDGES


def launcher_text(space_root: Path, python: str, script: Path) -> str:
    """Sem o Python ou sem a ponte (o programa mudou de versão), o Claude abre direto, só na janela."""
    interpreter, program = shlex.quote(python), shlex.quote(str(script))
    return (
        "#!/bin/sh\n"
        "# Gravado pelo Workspace Agent. Sai quando «Claude pelo celular» é desligado no Início.\n"
        f"if [ -x {interpreter} ] && [ -r {program} ]; then\n"
        f"  exec {interpreter} -I {program} {shlex.quote(str(bridges_dir(space_root)))} \"$@\"\n"
        "fi\n"
        'exec "$@"\n'
    )


def write_launcher(space_root: Path, python: str = sys.executable, script: Path | None = None) -> str:
    """O caminho do lançador, ou vazio se não deu para gravar: aí a janela abre sem a ponte."""
    path = space_root / CLAUDE_LAUNCHER
    fresh = path.with_name(path.name + ".novo")
    try:
        fresh.write_text(launcher_text(space_root, python, script or Path(bridge.__file__).resolve()), encoding="utf-8")
        fresh.chmod(0o700)
        os.replace(fresh, path)
    except OSError:
        return ""
    return str(path)
