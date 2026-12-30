"""A data real de cada conversa e a limpeza das paradas há mais dias que o prazo."""

import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from workspace_agent.core import retention
from workspace_agent.core.copy_store import conversation_file, read_conversations, write_conversations
from workspace_agent.core.domain import RunBoard, RunLine
from workspace_agent.core.spaces import LOCK_FILE, SpaceLock, space_dir

NOW = datetime(2026, 12, 30, 12, tzinfo=timezone.utc)


def _ago(days: float) -> str:
    return (NOW - timedelta(days=days)).isoformat(timespec="seconds")


def _store(folder: Path, *records: dict) -> None:
    (folder / "conversations").mkdir(parents=True, exist_ok=True)
    rows = []
    for record in records:
        agent = record["agentId"]
        path = conversation_file(folder, agent)
        path.write_text(json.dumps({"agentId": agent, "thread": []}), encoding="utf-8")
        rows.append({"runId": "r", "status": "finished", "threadFile": path.name, **record})
    (folder / "conversations.json").write_text(json.dumps({"conversations": rows}), encoding="utf-8")


def _ids(folder: Path) -> list[object]:
    return [item["agentId"] for item in read_conversations(folder / "conversations.json", threads=False)]


def test_apaga_so_a_parada_ha_mais_que_o_prazo(tmp_path: Path) -> None:
    _store(
        tmp_path,
        {"agentId": "velha", "updatedAt": _ago(15.1)},
        {"agentId": "no-prazo", "updatedAt": _ago(14.9)},
        {"agentId": "rodando", "updatedAt": _ago(40), "status": "running"},
    )
    assert retention.has_old(tmp_path, 15, now=NOW, home=tmp_path)
    assert retention.tidy(tmp_path, 15, now=NOW, home=tmp_path) == 1
    assert _ids(tmp_path) == ["no-prazo", "rodando"]
    assert not conversation_file(tmp_path, "velha").exists()
    assert conversation_file(tmp_path, "no-prazo").exists()
    assert not retention.has_old(tmp_path, 15, now=NOW, home=tmp_path)


def test_sem_prazo_nada_e_apagado(tmp_path: Path) -> None:
    _store(tmp_path, {"agentId": "velha", "updatedAt": _ago(400)})
    assert retention.tidy(tmp_path, None, now=NOW, home=tmp_path) == 0
    assert _ids(tmp_path) == ["velha"]


@pytest.mark.parametrize("value", [None, 0, -1, "15", True, 99999])
def test_prazo_invalido_vale_desligado(tmp_path: Path, value: object) -> None:
    (tmp_path / "guia.json").write_text(json.dumps({"conversasDias": value}), encoding="utf-8")
    assert retention.retention_days(tmp_path) is None


def test_conversa_antiga_recebe_a_data_do_cursor(tmp_path: Path) -> None:
    _store(tmp_path, {"agentId": "a-1"}, {"agentId": "a-2"})
    log = tmp_path / ".cursor" / "projects" / "x" / "agent-transcripts" / "a-1" / "a-1.jsonl"
    log.parent.mkdir(parents=True)
    log.write_text("{}", encoding="utf-8")
    moment = (NOW - timedelta(days=5)).timestamp()
    os.utime(log, (moment, moment))
    retention.tidy(tmp_path, None, now=NOW, home=tmp_path)
    first, second = read_conversations(tmp_path / "conversations.json", threads=False)
    assert first["updatedAt"] == _ago(5)
    # Sem arquivo do Cursor, a data do fio.
    assert datetime.fromisoformat(str(second["updatedAt"])) > NOW - timedelta(days=5)


class _Runs:
    def __init__(self, board: RunBoard) -> None:
        self.board = board


def test_regravar_o_mesmo_fio_nao_muda_a_data(tmp_path: Path) -> None:
    board = RunBoard()
    item = board.record("a-1", "r-1", "finished", "Acme")
    item.lines.append(RunLine("user", "oi"))
    write_conversations(tmp_path, _Runs(board), "conta", ())
    index = tmp_path / "conversations.json"
    data = json.loads(index.read_text(encoding="utf-8"))
    assert data["conversations"][0]["updatedAt"]
    data["conversations"][0]["updatedAt"] = _ago(3)
    index.write_text(json.dumps(data), encoding="utf-8")
    thread = conversation_file(tmp_path, "a-1")
    os.utime(thread, (1000, 1000))
    # Uma subida nova: nenhum hash guardado.
    write_conversations(tmp_path, _Runs(board), "conta", (), None, {})
    assert read_conversations(index, threads=False)[0]["updatedAt"] == _ago(3)
    assert thread.stat().st_mtime == 1000
    item.lines.append(RunLine("assistant", "olá"))
    write_conversations(tmp_path, _Runs(board), "conta", (), None, {})
    assert read_conversations(index, threads=False)[0]["updatedAt"] != _ago(3)


def test_prazo_do_claude_preserva_o_resto(tmp_path: Path) -> None:
    path = tmp_path / "settings.json"
    path.write_text('{"model": "x"}', encoding="utf-8")
    assert retention.set_claude_days(tmp_path, 15)
    assert json.loads(path.read_text(encoding="utf-8")) == {"model": "x", "cleanupPeriodDays": 15}
    assert not retention.set_claude_days(tmp_path, 15)
    path.write_text("{quebrado", encoding="utf-8")
    assert not retention.set_claude_days(tmp_path, 15)
    assert path.read_text(encoding="utf-8") == "{quebrado"


def test_guia_limpa_o_espaco_fechado_e_pula_o_aberto(tmp_path: Path) -> None:
    from test_espacos import _machine, _space
    from test_guia import _guide

    machine = _machine(tmp_path)
    acme = _space(machine, "workspace-acme", "ana", "acme-direct")
    orion = _space(machine, "workspace-orion", "bia", "orion-api")
    (machine / "contas-claude" / "ana").mkdir(parents=True)
    for space in (acme, orion):
        _store(space_dir(machine, space.id), {"agentId": "velha", "updatedAt": "2020-01-01T00:00:00+00:00"})
    guide = _guide(machine)
    lock = SpaceLock(space_dir(machine, orion.id) / LOCK_FILE)
    try:
        assert guide.tidy_conversations() == 0
        guide.state.update(conversasDias=15)
        assert lock.acquire()
        assert guide.tidy_conversations() == 1
        assert _ids(space_dir(machine, acme.id)) == []
        assert _ids(space_dir(machine, orion.id)) == ["velha"]
        lock.release()
        assert guide.tidy_conversations() == 1
        settings = json.loads((machine / "contas-claude" / "ana" / "settings.json").read_text(encoding="utf-8"))
        assert settings == {"cleanupPeriodDays": 15}
    finally:
        lock.release()
        guide.stop()


def test_inicio_muda_o_prazo_e_pede_confirmacao(tmp_path: Path) -> None:
    from test_espacos import _machine, _space
    from test_guia import _guide

    machine = _machine(tmp_path)
    acme = _space(machine, "workspace-acme", "ana", "acme-direct")
    config = machine / "contas-claude" / "ana"
    config.mkdir(parents=True)
    fresh = datetime.now(timezone.utc) - timedelta(days=20)
    _store(
        space_dir(machine, acme.id),
        {"agentId": "velha", "updatedAt": "2020-01-01T00:00:00+00:00"},
        {"agentId": "de-20-dias", "updatedAt": fresh.isoformat()},
    )
    guide = _guide(machine)
    folder = space_dir(machine, acme.id)
    try:
        assert guide.celular_document()["retention"] == 0
        asked = guide.act({"action": "retention", "days": 30})
        assert asked["retentionAsk"] == {"days": 30, "count": 1}
        assert asked["retention"] == 0 and len(_ids(folder)) == 2
        done = guide.act({"action": "retention", "days": 30, "confirm": True})
        assert done["retention"] == 30 and "1 apagada agora." in done["toast"]["text"]
        assert _ids(folder) == ["de-20-dias"]
        # Aumentar o prazo não apaga nada: não pergunta.
        assert guide.act({"action": "retention", "days": 60})["retention"] == 60
        assert "retentionAsk" in guide.act({"action": "retention", "days": 15})
        for wrong in (1, -1, True, "15", None):
            assert guide.act({"action": "retention", "days": wrong})["retention"] == 60
        assert json.loads((config / "settings.json").read_text(encoding="utf-8")) == {"cleanupPeriodDays": 60}
        assert guide.act({"action": "retention", "days": 0})["retention"] == 0
        assert json.loads((config / "settings.json").read_text(encoding="utf-8")) == {}
        assert _ids(folder) == ["de-20-dias"]
    finally:
        guide.stop()


def test_desligar_mantem_o_prazo_que_a_pessoa_pos_no_claude(tmp_path: Path) -> None:
    (tmp_path / "settings.json").write_text('{"cleanupPeriodDays": 365}', encoding="utf-8")
    assert not retention.set_claude_days(tmp_path, None, 15)
    assert json.loads((tmp_path / "settings.json").read_text(encoding="utf-8")) == {"cleanupPeriodDays": 365}
