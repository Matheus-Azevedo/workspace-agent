"""Repositórios: as conexões de GitHub e GitLab do espaço."""

from __future__ import annotations

from workspace_agent.accounts import repos
from workspace_agent.core.copy_store import ensure_profile
from workspace_agent.space.settings.context import SpaceContext
from workspace_agent.space.settings.texts import NO_BROWSER, REPO_LOGIN_FAILED, _HOSTS


class RepositoriesTab:
    """Repositórios: as conexões de GitHub e GitLab do espaço."""

    def __init__(self, ctx: SpaceContext) -> None:
        self.ctx = ctx
        self.repo_notice = ""
        self.opened_repos: dict[str, dict[str, object]] = {}
        self.entering_repo = ""

    def _clients(self) -> dict[str, str]:
        return {host: repos.client_id_of(self.ctx.root, host) for host, _label in _HOSTS}

    def listed(self) -> list[dict[str, object]]:
        return repos.rows(
            self.ctx.root / "repositorios.json",
            self.ctx.own_account(),
            self.opened_repos,
            clients=self._clients(),
            entering=self.entering_repo,
        )

    def save_client(self, host: str, client_id: str) -> str | None:
        if host not in {item[0] for item in _HOSTS}:
            return "missing"
        repos.save_client(repos.clients_path(self.ctx.root), host, client_id)
        self.repo_notice = ""
        label = repos.label_of(host)
        self.ctx.announce(
            f"Client ID do {label} gravado." if client_id.strip() else f"Client ID do {label} removido.",
            "Repositórios",
            False,
        )
        return None

    def enter(self, host: str) -> str | None:
        active = self.ctx.own_account()
        if not active or host not in {item[0] for item in _HOSTS}:
            return "missing"
        client_id = repos.client_id_of(self.ctx.root, host)
        if not client_id:
            self.repo_notice = repos.NEED_CLIENT
            self.ctx.announce(repos.NEED_CLIENT, "Repositórios", True)
            return "need_client"
        if self.ctx.repo_logins is None or self.ctx.open_url is None:
            self.repo_notice = REPO_LOGIN_FAILED
            self.ctx.announce(REPO_LOGIN_FAILED, "Repositórios", True)
            return "missing"
        if self.entering_repo:
            return "pending"
        logins = self.ctx.repo_logins
        opener = self.ctx.open_url

        def work() -> None:
            try:
                try:
                    page = logins.start(host, client_id, active)
                except (repos.Offline, OSError):
                    self.repo_notice = repos.OFFLINE
                    self.ctx.announce(
                        f"{repos.label_of(host)} não respondeu. Nada foi gravado.",
                        "Repositórios",
                        True,
                    )
                    return
                except Exception:
                    self.repo_notice = REPO_LOGIN_FAILED
                    self.ctx.announce(REPO_LOGIN_FAILED, "Repositórios", True)
                    return
                if not opener(self.ctx.machine_root, active, page):
                    logins.cancel(host)
                    self.repo_notice = NO_BROWSER
                    self.ctx.announce(NO_BROWSER, "Repositórios", True)
                    return
                self.repo_notice = repos.ENTERING
                self.ctx.announce(repos.ENTERING, "Repositórios", False)
                while True:
                    try:
                        done = logins.poll()
                    except OSError as exc:
                        text = str(exc) or repos.ENTER_FAILED
                        self.repo_notice = text
                        self.ctx.announce(text, "Repositórios", True)
                        return
                    except (repos.Offline, repos.TokenRefused):
                        self.repo_notice = repos.OFFLINE
                        self.ctx.announce(
                            f"{repos.label_of(host)} não respondeu. Nada foi gravado.",
                            "Repositórios",
                            True,
                        )
                        return
                    if done is None:
                        continue
                    account, done_host, token = done
                    if account == active:
                        self.connect(done_host, token)
                    return
            finally:
                self.entering_repo = ""
                self.ctx.starting -= 1

        self.repo_notice = ""
        self.entering_repo = host
        self.ctx.starting += 1
        self.ctx.background(work)
        return None

    def connect(self, host: str, token: str) -> str | None:
        if host not in {item[0] for item in _HOSTS} or not token:
            return "empty"
        active = self.ctx.own_account()
        if not active:
            return "missing"
        user = ""
        if self.ctx.whoami is not None:
            try:
                user = self.ctx.whoami(host, token)
            except repos.TokenRefused:
                self.repo_notice = repos.REFUSED
                self.ctx.announce(f"{repos.label_of(host)} recusou o token. Nada foi gravado.", "Repositórios", True)
                return "refused"
            except repos.Offline:
                self.repo_notice = repos.OFFLINE
                self.ctx.announce(f"{repos.label_of(host)} não respondeu. Nada foi gravado.", "Repositórios", True)
                return "offline"
        repos.connect(self.ctx.root / "repositorios.json", active, host, token, user)
        self.repo_notice = ""
        self.ctx.last_profile = ensure_profile(self.ctx.machine_root, active)
        self.ctx.announce(f"{repos.label_of(host)} conectado como {user or 'conta sem nome'}.", "Repositórios", False)
        return None

    def disconnect(self, conn_id: str, host: str) -> str | None:
        active = self.ctx.own_account()
        if not active:
            return "missing"
        repos.disconnect(self.ctx.root / "repositorios.json", active, conn_id, host)
        self.opened_repos.pop(conn_id, None)
        self.repo_notice = ""
        return None

    def toggle(self, conn_id: str) -> str | None:
        if conn_id in self.opened_repos:
            self.opened_repos.pop(conn_id)
            return None
        active = self.ctx.own_account()
        found = repos.token_of(self.ctx.root / "repositorios.json", active or "", conn_id)
        if found is None:
            return "missing"
        if self.ctx.list_repos is None:
            self.opened_repos[conn_id] = {"items": [], "error": repos.UNREAD}
            return None
        try:
            items = self.ctx.list_repos(found[0], found[1])
        except (repos.TokenRefused, repos.Offline):
            self.opened_repos[conn_id] = {"items": [], "error": repos.UNREAD}
            return None
        self.opened_repos[conn_id] = {"items": items, "error": ""}
        return None
