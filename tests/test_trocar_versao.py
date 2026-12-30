"""Trocar para a versão preparada, com volta se ela não abrir (`pagina-atualizacoes`)."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import threading
from dataclasses import asdict
from pathlib import Path

import pytest

import telas
from test_espacos import _lobby, _machine, _space
from test_preparar_versao import _release
from workspace_agent.core import spaces
from workspace_agent.core.spaces import SpaceLock
from workspace_agent.desktop import shortcut
from workspace_agent.machine import prepare, switch
from workspace_agent.machine.updates import Updates

ROOT = Path(__file__).resolve().parents[1]


def _installed(root: Path, *versions: str, current: str = "0.1.0") -> Path:
    base = root / shortcut.VERSIONS
    for version in versions:
        folder = base / version
        folder.mkdir(parents=True)
        (folder / prepare.READY).write_text("x", encoding="utf-8")
        (folder / "versao.json").write_text(json.dumps({"programa": version, "editor": "1.151.1"}), encoding="utf-8")
    (base / shortcut.CURRENT).symlink_to(current)
    return base


class _Guide:
    def __init__(self, order: list[str]) -> None:
        self.order = order

    def act(self, action: dict[str, object]) -> None:
        assert action == {"action": "stopGuide", "confirm": True}
        self.order.append("guia")


class _Start:
    """Faz de lançador: anota a versão que `atual` aponta e, se ela abre, dá o sinal."""

    def __init__(self, root: Path, order: list[str], opens: tuple[str, ...]) -> None:
        self.root, self.order, self.opens = root, order, opens
        self.told: dict[str, object] | None = None

    def __call__(self, script: Path) -> object:
        version = os.readlink(script.parents[1])
        self.order.append(version)
        if version in self.opens:
            # O Início lê o resultado ao desenhar, antes de a troca saber que ele abriu.
            self.told = switch.take_outcome(self.root)
            switch.note_opened(self.root, version)
        return object()


def _switch(root: Path, order: list[str], *opens: str, version: str = "0.2.0") -> bool:
    return switch.Switch(
        root, version, start=_Start(root, order, opens), guide=_Guide(order), close_wait=0.1, open_wait=0.3
    ).work()


def test_a_nova_abre_e_a_anterior_fica_guardada(tmp_path: Path) -> None:
    base = _installed(tmp_path, "0.0.9", "0.1.0", "0.2.0", "0.3.0")
    (base / "coisa-da-pessoa").mkdir()
    order: list[str] = []
    start = _Start(tmp_path, order, ("0.2.0",))
    work = switch.Switch(tmp_path, "0.2.0", start=start, guide=_Guide(order), close_wait=0.1, open_wait=0.3)
    assert work.work() is True
    assert order == ["guia", "0.2.0"] and switch.current_version(tmp_path) == "0.2.0"
    assert {path.name for path in base.iterdir() if path.is_dir() and not path.is_symlink()} == {
        "0.1.0",
        "0.2.0",
        "0.3.0",
        "coisa-da-pessoa",
    }
    assert start.told == {"ok": True, "text": "Atualizado para a 0.2.0."}
    assert switch.take_outcome(tmp_path) is None


def test_se_a_nova_nao_abre_a_anterior_volta(tmp_path: Path) -> None:
    _installed(tmp_path, "0.1.0", "0.2.0")
    order: list[str] = []
    # O sinal de uma abertura antiga não conta como o da versão nova.
    switch.note_opened(tmp_path, "0.2.0")
    start = _Start(tmp_path, order, ("0.1.0",))
    work = switch.Switch(tmp_path, "0.2.0", start=start, guide=_Guide(order), close_wait=0.1, open_wait=0.3)
    assert work.work() is False
    assert order == ["guia", "0.2.0", "guia", "0.1.0"] and switch.current_version(tmp_path) == "0.1.0"
    outcome = start.told
    assert outcome is not None and outcome["ok"] is False and "a 0.1.0 voltou" in str(outcome["text"])


def test_o_que_a_nova_deixou_no_ar_e_derrubado(tmp_path: Path) -> None:
    _installed(tmp_path, "0.1.0", "0.2.0")
    started: list[subprocess.Popen[bytes]] = []

    def start(_script: Path) -> object:
        started.append(subprocess.Popen(["sleep", "30"], start_new_session=True))
        return started[-1]

    work = switch.Switch(tmp_path, "0.2.0", start=start, guide=_Guide([]), close_wait=0.1, open_wait=0.3)
    try:
        assert work.work() is False
        assert started[0].wait(timeout=3) != 0 and started[1].poll() is None
    finally:
        started[-1].kill()
        started[-1].wait()


def test_lancador_que_termina_logo_nao_espera_o_prazo(tmp_path: Path) -> None:
    _installed(tmp_path, "0.1.0", "0.2.0")
    work = switch.Switch(
        tmp_path, "0.2.0", start=lambda _s: subprocess.Popen(["false"]), guide=_Guide([]), close_wait=0.1, open_wait=60
    )
    done = threading.Thread(target=work.work, daemon=True)
    done.start()
    done.join(timeout=8)
    assert not done.is_alive() and switch.current_version(tmp_path) == "0.1.0"


@pytest.mark.parametrize("busy", ["inicio/inicio.lock", "guia.lock", "espaco"])
def test_nada_troca_com_algo_ainda_aberto(tmp_path: Path, busy: str) -> None:
    root = _machine(tmp_path)
    _installed(root, "0.1.0", "0.2.0")
    path = root / busy
    if busy == "espaco":
        path = spaces.space_dir(root, _space(root, "pessoal", "ana", "loja").id) / spaces.LOCK_FILE
    lock = SpaceLock(path)
    assert lock.acquire()
    order: list[str] = []
    try:
        assert _switch(root, order, "0.2.0", "0.1.0") is False
    finally:
        lock.release()
    assert "0.2.0" not in order and switch.current_version(root) == "0.1.0"
    # O Início que não fechou continua lá; nos outros casos ele volta.
    assert ("0.1.0" in order) is (busy != "inicio/inicio.lock")


def test_so_troca_para_versao_pronta_e_a_partir_de_uma_instalada(tmp_path: Path) -> None:
    base = _installed(tmp_path, "0.1.0", "0.2.0")
    (base / "0.2.0" / prepare.READY).unlink()
    order: list[str] = []
    assert _switch(tmp_path, order) is False and order == []
    assert switch.main(["../fora"], tmp_path) == switch.main(["0.9.0"], tmp_path) == 2
    (base / shortcut.CURRENT).unlink()
    (base / "0.2.0" / prepare.READY).touch()
    assert _switch(tmp_path, order) is False and order == []


def _ready_lobby(tmp_path: Path):
    machine = _machine(tmp_path)
    base = _installed(machine, "0.1.0", "0.2.0")
    found = Updates(machine, copy=base / "0.1.0")
    found._put(done=1.0, failure="", latest=asdict(_release(b"x")))
    asked: list[str] = []
    return machine, _lobby(machine, updates=found, switch_version=asked.append), asked


def test_com_espaco_aberto_o_botao_nao_troca(tmp_path: Path) -> None:
    machine, lobby, asked = _ready_lobby(tmp_path)
    space = _space(machine, "pessoal", "ana", "loja")
    lock = SpaceLock(spaces.space_dir(machine, space.id) / spaces.LOCK_FILE)
    assert lock.acquire()
    step = lobby.apply({"action": "updatesSwitch"})["updates"]["prepare"]
    assert step["state"] == "ready" and step["windows"] == ["pessoal"] and asked == []
    lock.release()
    # Olhar a página não troca nada; o clique troca, uma vez só.
    assert lobby.apply({"action": "updates"})["updates"]["prepare"]["windows"] == [] and asked == []
    assert lobby.apply({"action": "updatesSwitch"})["updates"]["prepare"]["state"] == "switching"
    lobby.apply({"action": "updatesSwitch"})
    assert asked == ["0.2.0"]


def test_troca_que_nao_fechou_o_inicio_diz_por_que(tmp_path: Path) -> None:
    machine, lobby, _asked = _ready_lobby(tmp_path)
    lobby.apply({"action": "load"})
    lobby.apply({"action": "updatesSwitch"})
    lobby._switching -= 60
    switch.Switch(machine, "0.2.0", guide=_Guide([]))._end(False, "O Início não fechou. Nada mudou.")
    step = lobby.apply({"action": "updates"})["updates"]["prepare"]
    assert step["state"] == "ready" and step["failure"] == "O Início não fechou. Nada mudou."


def test_a_primeira_pagina_da_o_sinal_e_mostra_o_resultado_uma_vez(tmp_path: Path) -> None:
    machine, lobby, _asked = _ready_lobby(tmp_path)
    switch.Switch(machine, "0.2.0", guide=_Guide([]))._end(True, "Atualizado para a 0.1.0.")
    opened = machine / shortcut.VERSIONS / switch.OPENED
    lobby.document()
    assert not opened.exists()
    assert lobby.apply({"action": "load"})["notice"]["text"] == "Atualizado para a 0.1.0."
    assert opened.read_text(encoding="utf-8") == "0.1.0\n"
    assert lobby.apply({"action": "load"})["notice"] is None


def test_os_lancadores_passam_pelo_atalho(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    base = _installed(tmp_path, "0.1.0")
    monkeypatch.setattr(shortcut, "__file__", str(base / "0.1.0" / "src" / "workspace_agent" / "desktop" / "shortcut.py"))
    assert shortcut.repo_script() == base / "atual" / "scripts" / "abrir-janela"
    assert str(shortcut.repo_icon()).startswith(str(base / "atual"))
    monkeypatch.undo()
    assert shortcut.repo_script() == ROOT / "scripts" / "abrir-janela"


def test_a_janela_segue_na_versao_dela_depois_da_troca(tmp_path: Path) -> None:
    """`abrir-janela` pelo atalho corre o Python da pasta real."""
    base = _installed(tmp_path, "0.1.0")
    (base / "0.1.0" / "scripts").mkdir()
    shutil.copy(ROOT / "scripts" / "abrir-janela", base / "0.1.0" / "scripts" / "abrir-janela")
    python = base / "0.1.0" / ".venv" / "bin" / "python"
    python.parent.mkdir(parents=True)
    python.write_text(f'#!/bin/sh\necho "$0 $PYTHONPATH" >> "{tmp_path}/usado"\n', encoding="utf-8")
    python.chmod(0o755)
    data = tmp_path / "dados"
    (data / "workspace-agent").mkdir(parents=True)
    (data / "workspace-agent" / "runtime-antigo.encerrado").touch()
    env = {"PATH": os.environ["PATH"], "HOME": str(tmp_path), "XDG_DATA_HOME": str(data)}
    subprocess.run([str(base / "atual" / "scripts" / "abrir-janela")], env=env, check=True, timeout=20)
    for line in (tmp_path / "usado").read_text(encoding="utf-8").splitlines():
        assert line == f"{python} {base / '0.1.0' / 'src'}"


def test_a_pagina_pede_para_fechar_e_nao_fecha_sozinha() -> None:
    page = telas.page("inicio")
    for text in ("Reiniciar e atualizar", "Feche a janela destes espaços para reiniciar", "updatesSwitch"):
        assert text in page
