"""A pasta de configuração de uma conta de extensão do Claude (D2). Puro: raiz de dados e `home` vêm de fora.

A conta de extensão é uma pasta (`CLAUDE_CONFIG_DIR`) onde a extensão guarda o login e as sessões. O app só
resolve o caminho e cria a pasta vazia de uma conta nova; nunca lê, copia nem grava o que a extensão põe nela,
e nunca a apaga. Sem rede, sem segredo.
"""

from __future__ import annotations

import os
from collections.abc import Iterable
from pathlib import Path

from workspace_agent.core.domain import EXTENSION_PROVIDER, provider_from

CONFIG_ROOT = "contas-claude"
DEFAULT_CONFIG = "default"
DEFAULT_FOLDER = ".claude"


def safe_account_id(account_id: str) -> bool:
    """O id vem do app. Mesmo assim, o que tem barra, `..`, nulo ou é vazio nunca vira caminho."""
    return (
        bool(account_id)
        and account_id not in {".", ".."}
        and "/" not in account_id
        and "\\" not in account_id
        and "\x00" not in account_id
    )


def config_root(machine: Path) -> Path:
    return machine / CONFIG_ROOT


def own_config(account_id: str) -> str:
    """O `configDir` gravado de uma conta com pasta própria."""
    return f"{CONFIG_ROOT}/{account_id}"


def config_dir_of(machine: Path, record: dict[str, object] | None, home: Path) -> Path | None:
    """A pasta de configuração da conta de extensão, ou `None` se o registro não a dá com segurança.

    `default` é `<home>/.claude`; `contas-claude/<id>` fica sob a raiz de dados e é recusada se o id sai dela
    (`..`, barra) ou se a pasta, ou `contas-claude`, é link simbólico. A pasta não precisa existir ainda.
    """
    if record is None or provider_from(record.get("provider")) != EXTENSION_PROVIDER:
        return None
    raw = record.get("configDir")
    if not isinstance(raw, str):
        return None
    if raw == DEFAULT_CONFIG:
        return home / DEFAULT_FOLDER
    prefix = CONFIG_ROOT + "/"
    if not raw.startswith(prefix):
        return None
    account_id = raw[len(prefix) :]
    if not safe_account_id(account_id):
        return None
    return _inside(machine, account_id)


def _inside(machine: Path, account_id: str) -> Path | None:
    root = config_root(machine)
    folder = root / account_id
    if root.is_symlink() or folder.is_symlink():
        return None
    # O caminho resolvido tem de ficar exatamente um nível abaixo de `contas-claude/` real.
    if Path(os.path.realpath(folder)) != Path(os.path.realpath(root)) / account_id:
        return None
    return folder


def create_account_dir(machine: Path, account_id: str) -> Path:
    """Cria `contas-claude/<id>/` vazia, `0700`. Só ela: nada em `espacos/`. `ValueError` se o id não vale.

    `FileExistsError` se a pasta já existe: o id é novo, e uma pasta de conta apagada antes (que o app não
    apaga) nunca é reaproveitada sem a pessoa saber.
    """
    if not safe_account_id(account_id):
        raise ValueError("id")
    root = config_root(machine)
    if root.is_symlink():
        raise ValueError("raiz")
    root.mkdir(parents=True, mode=0o700, exist_ok=True)
    folder = _inside(machine, account_id)
    if folder is None:
        raise ValueError("pasta")
    folder.mkdir(mode=0o700)
    os.chmod(folder, 0o700)
    return folder


def has_default_account(accounts: Iterable[object]) -> bool:
    """Já existe a conta padrão da máquina (`configDir: default`)? No máximo uma."""
    return any(
        isinstance(item, dict)
        and provider_from(item.get("provider")) == EXTENSION_PROVIDER
        and item.get("configDir") == DEFAULT_CONFIG
        for item in accounts
    )
