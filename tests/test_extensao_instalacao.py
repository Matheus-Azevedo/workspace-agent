"""Cenários de `claude-extensao`, tasks 3.1, 3.2 e 3.3: instalar e atualizar a extensão do Claude.

Sem rede (galeria falsa; o `OpenVsxClient` real é recusado pela fixture autouse), sem SDK, `tmp_path` como raiz.
"""

from __future__ import annotations

import json
import threading
from pathlib import Path

import pytest

from workspace_agent.claude.extension_install import ExtensionInstaller, UpdateLoop, update_phrase, version_phrase
from workspace_agent.core.copy_store import EXTENSION_SETTINGS, ensure_editor_dir, put_extension_account
from workspace_agent.core.domain import Folder
from workspace_agent.tools.gallery import (
    ExtensionRefused,
    claude_platform,
    fetch_stable,
    latest_url,
)
from workspace_agent.core.spaces import create_space, space_dir

from test_extensoes import FakeGallery, _vsix

BASE = "https://open-vsx.org/api/Anthropic/claude-code/linux-x64"
EXT = "Anthropic.claude-code"


def _manifest(version: str) -> dict[str, object]:
    return {
        "name": "claude-code",
        "publisher": "Anthropic",
        "version": version,
        "engines": {"vscode": "^1.80.0"},
    }


def _card(version: str, *, pre: bool = False, target: str = "linux-x64", **more: object) -> dict[str, object]:
    return {
        "namespace": "Anthropic",
        "name": "claude-code",
        "version": version,
        "verified": True,
        "preRelease": pre,
        "targetPlatform": target,
        "files": {"download": f"{BASE}/{version}/file/{EXT}-{version}.vsix"},
        **more,
    }


def _publish(gallery: FakeGallery, version: str, *, latest: bool = True, **kwargs: object) -> None:
    card = _card(version, **kwargs)  # type: ignore[arg-type]
    gallery.pages[f"{BASE}/{version}"] = card
    gallery.files[str(card["files"]["download"])] = _vsix(_manifest(version), version.encode())  # type: ignore[index]
    if latest:
        gallery.pages[f"{BASE}/latest"] = card


@pytest.fixture(autouse=True)
def _x64(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("platform.machine", lambda: "x86_64")


class _Never:
    """O `Event` da conferência de 24 h já parado: a thread do runtime não confere sozinha nos testes."""

    def is_set(self) -> bool:
        return True

    def wait(self, _timeout: float | None = None) -> bool:
        return True

    def set(self) -> None:
        return None


def _folders_of(extensions: Path) -> list[str]:
    if not extensions.is_dir():
        return []
    return sorted(item.name for item in extensions.iterdir() if item.is_dir())


# 3.1

def test_extensao_plataforma_pela_maquina() -> None:
    assert claude_platform("x86_64") == "linux-x64"
    assert claude_platform("aarch64") == "linux-arm64"
    assert claude_platform("riscv64") is None
    assert latest_url("Anthropic", "claude-code", "linux-x64") == f"{BASE}/latest"


def test_extensao_instala_ao_criar(tmp_path: Path) -> None:
    from test_extensao_conta import _add, _folders, _lobby

    machine = tmp_path / "maquina"
    machine.mkdir()
    gallery = FakeGallery()
    _publish(gallery, "2.1.353")
    lobby = _lobby(machine, extension_client=gallery)
    account = _add(lobby, "Empresa")["added"]
    answer = lobby.apply(
        {
            "action": "createSpace",
            "name": "Acme",
            "account": account,
            "folders": [{"name": f.name, "path": f.path} for f in _folders(tmp_path, "a")],
        }
    )
    assert gallery.urls[0] == f"{BASE}/latest"
    created = answer["created"]
    extensions = space_dir(machine, created) / "editor" / "extensions"
    assert _folders_of(extensions) == [f"{EXT}-2.1.353"]
    assert {"text": version_phrase("2.1.353"), "kind": "ok", "field": ""} in answer["notices"]
    assert "http" not in json.dumps(answer["notices"])


def test_extensao_instala_pacote_de_outra_plataforma(tmp_path: Path) -> None:
    gallery = FakeGallery()
    _publish(gallery, "2.1.353", target="linux-arm64")
    notes: list[str] = []
    installer = ExtensionInstaller(tmp_path / "extensions", gallery, note=lambda text, _f: notes.append(text))
    assert installer.ensure() is not None
    assert _folders_of(tmp_path / "extensions") == []
    assert installer.state() == "missing"
    assert not any("http" in text for text in notes)


def test_extensao_instala_pre_lancamento_recusado(tmp_path: Path) -> None:
    gallery = FakeGallery()
    _publish(gallery, "2.2.0", pre=True, allVersions={"latest": f"{BASE}/latest", "2.2.0": f"{BASE}/2.2.0", "2.1.353": f"{BASE}/2.1.353"})
    _publish(gallery, "2.1.353", latest=False)
    installer = ExtensionInstaller(tmp_path / "extensions", gallery)
    assert installer.ensure() is None
    assert _folders_of(tmp_path / "extensions") == [f"{EXT}-2.1.353"]
    # Sem estável nenhuma, recusa e não extrai.
    only_pre = FakeGallery()
    _publish(only_pre, "2.2.0", pre=True, allVersions={"latest": f"{BASE}/latest", "2.2.0": f"{BASE}/2.2.0"})
    other = ExtensionInstaller(tmp_path / "outra", only_pre)
    assert other.ensure() is not None
    assert _folders_of(tmp_path / "outra") == []


def test_extensao_confere_ficha_da_galeria(tmp_path: Path) -> None:
    gallery = FakeGallery()
    _publish(gallery, "2.1.353")
    found = fetch_stable("Anthropic", "claude-code", "linux-x64", gallery)
    assert not isinstance(found, str) and found.version == "2.1.353"
    unverified = FakeGallery()
    unverified.pages[f"{BASE}/latest"] = {**_card("2.1.353"), "verified": False}
    assert isinstance(fetch_stable("Anthropic", "claude-code", "linux-x64", unverified), str)
    foreign = FakeGallery()
    foreign.pages[f"{BASE}/latest"] = {**_card("2.1.353"), "files": {"download": "https://exemplo.com/x.vsix"}}
    assert isinstance(fetch_stable("Anthropic", "claude-code", "linux-x64", foreign), str)
    renamed = FakeGallery()
    renamed.pages[f"{BASE}/latest"] = {**_card("2.1.353"), "name": "outra"}
    assert isinstance(fetch_stable("Anthropic", "claude-code", "linux-x64", renamed), str)


# 3.2

def test_extensao_instala_sem_rede(tmp_path: Path) -> None:
    from test_extensao_conta import _add, _folders, _lobby

    class Offline(FakeGallery):
        def get_json(self, url: str) -> dict[str, object]:
            raise ExtensionRefused("A busca não veio.")

    machine = tmp_path / "maquina"
    machine.mkdir()
    lobby = _lobby(machine, extension_client=Offline())
    account = _add(lobby, "Empresa")["added"]
    answer = lobby.apply(
        {
            "action": "createSpace",
            "name": "Acme",
            "account": account,
            "folders": [{"name": f.name, "path": f.path} for f in _folders(tmp_path, "a")],
        }
    )
    assert answer["created"]
    failed = [item for item in answer["notices"] if item["kind"] == "falha"]
    assert failed and "A extensão do Claude não foi instalada." in failed[0]["text"]
    assert "http" not in failed[0]["text"]
    assert _folders_of(space_dir(machine, answer["created"]) / "editor" / "extensions") == []


def _extension_space(tmp_path: Path):
    machine = tmp_path / "maquina"
    machine.mkdir(exist_ok=True)
    put_extension_account(machine / "accounts.json", "empresa", "Empresa", "contas-claude/empresa")
    disk = tmp_path / "disco" / "repo"
    disk.mkdir(parents=True, exist_ok=True)
    space, error = create_space(machine, "Acme", "empresa", (Folder("repo", str(disk)),), provider="claude-extension")
    assert error is None and space is not None
    return machine, space


def _open(machine: Path, space, gallery: FakeGallery, launches=None):
    from test_espacos import _Launches, _open_space

    return _open_space(
        machine, space, None, launches if launches is not None else _Launches(), extension_client=gallery, extension_stop=_Never()
    )


def _local_get(app, path: str) -> tuple[int, dict[str, object]]:
    import urllib.request

    listener = app.running.listener
    request = urllib.request.Request(
        f"http://127.0.0.1:{listener.port}{path}", headers={"Authorization": f"Bearer {listener.credential}"}
    )
    with urllib.request.urlopen(request, timeout=5) as response:
        return response.status, json.loads(response.read().decode("utf-8"))


def _local_post(app, path: str, payload: dict[str, object]) -> dict[str, object]:
    import urllib.request

    listener = app.running.listener
    request = urllib.request.Request(
        f"http://127.0.0.1:{listener.port}{path}",
        data=json.dumps(payload).encode(),
        method="POST",
        headers={"Authorization": f"Bearer {listener.credential}"},
    )
    with urllib.request.urlopen(request, timeout=5) as response:
        return json.loads(response.read().decode("utf-8"))


def test_extensao_instala_ao_subir_quando_falta(tmp_path: Path) -> None:
    from workspace_agent.application import close_application

    machine, space = _extension_space(tmp_path)
    gallery = FakeGallery()
    _publish(gallery, "2.1.353")
    app = _open(machine, space, gallery)
    try:
        extensions = space_dir(machine, space.id) / "editor" / "extensions"
        assert _folders_of(extensions) == [f"{EXT}-2.1.353"]
        texts = [note.text for note in app.running.listener.journal.entries()]
        assert version_phrase("2.1.353") in texts
        assert _local_get(app, "/extensao")[1] == {"state": "installed", "version": "2.1.353", "pendingReload": False, "pendingVersion": ""}
    finally:
        close_application(app)


def test_extensao_sem_rede_ao_subir_e_tentar_de_novo(tmp_path: Path) -> None:
    from workspace_agent.application import close_application

    class Offline(FakeGallery):
        down = True

        def get_json(self, url: str) -> dict[str, object]:
            if self.down:
                raise ExtensionRefused("A busca não veio.")
            return super().get_json(url)

    machine, space = _extension_space(tmp_path)
    gallery = Offline()
    _publish(gallery, "2.1.353")
    app = _open(machine, space, gallery)
    try:
        assert _local_get(app, "/extensao")[1] == {"state": "missing", "version": "", "pendingReload": False, "pendingVersion": ""}
        entries = app.running.listener.journal.entries()
        assert any(note.error and "A busca não veio." in note.text for note in entries)
        assert not any("http" in note.text for note in entries)
        gallery.down = False
        assert _local_post(app, "/extensao", {"action": "retry"}) == {"state": "installed", "version": "2.1.353", "pendingReload": False, "pendingVersion": ""}
    finally:
        close_application(app)


def test_extensao_settings_do_espaco(tmp_path: Path) -> None:
    editor = tmp_path / "editor"
    settings = editor / "User" / "settings.json"
    settings.parent.mkdir(parents=True)
    settings.write_text(json.dumps({"editor.fontSize": 15, "extensions.autoUpdate": True}), encoding="utf-8")
    ensure_editor_dir(editor, space_name="Acme", extension=True)
    saved = json.loads(settings.read_text(encoding="utf-8"))
    assert {key: saved[key] for key in EXTENSION_SETTINGS} == {
        "claudeCode.preferredLocation": "panel",
        "claudeCode.lockEditorGroups": True,
        "claudeCode.openSessionsInActiveGroup": False,
        "workbench.editor.dragToOpenWindow": False,
        "workspaceAgent.rightHalf": "claudeEditor",
    }
    assert saved["editor.fontSize"] == 15 and saved["extensions.autoUpdate"] is True
    assert "claudeCode.environmentVariables" not in saved
    plain = tmp_path / "outro"
    ensure_editor_dir(plain, space_name="Cursor")
    assert "workspaceAgent.rightHalf" not in json.loads((plain / "User" / "settings.json").read_text(encoding="utf-8"))


def test_extensao_janela_leva_as_chaves_so_no_espaco_com_extensao(tmp_path: Path) -> None:
    from test_espacos import _Launches
    from workspace_agent.application import close_application

    machine, space = _extension_space(tmp_path)
    gallery = FakeGallery()
    _publish(gallery, "2.1.353")
    app = _open(machine, space, gallery, _Launches())
    try:
        saved = json.loads((space_dir(machine, space.id) / "editor" / "User" / "settings.json").read_text(encoding="utf-8"))
        assert saved["workspaceAgent.rightHalf"] == "claudeEditor"
    finally:
        close_application(app)


# 3.3

def _installed(tmp_path: Path, gallery: FakeGallery, notes: list[str] | None = None) -> ExtensionInstaller:
    installer = ExtensionInstaller(
        tmp_path / "extensions", gallery, note=(lambda text, _f: notes.append(text)) if notes is not None else None
    )
    assert installer.ensure() is None
    return installer


def test_extensao_atualiza_versao_nova(tmp_path: Path) -> None:
    gallery = FakeGallery()
    _publish(gallery, "2.1.0")
    notes: list[str] = []
    installer = _installed(tmp_path, gallery, notes)
    extensions = tmp_path / "extensions"
    _publish(gallery, "2.1.1")
    assert installer.check_update() is None
    # A nova entra ao lado; a anterior fica até a próxima subida.
    assert _folders_of(extensions) == [f"{EXT}-2.1.0", f"{EXT}-2.1.1"]
    assert notes[-1] == update_phrase("2.1.1")
    assert "próxima abertura da janela" in notes[-1] and "http" not in notes[-1] and "/" not in notes[-1]
    assert installer.installed_version() == "2.1.1"
    assert not any(item.name.startswith(".") for item in extensions.iterdir())


def test_extensao_atualizacao_nao_apaga_a_antiga_com_janela_aberta(tmp_path: Path) -> None:
    from workspace_agent.application import close_application

    machine, space = _extension_space(tmp_path)
    gallery = FakeGallery()
    _publish(gallery, "2.1.0")
    app = _open(machine, space, gallery)
    try:
        installer = app.running.extension_installer
        assert installer is not None
        _publish(gallery, "2.1.1")
        assert installer.check_update() is None
        extensions = space_dir(machine, space.id) / "editor" / "extensions"
        assert (extensions / f"{EXT}-2.1.0" / "package.json").is_file()
        assert (extensions / f"{EXT}-2.1.1" / "package.json").is_file()
    finally:
        close_application(app)


def test_extensao_atualizacao_limpa_antigas_na_proxima_subida(tmp_path: Path) -> None:
    gallery = FakeGallery()
    _publish(gallery, "2.1.0")
    installer = _installed(tmp_path, gallery)
    _publish(gallery, "2.1.1")
    installer.check_update()
    extensions = tmp_path / "extensions"
    (extensions / "outra.extensao-1.0.0").mkdir()
    # Outra subida do runtime: um instalador novo sobre a mesma pasta.
    again = ExtensionInstaller(extensions, gallery)
    assert again.ensure() is None
    assert _folders_of(extensions) == [f"{EXT}-2.1.1", "outra.extensao-1.0.0"]
    assert again.pending_version == ""


def test_extensao_atualizacao_sinaliza_recarga_pendente(tmp_path: Path) -> None:
    from workspace_agent.application import close_application

    machine, space = _extension_space(tmp_path)
    gallery = FakeGallery()
    _publish(gallery, "2.1.0")
    app = _open(machine, space, gallery)
    try:
        assert _local_get(app, "/extensao")[1]["pendingReload"] is False
        _publish(gallery, "2.1.1")
        installer = app.running.extension_installer
        assert installer is not None and installer.check_update() is None
        answer = _local_get(app, "/extensao")[1]
        assert answer["pendingReload"] is True and answer["pendingVersion"] == "2.1.1"
        assert "http" not in json.dumps(answer)
    finally:
        close_application(app)


def test_extensao_atualiza_sem_versao_nova_nao_baixa(tmp_path: Path) -> None:
    gallery = FakeGallery()
    _publish(gallery, "2.1.0")
    installer = _installed(tmp_path, gallery)
    gallery.urls.clear()
    assert installer.check_update() is None
    assert gallery.urls == [f"{BASE}/latest"]
    assert _folders_of(tmp_path / "extensions") == [f"{EXT}-2.1.0"]


def test_extensao_atualiza_falha_de_rede(tmp_path: Path) -> None:
    from test_espacos import _Launches
    from workspace_agent.application import close_application

    machine, space = _extension_space(tmp_path)
    gallery = FakeGallery()
    _publish(gallery, "2.1.0")
    launches = _Launches()
    app = _open(machine, space, gallery, launches)
    try:
        extensions = space_dir(machine, space.id) / "editor" / "extensions"

        def down(url: str) -> dict[str, object]:
            raise ExtensionRefused("A busca não veio.")

        gallery.get_json = down  # type: ignore[method-assign]
        installer = app.running.extension_installer
        assert installer is not None
        assert installer.check_update() == "A busca não veio."
        assert _folders_of(extensions) == [f"{EXT}-2.1.0"]
        assert launches.calls
    finally:
        close_application(app)


def test_extensao_atualiza_pacote_quebrado_mantem_a_instalada(tmp_path: Path) -> None:
    gallery = FakeGallery()
    _publish(gallery, "2.1.0")
    installer = _installed(tmp_path, gallery)
    _publish(gallery, "2.1.1")
    gallery.files[f"{BASE}/2.1.1/file/{EXT}-2.1.1.vsix"] = b"nao e zip"
    assert installer.check_update() is not None
    assert _folders_of(tmp_path / "extensions") == [f"{EXT}-2.1.0"]


def test_extensao_atualiza_com_a_janela_aberta(tmp_path: Path) -> None:
    from test_espacos import _Launches
    from workspace_agent.application import close_application

    machine, space = _extension_space(tmp_path)
    gallery = FakeGallery()
    _publish(gallery, "2.1.0")
    launches = _Launches()
    app = _open(machine, space, gallery, launches)
    try:
        assert len(launches.calls) == 1
        _publish(gallery, "2.1.1")
        installer = app.running.extension_installer
        assert installer is not None and installer.check_update() is None
        assert len(launches.calls) == 1
        assert _folders_of(space_dir(machine, space.id) / "editor" / "extensions") == [f"{EXT}-2.1.0", f"{EXT}-2.1.1"]
    finally:
        close_application(app)


def test_extensao_atualiza_a_cada_24_horas() -> None:
    class Clock:
        def __init__(self) -> None:
            self.waits: list[float | None] = []
            self.stopped = threading.Event()
            self.ticks = threading.Semaphore(0)
            self.go = threading.Semaphore(0)

        def is_set(self) -> bool:
            return self.stopped.is_set()

        def wait(self, timeout: float | None = None) -> bool:
            self.waits.append(timeout)
            self.ticks.release()
            self.go.acquire()
            return self.stopped.is_set()

        def set(self) -> None:
            self.stopped.set()
            self.go.release()

    clock = Clock()
    calls: list[int] = []
    loop = UpdateLoop(lambda: calls.append(1), stop_event=clock)  # type: ignore[arg-type]
    loop.start()
    assert clock.ticks.acquire(timeout=5)
    assert calls == [1]
    clock.go.release()
    assert clock.ticks.acquire(timeout=5)
    assert calls == [1, 1]
    assert clock.waits == [24 * 60 * 60.0, 24 * 60 * 60.0]
    loop.stop()
    assert loop._thread is not None and not loop._thread.is_alive()


def test_extensao_atualizacao_nao_mexe_em_auto_update(tmp_path: Path) -> None:
    editor = tmp_path / "editor"
    ensure_editor_dir(editor, extension=True)
    saved = json.loads((editor / "User" / "settings.json").read_text(encoding="utf-8"))
    assert "extensions.autoUpdate" not in saved


# Bit de execução do pacote

def _zip_with_modes(version: str, files: dict[str, int]) -> bytes:
    from io import BytesIO
    from zipfile import ZipFile, ZipInfo

    buffer = BytesIO()
    with ZipFile(buffer, "w") as archive:
        archive.writestr("extension/package.json", json.dumps(_manifest(version)))
        for name, mode in files.items():
            info = ZipInfo(f"extension/{name}")
            info.external_attr = mode << 16
            archive.writestr(info, b"conteudo")
    return buffer.getvalue()


def test_extensao_instalacao_preserva_bit_de_execucao(tmp_path: Path) -> None:
    from workspace_agent.tools.gallery import extract_vsix

    blob = _zip_with_modes("2.1.0", {"resources/native-binary/claude": 0o100755, "resources/native-binary/outro": 0o104700})
    extract_vsix(blob, tmp_path / "extensions")
    folder = tmp_path / "extensions" / f"{EXT}-2.1.0" / "resources" / "native-binary"
    assert (folder / "claude").stat().st_mode & 0o777 == 0o755
    # Sem setuid; o `x` do dono leva a 0o755.
    assert (folder / "outro").stat().st_mode & 0o7777 == 0o755


def test_extensao_instalacao_arquivo_comum_sem_execucao(tmp_path: Path) -> None:
    from workspace_agent.tools.gallery import extract_vsix

    blob = _zip_with_modes("2.1.0", {"dist/extension.js": 0o100644, "LEIAME": 0o100664})
    extract_vsix(blob, tmp_path / "extensions")
    root = tmp_path / "extensions" / f"{EXT}-2.1.0"
    assert (root / "dist" / "extension.js").stat().st_mode & 0o777 == 0o644
    assert (root / "LEIAME").stat().st_mode & 0o777 == 0o664
    from workspace_agent.tools.gallery import _file_mode

    assert _file_mode(0) == 0o644 and _file_mode(0o106755) == 0o755


def test_extensao_instalacao_repara_binario_sem_execucao(tmp_path: Path) -> None:
    folder = tmp_path / "extensions" / f"{EXT}-2.1.0"
    binary = folder / "resources" / "native-binary" / "claude"
    binary.parent.mkdir(parents=True)
    (folder / "package.json").write_text(json.dumps(_manifest("2.1.0")), encoding="utf-8")
    binary.write_bytes(b"x")
    binary.chmod(0o644)
    gallery = FakeGallery()
    notes: list[str] = []
    installer = ExtensionInstaller(tmp_path / "extensions", gallery, note=lambda text, _f: notes.append(text))
    assert installer.ensure() is None
    assert binary.stat().st_mode & 0o111
    assert gallery.urls == []
    assert any("reparada" in text for text in notes)
    assert not any("/" in text for text in notes)


def test_extensao_instalacao_nao_mexe_fora_da_pasta(tmp_path: Path) -> None:
    outside = tmp_path / "fora.txt"
    outside.write_text("x", encoding="utf-8")
    outside.chmod(0o644)
    folder = tmp_path / "extensions" / f"{EXT}-2.1.0"
    binaries = folder / "resources" / "native-binary"
    binaries.mkdir(parents=True)
    (folder / "package.json").write_text(json.dumps(_manifest("2.1.0")), encoding="utf-8")
    (binaries / "claude").write_bytes(b"x")
    (binaries / "claude").chmod(0o644)
    (binaries / "atalho").symlink_to(outside)
    installer = ExtensionInstaller(tmp_path / "extensions", FakeGallery())
    assert installer.ensure() is None
    assert outside.stat().st_mode & 0o777 == 0o644


# Revisão: pastas que o instalador não criou

def _put_folder(extensions: Path, name: str, manifest: dict[str, object], *, marker: str = "vivo.txt") -> Path:
    folder = extensions / name
    folder.mkdir(parents=True)
    (folder / "package.json").write_text(json.dumps(manifest), encoding="utf-8")
    (folder / marker).write_text("em uso", encoding="utf-8")
    return folder


def test_extensao_sobra_de_instalacao_interrompida_nao_conta(tmp_path: Path) -> None:
    extensions = tmp_path / "extensions"
    _put_folder(extensions, f".{EXT}-2.1.0.part", _manifest("2.1.0"))
    gallery = FakeGallery()
    _publish(gallery, "2.1.0")
    installer = ExtensionInstaller(extensions, gallery)
    assert installer.ensure() is None
    assert _folders_of(extensions) == [f"{EXT}-2.1.0"]


def test_extensao_pacote_errado_nao_apaga_pasta_preexistente(tmp_path: Path) -> None:
    from workspace_agent.tools.gallery import WRONG_PACKAGE, StableVersion, download_stable

    extensions = tmp_path / "extensions"
    url = f"{BASE}/2.1.1/file/{EXT}-2.1.1.vsix"
    # O pacote diz 2.1.2 e a ficha 2.1.1; a pasta desse nome já existe (viva) e não é nossa.
    live = _put_folder(extensions, f"{EXT}-2.1.2", _manifest("2.1.2"))
    gallery = FakeGallery()
    gallery.files[url] = _vsix(_manifest("2.1.2"), b"x")
    assert download_stable(extensions, "claude-code", StableVersion("2.1.1", url), gallery) == WRONG_PACKAGE
    assert (live / "vivo.txt").read_text(encoding="utf-8") == "em uso"
    # De outra extensão (nome diferente do pedido): a pasta dela também fica.
    other = _put_folder(extensions, "Anthropic.outra-2.1.1", {**_manifest("2.1.1"), "name": "outra"})
    gallery.files[url] = _vsix({**_manifest("2.1.1"), "name": "outra"}, b"x")
    assert download_stable(extensions, "claude-code", StableVersion("2.1.1", url), gallery) == WRONG_PACKAGE
    assert (other / "vivo.txt").is_file()


def test_extensao_pacote_errado_apaga_so_o_que_criou(tmp_path: Path) -> None:
    from workspace_agent.tools.gallery import WRONG_PACKAGE, StableVersion, download_stable

    extensions = tmp_path / "extensions"
    url = f"{BASE}/2.1.1/file/{EXT}-2.1.1.vsix"
    gallery = FakeGallery()
    gallery.files[url] = _vsix(_manifest("2.1.2"), b"x")
    assert download_stable(extensions, "claude-code", StableVersion("2.1.1", url), gallery) == WRONG_PACKAGE
    assert _folders_of(extensions) == []


def test_extensao_pasta_com_outra_caixa_e_sufixo_de_plataforma(tmp_path: Path) -> None:
    extensions = tmp_path / "extensions"
    old = _put_folder(extensions, "anthropic.claude-code-2.0.0-linux-x64", _manifest("2.0.0"))
    new = _put_folder(extensions, "anthropic.claude-code-2.1.0-linux-x64", _manifest("2.1.0"))
    binary = new / "resources" / "native-binary" / "claude"
    binary.parent.mkdir(parents=True)
    binary.write_bytes(b"x")
    binary.chmod(0o644)
    gallery = FakeGallery()
    installer = ExtensionInstaller(extensions, gallery)
    assert installer.ensure() is None
    # A mais nova é achada pelo `package.json`, não pelo nome montado: a antiga sai e o binário volta a ter `x`.
    assert not old.exists() and new.is_dir()
    assert binary.stat().st_mode & 0o111
    assert gallery.urls == []


def test_extensao_atualizacao_com_janela_aberta_nao_repara_nem_apaga(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    extensions = tmp_path / "extensions"
    live = _put_folder(extensions, f"{EXT}-2.1.0", _manifest("2.1.0"))
    binary = live / "resources" / "native-binary" / "claude"
    binary.parent.mkdir(parents=True)
    binary.write_bytes(b"x")
    binary.chmod(0o644)
    # Mesmo que o chmod não resolva, a pasta em uso não pode ser apagada com a janela aberta.
    monkeypatch.setattr("workspace_agent.claude.extension_install.restore_executables", lambda _folder: False)
    gallery = FakeGallery()
    _publish(gallery, "2.1.0")
    notes: list[str] = []
    installer = ExtensionInstaller(extensions, gallery, note=lambda text, _failed: notes.append(text))
    assert installer.check_update() is None
    assert (live / "vivo.txt").is_file() and binary.is_file()
    assert any("próxima abertura do espaço" in text for text in notes)
    assert gallery.urls == [f"{BASE}/latest"]


def test_extensao_inicio_recusa_instalar_com_o_espaco_aberto(tmp_path: Path) -> None:
    from test_extensao_conta import _add, _folders, _lobby
    from workspace_agent.machine.lobby import EXTENSION_SPACE_OPEN
    from workspace_agent.core.spaces import LOCK_FILE, SpaceLock

    machine = tmp_path / "maquina"
    machine.mkdir()
    gallery = FakeGallery()
    _publish(gallery, "2.1.0")
    lobby = _lobby(machine, extension_client=gallery)
    account = _add(lobby, "Empresa")["added"]
    created = lobby.apply(
        {
            "action": "createSpace",
            "name": "Acme",
            "account": account,
            "folders": [{"name": f.name, "path": f.path} for f in _folders(tmp_path, "a")],
        }
    )["created"]
    extensions = space_dir(machine, created) / "editor" / "extensions"
    _publish(gallery, "2.1.1")
    seen = len(gallery.urls)
    runtime = SpaceLock(space_dir(machine, created) / LOCK_FILE)
    assert runtime.acquire()
    try:
        answer = lobby.apply({"action": "installExtension", "id": created})
    finally:
        runtime.release()
    assert answer["notice"]["kind"] == "falha" and answer["notice"]["text"] == EXTENSION_SPACE_OPEN
    assert len(gallery.urls) == seen
    assert _folders_of(extensions) == [f"{EXT}-2.1.0"]
    # Fechado o espaço, o Início volta a cuidar da pasta.
    assert lobby.apply({"action": "installExtension", "id": created})["notice"]["text"] == version_phrase("2.1.0")
