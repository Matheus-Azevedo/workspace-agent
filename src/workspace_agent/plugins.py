"""Plugins: marketplace do Cursor, repositório git ou pasta desta máquina."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import tempfile
import urllib.request
from collections.abc import Callable
from pathlib import Path

MARKETPLACE_REPO = "https://github.com/cursor/plugins"
MARKETPLACE_INDEX = "https://raw.githubusercontent.com/cursor/plugins/main/.cursor-plugin/marketplace.json"
MANIFESTS = (".cursor-plugin/plugin.json", ".claude-plugin/plugin.json", "plugin.json")
_SAFE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
Run = Callable[..., object]
FetchIndex = Callable[[], object]


def fetch_index() -> object:
    request = urllib.request.Request(MARKETPLACE_INDEX, headers={"User-Agent": "workspace-agent"})
    with urllib.request.urlopen(request, timeout=20) as response:  # noqa: S310
        return json.loads(response.read().decode("utf-8"))


def catalog(data: object) -> list[dict[str, str]]:
    raw = data.get("plugins") if isinstance(data, dict) else None
    rows: list[dict[str, str]] = []
    for item in raw if isinstance(raw, list) else []:
        if not isinstance(item, dict):
            continue
        name = item.get("name")
        source = item.get("source")
        if isinstance(name, str) and isinstance(source, str) and _SAFE.match(source):
            rows.append(
                {
                    "name": name,
                    "source": source,
                    "description": str(item.get("description") or ""),
                }
            )
    return rows


def search(rows: list[dict[str, str]], text: str, limit: int = 30) -> list[dict[str, str]]:
    needle = text.strip().lower()
    if not needle:
        return rows[:limit]
    hits = [row for row in rows if needle in row["name"].lower() or needle in row["description"].lower()]
    hits.sort(key=lambda row: (needle not in row["name"].lower(), row["name"]))
    return hits[:limit]


def read_manifest(folder: Path) -> dict[str, object] | None:
    for relative in MANIFESTS:
        path = folder / relative
        if path.is_file():
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, UnicodeError, json.JSONDecodeError):
                return None
            return data if isinstance(data, dict) else None
    return None


def plugin_skills(folder: Path) -> list[Path]:
    manifest = read_manifest(folder) or {}
    declared = manifest.get("skills")
    roots: list[Path] = []
    if isinstance(declared, str):
        roots.append(folder / declared)
    elif isinstance(declared, list):
        roots.extend(folder / str(item) for item in declared if isinstance(item, str))
    if not roots:
        roots.append(folder / "skills")
    found: list[Path] = []
    for root in roots:
        resolved = root.resolve()
        if not str(resolved).startswith(str(folder.resolve())) or not resolved.exists():
            continue
        if resolved.is_file() and resolved.name == "SKILL.md":
            found.append(resolved)
            continue
        found.extend(sorted(resolved.rglob("SKILL.md")))
    return found


def plugin_servers(folder: Path) -> dict[str, dict[str, object]]:
    """Os servidores que o plugin traz, no formato do registro de `mcp.json`."""
    manifest = read_manifest(folder) or {}
    declared = manifest.get("mcpServers")
    data: object = None
    if isinstance(declared, dict):
        data = {"mcpServers": declared}
    else:
        candidates = [folder / declared] if isinstance(declared, str) else []
        candidates += [folder / ".mcp.json", folder / "mcp.json"]
        for candidate in candidates:
            if candidate.is_file():
                try:
                    data = json.loads(candidate.read_text(encoding="utf-8"))
                except (OSError, UnicodeError, json.JSONDecodeError):
                    data = None
                break
    servers = data.get("mcpServers") if isinstance(data, dict) else None
    found: dict[str, dict[str, object]] = {}
    root = str(folder.resolve())
    for name, raw in servers.items() if isinstance(servers, dict) else []:
        if not isinstance(raw, dict) or not isinstance(name, str):
            continue
        record: dict[str, object] = {}
        if isinstance(raw.get("url"), str):
            record["url"] = raw["url"]
            if raw.get("type") == "sse":
                record["transport"] = "sse"
            if isinstance(raw.get("headers"), dict):
                record["headers"] = {str(k): str(v) for k, v in raw["headers"].items()}
        elif isinstance(raw.get("command"), str):
            record["command"] = raw["command"].replace("${CLAUDE_PLUGIN_ROOT}", root)
            record["args"] = [str(arg).replace("${CLAUDE_PLUGIN_ROOT}", root) for arg in raw.get("args") or []]
            if isinstance(raw.get("env"), dict):
                record["env"] = {str(k): str(v) for k, v in raw["env"].items()}
            record["cwd"] = root
        else:
            continue
        found[name] = record
    return found


def plugin_name(folder: Path, fallback: str) -> str:
    manifest = read_manifest(folder) or {}
    name = manifest.get("displayName") or manifest.get("name")
    return str(name) if isinstance(name, str) and name else fallback


def install_marketplace(root: Path, source: str, run: Run = subprocess.run) -> Path:
    """Baixa só a subpasta do plugin no repositório do marketplace."""
    if not _SAFE.match(source):
        raise ValueError("source")
    dest = root / "plugins" / source
    if dest.exists():
        return dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent) as scratch:
        work = Path(scratch) / "repo"
        run(["git", "clone", "--depth", "1", "--filter=blob:none", "--sparse", MARKETPLACE_REPO, str(work)], check=True, capture_output=True, timeout=180)
        run(["git", "-C", str(work), "sparse-checkout", "set", source], check=True, capture_output=True, timeout=180)
        if not (work / source).is_dir():
            raise FileNotFoundError(source)
        shutil.move(str(work / source), str(dest))
    return dest


def repository_url(text: str) -> str | None:
    cleaned = text.strip()
    if not cleaned or cleaned.startswith("-"):
        return None
    if re.match(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$", cleaned):
        return f"https://github.com/{cleaned}"
    if cleaned.startswith(("https://", "git@", "ssh://")):
        return cleaned
    return None


def install_repository(root: Path, text: str, run: Run = subprocess.run) -> Path:
    url = repository_url(text)
    if url is None:
        raise ValueError("url")
    tail = url.rstrip("/").rsplit("/", 1)[-1].rsplit(":", 1)[-1]
    name = tail[:-4] if tail.endswith(".git") else tail
    if not _SAFE.match(name):
        raise ValueError("name")
    dest = root / "plugins" / name
    if dest.exists():
        return dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    run(["git", "clone", "--depth", "1", url, str(dest)], check=True, capture_output=True, timeout=180)
    return dest


def remove_copy(root: Path, path: str) -> None:
    """Apaga só a cópia que este processo baixou em `plugins/`."""
    if not path:
        return
    target = Path(path).resolve()
    base = (root / "plugins").resolve()
    if target != base and str(target).startswith(str(base) + "/") and target.is_dir():
        shutil.rmtree(target)
