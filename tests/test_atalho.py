import json
from pathlib import Path

from workspace_agent.shortcut import install_shortcut, repo_icon, repo_script


def test_shortcut_points_at_this_copy(tmp_path: Path) -> None:
    script = tmp_path / "abrir-janela"
    script.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    desktop = tmp_path / "mesa"

    assert install_shortcut(desktop, script) in {None, "untrusted"}

    text = (desktop / "workspace-agent.desktop").read_text(encoding="utf-8")
    assert f"Exec={script}" in text
    assert f"Icon={repo_icon()}" in text
    assert repo_icon().suffix == ".png"
    assert "Terminal=false" in text
    assert "StartupWMClass=code-oss" in text
    assert script.stat().st_mode & 0o111
    assert repo_script().name == "abrir-janela"


def test_shortcut_reports_missing_script(tmp_path: Path) -> None:
    assert install_shortcut(tmp_path / "mesa", tmp_path / "ausente") == "missing_script"
    assert not (tmp_path / "mesa" / "workspace-agent.desktop").exists()


# 2.12 — lançadores e scripts do Início

import shutil
import signal
import stat
import subprocess
import time

import pytest

from test_espacos import _Launchers, _create, _dirs, _lobby, _machine
from workspace_agent.spaces import list_spaces, read_space, space_dir

ROOT = Path(__file__).resolve().parent.parent
OPEN = ROOT / "scripts" / "abrir-janela"
INSTALL = ROOT / "scripts" / "instalar"


def _wired(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, script: bool = True):
    launchers = _Launchers(tmp_path, monkeypatch, script)
    machine = tmp_path / "xdg" / "workspace-agent"
    from workspace_agent.copy_store import put_account

    put_account(machine / "accounts.json", "ana", "Ana", None, "crsr_" + "a" * 24, active=True)
    put_account(machine / "accounts.json", "bia", "Bia", None, "crsr_" + "b" * 24, active=False)
    return launchers, machine


def test_atalho_lancador_geral(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from workspace_agent import shortcut

    launchers, machine = _wired(tmp_path, monkeypatch)
    _create(_lobby(machine), "workspace-neoron", "ana", _dirs(machine, "neoron-direct"))
    for folder in ("mesa", "menu"):
        launchers.entry(folder).unlink(missing_ok=True)

    # É o que o passo `atalho` do `scripts/instalar` corre.
    assert shortcut.main([]) == 0

    for folder in ("mesa", "menu"):
        text = launchers.entry(folder).read_text(encoding="utf-8")
        assert "Name=workspace-agent\n" in text
        assert f"Exec={launchers.script}\n" in text
        assert "--espaco" not in text


def test_atalho_lancador_do_espaco(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    launchers, machine = _wired(tmp_path, monkeypatch)
    _create(_lobby(machine), "workspace-neoron", "ana", _dirs(machine, "neoron-direct"))

    for folder in ("mesa", "menu"):
        text = launchers.entry(folder, "workspace-neoron").read_text(encoding="utf-8")
        assert "Name=workspace-neoron\n" in text
        assert f"Exec={launchers.script} --espaco workspace-neoron\n" in text
        assert f"Icon={repo_icon()}" in text


def test_atalho_script_ausente(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    launchers, machine = _wired(tmp_path, monkeypatch, script=False)

    document = _create(_lobby(machine), "workspace-neoron", "ana", _dirs(machine, "neoron-direct"))

    assert read_space(machine, "workspace-neoron") is not None
    assert "Não foi possível criar o atalho." in json.dumps(document["notices"], ensure_ascii=False)
    for folder in ("mesa", "menu"):
        assert not launchers.entry(folder, "workspace-neoron").exists()


def test_atalho_espaco_apagado(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    launchers, machine = _wired(tmp_path, monkeypatch)
    lobby = _lobby(machine)
    _create(lobby, "workspace-neoron", "ana", _dirs(machine, "neoron-direct"))
    assert launchers.entry("mesa", "workspace-neoron").is_file()

    lobby.apply({"action": "deleteSpace", "id": "workspace-neoron", "confirm": True})

    for folder in ("mesa", "menu"):
        assert not launchers.entry(folder, "workspace-neoron").exists()


def test_atalho_instalar_com_espacos(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from workspace_agent import shortcut

    launchers, machine = _wired(tmp_path, monkeypatch)
    lobby = _lobby(machine)
    _create(lobby, "workspace-neoron", "ana", _dirs(machine, "neoron-direct"))
    _create(lobby, "workspace-inova", "bia", _dirs(machine, "inova-api"))
    assert shortcut.main(["--verificar"]) == 1  # falta o lançador geral
    assert shortcut.main([]) == 0
    assert shortcut.main(["--verificar"]) == 0
    # Um lançador de espaço que aponta para outra cópia é reparado; um que nunca existiu não nasce.
    stale = launchers.entry("mesa", "workspace-inova")
    stale.write_text(stale.read_text(encoding="utf-8").replace(str(launchers.script), "/outra/copia/abrir-janela"), encoding="utf-8")
    launchers.entry("menu", "workspace-neoron").unlink()
    launchers.entry("mesa", "workspace-neoron").unlink()
    assert shortcut.main(["--verificar"]) == 1

    assert shortcut.main([]) == 0

    assert str(launchers.script) in stale.read_text(encoding="utf-8")
    assert launchers.entry("mesa").is_file() and launchers.entry("menu").is_file()
    assert not launchers.entry("mesa", "workspace-neoron").exists()
    assert not launchers.entry("menu", "workspace-neoron").exists()
    assert {space.id for space in list_spaces(machine)} == {"workspace-neoron", "workspace-inova"}
    assert not list((tmp_path / "mesa").glob("workspace-agent-outro*"))


def test_atalho_mesma_lista_de_passos() -> None:
    from workspace_agent.installer import STEPS

    listed = subprocess.run(["bash", str(INSTALL), "--lista"], capture_output=True, text=True, check=True).stdout

    rows = [line.split("\t") for line in listed.strip().splitlines()]
    assert [(key, admin == "1", label) for key, admin, label in rows] == list(STEPS)
    assert dict((key, label) for key, _admin, label in STEPS)["atalho"].startswith("Atalho do Início")


def _exe(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    path.chmod(path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    return path


class _Scripts:
    """Uma cópia de `scripts/abrir-janela` com o Python falso, que só anota os argumentos."""

    def __init__(self, tmp_path: Path, listening: int | None = None) -> None:
        self.repo = tmp_path / "repo"
        (self.repo / "scripts").mkdir(parents=True)
        shutil.copy2(OPEN, self.repo / "scripts" / "abrir-janela")
        self.calls = tmp_path / "python.log"
        _exe(self.repo / ".venv" / "bin" / "python", f'#!/bin/sh\necho "$*" >> "{self.calls}"\nexit 0\n')
        fake = tmp_path / "bin"
        self.notes = tmp_path / "notify.log"
        _exe(fake / "notify-send", f'#!/bin/sh\necho "$*" >> "{self.notes}"\n')
        if listening is None:
            _exe(fake / "ss", "#!/bin/sh\nexit 0\n")
        else:
            state = tmp_path / "ss.state"
            _exe(
                fake / "ss",
                "#!/bin/sh\n"
                f'if [ -d /proc/{listening} ] && ! grep -q Z /proc/{listening}/status 2>/dev/null; then\n'
                f'  echo \'LISTEN 0 5 127.0.0.1:8765 0.0.0.0:* users:(("x",pid={listening},fd=3))\'\n'
                "fi\nexit 0\n",
            )
            del state
        self.data = tmp_path / "data" / "workspace-agent"
        self.env = {"PATH": f"{fake}:/usr/bin:/bin", "HOME": str(tmp_path / "home"), "XDG_DATA_HOME": str(tmp_path / "data"), "LANG": "C.UTF-8"}

    def run(self, *args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run([str(self.repo / "scripts" / "abrir-janela"), *args], env=self.env, capture_output=True, text=True, timeout=30)

    def started(self) -> list[str]:
        return self.calls.read_text(encoding="utf-8").splitlines() if self.calls.exists() else []


def _fake_space(data: Path, space_id: str, name: str) -> None:
    folder = data / "espacos" / space_id
    folder.mkdir(parents=True)
    (folder / "espaco.json").write_text(json.dumps({"id": space_id, "name": name, "account": "ana", "folders": [], "color": ""}, indent=2) + "\n", encoding="utf-8")


def _sleeper(title: str) -> subprocess.Popen[bytes]:
    # Um processo cuja linha de comando se parece com a de um runtime, só para o script a ler.
    return subprocess.Popen(["bash", "-c", f'exec -a "{title}" sleep 60'])


def _stop(process: subprocess.Popen[bytes]) -> None:
    if process.poll() is None:
        process.send_signal(signal.SIGTERM)
    process.wait(timeout=10)


def test_atalho_abrir_sem_argumento(tmp_path: Path) -> None:
    scripts = _Scripts(tmp_path)

    done = scripts.run()

    assert done.returncode == 0, done.stderr
    # Sem argumento: o guia é garantido antes, e o Início abre.
    assert scripts.started() == ["-m workspace_agent.guia --garantir", "-m workspace_agent --inicio"]
    log = scripts.data / "abrir-inicio.log"
    assert log.is_file() and stat.S_IMODE(log.stat().st_mode) == 0o600
    assert not (scripts.data / "abrir-janela.log").exists()
    assert not scripts.notes.exists()


def test_atalho_abrir_um_espaco_com_outro_aberto(tmp_path: Path) -> None:
    neoron = _sleeper("python -m workspace_agent --espaco workspace-neoron")
    try:
        scripts = _Scripts(tmp_path, listening=neoron.pid)
        _fake_space(scripts.data, "workspace-inova", "workspace-inova")
        time.sleep(0.2)

        done = scripts.run("--espaco", "workspace-inova")

        assert done.returncode == 0, done.stderr
        assert scripts.started() == ["-m workspace_agent.guia --garantir", "-m workspace_agent --espaco workspace-inova"]
        assert neoron.poll() is None
        log = scripts.data / "espacos" / "workspace-inova" / "abrir-janela.log"
        assert log.is_file() and stat.S_IMODE(log.stat().st_mode) == 0o600
    finally:
        _stop(neoron)


def test_atalho_abrir_espaco_inexistente(tmp_path: Path) -> None:
    scripts = _Scripts(tmp_path)

    done = scripts.run("--espaco", "apagado")

    assert done.returncode == 0, done.stderr
    started = scripts.started()
    assert len(started) == 2
    assert started[0] == "-m workspace_agent.guia --garantir"
    assert started[1].split("-m workspace_agent ")[1] == "--inicio --aviso Esse espaço não existe mais. O atalho pode ser apagado."
    assert not (scripts.data / "espacos" / "apagado").exists()


def test_atalho_abrir_runtime_antigo_uma_vez(tmp_path: Path) -> None:
    old = _sleeper("python -m workspace_agent")
    try:
        scripts = _Scripts(tmp_path, listening=old.pid)
        time.sleep(0.2)

        scripts.run()
        old.wait(timeout=10)
        assert old.returncode is not None
        assert "Encerra o runtime antigo" in (scripts.data / "abrir-inicio.log").read_text(encoding="utf-8")
    finally:
        _stop(old)
    again = _sleeper("python -m workspace_agent")
    try:
        scripts = _Scripts(tmp_path / "outra", listening=again.pid)
        scripts.data.mkdir(parents=True)
        (scripts.data / "runtime-antigo.encerrado").write_text("", encoding="utf-8")
        time.sleep(0.2)

        scripts.run()

        assert again.poll() is None
    finally:
        _stop(again)


def test_atalho_guia_nao_e_runtime_antigo(tmp_path: Path) -> None:
    guide = _sleeper("python -m workspace_agent.guia")
    try:
        scripts = _Scripts(tmp_path, listening=guide.pid)
        time.sleep(0.2)

        done = scripts.run()

        assert done.returncode == 0, done.stderr
        assert guide.poll() is None
        assert "Encerra o runtime antigo" not in (scripts.data / "abrir-inicio.log").read_text(encoding="utf-8")
    finally:
        _stop(guide)


def test_atalho_so_o_guia(tmp_path: Path) -> None:
    scripts = _Scripts(tmp_path)

    done = scripts.run("--guia")

    assert done.returncode == 0, done.stderr
    assert scripts.started() == ["-m workspace_agent.guia --garantir"]
    log = scripts.data / "abrir-guia.log"
    assert "Guia no ar." in log.read_text(encoding="utf-8")
    assert stat.S_IMODE(log.stat().st_mode) == 0o600
    failing = _Scripts(tmp_path / "falha")
    _exe(failing.repo / ".venv" / "bin" / "python", "#!/bin/sh\nexit 1\n")
    assert failing.run("--guia").returncode == 1
    assert "O guia não subiu." in (failing.data / "abrir-guia.log").read_text(encoding="utf-8")


def test_atalho_abrir_falha_nomeia_o_espaco(tmp_path: Path) -> None:
    scripts = _Scripts(tmp_path)
    _exe(scripts.repo / ".venv" / "bin" / "python", '#!/bin/sh\necho "credencial wsi_abcdef123456"\nexit 1\n')
    _fake_space(scripts.data, "workspace-inova", "workspace-inova")

    failed = scripts.run("--espaco", "workspace-inova")

    log = scripts.data / "espacos" / "workspace-inova" / "abrir-janela.log"
    assert failed.returncode == 1
    assert "wsi_abcdef123456" not in log.read_text(encoding="utf-8")
    assert "wsi_***" in log.read_text(encoding="utf-8")
    assert "espaço workspace-inova" in scripts.notes.read_text(encoding="utf-8")
