"""Cenários da pergunta da run no celular (change `skills-na-run`). SDK falso; sockets só em 127.0.0.1."""

from __future__ import annotations

import json
import threading
from pathlib import Path

import pytest
from conftest import CREDENTIAL, space_scope
from test_espacos import _close, _machine, _open_space, _space
from test_guia import _ask, _guide, _SpacePort
from workspace_agent.accounts.keys import KeyGate
from workspace_agent.agent.questions import SKIPPED
from workspace_agent.agent.runs import Runs
from workspace_agent.claude.extension_runs import ExtensionReadOnly
from workspace_agent.core.domain import Folder, KeyRecord, LocalRun
from workspace_agent.space.http import PhoneRoutes

BANK = {"prompt": "Qual banco?", "options": ["Postgres", "SQLite"], "multiple": False}
END = {"prompt": "O que rodar no fim?", "options": ["Testes", "Lint"], "multiple": True}
PATH = "/runs/agent-1/pergunta"


class _Port:
    def pull(self, _agent_id: str, _run_id: str) -> list[object]:
        return []


class _Journal:
    def __init__(self) -> None:
        self.notes: list[str] = []

    def record(self, text: str, **_parts: object) -> None:
        self.notes.append(text)


@pytest.fixture
def runs() -> Runs:
    made = Runs(space_scope(Folder("repo", "/tmp/repo"), account="pessoal"), KeyGate(KeyRecord("Ana", None)), lambda: "chave", lambda _path: True, _Port(), lambda: "auto")
    made.board.hold(LocalRun("agent-1", "run-1", "running", "repo", "pessoal"))
    made.tabs.focus[("repo", "pessoal")] = "agent-1"
    return made


def _post(runs: Runs, payload: dict[str, object], journal: object | None = None) -> tuple[int, str]:
    reply = PhoneRoutes(runs, journal).route("POST", PATH, json.dumps(payload).encode())  # type: ignore[arg-type]
    assert reply is not None
    return reply[0], reply[1]


def _get(runs: object, path: str = PATH) -> tuple[int, str]:
    reply = PhoneRoutes(runs).route("GET", path, b"")  # type: ignore[arg-type]
    assert reply is not None
    return reply[0], reply[1]


def test_pergunta_pendente(runs: Runs) -> None:
    pending = runs.questions.ask("agent-1", "Antes de seguir", [BANK])
    status, body = _get(runs)
    assert status == 200
    assert json.loads(body) == {"id": pending.id, "title": "Antes de seguir", "questions": [BANK]}


def test_sem_pergunta(runs: Runs) -> None:
    assert _get(runs) == (204, "")


def test_agente_desconhecido(runs: Runs) -> None:
    assert _get(runs, "/runs/agente-de-ninguem/pergunta") == (404, "Essa run não existe.")
    reply = PhoneRoutes(runs).route("POST", "/runs/agente-de-ninguem/pergunta", b"{}")
    assert reply is not None and reply[0] == 404


def test_a_pessoa_escolhe_uma_opcao(runs: Runs) -> None:
    pending = runs.questions.ask("agent-1", "", [BANK])
    got: list[str] = []
    waiting = threading.Thread(target=lambda: (pending.wait(5), got.append(pending.reply())))
    waiting.start()
    assert _post(runs, {"id": pending.id, "answers": ["SQLite"]})[0] == 200
    waiting.join(5)
    assert got == ["Qual banco?: SQLite"]
    assert _get(runs) == (204, "")


def test_varias_opcoes_vao_no_mesmo_texto(runs: Runs) -> None:
    pending = runs.questions.ask("agent-1", "", [BANK, END])
    assert _post(runs, {"id": pending.id, "answers": ["SQLite", "Testes, Lint"]})[0] == 200
    assert pending.reply() == "Qual banco?: SQLite\nO que rodar no fim?: Testes, Lint"


def test_pular(runs: Runs) -> None:
    pending = runs.questions.ask("agent-1", "", [BANK])
    assert _post(runs, {"id": pending.id, "skip": True})[0] == 200
    assert pending.done and pending.reply() == SKIPPED


def test_resposta_atrasada(runs: Runs) -> None:
    old = runs.questions.ask("agent-1", "", [BANK])
    assert _post(runs, {"id": old.id, "answers": ["SQLite"]})[0] == 200
    late = {"id": old.id, "answers": ["Postgres"]}
    assert _post(runs, late) == (409, "Essa pergunta já foi respondida.")
    fresh = runs.questions.ask("agent-1", "", [END])
    assert _post(runs, late)[0] == 409
    assert _post(runs, {"id": old.id, "skip": True})[0] == 409
    assert old.answers == ["SQLite"] and not fresh.done


@pytest.mark.parametrize("answers", [["SQLite"], ["SQLite", " "], ["SQLite", 3], ["a", "b", "c"], None, "SQLite"])
def test_resposta_incompleta(runs: Runs, answers: object) -> None:
    pending = runs.questions.ask("agent-1", "", [BANK, END])
    assert _post(runs, {"id": pending.id, "answers": answers})[0] == 400
    assert not pending.done
    assert _get(runs)[0] == 200


def test_editor_primeiro(runs: Runs) -> None:
    pending = runs.questions.ask("agent-1", "", [BANK])
    runs.editor_act({"action": "answer", "answers": ["Postgres"]})
    assert _post(runs, {"id": pending.id, "answers": ["SQLite"]})[0] == 409
    assert pending.answers == ["Postgres"]


def test_celular_primeiro(runs: Runs) -> None:
    pending = runs.questions.ask("agent-1", "", [BANK])
    assert runs.editor_document()["asking"] is True
    noted: list[str] = []
    runs.on_lines = noted.append
    assert _post(runs, {"id": pending.id, "answers": ["SQLite"]})[0] == 200
    document = runs.editor_document()
    assert document["asking"] is False
    assert "SQLite" in str(document["threadHtml"]) and "Respondida pelo celular" in str(document["threadHtml"])
    assert noted == ["agent-1"]


def test_log_sem_o_texto(runs: Runs) -> None:
    journal = _Journal()
    routes = PhoneRoutes(runs, journal)  # type: ignore[arg-type]
    pending = runs.questions.ask("agent-1", "Antes de seguir", [BANK])
    routes.route("GET", PATH, b"")
    _post(runs, {"id": pending.id, "answers": ["SQLite"]}, journal)
    pending = runs.questions.ask("agent-1", "", [BANK])
    _post(runs, {"id": pending.id, "skip": True}, journal)
    assert journal.notes == ["Pergunta respondida pelo celular.", "Pergunta pulada pelo celular."]


def test_espaco_com_extensao() -> None:
    space = ExtensionReadOnly(space_scope(Folder("orion", "/tmp/orion")), None)
    assert _get(space, "/runs/ext-1/pergunta") == (204, "")
    reply = PhoneRoutes(space).route("POST", "/runs/ext-1/pergunta", b'{"id": "pergunta-1", "skip": true}')
    assert reply is not None and reply[0] == 409


def test_guia_pergunta_pelo_agente_e_sem_segredo(tmp_path: Path) -> None:
    machine = _machine(tmp_path)
    orion = _space(machine, "workspace-orion", "bia", "orion-api")
    guide = _guide(machine)
    app = _open_space(machine, orion, _SpacePort("orion"))
    try:
        assert _ask(guide, "POST", "/runs", {"folder": "workspace-orion", "prompt": "x"})[0] == 201
        path = "/runs/orion-agent-1/pergunta"
        assert _ask(guide, "GET", path) == (204, "")
        questions = app.running.runs.questions
        pending = questions.ask("orion-agent-1", "", [BANK])
        status, body = _ask(guide, "GET", path)
        assert status == 200 and json.loads(body)["id"] == pending.id
        assert CREDENTIAL not in body and guide.phone.secret not in body
        answer = {"id": pending.id, "answers": ["SQLite"]}
        assert _ask(guide, "POST", path, answer, secret=None)[0] == 401
        assert _ask(guide, "POST", path, answer, secret="wsa_errado")[0] == 401
        assert not pending.done
        assert _ask(guide, "POST", path, answer)[0] == 200
        assert pending.answers == ["SQLite"]
        assert _ask(guide, "POST", path, answer) == (409, "Essa pergunta já foi respondida.")
    finally:
        _close(app)
        guide.stop()
