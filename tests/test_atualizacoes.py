"""Página Atualizações: o que está instalado, a busca no GitHub e a busca diária (`pagina-atualizacoes`)."""

from __future__ import annotations

import json
import urllib.error
from datetime import date, datetime
from pathlib import Path

import pytest

import telas
from test_espacos import _lobby, _machine
from test_guia import _guide, _raw
from workspace_agent.machine import updates
from workspace_agent.machine.guide import read_app_version
from workspace_agent.machine.updates import Updates
from workspace_agent.network.api_contract import app_version

ADDRESS = updates.DOWNLOADS + "v0.2.0/versao.json"
FILE = "workspace-agent-0.2.0-linux-x64.tar.gz"
REAL_FETCH = updates.fetch


def _release(**changes: object) -> dict[str, object]:
    found: dict[str, object] = {
        "tag_name": "v0.2.0",
        "body": "Notas <b>da</b> versão",
        "assets": [
            {"name": "versao.json", "browser_download_url": ADDRESS},
            {"name": FILE, "size": 310_000_000},
        ],
    }
    return {**found, **changes}


def _github(release=None, manifest: dict[str, object] | None = None, app: dict[str, object] | None = None):
    asked: list[str] = []
    file = manifest if manifest is not None else {"programa": "0.2.0", "editor": "1.152.0", "arquivo": FILE, "sha256": "a" * 64}

    def get(url: str) -> bytes:
        asked.append(url)
        return json.dumps({updates.LATEST: release or _release(), updates.APP_LATEST: app or {}}.get(url, file)).encode()

    get.asked = asked  # type: ignore[attr-defined]
    return get


def _copy(tmp_path: Path, program: str = "0.1.0", published: bool = True) -> Path:
    copy = tmp_path / "copia"
    (copy / "editor").mkdir(parents=True)
    (copy / "pyproject.toml").write_text(f'[project]\nversion = "{program}"\n', encoding="utf-8")
    (copy / "editor" / "VERSAO").write_text("1.151.1 abc\n", encoding="utf-8")
    if published:
        (copy / "versao.json").write_text(json.dumps({"programa": program, "editor": "1.151.1"}), encoding="utf-8")
    return copy


def _updates(tmp_path: Path, get=None, clock=lambda: 1_000_000.0, **copy: object) -> Updates:
    return Updates(tmp_path / "maquina", copy=_copy(tmp_path, **copy), get=get, clock=clock)  # type: ignore[arg-type]


def test_versao_nova_mostra_as_duas_e_as_notas(tmp_path: Path) -> None:
    found = _updates(tmp_path, _github())
    assert found.document()["status"] == "never"
    found.search()
    document = found.document()
    assert document["status"] == "new" and document["failure"] == "" and document["when"]
    assert (document["program"], document["editor"]) == ("0.1.0", "1.151.1")
    latest = document["latest"]
    assert (latest["version"], latest["editor"], latest["size"]) == ("0.2.0", "1.152.0", 310_000_000)
    assert latest["notes"] == "Notas <b>da</b> versão"


@pytest.mark.parametrize("program", ["0.2.0", "0.10.0"])
def test_a_mesma_ou_mais_nova_esta_em_dia(tmp_path: Path, program: str) -> None:
    found = _updates(tmp_path, _github(), program=program)
    found.search()
    assert found.document()["status"] == "current"


def test_sem_rede_nao_diz_em_dia_e_guarda_a_busca_que_deu_certo(tmp_path: Path) -> None:
    now = [1_000_000.0]
    good = _github()
    broken = [False]

    def get(url: str) -> bytes:
        if broken[0]:
            raise updates.SearchFailed(updates.OFFLINE)
        return good(url)

    found = _updates(tmp_path, get, clock=lambda: now[0], program="0.2.0")
    found.search()
    before = found.document()
    broken[0], now[0] = True, now[0] + 200_000
    found.search()
    after = found.document()
    assert after["status"] == "failed" and after["failure"] == updates.OFFLINE
    assert after["when"] == before["when"] and after["latest"] == before["latest"]


def test_copia_de_desenvolvimento_nunca_se_diz_atualizavel(tmp_path: Path) -> None:
    found = _updates(tmp_path, _github(), published=False)
    found.search()
    assert found.document()["status"] == "development"
    # Quem clona uma versão publicada continua a ter o git: também não é tocada.
    copy = tmp_path / "copia"
    (copy / "versao.json").write_text('{"programa": "0.1.0", "editor": "1.151.1"}', encoding="utf-8")
    assert found.document()["status"] == "new"
    (copy / ".git").mkdir()
    assert found.document()["status"] == "development"


def test_nada_publicado_nao_e_falha(tmp_path: Path) -> None:
    def get(_url: str) -> bytes:
        raise updates.NothingPublished

    found = _updates(tmp_path, get)
    found.search()
    document = found.document()
    assert document["status"] == "current" and document["latest"] is None and document["failure"] == ""


@pytest.mark.parametrize(
    ("release", "manifest"),
    [
        (_release(tag_name="ontem"), None),
        (_release(assets=[]), None),
        (_release(assets=[{"name": "versao.json", "browser_download_url": "https://exemplo.test/versao.json"}]), None),
        (None, {"programa": "0.3.0", "editor": "1.152.0", "arquivo": FILE, "sha256": "a" * 64}),
        (None, {"programa": "0.2.0", "editor": "1.152.0", "arquivo": "outro.tar.gz", "sha256": "a" * 64}),
        (None, {"programa": "0.2.0", "editor": "1.152.0", "arquivo": FILE, "sha256": "curto"}),
        (None, {"programa": "0.2.0", "editor": "", "arquivo": FILE}),
    ],
)
def test_versao_incompleta_ou_de_outro_lugar_e_recusada(tmp_path: Path, release, manifest) -> None:
    get = _github(release, manifest)
    found = _updates(tmp_path, get)
    found.search()
    document = found.document()
    assert document["status"] == "failed" and document["failure"] == updates.INCOMPLETE
    assert set(get.asked) <= {updates.LATEST, ADDRESS, updates.APP_LATEST}


def test_uma_busca_por_dia_e_so_se_estiver_ligada(tmp_path: Path) -> None:
    now = [1_000_000.0]
    found = _updates(tmp_path, _github(), clock=lambda: now[0])
    assert found.due()
    found.search()
    assert not found.due()
    now[0] += updates.CHECK_EVERY - 1
    assert not found.due()
    now[0] += 1
    assert found.due()
    assert found.act({"action": "updatesDaily", "on": False})["daily"] is False
    assert not found.due()
    # Só o botão procura.
    found.search()
    assert found.document()["status"] == "new" and found.document()["daily"] is False


def test_a_vigia_procura_quando_vence_e_para_com_o_inicio(tmp_path: Path) -> None:
    get = _github()
    found = _updates(tmp_path, get)
    waited: list[float] = []

    class Stop:
        def __init__(self) -> None:
            self.on = False

        def is_set(self) -> bool:
            return self.on

        def wait(self, seconds: float) -> None:
            waited.append(seconds)
            self.on = len(waited) == 3

    found._stop = Stop()  # type: ignore[assignment]
    found.watch()
    assert len(get.asked) == 3 and waited == [updates.WAKE_EVERY] * 3


def test_a_busca_nao_manda_dado_da_pessoa(monkeypatch: pytest.MonkeyPatch) -> None:
    sent = []

    def urlopen(request, timeout):
        sent.append(request)
        raise urllib.error.HTTPError(request.full_url, 404, "", {}, None)  # type: ignore[arg-type]

    monkeypatch.setattr("urllib.request.urlopen", urlopen)
    with pytest.raises(updates.NothingPublished):
        REAL_FETCH(updates.LATEST)
    request = sent[0]
    assert request.data is None and request.get_method() == "GET"
    assert {name.lower(): value for name, value in request.header_items()} == {
        "user-agent": "workspace-agent",
        "accept": "application/vnd.github+json, application/json",
    }


@pytest.mark.parametrize(("code", "text"), [(403, updates.BUSY), (429, updates.BUSY), (500, updates.OFFLINE)])
def test_recusa_do_github_tem_frase(monkeypatch: pytest.MonkeyPatch, code: int, text: str) -> None:
    def urlopen(request, timeout):
        raise urllib.error.HTTPError(request.full_url, code, "", {}, None)  # type: ignore[arg-type]

    monkeypatch.setattr("urllib.request.urlopen", urlopen)
    with pytest.raises(updates.SearchFailed, match=text):
        REAL_FETCH(updates.LATEST)


def test_a_data_da_busca_e_curta() -> None:
    moment = datetime(2026, 12, 30, 9, 12).timestamp()
    assert updates.when_text(moment, date(2026, 12, 30)) == "hoje, 09:12"
    assert updates.when_text(moment, date(2026, 12, 31)) == "ontem, 09:12"
    assert updates.when_text(moment, date(2027, 1, 5)) == "30/12/2026, 09:12"


def test_o_inicio_devolve_so_a_parte_das_atualizacoes(tmp_path: Path) -> None:
    machine = _machine(tmp_path)
    found = Updates(machine, copy=_copy(tmp_path), get=_github())
    lobby = _lobby(machine, updates=found)
    assert lobby.document()["pages"][-1] == "Atualizações"
    answer = lobby.apply({"action": "updates"})
    assert set(answer) == {"only", "updates"} and answer["only"] == "updates"
    assert lobby.apply({"action": "updatesDaily", "on": "não"})["updates"]["daily"] is True


def test_extensao_do_claude_por_espaco_so_quando_difere(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from types import SimpleNamespace

    versions = {"a": ["2.4.1", "2.10.0"], "b": ["2.10.0"], "c": [], "d": ["9.9.9"]}
    listed = [SimpleNamespace(id=i, name=i.upper(), provider="cursor" if i == "d" else "claude-extension") for i in versions]
    monkeypatch.setattr(updates.spaces, "list_spaces", lambda _root: listed)
    monkeypatch.setattr(updates, "installed_versions", lambda folder, *_names: versions[folder.parts[-3]])
    found = _updates(tmp_path)
    assert found.document()["claude"] == [{"label": "Instalada", "version": "2.10.0"}]
    versions["b"] = ["2.4.1"]
    assert found.document()["claude"] == [{"label": "A", "version": "2.10.0"}, {"label": "B", "version": "2.4.1"}]


def test_pagina_e_desenho_mostram_as_atualizacoes() -> None:
    page = telas.page("inicio")
    design = (Path(__file__).resolve().parents[1] / "docs" / "design" / "inicio.html").read_text(encoding="utf-8")
    for text in ("Procurar agora", "Procurar todo dia", "O que mudou", "Nada é instalado sem o seu clique."):
        assert text in page and text in design
    assert design.count('class="inicio-nav"') == design.count("<span>Atualizações</span") + design.count(
        'class="on">Atualizações</span'
    )
    # As notas vêm da rede: entram como texto.
    assert "esc(notes)" in page and "esc(found.failure)" in page


def test_a_pagina_mostra_a_versao_do_ultimo_app_a_conectar(tmp_path: Path) -> None:
    machine = _machine(tmp_path)
    lobby = _lobby(machine, updates=Updates(machine, copy=_copy(tmp_path), get=_github()))
    assert lobby.apply({"action": "updates"})["updates"]["app"] == ""
    guide = _guide(machine)

    def ask(agent: str, secret: str) -> int:
        header = f"Authorization: Bearer {secret}\r\nUser-Agent: {agent}\r\n"
        return _raw(guide.home.host, guide.home.port, "GET", "/v1/pastas", header)[0]

    try:
        # Sem o segredo, o que o pedido diz não vale.
        assert ask("cloud-agent/9.9.9", "wsa_errado") == 401 and read_app_version(machine) == ""
        assert ask("okhttp/4.12.0", guide.phone.secret) == 200 and read_app_version(machine) == ""
        assert ask("cloud-agent/0.1.0", guide.phone.secret) == 200
        assert lobby.apply({"action": "updates"})["updates"]["app"] == "0.1.0"
        assert ask("cloud-agent/0.2.0", guide.phone.secret) == 200
    finally:
        guide.stop()
    assert read_app_version(machine) == "0.2.0"


@pytest.mark.parametrize("agent", ["", "cloud-agent", "cloud-agent/1.2", "cloud-agent/<b>1</b>", "x cloud-agent/1.2.3"])
def test_so_a_forma_combinada_diz_a_versao_do_app(agent: str) -> None:
    assert app_version(agent) == "" and app_version("cloud-agent/1.2.3") == "1.2.3"


def test_o_celular_so_oferece_o_app_que_esta_publicado(tmp_path: Path) -> None:
    machine = _machine(tmp_path)
    app = {"tag_name": "v0.1.0", "assets": [{"name": updates.APP_FILE}]}
    found = Updates(machine, copy=_copy(tmp_path), get=_github(app={**app, "assets": []}))
    lobby = _lobby(machine, updates=found)
    found.search()
    assert lobby.document()["appVersion"] == ""
    found._get = _github(app=app)
    found.search()
    assert lobby.document()["appVersion"] == "0.1.0"

    def broken(url: str) -> bytes:
        if url == updates.APP_LATEST:
            raise updates.SearchFailed(updates.OFFLINE)
        return _github()(url)

    # O app não respondeu: a página do programa não vira falha, e o que já se sabia fica.
    found._get = broken
    found.search()
    assert lobby.document()["appVersion"] == "0.1.0" and found.document()["failure"] == ""

    def gone(url: str) -> bytes:
        if url == updates.APP_LATEST:
            raise updates.NothingPublished
        return _github()(url)

    found._get = gone
    found.search()
    assert lobby.document()["appVersion"] == ""


def test_o_qr_code_e_o_botao_levam_ao_mesmo_arquivo() -> None:
    page = telas.page("inicio")
    link = f"https://github.com/{updates.APP_REPO}/releases/latest/download/{updates.APP_FILE}"
    design = (Path(__file__).resolve().parents[1] / "docs" / "design" / "inicio.html").read_text(encoding="utf-8")
    drawing = page[page.index("const QR_DO_APP") :].split('stroke="#000" d="', 1)[1].split('"', 1)[0]
    assert link in page and drawing in design
