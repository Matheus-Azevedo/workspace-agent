"""O que as abas de Configurações compartilham."""

from __future__ import annotations

import json
import subprocess
import threading
from collections.abc import Callable
from pathlib import Path

from workspace_agent.accounts import repos
from workspace_agent.accounts.cli_logins import CliLogins
from workspace_agent.core.copy_store import _write, key_file, read_accounts
from workspace_agent.tools import mcp_servers


Usage = Callable[[str], dict[str, object] | None]


def _read_json(path: Path) -> dict[str, object]:
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError):
        return {}
    return data if isinstance(data, dict) else {}


class SpaceContext:
    """O que as abas têm em comum: onde o espaço grava, a conta dele e o que o runtime liga por fora."""

    def __init__(self, root: Path, *, machine_root: Path | None, account: str | None, usage: Usage | None) -> None:
        # Raiz do espaço: MCP, plugins, repositórios, skills ligadas, worktrees e editor/.
        self.root = root
        # Raiz da máquina: contas, browser/ e pessoal/.
        self.machine_root = machine_root if machine_root is not None else root
        # A conta fixa do espaço. None só fora de um runtime (sem espaço): lê a do arquivo.
        self.account = account
        self.usage = usage
        self.extensions_dir = self.root / "editor" / "extensions"
        # Espaço com extensão: a frase do aviso de pasta errada, ou vazio (task 3.6, D5).
        self.extension_warning: Callable[[], str] | None = None
        self.last_profile: Path | None = None
        self.whoami: Callable[[str, str], str] | None = None
        self.list_repos: Callable[[str, str], list[dict[str, object]]] | None = None
        self.probe: Callable[[dict[str, object]], tuple[str, int]] | None = None
        self.probe_http: Callable[[str, dict[str, str]], tuple[str, int, str]] | None = None
        self.logins: mcp_servers.Logins | None = None
        self.repo_logins: repos.DeviceLogins | None = None
        self.open_url: Callable[[Path, str, str], bool] | None = None
        self.redirect = ""
        self.fetch_index: Callable[[], object] | None = None
        self.git_run: Callable[..., object] = subprocess.run
        self.background: Callable[[Callable[[], None]], None] = lambda work: threading.Thread(
            target=work, daemon=True
        ).start()
        self.note: Callable[[str, str, bool], None] = lambda _text, _part, _error: None
        self.toast: dict[str, object] | None = None
        # Logins começados e ainda sem resposta.
        self.starting = 0
        # O espaço desta janela (id, nome, cor) e o que o Início faz por ele: o lançador.
        self.space: dict[str, str] | None = None
        self.recreate_shortcut: Callable[[], str | None] | None = None
        # Confere a chave na conta (`GET /v1/me`). Sem ele, Trocar grava sem conferir: só fora do runtime.
        self.confirm: Callable[[str], object] | None = None
        # Só o runtime liga: a leitura do `gh` e do `glab` vai à rede.
        self.cli_logins: CliLogins | None = None
        self.claude_run = subprocess.run
        self.terminal: dict[str, str] | None = None

    @property
    def provider(self) -> str:
        found = (self.space or {}).get("provider")
        return found if isinstance(found, str) and found else "cursor"

    def own_account(self) -> str | None:
        """A conta do espaço. Dentro de um runtime ela vem do `Scope` e não muda."""
        if self.account is not None:
            return self.account or None
        doc = read_accounts(self.accounts_path())
        active = doc.get("active")
        return active if isinstance(active, str) else None

    def accounts_path(self) -> Path:
        return key_file(self.machine_root)

    def announce(self, text: str, part: str, error: bool) -> None:
        self.toast = {"text": text, "error": error}
        self.note(text, part, error)


class Shelf:
    """O `mcp.json` do espaço: servidores e plugins, com a trava de quem grava."""

    def __init__(self, ctx: SpaceContext) -> None:
        self.ctx = ctx
        self.lock = threading.RLock()

    def servers(self) -> list[dict[str, object]]:
        raw = _read_json(self.ctx.root / "mcp.json").get("servers")
        return [item for item in raw if isinstance(item, dict)] if isinstance(raw, list) else []

    def plugins(self) -> list[dict[str, object]]:
        raw = _read_json(self.ctx.root / "mcp.json").get("plugins")
        return [item for item in raw if isinstance(item, dict)] if isinstance(raw, list) else []

    def store(self, servers: list[dict[str, object]], plugins: list[dict[str, object]]) -> None:
        document = {"servers": servers, "plugins": plugins}
        _write(self.ctx.root / "mcp.json", document, mcp_servers.is_private(document))

    def mine(self, item: dict[str, object], account: str | None = None) -> bool:
        """Dentro do espaço, tudo é do espaço; o campo `account` só recusa item de outra conta."""
        owner = item.get("account")
        expected = account if account is not None else self.ctx.own_account()
        return owner == expected or owner in {None, ""}

    def plugins_on(self, account: str | None) -> list[dict[str, object]]:
        return [
            item
            for item in self.plugins()
            if self.mine(item, account) and item.get("enabled") is True and isinstance(item.get("path"), str) and item.get("path")
        ]
