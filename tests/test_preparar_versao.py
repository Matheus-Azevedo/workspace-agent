"""Preparar a versão nova ao lado: baixar, conferir e montar, sem tocar na que está em uso (`pagina-atualizacoes`)."""

from __future__ import annotations

import hashlib
import io
import json
import os
import tarfile
import time
from dataclasses import asdict, replace
from pathlib import Path

import pytest

import telas
from test_atualizacoes import _copy
from test_espacos import _lobby, _machine
from workspace_agent.core.spaces import SpaceLock
from workspace_agent.desktop import window
from workspace_agent.machine import prepare, updates
from workspace_agent.machine.updates import Release, Updates

TOP = "workspace-agent-0.2.0"


def _package(tmp_path: Path, *, manifest: dict[str, str] | None = None, extra=None) -> bytes:
    raw = io.BytesIO()
    files = {
        "versao.json": json.dumps(manifest or {"programa": "0.2.0", "editor": "1.152.0"}),
        "scripts/abrir-janela": "#!/bin/sh\n",
        "requisitos.txt": "",
        "VSCode-linux-x64/code-oss": "#!/bin/sh\n",
    }
    with tarfile.open(fileobj=raw, mode="w:gz") as package:
        for name, text in files.items():
            item = tarfile.TarInfo(f"{TOP}/{name}")
            item.size, item.mode = len(text), 0o755
            package.addfile(item, io.BytesIO(text.encode()))
        if extra is not None:
            package.addfile(extra)
    return raw.getvalue()


def _release(raw: bytes, **changes: object) -> Release:
    release = Release(
        version="0.2.0",
        editor="1.152.0",
        file=f"{TOP}-linux-x64.tar.gz",
        size=len(raw),
        notes="",
        sha256=hashlib.sha256(raw).hexdigest(),
        tag="v0.2.0",
    )
    return replace(release, **changes)  # type: ignore[arg-type]


def _prepare(tmp_path: Path, raw: bytes, release: Release | None = None, run=None, opener=None):
    root = tmp_path / "maquina"
    ran: list[list[str]] = []

    def quiet(command: list[str], _env: dict[str, str]) -> bool:
        ran.append(command)
        return True

    (root / prepare.FOLDER).mkdir(parents=True, exist_ok=True)
    work = prepare.Preparation(
        root, release or _release(raw), opener=opener or (lambda _url: io.BytesIO(raw)), run=run or quiet
    )
    return root, work.work(), ran


def _left(root: Path) -> set[str]:
    return {path.name for path in (root / prepare.FOLDER).iterdir()}


def test_os_tres_passos_deixam_a_versao_pronta(tmp_path: Path) -> None:
    raw = _package(tmp_path)
    asked: list[str] = []

    def opener(url: str):
        asked.append(url)
        return io.BytesIO(raw)

    root, outcome, ran = _prepare(tmp_path, raw, opener=opener)
    assert outcome == "ready" and prepare.progress(root, "0.2.0")["state"] == "ready"
    assert asked == [f"{updates.DOWNLOADS}v0.2.0/{TOP}-linux-x64.tar.gz"]
    assert _left(root) == {"0.2.0", prepare.PROGRESS}
    pip = next(command for command in ran if "install" in command)
    assert "--require-hashes" in pip and pip[pip.index("--only-binary") + 1] == ":all:"
    # Pronta, não baixa de novo.
    assert _prepare(tmp_path, raw, opener=opener)[1] == "ready" and len(asked) == 1


@pytest.mark.parametrize(
    ("change", "text"),
    [({"sha256": "0" * 64}, prepare.MISMATCH), ({"size": 10}, prepare.MISMATCH), ({"size": 10**8}, prepare.DOWNLOAD_FAILED)],
)
def test_arquivo_que_nao_e_o_publicado_nao_e_aberto(tmp_path: Path, change: dict[str, object], text: str) -> None:
    raw = _package(tmp_path)
    root, outcome, ran = _prepare(tmp_path, raw, _release(raw, **change))
    assert outcome == "failed" and ran == []
    assert prepare.progress(root, "0.2.0")["failure"] == text
    assert _left(root) == {prepare.PROGRESS}


def _outside(name: str, link: str = "", kind: bytes = tarfile.REGTYPE) -> tarfile.TarInfo:
    item = tarfile.TarInfo(name)
    item.linkname, item.type = link, kind
    return item


@pytest.mark.parametrize(
    "extra",
    [
        _outside("solto"),
        _outside(f"{TOP}/../../fora"),
        _outside(f"{TOP}/atalho", "/etc/passwd", tarfile.SYMTYPE),
        _outside(f"{TOP}/atalho", "../../fora", tarfile.SYMTYPE),
        _outside(f"{TOP}/preso", "../../fora", tarfile.LNKTYPE),
        _outside(f"{TOP}/aparelho", kind=tarfile.CHRTYPE),
    ],
    ids=["fora da pasta", "sobe", "atalho absoluto", "atalho que sobe", "atalho físico", "aparelho"],
)
def test_pacote_nao_escreve_fora_da_pasta(tmp_path: Path, extra: tarfile.TarInfo) -> None:
    raw = _package(tmp_path, extra=extra)
    root, outcome, _ran = _prepare(tmp_path, raw)
    assert outcome == "failed" and prepare.progress(root, "0.2.0")["failure"] == prepare.BAD_PACKAGE
    assert _left(root) == {prepare.PROGRESS} and not (tmp_path / "fora").exists()


@pytest.mark.parametrize("failing", ["--without-pip", "install", "import", "process.exit"])
def test_passo_que_falha_nao_deixa_versao_pela_metade(tmp_path: Path, failing: str) -> None:
    raw = _package(tmp_path)
    root, outcome, _ran = _prepare(tmp_path, raw, run=lambda command, _env: failing not in " ".join(command))
    assert outcome == "failed" and _left(root) == {prepare.PROGRESS}
    assert prepare.progress(root, "0.2.0")["failure"] in (prepare.NO_LIBRARIES, prepare.BAD_PACKAGE)


def test_pacote_de_outra_versao_e_recusado(tmp_path: Path) -> None:
    raw = _package(tmp_path, manifest={"programa": "0.3.0", "editor": "1.152.0"})
    assert _prepare(tmp_path, raw)[1] == "failed"


def test_sem_espaco_nem_comeca(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from types import SimpleNamespace

    monkeypatch.setattr(prepare.shutil, "disk_usage", lambda _path: SimpleNamespace(free=prepare.NEEDED - 1))
    asked: list[str] = []
    root, outcome, _ran = _prepare(tmp_path, b"", opener=asked.append)
    assert outcome == "failed" and asked == [] and prepare.progress(root, "0.2.0")["failure"] == prepare.NO_SPACE


def test_cancelar_no_download_e_num_passo_apaga_tudo(tmp_path: Path) -> None:
    raw = _package(tmp_path)
    flag = tmp_path / "maquina" / prepare.FOLDER / prepare.CANCEL

    def opener(_url: str):
        flag.touch()
        return io.BytesIO(raw)

    root, outcome, ran = _prepare(tmp_path, raw, opener=opener)
    assert outcome == "cancelled" and ran == [] and _left(root) == {prepare.PROGRESS}
    assert prepare.progress(root, "0.2.0")["state"] == "idle"

    def run(_command: list[str], _env: dict[str, str]) -> bool:
        flag.touch()
        return False

    root, outcome, _ran = _prepare(tmp_path, raw, run=run)
    assert outcome == "cancelled" and _left(root) == {prepare.PROGRESS}


def test_o_passo_em_curso_termina_ao_cancelar(tmp_path: Path) -> None:
    raw = _package(tmp_path)
    (tmp_path / prepare.FOLDER).mkdir()
    work = prepare.Preparation(tmp_path, _release(raw))
    (work.base / prepare.CANCEL).touch()
    before = time.monotonic()
    assert work._run_quietly(["sleep", "30"], dict(os.environ)) is False
    assert time.monotonic() - before < 5


def test_andamento_so_vale_com_alguem_trabalhando(tmp_path: Path) -> None:
    raw = _package(tmp_path)
    work = prepare.Preparation(tmp_path, _release(raw))
    work.base.mkdir()
    lock = SpaceLock(work.base / prepare.LOCK)
    assert lock.acquire()
    work._note("running", "baixar", 7)
    assert prepare.progress(tmp_path, "0.2.0") == {"state": "running", "step": "baixar", "got": 7, "failure": ""}
    prepare.cancel(tmp_path)
    assert (work.base / prepare.CANCEL).exists()
    lock.release()
    assert prepare.progress(tmp_path, "0.2.0")["failure"] == prepare.INTERRUPTED
    # Logo depois do clique, o andamento em disco ainda é o de antes.
    later = time.time()
    os.utime(work.base / prepare.PROGRESS, (later - 5, later - 5))
    assert prepare.progress(tmp_path, "0.2.0", later)["state"] == "running"
    assert prepare.progress(tmp_path, "0.2.0", later - prepare.STARTING)["state"] == "failed"


def test_o_processo_so_prepara_a_versao_que_a_busca_achou(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    done: list[str] = []
    monkeypatch.setattr(prepare.Preparation, "work", lambda self: done.append(self.release.version) or "ready")
    assert prepare.main(["0.2.0"], tmp_path) == 2
    Updates(tmp_path)._put(latest=asdict(_release(b"x")))
    assert prepare.main(["0.3.0"], tmp_path) == 2 and prepare.main(["../fora"], tmp_path) == 2
    assert prepare.main(["0.2.0"], tmp_path) == 0 and done == ["0.2.0"]
    lock = SpaceLock(tmp_path / prepare.FOLDER / prepare.LOCK)
    assert lock.acquire()
    assert prepare.main(["0.2.0"], tmp_path) == 0 and done == ["0.2.0"]
    lock.release()


@pytest.mark.parametrize("published", [True, False])
def test_o_clique_prepara_so_numa_copia_publicada(tmp_path: Path, published: bool) -> None:
    machine = _machine(tmp_path)
    found = Updates(machine, copy=_copy(tmp_path, published=published))
    found._put(done=1.0, failure="", latest=asdict(_release(b"x")))
    asked: list[str] = []
    lobby = _lobby(machine, updates=found, prepare_version=asked.append)
    before = lobby.apply({"action": "updates"})["updates"]
    assert asked == [] and ("prepare" in before) is published
    after = lobby.apply({"action": "updatesPrepare"})["updates"]
    lobby.apply({"action": "updatesPrepare"})
    assert asked == (["0.2.0"] if published else [])
    if published:
        assert after["prepare"]["state"] == "running"


def test_editor_pronto_abre_sem_o_modo_de_desenvolvimento(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    binary = tmp_path / "VSCode-linux-x64" / "code-oss"
    monkeypatch.setattr(window, "packed_editor", lambda: binary)
    monkeypatch.setenv("VSCODE_DEV", "1")
    calls = []
    opened, _editor = window.open_window(
        launch=lambda args, **options: calls.append((args, options)),
        which=lambda _name: None,
        profile_dir=tmp_path / "perfil",
        sandbox=lambda _path: True,
    )
    args, options = calls[0]
    assert opened and args[0] == str(binary) and args[1] == "--wait"
    assert not set(window.DEV_ENV) & set(options["env"]) and options["cwd"] == str(Path.home())


def test_a_pagina_tem_os_passos_e_os_botoes() -> None:
    page = telas.page("inicio")
    for text in ("Conferir o arquivo", "Preparar ao lado da atual", "updatesPrepare", "updatesCancel", "Tentar de novo"):
        assert text in page
