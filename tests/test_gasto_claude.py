"""Cenários de `claude-na-run`, tasks 2.4 a 2.7: Detalhes Claude, gasto das runs, chave Admin e gasto da organização.

Sem rede: a Anthropic é um `open_url` falso. As chaves são sempre de mentira.
"""

from __future__ import annotations

import io
import json
import subprocess
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

import pytest

from test_contas_claude import CLAUDE_KEY, CURSOR_KEY, _Anthropic, _Response, _accounts_raw, _claude_board, _folders, _lobby, _machine, _add_claude
from workspace_agent import claude_cost, claude_spend
from workspace_agent.claude_keys import confirm_admin_key
from workspace_agent.copy_store import _redact, account_key, read_accounts, secrets_in
from workspace_agent.editor_settings import ADMIN_NOT_ADMIN, CONSOLE_NOTE, ORG_NO_DATA, ORG_UNREAD
from workspace_agent.usage import PeriodCache

ADMIN_KEY = "sk-ant-admin01-chave-de-mentira-777777"
DEC = datetime(2026, 12, 19, 12, 0, tzinfo=timezone.utc)


class _Org:
    """`open_url` falso da API de uso e custo: uma resposta por endereço, e a lista dos pedidos."""

    def __init__(self, analytics: object = None, legacy: object = None, status: int = 200, analytics_status: int | None = None) -> None:
        self.analytics = analytics
        self.legacy = legacy
        self.status = status
        self.analytics_status = analytics_status
        self.requests: list[urllib.request.Request] = []

    def __call__(self, request: urllib.request.Request, timeout: float = 0) -> _Response:
        self.requests.append(request)
        legacy = "cost_report" in request.full_url
        code = self.status if legacy or self.analytics_status is None else self.analytics_status
        if code != 200:
            raise urllib.error.HTTPError(request.full_url, code, "erro", {}, io.BytesIO(b'{"error":{"message":"not available"}}'))  # type: ignore[arg-type]
        return _Response(200, self.legacy if legacy else self.analytics)


COST = {"data": [{"cost": {"currency": "USD", "amount": "1234.000000"}}], "has_more": False, "data_refreshed_at": "2026-12-16T06:00:00Z"}


def _board(tmp_path: Path, org: _Org | None = None, now_cache: bool = True):
    from workspace_agent.claude_keys import confirm_admin_key as confirm

    machine, board = _claude_board(tmp_path, _Anthropic())
    org = org or _Org(COST)
    board.confirm_admin = lambda key: confirm(key, open_url=org)
    board.org_cost = PeriodCache(board.admin_key_of, read=lambda key: claude_cost.read_org_cost(key, open_url=org), background=lambda work: work(), ttl=900.0)
    return machine, board, org


def _detail(board) -> dict[str, object]:
    shown = board._detail(board._public_accounts())
    assert shown is not None
    return shown


def _admin(board, key: str = ADMIN_KEY) -> str | None:
    from test_chave import _on

    return _on(board, {"action": "setAdminKey", "id": "pessoal", "key": key})


# 2.5 — gasto das runs da conta


def test_add_spend_e_puro() -> None:
    before = {"pessoal": {"2026-12": {"costUsd": 0.1, "input": 5, "output": 1, "cacheRead": 0, "cacheWrite": 0, "runs": 1}}}
    after = claude_spend.add_spend(before, "pessoal", "2026-12", cost_usd=0.25, input_tokens=10, output_tokens=2, cache_read=3, cache_write=4)
    assert before["pessoal"]["2026-12"]["runs"] == 1  # type: ignore[index]
    assert after["pessoal"]["2026-12"] == {"costUsd": 0.35, "input": 15, "output": 3, "cacheRead": 3, "cacheWrite": 4, "runs": 2}  # type: ignore[index]
    assert claude_spend.add_spend({}, "a", "2026-11", cost_usd=1)["a"]["2026-11"]["runs"] == 1  # type: ignore[index]


def test_gasto_soma_do_mes(tmp_path: Path) -> None:
    machine, board, _org = _board(tmp_path)
    claude_spend.record_spend(machine, "pessoal", cost_usd=0.10, input_tokens=120000, output_tokens=8000, cache_read=90000, cache_write=4000)
    claude_spend.record_spend(machine, "pessoal", cost_usd=0.25)
    month = claude_spend.month_key()
    stored = json.loads((machine / "claude-spend.json").read_text(encoding="utf-8"))
    assert stored["pessoal"][month]["costUsd"] == 0.35 and stored["pessoal"][month]["runs"] == 2
    runs = _detail(board)["claude"]["runs"]  # type: ignore[index]
    assert runs["cost"] == "US$ 0,35 (estimativa)"
    assert runs["tokens"] == "120 mil tokens de entrada · 8 mil de saída · 94 mil de cache"
    text = (machine / "claude-spend.json").read_text(encoding="utf-8")
    assert CLAUDE_KEY not in text and "pesquisa" not in text and str(tmp_path) not in text


def test_gasto_dois_espacos_mesma_conta(tmp_path: Path) -> None:
    machine, board, _org = _board(tmp_path)
    code = "import sys; from pathlib import Path; from workspace_agent import claude_spend as c; [c.record_spend(Path(sys.argv[1]), 'pessoal', cost_usd=0.10) for _ in range(1)]"
    workers = [subprocess.Popen([sys.executable, "-c", code, str(machine)]) for _ in range(2)]
    assert [worker.wait(timeout=60) for worker in workers] == [0, 0]
    entry = claude_spend.month_of(machine, "pessoal")
    assert entry is not None and entry["runs"] == 2 and entry["costUsd"] == pytest.approx(0.20)
    assert _detail(board)["claude"]["runs"]["cost"] == "US$ 0,20 (estimativa)"  # type: ignore[index]
    assert (machine / "claude-spend.lock").is_file()


def test_gasto_mes_sem_run(tmp_path: Path) -> None:
    machine, board, _org = _board(tmp_path)
    assert _detail(board)["claude"]["runs"]["text"] == "Nenhuma run Claude neste mês."  # type: ignore[index]
    # Só run de outro mês: o mês corrente continua vazio.
    claude_spend.record_spend(machine, "pessoal", cost_usd=1.0, now=datetime(2026, 11, 3, tzinfo=timezone.utc))
    assert claude_spend.month_of(machine, "pessoal", DEC) is None
    assert claude_spend.month_of(machine, "pessoal", datetime(2026, 11, 20, tzinfo=timezone.utc)) is not None


def test_gasto_run_cursor_nao_grava(tmp_path: Path) -> None:
    # A gravação só parte da porta Claude (task 3.9); aqui, conta e Detalhes do Cursor não tocam no arquivo.
    from test_chave import _fixed_board
    from workspace_agent.spaces import create_space

    machine = _machine(tmp_path)
    space, _error = create_space(machine, "Loja", "ana", _folders(tmp_path, "loja"))
    board = _fixed_board(machine, space, lambda _key: None)
    board._detail(board._public_accounts())
    assert not (machine / "claude-spend.json").exists()
    assert claude_spend.month_of(machine, "ana") is None


def test_apagar_tira_gasto(tmp_path: Path) -> None:
    from test_espacos import _create

    machine = _machine(tmp_path)
    lobby = _lobby(machine, _Anthropic())
    _add_claude(lobby)
    _create(lobby, "Pesquisa", "pessoal", _folders(tmp_path, "pesquisa"))
    claude_spend.record_spend(machine, "pessoal", cost_usd=0.10)
    claude_spend.record_spend(machine, "ana", cost_usd=0.5)
    lobby.apply({"action": "eraseSpace", "id": "pesquisa", "confirm": True})
    assert "pessoal" in claude_spend.read_spend(machine)  # apagar o espaço não mexe
    lobby.apply({"action": "eraseAccount", "id": "pessoal", "confirm": True})
    assert set(claude_spend.read_spend(machine)) == {"ana"}


def test_sair_deixa_o_gasto(tmp_path: Path) -> None:
    from workspace_agent.copy_store import sign_out

    machine = _machine(tmp_path)
    lobby = _lobby(machine, _Anthropic())
    _add_claude(lobby)
    claude_spend.record_spend(machine, "pessoal", cost_usd=0.10)
    sign_out(machine, "pessoal")
    assert "pessoal" in claude_spend.read_spend(machine)


# 2.4 — Detalhes do espaço Claude


def test_detalhes_claude_sem_consumo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    machine, board, _org = _board(tmp_path)
    board.usage = lambda _account: pytest.fail("a conta Claude não lê o consumo do Cursor")  # type: ignore[assignment]
    board.open_url = lambda *_a: pytest.fail("Detalhes não abre navegador")  # type: ignore[assignment]
    board.confirm_admin = lambda _key: pytest.fail("Detalhes não confere chave")  # type: ignore[assignment]
    board.org_cost = lambda _account: pytest.fail("sem chave Admin nada é pedido")  # type: ignore[assignment]
    claude_spend.record_spend(machine, "pessoal", cost_usd=0.35)
    shown = _detail(board)
    claude = shown["claude"]
    assert claude["runs"]["cost"] == "US$ 0,35 (estimativa)" and claude["org"] is None  # type: ignore[index]
    assert claude["admin"]["present"] is False  # type: ignore[index]
    assert claude["console"]["text"] == CONSOLE_NOTE and claude["console"]["href"] == "https://platform.claude.com/"  # type: ignore[index]
    assert shown["provider"] == "claude"
    usage = shown["usage"]
    assert not any(field in usage for field in ("plan", "auto", "other", "renews", "resets"))  # type: ignore[operator]
    document = json.dumps(board._space_document(board._public_accounts(), {"fileIcon": "None"}, (), None))  # type: ignore[arg-type]
    assert CLAUDE_KEY not in document


def test_detalhes_claude_sem_relogar(tmp_path: Path) -> None:
    _machine_dir, board, _org = _board(tmp_path)
    shown = _detail(board)
    assert shown["fixed"] is True
    page = (Path(__file__).parents[1] / "editor-extension" / "configuracoes.html").read_text(encoding="utf-8")
    start = page.index("function fichaClaude")
    body = page[start : page.index("function ficha(detail)", start)]
    for forbidden in ("Relogar", "relogin", "signOut", "erase", "Apagar", "Sair"):
        assert forbidden not in body
    assert "Adicionar chave Admin" in body and "removeAdminKey" in body


# 2.6 — chave Admin


def test_chave_admin_aceita(tmp_path: Path) -> None:
    machine, board, org = _board(tmp_path)
    assert _admin(board) is None
    record = next(item for item in read_accounts(machine / "accounts.json")["accounts"] if item["id"] == "pessoal")  # type: ignore[index]
    assert record["adminKey"] == ADMIN_KEY and record["key"] == CLAUDE_KEY
    assert (machine / "accounts.json").stat().st_mode & 0o777 == 0o600
    assert json.loads((machine / "accounts.json").read_text(encoding="utf-8")).get("key") != ADMIN_KEY
    request = org.requests[0]
    assert request.full_url.startswith("https://api.anthropic.com/v1/organizations/analytics/cost?starting_at=")
    assert request.get_header("X-api-key") == ADMIN_KEY and request.get_header("Anthropic-beta") == "analytics-usage-cost-2026-08-24"
    shown = _detail(board)
    assert shown["claude"]["admin"]["present"] is True  # type: ignore[index]
    # A resposta da conferência já é o primeiro valor: só um pedido.
    assert shown["claude"]["org"]["cost"] == "US$ 12,34 (antes dos créditos)"  # type: ignore[index]
    assert len(org.requests) == 1
    assert ADMIN_KEY not in json.dumps(board._space_document(board._public_accounts(), {"fileIcon": "None"}, (), None))  # type: ignore[arg-type]
    # Trocar confere a nova antes de substituir.
    assert _admin(board, ADMIN_KEY + "x") is None
    assert board.admin_key_of("pessoal") == ADMIN_KEY + "x"


@pytest.mark.parametrize("status", [401, 403])
def test_chave_comum_no_campo_admin(tmp_path: Path, status: int) -> None:
    machine, board, _org = _board(tmp_path, _Org(COST, analytics_status=status))
    before = _accounts_raw(machine)
    assert _admin(board, CLAUDE_KEY) == "rejected"
    assert _accounts_raw(machine) == before
    assert board.admin_notice == ADMIN_NOT_ADMIN == "Essa chave não é de administrador da organização."
    assert _detail(board)["claude"]["admin"]["notice"] == ADMIN_NOT_ADMIN  # type: ignore[index]


def test_chave_admin_sem_rede(tmp_path: Path) -> None:
    machine, board, _org = _board(tmp_path)
    before = _accounts_raw(machine)

    def offline(_request: object, timeout: float = 0) -> object:
        raise urllib.error.URLError("sem rede")

    board.confirm_admin = lambda key: confirm_admin_key(key, open_url=offline)
    assert _admin(board) == "offline"
    assert _accounts_raw(machine) == before
    assert "conferir" in board.admin_notice


def test_retirar_chave_admin(tmp_path: Path) -> None:
    from test_chave import _on

    machine, board, _org = _board(tmp_path)
    _admin(board)
    assert _detail(board)["claude"]["org"] is not None  # type: ignore[index]
    assert _on(board, {"action": "removeAdminKey", "id": "pessoal"}) is None
    assert account_key(machine / "accounts.json", "pessoal") == CLAUDE_KEY
    assert board.admin_key_of("pessoal") == ""
    shown = _detail(board)["claude"]  # type: ignore[index]
    assert shown["org"] is None and shown["admin"]["present"] is False
    assert ADMIN_KEY not in (machine / "accounts.json").read_text(encoding="utf-8")


def test_apagar_conta_leva_a_chave_admin(tmp_path: Path) -> None:
    from workspace_agent.copy_store import forget_account

    machine, board, _org = _board(tmp_path)
    _admin(board)
    forget_account(machine, "pessoal")
    assert ADMIN_KEY not in (machine / "accounts.json").read_text(encoding="utf-8")


def test_logs_escondem_chave_admin(tmp_path: Path) -> None:
    machine, board, _org = _board(tmp_path)
    _admin(board)
    hidden = secrets_in(machine / "accounts.json")
    assert ADMIN_KEY in hidden and CLAUDE_KEY in hidden
    assert ADMIN_KEY not in _redact(f"falha com {ADMIN_KEY} no pedido", hidden)


def test_admin_so_em_conta_claude(tmp_path: Path) -> None:
    from test_chave import _fixed_board
    from test_chave import _on
    from workspace_agent.spaces import create_space

    machine = _machine(tmp_path)
    space, _error = create_space(machine, "Loja", "ana", _folders(tmp_path, "loja"))
    board = _fixed_board(machine, space, lambda _key: None)
    board.confirm_admin = lambda _key: pytest.fail("conta Cursor não tem chave Admin")  # type: ignore[assignment]
    assert _on(board, {"action": "setAdminKey", "id": "ana", "key": ADMIN_KEY}) == "unavailable"
    assert account_key(machine / "accounts.json", "ana") == CURSOR_KEY


# 2.7 — gasto da organização


def test_gasto_organizacao_lido(tmp_path: Path) -> None:
    org = _Org({"data": [{"cost": {"amount": "1234"}}], "data_refreshed_at": "2026-12-16T06:00:00Z"})
    value = claude_cost.read_org_cost(ADMIN_KEY, open_url=org, now=DEC)
    assert value == {"usd": "12.34", "refreshed": "2026-12-16T06:00:00Z"}
    assert "starting_at=2026-12-01T00%3A00%3A00Z" in org.requests[0].full_url
    assert "group_by" not in org.requests[0].full_url and "time_bucket_width" not in org.requests[0].full_url
    _machine_dir, board, _o = _board(tmp_path, org)
    _admin(board)
    shown = _detail(board)["claude"]["org"]  # type: ignore[index]
    assert shown["cost"] == "US$ 12,34 (antes dos créditos)" and shown["updated"] == "Atualizado até 16 de dezembro, 06:00 UTC"


def test_gasto_organizacao_sem_dados(tmp_path: Path) -> None:
    org = _Org({"data": [], "has_more": False, "data_refreshed_at": None})
    assert claude_cost.read_org_cost(ADMIN_KEY, open_url=org, now=DEC) == {"empty": True}
    _machine_dir, board, _o = _board(tmp_path, org)
    _admin(board)
    assert _detail(board)["claude"]["org"]["text"] == ORG_NO_DATA  # type: ignore[index]


def test_gasto_organizacao_cache(tmp_path: Path) -> None:
    org = _Org(COST)
    clock = {"now": 1000.0}
    import workspace_agent.usage as usage

    original = usage.time.monotonic
    usage.time.monotonic = lambda: clock["now"]  # type: ignore[method-assign]
    try:
        cache = PeriodCache(lambda _a: ADMIN_KEY, read=lambda key: claude_cost.read_org_cost(key, open_url=org), background=lambda work: work(), ttl=900.0)
        assert cache("pessoal") is not None and cache("pessoal") is not None
        assert len(org.requests) == 1
        clock["now"] += 901
        cache("pessoal")
        assert len(org.requests) == 2
    finally:
        usage.time.monotonic = original  # type: ignore[method-assign]


def test_gasto_organizacao_falha_nao_fica_guardada_por_15_minutos(tmp_path: Path) -> None:
    clock = {"now": 1000.0}
    answers: list[dict[str, object] | None] = [None, {"usd": "1.00"}]
    calls: list[str] = []
    import workspace_agent.usage as usage

    def read(key: str) -> dict[str, object] | None:
        calls.append(key)
        return answers.pop(0)

    original = usage.time.monotonic
    usage.time.monotonic = lambda: clock["now"]  # type: ignore[method-assign]
    try:
        cache = PeriodCache(lambda _a: ADMIN_KEY, read=read, background=lambda work: work(), ttl=900.0)
        assert cache("pessoal") is None
        clock["now"] += 30
        assert cache("pessoal") is None
        assert len(calls) == 1
        # Depois de 60 s a falha é lida de novo; o acerto vale os 900 s.
        clock["now"] += 31
        assert cache("pessoal") == {"usd": "1.00"}
        assert len(calls) == 2
        clock["now"] += 800
        assert cache("pessoal") == {"usd": "1.00"}
        assert len(calls) == 2
    finally:
        usage.time.monotonic = original  # type: ignore[method-assign]


def test_gasto_organizacao_relatorio_antigo(tmp_path: Path) -> None:
    legacy = {"data": [{"starting_at": "2026-12-01T00:00:00Z", "ending_at": "2026-12-02T00:00:00Z", "results": [{"amount": "100.5"}, {"amount": "50"}]}]}
    org = _Org(analytics_status=404, legacy=legacy)
    value = claude_cost.read_org_cost(ADMIN_KEY, open_url=org, now=DEC)
    assert [r.full_url.split("?")[0] for r in org.requests] == [
        "https://api.anthropic.com/v1/organizations/analytics/cost",
        "https://api.anthropic.com/v1/organizations/cost_report",
    ]
    assert value == {"usd": "1.50", "refreshed": "2026-12-02T00:00:00Z", "legacy": True}
    assert "anthropic-beta" not in {k.lower() for k in org.requests[1].headers}


def test_gasto_organizacao_falha(tmp_path: Path) -> None:
    org = _Org(COST, analytics_status=500)
    assert claude_cost.read_org_cost(ADMIN_KEY, open_url=org, now=DEC) is None
    _machine_dir, board, _o = _board(tmp_path, _Org(COST))
    _admin(board)
    board.org_cost = PeriodCache(board.admin_key_of, read=lambda key: claude_cost.read_org_cost(key, open_url=org), background=lambda work: work(), ttl=900.0)
    shown = _detail(board)["claude"]["org"]  # type: ignore[index]
    assert shown["text"] == ORG_UNREAD == "Não foi possível ler o gasto da organização."
    notes: list[str] = []
    board.note = lambda text, _part, _error: notes.append(text)
    assert not any(ADMIN_KEY in text or "not available" in text for text in notes)
    assert ADMIN_KEY not in json.dumps(shown)
