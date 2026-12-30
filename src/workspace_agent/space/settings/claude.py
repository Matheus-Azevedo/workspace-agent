"""O que é da conta do Claude, no espaço com a extensão."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from workspace_agent.claude import claude_config
from workspace_agent.claude.extension_account import config_dir_of
from workspace_agent.core.copy_store import read_accounts
from workspace_agent.core.folders import Folders
from workspace_agent.space.settings.context import SpaceContext
from workspace_agent.space.settings.texts import CLAUDE_BUSY, NO_ACCOUNT


class ClaudeTab:
    """O que é da conta do Claude, no espaço com a extensão."""

    def __init__(self, ctx: SpaceContext) -> None:
        self.ctx = ctx
        self.claude_notice = ""
        self.claude_busy = ""
        self.claude_draft: dict[str, object] | None = None

    def _config(self, folders: Folders) -> claude_config.ClaudeConfig | None:
        account = self.ctx.own_account()
        records = read_accounts(self.ctx.accounts_path()).get("accounts")
        record = next((item for item in records if item.get("id") == account), None)
        config = config_dir_of(self.ctx.machine_root, record, Path.home())
        if config is None:
            return None
        return claude_config.ClaudeConfig(
            config,
            home=Path.home(),
            folders={item.name: Path(item.path) for item in folders.list()},
            binary=claude_config.find_binary((self.ctx.extensions_dir, Path.home() / ".cursor" / "extensions")),
            run=self.ctx.claude_run,
        )

    def document(self, folders: Folders) -> dict[str, object]:
        claude = self._config(folders)
        if claude is None:
            return {"servers": [], "connectors": [], "plugins": [], "skills": [], "folders": [], "notice": NO_ACCOUNT}
        return {
            "servers": claude.servers(),
            "connectors": claude.connectors(),
            "plugins": claude.plugins(),
            "skills": claude.skills(),
            "folders": list(claude.folders),
            "notice": self.claude_notice,
            "busy": self.claude_busy,
        }

    def act(self, kind: str, action: dict[str, object], folders: Folders) -> str | None:
        claude = self._config(folders)
        if claude is None:
            return "missing"
        self.claude_notice = ""
        name = str(action.get("name") or "")
        try:
            if kind == "claudeSaveServer":
                claude.save_server(action)
            elif kind == "claudeRemoveServer":
                claude.remove_server(action)
            elif kind in {"claudeLogin", "claudeLogout"}:
                command, cwd = claude.login_command(action, "login" if kind == "claudeLogin" else "logout")
                self.ctx.terminal = {"name": f"MCP {name}", "command": command, "cwd": cwd}
            elif kind == "claudePlugin":
                op = str(action.get("op") or "")
                return self._later(f"Plugin {name}", lambda: claude.plugin(op, name))
            elif kind == "claudeMarketplace":
                source = str(action.get("source") or "").strip()
                return self._later("Marketplace", lambda: claude.add_marketplace(source))
            elif kind == "claudeReadSkill":
                self.claude_draft = {
                    "name": name,
                    "group": action.get("group"),
                    "folder": action.get("folder"),
                    "content": claude.read_skill(action),
                }
            elif kind == "claudeSaveSkill":
                claude.save_skill(action)
            elif kind == "claudeDeleteSkill":
                claude.delete_skill(action)
            else:
                return "unknown"
        except claude_config.Refused as refused:
            self.claude_notice = str(refused)
            self.ctx.announce(str(refused), "Claude", True)
            return "failed"
        except OSError:
            self.claude_notice = "Não foi possível gravar o arquivo."
            return "failed"
        return None

    def _later(self, label: str, work: Callable[[], None]) -> str | None:
        """Instalar plugin baixa da rede: fora do pedido, um de cada vez."""
        if self.claude_busy:
            self.claude_notice = CLAUDE_BUSY
            return "busy"
        self.claude_busy = label

        def run() -> None:
            try:
                work()
            except claude_config.Refused as refused:
                self.claude_notice = str(refused)
                self.ctx.announce(str(refused), "Claude", True)
            finally:
                self.claude_busy = ""

        self.ctx.background(run)
        return None
