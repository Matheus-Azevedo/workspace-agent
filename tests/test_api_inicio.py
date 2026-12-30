"""Página API do Início: o que o guia conta dos pedidos do celular, sem corpo, segredo nem id."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

import telas
from test_espacos import _close, _dirs, _done_port, _machine, _open_space, _space
from test_guia import _ask, _guide, _raw
from workspace_agent.core.copy_store import put_extension_account
from workspace_agent.core.spaces import create_space
from workspace_agent.network.api_log import (
    GROUPS,
    LIMIT,
    ORIGIN_CABLE,
    ORIGIN_TEST,
    ORIGIN_TUNNEL,
    ORIGIN_WIFI,
    ORIGIN_WIFI_PLAIN,
    ROUTES,
    UNKNOWN_ROUTE,
    ApiLog,
    origin_of,
    route_of,
)
from workspace_agent.machine.guide import GuideLink

ROOT = Path(__file__).resolve().parents[1]


def _entries(guide) -> list[dict[str, object]]:
    return guide.api_document()["entries"]


def test_toda_rota_da_tabela_e_atendida_pelo_guia(tmp_path: Path) -> None:
    guide = _guide(_machine(tmp_path))
    try:
        for item in ROUTES:
            path = item.template.replace("{conversa}", "a1").replace("{run}", "r1")
            assert route_of(item.method, path) is item
            assert guide.routes.route(item.method, path, b"") is not None, item
        assert guide.routes.route("GET", "/outra", b"") is None
        assert route_of("GET", "/outra") is None
        assert route_of("GET", "/pastas\n") is None
    finally:
        guide.stop()


def test_lista_mascara_ids_e_nao_guarda_corpo_nem_segredo(tmp_path: Path) -> None:
    machine = _machine(tmp_path)
    _space(machine, "pessoal", "ana", "loja")
    guide = _guide(machine)
    secret = guide.phone.secret
    try:
        assert _ask(guide, "GET", "/pastas")[0] == 200
        assert _ask(guide, "POST", "/runs/agente-sigiloso", {"prompt": "texto-do-pedido"})[0] == 404
        assert _ask(guide, "POST", "/runs", {"folder": "nome-inventado", "prompt": "texto-do-pedido"})[0] == 404
        assert _ask(guide, "GET", f"/{secret}/caminho-solto")[0] == 404
        assert _ask(guide, "GET", "/pastas", secret="segredo-errado")[0] == 401
        document = guide.api_document()
        rows = document["entries"]
        assert [(row["method"], row["route"], row["status"], row["failed"]) for row in rows] == [
            ("GET", "/pastas", 401, True),
            ("GET", UNKNOWN_ROUTE, 404, True),
            ("POST", "/runs", 404, True),
            ("POST", "/runs/{conversa}", 404, True),
            ("GET", "/pastas", 200, False),
        ]
        assert rows[4]["space"] == "todos" and rows[4]["reason"] == ""
        assert rows[2]["space"] == "" and rows[2]["reason"]
        assert document["total"] == 5 and document["failures"] == 4
        # A recusa de segredo não vira o «Último» da rota.
        status = {(item["method"], item["route"]): item["status"] for item in document["routes"]}
        assert status[("GET", "/pastas")] == 200 and status[("GET", "/conversas")] is None
        text = json.dumps(document, ensure_ascii=False)
        for hidden in (secret, "segredo-errado", "agente-sigiloso", "texto-do-pedido", "nome-inventado", "caminho-solto"):
            assert hidden not in text
    finally:
        guide.stop()


def test_defeito_no_registro_nao_muda_a_resposta(tmp_path: Path) -> None:
    guide = _guide(_machine(tmp_path))
    try:

        def broken(*_args: object) -> str:
            raise RuntimeError("defeito")

        guide.home.space_label = broken
        assert _ask(guide, "GET", "/pastas")[0] == 200
    finally:
        guide.stop()


def test_204_de_rota_conhecida_nao_e_falha_e_diz_o_espaco(tmp_path: Path) -> None:
    machine = _machine(tmp_path)
    space = _space(machine, "pessoal", "ana", "loja")
    guide = _guide(machine)
    try:
        guide.routes._agents["a1"] = space.id
        guide.home.router = lambda *_args: (204, "", "text/plain; charset=utf-8")
        assert _ask(guide, "GET", "/runs/a1/pergunta")[0] == 204
        row = _entries(guide)[0]
        assert (row["status"], row["failed"], row["reason"], row["space"]) == (204, False, "", "pessoal")
    finally:
        guide.stop()


def test_consulta_repetida_vira_uma_linha_e_envio_nao() -> None:
    log = ApiLog()
    for _ in range(5):
        log.record("GET", "/runs/a/r", 200, 3, ORIGIN_WIFI, "pessoal")
        log.record("GET", "/runs/a/pergunta", 200, 2, ORIGIN_WIFI, "pessoal")
    log.record("POST", "/runs/a", 201, 9, ORIGIN_WIFI, "pessoal")
    log.record("POST", "/runs/a", 201, 9, ORIGIN_WIFI, "pessoal")
    log.record("GET", "/runs/a/r", 200, 7, ORIGIN_WIFI, "pessoal")
    log.record("GET", "/runs/a/r", 200, 7, ORIGIN_CABLE, "pessoal")
    rows = log.document()["entries"]
    assert [(row["method"], row["count"], row["origin"]) for row in rows] == [
        ("GET", 1, ORIGIN_CABLE),
        ("GET", 6, ORIGIN_WIFI),
        ("POST", 1, ORIGIN_WIFI),
        ("POST", 1, ORIGIN_WIFI),
        ("GET", 5, ORIGIN_WIFI),
    ]
    assert len({row["seq"] for row in rows}) == 5
    assert log.document()["total"] == 14


def test_limite_limpar_e_motivo_curto() -> None:
    log = ApiLog()
    for _ in range(LIMIT + 20):
        log.record("POST", "/runs", 502, 1, ORIGIN_WIFI, "", "linha um\nlinha dois " + "x" * 500)
    document = log.document()
    assert len(document["entries"]) == LIMIT
    reason = document["entries"][0]["reason"]
    assert reason.startswith("linha um linha dois") and len(reason) == 200
    log.clear()
    document = log.document()
    assert document["entries"] == []
    assert document["total"] == document["failures"] == LIMIT + 20
    assert document["last"]["route"] == "/runs"


def test_origem() -> None:
    assert origin_of("192.168.0.7", {}) == ORIGIN_WIFI_PLAIN
    assert origin_of("192.168.0.7", {"Cf-Ray": "x"}, secure=True) == ORIGIN_WIFI
    assert origin_of("127.0.0.1", {}) == ORIGIN_CABLE
    assert origin_of("127.0.0.1", {"Cf-Ray": "x"}) == ORIGIN_TUNNEL


def test_testar_so_consulta_e_nao_sobe_espaco(tmp_path: Path) -> None:
    from test_guia import _Spawns

    machine = _machine(tmp_path)
    _space(machine, "pessoal", "ana", "loja")
    spawns: list[str] = []

    class Counted(_Spawns):
        def __call__(self, space_id: str, *args: object, **kwargs: object) -> object:
            spawns.append(space_id)
            return super().__call__(space_id, *args, **kwargs)

    guide = _guide(machine, Counted(machine))
    try:
        toast = guide.api_act({"action": "apiTest"})["toast"]
        assert toast["error"] is False and toast["text"].startswith("GET /pastas respondeu 200")
        assert _entries(guide)[0]["origin"] == ORIGIN_TEST
        assert guide.api_act({"action": "apiTest", "route": "/conversas"})["toast"]["error"] is False
        for route in ("/runs", "/runs/{conversa}/{run}", "/outra", 3, "/modelos", "/comandos"):
            before = guide.api_document()["total"]
            answer = guide.api_act({"action": "apiTest", "route": route})
            if route == 3:
                assert answer["toast"]["error"] is False
                continue
            assert answer["toast"]["error"] is True
            assert answer["total"] == before
        assert spawns == []
        # O valor do cabeçalho é do guia: outro valor não se passa por teste.
        header = f"Authorization: Bearer {guide.phone.secret}\r\nX-Workspace-Agent-Teste: sim\r\n"
        assert _raw(guide.home.host, guide.home.port, "GET", "/pastas", header)[0] == 200
        assert _entries(guide)[0]["origin"] == ORIGIN_CABLE
    finally:
        guide.stop()


def test_testar_comandos_com_o_espaco_aberto(tmp_path: Path) -> None:
    machine = _machine(tmp_path)
    space = _space(machine, "pessoal", "ana", "loja")
    app = _open_space(machine, space, _done_port())
    guide = _guide(machine)
    try:
        toast = guide.api_act({"action": "apiTest", "route": "/comandos"})["toast"]
        assert toast["error"] is False, toast
        assert _entries(guide)[0]["space"] == "pessoal"
    finally:
        guide.stop()
        _close(app)


def test_controle_do_guia_pede_credencial(tmp_path: Path) -> None:
    machine = _machine(tmp_path)
    guide = _guide(machine)
    try:
        port = guide.control.port
        assert _raw("127.0.0.1", port, "GET", "/guia/api")[0] == 401
        assert _raw("127.0.0.1", port, "POST", "/guia/api")[0] == 401
        # O segredo do celular não abre o controle, e a escuta do celular não tem esta rota.
        phone = f"Authorization: Bearer {guide.phone.secret}\r\n"
        assert _raw("127.0.0.1", port, "GET", "/guia/api", phone)[0] == 401
        assert _ask(guide, "GET", "/guia/api")[0] == 404
        link = GuideLink(machine)
        assert link.api()["guide"] is True
        assert link.api_act({"action": "apiClear"})["entries"] == []
    finally:
        guide.stop()


@pytest.mark.parametrize(("alive", "old"), [(True, True), (False, False)])
def test_inicio_sem_guia_ou_com_guia_antigo(tmp_path: Path, alive: bool, old: bool) -> None:
    from workspace_agent.machine.lobby import Lobby

    class Link:
        def api(self) -> None:
            return None

        def api_act(self, _action: object) -> None:
            return None

        def document(self) -> dict[str, object] | None:
            return {"guide": True} if alive else None

    lobby = Lobby.__new__(Lobby)
    lobby.guide = Link()  # type: ignore[assignment]
    for action in ("api", "apiClear", "apiTest"):
        answer = lobby._api({"action": action})
        assert answer["only"] == "api"
        assert answer["api"]["guide"] is False and answer["api"]["old"] is old
        assert answer["api"]["text"]


def test_pagina_e_desenho_mostram_a_api() -> None:
    page = telas.page("inicio")
    design = (ROOT / "docs" / "design" / "inicio.html").read_text(encoding="utf-8")
    for text in ("Pedidos recentes", "O que faz", "Limpar lista", "Testar conexão", "Desde que o guia subiu"):
        assert text in page and text in design
    for item in ROUTES:
        assert item.template in design and item.label in design
    assert design.count('class="inicio-nav"') == design.count("<span>API</span") + design.count('class="on">API</span')
    for group in GROUPS:
        assert f"<span>{group}</span" in design
    assert design.count('class="api-grupo"') == len(GROUPS) and 'class="api-grupo"' in page
    assert "document.hidden" in page


def test_rotas_saem_agrupadas_com_os_agentes() -> None:
    routes = ApiLog().document()["routes"]
    assert len(routes) == len(ROUTES)
    seen = list(dict.fromkeys(item["group"] for item in routes))
    assert seen == list(GROUPS)
    # Cada grupo aparece uma vez só, sem voltar depois.
    assert [item["group"] for item in routes] == sorted((item["group"] for item in routes), key=seen.index)
    agents = {item["route"]: item["agents"] for item in routes}
    assert agents["/runs"] == ["Cursor", "Claude"]
    assert agents["/runs/{conversa}/permissao"] == ["Claude"]
    assert agents["/modelos"] == agents["/comandos"] == ["Cursor"]


def test_pedido_diz_o_agente_do_espaco(tmp_path: Path) -> None:
    machine = _machine(tmp_path)
    _space(machine, "pessoal", "ana", "loja")
    put_extension_account(machine / "accounts.json", "empresa", "Empresa", "contas-claude/empresa")
    space, error = create_space(machine, "estudos", "empresa", _dirs(machine, "estudos"), provider="claude-extension")
    assert space is not None, error
    guide = _guide(machine)
    try:
        for name in ("pessoal", "estudos", "todos", "apagado", ""):
            guide.api.record("GET", "/runs/a/r", 200, 1, ORIGIN_WIFI, name)
        assert {row["space"]: row["agent"] for row in _entries(guide)} == {"pessoal": "Cursor", "estudos": "Claude", "todos": "", "apagado": "", "": ""}
    finally:
        guide.stop()


def test_a_api_cabe_na_janela_e_as_listas_rolam() -> None:
    page = telas.page("inicio")
    design = (ROOT / "docs" / "design" / "inicio.html").read_text(encoding="utf-8")
    assert ".inicio-body:has(.api-duas) {" in page
    assert page.count('<div class="api-rola">') == design.count('<div class="api-rola">') == 2
    assert page.index("const volta = rolagemApi();") < page.index("corpo.innerHTML = html;") < page.index("volta();")
