"""O túnel é do guia (etapa 3 de `espacos`): o Início o liga pela porta de controle do guia.

O guia em teste escuta a casa em 127.0.0.1, porta 0; o abridor de mentira faz o papel do cloudflared.
"""

import json
import socket
import subprocess
import time
from collections.abc import Callable
from pathlib import Path

import pytest

from workspace_agent.core.domain import Catalog, KeyGate, Process
from workspace_agent.network.tunnel import (
    RELEASE,
    Link,
    Tunnel,
    cloudflared_command,
    install_cloudflared,
)

PUBLIC = "https://casa.trycloudflare.com"


class _Fake:
    def __init__(self, address: str | None) -> None:
        self.address = address
        self.calls: list[int] = []
        self.closed = 0
        self.on_drop: Callable[[], None] | None = None

    def open(self, port: int, on_drop: Callable[[], None]) -> Link:
        self.calls.append(port)
        self.on_drop = on_drop

        def close() -> None:
            self.closed += 1

        def alive() -> bool:
            return self.address is not None

        return Link(self.address, close, alive)

    def drop(self) -> None:
        assert self.on_drop is not None
        self.on_drop()


def _up(
    tmp_path: Path,
    fake: _Fake,
    *,
    home: tuple[str, int] | None = None,
    locate: object | None = None,
    install: object | None = None,
    spawn: object | None = None,
):
    """O guia desta máquina de teste, com o abridor de mentira e o cloudflared injetado."""
    from test_guia import _guide

    parts: dict[str, object] = {"opener": fake.open, "lan": lambda: "10.1.2.3"}
    if home is not None:
        parts["home_bind"] = home
    if locate is not None:
        parts["locate"] = locate
    if install is not None:
        parts["install"] = install
    return _guide(tmp_path, spawn, **parts)


def _section(guide, action: dict | None = None) -> dict:
    """A seção Celular do Início, pela porta de controle do guia."""
    from workspace_agent.machine.guide import GuideLink

    link = GuideLink(guide.root)
    doc = link.document() if action is None else link.act(action)
    assert doc is not None
    return doc


def _settled(guide) -> dict:
    """Como o Início: pergunta de novo enquanto o cloudflared instala."""
    for _ in range(100):
        doc = _section(guide)
        if doc["cloudflared"] != "installing":
            return doc
        time.sleep(0.05)
    raise AssertionError("a seção ficou instalando")


def _home_get(host: str, port: int, path: str, presented: str) -> tuple[int, str]:
    from test_run import _home

    return _home(host, port, "GET", path, presented)


def test_domain_does_not_receive_tunnel_address(monkeypatch: pytest.MonkeyPatch) -> None:
    def refuse_socket(*_args: object, **_kwargs: object) -> None:
        raise AssertionError("o domínio abriu um socket")

    monkeypatch.setattr(socket, "socket", refuse_socket)
    process = Process()
    catalog = Catalog()
    gate = KeyGate()
    fake = _Fake(PUBLIC)
    Tunnel(fake.open).connect(8765)

    for obj in (process, catalog, gate):
        assert "trycloudflare" not in repr(vars(obj))


def test_tunel_endereco_publicado(tmp_path: Path) -> None:
    fake = _Fake(PUBLIC)
    guide = _up(tmp_path, fake)
    try:
        assert guide.home is not None
        doc = _section(guide, {"action": "tunnelOn"})
        secret = guide.phone.secret or ""
        logs = json.dumps(guide.logs_document())
        home_port = guide.home.port
    finally:
        guide.stop()

    assert fake.calls == [home_port]
    command = cloudflared_command(home_port)
    assert f"http://127.0.0.1:{home_port}" in command
    assert secret not in " ".join(command)
    assert doc["tunnel"] == "on"
    assert doc["tunnelAddress"] == PUBLIC
    assert doc["tunnelDown"] is False
    assert PUBLIC not in logs
    page = (Path(__file__).resolve().parents[1] / "editor-extension" / "inicio.html").read_text(encoding="utf-8")
    assert '"endereco-tunel",' in page and "readonly" in page.split("function campoCopia", 1)[1].split("function ", 1)[0]
    assert "Copiar endereço de fora" in page


def test_tunel_fechar_um_espaco_com_o_tunel_ligado(tmp_path: Path) -> None:
    from test_espacos import _close, _machine, _open_space, _space
    from test_guia import _SpacePort

    machine = _machine(tmp_path)
    acme = _space(machine, "workspace-acme", "ana", "acme-direct")
    fake = _Fake(PUBLIC)
    guide = _up(machine, fake)
    app = _open_space(machine, acme, _SpacePort("acme"))
    try:
        assert _section(guide, {"action": "tunnelOn"})["tunnelAddress"] == PUBLIC
        _close(app)
        doc = _section(guide)
        assert doc["tunnel"] == "on"
        assert doc["tunnelAddress"] == PUBLIC
        assert fake.closed == 0
        status, body = _home_get("127.0.0.1", fake.calls[0], "/pastas", guide.phone.secret or "")
        assert status == 200
        assert "workspace-acme" in body
    finally:
        _close(app)
        guide.stop()


def test_tunel_dois_espacos_pelo_tunel(tmp_path: Path) -> None:
    from test_espacos import _machine, _space
    from test_guia import _Spawns

    machine = _machine(tmp_path)
    acme = _space(machine, "workspace-acme", "ana", "acme-direct")
    orion = _space(machine, "workspace-orion", "bia", "orion-api")
    fake = _Fake(PUBLIC)
    spawns = _Spawns(machine)
    guide = _up(machine, fake, spawn=spawns)
    try:
        _section(guide, {"action": "tunnelOn"})
        # O cloudflared entrega em http://127.0.0.1:<porta que o abridor recebeu>.
        status, body = _home_get("127.0.0.1", fake.calls[0], "/pastas", guide.phone.secret or "")
        assert status == 200
        assert json.loads(body)["folders"] == [
            {"name": "workspace-acme", "path": acme.main.path},
            {"name": "workspace-orion", "path": orion.main.path},
        ]
        assert spawns.calls == []
    finally:
        guide.stop()


def test_tunnel_on_without_url_drops_address(tmp_path: Path) -> None:
    fake = _Fake(None)
    guide = _up(tmp_path, fake)
    try:
        doc = _section(guide, {"action": "tunnelOn"})
    finally:
        guide.stop()

    assert doc["tunnel"] == "off"
    assert doc["tunnelAddress"] == ""
    assert doc["tunnelDown"] is True
    assert doc["toast"] == {"text": "O túnel não ligou. O endereço de fora deixou de valer.", "error": True}


def test_tunnel_on_without_home_does_not_open(tmp_path: Path) -> None:
    fake = _Fake(PUBLIC)
    guide = _up(tmp_path, fake, home=("192.0.2.1", 9))
    try:
        assert guide.home is None
        doc = _section(guide, {"action": "tunnelOn"})
    finally:
        guide.stop()

    assert fake.calls == []
    assert doc["tunnel"] == "off"
    assert doc["tunnelDown"] is True


def test_drop_hides_url_and_keeps_home(tmp_path: Path) -> None:
    fake = _Fake(PUBLIC)
    guide = _up(tmp_path, fake)
    try:
        assert guide.home is not None
        _section(guide, {"action": "tunnelOn"})
        secret = guide.phone.secret or ""
        fake.drop()
        doc = _section(guide)
        home_status, home_body = _home_get(guide.home.host, guide.home.port, "/casa", secret)
        logs = json.dumps(guide.logs_document(), ensure_ascii=False)
    finally:
        guide.stop()

    assert doc["tunnel"] == "off"
    assert doc["tunnelDown"] is True
    assert PUBLIC not in json.dumps(doc)
    assert "O caminho de fora caiu." in logs
    assert home_status == 404
    assert home_body == "O computador não tem essa rota."


def test_home_log_omits_public_url(tmp_path: Path) -> None:
    fake = _Fake(PUBLIC)
    guide = _up(tmp_path, fake)
    try:
        assert guide.home is not None
        _section(guide, {"action": "tunnelOn"})
        _home_get(guide.home.host, guide.home.port, "/pastas", guide.phone.secret or "")
        logged = "\n".join(guide.home.log)
    finally:
        guide.stop()

    assert logged == "GET /pastas 200"
    assert PUBLIC not in logged


def test_app_tab_starts_off(tmp_path: Path) -> None:
    fake = _Fake(PUBLIC)
    guide = _up(tmp_path, fake)
    try:
        doc = _section(guide)
    finally:
        guide.stop()

    assert fake.calls == []
    assert doc["tunnel"] == "off"
    assert doc["tunnelAddress"] == ""
    assert doc["tunnelDown"] is False
    assert doc["cloudflared"] == "unknown"


def test_stop_closes_tunnel_and_both_listeners(tmp_path: Path) -> None:
    fake = _Fake(PUBLIC)
    guide = _up(tmp_path, fake)
    assert guide.home is not None
    _section(guide, {"action": "tunnelOn"})
    control = guide.control.port
    home_host, home_port = guide.home.host, guide.home.port
    guide.stop()

    assert fake.closed == 1
    with pytest.raises(OSError):
        socket.create_connection(("127.0.0.1", control), timeout=1)
    with pytest.raises(OSError):
        socket.create_connection((home_host, home_port), timeout=1)


class _Download:
    def __init__(self, payload: bytes) -> None:
        self.status = 200
        self._payload = payload

    def read(self) -> bytes:
        return self._payload

    def __enter__(self) -> "_Download":
        return self

    def __exit__(self, *_args: object) -> bool:
        return False


def test_check_finds_cloudflared_on_path(tmp_path: Path) -> None:
    guide = _up(tmp_path, _Fake(PUBLIC), locate=lambda: "/opt/cloudflared")
    try:
        app = _section(guide, {"action": "tunnelCheck"})
    finally:
        guide.stop()

    assert app["cloudflared"] == "present"
    assert "/opt/cloudflared" not in json.dumps(app)


def test_check_missing_offers_install_without_download(tmp_path: Path) -> None:
    calls: list[str] = []
    guide = _up(
        tmp_path,
        _Fake(PUBLIC),
        locate=lambda: None,
        install=lambda: calls.append("download"),
    )
    try:
        app = _section(guide, {"action": "tunnelCheck"})
        again = _section(guide)
    finally:
        guide.stop()

    assert app["cloudflared"] == "missing"
    assert app["cloudflaredAsk"] == "Instalar o cloudflared?"
    assert again["cloudflared"] == "missing"
    assert calls == []


def test_check_does_not_touch_domain(monkeypatch: pytest.MonkeyPatch) -> None:
    def refuse_socket(*_args: object, **_kwargs: object) -> None:
        raise AssertionError("o domínio abriu um socket")

    monkeypatch.setattr(socket, "socket", refuse_socket)
    process = Process()
    catalog = Catalog()
    gate = KeyGate()
    path = "/opt/cloudflared"
    Tunnel(lambda *_args: None, locate=lambda: path).check()

    assert path not in repr(process)
    assert path not in repr(catalog)
    assert path not in repr(gate)


def test_confirm_install_writes_executable(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    dest = tmp_path / "local" / "bin" / "cloudflared"
    seen: list[str] = []
    ran: list[object] = []
    monkeypatch.setattr(subprocess, "Popen", lambda *args, **_kwargs: ran.append(args))

    def urlopen(url: str, timeout: int = 0) -> _Download:
        seen.append(url)
        return _Download(b"elf-local")

    def install() -> str | None:
        return install_cloudflared(dest, machine="x86_64", urlopen=urlopen)

    def locate() -> str | None:
        return str(dest) if dest.is_file() else None

    guide = _up(tmp_path, _Fake(PUBLIC), locate=locate, install=install)
    try:
        _section(guide, {"action": "tunnelCheck"})
        _section(guide, {"action": "tunnelInstall"})
        doc = _settled(guide)
    finally:
        guide.stop()

    arm: list[str] = []
    install_cloudflared(
        tmp_path / "arm" / "cloudflared",
        machine="aarch64",
        urlopen=lambda url, timeout=0: arm.append(url) or _Download(b"elf-arm"),
    )

    assert dest.read_bytes() == b"elf-local"
    assert dest.stat().st_mode & 0o111
    assert seen == [RELEASE + "amd64"]
    assert arm == [RELEASE + "arm64"]
    assert ran == []
    assert doc["cloudflared"] == "present"


def test_install_failure_leaves_no_binary(tmp_path: Path) -> None:
    dest = tmp_path / "local" / "bin" / "cloudflared"

    def urlopen(_url: str, timeout: int = 0) -> _Download:
        raise OSError("sem rede")

    def install() -> str | None:
        return install_cloudflared(dest, machine="x86_64", urlopen=urlopen)

    guide = _up(tmp_path, _Fake(PUBLIC), locate=lambda: None, install=install)
    try:
        _section(guide, {"action": "tunnelCheck"})
        _section(guide, {"action": "tunnelInstall"})
        doc = _settled(guide)
    finally:
        guide.stop()

    assert not dest.exists()
    assert doc["cloudflared"] == "failed"


def test_install_unknown_arch_skips_download(tmp_path: Path) -> None:
    dest = tmp_path / "cloudflared"
    seen: list[str] = []

    def urlopen(url: str, timeout: int = 0) -> _Download:
        seen.append(url)
        raise AssertionError("download")

    def install() -> str | None:
        return install_cloudflared(dest, machine="i686", urlopen=urlopen)

    guide = _up(tmp_path, _Fake(PUBLIC), locate=lambda: None, install=install)
    try:
        _section(guide, {"action": "tunnelCheck"})
        _section(guide, {"action": "tunnelInstall"})
        doc = _settled(guide)
    finally:
        guide.stop()

    assert seen == []
    assert not dest.exists()
    assert doc["cloudflared"] == "failed"
