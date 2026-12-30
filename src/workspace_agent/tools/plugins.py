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

from workspace_agent.tools import mcp_servers

MARKETPLACE_REPO = "https://github.com/cursor/plugins"
MARKETPLACE_INDEX = "https://raw.githubusercontent.com/cursor/plugins/main/.cursor-plugin/marketplace.json"
CURSOR_MARKETPLACE_LABEL = "Marketplace Cursor (cursor/plugins)"
MARKETPLACE_API = "https://cursor.com/api/dashboard/list-marketplace-plugins"
MANIFESTS = (".cursor-plugin/plugin.json", ".claude-plugin/plugin.json", "plugin.json")
_SAFE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
_SEGMENT = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
Run = Callable[..., object]
FetchIndex = Callable[[], object]


def fetch_cursor_api() -> object:
    body = json.dumps({"query": "", "limit": 500}).encode("utf-8")
    request = urllib.request.Request(
        MARKETPLACE_API,
        data=body,
        headers={
            "User-Agent": "workspace-agent",
            "Content-Type": "application/json",
            "Accept": "application/json",
        },
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=30) as response:  # noqa: S310
        return json.loads(response.read().decode("utf-8"))


def fetch_github_index() -> object:
    request = urllib.request.Request(MARKETPLACE_INDEX, headers={"User-Agent": "workspace-agent"})
    with urllib.request.urlopen(request, timeout=20) as response:  # noqa: S310
        return json.loads(response.read().decode("utf-8"))


def fetch_index() -> object:
    """Lista do marketplace: API do Cursor; se falhar, o JSON do GitHub."""
    try:
        data = fetch_cursor_api()
    except Exception:
        data = None
    if isinstance(data, dict) and isinstance(data.get("plugins"), list) and data["plugins"]:
        return data
    return fetch_github_index()


def _safe_relpath(text: str) -> bool:
    if not text or text.startswith("/") or text.startswith("\\"):
        return False
    parts = [part for part in text.replace("\\", "/").split("/") if part not in {"", "."}]
    if not parts or any(part == ".." for part in parts):
        return False
    return all(_SEGMENT.match(part) for part in parts)


def _has_entries(value: object) -> bool:
    if isinstance(value, list):
        return len(value) > 0
    if isinstance(value, dict):
        return len(value) > 0
    return False


def catalog(data: object) -> list[dict[str, str]]:
    raw = data.get("plugins") if isinstance(data, dict) else None
    rows: list[dict[str, str]] = []
    seen: set[str] = set()
    for item in raw if isinstance(raw, list) else []:
        if not isinstance(item, dict):
            continue
        row = _row_from_item(item)
        if row is None or row["source"] in seen:
            continue
        seen.add(row["source"])
        rows.append(row)
    return rows


def _row_from_item(item: dict[str, object]) -> dict[str, str] | None:
    name = item.get("name")
    if not isinstance(name, str) or not name.strip():
        return None
    slug = name.strip()
    display = item.get("displayName")
    label = display.strip() if isinstance(display, str) and display.strip() else slug
    description = item.get("description")
    if not isinstance(description, str):
        description = ""

    git_url = item.get("gitUrl") or item.get("repositoryUrl") or ""
    if not isinstance(git_url, str):
        git_url = ""
    git_url = git_url.strip()
    git_path_raw = item.get("gitPath")
    git_path = git_path_raw.strip() if isinstance(git_path_raw, str) else ""
    if git_path in {".", "./"}:
        git_path = ""

    source_raw = item.get("source")
    source = source_raw.strip() if isinstance(source_raw, str) else ""

    if source and _safe_relpath(source):
        # Índice do GitHub: source é a pasta no monorepo.
        path = source
        url = git_url or MARKETPLACE_REPO
        key = source
    elif git_url:
        # API do Cursor: repositório próprio ou pasta no monorepo.
        path = git_path if git_path and _safe_relpath(git_path) else ""
        url = git_url
        key = slug if _SAFE.match(slug) else (Path(path).name if path else "")
        if not key or not _SAFE.match(key):
            return None
    else:
        return None

    return {
        "name": label,
        "source": key,
        "description": description,
        "slug": slug,
        "gitUrl": url,
        "gitPath": path,
        "mcp": "1" if _has_entries(item.get("mcpServers")) else "",
        "skills": "1" if _has_entries(item.get("skills")) else "",
    }


def search(rows: list[dict[str, str]], text: str, limit: int = 30) -> list[dict[str, str]]:
    needle = text.strip().lower()
    if not needle:
        return rows[:limit]

    def haystack(row: dict[str, str]) -> str:
        return " ".join(
            part
            for part in (
                row.get("name") or "",
                row.get("slug") or "",
                row.get("source") or "",
                row.get("description") or "",
            )
            if part
        ).lower()

    hits = [row for row in rows if needle in haystack(row)]
    hits.sort(
        key=lambda row: (
            needle not in (row.get("name") or "").lower(),
            needle not in (row.get("slug") or "").lower(),
            row.get("name") or "",
        )
    )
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
            record["command"] = raw["command"]
            record["args"] = [str(arg) for arg in raw.get("args") or []]
            if isinstance(raw.get("env"), dict):
                record["env"] = {str(k): str(v) for k, v in raw["env"].items()}
            record["cwd"] = root
            record = mcp_servers.harden_stdio(record, plugin_root=root)
        else:
            continue
        found[name] = record
    return found


def plugin_name(folder: Path, fallback: str) -> str:
    manifest = read_manifest(folder) or {}
    name = manifest.get("displayName") or manifest.get("name")
    return str(name) if isinstance(name, str) and name else fallback


def _is_marketplace_repo(url: str) -> bool:
    cleaned = url.rstrip("/").lower()
    return cleaned == MARKETPLACE_REPO.lower() or cleaned.endswith("/cursor/plugins") or cleaned.endswith(
        "/cursor/plugins.git"
    )


def install_marketplace(
    root: Path,
    source: str,
    run: Run = subprocess.run,
    *,
    git_url: str = "",
    git_path: str = "",
) -> Path:
    """Baixa o plugin do marketplace (API ou monorepo do GitHub)."""
    url = (git_url or MARKETPLACE_REPO).strip()
    path = (git_path or "").strip()
    if path in {".", "./"}:
        path = ""
    # No monorepo oficial, `source` é a pasta (teaching ou third_party/gmail).
    if not path and source and _safe_relpath(source) and _is_marketplace_repo(url):
        path = source
    leaf = Path(path).name if path else source.strip()
    if not leaf or not _SAFE.match(leaf):
        raise ValueError("source")
    if path and not _safe_relpath(path):
        raise ValueError("source")
    dest = root / "plugins" / leaf
    if dest.exists():
        return dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    if path:
        _sparse_copy(url, path, dest, run)
    else:
        _clone_repo(url, dest, run)
    return dest


def _sparse_copy(url: str, path: str, dest: Path, run: Run) -> None:
    with tempfile.TemporaryDirectory(dir=dest.parent) as scratch:
        work = Path(scratch) / "repo"
        run(
            ["git", "clone", "--depth", "1", "--filter=blob:none", "--sparse", url, str(work)],
            check=True,
            capture_output=True,
            timeout=180,
        )
        run(
            ["git", "-C", str(work), "sparse-checkout", "set", path],
            check=True,
            capture_output=True,
            timeout=180,
        )
        source_dir = work / path
        resolved = source_dir.resolve()
        if not resolved.is_relative_to(work.resolve()) or resolved == work.resolve() or not source_dir.is_dir():
            raise FileNotFoundError(path)
        shutil.move(str(source_dir), str(dest))


def _clone_repo(url: str, dest: Path, run: Run) -> None:
    run(["git", "clone", "--depth", "1", url, str(dest)], check=True, capture_output=True, timeout=180)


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


def lookup_market_row(rows: list[dict[str, str]], source: str) -> dict[str, str] | None:
    needle = source.strip()
    if not needle:
        return None
    for row in rows:
        if row.get("source") == needle or row.get("slug") == needle or row.get("name") == needle:
            return row
    return None
