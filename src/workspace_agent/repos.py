"""Conexões de GitHub e GitLab por conta do Cursor. O token não sai deste módulo nem do arquivo."""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from collections.abc import Callable
from pathlib import Path

from workspace_agent.copy_store import _write

HOSTS = (("github", "GitHub"), ("gitlab", "GitLab"))
_LABEL = dict(HOSTS)
REFUSED = "O token não foi aceito."
OFFLINE = "Sem rede, a conexão não entrou."
UNREAD = "Não leu os repositórios."
Fetch = Callable[[str, dict[str, str]], object]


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
) -> list[dict[str, object]]:
    """Uma linha por conexão e, no fim de cada serviço, a linha de conectar mais uma."""
    opened = opened or {}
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
        built.append(
            {
                "host": host,
                "label": label,
                "connected": False,
                "action": "Conectar",
                "keyVisible": False,
                "more": bool(mine),
            }
        )
    return built


def label_of(host: str) -> str:
    return _LABEL.get(host, host)
