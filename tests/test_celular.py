"""A seção Celular do Início e a escuta da casa, que são do guia (etapa 3 de `espacos`).

O guia em teste escuta a casa em 127.0.0.1, porta 0. O Início lê a seção pela porta de controle do guia.
"""

import json
import socket
from pathlib import Path

import pytest

from conftest import CREDENTIAL
from workspace_agent.core.domain import Catalog, KeyGate, Process
from workspace_agent.network.phone import Phone


PAGE = (Path(__file__).resolve().parents[1] / "editor-extension" / "inicio.html").read_text(encoding="utf-8")


def _home_get(host: str, port: int, path: str, presented: str | None = None) -> tuple[int, str]:
    from test_run import _home

    return _home(host, port, "GET", path, presented)


def _celular(machine: Path) -> dict:
    """O que o Início desenha na seção Celular."""
    from test_espacos import _lobby

    return _lobby(machine).apply({"action": "load"})["celular"]


def _snapshot(root: Path) -> dict[str, bytes]:
    """Os dados dos espaços. O `espaco.lock` vazio que o Início cria ao conferir se o espaço está aberto fica de fora."""
    return {str(item): item.read_bytes() for item in sorted(root.rglob("*")) if item.is_file() and item.suffix != ".lock"}


def test_domain_does_not_receive_phone_secret(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    def refuse_socket(*_args: object, **_kwargs: object) -> None:
        raise AssertionError("o domínio abriu um socket")

    monkeypatch.setattr(socket, "socket", refuse_socket)
    process = Process()
    catalog = Catalog()
    gate = KeyGate()
    phone = Phone(tmp_path / "phone-secret.json")

    secret = phone.ensure()

    for obj in (process, catalog, gate):
        assert secret not in repr(vars(obj))


def test_secret_file_is_user_only(tmp_path: Path) -> None:
    path = tmp_path / "phone-secret.json"
    Phone(path).ensure()

    mode = path.stat().st_mode & 0o777
    assert mode == 0o600
    assert "src" not in path.parts


def test_celular_primeira_leitura(tmp_path: Path) -> None:
    from test_espacos import _machine
    from test_guia import _guide

    machine = _machine(tmp_path)
    path = machine / "phone-secret.json"
    assert not path.exists()
    guide = _guide(machine)
    try:
        section = _celular(machine)
    finally:
        guide.stop()

    assert section["guide"] is True
    assert section["secret"].startswith("wsa_")
    assert section["secret"] == json.loads(path.read_text(encoding="utf-8"))["secret"]
    assert "Ele não é a chave da plataforma." in section["secretHint"]
    assert path.stat().st_mode & 0o777 == 0o600
    assert "src" not in path.parts
    # Só leitura: o segredo aparece num campo `readonly`, com Copiar segredo e Gerar outro.
    assert 'campoCopia("Segredo", "segredo", cel.secret, "copiar-segredo", "Copiar segredo")' in PAGE
    assert "readonly" in PAGE.split("function campoCopia", 1)[1].split("function ", 1)[0]
    assert "não é a chave da plataforma." in PAGE
    assert "Copiar segredo" in PAGE
    assert "Gerar outro" in PAGE


def test_celular_escuta_no_ar(tmp_path: Path) -> None:
    from test_espacos import _machine
    from test_guia import _guide

    machine = _machine(tmp_path)
    guide = _guide(machine, lan=lambda: "10.1.2.3")
    try:
        section = _celular(machine)
        expected = f"10.1.2.3:{guide.home.port}"
        assert _home_get(guide.home.host, guide.home.port, "/pastas", guide.phone.secret)[0] == 200
    finally:
        guide.stop()

    assert section["address"] == expected
    assert section["homeBusy"] is False
    assert section["homeText"] == ""


def test_celular_sem_endereco(tmp_path: Path) -> None:
    from test_espacos import _machine
    from workspace_agent.machine.guide import HOME_BUSY, NO_HOME
    from test_guia import _guide

    machine = _machine(tmp_path)
    # A escuta da casa não abre (o endereço não é desta máquina).
    guide = _guide(machine, home_bind=("192.0.2.1", 9))
    try:
        assert guide.home is None
        section = _celular(machine)
    finally:
        guide.stop()
    assert section["address"] == ""
    assert section["homeText"] == HOME_BUSY
    assert section["secret"].startswith("wsa_")
    assert "O endereço da casa não está disponível." in PAGE
    # A escuta abriu, mas a máquina não tem endereço na rede.
    other = tmp_path / "outra"
    other.mkdir()
    guide = _guide(other, lan=lambda: None)
    try:
        section = _celular(other)
    finally:
        guide.stop()
    assert section["address"] == ""
    assert section["homeText"] == NO_HOME == "O endereço da casa não está disponível."
    assert section["secret"].startswith("wsa_")


def test_celular_novo_segredo(tmp_path: Path) -> None:
    from test_espacos import _lobby, _machine, _space
    from test_guia import _guide

    machine = _machine(tmp_path)
    _space(machine, "workspace-acme", "ana", "acme-direct")
    guide = _guide(machine)
    spaces_before = _snapshot(machine / "espacos")
    accounts_before = (machine / "accounts.json").read_bytes()
    try:
        old = guide.phone.secret or ""
        assert _home_get(guide.home.host, guide.home.port, "/pastas", old)[0] == 200
        document = _lobby(machine).apply({"action": "replaceSecret", "confirm": True})
        new = document["celular"]["secret"]
        assert new.startswith("wsa_") and new != old
        assert document["notice"]["text"].startswith("Segredo novo gerado.")
        assert _home_get(guide.home.host, guide.home.port, "/pastas", old)[0] == 401
        assert _home_get(guide.home.host, guide.home.port, "/pastas", new)[0] == 200
        assert json.loads((machine / "phone-secret.json").read_text(encoding="utf-8"))["secret"] == new
    finally:
        guide.stop()
    assert _snapshot(machine / "espacos") == spaces_before
    assert (machine / "accounts.json").read_bytes() == accounts_before


def test_celular_sem_credencial(tmp_path: Path) -> None:
    from test_espacos import _machine, _space
    from test_guia import _guide, _Recorder, _Spawns
    from workspace_agent.core.spaces import space_dir, write_runtime

    machine = _machine(tmp_path)
    acme = _space(machine, "workspace-acme", "ana", "acme-direct")
    _space(machine, "workspace-orion", "bia", "orion-api")
    recorder = _Recorder()
    write_runtime(space_dir(machine, acme.id) / "runtime.json", 4242, recorder.httpd.server_address[1], CREDENTIAL)
    spawns = _Spawns(machine)
    guide = _guide(machine, spawns)
    try:
        secret = guide.phone.secret or ""
        for path in ("/pastas", "/conversas", "/runs/acme-agent-1/run-1", "/qualquer"):
            for presented in (None, "wsa_valor-enviado", CREDENTIAL):
                status, body = _home_get(guide.home.host, guide.home.port, path, presented)
                assert status == 401
                assert body == "Pedido recusado."
                assert secret not in body
        assert recorder.seen == []
        assert spawns.calls == []
    finally:
        guide.stop()
        recorder.close()


def test_celular_credencial_certa(tmp_path: Path) -> None:
    from test_espacos import _machine
    from test_guia import _guide

    machine = _machine(tmp_path)
    guide = _guide(machine)
    try:
        status, body = _home_get(guide.home.host, guide.home.port, "/", guide.phone.secret)
        unknown = _home_get(guide.home.host, guide.home.port, "/casa", guide.phone.secret)
    finally:
        guide.stop()

    assert (status, body) == (404, "O computador não tem essa rota.")
    assert unknown == (404, "O computador não tem essa rota.")


def test_celular_log_sem_segredo(tmp_path: Path) -> None:
    from test_espacos import _close, _machine, _open_space, _space
    from test_guia import _ask, _guide, _SpacePort

    machine = _machine(tmp_path)
    acme = _space(machine, "workspace-acme", "ana", "acme-direct")
    guide = _guide(machine)
    app = _open_space(machine, acme, _SpacePort("acme"))
    try:
        assert _ask(guide, "POST", "/runs", {"folder": "workspace-acme", "prompt": "um prompt"})[0] == 201
        _ask(guide, "GET", "/casa", secret="wsa_errado")
        lines = list(guide.home.log)
        notes = json.dumps(guide.logs_document(), ensure_ascii=False)
    finally:
        _close(app)
        guide.stop()

    assert lines == ["POST /runs 201", "GET /casa 401"]
    secret = guide.phone.secret or ""
    for text in (*lines, notes):
        assert secret not in text
        assert CREDENTIAL not in text
        assert "wsa_errado" not in text
    assert "Pedido recusado." in notes


# 3.7 — o resto da seção Celular do Início: Subir com a sessão, Encerrar o guia, Instalar este computador


def test_celular_subir_com_a_sessao(tmp_path: Path) -> None:
    import os

    from test_espacos import _lobby, _machine
    from test_guia import _guide
    from workspace_agent.machine.guide import autostart_path

    machine = _machine(tmp_path)
    guide = _guide(machine, script=Path("/repo/scripts/abrir-janela"))
    lobby = _lobby(machine)
    entry = autostart_path()
    assert entry.parent.parent == Path(os.environ["XDG_CONFIG_HOME"])
    try:
        assert lobby.apply({"action": "load"})["celular"]["autostart"] is False
        assert not entry.exists()
        on = lobby.apply({"action": "autostart", "on": True})
        assert on["celular"]["autostart"] is True
        text = entry.read_text(encoding="utf-8")
        assert "Exec=/repo/scripts/abrir-janela --guia" in text
        assert "wsa_" not in text
        off = lobby.apply({"action": "autostart", "on": False})
        assert off["celular"]["autostart"] is False
        assert not entry.exists()
    finally:
        guide.stop()


def test_celular_encerrar_e_subir_o_guia_pelo_inicio(tmp_path: Path) -> None:
    from test_espacos import _lobby, _machine
    from test_guia import _guide, _listening

    machine = _machine(tmp_path)
    started: list[object] = [_guide(machine)]
    home = (started[0].home.host, started[0].home.port)  # type: ignore[attr-defined]
    lobby = _lobby(machine, ensure_guide=lambda: started.append(_guide(machine)) or started[-1])
    try:
        assert lobby.apply({"action": "load"})["celular"]["guide"] is True
        kept = lobby.apply({"action": "stopGuide"})
        assert kept["celular"]["guide"] is True
        stopped = lobby.apply({"action": "stopGuide", "confirm": True})
        assert stopped["celular"]["guide"] is False
        assert started[0].stopped.wait(5)  # type: ignore[attr-defined]
        assert not _listening(*home)
        down = lobby.apply({"action": "load"})["celular"]
        assert down == {"guide": False, "text": "O guia não está no ar. O celular não alcança os espaços até ele subir."}
        again = lobby.apply({"action": "startGuide"})
        assert again["notice"]["text"] == "O guia subiu. O celular alcança os espaços de novo."
        assert again["celular"]["guide"] is True
        assert len(started) == 2
    finally:
        for item in started:
            item.stop()  # type: ignore[attr-defined]


def test_celular_instalar_este_computador(tmp_path: Path) -> None:
    from test_espacos import _lobby, _machine
    from workspace_agent.desktop.installer import Installer

    machine = _machine(tmp_path)
    later: list[object] = []
    installer = Installer(machine / "instalar.log", script=tmp_path / "instalar", background=later.append)
    lobby = _lobby(machine, installer=installer)
    before = lobby.apply({"action": "load"})["desktop"]
    assert before["install"]["state"] == "idle"
    assert before["button"] == "Instalar"
    assert [step["id"] for step in before["steps"]]
    running = lobby.apply({"action": "installComputer"})
    assert running["desktop"]["install"]["state"] == "running"
    assert len(later) == 1
    assert lobby.apply({"action": "installComputer"})["desktop"]["install"]["state"] == "running"
    assert len(later) == 1
    assert "Instalar este computador" in PAGE
    assert 'post({ action: "installComputer" })' in PAGE
