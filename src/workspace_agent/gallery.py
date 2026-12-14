"""Galeria Open VSX. O domínio não lê a pasta do Cursor nem a do VS Code para listar."""

from __future__ import annotations

import base64
import json
import re
import shutil
import zipfile
from io import BytesIO
from pathlib import Path
from urllib.error import URLError
from urllib.parse import quote, urlencode, urlparse
from urllib.request import urlopen

GALLERY = "https://open-vsx.org"
PLACEHOLDER = "Buscar extensões no Open VSX"
REFUSED = "Esta extensão não roda nesta IDE."
CLOSED = "A galeria da Microsoft não entra."
MISSING = "O Open VSX não devolveu o pacote."
BROKEN = "O pacote não abre."
UNREACHABLE = "A busca não veio."
ABSENT = "Esta extensão não está instalada."
GONE = "Não deu para remover a extensão."

_BUILTIN_ICONS = frozenset({"Minimal (Cursor)", "Seti (Cursor)"})
_PACKAGED_ICONS = {
    "Material Icon Theme": "material-icon-theme",
    "VSCode Icons": "vscode-icons",
}
_ICON_SOURCES = {
    "Material Icon Theme": ("PKief", "material-icon-theme"),
    "VSCode Icons": ("vscode-icons-team", "vscode-icons"),
}
_TOKEN = re.compile(r"[^A-Za-z0-9._-]")


class ExtensionRefused(Exception):
    def __init__(self, reason: str) -> None:
        self.reason = reason
        super().__init__(reason)


class GalleryClient:
    def get_json(self, url: str) -> dict[str, object]:
        raise NotImplementedError

    def get_bytes(self, url: str) -> bytes:
        raise NotImplementedError


class EmptyGallery(GalleryClient):
    def get_json(self, url: str) -> dict[str, object]:
        assert_open_vsx(url)
        return {"extensions": []}

    def get_bytes(self, url: str) -> bytes:
        assert_open_vsx(url)
        raise ExtensionRefused(MISSING)


class OpenVsxClient(GalleryClient):
    def get_json(self, url: str) -> dict[str, object]:
        try:
            payload = json.loads(self.get_bytes(url).decode("utf-8"))
        except (UnicodeError, json.JSONDecodeError) as exc:
            raise ExtensionRefused(UNREACHABLE) from exc
        if not isinstance(payload, dict):
            raise ExtensionRefused(MISSING)
        return payload

    def get_bytes(self, url: str) -> bytes:
        assert_open_vsx(url)
        try:
            with urlopen(url, timeout=20) as response:  # noqa: S310
                return response.read()
        except (OSError, URLError, TimeoutError, UnicodeError, json.JSONDecodeError) as exc:
            raise ExtensionRefused(UNREACHABLE) from exc


def assert_open_vsx(url: str) -> None:
    host = urlparse(url).hostname or ""
    if host != "open-vsx.org":
        raise ExtensionRefused(CLOSED)


def search_url(query: str) -> str:
    return f"{GALLERY}/api/-/search?{urlencode({'query': query, 'size': '20'})}"


def recommended_url() -> str:
    return f"{GALLERY}/api/-/search?{urlencode({'size': '8', 'sortBy': 'downloadCount', 'sortOrder': 'desc'})}"


def detail_url(namespace: str, name: str) -> str:
    return f"{GALLERY}/api/{quote(namespace)}/{quote(name)}"


def foreign_dirs(home: Path) -> tuple[Path, Path]:
    return (home / ".cursor" / "extensions", home / ".vscode" / "extensions")


def public_editor_api(manifest: dict[str, object]) -> bool:
    engines = manifest.get("engines")
    if not isinstance(engines, dict) or "vscode" not in engines or "cursor" in engines:
        return False
    proposals = manifest.get("enabledApiProposals")
    return not (isinstance(proposals, list) and len(proposals) > 0)


def icon_theme_paints(name: str, extensions_dir: Path) -> bool:
    if name in _BUILTIN_ICONS:
        return True
    theme_id = _PACKAGED_ICONS.get(name)
    if theme_id is None or not extensions_dir.is_dir():
        return False
    for folder in extensions_dir.iterdir():
        if folder.is_symlink() or not folder.is_dir():
            continue
        manifest = _read_manifest(folder / "package.json")
        if manifest is None or not public_editor_api(manifest):
            continue
        contributes = manifest.get("contributes")
        themes = contributes.get("iconThemes") if isinstance(contributes, dict) else None
        if not isinstance(themes, list):
            continue
        for theme in themes:
            if isinstance(theme, dict) and theme.get("id") == theme_id:
                return True
    return False


def list_installed(extensions_dir: Path) -> tuple[dict[str, str], ...]:
    if not extensions_dir.is_dir():
        return ()
    rows: list[dict[str, str]] = []
    for folder in sorted(extensions_dir.iterdir(), key=lambda item: item.name):
        if folder.is_symlink() or not folder.is_dir():
            continue
        manifest = _read_manifest(folder / "package.json")
        if manifest is None or not public_editor_api(manifest):
            continue
        rows.append(_row(manifest, "active", _icon_file(folder, manifest)))
    return tuple(rows)


def fetch_vsix(namespace: str, name: str, client: GalleryClient) -> bytes | str:
    """Devolve o pacote do Open VSX ou a frase de recusa."""
    if not _safe(namespace) or not _safe(name):
        return BROKEN
    try:
        payload = client.get_json(detail_url(namespace, name))
    except ExtensionRefused as exc:
        return exc.reason
    if not isinstance(payload, dict):
        return MISSING
    preview = {
        "engines": payload.get("engines"),
        "enabledApiProposals": payload.get("enabledApiProposals"),
    }
    if payload.get("engines") is not None and not public_editor_api(preview):
        return REFUSED
    files = payload.get("files")
    download = files.get("download") if isinstance(files, dict) else None
    if not isinstance(download, str) or not download:
        return MISSING
    try:
        assert_open_vsx(download)
        return client.get_bytes(download)
    except ExtensionRefused as exc:
        return exc.reason


def icon_theme_source(name: str) -> tuple[str, str] | None:
    return _ICON_SOURCES.get(name)


def install_open_vsx(
    extensions_dir: Path,
    namespace: str,
    name: str,
    client: GalleryClient,
) -> str | None:
    blob = fetch_vsix(namespace, name, client)
    if isinstance(blob, str):
        return blob
    try:
        extract_vsix(blob, extensions_dir)
    except ExtensionRefused as exc:
        return exc.reason
    return None


def install_local_vsix(source: Path, extensions_dir: Path, home: Path) -> str | None:
    try:
        resolved = source.resolve()
    except OSError:
        return BROKEN
    if resolved.suffix != ".vsix" or not resolved.is_file() or resolved.is_symlink():
        return BROKEN
    if not any(_inside(resolved, root) for root in foreign_dirs(home)):
        return BROKEN
    try:
        before = resolved.read_bytes()
    except OSError:
        return BROKEN
    try:
        extract_vsix(before, extensions_dir)
    except ExtensionRefused as exc:
        return exc.reason
    try:
        after = resolved.read_bytes()
    except OSError:
        return BROKEN
    if after != before:
        return BROKEN
    return None


def uninstall_extension(extensions_dir: Path, namespace: str, name: str) -> str | None:
    if not _safe(namespace) or not _safe(name):
        return BROKEN
    folders = _installed_folders(extensions_dir, namespace, name)
    remembered = _extension_remembered(extensions_dir, namespace, name)
    if not folders and not remembered:
        return ABSENT
    for folder in folders:
        try:
            shutil.rmtree(folder)
        except OSError:
            return GONE
    if not _forget_extension(extensions_dir, namespace, name):
        return GONE
    return None


def gallery_view(
    extensions_dir: Path,
    client: GalleryClient,
    action: dict[str, object] | None = None,
    home: Path | None = None,
) -> dict[str, object]:
    payload = action or {}
    kind = payload.get("action")
    query = payload.get("query") if isinstance(payload.get("query"), str) else ""
    notice: str | None = None
    uninstall_id: str | None = None
    if kind == "install":
        namespace = payload.get("namespace") if isinstance(payload.get("namespace"), str) else ""
        name = payload.get("extension") if isinstance(payload.get("extension"), str) else ""
        notice = install_open_vsx(extensions_dir, namespace, name, client)
        query = ""
    elif kind == "uninstall":
        namespace = payload.get("namespace") if isinstance(payload.get("namespace"), str) else ""
        name = payload.get("extension") if isinstance(payload.get("extension"), str) else ""
        notice = uninstall_extension(extensions_dir, namespace, name)
        if notice is None and _safe(namespace) and _safe(name):
            uninstall_id = f"{namespace}.{name}".casefold()
        query = ""
    elif kind == "installVsix":
        raw = payload.get("path") if isinstance(payload.get("path"), str) else ""
        notice = install_local_vsix(Path(raw), extensions_dir, home or Path.home())
        query = ""
    elif kind not in {None, "load", "search"}:
        query = ""
    document = _document(extensions_dir, query, client)
    if notice:
        document["notice"] = notice
    if uninstall_id:
        document["uninstallId"] = uninstall_id
    return document


def extract_vsix(blob: bytes, extensions_dir: Path) -> dict[str, object]:
    try:
        archive = zipfile.ZipFile(BytesIO(blob))
    except zipfile.BadZipFile as exc:
        raise ExtensionRefused(BROKEN) from exc
    with archive:
        try:
            raw = archive.read("extension/package.json")
        except KeyError as exc:
            raise ExtensionRefused(BROKEN) from exc
        try:
            manifest = json.loads(raw.decode("utf-8"))
        except (UnicodeError, json.JSONDecodeError) as exc:
            raise ExtensionRefused(BROKEN) from exc
        if not isinstance(manifest, dict) or not public_editor_api(manifest):
            raise ExtensionRefused(REFUSED)
        extensions_dir.mkdir(parents=True, exist_ok=True)
        dest = extensions_dir / _folder_name(manifest)
        if dest.exists():
            return manifest
        stage = extensions_dir / f".{_folder_name(manifest)}.part"
        if stage.exists():
            shutil.rmtree(stage)
        stage.mkdir()
        try:
            _unpack(archive, stage)
            stage.rename(dest)
        except Exception:
            shutil.rmtree(stage, ignore_errors=True)
            raise
    return manifest


def _document(extensions_dir: Path, query: str, client: GalleryClient) -> dict[str, object]:
    installed = list_installed(extensions_dir)
    known = {item["id"] for item in installed}
    url = search_url(query.strip()) if query.strip() else recommended_url()
    recommended = tuple(item for item in _hits(client, url) if item["id"] not in known)
    shown = installed
    needle = query.strip().casefold()
    if needle:
        shown = tuple(
            item
            for item in installed
            if needle in item["name"].casefold()
            or needle in item["summary"].casefold()
            or needle in item["id"].casefold()
        )
    return {
        "placeholder": PLACEHOLDER,
        "gallery": GALLERY,
        "query": query,
        "installed": [dict(item) for item in shown],
        "recommended": [dict(item) for item in recommended],
    }


def _hits(client: GalleryClient, url: str) -> tuple[dict[str, str], ...]:
    try:
        payload = client.get_json(url)
    except (ExtensionRefused, OSError, ValueError, TypeError):
        return ()
    raw = payload.get("extensions") if isinstance(payload, dict) else None
    if not isinstance(raw, list):
        return ()
    rows: list[dict[str, str]] = []
    for item in raw:
        if not isinstance(item, dict):
            continue
        namespace = item.get("namespace")
        name = item.get("name")
        if not isinstance(namespace, str) or not isinstance(name, str):
            continue
        display = item.get("displayName") if isinstance(item.get("displayName"), str) else name
        description = item.get("description") if isinstance(item.get("description"), str) else ""
        rows.append(
            _row(
                {
                    "publisher": namespace,
                    "name": name,
                    "displayName": display,
                    "description": description,
                },
                "install",
                _icon_url(item.get("files")),
            )
        )
    return tuple(rows)


def _icon_url(files: object) -> str:
    if not isinstance(files, dict):
        return ""
    icon = files.get("icon")
    if not isinstance(icon, str) or not icon.startswith("https://open-vsx.org/"):
        return ""
    if "marketplace.visualstudio.com" in icon:
        return ""
    return icon


def _icon_file(folder: Path, manifest: dict[str, object]) -> str:
    raw = manifest.get("icon")
    if not isinstance(raw, str) or not raw or raw.startswith(("http://", "https://")):
        return ""
    path = (folder / raw).resolve()
    if not _inside(path, folder.resolve()) or not path.is_file():
        return ""
    try:
        blob = path.read_bytes()
    except OSError:
        return ""
    if not blob or len(blob) > 65536:
        return ""
    kind = "image/png"
    if path.suffix.lower() == ".svg":
        kind = "image/svg+xml"
    elif path.suffix.lower() in {".jpg", ".jpeg"}:
        kind = "image/jpeg"
    return f"data:{kind};base64,{base64.b64encode(blob).decode('ascii')}"


def _row(manifest: dict[str, object], state: str, icon: str = "") -> dict[str, str]:
    publisher = _token(manifest.get("publisher"), "local")
    name = _token(manifest.get("name"), "extension")
    display = manifest.get("displayName")
    title = display.strip() if isinstance(display, str) and display.strip() else name
    description = manifest.get("description") if isinstance(manifest.get("description"), str) else ""
    ident = f"{publisher}.{name}"
    tones = ("", "b", "c")
    return {
        "id": ident,
        "namespace": publisher,
        "extension": name,
        "name": title,
        "summary": _one_line(description),
        "mark": title[:1].upper(),
        "icon": icon,
        "tone": tones[sum(ord(char) for char in ident) % 3],
        "state": state,
    }


def _one_line(description: str) -> str:
    compact = " ".join(description.split())
    sentence = compact.split(".", 1)[0].strip()
    return sentence[:160]


def _read_manifest(path: Path) -> dict[str, object] | None:
    if not path.is_file() or path.is_symlink():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError):
        return None
    return data if isinstance(data, dict) else None


def _folder_name(manifest: dict[str, object]) -> str:
    publisher = _token(manifest.get("publisher"), "local")
    name = _token(manifest.get("name"), "extension")
    version = _token(manifest.get("version"), "0.0.0")
    return f"{publisher}.{name}-{version}"


def _extension_id(namespace: str, name: str) -> str:
    return f"{namespace}.{name}".casefold()


def _installed_folders(extensions_dir: Path, namespace: str, name: str) -> list[Path]:
    if not extensions_dir.is_dir():
        return []
    want = _extension_id(namespace, name)
    prefix = f"{want}-"
    found: list[Path] = []
    for folder in extensions_dir.iterdir():
        if folder.is_symlink() or not folder.is_dir():
            continue
        manifest = _read_manifest(folder / "package.json")
        if manifest is not None:
            publisher = _token(manifest.get("publisher"), "")
            extension = _token(manifest.get("name"), "")
            if publisher and extension and _extension_id(publisher, extension) == want:
                found.append(folder)
                continue
        if folder.name.casefold().startswith(prefix):
            found.append(folder)
    return found


def _extension_remembered(extensions_dir: Path, namespace: str, name: str) -> bool:
    path = extensions_dir / "extensions.json"
    if not path.is_file() or path.is_symlink():
        return False
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError):
        return False
    if not isinstance(data, list):
        return False
    want = _extension_id(namespace, name)
    for item in data:
        if not isinstance(item, dict):
            continue
        identifier = item.get("identifier")
        if not isinstance(identifier, dict):
            continue
        ident = identifier.get("id")
        if isinstance(ident, str) and ident.casefold() == want:
            return True
    return False


def _forget_extension(extensions_dir: Path, namespace: str, name: str) -> bool:
    path = extensions_dir / "extensions.json"
    if not path.is_file() or path.is_symlink():
        return True
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError):
        return False
    if not isinstance(data, list):
        return False
    want = _extension_id(namespace, name)
    kept: list[object] = []
    for item in data:
        if not isinstance(item, dict):
            kept.append(item)
            continue
        identifier = item.get("identifier")
        ident = identifier.get("id") if isinstance(identifier, dict) else None
        if isinstance(ident, str) and ident.casefold() == want:
            continue
        kept.append(item)
    try:
        path.write_text(json.dumps(kept, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    except OSError:
        return False
    return True


def _token(value: object, fallback: str) -> str:
    text = value if isinstance(value, str) else ""
    cleaned = _TOKEN.sub("", text).strip("._-")
    return cleaned or fallback


def _safe(value: str) -> bool:
    return bool(value) and _TOKEN.sub("", value) == value and value not in {".", ".."}


def _inside(path: Path, root: Path) -> bool:
    try:
        path.relative_to(root.resolve())
    except (OSError, ValueError):
        return False
    return True


def _unpack(archive: zipfile.ZipFile, dest: Path) -> None:
    prefix = "extension/"
    for info in archive.infolist():
        name = info.filename
        if not name.startswith(prefix) or name.endswith("/"):
            continue
        inner = Path(name[len(prefix) :])
        if not inner.parts or ".." in inner.parts:
            continue
        target = dest / inner
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(archive.read(info))
