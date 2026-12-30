"""Servidores MCP por conta: registro, leitura das ferramentas, login e o que a run recebe."""

from __future__ import annotations

import base64
import hashlib
import json
import os
import queue
import secrets
import shlex
import shutil
import subprocess
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable, Mapping
from pathlib import Path

PROTOCOL = "2025-06-18"
SESSION_ENV_KEYS = (
    "DISPLAY",
    "WAYLAND_DISPLAY",
    "XAUTHORITY",
    "XDG_RUNTIME_DIR",
    "DBUS_SESSION_BUS_ADDRESS",
    "PATH",
)
BROWSERS = (
    "microsoft-edge",
    "microsoft-edge-stable",
    "google-chrome",
    "google-chrome-stable",
    "chromium",
    "chromium-browser",
    "brave-browser",
)
Post = Callable[[str, bytes, dict[str, str]], tuple[int, dict[str, str], str]]
Get = Callable[[str], object]


def parse_command(text: str) -> tuple[str, list[str]]:
    try:
        parts = shlex.split(text)
    except ValueError:
        return "", []
    if not parts:
        return "", []
    return parts[0], parts[1:]


def parse_pairs(text: str, sep: str = "=") -> dict[str, str]:
    pairs: dict[str, str] = {}
    for line in text.replace(";", "\n").splitlines():
        if sep not in line:
            continue
        key, value = line.split(sep, 1)
        key = key.strip()
        if key:
            pairs[key] = value.strip()
    return pairs


def is_private(document: dict[str, object]) -> bool:
    raw = document.get("servers")
    if not isinstance(raw, list):
        return False
    for item in raw:
        if not isinstance(item, dict):
            continue
        for field in ("secret", "env", "headers", "oauth"):
            if item.get(field):
                return True
    return False


def session_env(environ: Mapping[str, str] | None = None) -> dict[str, str]:
    """Ambiente da sessão gráfica do processo. Não grava em mcp.json nem vai para a tela."""
    source = os.environ if environ is None else environ
    return {key: source[key] for key in SESSION_ENV_KEYS if source.get(key)}


def find_node(environ: Mapping[str, str] | None = None, home: Path | None = None) -> Path | None:
    """Node do nvm ou da cópia do instalar, sem depender do PATH da sessão gráfica."""
    source = os.environ if environ is None else environ
    base = home if home is not None else Path.home()
    nvm = Path(source["NVM_DIR"]) if source.get("NVM_DIR") else base / ".nvm"
    data = Path(source.get("XDG_DATA_HOME") or (base / ".local" / "share")) / "workspace-agent" / "node"
    for root in (nvm / "versions" / "node", data):
        if not root.is_dir():
            continue
        for child in sorted(root.iterdir(), reverse=True):
            binary = child / "bin" / "node"
            if binary.is_file() and os.access(binary, os.X_OK):
                return binary
    which = shutil.which("node", path=source.get("PATH"))
    return Path(which) if which else None


def _expand_placeholders(text: str, plugin_root: str) -> str:
    if not plugin_root:
        return text
    for name in ("${CLAUDE_PLUGIN_ROOT}", "${PLUGIN_ROOT}", "${PLUGIN_DATA}"):
        text = text.replace(name, plugin_root)
    return text


def harden_stdio(
    item: dict[str, object],
    *,
    plugin_root: str = "",
    environ: Mapping[str, str] | None = None,
    home: Path | None = None,
) -> dict[str, object]:
    """Resolve npx/node e placeholders do plugin. Sem logar comando nem env."""
    if not isinstance(item.get("command"), str) or not item["command"]:
        return item
    source = os.environ if environ is None else environ
    root = plugin_root
    if not root and isinstance(item.get("cwd"), str):
        root = str(item["cwd"])
    command = _expand_placeholders(str(item["command"]), root)
    args = [
        _expand_placeholders(str(arg), root)
        for arg in item.get("args") or []
        if isinstance(arg, (str, int, float))
    ]
    node = find_node(source, home)
    name = Path(command).name
    if node is not None:
        if name in {"node", "nodejs"}:
            command = str(node)
        elif name == "npx":
            npx = node.parent / "npx"
            command = str(npx) if npx.is_file() else str(node.parent / "npx")
        elif Path(command).suffix.lower() in {".js", ".mjs", ".cjs"} and name not in {"node", "npx"}:
            args = [command, *args]
            command = str(node)
    elif name in {"node", "nodejs", "npx"}:
        found = shutil.which(command, path=source.get("PATH")) or shutil.which(name, path=source.get("PATH"))
        if found:
            command = found
    env = {str(key): str(value) for key, value in (item.get("env") or {}).items()} if isinstance(item.get("env"), dict) else {}
    if node is not None:
        bin_dir = str(node.parent)
        path = env.get("PATH") or source.get("PATH") or ""
        parts = [part for part in path.split(os.pathsep) if part]
        if bin_dir not in parts:
            env["PATH"] = os.pathsep.join([bin_dir, *parts]) if parts else bin_dir
    out = dict(item)
    out["command"] = command
    out["args"] = args
    if env:
        out["env"] = env
    return out


def run_config(
    item: dict[str, object],
    environ: Mapping[str, str] | None = None,
) -> dict[str, object] | None:
    """O formato que o SDK recebe. Fica entre este processo e o SDK."""
    url = item.get("url")
    if isinstance(url, str) and url:
        headers = dict(item.get("headers") or {}) if isinstance(item.get("headers"), dict) else {}
        secret = item.get("secret")
        if isinstance(secret, str) and secret and not any(key.lower() == "authorization" for key in headers):
            headers["Authorization"] = f"Bearer {secret}"
        kind = "sse" if item.get("transport") == "sse" else "http"
        return {"type": kind, "url": url, "headers": headers}
    if isinstance(item.get("command"), str) and item["command"]:
        hardened = harden_stdio(item, environ=environ)
        args = [str(arg) for arg in hardened.get("args") or [] if isinstance(arg, (str, int, float))]
        env = session_env(environ)
        if isinstance(hardened.get("env"), dict):
            env.update({str(key): str(value) for key, value in hardened["env"].items()})
        config: dict[str, object] = {"command": str(hardened["command"]), "args": args, "env": env}
        if isinstance(hardened.get("cwd"), str) and hardened.get("cwd"):
            config["cwd"] = hardened["cwd"]
        return config
    return None


def run_servers(
    document: dict[str, object],
    account: str,
    plugins_on: set[str] | None = None,
) -> dict[str, dict[str, object]]:
    """Só os servidores ligados da conta em uso. O de plugin depende do plugin ligado."""
    raw = document.get("servers")
    picked: dict[str, dict[str, object]] = {}
    for item in raw if isinstance(raw, list) else []:
        if not isinstance(item, dict) or item.get("account") != account or item.get("enabled") is not True:
            continue
        plugin = item.get("plugin")
        if isinstance(plugin, str) and plugin and plugins_on is not None and plugin not in plugins_on:
            continue
        config = run_config(item)
        name = item.get("name")
        if config is not None and isinstance(name, str) and name:
            picked[name] = config
    return picked


def _rpc(method: str, ident: int | None, params: dict[str, object] | None = None) -> dict[str, object]:
    message: dict[str, object] = {"jsonrpc": "2.0", "method": method}
    if ident is not None:
        message["id"] = ident
    if params is not None:
        message["params"] = params
    return message


def _initialize(ident: int) -> dict[str, object]:
    return _rpc(
        "initialize",
        ident,
        {
            "protocolVersion": PROTOCOL,
            "capabilities": {},
            "clientInfo": {"name": "workspace-agent", "version": "0.1.0"},
        },
    )


def probe_stdio(command: str, args: list[str], env: dict[str, str], cwd: str | None = None, timeout: float = 30.0) -> tuple[str, int]:
    """Pergunta ao servidor por stdio quantas ferramentas ele tem."""
    try:
        process = subprocess.Popen(  # noqa: S603
            [command, *args],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            env={**os.environ, **env},
            cwd=cwd or None,
            text=True,
        )
    except OSError:
        return "error", 0
    replies: queue.Queue[dict[str, object]] = queue.Queue()

    def reader() -> None:
        assert process.stdout is not None
        for line in process.stdout:
            try:
                data = json.loads(line)
            except ValueError:
                continue
            if isinstance(data, dict):
                replies.put(data)

    threading.Thread(target=reader, daemon=True).start()

    def send(message: dict[str, object]) -> None:
        assert process.stdin is not None
        process.stdin.write(json.dumps(message) + "\n")
        process.stdin.flush()

    def wait_for(ident: int) -> dict[str, object] | None:
        while True:
            try:
                data = replies.get(timeout=timeout)
            except queue.Empty:
                return None
            if data.get("id") == ident:
                return data

    try:
        send(_initialize(1))
        if wait_for(1) is None:
            return "error", 0
        send(_rpc("notifications/initialized", None))
        count = 0
        cursor: str | None = None
        ident = 2
        while True:
            send(_rpc("tools/list", ident, {"cursor": cursor} if cursor else {}))
            reply = wait_for(ident)
            if reply is None or not isinstance(reply.get("result"), dict):
                return ("connected", count) if count else ("error", 0)
            result = reply["result"]
            tools = result.get("tools")
            count += len(tools) if isinstance(tools, list) else 0
            cursor = result.get("nextCursor") if isinstance(result.get("nextCursor"), str) else None
            ident += 1
            if not cursor:
                return "connected", count
    except (OSError, ValueError):
        return "error", 0
    finally:
        try:
            process.kill()
        except OSError:
            pass


def http_post(url: str, body: bytes, headers: dict[str, str]) -> tuple[int, dict[str, str], str]:
    request = urllib.request.Request(url, data=body, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(request, timeout=20) as response:  # noqa: S310
            return response.status, {k.lower(): v for k, v in response.headers.items()}, response.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as exc:
        text = exc.read().decode("utf-8", "replace") if exc.fp is not None else ""
        return exc.code, {k.lower(): v for k, v in (exc.headers or {}).items()}, text


def _messages(text: str, kind: str) -> list[dict[str, object]]:
    found: list[dict[str, object]] = []
    if "event-stream" in kind:
        for line in text.splitlines():
            if line.startswith("data:"):
                try:
                    data = json.loads(line[5:].strip())
                except ValueError:
                    continue
                if isinstance(data, dict):
                    found.append(data)
        return found
    try:
        data = json.loads(text) if text.strip() else None
    except ValueError:
        return found
    if isinstance(data, dict):
        found.append(data)
    elif isinstance(data, list):
        found.extend(item for item in data if isinstance(item, dict))
    return found


def probe_http(url: str, headers: dict[str, str], post: Post = http_post) -> tuple[str, int, str]:
    """Estado, ferramentas e o cabeçalho WWW-Authenticate quando o endereço pede login."""
    base = {
        "Content-Type": "application/json",
        "Accept": "application/json, text/event-stream",
        "MCP-Protocol-Version": PROTOCOL,
        **headers,
    }
    try:
        status, reply_headers, text = post(url, json.dumps(_initialize(1)).encode("utf-8"), base)
    except (OSError, ValueError):
        return "error", 0, ""
    if status == 401:
        return "login", 0, reply_headers.get("www-authenticate", "")
    if status >= 400:
        return "error", 0, ""
    session = reply_headers.get("mcp-session-id")
    if session:
        base["Mcp-Session-Id"] = session
    try:
        post(url, json.dumps(_rpc("notifications/initialized", None)).encode("utf-8"), base)
        status, reply_headers, text = post(url, json.dumps(_rpc("tools/list", 2, {})).encode("utf-8"), base)
    except (OSError, ValueError):
        return "error", 0, ""
    if status == 401:
        return "login", 0, reply_headers.get("www-authenticate", "")
    for message in _messages(text, reply_headers.get("content-type", "")):
        result = message.get("result")
        if message.get("id") == 2 and isinstance(result, dict):
            tools = result.get("tools")
            return "connected", len(tools) if isinstance(tools, list) else 0, ""
    return "error", 0, ""


def probe(item: dict[str, object], post: Post = http_post) -> tuple[str, int]:
    config = run_config(item)
    if config is None:
        return "error", 0
    if "url" in config:
        state, tools, _auth = probe_http(str(config["url"]), dict(config.get("headers") or {}), post)  # type: ignore[arg-type]
        return state, tools
    return probe_stdio(
        str(config["command"]),
        list(config.get("args") or []),  # type: ignore[arg-type]
        dict(config.get("env") or {}),  # type: ignore[arg-type]
        str(config.get("cwd") or "") or None,
    )


def http_get_json(url: str) -> object:
    request = urllib.request.Request(url, headers={"Accept": "application/json", "User-Agent": "workspace-agent"})
    with urllib.request.urlopen(request, timeout=15) as response:  # noqa: S310
        return json.loads(response.read().decode("utf-8"))


def _post_json(url: str, payload: dict[str, object], post: Post) -> object:
    status, _headers, text = post(
        url,
        json.dumps(payload).encode("utf-8"),
        {"Content-Type": "application/json", "Accept": "application/json"},
    )
    if status >= 400:
        raise OSError(status)
    return json.loads(text)


def _post_form(url: str, payload: dict[str, str], post: Post) -> object:
    status, _headers, text = post(
        url,
        urllib.parse.urlencode(payload).encode("utf-8"),
        {"Content-Type": "application/x-www-form-urlencoded", "Accept": "application/json"},
    )
    if status >= 400:
        raise OSError(status)
    return json.loads(text)


def _resource_metadata(www_authenticate: str) -> str:
    for part in www_authenticate.split(","):
        key, _, value = part.strip().partition("=")
        if key.lower().endswith("resource_metadata"):
            return value.strip().strip('"')
    return ""


def discover(url: str, www_authenticate: str, get: Get = http_get_json) -> dict[str, object]:
    """Metadados do recurso e do servidor de autorização, como pede o login do MCP."""
    parsed = urllib.parse.urlparse(url)
    origin = f"{parsed.scheme}://{parsed.netloc}"
    issuer = origin
    candidates = [_resource_metadata(www_authenticate)] if _resource_metadata(www_authenticate) else []
    candidates += [f"{origin}/.well-known/oauth-protected-resource{parsed.path}", f"{origin}/.well-known/oauth-protected-resource"]
    for candidate in candidates:
        try:
            data = get(candidate)
        except (OSError, ValueError):
            continue
        servers = data.get("authorization_servers") if isinstance(data, dict) else None
        if isinstance(servers, list) and servers and isinstance(servers[0], str):
            issuer = servers[0]
            break
    found = urllib.parse.urlparse(issuer)
    root = f"{found.scheme}://{found.netloc}"
    path = found.path.rstrip("/")
    for candidate in (
        f"{root}/.well-known/oauth-authorization-server{path}",
        f"{root}/.well-known/openid-configuration{path}",
        f"{issuer.rstrip('/')}/.well-known/openid-configuration",
        f"{root}/.well-known/oauth-authorization-server",
    ):
        try:
            data = get(candidate)
        except (OSError, ValueError):
            continue
        if isinstance(data, dict) and isinstance(data.get("authorization_endpoint"), str):
            return data
    return {
        "authorization_endpoint": f"{root}/authorize",
        "token_endpoint": f"{root}/token",
        "registration_endpoint": f"{root}/register",
    }


class Logins:
    """Login OAuth com PKCE. O acesso vai para o servidor gravado, não para a tela."""

    def __init__(self, get: Get = http_get_json, post: Post = http_post) -> None:
        self.get = get
        self.post = post
        self._pending: dict[str, dict[str, object]] = {}

    def start(self, url: str, www_authenticate: str, redirect: str, account: str, name: str) -> str:
        meta = discover(url, www_authenticate, self.get)
        client_id = ""
        client_secret = ""
        registration = meta.get("registration_endpoint")
        if isinstance(registration, str) and registration:
            client = _post_json(
                registration,
                {
                    "client_name": "workspace-agent",
                    "redirect_uris": [redirect],
                    "grant_types": ["authorization_code", "refresh_token"],
                    "response_types": ["code"],
                    "token_endpoint_auth_method": "none",
                },
                self.post,
            )
            if isinstance(client, dict):
                client_id = str(client.get("client_id") or "")
                client_secret = str(client.get("client_secret") or "")
        if not client_id:
            raise OSError("client")
        verifier = secrets.token_urlsafe(48)
        challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode("ascii")).digest()).rstrip(b"=").decode("ascii")
        state = secrets.token_urlsafe(24)
        query: dict[str, str] = {
            "response_type": "code",
            "client_id": client_id,
            "redirect_uri": redirect,
            "code_challenge": challenge,
            "code_challenge_method": "S256",
            "state": state,
            "resource": url,
        }
        scopes = meta.get("scopes_supported")
        if isinstance(scopes, list) and scopes:
            query["scope"] = " ".join(str(scope) for scope in scopes)
        self._pending[state] = {
            "account": account,
            "name": name,
            "verifier": verifier,
            "client_id": client_id,
            "client_secret": client_secret,
            "token_endpoint": meta.get("token_endpoint"),
            "redirect": redirect,
            "resource": url,
            "at": time.monotonic(),
        }
        endpoint = str(meta.get("authorization_endpoint"))
        joiner = "&" if "?" in endpoint else "?"
        return endpoint + joiner + urllib.parse.urlencode(query)

    def waiting(self) -> bool:
        now = time.monotonic()
        return any(now - float(item.get("at") or 0) < 600 for item in self._pending.values())

    def finish(self, state: str, code: str) -> tuple[str, str, dict[str, object]] | None:
        """Devolve conta, nome e o acesso do servidor que entrou."""
        pending = self._pending.pop(state, None)
        if pending is None or not code:
            return None
        payload = {
            "grant_type": "authorization_code",
            "code": code,
            "redirect_uri": str(pending["redirect"]),
            "client_id": str(pending["client_id"]),
            "code_verifier": str(pending["verifier"]),
            "resource": str(pending["resource"]),
        }
        if pending.get("client_secret"):
            payload["client_secret"] = str(pending["client_secret"])
        try:
            tokens = _post_form(str(pending["token_endpoint"]), payload, self.post)
        except (OSError, ValueError):
            return None
        if not isinstance(tokens, dict) or not isinstance(tokens.get("access_token"), str):
            return None
        oauth = {
            "token_endpoint": pending["token_endpoint"],
            "client_id": pending["client_id"],
            "refresh": tokens.get("refresh_token") or "",
        }
        return str(pending["account"]), str(pending["name"]), {"secret": tokens["access_token"], "oauth": oauth}


def open_in_profile(root: Path, account_id: str, url: str, which: Callable[[str], str | None] = shutil.which) -> bool:
    """Abre a página no perfil `browser/<id>` da conta em uso, fora do navegador do sistema."""
    from workspace_agent.core.copy_store import ensure_profile

    profile = ensure_profile(root, account_id)
    for name in BROWSERS:
        binary = which(name)
        if binary:
            subprocess.Popen(  # noqa: S603
                [binary, f"--user-data-dir={profile}", "--no-first-run", "--new-window", url],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
            )
            return True
    return False
