"""Os plugins do espaço: marketplace, instalação e o que vem de outro espaço."""

from __future__ import annotations

import shutil
from collections.abc import Callable
from pathlib import Path

from workspace_agent.core.spaces import list_spaces, space_dir
from workspace_agent.space.settings.context import Shelf, SpaceContext, _read_json
from workspace_agent.space.settings.servers import ServersTab
from workspace_agent.space.settings.texts import BRING_MISSING, MARKET_UNREAD, NO_MANIFEST, PLUGIN_FAILED
from workspace_agent.tools import plugins


def _portable_server(item: object, account: str) -> dict[str, object] | None:
    """O servidor à mão sem `secret`, `oauth` nem `Authorization`; chega desligado e, se tem endereço, pede Entrar."""
    if not isinstance(item, dict) or item.get("scope") not in {"computer", "address"}:
        return None
    name = item.get("name")
    if not isinstance(name, str) or not name:
        return None
    record: dict[str, object] = {
        "account": account,
        "name": name,
        "scope": item["scope"],
        "enabled": False,
        "tools": 0,
        "secret": "",
    }
    for field in ("command", "cwd", "url", "transport"):
        if isinstance(item.get(field), str) and item[field]:
            record[field] = item[field]
    if isinstance(item.get("args"), list):
        record["args"] = [str(arg) for arg in item["args"]]
    if isinstance(item.get("env"), dict):
        record["env"] = {str(k): str(v) for k, v in item["env"].items()}
    if isinstance(item.get("headers"), dict):
        record["headers"] = {
            str(k): str(v) for k, v in item["headers"].items() if str(k).strip().lower() != "authorization"
        }
    record["state"] = "login" if record.get("url") else "next"
    return record


class PluginsTab:
    """Os plugins do espaço: marketplace, instalação e o que vem de outro espaço."""

    def __init__(self, ctx: SpaceContext, shelf: Shelf, servers: ServersTab) -> None:
        self.ctx = ctx
        self.shelf = shelf
        self.servers = servers
        self.plugin_notice = ""
        self.bring_notice = ""
        self.market_query = ""
        self.market_hits: list[dict[str, str]] = []
        self._catalog: list[dict[str, str]] | None = None

    def listed(self) -> list[dict[str, object]]:
        active = self.ctx.own_account()
        rows: list[dict[str, object]] = []
        for item in self.shelf.plugins():
            if not self.shelf.mine(item):
                continue
            path = Path(str(item["path"])) if isinstance(item.get("path"), str) and item.get("path") else None
            rows.append(
                {
                    "name": item.get("name"),
                    "origin": item.get("origin"),
                    "enabled": item.get("enabled") is True,
                    "state": item.get("state") if isinstance(item.get("state"), str) else "ready",
                    "skills": len(plugins.plugin_skills(path)) if path is not None and path.is_dir() else 0,
                    "servers": sum(
                        1
                        for server in self.shelf.servers()
                        if server.get("account") == active and server.get("plugin") == item.get("name")
                    ),
                }
            )
        return rows

    def search(self, text: str) -> str | None:
        self.market_query = text
        if self._catalog is None:
            if self.ctx.fetch_index is None:
                self._catalog = []
            else:
                try:
                    self._catalog = plugins.catalog(self.ctx.fetch_index())
                except Exception:
                    self.plugin_notice = MARKET_UNREAD
                    self.ctx.announce(MARKET_UNREAD, "Plugins", True)
                    self.market_hits = []
                    return "offline"
        self.plugin_notice = ""
        self.market_hits = plugins.search(self._catalog, text)
        return None

    def add(self, action: dict[str, object], pick: Callable[[], str | None] | None = None) -> str | None:
        origin = str(action.get("origin") or "")
        if origin not in {"marketplace", "repository", "machine"}:
            return "empty"
        active = self.ctx.own_account()
        source = str(action.get("source") or "").strip()
        url = str(action.get("url") or "").strip()
        name = str(action.get("name") or "").strip()
        if origin == "machine" and not name and pick is not None:
            chosen = pick()
            if not chosen:
                return None
            folder = Path(chosen)
            if plugins.read_manifest(folder) is None:
                self.plugin_notice = NO_MANIFEST
                self.ctx.announce(NO_MANIFEST, "Plugins", True)
                return "manifest"
            return self._register(plugins.plugin_name(folder, folder.name), origin, folder, active, "")
        if origin == "marketplace" and source:
            row = plugins.lookup_market_row(self._catalog or [], source)
            if row is None:
                row = {
                    "source": source,
                    "gitUrl": str(action.get("gitUrl") or "").strip(),
                    "gitPath": str(action.get("gitPath") or "").strip(),
                    "name": source,
                }
            label = str(row.get("slug") or row.get("source") or source).strip() or source
            git_url = str(row.get("gitUrl") or "").strip()
            git_path = str(row.get("gitPath") or "").strip()
            return self._install_later(
                label,
                origin,
                active,
                lambda: plugins.install_marketplace(
                    self.ctx.root,
                    str(row.get("source") or source),
                    self.ctx.git_run,
                    git_url=git_url,
                    git_path=git_path,
                ),
            )
        if origin == "repository" and url:
            if plugins.repository_url(url) is None:
                self.plugin_notice = PLUGIN_FAILED
                self.ctx.announce(PLUGIN_FAILED, "Plugins", True)
                return "url"
            label = url.rstrip("/").rsplit("/", 1)[-1].removesuffix(".git")
            return self._install_later(label, origin, active, lambda: plugins.install_repository(self.ctx.root, url, self.ctx.git_run))
        if not name:
            return "empty"
        with self.shelf.lock:
            items = self.shelf.plugins()
            items.append({"name": name, "origin": origin, "enabled": True})
            self.shelf.store(self.shelf.servers(), items)
        return None

    def _install_later(self, label: str, origin: str, active: str | None, install: Callable[[], Path]) -> str | None:
        with self.shelf.lock:
            items = [item for item in self.shelf.plugins() if not (self.shelf.mine(item) and item.get("name") == label)]
            items.append({"account": active, "name": label, "origin": origin, "enabled": True, "state": "installing", "path": ""})
            self.shelf.store(self.shelf.servers(), items)
        self.plugin_notice = ""

        def work() -> None:
            try:
                folder = install()
            except Exception:
                with self.shelf.lock:
                    left = [item for item in self.shelf.plugins() if not (item.get("account") == active and item.get("name") == label)]
                    self.shelf.store(self.shelf.servers(), left)
                self.plugin_notice = PLUGIN_FAILED
                self.ctx.announce(f"O plugin {label} não foi instalado.", "Plugins", True)
                return
            with self.shelf.lock:
                left = [item for item in self.shelf.plugins() if not (item.get("account") == active and item.get("name") == label)]
                self.shelf.store(self.shelf.servers(), left)
            self._register(label, origin, folder, active, label)

        self.ctx.background(work)
        return None

    def _register(
        self,
        name: str,
        origin: str,
        folder: Path,
        active: str | None,
        source: str,
        *,
        enabled: bool = True,
    ) -> str | None:
        servers_found = plugins.plugin_servers(folder)
        with self.shelf.lock:
            items = [item for item in self.shelf.plugins() if not (self.shelf.mine(item) and item.get("name") == name)]
            items.append(
                {
                    "account": active,
                    "name": name,
                    "origin": origin,
                    "enabled": enabled,
                    "state": "ready",
                    "path": str(folder),
                    "source": source,
                }
            )
            servers = [item for item in self.shelf.servers() if not (item.get("account") == active and item.get("plugin") == name)]
            for server_name, record in servers_found.items():
                if any(item.get("account") == active and item.get("name") == server_name for item in servers):
                    continue
                servers.append(
                    {
                        "account": active,
                        "name": server_name,
                        "scope": "plugin",
                        "plugin": name,
                        "state": "next",
                        "enabled": True,
                        "tools": 0,
                        "secret": "",
                        **record,
                    }
                )
            self.shelf.store(servers, items)
        self.plugin_notice = ""
        self.ctx.announce(f"Plugin {name} adicionado.", "Plugins", False)
        if active and enabled:
            for server_name in servers_found:
                self.servers.check(server_name, active)
        return None

    def other_spaces(self) -> list[dict[str, str]]:
        own = (self.ctx.space or {}).get("id")
        return [
            {"id": item.id, "name": item.name, "provider": item.provider}
            for item in list_spaces(self.ctx.machine_root)
            if item.id != own
        ]

    def bring(self, space_id: str) -> str | None:
        """Copia os servidores à mão e os plugins de outro espaço. Lê a origem sem escrever nela."""
        active = self.ctx.own_account()
        known = {item["id"] for item in self.other_spaces()}
        if not active or space_id not in known:
            self.bring_notice = BRING_MISSING
            self.ctx.announce(BRING_MISSING, "MCP", True)
            return "missing"
        origin = space_dir(self.ctx.machine_root, space_id)
        document = _read_json(origin / "mcp.json")
        raw_servers = document.get("servers")
        raw_plugins = document.get("plugins")
        came = existed = 0
        with self.shelf.lock:
            servers = self.shelf.servers()
            for item in raw_servers if isinstance(raw_servers, list) else []:
                record = _portable_server(item, active)
                if record is None:
                    continue
                if any(own.get("account") == active and own.get("name") == record["name"] for own in servers):
                    existed += 1
                    continue
                servers.append(record)
                came += 1
            self.shelf.store(servers, self.shelf.plugins())
        for item in raw_plugins if isinstance(raw_plugins, list) else []:
            if not isinstance(item, dict) or not isinstance(item.get("name"), str) or not item["name"]:
                continue
            if any(self.shelf.mine(own) and own.get("name") == item["name"] for own in self.shelf.plugins()):
                existed += 1
                continue
            if self._bring_plugin(item, origin, active):
                came += 1
        self.bring_notice = f"Vieram {came} e já existiam {existed}."
        self.ctx.announce(f"Trazido de outro espaço: {came} novos, {existed} já existiam.", "MCP", False)
        return None

    def _bring_plugin(self, item: dict[str, object], origin: Path, active: str) -> bool:
        name = str(item["name"])
        kind = str(item.get("origin") or "")
        path = str(item.get("path") or "")
        if not path:
            return False
        folder = Path(path)
        if kind == "machine":
            self._register(name, kind, folder, active, "", enabled=False)
            return True
        base = (origin / "plugins").resolve()
        resolved = folder.resolve()
        if not resolved.is_relative_to(base) or resolved == base or not resolved.is_dir():
            return False
        target = self.ctx.root / "plugins" / resolved.relative_to(base)
        if target.exists():
            return False
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(resolved, target, symlinks=True)
        self._register(name, kind, target, active, str(item.get("source") or ""), enabled=False)
        return True

    def toggle(self, name: str) -> str | None:
        active = self.ctx.own_account()
        with self.shelf.lock:
            items = self.shelf.plugins()
            for item in items:
                if item.get("name") == name and self.shelf.mine(item):
                    item["enabled"] = item.get("enabled") is not True
                    self.shelf.store(self.shelf.servers(), items)
                    return None
        return "missing"

    def remove(self, name: str) -> str | None:
        active = self.ctx.own_account()
        with self.shelf.lock:
            items = self.shelf.plugins()
            doomed = next((item for item in items if item.get("name") == name and self.shelf.mine(item)), None)
            if doomed is None:
                return "missing"
            left = [item for item in items if item is not doomed]
            servers = [item for item in self.shelf.servers() if not (item.get("account") == active and item.get("plugin") == name)]
            self.shelf.store(servers, left)
        if doomed.get("origin") in {"marketplace", "repository"}:
            plugins.remove_copy(self.ctx.root, str(doomed.get("path") or ""))
        self.ctx.announce(f"Plugin {name} removido.", "Plugins", False)
        return None
