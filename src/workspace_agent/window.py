"""Abre o Code-OSS como janela desta cópia."""

from __future__ import annotations

import os
from collections.abc import Callable, Mapping
from pathlib import Path

from workspace_agent.copy_store import data_home, ensure_editor_dir
from workspace_agent.domain import Space
from workspace_agent.shortcut import repo_icon
from workspace_agent.spaces import space_dir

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


def space_profile_dir(root: Path, space_id: str) -> Path:
    """O `--user-data-dir` de um espaço: `espacos/<id>/editor`, com `extensions/` dentro."""
    return space_dir(root, space_id) / "editor"


def lobby_profile_dir(root: Path) -> Path:
    """O `--user-data-dir` do Início: `inicio/editor`, na raiz da máquina."""
    return root / "inicio" / "editor"


def window_environment(
    *,
    listener_url: str,
    credential: str,
    space_id: str = "",
    lobby: bool = False,
) -> dict[str, str]:
    """O que a extensão lê do ambiente: espaço, escuta local e credencial interna.

    Sem espaço e com `lobby`, a janela é o Início. A credencial vai só no ambiente do Electron.
    """
    env = {"WORKSPACE_AGENT_LISTENER": listener_url, "WORKSPACE_AGENT_CREDENTIAL": credential}
    if space_id:
        env["WORKSPACE_AGENT_ESPACO"] = space_id
    if lobby:
        env["WORKSPACE_AGENT_INICIO"] = "1"
    return env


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


def _dev_env(extra: Mapping[str, str] | None = None) -> dict[str, str]:
    env = dict(os.environ)
    env.pop("ELECTRON_RUN_AS_NODE", None)
    env.update(DEV_ENV)
    if extra:
        env.update(extra)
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
    prepare: bool = True,
    space: Space | None = None,
    lobby: bool = False,
    env: Mapping[str, str] | None = None,
) -> tuple[bool, object | None]:
    """Lança o Electron já compilado, sem `node`; o `code-oss` do PATH fica como alternativa.

    Com `prepare=False` não grava nada no diretório do editor e não espera: é o relançamento que
    entrega o pedido à janela já aberta com o mesmo `--user-data-dir`, que vem para a frente.
    Com `space`, a janela leva o nome e a cor do espaço; com `lobby`, é o Início, sem faixa nem barra.
    `env` acrescenta ao ambiente do Electron o espaço, a escuta local e a credencial.
    """
    root = code_oss if code_oss is not None else default_code_oss()
    electron = built_electron(root)
    editor = None if electron is not None else find_editor(which)
    if electron is None and editor is None:
        return False, None
    if prepare:
        ensure_editor_dir(
            profile_dir,
            space_name=space.name if space is not None else "",
            space_color=space.color if space is not None else "",
            lobby=lobby,
        )
    extension = extension_dir if extension_dir is not None else default_extension_dir()
    tail = [
        *(["--wait"] if prepare else []),
        f"--user-data-dir={profile_dir}",
        f"--extensions-dir={profile_dir / 'extensions'}",
        f"--extensionDevelopmentPath={extension}",
    ]
    if folder and folder.strip():
        tail.append(folder.strip())
    if electron is not None:
        args = [str(electron), *DEV_ARGS, *tail]
        return True, launch(args, cwd=str(root), env=_dev_env(env))
    # O `code-oss` do PATH herda o ambiente do processo, onde o runtime já pôs a escuta e a credencial.
    return True, launch([str(editor), *tail])
