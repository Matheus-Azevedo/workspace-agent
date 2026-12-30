"""A primeira instalação a partir de uma versão publicada, sem clonar nem compilar (`pagina-atualizacoes`)."""

from __future__ import annotations

import hashlib
import io
import json
import os
import platform
import shutil
import subprocess
import tarfile
from pathlib import Path

import pytest

from test_preparar_versao import TOP, _package
from workspace_agent.core.spaces import SpaceLock
from workspace_agent.desktop.installer import PUBLISHED_STEPS, STEPS, Installer
from workspace_agent.machine import first, prepare
from workspace_agent.machine.switch import current_version

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
FILE = f"{TOP}-linux-x64.tar.gz"


def _published(folder: Path, raw: bytes, **changes: str) -> tuple[Path, Path]:
    folder.mkdir()
    (folder / FILE).write_bytes(raw)
    fields = {"programa": "0.2.0", "editor": "1.152.0", "arquivo": FILE, "sha256": hashlib.sha256(raw).hexdigest()}
    (folder / "versao.json").write_text(json.dumps({**fields, **changes}), encoding="utf-8")
    return folder / "versao.json", folder / FILE


def test_monta_a_versao_e_a_deixa_em_uso(tmp_path: Path) -> None:
    root = tmp_path / "maquina"
    manifest, package = _published(tmp_path / "baixado", _package(tmp_path))
    assert first.install(root, manifest, package, run=lambda *_: True) == ""
    assert current_version(root) == "0.2.0" and prepare.is_ready(root, "0.2.0")
    assert package.is_file()
    assert first.install(root, manifest, package, run=lambda *_: True) == first.ALREADY


def test_o_que_falha_nao_deixa_nada_em_uso(tmp_path: Path) -> None:
    root = tmp_path / "maquina"
    raw = _package(tmp_path)
    manifest, package = _published(tmp_path / "a", raw)
    assert first.install(root, manifest, package, run=lambda *_: False) == prepare.NO_LIBRARIES
    other, package = _published(tmp_path / "b", raw, sha256="0" * 64)
    assert first.install(root, other, package, run=lambda *_: True) == prepare.MISMATCH
    bad, package = _published(tmp_path / "c", raw, programa="../fora")
    assert first.install(root, bad, package, run=lambda *_: True) == prepare.BAD_PACKAGE
    lock = SpaceLock(root / prepare.FOLDER / prepare.LOCK)
    assert lock.acquire()
    assert first.install(root, manifest, package, run=lambda *_: True) == first.BUSY
    lock.release()
    assert not (root / prepare.FOLDER / "atual").exists() and not (root / prepare.FOLDER / "0.2.0").exists()


# --- o script que a pessoa roda ---------------------------------------------------------------------

STUB = """import os, pathlib, sys
base = pathlib.Path(os.environ["XDG_DATA_HOME"]) / "workspace-agent" / "versoes"
if os.environ.get("FALHA"):
    (base / "preparar.log").write_text("sem rede\\n")
    sys.exit("As bibliotecas não foram instaladas.")
scripts = base / "0.2.0" / "scripts"
scripts.mkdir(parents=True)
(scripts / "instalar").write_text('#!/bin/sh\\necho "$2" >> "$XDG_DATA_HOME/passos"\\n[ "$2" = atalho ] || { echo "::passo sandbox falhou sem a senha"; exit 1; }\\n')
(scripts / "instalar").chmod(0o755)
(base / "atual").symlink_to("0.2.0")
"""


def _stub_package() -> bytes:
    raw = io.BytesIO()
    with tarfile.open(fileobj=raw, mode="w:gz") as package:
        for name, text in {"src/workspace_agent/__init__.py": "", "src/workspace_agent/machine/__init__.py": "", "src/workspace_agent/machine/first.py": STUB}.items():
            item = tarfile.TarInfo(f"{TOP}/{name}")
            item.size = len(text.encode())
            package.addfile(item, io.BytesIO(text.encode()))
    return raw.getvalue()


def _install(tmp_path: Path, folder: Path, **env: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["bash", str(SCRIPTS / "instalar-pronto"), str(folder)],
        capture_output=True,
        text=True,
        env={"PATH": os.environ["PATH"], "HOME": str(tmp_path), "XDG_DATA_HOME": str(tmp_path / "dados"), **env},
    )


linux = pytest.mark.skipif(
    platform.machine() != "x86_64" or os.geteuid() == 0 or shutil.disk_usage("/").free < 4_000_000_000,
    reason="o script recusa outra máquina, o root e o disco cheio",
)


@linux
def test_o_script_instala_da_pasta_e_so_uma_vez(tmp_path: Path) -> None:
    manifest, _package_file = _published(tmp_path / "baixado", _stub_package())
    done = _install(tmp_path, manifest.parent)
    assert done.returncode == 0, done.stderr
    assert "a versão 0.2.0 está instalada" in done.stdout and "Atenção: sem a senha" in done.stdout
    assert (tmp_path / "dados" / "passos").read_text(encoding="utf-8").split() == ["atalho", "sandbox"]
    assert not list((tmp_path / "dados" / "workspace-agent" / "versoes").glob(".primeira*"))
    again = _install(tmp_path, manifest.parent)
    assert again.returncode == 0 and "já está instalado" in again.stdout


@linux
@pytest.mark.parametrize(
    "changes, env, said",
    [
        ({"sha256": "0" * 64}, {}, "não é o publicado"),
        ({"arquivo": "../fora.tar.gz"}, {}, "ficha versao.json está com defeito"),
        ({}, {"FALHA": "1"}, "sem rede"),
    ],
)
def test_o_script_diz_o_que_falhou_e_nao_instala(tmp_path: Path, changes: dict[str, str], env: dict[str, str], said: str) -> None:
    manifest, _package_file = _published(tmp_path / "baixado", _stub_package(), **changes)
    done = _install(tmp_path, manifest.parent, **env)
    versions = tmp_path / "dados" / "workspace-agent" / "versoes"
    assert done.returncode == 1 and said in done.stderr
    assert not (versions / "atual").exists() and not list(versions.glob(".primeira*"))


# --- os passos de uma versão instalada --------------------------------------------------------------


def _installed(tmp_path: Path, version: str) -> Path:
    copy = tmp_path / "versoes" / version
    (copy / "scripts").mkdir(parents=True)
    shutil.copy(SCRIPTS / "instalar", copy / "scripts" / "instalar")
    (copy / "versao.json").write_text("{}", encoding="utf-8")
    return copy


def test_versao_instalada_so_tem_os_passos_que_valem_nela(tmp_path: Path) -> None:
    script = _installed(tmp_path, "0.2.0") / "scripts" / "instalar"
    listed = subprocess.run(["bash", str(script), "--lista"], capture_output=True, text=True, check=True).stdout
    assert tuple(line.split("\t")[0] for line in listed.splitlines()) == PUBLISHED_STEPS
    assert tuple(step[0] for step in Installer(tmp_path / "log", script=script).steps) == PUBLISHED_STEPS
    assert Installer(tmp_path / "log", script=SCRIPTS / "instalar").steps == STEPS


def test_um_perfil_da_sandbox_vale_para_todas_as_versoes(tmp_path: Path) -> None:
    lock, profile, tools = tmp_path / "trava", tmp_path / "perfil", tmp_path / "admin"
    lock.write_text("1\n", encoding="utf-8")
    tools.mkdir()
    for name, text in {"apparmor_parser": "exit 0", "pkexec": 'exec "$@"'}.items():
        (tools / name).write_text(f"#!/bin/sh\n{text}\n", encoding="utf-8")
        (tools / name).chmod(0o755)
    env = {**os.environ, "PATH": f"{tools}:{os.environ['PATH']}"}
    env |= {"WORKSPACE_AGENT_USERNS_LOCK": str(lock), "WORKSPACE_AGENT_APPARMOR": str(profile)}

    def step(version: Path) -> str:
        command = ["bash", str(version / "scripts" / "instalar"), "--passos", "sandbox"]
        return subprocess.run(command, capture_output=True, text=True, env=env, check=True).stdout

    assert "::passo sandbox feito" in step(_installed(tmp_path, "0.2.0"))
    text = profile.read_text(encoding="utf-8")
    assert f'profile workspace-agent-instalado "{tmp_path.resolve()}/versoes/*/VSCode-linux-x64/code-oss"' in text
    assert "::passo sandbox ok" in step(_installed(tmp_path, "0.3.0"))
