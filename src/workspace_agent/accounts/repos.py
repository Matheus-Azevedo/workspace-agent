"""Conexões de GitHub e GitLab por conta do Cursor. O token não sai deste módulo nem do arquivo."""

from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable
from pathlib import Path

from workspace_agent.core.copy_store import _write

HOSTS = (("github", "GitHub"), ("gitlab", "GitLab"))
_LABEL = dict(HOSTS)
REFUSED = "O token não foi aceito."
OFFLINE = "Sem rede, a conexão não entrou."
UNREAD = "Não leu os repositórios."
NEED_CLIENT = "Informe o Client ID do OAuth App para Entrar no navegador."
ENTER_FAILED = "O login no serviço não terminou."
ENTERING = "Abra o navegador, autorize e volte aqui."
DENIED = "A autorização foi recusada."
EXPIRED = "O código expirou. Tente Entrar de novo."
SETUP = {
    "github": "https://github.com/settings/applications/new",
    "gitlab": "https://gitlab.com/-/user_settings/applications",
}
TOKEN_PAGE = {
    "github": "https://github.com/settings/tokens?type=beta",
    "gitlab": "https://gitlab.com/-/user_settings/personal_access_tokens",
}
SCOPES = {"github": "repo read:user", "gitlab": "read_api read_repository"}
_ENV_CLIENT = {
    "github": "WORKSPACE_AGENT_GITHUB_CLIENT_ID",
    "gitlab": "WORKSPACE_AGENT_GITLAB_CLIENT_ID",
}
Fetch = Callable[[str, dict[str, str]], object]
PostForm = Callable[[str, dict[str, str], dict[str, str]], object]


class TokenRefused(Exception):
    pass


class Offline(Exception):
    pass


def http_json(url: str, headers: dict[str, str]) -> object:
    request = urllib.request.Request(url, headers={"User-Agent": "workspace-agent", **headers})
    try:
        with urllib.request.urlopen(request, timeout=15) as response:  # noqa: S310
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        if exc.code in {401, 403}:
            raise TokenRefused from exc
        raise Offline from exc
    except (urllib.error.URLError, OSError, ValueError) as exc:
        raise Offline from exc


def http_form(url: str, payload: dict[str, str], headers: dict[str, str] | None = None) -> object:
    """POST application/x-www-form-urlencoded. GitHub devolve JSON com Accept certo."""
    body = urllib.parse.urlencode(payload).encode("utf-8")
    request = urllib.request.Request(
        url,
        data=body,
        headers={
            "User-Agent": "workspace-agent",
            "Content-Type": "application/x-www-form-urlencoded",
            "Accept": "application/json",
            **(headers or {}),
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=15) as response:  # noqa: S310
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        try:
            data = json.loads(exc.read().decode("utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError, ValueError):
            data = {}
        if isinstance(data, dict) and data.get("error"):
            return data
        if exc.code in {401, 403}:
            raise TokenRefused from exc
        raise Offline from exc
    except (urllib.error.URLError, OSError, ValueError) as exc:
        raise Offline from exc


def clients_path(root: Path) -> Path:
    return root / "oauth-clients.json"


def read_clients(path: Path) -> dict[str, str]:
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError):
        return {}
    raw = data.get("clients") if isinstance(data, dict) else None
    if not isinstance(raw, dict):
        return {}
    return {str(host): str(value) for host, value in raw.items() if isinstance(value, str) and value.strip()}


def save_client(path: Path, host: str, client_id: str) -> None:
    clients = read_clients(path)
    client_id = client_id.strip()
    if client_id:
        clients[host] = client_id
    else:
        clients.pop(host, None)
    _write(path, {"clients": clients}, True)


def client_id_of(root: Path, host: str) -> str:
    env = _ENV_CLIENT.get(host)
    if env:
        value = os.environ.get(env, "").strip()
        if value:
            return value
    return read_clients(clients_path(root)).get(host, "")


class DeviceLogins:
    """Device Flow: abre o site no browser do perfil e troca o código por token."""

    def __init__(
        self,
        post: PostForm = http_form,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self.post = post
        self.sleep = sleep
        self._pending: dict[str, dict[str, object]] = {}

    def waiting(self, host: str = "") -> bool:
        now = time.monotonic()
        for item in self._pending.values():
            if host and item.get("host") != host:
                continue
            if now - float(item.get("at") or 0) < 900:
                return True
        return False

    def start(self, host: str, client_id: str, account: str) -> str:
        """Devolve a URL de autorização para abrir no perfil browser/<id>."""
        if host not in _LABEL or not client_id.strip():
            raise OSError("client")
        if host == "github":
            data = self.post(
                "https://github.com/login/device/code",
                {"client_id": client_id, "scope": SCOPES[host]},
                {},
            )
        else:
            data = self.post(
                "https://gitlab.com/oauth/authorize_device",
                {"client_id": client_id, "scope": SCOPES[host]},
                {},
            )
        if not isinstance(data, dict):
            raise Offline
        device = data.get("device_code")
        user_code = data.get("user_code")
        uri = data.get("verification_uri") or data.get("verification_uri_complete")
        if not isinstance(device, str) or not isinstance(user_code, str) or not isinstance(uri, str):
            raise Offline
        interval = int(data.get("interval") or 5)
        expires = int(data.get("expires_in") or 900)
        self._pending[device] = {
            "host": host,
            "account": account,
            "client_id": client_id,
            "device_code": device,
            "interval": max(interval, 1),
            "deadline": time.monotonic() + expires,
            "at": time.monotonic(),
        }
        if "user_code=" in uri:
            return uri
        joiner = "&" if "?" in uri else "?"
        return uri + joiner + urllib.parse.urlencode({"user_code": user_code})

    def poll(self) -> tuple[str, str, str] | None:
        """Espera o token. Devolve (account, host, access_token) ou None se ainda pendente.

        Levanta TokenRefused / Offline / OSError(DENIED|EXPIRED) quando o fluxo acaba sem token.
        """
        if not self._pending:
            return None
        device = next(iter(self._pending))
        pending = self._pending[device]
        host = str(pending["host"])
        if time.monotonic() > float(pending["deadline"]):
            self._pending.pop(device, None)
            raise OSError(EXPIRED)
        if host == "github":
            data = self.post(
                "https://github.com/login/oauth/access_token",
                {
                    "client_id": str(pending["client_id"]),
                    "device_code": device,
                    "grant_type": "urn:ietf:params:oauth:grant-type:device_code",
                },
                {},
            )
        else:
            data = self.post(
                "https://gitlab.com/oauth/token",
                {
                    "client_id": str(pending["client_id"]),
                    "device_code": device,
                    "grant_type": "urn:ietf:params:oauth:grant-type:device_code",
                },
                {},
            )
        if not isinstance(data, dict):
            raise Offline
        error = data.get("error")
        if error in {"authorization_pending", "slow_down"}:
            if error == "slow_down":
                pending["interval"] = int(pending["interval"]) + 5
            self.sleep(float(pending["interval"]))
            return None
        if error in {"access_denied", "denied"}:
            self._pending.pop(device, None)
            raise OSError(DENIED)
        if error in {"expired_token", "expired"}:
            self._pending.pop(device, None)
            raise OSError(EXPIRED)
        if error:
            self._pending.pop(device, None)
            raise Offline
        token = data.get("access_token")
        if not isinstance(token, str) or not token:
            self._pending.pop(device, None)
            raise Offline
        self._pending.pop(device, None)
        return str(pending["account"]), host, token

    def cancel(self, host: str = "") -> None:
        if not host:
            self._pending.clear()
            return
        for key in [key for key, item in self._pending.items() if item.get("host") == host]:
            self._pending.pop(key, None)


def _auth(host: str, token: str) -> tuple[str, dict[str, str]]:
    if host == "github":
        return "https://api.github.com", {
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
        }
    return "https://gitlab.com/api/v4", {"PRIVATE-TOKEN": token}


def whoami(host: str, token: str, fetch: Fetch = http_json) -> str:
    base, headers = _auth(host, token)
    data = fetch(f"{base}/user", headers)
    if not isinstance(data, dict):
        raise TokenRefused
    user = data.get("login") if host == "github" else data.get("username")
    if not isinstance(user, str) or not user:
        raise TokenRefused
    return user


def list_repos(host: str, token: str, fetch: Fetch = http_json) -> list[dict[str, object]]:
    base, headers = _auth(host, token)
    if host == "github":
        data = fetch(f"{base}/user/repos?per_page=100&sort=updated", headers)
    else:
        data = fetch(f"{base}/projects?membership=true&per_page=100&order_by=last_activity_at", headers)
    rows: list[dict[str, object]] = []
    for item in data if isinstance(data, list) else []:
        if not isinstance(item, dict):
            continue
        if host == "github":
            name, private, url = item.get("full_name"), item.get("private") is True, item.get("html_url")
        else:
            name = item.get("path_with_namespace")
            private = item.get("visibility") not in {None, "public"}
            url = item.get("web_url")
        if isinstance(name, str) and name:
            rows.append({"name": name, "private": private, "url": url if isinstance(url, str) else ""})
    return rows


def read_tokens(path: Path) -> list[dict[str, object]]:
    if not path.is_file():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError):
        return []
    raw = data.get("tokens") if isinstance(data, dict) else None
    return [item for item in raw if isinstance(item, dict)] if isinstance(raw, list) else []


def connection_id(item: dict[str, object], index: int) -> str:
    user = item.get("user")
    host = item.get("host")
    return f"{host}:{user}" if isinstance(user, str) and user else f"{host}#{index}"


def connect(path: Path, account: str, host: str, token: str, user: str) -> None:
    """O mesmo usuário troca o token. Outro usuário do mesmo serviço entra ao lado."""
    tokens = read_tokens(path)
    kept = [
        item
        for item in tokens
        if not (
            item.get("account") == account
            and item.get("host") == host
            and (item.get("user") == user if user else not item.get("user"))
        )
    ]
    record: dict[str, object] = {"account": account, "host": host, "token": token}
    if user:
        record["user"] = user
    kept.append(record)
    _write(path, {"tokens": kept}, True)


def disconnect(path: Path, account: str, conn_id: str, host: str = "") -> bool:
    tokens = read_tokens(path)
    kept: list[dict[str, object]] = []
    removed = False
    for index, item in enumerate(tokens):
        mine = item.get("account") == account
        match = connection_id(item, index) == conn_id if conn_id else item.get("host") == host
        if mine and match:
            removed = True
            continue
        kept.append(item)
    _write(path, {"tokens": kept}, True)
    return removed


def token_of(path: Path, account: str, conn_id: str) -> tuple[str, str] | None:
    for index, item in enumerate(read_tokens(path)):
        if item.get("account") == account and connection_id(item, index) == conn_id:
            token = item.get("token")
            host = item.get("host")
            if isinstance(token, str) and token and isinstance(host, str):
                return host, token
    return None


def rows(
    path: Path,
    account: str | None,
    opened: dict[str, dict[str, object]] | None = None,
    *,
    clients: dict[str, str] | None = None,
    entering: str = "",
) -> list[dict[str, object]]:
    """Uma linha por conexão e, no fim de cada serviço, a linha de conectar mais uma."""
    opened = opened or {}
    clients = clients or {}
    tokens = read_tokens(path)
    built: list[dict[str, object]] = []
    for host, label in HOSTS:
        mine = [
            (index, item)
            for index, item in enumerate(tokens)
            if item.get("account") == account
            and item.get("host") == host
            and isinstance(item.get("token"), str)
            and item.get("token")
        ]
        for index, item in mine:
            conn_id = connection_id(item, index)
            user = item.get("user") if isinstance(item.get("user"), str) else ""
            built.append(
                {
                    "host": host,
                    "label": label,
                    "id": conn_id,
                    "user": user,
                    "connected": True,
                    "action": "Desconectar",
                    "keyVisible": False,
                    "repos": opened.get(conn_id),
                }
            )
        has_client = bool(clients.get(host))
        built.append(
            {
                "host": host,
                "label": label,
                "connected": False,
                "action": "Entrar",
                "tokenAction": "Usar token",
                "keyVisible": False,
                "more": bool(mine),
                "canEnter": has_client,
                "entering": entering == host,
                "setupUrl": SETUP.get(host, ""),
                "tokenUrl": TOKEN_PAGE.get(host, ""),
                "clientHint": (
                    "Client ID gravado."
                    if has_client
                    else "Crie um OAuth App com Device Flow e cole o Client ID."
                ),
            }
        )
    return built


def label_of(host: str) -> str:
    return _LABEL.get(host, host)
