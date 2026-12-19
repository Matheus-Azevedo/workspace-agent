from conftest import space_args
import json
import os
import socket
from pathlib import Path

import pytest

from workspace_agent.__main__ import start, stop
from workspace_agent.domain import Catalog, Folder
from workspace_agent.folders import Folders
from conftest import with_credential


def _recorder():
    calls: list[list[str]] = []

    def launch(args: list[str]) -> None:
        calls.append(list(args))

    return calls, launch


def _no_browser(_name: str) -> None:
    return None


def _request(host: str, port: int, raw: bytes) -> str:
    with socket.create_connection((host, port), timeout=2) as conn:
        conn.sendall(with_credential(raw))
        data = b""
        while True:
            chunk = conn.recv(4096)
            if not chunk:
                break
            data += chunk
    _head, _, body = data.partition(b"\r\n\r\n")
    return body.decode("utf-8")


def _get(host: str, port: int, path: str = "/") -> str:
    raw = f"GET {path} HTTP/1.1\r\nHost: 127.0.0.1\r\nConnection: close\r\n\r\n".encode()
    return _request(host, port, raw)


def _post(host: str, port: int, action: dict[str, str]) -> str:
    """Uma ação da aba Pastas, como a janela manda."""
    payload = json.dumps(action).encode()
    raw = (
        "POST /editor/configuracoes HTTP/1.1\r\n"
        "Host: 127.0.0.1\r\n"
        "Content-Type: application/json\r\n"
        f"Content-Length: {len(payload)}\r\n"
        "Connection: close\r\n\r\n"
    ).encode() + payload
    return _request(host, port, raw)


def _up(tmp_path: Path, pick=None):
    _calls, launch = _recorder()
    return start(
        launch=launch,
        which=_no_browser,
        profile_dir=tmp_path / "profile",
        **space_args(tmp_path),
        pick=pick if pick is not None else (lambda: None),
        key_path=tmp_path / "platform-key.json",
        phone_path=tmp_path / "phone-secret.json",
    )


def test_domain_rejects_duplicate_without_socket(monkeypatch: pytest.MonkeyPatch) -> None:
    def refuse_socket(*_args: object, **_kwargs: object) -> None:
        raise AssertionError("o domínio abriu um socket")

    def refuse_disk(*_args: object, **_kwargs: object) -> None:
        raise AssertionError("o domínio consultou o disco")

    monkeypatch.setattr(socket, "socket", refuse_socket)
    monkeypatch.setattr(Path, "exists", refuse_disk)
    monkeypatch.setattr(Path, "is_dir", refuse_disk)
    monkeypatch.setattr(Path, "stat", refuse_disk)
    monkeypatch.setattr(os, "stat", refuse_disk)
    catalog = Catalog((Folder("Neoron Direct", "/tmp/neoron-direct"),))

    assert catalog.add("Neoron Direct", "/tmp/outro") == "duplicate_name"
    assert catalog.list() == (Folder("Neoron Direct", "/tmp/neoron-direct"),)


def test_register_existing_directory(tmp_path: Path) -> None:
    directory = tmp_path / "neoron-core"
    directory.mkdir()
    stored = tmp_path / "folders.json"
    folders = Folders(Catalog(), stored)

    assert folders.register("Neoron Core", str(directory)) is None

    assert folders.list() == (Folder("Neoron Core", str(directory)),)
    saved = json.loads(stored.read_text(encoding="utf-8"))
    assert saved["folders"] == [{"name": "Neoron Core", "path": str(directory)}]


def test_register_duplicate_name_keeps_list(tmp_path: Path) -> None:
    directory = tmp_path / "neoron-core"
    directory.mkdir()
    stored = tmp_path / "folders.json"
    folders = Folders(Catalog(), stored)
    folders.register("Neoron Core", str(directory))

    assert folders.register("Neoron Core", str(directory)) == "duplicate_name"

    saved = json.loads(stored.read_text(encoding="utf-8"))
    assert saved["folders"] == [{"name": "Neoron Core", "path": str(directory)}]


def test_register_empty_name_keeps_list(tmp_path: Path) -> None:
    directory = tmp_path / "neoron-core"
    directory.mkdir()
    stored = tmp_path / "folders.json"

    assert Folders(Catalog(), stored).register("  ", str(directory)) == "empty_name"

    assert not stored.exists()


def test_register_relative_path_keeps_list(tmp_path: Path) -> None:
    stored = tmp_path / "folders.json"
    folders = Folders(Catalog(), stored)

    assert folders.register("Nome", "relativo/pasta") == "relative_path"

    assert folders.list() == ()
    assert not stored.exists()


def test_register_missing_path_keeps_list(tmp_path: Path) -> None:
    missing = tmp_path / "ausente"
    archive = tmp_path / "arquivo"
    archive.write_text("x", encoding="utf-8")
    stored = tmp_path / "folders.json"
    folders = Folders(Catalog(), stored)

    assert folders.register("Nome", str(missing)) == "missing_path"
    assert folders.register("Arquivo", str(archive)) == "missing_path"

    assert not stored.exists()


def test_remove_keeps_directory(tmp_path: Path) -> None:
    directory = tmp_path / "neoron-core"
    directory.mkdir()
    stored = tmp_path / "folders.json"
    folders = Folders(Catalog(), stored)
    folders.register("Neoron Core", str(directory))

    assert folders.remove("Neoron Core") is None

    assert folders.list() == ()
    assert directory.is_dir()


def test_root_uses_design_screen(tmp_path: Path) -> None:
    running = _up(tmp_path)
    try:
        page = _get(running.listener.host, running.listener.port)
        settings = _get(running.listener.host, running.listener.port, "/editor/configuracoes")
    finally:
        stop(running)

    assert "A janela é o editor" in page
    assert 'class="topbar"' not in page
    assert ">Configurações</a>" not in page
    from workspace_agent.editor_settings import SPACE_TABS

    assert json.loads(settings)["tabs"] == list(SPACE_TABS)


# `espacos`: os diretórios são do espaço e se editam no Início (2.10).


def _spaced(tmp_path: Path, *names: str):
    from test_espacos import _create, _dirs, _lobby, _machine

    machine = _machine(tmp_path)
    lobby = _lobby(machine)
    folders = _dirs(machine, *names)
    created = _create(lobby, "workspace-neoron", "ana", folders)
    return machine, lobby, folders, str(created["created"])


def _paths(machine: Path, space_id: str) -> list[tuple[str, str]]:
    from workspace_agent.spaces import read_space

    stored = read_space(machine, space_id)
    assert stored is not None
    return [(item.name, item.path) for item in stored.folders]


def _wire(folders) -> list[dict[str, str]]:
    return [{"name": item.name, "path": item.path} for item in folders]


def test_pastas_cadastro_aceite(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from test_espacos import _Launchers, _dirs

    _Launchers(tmp_path, monkeypatch)
    machine, lobby, folders, space_id = _spaced(tmp_path, "neoron-direct")
    extra = _dirs(machine, "neoron-api")[0]
    document = lobby.apply({"action": "updateFolders", "id": space_id, "folders": _wire(folders) + _wire((extra,))})
    assert document["notice"]["kind"] == "ok"  # type: ignore[index]
    assert _paths(machine, space_id) == [(item.name, item.path) for item in (*folders, extra)]
    shown = [item["name"] for item in document["spaces"][0]["folders"]]  # type: ignore[index]
    assert shown == ["neoron-direct", "neoron-api"]


def test_pastas_nome_ja_usado(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from test_espacos import _Launchers, _dirs

    _Launchers(tmp_path, monkeypatch)
    machine, lobby, folders, space_id = _spaced(tmp_path, "neoron-direct")
    before = _paths(machine, space_id)
    other = _dirs(machine, "outro")[0]
    wanted = _wire(folders) + [{"name": folders[0].name, "path": other.path}]
    document = lobby.apply({"action": "updateFolders", "id": space_id, "folders": wanted})
    assert document["refused"] == "duplicate_name"
    assert document["notice"]["kind"] == "falha"  # type: ignore[index]
    assert _paths(machine, space_id) == before
    missing = lobby.apply(
        {"action": "updateFolders", "id": space_id, "folders": _wire(folders) + [{"name": "x", "path": str(tmp_path / "nao-existe")}]}
    )
    assert missing["refused"] == "missing_path"
    assert _paths(machine, space_id) == before


def test_pastas_seletor_devolve_um_diretorio(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from test_espacos import _Launchers, _dirs, _lobby, _machine

    _Launchers(tmp_path, monkeypatch)
    machine = _machine(tmp_path)
    chosen = _dirs(machine, "neoron-api")[0]
    lobby = _lobby(machine, pick=lambda: chosen.path + "\n")
    document = lobby.apply({"action": "pickFolder"})
    assert document["picked"] == {"path": chosen.path, "name": "neoron-api"}
    assert document["spaces"] == []


def test_pastas_seletor_cancelado_ou_ausente(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from test_espacos import _Launchers, _lobby

    _Launchers(tmp_path, monkeypatch)
    machine, lobby, _folders, space_id = _spaced(tmp_path, "neoron-direct")
    before = _paths(machine, space_id)
    for picked in (None, "", "   "):
        silent = _lobby(machine, pick=lambda picked=picked: picked)
        document = silent.apply({"action": "pickFolder"})
        assert "picked" not in document
    assert _paths(machine, space_id) == before
    from workspace_agent.folders import default_pick

    assert default_pick(which=lambda _name: None) is None


def test_pastas_retirada_confirmada(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from test_espacos import _Launchers

    _Launchers(tmp_path, monkeypatch)
    machine, lobby, folders, space_id = _spaced(tmp_path, "neoron-direct", "neoron-api")
    document = lobby.apply({"action": "updateFolders", "id": space_id, "folders": _wire(folders[1:])})
    assert document["notice"]["kind"] == "ok"  # type: ignore[index]
    assert _paths(machine, space_id) == [(folders[1].name, folders[1].path)]
    assert Path(folders[0].path).is_dir()
    from workspace_agent.spaces import read_space, workspace_file

    stored = read_space(machine, space_id)
    assert stored is not None and stored.main.path == folders[1].path
    workspace = json.loads(workspace_file(machine, stored).read_text(encoding="utf-8"))
    assert [item["path"] for item in workspace["folders"]] == [folders[1].path]


def test_pastas_ultimo_diretorio(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from test_espacos import _Launchers

    _Launchers(tmp_path, monkeypatch)
    machine, lobby, _folders, space_id = _spaced(tmp_path, "neoron-direct")
    before = _paths(machine, space_id)
    document = lobby.apply({"action": "updateFolders", "id": space_id, "folders": []})
    assert document["refused"] == "no_folder"
    assert document["notice"]["text"] == "Escolha pelo menos um diretório."  # type: ignore[index]
    assert _paths(machine, space_id) == before


def test_pastas_novo_arranque(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from test_espacos import _Launchers, _close, _dirs, _done_port, _open_space
    from workspace_agent.spaces import read_space

    _Launchers(tmp_path, monkeypatch)
    machine, lobby, folders, space_id = _spaced(tmp_path, "neoron-direct")
    extra = _dirs(machine, "neoron-api")[0]
    lobby.apply({"action": "updateFolders", "id": space_id, "folders": _wire((extra, *folders))})
    space = read_space(machine, space_id)
    assert space is not None
    app = _open_space(machine, space, _done_port())
    try:
        assert [item.path for item in app.running.scope.roots] == [extra.path, folders[0].path]
        assert app.running.scope.main.path == extra.path  # type: ignore[union-attr]
    finally:
        _close(app)


def test_pastas_configuracoes_sem_pastas(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from test_espacos import _Launchers, _close, _done_port, _local, _machine, _open_space
    from workspace_agent.spaces import read_space

    _Launchers(tmp_path, monkeypatch)
    machine, _lobby_, _folders, space_id = _spaced(tmp_path, "neoron-direct", "neoron-api")
    space = read_space(machine, space_id)
    assert space is not None
    app = _open_space(machine, space, _done_port())
    try:
        status, body = _local(app, "GET", "/editor/configuracoes")
        assert status == 200
        document = json.loads(body)
        assert "Pastas" not in document["tabs"] and "App" not in document["tabs"]
        assert "folders" not in document and "folderActions" not in document
        listener = app.running.listener
        for action in ("pickFolder", "selectFolder", "removeFolder"):
            before = (machine / "espacos" / space_id / "espaco.json").read_text(encoding="utf-8")
            listener.apply_settings({"action": action, "name": "neoron-direct"})
            assert (machine / "espacos" / space_id / "espaco.json").read_text(encoding="utf-8") == before
        # A janela não troca de pasta: o `.code-workspace` é o que ela abre, com os dois diretórios.
        source = (Path(__file__).resolve().parents[1] / "editor-extension" / "extension.js").read_text(encoding="utf-8")
        assert "vscode.openFolder" not in source
    finally:
        _close(app)


def test_pastas_diretorio_acrescentado_com_o_espaco_aberto(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from test_espacos import _Launchers, _SlowPort, _close, _dirs, _done_port, _lobby, _open_space, _phone
    from workspace_agent.lobby import ask_runtime_to_reload
    from workspace_agent.spaces import read_space, workspace_file

    _Launchers(tmp_path, monkeypatch)
    machine, _lobby_, folders, space_id = _spaced(tmp_path, "neoron-direct")
    lobby = _lobby(machine, reload=lambda found: ask_runtime_to_reload(machine, found))
    extra = _dirs(machine, "neoron-api")[0]
    space = read_space(machine, space_id)
    assert space is not None
    app = _open_space(machine, space, _done_port())
    try:
        document = lobby.apply({"action": "updateFolders", "id": space_id, "folders": _wire((*folders, extra))})
        assert document["applied"] is True
        assert [item.path for item in app.running.runs.scope().roots] == [folders[0].path, extra.path]
        stored = read_space(machine, space_id)
        assert stored is not None
        workspace = json.loads(workspace_file(machine, stored).read_text(encoding="utf-8"))
        assert [item["path"] for item in workspace["folders"]] == [folders[0].path, extra.path]
        status, body = _phone(app, "GET", "/pastas")
        assert status == 200 and "workspace-neoron" in body
    finally:
        _close(app)

    # Com uma run em curso a mudança vale na próxima subida, e o Início diz isso.
    other = _dirs(machine, "neoron-web")[0]
    port = _SlowPort()
    app = _open_space(machine, read_space(machine, space_id), port)  # type: ignore[arg-type]
    try:
        assert _phone(app, "POST", "/runs", {"folder": "workspace-neoron", "prompt": "longa"})[0] == 201
        document = lobby.apply({"action": "updateFolders", "id": space_id, "folders": _wire((*folders, extra, other))})
        assert document["applied"] is False
        assert document["notice"]["kind"] == "leve"  # type: ignore[index]
        assert [item.path for item in app.running.runs.scope().roots] == [folders[0].path, extra.path]
        assert len(_paths(machine, space_id)) == 3
    finally:
        port.finish()
        _close(app)
