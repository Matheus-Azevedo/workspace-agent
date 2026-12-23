"""Galeria Open VSX. O domínio não lê a pasta do Cursor nem a do VS Code para listar."""

from __future__ import annotations

import base64
import json
import platform
import re
import shutil
import stat
import zipfile
from dataclasses import dataclass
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
UNSUPPORTED = "Esta máquina não tem pacote da extensão do Claude."
PRERELEASE = "O Open VSX só tem versão de pré-lançamento da extensão."
WRONG_PACKAGE = "O pacote não é o da extensão do Claude para esta máquina."
PLATFORMS = {"x86_64": "linux-x64", "amd64": "linux-x64", "aarch64": "linux-arm64", "arm64": "linux-arm64"}
# Quantas versões de `allVersions` se olham até achar uma estável.
STABLE_SCAN = 10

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


def claude_platform(machine: str | None = None) -> str | None:
    """A plataforma do pacote pela arquitetura da máquina. `None` se não há pacote para ela."""
    return PLATFORMS.get((machine if machine is not None else platform.machine()).lower())


def latest_url(namespace: str, name: str, target: str) -> str:
    return f"{detail_url(namespace, name)}/{quote(target)}/latest"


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
        if folder.name.startswith(".") or folder.is_symlink() or not folder.is_dir():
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
        if folder.name.startswith(".") or folder.is_symlink() or not folder.is_dir():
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


@dataclass(frozen=True)
class StableVersion:
    version: str
    download: str


def fetch_stable(namespace: str, name: str, target: str, client: GalleryClient) -> StableVersion | str:
    """A última versão estável do pacote da plataforma, ou a frase de recusa. Nada é baixado aqui."""
    if not _safe(namespace) or not _safe(name) or not _safe(target):
        return BROKEN
    try:
        payload = client.get_json(latest_url(namespace, name, target))
    except ExtensionRefused as exc:
        return exc.reason
    checked = _stable_of(payload, namespace, name, target)
    if checked is not None:
        return checked
    if not isinstance(payload, dict):
        return MISSING
    if payload.get("preRelease") is not True:
        return WRONG_PACKAGE
    listed = payload.get("allVersions")
    if isinstance(listed, dict):
        seen = 0
        for key, url in listed.items():
            if key == "latest" or not isinstance(key, str) or not isinstance(url, str) or not _safe(key):
                continue
            if seen >= STABLE_SCAN:
                break
            seen += 1
            try:
                assert_open_vsx(url)
                other = client.get_json(url)
            except ExtensionRefused:
                continue
            checked = _stable_of(other, namespace, name, target)
            if checked is not None:
                return checked
    return PRERELEASE


def _stable_of(payload: object, namespace: str, name: str, target: str) -> StableVersion | None:
    if not isinstance(payload, dict):
        return None
    if payload.get("verified") is not True or payload.get("preRelease") is not False:
        return None
    if payload.get("namespace") != namespace or payload.get("name") != name or payload.get("targetPlatform") != target:
        return None
    version = payload.get("version")
    files = payload.get("files")
    download = files.get("download") if isinstance(files, dict) else None
    if not isinstance(version, str) or not _safe(version) or not isinstance(download, str) or not download:
        return None
    try:
        assert_open_vsx(download)
    except ExtensionRefused:
        return None
    return StableVersion(version, download)


def install_stable(
    extensions_dir: Path, namespace: str, name: str, target: str, client: GalleryClient
) -> StableVersion | str:
    """Baixa e extrai a última estável ao lado das que já existem. Devolve a versão extraída, ou a frase de recusa."""
    found = fetch_stable(namespace, name, target, client)
    if isinstance(found, str):
        return found
    return download_stable(extensions_dir, name, found, client)


def download_stable(extensions_dir: Path, name: str, found: StableVersion, client: GalleryClient) -> StableVersion | str:
    try:
        blob = client.get_bytes(found.download)
        manifest, created = _extract(blob, extensions_dir)
    except ExtensionRefused as exc:
        return exc.reason
    if manifest.get("version") != found.version or _token(manifest.get("name"), "") != name:
        # Só sai a pasta que esta chamada criou: a que já existia (viva, ou de outra extensão) não é nossa.
        if created:
            shutil.rmtree(extensions_dir / _folder_name(manifest), ignore_errors=True)
        return WRONG_PACKAGE
    return found


def remove_older(extensions_dir: Path, namespace: str, name: str, keep_folder: str) -> None:
    """Tira as pastas anteriores da extensão; chamado só depois de a nova estar extraída por inteiro."""
    if not (extensions_dir / keep_folder).is_dir():
        return
    for folder in _installed_folders(extensions_dir, namespace, name):
        if folder.name != keep_folder:
            shutil.rmtree(folder, ignore_errors=True)


def folder_of(namespace: str, name: str, version: str) -> str:
    return f"{_token(namespace, 'local')}.{_token(name, 'extension')}-{_token(version, '0.0.0')}"


def installed_versions(extensions_dir: Path, namespace: str, name: str) -> list[str]:
    """As versões instaladas da extensão, lidas do `package.json` de cada pasta."""
    found: list[str] = []
    for folder in _installed_folders(extensions_dir, namespace, name):
        manifest = _read_manifest(folder / "package.json")
        version = manifest.get("version") if manifest is not None else None
        if isinstance(version, str) and version:
            found.append(version)
    return found


def installed_folder(extensions_dir: Path, namespace: str, name: str, version: str) -> Path | None:
    """A pasta real de uma versão instalada: a caixa e o sufixo de plataforma são os que estão em disco."""
    for folder in _installed_folders(extensions_dir, namespace, name):
        manifest = _read_manifest(folder / "package.json")
        if manifest is not None and manifest.get("version") == version:
            return folder
    return None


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
    return _extract(blob, extensions_dir)[0]


def _extract(blob: bytes, extensions_dir: Path) -> tuple[dict[str, object], bool]:
    """Extrai ao lado das pastas existentes. O `bool` diz se esta chamada criou a pasta (falso: já existia e ficou)."""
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
            return manifest, False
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
    return manifest, True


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
        # `.<pasta>.part` é sobra de extração interrompida: tem `package.json`, mas não está instalada.
        if folder.name.startswith(".") or folder.is_symlink() or not folder.is_dir():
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
        raw_mode = info.external_attr >> 16
        if stat.S_ISLNK(raw_mode):
            continue
        target = dest / inner
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(archive.read(info))
        target.chmod(_file_mode(raw_mode))


def _file_mode(raw_mode: int) -> int:
    """O modo do arquivo no zip: só os bits de permissão (nunca setuid, setgid nem sticky). Com `x`, ao menos 0o755."""
    perm = raw_mode & 0o777
    if perm == 0:
        return 0o644
    if perm & 0o111:
        return perm | 0o755
    return perm | 0o600


def restore_executables(folder: Path) -> bool:
    """Devolve o `x` aos arquivos de `resources/native-binary/` da pasta instalada, sem baixar nada.

    Falso se não deu (o chamador reinstala a mesma versão). Só mexe sob `folder`.
    """
    binaries = folder / "resources" / "native-binary"
    if folder.is_symlink() or not binaries.is_dir() or binaries.is_symlink():
        return True
    base = folder.resolve()
    try:
        for item in binaries.rglob("*"):
            if item.is_symlink() or not item.is_file() or not _inside(item.resolve(), base):
                continue
            mode = item.stat().st_mode & 0o777
            if not mode & 0o100:
                item.chmod(mode | 0o755)
    except OSError:
        return False
    return True
