"""Abre o Code-OSS como janela desta cópia."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from workspace_agent.copy_store import data_home, ensure_editor_dir

EDITORS = ("code-oss",)

Launch = Callable[[list[str]], object]
Which = Callable[[str], str | None]


def default_profile_dir() -> Path:
    return data_home() / "editor"


def default_extension_dir() -> Path:
    return Path(__file__).resolve().parents[2] / "editor-extension"


def find_editor(which: Which) -> str | None:
    for name in EDITORS:
        found = which(name)
        if found:
            return found
    return None


def open_window(
    *,
    launch: Launch,
    which: Which,
    profile_dir: Path,
    extension_dir: Path | None = None,
    folder: str | None = None,
) -> tuple[bool, object | None]:
    editor = find_editor(which)
    if editor is None:
        return False, None
    ensure_editor_dir(profile_dir)
    extension = extension_dir if extension_dir is not None else default_extension_dir()
    args = [
        editor,
        "--wait",
        f"--user-data-dir={profile_dir}",
        f"--extensions-dir={profile_dir / 'extensions'}",
        f"--extensionDevelopmentPath={extension}",
    ]
    if folder and folder.strip():
        args.append(folder.strip())
    return True, launch(args)
