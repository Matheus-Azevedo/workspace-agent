"""Abre o Code-OSS como janela desta cópia."""

from __future__ import annotations

import os
from collections.abc import Callable
from pathlib import Path

from workspace_agent.copy_store import data_home, ensure_editor_dir
from workspace_agent.shortcut import repo_icon

EDITORS = ("code-oss",)
ELECTRON = Path(".build") / "electron" / "code-oss"
# O que `../code-oss/scripts/code.sh` exporta antes de lançar o Electron.
DEV_ENV = {
    "NODE_ENV": "development",
    "VSCODE_DEV": "1",
    "VSCODE_CLI": "1",
    "ELECTRON_ENABLE_STACK_DUMPING": "1",
    "ELECTRON_ENABLE_LOGGING": "1",
}
DEV_ARGS = (".", "--disable-extension=vscode.vscode-api-tests", "--no-sandbox")

Launch = Callable[..., object]
Which = Callable[[str], str | None]


def default_profile_dir() -> Path:
    return data_home() / "editor"


def default_extension_dir() -> Path:
    return Path(__file__).resolve().parents[2] / "editor-extension"


def default_code_oss() -> Path:
    """O clone do editor ao lado desta cópia, ou o que `WORKSPACE_AGENT_CODE_OSS` indicar."""
    override = os.environ.get("WORKSPACE_AGENT_CODE_OSS", "").strip()
    if override:
        return Path(override)
    return Path(__file__).resolve().parents[3] / "code-oss"


def built_electron(code_oss: Path) -> Path | None:
    binary = code_oss / ELECTRON
    if binary.is_file() and os.access(binary, os.X_OK):
        return binary
    return None


def find_editor(which: Which) -> str | None:
    for name in EDITORS:
        found = which(name)
        if found:
            return found
    return None


def _dev_env() -> dict[str, str]:
    env = dict(os.environ)
    env.pop("ELECTRON_RUN_AS_NODE", None)
    env.update(DEV_ENV)
    icon = repo_icon()
    if icon.is_file():
        env["WORKSPACE_AGENT_ICON"] = str(icon)
    return env


def open_window(
    *,
    launch: Launch,
    which: Which,
    profile_dir: Path,
    extension_dir: Path | None = None,
    folder: str | None = None,
    code_oss: Path | None = None,
) -> tuple[bool, object | None]:
    """Lança o Electron já compilado, sem `node`; o `code-oss` do PATH fica como alternativa."""
    root = code_oss if code_oss is not None else default_code_oss()
    electron = built_electron(root)
    editor = None if electron is not None else find_editor(which)
    if electron is None and editor is None:
        return False, None
    ensure_editor_dir(profile_dir)
    extension = extension_dir if extension_dir is not None else default_extension_dir()
    tail = [
        "--wait",
        f"--user-data-dir={profile_dir}",
        f"--extensions-dir={profile_dir / 'extensions'}",
        f"--extensionDevelopmentPath={extension}",
    ]
    if folder and folder.strip():
        tail.append(folder.strip())
    if electron is not None:
        args = [str(electron), *DEV_ARGS, *tail]
        return True, launch(args, cwd=str(root), env=_dev_env())
    return True, launch([str(editor), *tail])
