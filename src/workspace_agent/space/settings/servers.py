"""Os servidores MCP do espaço: cadastro, conferência e login."""

from __future__ import annotations

from workspace_agent.core.copy_store import ensure_profile
from workspace_agent.space.settings.context import Shelf, SpaceContext, _read_json
from workspace_agent.space.settings.texts import DUPLICATE, LOGIN_FAILED, NEED_COMMAND, NEED_URL, NO_BROWSER
from workspace_agent.tools import mcp_servers


class ServersTab:
    """Os servidores MCP do espaço: cadastro, conferência e login."""

    def __init__(self, ctx: SpaceContext, shelf: Shelf) -> None:
        self.ctx = ctx
        self.shelf = shelf
        self.mcp_notice = ""

    def listed(self) -> list[dict[str, object]]:
        active = self.ctx.own_account()
        rows: list[dict[str, object]] = []
        for item in self.shelf.servers():
            if item.get("account") != active:
                continue
            rows.append(
                {
                    "name": item.get("name"),
                    "scope": item.get("scope"),
                    "state": item.get("state"),
                    "tools": item.get("tools") if isinstance(item.get("tools"), int) else 0,
                    "enabled": item.get("enabled") is True,
                    "plugin": item.get("plugin") if isinstance(item.get("plugin"), str) else "",
                }
            )
        return rows

    def check(self, name: str, account: str) -> None:
        """Lê estado e ferramentas do servidor fora da resposta da aba."""
        probe = self.ctx.probe
        if probe is None:
            return
        with self.shelf.lock:
            servers = self.shelf.servers()
            target = next((item for item in servers if item.get("account") == account and item.get("name") == name), None)
            if target is None:
                return
            if isinstance(target.get("command"), str) and target["command"]:
                hardened = mcp_servers.harden_stdio(target)
                target["command"] = hardened.get("command", target["command"])
                target["args"] = hardened.get("args", target.get("args") or [])
                if isinstance(hardened.get("env"), dict):
                    target["env"] = hardened["env"]
            target["state"] = "checking"
            self.shelf.store(servers, self.shelf.plugins())
            snapshot = dict(target)

        def work() -> None:
            try:
                state, tools = probe(snapshot)
            except Exception:
                state, tools = "error", 0
            with self.shelf.lock:
                fresh = self.shelf.servers()
                for item in fresh:
                    if item.get("account") == account and item.get("name") == name:
                        item["state"] = state
                        item["tools"] = tools
                self.shelf.store(fresh, self.shelf.plugins())
            if state == "error":
                self.ctx.announce(f"O servidor {name} não respondeu.", "MCP", True)
            else:
                self.ctx.announce(f"Servidor {name}: {tools} ferramentas.", "MCP", False)

        self.ctx.background(work)

    def add(self, action: dict[str, object]) -> str | None:
        name = str(action.get("name") or "").strip()
        form = str(action.get("form") or "")
        if not name or form not in {"computer", "address"}:
            return "empty"
        active = self.ctx.own_account()
        if not active:
            return "missing"
        record: dict[str, object] = {
            "account": active,
            "name": name,
            "scope": form,
            "state": "next",
            "enabled": True,
            "tools": 0,
            "secret": str(action.get("secret") or ""),
        }
        if form == "computer":
            command, args = mcp_servers.parse_command(str(action.get("command") or ""))
            if not command:
                self.mcp_notice = NEED_COMMAND
                self.ctx.announce(NEED_COMMAND, "MCP", True)
                return "empty"
            record.update({"command": command, "args": args, "env": mcp_servers.parse_pairs(str(action.get("env") or ""))})
            record.update(mcp_servers.harden_stdio(record))
        else:
            url = str(action.get("url") or "").strip()
            if not url.startswith(("https://", "http://")):
                self.mcp_notice = NEED_URL
                self.ctx.announce(NEED_URL, "MCP", True)
                return "empty"
            record.update({"url": url, "headers": mcp_servers.parse_pairs(str(action.get("headers") or ""), ":")})
        with self.shelf.lock:
            servers = self.shelf.servers()
            if any(item.get("account") == active and item.get("name") == name for item in servers):
                self.mcp_notice = DUPLICATE
                self.ctx.announce(DUPLICATE, "MCP", True)
                return "duplicate"
            servers.append(record)
            self.shelf.store(servers, self.shelf.plugins())
        self.mcp_notice = ""
        self.ctx.announce(f"Servidor {name} adicionado.", "MCP", False)
        self.check(name, active)
        return None

    def toggle(self, name: str) -> str | None:
        active = self.ctx.own_account()
        with self.shelf.lock:
            servers = self.shelf.servers()
            target = next((item for item in servers if item.get("account") == active and item.get("name") == name), None)
            if target is None:
                return "missing"
            target["enabled"] = target.get("enabled") is not True
            if target["enabled"] and target.get("state") == "next" and self.ctx.probe is None:
                target["state"] = "connected"
            self.shelf.store(servers, self.shelf.plugins())
            enabled = target["enabled"]
        if enabled and active:
            self.check(name, active)
        return None

    def remove(self, name: str) -> str | None:
        active = self.ctx.own_account()
        with self.shelf.lock:
            servers = self.shelf.servers()
            kept = [item for item in servers if not (item.get("account") == active and item.get("name") == name)]
            if len(kept) == len(servers):
                return "missing"
            self.shelf.store(kept, self.shelf.plugins())
        self.ctx.announce(f"Servidor {name} removido.", "MCP", False)
        return None

    def enter(self, name: str = "") -> str | None:
        active = self.ctx.own_account()
        if not active:
            return "missing"
        self.ctx.last_profile = ensure_profile(self.ctx.machine_root, active)
        target = next((item for item in self.shelf.servers() if item.get("account") == active and item.get("name") == name), None)
        url = target.get("url") if target is not None else None
        if not isinstance(url, str) or not url or self.ctx.logins is None or not self.ctx.redirect:
            return None
        logins = self.ctx.logins
        headers = dict(target.get("headers") or {}) if isinstance(target.get("headers"), dict) else {}
        probe_http = self.ctx.probe_http

        def work() -> None:
            try:
                www = ""
                if probe_http is not None:
                    try:
                        _state, _tools, www = probe_http(url, headers)
                    except Exception:
                        www = ""
                try:
                    page = logins.start(url, www, self.ctx.redirect, active, name)
                except Exception:
                    self.mcp_notice = LOGIN_FAILED
                    self.ctx.announce(f"O login do servidor {name} não começou.", "MCP", True)
                    return
                opener = self.ctx.open_url
                if opener is None or not opener(self.ctx.machine_root, active, page):
                    self.mcp_notice = NO_BROWSER
                    self.ctx.announce(NO_BROWSER, "MCP", True)
            finally:
                self.ctx.starting -= 1

        self.mcp_notice = ""
        self.ctx.starting += 1
        self.ctx.background(work)
        return None

    def finish_login(self, state: str, code: str) -> bool:
        if self.ctx.logins is None:
            return False
        done = self.ctx.logins.finish(state, code)
        if done is None:
            self.mcp_notice = LOGIN_FAILED
            self.ctx.announce(LOGIN_FAILED, "MCP", True)
            return False
        account, name, access = done
        with self.shelf.lock:
            servers = self.shelf.servers()
            for item in servers:
                if item.get("account") == account and item.get("name") == name:
                    item.update(access)
            self.shelf.store(servers, self.shelf.plugins())
        self.mcp_notice = ""
        self.ctx.announce(f"Entrou no servidor {name}.", "MCP", False)
        self.check(name, account)
        return True

    def for_run(self, account: str) -> dict[str, dict[str, object]]:
        """O que a run da conta em uso recebe: só os servidores ligados dela."""
        document = _read_json(self.ctx.root / "mcp.json")
        names = {str(item.get("name")) for item in self.shelf.plugins_on(account)}
        return mcp_servers.run_servers(document, account, names)
