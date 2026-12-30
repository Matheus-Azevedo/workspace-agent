"""Galeria Open VSX. Sem rede e sem o marketplace da Microsoft."""

from conftest import space_args
import inspect
import json
import socket
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

from workspace_agent.__main__ import start, stop
from workspace_agent.core.domain import Catalog
from workspace_agent.space.editor_settings import EditorSettings
from workspace_agent.core.folders import Folders
from workspace_agent.tools.gallery import (
    ABSENT,
    CLOSED,
    ExtensionRefused,
    GALLERY,
    PLACEHOLDER,
    REFUSED,
    GalleryClient,
    assert_open_vsx,
    detail_url,
    gallery_view,
    icon_theme_paints,
    install_local_vsix,
    install_open_vsx,
    list_installed,
    recommended_url,
    search_url,
    uninstall_extension,
)
from workspace_agent.space.http import HomeListener
from workspace_agent.accounts.keys import write_key
from workspace_agent.network.phone import Phone
from workspace_agent.network.tunnel import Tunnel
from workspace_agent.desktop.window import open_window
from conftest import with_credential

ROOT = Path(__file__).resolve().parents[1]
EXTENSION = ROOT / "editor-extension"
DESIGN = (ROOT / "docs" / "design" / "editor.html").read_text(encoding="utf-8")
PAGE = (EXTENSION / "extensoes.html").read_text(encoding="utf-8")
SOURCE = (EXTENSION / "extension.js").read_text(encoding="utf-8")
SHELL = json.loads((EXTENSION / "shell.json").read_text(encoding="utf-8"))
SETTINGS = (EXTENSION / "configuracoes.html").read_text(encoding="utf-8")
CHAT = (EXTENSION / "chat.html").read_text(encoding="utf-8")

PUBLIC = {
    "name": "material-icon-theme",
    "publisher": "pkief",
    "displayName": "Material Icon Theme",
    "description": "Pinta a árvore. O resto fica de fora.",
    "version": "5.0.0",
    "engines": {"vscode": "^1.80.0"},
    "contributes": {"iconThemes": [{"id": "material-icon-theme"}]},
}
ICONS = {
    "name": "vscode-icons",
    "publisher": "vscode-icons-team",
    "displayName": "VSCode Icons",
    "description": "Outro conjunto de ícones.",
    "version": "12.0.0",
    "engines": {"vscode": "^1.80.0"},
    "contributes": {"iconThemes": [{"id": "vscode-icons"}]},
}


class FakeGallery(GalleryClient):
    def __init__(self) -> None:
        self.urls: list[str] = []
        self.pages: dict[str, dict[str, object]] = {}
        self.files: dict[str, bytes] = {}

    def get_json(self, url: str) -> dict[str, object]:
        assert_open_vsx(url)
        self.urls.append(url)
        return self.pages.get(url, {"extensions": []})

    def get_bytes(self, url: str) -> bytes:
        assert_open_vsx(url)
        self.urls.append(url)
        if url not in self.files:
            raise ExtensionRefused("sem arquivo")
        return self.files[url]


def _vsix(manifest: dict[str, object], marker: bytes) -> bytes:
    buffer = BytesIO()
    with ZipFile(buffer, "w") as archive:
        archive.writestr("extension/package.json", json.dumps(manifest))
        archive.writestr("extension/origem.txt", marker)
    return buffer.getvalue()


def _exchange(host: str, port: int, raw: bytes) -> tuple[int, str]:
    with socket.create_connection((host, port), timeout=2) as conn:
        conn.sendall(with_credential(raw))
        data = b""
        while True:
            chunk = conn.recv(4096)
            if not chunk:
                break
            data += chunk
    head, _, body = data.partition(b"\r\n\r\n")
    status = int(head.split(b" ", 2)[1])
    return status, body.decode("utf-8")


def test_half_follows_the_drawing_and_keeps_fictional_names_there() -> None:
    assert 'placeholder="Buscar extensões no Open VSX"' in PAGE
    assert "INSTALADAS" in PAGE
    assert "RECOMENDADAS" in PAGE
    assert "ext-mark" in PAGE
    assert "ext-state" in PAGE
    assert "Desinstalar" in PAGE
    assert "Instalar" in PAGE
    assert "Instalando" in PAGE
    assert "Desinstalando" in PAGE
    assert "markBusy" in PAGE
    assert "data-action" in PAGE
    assert "Português (Brasil)" not in PAGE
    assert "EditorConfig" not in PAGE
    assert ">Ícones<" not in PAGE
    for text in ("EditorConfig", "INSTALADAS", "RECOMENDADAS", "Desinstalar", 'placeholder="Buscar extensões no Open VSX"'):
        assert text in DESIGN
    assert SHELL["panes"] == [
        "arquivos",
        "visualizador",
        "source-control",
        "terminal",
        "logs",
        "extensoes",
        "configuracoes",
    ]
    assert SHELL["extensionSections"] == ["Instaladas", "Recomendadas"]
    assert "MCP e plugins" in SETTINGS
    assert "Adicionar plugin" in SETTINGS
    assert 'aria-label="Chat"' in CHAT
    assert "editor/extensoes" in SOURCE
    assert "fileIconPaints" in SOURCE
    assert "https://open-vsx.org" not in SOURCE
    assert "marketplace.visualstudio.com" not in SOURCE
    assert "loja-api" not in SOURCE


def test_search_consults_open_vsx_and_not_microsoft(tmp_path: Path) -> None:
    client = FakeGallery()
    client.pages[search_url("tema")] = {
        "extensions": [
            {
                "namespace": "pkief",
                "name": "material-icon-theme",
                "displayName": "Material Icon Theme",
                "description": "Pinta a árvore. O resto fica de fora.",
            }
        ]
    }
    shown = gallery_view(tmp_path / "extensions", client, {"action": "search", "query": "tema"})
    assert client.urls == [search_url("tema")]
    assert shown["gallery"] == GALLERY
    assert shown["placeholder"] == PLACEHOLDER
    assert all(url.startswith("https://open-vsx.org/") for url in client.urls)
    assert all("marketplace.visualstudio.com" not in url for url in client.urls)
    item = shown["recommended"][0]
    assert item["name"] == "Material Icon Theme"
    assert item["summary"] == "Pinta a árvore"
    assert "\n" not in item["summary"]
    assert item["mark"] == "M"
    assert item["state"] == "install"
    with_closed = FakeGallery()
    with_closed.pages[detail_url("pkief", "material-icon-theme")] = {
        "namespace": "pkief",
        "name": "material-icon-theme",
        "engines": {"vscode": "^1.80.0"},
        "files": {"download": "https://marketplace.visualstudio.com/items"},
    }
    notice = install_open_vsx(tmp_path / "extensions", "pkief", "material-icon-theme", with_closed)
    assert notice == CLOSED
    assert with_closed.files == {}
    assert not (tmp_path / "extensions" / "pkief.material-icon-theme-5.0.0").exists()


def test_community_copy_comes_from_open_vsx(tmp_path: Path) -> None:
    home = tmp_path / "casa"
    cursor = home / ".cursor" / "extensions"
    cursor.mkdir(parents=True)
    original = _vsix(PUBLIC, b"cursor")
    packed = cursor / "material.vsix"
    packed.write_bytes(original)
    download = "https://open-vsx.org/api/pkief/material-icon-theme/file.vsix"
    client = FakeGallery()
    client.pages[detail_url("pkief", "material-icon-theme")] = {
        "namespace": "pkief",
        "name": "material-icon-theme",
        "engines": {"vscode": "^1.80.0"},
        "files": {"download": download},
    }
    client.files[download] = _vsix(PUBLIC, b"openvsx")
    dest_root = tmp_path / "editor" / "extensions"
    assert install_open_vsx(dest_root, "pkief", "material-icon-theme", client) is None
    installed = dest_root / "pkief.material-icon-theme-5.0.0"
    assert (installed / "origem.txt").read_bytes() == b"openvsx"
    assert packed.read_bytes() == original
    assert list_installed(dest_root)[0]["state"] == "active"
    assert list_installed(dest_root)[0]["name"] == "Material Icon Theme"


def test_uninstall_removes_copy_and_extensions_json(tmp_path: Path) -> None:
    dest_root = tmp_path / "editor" / "extensions"
    assert install_local_vsix(_packed(tmp_path, PUBLIC, ".cursor"), dest_root, tmp_path) is None
    folder = dest_root / "pkief.material-icon-theme-5.0.0"
    assert folder.is_dir()
    (dest_root / "extensions.json").write_text(
        json.dumps(
            [
                {
                    "identifier": {"id": "pkief.material-icon-theme"},
                    "version": "5.0.0",
                    "relativeLocation": folder.name,
                },
                {
                    "identifier": {"id": "outra.ext"},
                    "version": "1.0.0",
                    "relativeLocation": "outra.ext-1.0.0",
                },
            ]
        ),
        encoding="utf-8",
    )
    shown = gallery_view(
        dest_root,
        FakeGallery(),
        {"action": "uninstall", "namespace": "PKief", "extension": "material-icon-theme"},
    )
    assert shown.get("notice") is None
    assert shown["uninstallId"] == "pkief.material-icon-theme"
    assert list_installed(dest_root) == ()
    assert not folder.exists()
    remaining = json.loads((dest_root / "extensions.json").read_text(encoding="utf-8"))
    assert remaining == [
        {
            "identifier": {"id": "outra.ext"},
            "version": "1.0.0",
            "relativeLocation": "outra.ext-1.0.0",
        }
    ]
    assert uninstall_extension(dest_root, "PKief", "material-icon-theme") == ABSENT


def test_local_vsix_is_copied_and_foreign_folders_stay_unlisted(tmp_path: Path) -> None:
    home = tmp_path / "casa"
    cursor = home / ".cursor" / "extensions"
    vscode = home / ".vscode" / "extensions"
    cursor.mkdir(parents=True)
    vscode.mkdir(parents=True)
    foreign = cursor / "outra.ext-1.0.0"
    foreign.mkdir()
    (foreign / "package.json").write_text(
        json.dumps(
            {
                "name": "ext",
                "publisher": "outra",
                "displayName": "Extensão do Cursor",
                "version": "1.0.0",
                "engines": {"vscode": "^1.80.0"},
            }
        ),
        encoding="utf-8",
    )
    cursor_bytes = _vsix(PUBLIC, b"cursor")
    vscode_bytes = _vsix(ICONS, b"vscode")
    cursor_file = cursor / "material.vsix"
    vscode_file = vscode / "icons.vsix"
    cursor_file.write_bytes(cursor_bytes)
    vscode_file.write_bytes(vscode_bytes)
    dest_root = tmp_path / "editor" / "extensions"
    client = FakeGallery()
    before = gallery_view(dest_root, client, {"action": "load"}, home)
    assert before["installed"] == []
    assert "Extensão do Cursor" not in json.dumps(before)
    assert client.urls == [recommended_url()]
    assert install_local_vsix(cursor_file, dest_root, home) is None
    assert install_local_vsix(vscode_file, dest_root, home) is None
    assert cursor_file.read_bytes() == cursor_bytes
    assert vscode_file.read_bytes() == vscode_bytes
    assert sorted(path.name for path in cursor.iterdir()) == ["material.vsix", "outra.ext-1.0.0"]
    names = {item["name"] for item in list_installed(dest_root)}
    assert names == {"Material Icon Theme", "VSCode Icons"}
    assert all(item["state"] == "active" for item in list_installed(dest_root))
    outside = tmp_path / "fora.vsix"
    outside.write_bytes(cursor_bytes)
    assert install_local_vsix(outside, dest_root, home) == "O pacote não abre."
    link = dest_root / "atalho"
    link.symlink_to(foreign, target_is_directory=True)
    assert "Extensão do Cursor" not in {item["name"] for item in list_installed(dest_root)}


def test_closed_api_does_not_run(tmp_path: Path) -> None:
    dest_root = tmp_path / "extensions"
    cases = [
        {**PUBLIC, "name": "so-cursor", "publisher": "anysphere", "engines": {"cursor": "^1.0.0", "vscode": "^1.80.0"}},
        {**PUBLIC, "name": "sem-vscode", "publisher": "anysphere", "engines": {"cursor": "^1.0.0"}},
        {**PUBLIC, "name": "proposta", "publisher": "ms", "enabledApiProposals": ["contribEditorContentMenu"]},
    ]
    for manifest in cases:
        client = FakeGallery()
        download = f"https://open-vsx.org/api/{manifest['publisher']}/{manifest['name']}/file.vsix"
        client.pages[detail_url(str(manifest["publisher"]), str(manifest["name"]))] = {
            "engines": manifest["engines"],
            "files": {"download": download},
        }
        client.files[download] = _vsix(manifest, b"fechada")
        notice = install_open_vsx(
            dest_root,
            str(manifest["publisher"]),
            str(manifest["name"]),
            client,
        )
        assert notice == REFUSED
    assert list(dest_root.glob("*")) == [] if dest_root.exists() else True
    assert list_installed(dest_root) == ()


def test_plugin_catalog_stays_on_the_mcp_tab(tmp_path: Path) -> None:
    board = EditorSettings(tmp_path)
    folders = Folders(Catalog((), None), tmp_path / "folders.json")
    phone = Phone(tmp_path / "phone-secret.json", "wsa_segredo")
    board.apply(
        {"action": "addPlugin", "name": "meu-plugin", "origin": "marketplace"},
        folders=folders,
        phone=phone,
        tunnel=Tunnel(lambda _port, _drop: None),  # type: ignore[arg-type, return-value]
        pick=lambda: None,
    )
    document = board.document(folders, phone, "192.168.0.20", Tunnel(lambda _port, _drop: None))  # type: ignore[arg-type, return-value]
    plugins = document["plugins"]
    assert isinstance(plugins, list)
    assert plugins[0]["origin"] == "marketplace"
    shown = gallery_view(board.extensions_dir, FakeGallery(), {"action": "load"})
    assert "meu-plugin" not in json.dumps(shown)
    assert "habilidade" not in json.dumps(shown)


def test_icon_themes_paint_when_the_extension_is_installed(tmp_path: Path) -> None:
    dest_root = tmp_path / "editor" / "extensions"
    assert icon_theme_paints("Material Icon Theme", dest_root) is False
    assert icon_theme_paints("VSCode Icons", dest_root) is False
    assert icon_theme_paints("Seti (Cursor)", dest_root) is True
    assert icon_theme_paints("None", dest_root) is False
    assert install_local_vsix(_packed(tmp_path, PUBLIC, ".cursor"), dest_root, tmp_path) is None
    assert icon_theme_paints("Material Icon Theme", dest_root) is True
    assert icon_theme_paints("VSCode Icons", dest_root) is False
    assert install_local_vsix(_packed(tmp_path, ICONS, ".vscode"), dest_root, tmp_path) is None
    assert icon_theme_paints("VSCode Icons", dest_root) is True
    board = EditorSettings(tmp_path)
    board.extensions_dir = dest_root
    folders = Folders(Catalog((), None), tmp_path / "folders.json")
    phone = Phone(tmp_path / "phone-secret.json", "wsa_segredo")
    theme = board.document(folders, phone, None, Tunnel(lambda _port, _drop: None))["themes"]  # type: ignore[arg-type, return-value]
    assert isinstance(theme, dict)
    assert theme["fileIcon"] == "Material Icon Theme"
    assert theme["fileIconPaints"] is True


def _packed(root: Path, manifest: dict[str, object], folder: str) -> Path:
    dest = root / folder / "extensions"
    dest.mkdir(parents=True, exist_ok=True)
    path = dest / f"{manifest['name']}.vsix"
    path.write_bytes(_vsix(manifest, b"local"))
    return path


def test_gallery_route_stays_on_loopback_and_hides_the_key(tmp_path: Path) -> None:
    secret = "crsr_chave-da-plataforma"
    write_key(tmp_path / "accounts.json", secret, "Ana", "ana@example.com")
    client = FakeGallery()
    running = start(
        launch=lambda _args: None,
        which=lambda _name: None,
        profile_dir=tmp_path / "editor",
        **space_args(tmp_path),
        pick=lambda: None,
        key_path=tmp_path / "accounts.json",
        phone_path=tmp_path / "phone-secret.json",
        launch_window=False,
    )
    try:
        running.listener.gallery_client = client
        host, port = running.listener.host, running.listener.port
        assert host == "127.0.0.1"
        status, body = _exchange(
            host,
            port,
            b"GET /editor/extensoes HTTP/1.1\r\nHost: 127.0.0.1\r\nConnection: close\r\n\r\n",
        )
        assert status == 200
        payload = json.loads(body)
        assert payload["placeholder"] == PLACEHOLDER
        assert payload["gallery"] == GALLERY
        assert secret not in body
        notes = " ".join(note.text for note in running.listener.journal.entries())
        assert secret not in notes
        assert "/editor/extensoes" not in inspect.getsource(HomeListener.route)
        from conftest import phone_gateway

        home = phone_gateway(running).home
        assert home is not None
        token = home.phone.secret or ""
        phone_status, phone_body = _exchange(
            home.host,
            home.port,
            (
                "GET /editor/extensoes HTTP/1.1\r\n"
                f"Host: 127.0.0.1\r\nAuthorization: Bearer {token}\r\nConnection: close\r\n\r\n"
            ).encode("utf-8"),
        )
        assert phone_status == 404
        assert "installed" not in phone_body
        assert secret not in phone_body
    finally:
        stop(running)


def test_launch_points_extensions_at_this_copy(tmp_path: Path) -> None:
    calls: list[list[str]] = []

    def launch(args: list[str]) -> None:
        calls.append(args)

    opened, _process = open_window(
        launch=launch,
        which=lambda name: "/usr/bin/code-oss" if name == "code-oss" else None,
        profile_dir=tmp_path / "editor",
    )
    assert opened is True
    assert f"--extensions-dir={tmp_path / 'editor' / 'extensions'}" in calls[0]
    assert f"--user-data-dir={tmp_path / 'editor'}" in calls[0]
    assert "marketplace.visualstudio.com" not in " ".join(calls[0])
    assert (tmp_path / "editor" / "extensions").is_dir()
