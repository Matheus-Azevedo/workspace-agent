"""As pastas de `src/workspace_agent` só dependem das que estão abaixo delas (docs/03-arquitetura-e-stack.md)."""

from __future__ import annotations

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "src" / "workspace_agent"
# Cada pasta e as que ela pode importar.
MAY_IMPORT: dict[str, set[str]] = {
    "core": set(),
    "tools": {"core"},
    "accounts": {"core"},
    "agent": {"core"},
    "network": {"core"},
    "desktop": {"core"},
    "claude": {"core", "tools", "agent"},
    "space": {"core", "tools", "accounts", "agent", "network", "claude"},
    "machine": {"core", "tools", "accounts", "agent", "network", "desktop", "claude", "space"},
}
# A volta que já existia antes das pastas; sai quando `copy_store` for dividido.
KNOWN = {("core/copy_store.py", "tools")}


def _imported(path: Path) -> set[str]:
    found: set[str] = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        names: list[str] = []
        if isinstance(node, ast.ImportFrom):
            assert node.level == 0, f"import relativo em {path.name}"
            if node.module == "workspace_agent":
                names = [f"workspace_agent.{alias.name}" for alias in node.names]
            else:
                names = [node.module or ""]
        elif isinstance(node, ast.Import):
            names = [alias.name for alias in node.names]
        found |= {name.split(".")[1] for name in names if name.startswith("workspace_agent.")}
    return found


def test_every_module_lives_in_a_known_folder() -> None:
    folders = {path.name for path in ROOT.iterdir() if path.is_dir() and path.name != "__pycache__"}
    assert folders == set(MAY_IMPORT)
    assert {path.name for path in ROOT.glob("*.py")} == {"__init__.py", "__main__.py", "application.py", "guia.py"}


def test_folders_only_import_what_is_below() -> None:
    crossed = {
        (str(path.relative_to(ROOT)), other)
        for folder, allowed in MAY_IMPORT.items()
        for path in (ROOT / folder).rglob("*.py")
        for other in _imported(path) - allowed - {folder}
    }
    assert crossed == KNOWN
