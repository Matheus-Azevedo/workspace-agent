"""A primeira instalação: monta a versão já baixada e a deixa em uso.

`scripts/instalar-pronto` baixa o pacote, confere e chama este módulo com o `src` que veio nele, no Python do
sistema: aqui só entra a biblioteca padrão. Depois disto, quem cuida das versões é a página Atualizações.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from workspace_agent.core.copy_store import data_home
from workspace_agent.core.spaces import SpaceLock
from workspace_agent.desktop.shortcut import CURRENT, VERSIONS
from workspace_agent.machine.prepare import BAD_PACKAGE, INTERRUPTED, LOCK, Preparation, Run
from workspace_agent.machine.updates import Release, version_key

ALREADY = "O workspace-agent já está instalado. Para atualizar, use a página Atualizações do Início."
BUSY = "Outra instalação está em curso. Espere ela terminar."


def release_from(manifest: Path, package: Path) -> Release:
    """A versão descrita pela ficha publicada, com o tamanho do arquivo que está no disco."""
    found = json.loads(manifest.read_text(encoding="utf-8"))
    fields = [found.get(name) if isinstance(found, dict) else None for name in ("programa", "editor", "arquivo", "sha256")]
    version, editor, file, sha256 = (field if isinstance(field, str) else "" for field in fields)
    if version_key(version) is None or version.startswith("v") or not editor or file != package.name:
        raise ValueError(manifest)
    return Release(version, editor, file, package.stat().st_size, "", sha256, f"v{version}")


def install(root: Path, manifest: Path, package: Path, *, run: Run | None = None) -> str:
    """Devolve a frase da falha, ou vazio com `versoes/atual` apontando para a versão montada."""
    try:
        release = release_from(manifest, package)
    except (OSError, ValueError):
        return BAD_PACKAGE
    base = root / VERSIONS
    base.mkdir(parents=True, exist_ok=True)
    lock = SpaceLock(base / LOCK)
    if not lock.acquire():
        return BUSY
    try:
        link = base / CURRENT
        if link.is_symlink() or link.exists():
            return ALREADY
        work = Preparation(root, release, opener=lambda _url: package.open("rb"), run=run)
        if work.work() != "ready":
            return work.failure or INTERRUPTED
        link.symlink_to(release.version)
        return ""
    finally:
        lock.release()


def main(arguments: list[str]) -> int:
    if len(arguments) != 2:
        print("Uso: python -m workspace_agent.machine.first FICHA PACOTE", file=sys.stderr)
        return 2
    failure = install(data_home(), Path(arguments[0]), Path(arguments[1]))
    if failure:
        print(failure, file=sys.stderr)
    return 1 if failure else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
