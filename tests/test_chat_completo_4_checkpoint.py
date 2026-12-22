"""Change `chat-completo`, Fase 4-E (tasks 4.7 a 4.11): «Restore checkpoint» no chat, só no espaço Claude.

Sem rede e sem SDK de verdade. A porta Claude roda sobre o `claude_agent_sdk` falso (`fake_claude`, com `auto_uuids` para o
eco do prompt); a recusa no Cursor roda a `SdkPort` sobre o SDK falso do Cursor (`fake_sdk`) e uma porta em Python puro.
O `rewind_files` com o SDK real (uuid, `resume`, diretório de checkpoint) é ponto a confirmar: aqui só se prova a chamada.
"""

from __future__ import annotations

import json
import re
import time
from collections.abc import Iterator
from pathlib import Path

import fake_claude
import fake_sdk
import pytest
from fake_claude import Hold, ProcessError, ToolResultBlock, UserMessage, done

from conftest import space_scope
from test_claude_run import KEY, STDERR, _Setup
from test_run import _Port
from workspace_agent import chat
from workspace_agent.chat import CHECKPOINT_NOTE, thread_view
from workspace_agent.claude_run import REWIND_FAILED, REWIND_WAIT, StreamState, lines_from_claude
from workspace_agent.domain import AgentGone, Folder, KeyGate, KeyRecord, RunLine
from workspace_agent.runs import (
    CHECKPOINT_NONE,
    CHECKPOINT_RUNNING,
    CHECKPOINT_UNAVAILABLE,
    EDIT_CHANGED,
    MESSAGES,
    SENDING,
    Runs,
    RunRequest,
)
from workspace_agent.sdk_run import RunStartError, SdkPort

ROOT = Path(__file__).resolve().parent.parent
CHAT_HTML = (ROOT / "editor-extension" / "chat.html").read_text(encoding="utf-8")
EXTENSION = (ROOT / "editor-extension" / "extension.js").read_text(encoding="utf-8")
DESIGN = (ROOT / "docs" / "design" / "editor.html").read_text(encoding="utf-8")


@pytest.fixture
def setup(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[_Setup]:
    made = _Setup(tmp_path, monkeypatch)
    # Com `auto_uuids` o fake devolve o eco do prompt (`UserMessage.uuid`), como o CLI com `replay-user-messages`.
    made.sdk.auto_uuids = True
    yield made
    made.close()


def _restore(setup: _Setup, agent: str, line: int = 0, text: str = "oi") -> dict[str, object]:
    return setup.runs.editor_act({"action": "restoreCheckpoint", "agent": agent, "line": line, "text": text})


def _done(setup: _Setup, prompt: str = "oi") -> tuple[str, str]:
    """Uma conversa Claude com uma run já terminada; a linha `user` já tem o uuid do prompt."""
    status, agent, run = setup.create(prompt)
    assert status == 201
    assert setup.finish(agent, run) == "finished"
    return agent, run


def _user(setup: _Setup, agent: str) -> RunLine:
    return next(line for line in setup.runs.board.thread(agent) if line.kind == "user")


# -- 4.8: o uuid do prompt e as opções ---------------------------------------------------------------------------------


def test_uuid_do_prompt_vai_para_a_linha_user(setup: _Setup) -> None:
    agent, _run = _done(setup)
    client = setup.sdk.clients[0]
    assert client.user_uuids and _user(setup, agent).extra["uuid"] == client.user_uuids[0]
    # A linha auxiliar `checkpoint` nunca entra no fio.
    assert all(line.kind != "checkpoint" for line in setup.runs.board.thread(agent))


def test_run_abre_e_retoma_com_checkpoint_de_arquivos_habilitado(setup: _Setup) -> None:
    agent, _run = _done(setup)
    first = setup.sdk.clients[0].options
    assert first.enable_file_checkpointing is True
    # `rewind_files` exige o eco do prompt: sem `replay-user-messages` o SDK não devolve o `uuid`.
    assert "replay-user-messages" in first.extra_args
    # Sem sessão viva (depois de reiniciar), o próximo envio usa `resume`.
    setup.port._sessions.clear()
    assert setup.runs.send(agent, "mais").status == 201
    resumed = setup.sdk.clients[1].options
    assert resumed.resume == agent.removeprefix("claude-")
    assert resumed.enable_file_checkpointing is True and "replay-user-messages" in resumed.extra_args


def test_eco_do_prompt_so_vira_checkpoint_uma_vez_e_sem_ferramenta_nem_subagente() -> None:
    state = StreamState()
    # Resultado de ferramenta e mensagem de subagente não são o prompt.
    assert lines_from_claude(UserMessage([ToolResultBlock("t1", "ok")], uuid="u-tool"), state) == []
    assert lines_from_claude(UserMessage("filho", uuid="u-filho", parent_tool_use_id="t9"), state) == []
    first = lines_from_claude(UserMessage("oi", uuid="u-1"), state)
    assert [(line.kind, line.extra) for line in first] == [("checkpoint", {"uuid": "u-1"})]
    # O direcionamento do mesmo turno não troca o uuid.
    assert lines_from_claude(UserMessage("outra", uuid="u-2"), state) == []
    # Sem uuid (sem `replay-user-messages`), nada acontece.
    assert lines_from_claude(UserMessage("oi"), StreamState()) == []


# -- 4.8 e 4.9: restaurar --------------------------------------------------------------------------------------------


def test_restaura_pelo_uuid_e_anota_no_fio(setup: _Setup) -> None:
    agent, _run = _done(setup)
    uuid = _user(setup, agent).extra["uuid"]
    before = len(setup.runs.board.thread(agent))

    document = _restore(setup, agent)

    assert document["error"] == "" and document["refused"] == ""
    assert setup.sdk.clients[0].calls[-1] == ("rewind_files", uuid)
    assert setup.sdk.rewinds == [uuid]
    # O fio não é cortado: só ganha a nota, e a conversa continua sem run.
    thread = setup.runs.board.thread(agent)
    assert len(thread) == before + 1
    assert (thread[-1].kind, thread[-1].state, thread[-1].text) == ("status", "checkpoint_restored", CHECKPOINT_NOTE)
    assert CHECKPOINT_NOTE in document["threadHtml"]
    assert document["working"] is False


def test_restaura_arquivos_de_verdade_com_o_armazem_do_fake(setup: _Setup) -> None:
    setup.sdk.checkpoints = fake_claude.CheckpointStore()
    target = setup.api / "notas.txt"
    target.write_text("antes", encoding="utf-8")
    setup.sdk.plan([fake_claude.FileWrite("notas.txt", "depois"), done()])
    agent, _run = _done(setup)
    assert target.read_text(encoding="utf-8") == "depois"

    assert _restore(setup, agent)["error"] == ""

    assert target.read_text(encoding="utf-8") == "antes"


def test_restore_sem_sessao_viva_reconecta_com_resume(setup: _Setup) -> None:
    agent, _run = _done(setup)
    uuid = _user(setup, agent).extra["uuid"]
    # Depois de reiniciar o processo não há sessão: o cliente novo nasce com `resume`, sem pedir turno.
    setup.port._sessions.clear()

    assert _restore(setup, agent)["error"] == ""

    assert len(setup.sdk.clients) == 2
    client = setup.sdk.clients[1]
    assert client.options.resume == agent.removeprefix("claude-")
    assert client.options.enable_file_checkpointing is True
    assert client.calls == [("connect", ""), ("rewind_files", uuid)]
    # A conversa em foco guarda o cliente parado (D22): a próxima mensagem não reabre a sessão.
    assert setup.port.live(agent)


def test_restore_fora_de_foco_nao_deixa_cliente_conectado(setup: _Setup) -> None:
    agent, _run = _done(setup)
    setup.port._sessions.clear()
    setup.port._focus = "claude-outra"

    assert _restore(setup, agent)["error"] == ""

    client = setup.sdk.clients[1]
    assert client.calls[-1] == ("disconnect", "") and not setup.port.live(agent)


def test_restore_recusado_com_run_em_curso(setup: _Setup) -> None:
    hold = Hold()
    setup.sdk.plan([hold, done()])
    status, agent, run = setup.create("oi")
    assert status == 201
    deadline = time.monotonic() + 3
    while "uuid" not in _user(setup, agent).extra and time.monotonic() < deadline:
        setup.runs.follow(agent, run)
        time.sleep(0.01)
    assert "uuid" in _user(setup, agent).extra and setup.runs.board.get(agent, run).status == "running"

    document = _restore(setup, agent)

    assert document["error"] == CHECKPOINT_RUNNING
    assert setup.sdk.rewinds == [] and all(call[0] != "rewind_files" for call in setup.sdk.clients[0].calls)
    hold.release()
    assert setup.finish(agent, run) == "finished"


def test_restore_recusa_linha_sem_uuid(setup: _Setup) -> None:
    # Conversa de antes do checkpoint: a linha `user` não tem `uuid`.
    setup.sdk.auto_uuids = False
    agent, _run = _done(setup)
    assert "uuid" not in _user(setup, agent).extra

    document = _restore(setup, agent)

    assert document["error"] == CHECKPOINT_NONE
    assert setup.sdk.rewinds == [] and len(setup.sdk.clients) == 1


def test_restore_recusa_indice_ou_texto_trocado(setup: _Setup) -> None:
    agent, _run = _done(setup)
    thread = setup.runs.board.thread(agent)
    assistant = next(index for index, line in enumerate(thread) if line.kind == "assistant")

    for line, text in ((assistant, "oi"), (0, "outro texto"), (99, "oi"), (-1, "oi"), ("abc", "oi"), (None, "oi")):
        document = _restore(setup, agent, line, text)  # type: ignore[arg-type]
        assert document["error"] == EDIT_CHANGED, (line, text)

    assert setup.sdk.rewinds == []
    assert len(setup.runs.board.thread(agent)) == len(thread)


def test_restore_falha_do_cliente_vira_502_sem_stderr(setup: _Setup) -> None:
    agent, _run = _done(setup)
    setup.sdk.rewind_error = ProcessError("Command failed", exit_code=1, stderr=STDERR)
    before = len(setup.runs.board.thread(agent))

    document = _restore(setup, agent)

    assert document["error"] == MESSAGES["rewind"]
    assert STDERR not in json.dumps(document, ensure_ascii=False)
    logged = " ".join(note.text for note in setup.journal.entries())
    # A frase fixa vai a Logs; o `stderr` do subprocesso, nunca.
    assert REWIND_FAILED in logged and STDERR not in logged
    # Falhou: sem nota no fio.
    assert len(setup.runs.board.thread(agent)) == before


def test_restore_e_send_no_mesmo_agente_nao_cruzam(setup: _Setup) -> None:
    agent, _run = _done(setup)
    # Um `send` em curso no mesmo agente: o restore espera a vez (409) e não chama o SDK.
    setup.runs._inflight.add(agent)
    try:
        document = _restore(setup, agent)
    finally:
        setup.runs._inflight.discard(agent)
    assert document["error"] == SENDING and setup.sdk.rewinds == []
    # E o `_inflight` do restore não fica preso depois dele.
    assert _restore(setup, agent)["error"] == ""
    assert agent not in setup.runs._inflight


def test_restore_de_conversa_que_a_porta_nao_acha_vira_404(setup: _Setup) -> None:
    agent, _run = _done(setup)
    setup.port._sessions.clear()
    setup.sdk.sessions = set()  # o Claude Code diz «No conversation found»

    document = _restore(setup, agent)

    assert document["error"] == "O agente salvo não foi encontrado."
    assert setup.sdk.rewinds == []


def test_porta_recusa_rewind_com_run_em_curso_e_sem_sessao(setup: _Setup) -> None:
    hold = Hold()
    setup.sdk.plan([hold, done()])
    status, agent, run = setup.create("oi")
    assert status == 201
    request = RunRequest(KEY, str(setup.api), "")
    request.agent_id = agent
    with pytest.raises(RunStartError):
        setup.port.rewind(request, "u-qualquer")
    hold.release()
    assert setup.finish(agent, run) == "finished"
    # Id que não é de uma sessão Claude: a porta não inventa.
    request.agent_id = "agent-do-cursor"
    with pytest.raises(AgentGone):
        setup.port.rewind(request, "u-qualquer")
    assert REWIND_WAIT > 0


# -- 4.9: o Cursor -----------------------------------------------------------------------------------------------------


def test_restore_recusado_no_cursor_sem_chamar_o_sdk(monkeypatch: pytest.MonkeyPatch) -> None:
    sdk = fake_sdk.install(monkeypatch)
    port = SdkPort()
    runs = Runs(
        space_scope(Folder("repo", "/tmp/repo"), account="ana"),
        KeyGate(KeyRecord("Ana", None)),
        lambda: "chave-cursor",
        lambda _path: True,
        port,
        lambda: "auto",
    )
    try:
        assert runs.create("repo", "oi").status == 201
        agent = runs.board.listed()[0].agent_id
        runs.board.thread(agent)[0].extra["uuid"] = "u-que-nao-vale"
        calls = [call for client in sdk.clients.values() for call in client.calls]
        assert runs.provider == "cursor" and not hasattr(port, "rewind")

        document = runs.editor_act({"action": "restoreCheckpoint", "line": 0, "text": "oi"})

        assert document["error"] == CHECKPOINT_UNAVAILABLE == "O SDK não oferece checkpoint"
        assert [call for client in sdk.clients.values() for call in client.calls] == calls
    finally:
        port.close()


def test_restore_recusado_no_cursor_mesmo_com_porta_que_tem_rewind() -> None:
    class _Rewinding(_Port):
        def __init__(self) -> None:
            super().__init__()
            self.rewound: list[str] = []

        def rewind(self, request: object, uuid: str) -> None:
            self.rewound.append(uuid)

    port = _Rewinding()
    runs = Runs(
        space_scope(Folder("repo", "/tmp/repo"), account="ana"),
        KeyGate(KeyRecord("Ana", None)),
        lambda: "chave",
        lambda _path: True,
        port,
        lambda: "auto",
    )
    assert runs.create("repo", "oi").status == 201
    agent = runs.board.listed()[0].agent_id
    runs.board.thread(agent)[0].extra["uuid"] = "u-1"

    document = runs.editor_act({"action": "restoreCheckpoint", "agent": agent, "line": 0, "text": "oi"})

    assert document["error"] == CHECKPOINT_UNAVAILABLE and port.rewound == []


# -- 4.10: o uuid fica fora do HTML, do celular e do log ------------------------------------------------------------


def test_uuid_do_checkpoint_nao_vai_ao_html_ao_celular_nem_ao_log(setup: _Setup, caplog: pytest.LogCaptureFixture) -> None:
    agent, run = _done(setup)
    uuid = _user(setup, agent).extra["uuid"]
    with caplog.at_level("DEBUG"):
        assert _restore(setup, agent)["error"] == ""
        document = setup.runs.editor_document()
        followed = setup.runs.follow(agent, run).body
        listed = setup.runs.list_conversations().body
    assert uuid not in json.dumps(document, ensure_ascii=False)
    assert uuid not in followed and uuid not in listed and uuid not in caplog.text
    assert uuid not in " ".join(note.text for note in setup.journal.entries())
    # A tela só sabe que a linha tem checkpoint, e a nota do editor não vai ao celular.
    assert 'data-checkpoint="1"' in document["threadHtml"]
    assert CHECKPOINT_NOTE not in followed and "checkpoint_restored" not in followed


def test_thread_view_marca_data_checkpoint_so_com_uuid() -> None:
    plain = thread_view([RunLine("user", text="oi"), RunLine("status", state="finished")], "finished")["html"]
    marked_lines = [RunLine("user", text="oi", extra={"uuid": "segredo-do-checkpoint"}), RunLine("status", state="finished")]
    marked = thread_view(marked_lines, "finished")["html"]

    assert "data-checkpoint" not in plain
    assert re.search(r'<div class="user-linha" data-line="0" data-original="oi" data-checkpoint="1">', marked)
    assert "segredo-do-checkpoint" not in marked
    # A mesma mensagem, no mesmo índice, com e sem uuid: o cache por linha não serve o HTML de uma à outra.
    assert thread_view([RunLine("user", text="oi")], "finished")["html"] == thread_view(
        [RunLine("user", text="oi")], "finished", line_cache=None
    )["html"]
    assert thread_view(marked_lines, "finished")["html"] == thread_view(marked_lines, "finished", line_cache=None)["html"]
    assert "data-checkpoint" not in thread_view([RunLine("user", text="oi")], "finished")["html"]
    # O botão antigo («Editar») segue logo depois do balão.
    assert '</p><button class="user-editar" type="button" data-editar' in marked


def test_thread_view_desenha_a_nota_do_checkpoint_como_marca_discreta() -> None:
    lines = [RunLine("user", text="oi"), RunLine("status", text=CHECKPOINT_NOTE, state="checkpoint_restored")]
    html = thread_view(lines, "finished")["html"]
    assert f'<p class="steer-mark">{CHECKPOINT_NOTE}</p>' in html
    assert chat.CHECKPOINT_NOTE == "Arquivos restaurados ao ponto desta mensagem."


# -- 4.7 e 4.10: desenho e tela --------------------------------------------------------------------------------------


@pytest.mark.parametrize("page", [CHAT_HTML, DESIGN], ids=["chat.html", "editor.html"])
def test_tela_restore_checkpoint_com_os_motivos_e_a_confirmacao(page: str) -> None:
    for marca in (
        "user-checkpoint",
        "Restore checkpoint",
        "O SDK não oferece checkpoint",
        "Pare a run antes de restaurar",
        "Esta mensagem não tem checkpoint",
        "Restaurando…",
        "user-restaurar",
        "data-restaurar-sim",
        "data-restaurar-nao",
    ):
        assert marca in page, marca
    assert "Arquivos restaurados ao ponto desta mensagem." in DESIGN


def test_chat_html_envia_a_acao_com_indice_e_texto_original() -> None:
    assert 'post({ action: "restoreCheckpoint", line: restaura.line, text: restaura.original })' in CHAT_HTML
    assert 'hasAttribute("data-checkpoint")' in CHAT_HTML
    assert 'provedor !== "claude"' in CHAT_HTML and "agenteTrabalhando" in CHAT_HTML
    assert "A restauração não foi enviada." in CHAT_HTML
    assert 'acao === "restoreCheckpoint"' in CHAT_HTML


def test_extensao_prazo_do_restore_maior_que_o_do_backend() -> None:
    assert 'restoreCheckpoint: "restore"' in EXTENSION
    match = re.search(r"restore:\s*(\d+)", EXTENSION)
    assert match and int(match.group(1)) > REWIND_WAIT * 1000
    assert 'acao === "restoreCheckpoint"' in EXTENSION
