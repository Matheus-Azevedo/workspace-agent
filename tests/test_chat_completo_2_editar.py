"""Change `chat-completo`, Fase 2-F (tasks 2.8, 2.9, 2.10, 2.11, 2.13, 2.18): editar uma mensagem e reenviar.

Sem rede e sem SDK de verdade. Os testes só de `Runs` usam a porta em Python puro (`_EditPort`); os de prazo, falha e
transcrição no SDK rodam a porta de verdade (`SdkPort`) sobre o SDK falso (`fake_sdk`). O espaço Claude recusa a ação
(tasks 2.14 e 2.15 abertas) e o teste confere que o fio não é tocado.
"""

from __future__ import annotations

import json
import threading
import time
from collections.abc import Iterator
from pathlib import Path

import fake_sdk
import pytest
from fake_ports import SummarizeMixin, port_with

from conftest import space_scope
from test_chat import _hold, _ResumePort, _runs
from test_chat_confiavel import KEY, WORKSPACE, _settle
from workspace_agent import runs as runs_module
from workspace_agent import sdk_run
from workspace_agent.copy_store import read_conversations, write_conversations
from workspace_agent.domain import Folder, KeyGate, KeyRecord, LocalRun, RunBoard, RunLine
from workspace_agent.runs import (
    CANCELLING,
    EDIT_CHANGED,
    EDIT_CLAUDE,
    EDIT_RUNNING,
    EDIT_SUMMARIZING,
    MESSAGES,
    QUEUE_DROPPED_MARK,
    SEED_HEAD,
    SEED_NOTICE,
    SEED_TAIL,
    SENDING,
    Opened,
    Runs,
    seed_prompt,
)
from workspace_agent.sdk_run import SdkPort

PAIRS = (
    ("primeira pergunta", "primeira resposta"),
    ("segunda pergunta", "segunda resposta"),
    ("terceira pergunta", "terceira resposta"),
    ("quarta pergunta", "quarta resposta"),
)


class _EditPort(_ResumePort):
    """Porta em Python puro com `open` que registra o pedido (com o prompt semeado) e abre um agente novo por chamada."""

    def __init__(self) -> None:
        super().__init__()
        self.open_error: BaseException | None = None
        self.open_gate: threading.Event | None = None
        self.opening = threading.Event()
        self.on_open = None
        self.minted = 0

    def open(self, request):  # type: ignore[no-untyped-def]
        self.opened.append(request)
        self.opening.set()
        if self.on_open is not None:
            self.on_open()
        if self.open_gate is not None:
            self.open_gate.wait(5)
        if self.open_error is not None:
            raise self.open_error
        self.minted += 1
        return Opened(f"agent-novo-{self.minted}", f"run-novo-{self.minted}")


def _edit_runs(account: str = "pessoal") -> tuple[Runs, _EditPort]:
    runs, _plain = _runs(account)
    port = _EditPort()
    runs.port = port
    return runs, port


def _talk(
    runs: Runs,
    agent: str = "agent-1",
    pairs: tuple[tuple[str, str], ...] = PAIRS,
    account: str = "pessoal",
    status: str = "finished",
) -> LocalRun:
    """Uma conversa parada: usuário, assistente e a linha final de cada turno."""
    item = _hold(runs, agent, "repo", account, pairs[0][0], status=status)
    item.lines.append(RunLine("assistant", text=pairs[0][1]))
    item.lines.append(RunLine("status", state="finished"))
    for question, answer in pairs[1:]:
        item.lines.append(RunLine("user", text=question))
        item.lines.append(RunLine("assistant", text=answer))
        item.lines.append(RunLine("status", state="finished"))
    return item


def _user_at(runs: Runs, agent: str, number: int) -> int:
    """O índice, em `board.thread`, da linha do `number`-ésimo (de zero) pedido do usuário."""
    users = [index for index, line in enumerate(runs.board.thread(agent)) if line.kind == "user"]
    return users[number]


def _snapshot(runs: Runs, agent: str) -> list[tuple[str, str, str]]:
    return [(line.kind, line.state, line.text) for line in runs.board.thread(agent)]


def _ids(rows: object) -> list[str]:
    return [row["id"] for row in rows]  # type: ignore[index, union-attr]


def _body(outcome) -> dict[str, object]:  # type: ignore[no-untyped-def]
    return json.loads(outcome.body)


# -- 2.8: identidade da linha e recusas ------------------------------------------------------------


def test_editar_indice_trocado_409() -> None:
    runs, port = _edit_runs()
    _talk(runs)
    before = _snapshot(runs, "agent-1")
    second = _user_at(runs, "agent-1", 1)
    # O índice aponta a resposta do assistente, outro pedido, uma linha fora do fio e valores que não são índice.
    for line in (second + 1, _user_at(runs, "agent-1", 2), 999, -1, None, "abc", True):
        outcome = runs.edit("agent-1", line, "segunda pergunta", "novo texto")
        assert outcome.status == 409 and outcome.body == EDIT_CHANGED, line
    assert _snapshot(runs, "agent-1") == before
    assert port.opened == [] and runs.retired == set()
    document = runs.editor_act({"action": "edit", "line": second + 1, "original": "segunda pergunta", "text": "novo"})
    # HTTP 200 e documento: o aviso vem em `refused`; `error` fica vazio.
    assert document["refused"] == EDIT_CHANGED and document["error"] == ""
    assert _snapshot(runs, "agent-1") == before


def test_editar_texto_original_trocado_409() -> None:
    runs, port = _edit_runs()
    _talk(runs)
    before = _snapshot(runs, "agent-1")
    second = _user_at(runs, "agent-1", 1)
    outcome = runs.edit("agent-1", second, "outra coisa que não é a linha", "novo texto")
    assert outcome.status == 409 and outcome.body == EDIT_CHANGED
    assert _snapshot(runs, "agent-1") == before
    assert port.opened == []
    # Espaço nas pontas do texto original não conta como mudança.
    assert runs.edit("agent-1", second, "  segunda pergunta \n", "novo texto").status == 201


def test_editar_so_linha_user_sem_marca() -> None:
    runs, port = _edit_runs()
    item = _talk(runs)
    steer = RunLine("user", text="direcionamento", state="steer")
    queued = RunLine("user", text="na fila", state="queued", extra={"followup": True})
    item.lines.extend([steer, queued])
    for line, original in ((len(item.lines) - 2, "direcionamento"), (len(item.lines) - 1, "na fila")):
        assert runs.edit("agent-1", line, original, "novo").body == EDIT_CHANGED
    assert port.opened == []


def test_editar_indice_estavel_com_fila_steer_e_erro() -> None:
    runs, _port = _edit_runs()
    item = _talk(runs)
    second = _user_at(runs, "agent-1", 1)
    for extra in (
        RunLine("user", text="na fila", state="queued", extra={"followup": True}),
        RunLine("user", text="direcionamento", state="steer"),
        RunLine("status", text="falhou", state="error"),
        RunLine("summary", text="resumo"),
    ):
        item.lines.append(extra)
        # O que veio depois não desloca a linha: o índice de antes ainda é o do mesmo pedido.
        assert runs.board.thread("agent-1")[second].text == "segunda pergunta"
        assert _user_at(runs, "agent-1", 1) == second
    assert runs.edit("agent-1", second, "segunda pergunta", "novo texto").status == 201


def test_editar_texto_vazio_400() -> None:
    runs, port = _edit_runs()
    _talk(runs)
    outcome = runs.edit("agent-1", _user_at(runs, "agent-1", 1), "segunda pergunta", "   ")
    assert outcome.status == 400 and outcome.body == "Informe o prompt."
    assert port.opened == []


def test_editar_conversa_desconhecida_404() -> None:
    runs, port = _edit_runs()
    assert runs.edit("agent-fantasma", 0, "x", "y").status == 404
    assert port.opened == []


# -- 2.10: bloqueio -----------------------------------------------------------------------------------


def test_editar_run_em_curso_409() -> None:
    runs, port = _edit_runs()
    _talk(runs, status="running")
    before = _snapshot(runs, "agent-1")
    second = _user_at(runs, "agent-1", 1)
    outcome = runs.edit("agent-1", second, "segunda pergunta", "novo texto")
    assert outcome.status == 409 and outcome.body == EDIT_RUNNING
    document = runs.editor_act({"action": "edit", "line": second, "original": "segunda pergunta", "text": "novo texto"})
    assert document["refused"] == EDIT_RUNNING and document["error"] == ""
    assert _snapshot(runs, "agent-1") == before
    assert document["focused"] == "agent-1" and document["working"] is True
    assert port.opened == [] and runs.retired == set()


def test_editar_durante_o_cancelar_e_recusado() -> None:
    runs, port = _edit_runs()
    _talk(runs)
    runs._cancelling.add("agent-1")
    outcome = runs.edit("agent-1", _user_at(runs, "agent-1", 1), "segunda pergunta", "novo texto")
    assert outcome.status == 409 and outcome.body == CANCELLING
    assert port.opened == []


def test_editar_durante_o_summarize_e_recusado() -> None:
    runs, _plain = _runs()
    port = port_with(_EditPort, SummarizeMixin)()
    runs.port = port
    _talk(runs)
    port.summarize_gate = threading.Event()
    answers: dict[str, object] = {}
    thread = threading.Thread(target=lambda: answers.update(summarize=runs.summarize("agent-1")))
    thread.start()
    assert port.summarizing.wait(2.0)
    try:
        outcome = runs.edit("agent-1", _user_at(runs, "agent-1", 1), "segunda pergunta", "novo texto")
        assert outcome.status == 409 and outcome.body == EDIT_SUMMARIZING
        assert port.opened == []
    finally:
        port.summarize_gate.set()
        thread.join(timeout=5)
    assert answers["summarize"].status == 200  # type: ignore[attr-defined]


def test_editar_espaco_claude_recusa_sem_tocar_no_fio() -> None:
    runs, port = _edit_runs()
    runs.provider = "claude"
    _talk(runs, agent="claude-1")
    before = _snapshot(runs, "claude-1")
    second = _user_at(runs, "claude-1", 1)
    outcome = runs.edit("claude-1", second, "segunda pergunta", "novo texto")
    assert outcome.status == 422 and outcome.body == EDIT_CLAUDE
    # Também a primeira mensagem: o fork da sessão ainda não existe.
    assert runs.edit("claude-1", 0, "primeira pergunta", "novo texto").body == EDIT_CLAUDE
    document = runs.editor_act({"action": "edit", "line": second, "original": "segunda pergunta", "text": "novo texto"})
    assert document["refused"] == EDIT_CLAUDE and document["error"] == ""
    assert _snapshot(runs, "claude-1") == before
    assert port.opened == [] and runs.retired == set() and document["focused"] == "claude-1"


# -- 2.9: truncar o fio e a gravação ------------------------------------------------------------------


def test_editar_trunca_fio_e_gravacao(tmp_path: Path) -> None:
    runs, port = _edit_runs()
    _talk(runs)
    write_conversations(tmp_path, runs, "pessoal", (KEY,))
    stored = read_conversations(tmp_path / "conversations.json")
    assert any(line["text"] == "quarta pergunta" for line in stored[0]["thread"])  # type: ignore[union-attr]
    outcome = runs.edit("agent-1", _user_at(runs, "agent-1", 1), "segunda pergunta", "segunda reescrita")
    assert outcome.status == 201, outcome.body
    assert _body(outcome) == {"agentId": "agent-novo-1", "runId": "run-novo-1", "status": "running"}
    shown = [(line.kind, line.text) for line in runs.board.thread("agent-novo-1")]
    assert shown == [
        ("user", "primeira pergunta"),
        ("assistant", "primeira resposta"),
        ("status", ""),
        ("user", "segunda reescrita"),
    ]
    assert not runs.board.knows("agent-1")
    # O disco perde o que foi removido, sem esperar a rodada do gravador (`on_settled` roda no fim do `edit`).
    write_conversations(tmp_path, runs, "pessoal", (KEY,))
    saved = (tmp_path / "conversations.json").read_text(encoding="utf-8")
    for removed in ("segunda pergunta", "terceira", "quarta"):
        assert removed not in saved
    assert "segunda reescrita" in saved
    # Reiniciar e reabrir a conversa não traz as linhas removidas.
    again, _plain = _runs()
    again.restore(tmp_path / "conversations.json")
    assert [(line.kind, line.text) for line in again.board.thread("agent-novo-1")] == shown
    assert port.opened[0].agent_id == ""


def test_editar_agente_velho_some_do_arquivo(tmp_path: Path) -> None:
    runs, _port = _edit_runs()
    _talk(runs)
    _talk(runs, agent="agent-2", pairs=(("pedido da outra", "resposta da outra"),))
    write_conversations(tmp_path, runs, "pessoal", (KEY,))
    # Uma conversa que só o arquivo tem (fora do quadro) segue na mescla.
    path = tmp_path / "conversations.json"
    document = json.loads(path.read_text(encoding="utf-8"))
    document["conversations"].append({"agentId": "agent-so-no-arquivo", "thread": []})
    path.write_text(json.dumps(document), encoding="utf-8")
    assert runs.edit("agent-1", _user_at(runs, "agent-1", 0), "primeira pergunta", "tudo de novo").status == 201
    assert runs.retired == {"agent-1"}
    write_conversations(tmp_path, runs, "pessoal", (KEY,))
    ids = [item["agentId"] for item in read_conversations(path)]
    assert "agent-1" not in ids
    assert sorted(ids) == ["agent-2", "agent-novo-1", "agent-so-no-arquivo"]
    # O agente aposentado não volta numa gravação seguinte.
    write_conversations(tmp_path, runs, "pessoal", (KEY,))
    assert "agent-1" not in [item["agentId"] for item in read_conversations(path)]


def test_editar_fila_descartada() -> None:
    runs, port = _edit_runs()
    item = _talk(runs)
    item.lines.append(RunLine("user", text="pedido na fila", state="queued", extra={"followup": True}))
    item.pending_followups = ["pedido na fila"]
    outcome = runs.edit("agent-1", _user_at(runs, "agent-1", 1), "segunda pergunta", "segunda reescrita")
    assert outcome.status == 201
    thread = runs.board.thread("agent-novo-1")
    # «Fila descartada» entra entre as linhas mantidas e a editada; a linha da fila foi removida com o resto.
    assert [(line.kind, line.state) for line in thread[-2:]] == [("status", "queue_dropped"), ("user", "")]
    assert thread[-2].text == QUEUE_DROPPED_MARK
    assert all(line.text != "pedido na fila" for line in thread)
    fresh = runs.board.active("agent-novo-1")
    assert fresh is not None and fresh.pending_followups == []
    # O fim da run nova não abre outra run com a fila velha.
    fresh.status = "finished"
    runs._flush_followups(fresh)
    assert port.sent == [] and port.resumed == [] and len(port.opened) == 1


def test_editar_fila_antes_da_editada_fica_descartada_e_fora_da_transcricao() -> None:
    runs, port = _edit_runs()
    item = _talk(runs)
    queued = RunLine("user", text="pedido que nunca saiu", state="queued", extra={"followup": True})
    item.lines.insert(_user_at(runs, "agent-1", 1), queued)
    item.pending_followups = ["pedido que nunca saiu"]
    # Com a linha «Na fila» antes, a terceira pergunta passa a ser a quarta linha `user` do fio.
    assert runs.edit("agent-1", _user_at(runs, "agent-1", 3), "terceira pergunta", "terceira reescrita").status == 201
    assert queued.state == "dropped"
    assert "pedido que nunca saiu" not in port.opened[0].prompt
    assert any(line.state == "queue_dropped" for line in runs.board.thread("agent-novo-1"))


def test_editar_enviar_recomeca_com_o_texto_editado() -> None:
    runs, _port = _edit_runs()
    _talk(runs)
    second = _user_at(runs, "agent-1", 1)
    document = runs.editor_act(
        {"action": "edit", "line": second, "original": "segunda pergunta", "text": "texto bem novo"}
    )
    assert document["refused"] == "" and document["error"] == ""
    assert document["focused"] == "agent-novo-1" and document["working"] is True
    html = str(document["threadHtml"])
    assert "texto bem novo" in html and "primeira pergunta" in html
    for removed in ("segunda pergunta", "terceira pergunta", "quarta resposta"):
        assert removed not in html
    assert _ids(document["tabs"]) == ["agent-novo-1"] and _ids(document["history"]) == ["agent-novo-1"]


def test_editar_falha_da_porta_nao_trunca() -> None:
    runs, port = _edit_runs()
    _talk(runs)
    before = _snapshot(runs, "agent-1")
    port.open_error = fake_sdk.NetworkError("sem rede SEGREDO")
    outcome = runs.edit("agent-1", _user_at(runs, "agent-1", 1), "segunda pergunta", "texto novo")
    assert outcome.status == 502 and "SEGREDO" not in outcome.body
    assert _snapshot(runs, "agent-1") == before
    assert runs.board.knows("agent-1") and not runs.board.knows("agent-novo-1")
    assert runs.retired == set() and runs._inflight == set()
    document = runs.editor_act(
        {"action": "edit", "line": _user_at(runs, "agent-1", 1), "original": "segunda pergunta", "text": "texto novo"}
    )
    # A falha do SDK vai em `error` (o campo reabre com o texto); a regra recusada, em `refused`.
    assert document["error"] != "" and document["refused"] == ""
    assert document["focused"] == "agent-1"


def test_editar_fio_mudou_durante_o_open_nao_troca_o_agente() -> None:
    runs, port = _edit_runs()
    item = _talk(runs)
    second = _user_at(runs, "agent-1", 1)

    def intruso() -> None:
        # Com a trava solta, outra ação mexe no fio antes de o `edit` voltar.
        item.lines.insert(second, RunLine("user", text="intruso"))

    port.on_open = intruso
    outcome = runs.edit("agent-1", second, "segunda pergunta", "texto novo")
    assert outcome.status == 409 and outcome.body == EDIT_CHANGED
    assert runs.board.knows("agent-1") and not runs.board.knows("agent-novo-1")
    assert runs.retired == set() and runs._inflight == set()
    assert "texto novo" not in [line.text for line in runs.board.thread("agent-1")]


# -- 2.11: agente novo semeado (Cursor local) -------------------------------------------------------


def test_editar_cursor_abre_agente_novo_semeado() -> None:
    runs, port = _edit_runs()
    _talk(runs)
    third = _user_at(runs, "agent-1", 2)
    outcome = runs.edit("agent-1", third, "terceira pergunta", "terceira reescrita")
    assert outcome.status == 201
    [request] = port.opened
    prompt = request.prompt
    assert request.agent_id == "" and _body(outcome)["agentId"] != "agent-1"
    assert prompt.startswith(SEED_HEAD) and prompt.endswith(f"{SEED_TAIL}\nterceira reescrita")
    order = [
        "Usuário: primeira pergunta",
        "Assistente: primeira resposta",
        "Usuário: segunda pergunta",
        "Assistente: segunda resposta",
        "terceira reescrita",
    ]
    assert [prompt.index(piece) for piece in order] == sorted(prompt.index(piece) for piece in order)
    # A transcrição não aparece como linha do fio, nem a pergunta original, nem o que veio depois dela.
    shown = [line.text for line in runs.board.thread("agent-novo-1")]
    assert all(SEED_HEAD not in text and "Usuário:" not in text for text in shown)
    assert "terceira pergunta" not in prompt and "quarta" not in prompt
    assert shown[-1] == "terceira reescrita"


def test_editar_cursor_aba_historico_celular_seguem() -> None:
    runs, port = _edit_runs()
    _talk(runs, agent="agent-b", pairs=(("pedido de b", "resposta de b"),))
    _talk(runs)
    _talk(runs, agent="agent-c", pairs=(("pedido de c", "resposta de c"),))
    runs._focus[("repo", "pessoal")] = "agent-1"
    outcome = runs.edit("agent-1", _user_at(runs, "agent-1", 1), "segunda pergunta", "segunda reescrita")
    assert outcome.status == 201
    document = runs.editor_document()
    # A mesma aba, no mesmo lugar, com o id novo; o histórico tem uma entrada só para a conversa.
    assert _ids(document["tabs"]) == ["agent-b", "agent-novo-1", "agent-c"]
    assert _ids(document["history"]) == ["agent-b", "agent-novo-1", "agent-c"]
    assert document["focused"] == "agent-novo-1"
    # A próxima listagem do celular traz o id novo e não traz o antigo.
    listed = [item["agentId"] for item in _body(runs.list_conversations())["conversations"]]  # type: ignore[union-attr]
    assert listed == ["agent-b", "agent-novo-1", "agent-c"]
    assert runs.send("agent-1", "oi").status == 404
    followed = runs.follow("agent-novo-1", "run-novo-1")
    assert followed.status == 200 and "segunda reescrita" in followed.body
    assert SEED_HEAD not in followed.body and port.opened[0].prompt not in followed.body


def test_editar_cursor_aba_fechada_segue_fechada() -> None:
    runs, _port = _edit_runs()
    item = _talk(runs)
    item.tab_open = False
    assert runs.edit("agent-1", _user_at(runs, "agent-1", 1), "segunda pergunta", "segunda reescrita").status == 201
    assert next(entry for entry in runs.board.listed() if entry.agent_id == "agent-novo-1").tab_open is False


def test_editar_cursor_primeira_mensagem_sem_transcricao() -> None:
    runs, port = _edit_runs()
    _talk(runs)
    original = _user_at(runs, "agent-1", 0)
    text = "primeira reescrita com um texto bem mais comprido do que o título guarda"
    assert runs.edit("agent-1", original, "primeira pergunta", text).status == 201
    [request] = port.opened
    assert request.prompt == text and SEED_HEAD not in request.prompt
    thread = runs.board.thread("agent-novo-1")
    assert [(line.kind, line.text) for line in thread] == [("user", text)]
    # Como o `create`: o título é o começo do texto novo.
    assert next(entry for entry in runs.board.listed() if entry.agent_id == "agent-novo-1").title == text[:48]


def test_editar_cursor_transcricao_corta_o_mais_antigo_e_avisa(monkeypatch: pytest.MonkeyPatch) -> None:
    pairs = (
        ("pergunta número um", "resposta número um"),
        ("pergunta número dois", "resposta número dois"),
        ("pergunta número três", "resposta número três"),
        ("pergunta número quatro", "resposta número quatro"),
    )
    runs, port = _edit_runs()
    _talk(runs, pairs=pairs)
    monkeypatch.setattr(runs_module, "SEED_LIMIT", 130)
    assert runs.edit("agent-1", _user_at(runs, "agent-1", 3), "pergunta número quatro", "quarta reescrita").status == 201
    prompt = port.opened[0].prompt
    body = prompt.split(f"{SEED_HEAD}\n\n", 1)[1].split(f"\n\n{SEED_TAIL}", 1)[0]
    assert len(body) <= 130
    # Sai a troca mais antiga, inteira; ficam as duas seguintes.
    assert "número um" not in prompt and "número dois" in prompt and "número três" in prompt
    thread = runs.board.thread("agent-novo-1")
    assert [(line.kind, line.state, line.text) for line in thread[-2:]] == [
        ("status", "seed_trimmed", SEED_NOTICE),
        ("user", "", "quarta reescrita"),
    ]
    # O aviso é do editor: o celular não o recebe.
    assert SEED_NOTICE not in runs.follow("agent-novo-1", "run-novo-1").body


def test_editar_sem_corte_nao_avisa() -> None:
    runs, _port = _edit_runs()
    _talk(runs)
    assert runs.edit("agent-1", _user_at(runs, "agent-1", 3), "quarta pergunta", "quarta reescrita").status == 201
    assert all(line.state != "seed_trimmed" for line in runs.board.thread("agent-novo-1"))


def test_seed_prompt_so_texto_e_com_resumo() -> None:
    kept = [
        RunLine("user", text="antigo que o resumo já cobre"),
        RunLine("assistant", text="resposta antiga"),
        RunLine("summary", text="o resumo da conversa"),
        RunLine("user", text="depois do resumo"),
        RunLine("thinking", text="pensamento fora"),
        RunLine("tool", text="ferramenta fora", name="read"),
        RunLine("user", text="enviado antes", state="dropped"),
        RunLine("assistant", text="resposta depois"),
        RunLine("status", state="finished"),
    ]
    prompt, trimmed = seed_prompt(kept, "texto editado", limit=10_000)
    assert trimmed is False
    assert "Resumo da conversa anterior: o resumo da conversa" in prompt
    assert "Usuário: depois do resumo" in prompt and "Assistente: resposta depois" in prompt
    for absent in ("antigo que o resumo", "resposta antiga", "pensamento fora", "ferramenta fora", "enviado antes"):
        assert absent not in prompt
    assert prompt.endswith(f"{SEED_TAIL}\ntexto editado")
    # Sem mensagem anterior, o prompt é só o texto editado.
    assert seed_prompt([RunLine("status", state="finished")], "só isto") == ("só isto", False)


def test_seed_prompt_uma_troca_maior_que_o_limite_perde_o_comeco() -> None:
    kept = [RunLine("user", text="a" * 500), RunLine("assistant", text="z" * 500)]
    prompt, trimmed = seed_prompt(kept, "novo", limit=100)
    body = prompt.split(f"{SEED_HEAD}\n\n", 1)[1].split(f"\n\n{SEED_TAIL}", 1)[0]
    assert trimmed is True and len(body) == 100 and body.startswith("…") and body.endswith("z" * 20)


def test_board_replace_agent_mantem_a_posicao() -> None:
    board = RunBoard()
    for name in ("a", "b", "c"):
        board.hold(LocalRun(name, f"run-{name}", "finished", "repo"))
    board.hold(LocalRun("b", "run-b2", "finished", "repo"))
    fresh = LocalRun("novo", "run-novo", "running", "repo")
    board.replace_agent("b", fresh)
    assert [item.agent_id for item in board.listed()] == ["a", "novo", "c"]
    assert not board.knows("b") and board.active("novo") is fresh and board.active("b") is None


# -- 2.13: celular, com o runtime fechado ------------------------------------------------------------


def test_editar_celular_sem_duplicata_com_runtime_fechado(tmp_path: Path) -> None:
    runs, _port = _edit_runs()
    _talk(runs)
    write_conversations(tmp_path, runs, "pessoal", (KEY,))
    assert runs.edit("agent-1", _user_at(runs, "agent-1", 1), "segunda pergunta", "segunda reescrita").status == 201
    write_conversations(tmp_path, runs, "pessoal", (KEY,))
    # O guia lê este arquivo quando não há runtime no ar (`guide._space_conversations`): só o id novo.
    assert [item["agentId"] for item in read_conversations(tmp_path / "conversations.json")] == ["agent-novo-1"]


# -- 2.10 e 2.18: o SDK falso, os prazos e o cancelar de outra conversa ---------------------------------


@pytest.fixture
def stack(monkeypatch: pytest.MonkeyPatch) -> Iterator[tuple[fake_sdk.FakeSdk, SdkPort, Runs]]:
    sdk = fake_sdk.install(monkeypatch)
    port = SdkPort()
    runs = Runs(
        space_scope(Folder("repo", WORKSPACE), account="ana"),
        KeyGate(KeyRecord("Ana", None)),
        lambda: KEY,
        lambda _path: True,
        port,
        lambda: "auto",
    )
    try:
        yield sdk, port, runs
    finally:
        port.close()


def _old(runs: Runs, agent: str = "agent-velho", pairs: tuple[tuple[str, str], ...] = PAIRS) -> LocalRun:
    """A conversa antiga (o agente dela já foi gravado antes), no espaço do `stack`."""
    item = _talk(runs, agent=agent, pairs=pairs, account="ana")
    item.cwd = WORKSPACE
    return item


def test_editar_no_sdk_o_agente_novo_recebe_o_prompt_semeado(stack) -> None:
    sdk, _port, runs = stack
    _old(runs)
    outcome = runs.edit("agent-velho", _user_at(runs, "agent-velho", 2), "terceira pergunta", "terceira reescrita")
    assert outcome.status == 201, outcome.body
    new = _body(outcome)["agentId"]
    assert new != "agent-velho" and sdk.agents[-1].agent_id == new
    [prompt] = sdk.agents[-1].prompts
    assert "Usuário: primeira pergunta" in prompt and "Assistente: segunda resposta" in prompt
    assert prompt.endswith(f"{SEED_TAIL}\nterceira reescrita")
    # O agente antigo não é tocado: nada foi enviado a ele.
    assert [call[:2] for call in sdk.clients[WORKSPACE].calls if call[0] in {"create", "send"}] == [
        ("create", new),
        ("send", new),
    ]
    _settle(runs, new, _body(outcome)["runId"])
    assert runs.board.active(new) is None


def test_editar_erro_do_sdk_nao_repete_a_transcricao(stack) -> None:
    sdk, _port, runs = stack
    _old(runs)
    sdk.script(
        wait=fake_sdk.RunResult(
            "error", message=f"falhou com {KEY} em 'primeira pergunta' e 'segunda resposta'", code="E1", request_id="r-1"
        )
    )
    outcome = runs.edit("agent-velho", _user_at(runs, "agent-velho", 2), "terceira pergunta", "terceira reescrita")
    new, run = _body(outcome)["agentId"], _body(outcome)["runId"]
    item = _settle(runs, new, run)
    [line] = [entry for entry in item.lines if entry.kind == "status" and entry.state == "error"]
    for leaked in (KEY, "primeira pergunta", "segunda resposta"):
        assert leaked not in line.text
    # O prompt semeado só vive em memória: nunca vai ao fio nem ao disco.
    assert all(SEED_HEAD not in entry.text for entry in runs.board.thread(new))


def test_editar_falha_do_sdk_nao_trunca(stack) -> None:
    sdk, _port, runs = stack
    _old(runs)
    before = _snapshot(runs, "agent-velho")
    sdk.fail("create", fake_sdk.NetworkError("sem rede SEGREDO"))
    outcome = runs.edit("agent-velho", _user_at(runs, "agent-velho", 1), "segunda pergunta", "texto novo")
    assert outcome.status == 502 and outcome.body == MESSAGES["network"] and "SEGREDO" not in outcome.body
    assert _snapshot(runs, "agent-velho") == before
    assert runs.retired == set() and runs._inflight == set()


def test_editar_prazo_open_nao_muda_o_fio(stack, monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    sdk, _port, runs = stack
    monkeypatch.setitem(sdk_run.DEADLINES, "open", 0.3)
    _old(runs)
    write_conversations(tmp_path, runs, "ana", (KEY,))
    before = _snapshot(runs, "agent-velho")
    stored = (tmp_path / "conversations.json").read_text(encoding="utf-8")
    sdk.hang("create")
    outcome = runs.edit("agent-velho", _user_at(runs, "agent-velho", 1), "segunda pergunta", "texto novo")
    assert outcome.status == 502 and outcome.body == MESSAGES["timeout"]
    assert _snapshot(runs, "agent-velho") == before
    assert runs.board.knows("agent-velho") and runs.retired == set() and runs._inflight == set()
    write_conversations(tmp_path, runs, "ana", (KEY,))
    assert (tmp_path / "conversations.json").read_text(encoding="utf-8") == stored


def test_editar_cancelar_noutra_conversa_com_open_pendurado(stack, monkeypatch: pytest.MonkeyPatch) -> None:
    sdk, _port, runs = stack
    monkeypatch.setitem(sdk_run.DEADLINES, "open", 0.3)
    _old(runs)
    before = _snapshot(runs, "agent-velho")
    sdk.script(hold=True)
    other = runs.create("repo", "pedido da outra conversa")
    assert other.status == 201
    other_agent, other_run = _body(other)["agentId"], _body(other)["runId"]
    sdk.hang("create")
    answers: dict[str, object] = {}

    def slow() -> None:
        answers["edit"] = runs.edit("agent-velho", _user_at(runs, "agent-velho", 1), "segunda pergunta", "texto novo")

    thread = threading.Thread(target=slow)
    thread.start()
    assert sdk.hung_event("create").wait(2.0)
    started = time.monotonic()
    stopped = runs.cancel(other_agent, other_run)
    quick = time.monotonic() - started
    thread.join(timeout=5)
    # `cancelar` não é barrado pelo `edit` pendurado; o `edit` responde o prazo e não muda o fio.
    assert stopped.status == 200 and quick < 0.8
    assert answers["edit"].body == MESSAGES["timeout"]  # type: ignore[attr-defined]
    assert runs.board.knows("agent-velho") and _snapshot(runs, "agent-velho") == before
    assert runs._inflight == set() and runs._cancelling == set()


def test_editar_duas_acoes_no_mesmo_agente_409_enviando(stack, monkeypatch: pytest.MonkeyPatch) -> None:
    sdk, _port, runs = stack
    monkeypatch.setitem(sdk_run.DEADLINES, "open", 0.5)
    _old(runs)
    before = _snapshot(runs, "agent-velho")
    sdk.hang("create")
    answers: dict[str, object] = {}
    second = _user_at(runs, "agent-velho", 1)
    thread = threading.Thread(
        target=lambda: answers.update(first=runs.edit("agent-velho", second, "segunda pergunta", "texto novo"))
    )
    thread.start()
    assert sdk.hung_event("create").wait(2.0)
    try:
        again = runs.edit("agent-velho", second, "segunda pergunta", "outro texto")
        assert again.status == 409 and again.body == SENDING
        sent = runs.send("agent-velho", "mais um pedido")
        assert sent.status == 409 and sent.body == SENDING
        assert _snapshot(runs, "agent-velho") == before
    finally:
        thread.join(timeout=5)
    assert answers["first"].body == MESSAGES["timeout"]  # type: ignore[attr-defined]
