"""Abre o Code-OSS como janela desta cópia."""

from __future__ import annotations

import os
import subprocess
from collections.abc import Callable, Mapping
from pathlib import Path

from workspace_agent.core.claude_env import inherited_from_claude
from workspace_agent.core.copy_store import data_home, ensure_editor_dir
from workspace_agent.core.domain import Space, is_extension
from workspace_agent.desktop.shortcut import repo_icon
from workspace_agent.core.spaces import space_dir

EDITORS = ("code-oss",)
ELECTRON = Path(".build") / "electron" / "code-oss"
# O editor já pronto, dentro de uma versão publicada. Abre sem o modo de desenvolvimento.
PACKED = Path("VSCode-linux-x64") / "code-oss"
# O que o `scripts/code.sh` do editor exporta antes de lançar o Electron.
DEV_ENV = {
    "NODE_ENV": "development",
    "VSCODE_DEV": "1",
    "VSCODE_CLI": "1",
    "ELECTRON_ENABLE_STACK_DUMPING": "1",
    "ELECTRON_ENABLE_LOGGING": "1",
}
# `--force-user-env`: com `VSCODE_CLI=1` o editor não lê o ambiente do shell, e o PATH fica sem o Node do nvm.
DEV_ARGS = (".", "--disable-extension=vscode.vscode-api-tests", "--force-user-env")
NO_SANDBOX = "--no-sandbox"
# A sandbox precisa de um user namespace. O Ubuntu só o permite a programa com perfil do AppArmor, e a permissão
# depende de quem lançou o processo: por isso a pergunta é feita ao próprio Electron, no contexto de agora.
SANDBOX_PROBE = (
    'const r=require("child_process").spawnSync("unshare",["-Ur","true"]);process.exit(r.status===0?0:1)'
)

Launch = Callable[..., object]
Which = Callable[[str], str | None]
Sandbox = Callable[[Path], bool]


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
    config_dir: str = "",
) -> dict[str, str]:
    """O que a extensão lê do ambiente: espaço, escuta local e credencial interna.

    Sem espaço e com `lobby`, a janela é o Início. A credencial vai só no ambiente do Electron.
    `config_dir` é a pasta absoluta de uma conta de extensão que não é a padrão: só pelo ambiente da janela o
    terminal e os processos nativos a recebem (spike 1.2); a conta padrão fica sem a variável.
    """
    env = {"WORKSPACE_AGENT_LISTENER": listener_url, "WORKSPACE_AGENT_CREDENTIAL": credential}
    if space_id:
        env["WORKSPACE_AGENT_ESPACO"] = space_id
    if lobby:
        env["WORKSPACE_AGENT_INICIO"] = "1"
    if config_dir:
        env["CLAUDE_CONFIG_DIR"] = config_dir
    return env


def window_unset(
    provider: str, default_account: bool, environ: Mapping[str, str] | None = None
) -> tuple[str, ...]:
    """O que sai do ambiente da janela do espaço com extensão; vazio para os outros provedores.

    Chave da Anthropic e tudo o que uma sessão do Claude Code de fora deixou herdado (`CLAUDECODE`, `CLAUDE_CODE_*`:
    socket e token da sessão). `CLAUDE_CONFIG_DIR` herdado sai sempre: a conta padrão usa o `~/.claude` e as
    outras recebem a pasta delas em `env`, que vence o que foi tirado. Assim nunca sobra a pasta de outra conta.
    """
    if not is_extension(provider):
        return ()
    return inherited_from_claude(os.environ if environ is None else environ)


def default_extension_dir() -> Path:
    return Path(__file__).resolve().parents[3] / "editor-extension"


def default_code_oss() -> Path:
    """O editor montado em `.editor`, ou o que `WORKSPACE_AGENT_CODE_OSS` indicar."""
    override = os.environ.get("WORKSPACE_AGENT_CODE_OSS", "").strip()
    if override:
        return Path(override)
    return Path(__file__).resolve().parents[3] / ".editor"


def packed_editor() -> Path | None:
    """O editor pronto desta cópia. `WORKSPACE_AGENT_CODE_OSS` continua a vencer."""
    if os.environ.get("WORKSPACE_AGENT_CODE_OSS", "").strip():
        return None
    binary = Path(__file__).resolve().parents[3] / PACKED
    return binary if binary.is_file() and os.access(binary, os.X_OK) else None


def built_electron(code_oss: Path) -> Path | None:
    binary = code_oss / ELECTRON
    if binary.is_file() and os.access(binary, os.X_OK):
        return binary
    return None


def sandbox_works(electron: Path) -> bool:
    """Se o Electron consegue ligar a sandbox. Sem ela funcionar, ele aborta em vez de abrir a janela."""
    env = {**os.environ, "ELECTRON_RUN_AS_NODE": "1"}
    try:
        done = subprocess.run(
            [str(electron), "-e", SANDBOX_PROBE], env=env, capture_output=True, timeout=10, check=False
        )
    except (OSError, subprocess.SubprocessError):
        return False
    return done.returncode == 0


def find_editor(which: Which) -> str | None:
    for name in EDITORS:
        found = which(name)
        if found:
            return found
    return None


def _editor_env(extra: Mapping[str, str] | None, unset: tuple[str, ...], *, packed: bool) -> dict[str, str]:
    env = dict(os.environ)
    env.pop("ELECTRON_RUN_AS_NODE", None)
    for name in unset:
        env.pop(name, None)
    if packed:
        # Quem abre pode ter sido um editor de desenvolvimento: o modo dele não passa para este.
        for name in DEV_ENV:
            env.pop(name, None)
    else:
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
    unset: tuple[str, ...] = (),
    sandbox: Sandbox = sandbox_works,
    claude_wrapper: str = "",
) -> tuple[bool, object | None]:
    """Lança o editor pronto ou o Electron já compilado, sem `node`; o `code-oss` do PATH fica como alternativa.

    Com `prepare=False` não grava nada no diretório do editor e não espera: é o relançamento que
    entrega o pedido à janela já aberta com o mesmo `--user-data-dir`, que vem para a frente.
    Com `space`, a janela leva o nome e a cor do espaço; com `lobby`, é o Início, sem faixa nem barra.
    `env` acrescenta ao ambiente do Electron o espaço, a escuta local e a credencial; `unset` tira nomes do que
    seria herdado (antes de `env`, que vence), nos dois ramos. `sandbox` diz se a do Electron funciona aqui; só
    quando não funciona a janela abre sem ela. `claude_wrapper` é o lançador da ponte do Claude, ou vazio.
    """
    root = code_oss if code_oss is not None else default_code_oss()
    packed = packed_editor() if code_oss is None else None
    electron = packed if packed is not None else built_electron(root)
    editor = None if electron is not None else find_editor(which)
    if electron is None and editor is None:
        return False, None
    if prepare:
        ensure_editor_dir(
            profile_dir,
            space_name=space.name if space is not None else "",
            space_color=space.color if space is not None else "",
            lobby=lobby,
            extension=space is not None and is_extension(space.provider),
            claude_wrapper=claude_wrapper,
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
        mode = () if packed is not None else DEV_ARGS
        args = [str(electron), *mode, *([] if sandbox(electron) else [NO_SANDBOX]), *tail]
        # O pronto abre na pasta da pessoa: a dele pode ser trocada por outra versão.
        where = str(Path.home()) if packed is not None else str(root)
        return True, launch(args, cwd=where, env=_editor_env(env, unset, packed=packed is not None))
    # O `code-oss` do PATH herda o ambiente do processo, onde o runtime já pôs a escuta e a credencial.
    if not unset:
        return True, launch([str(editor), *tail])
    cleaned = {name: value for name, value in os.environ.items() if name not in unset}
    cleaned.update(env or {})
    return True, launch([str(editor), *tail], env=cleaned)
