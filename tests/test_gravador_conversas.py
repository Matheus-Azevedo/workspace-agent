"""O gravador de conversas sobrevive a erro de disco: não mata a thread, não sobe até o chat nem até o cancelar."""

from __future__ import annotations

import errno
import json
import logging
import os
import time
from collections.abc import Callable
from pathlib import Path

import pytest

from conftest import saved_records
from test_chat import _hold, _runs
from workspace_agent.agent.run_state import Changes
from workspace_agent.core.copy_store import ConversationWriter, write_conversations

SECRET_TEXT = "CONTEUDO-SECRETO-DA-CONVERSA"


def _until(check: Callable[[], bool], timeout: float = 3.0) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if check():
            return True
        time.sleep(0.01)
    return check()


def test_gravador_disco_cheio_continua_e_regrava(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture) -> None:
    from test_melhorias import _waiter

    runs, _port = _runs()
    _hold(runs, "agent-1", "repo", "pessoal", SECRET_TEXT)
    _hold(runs, "agent-2", "repo", "pessoal", "outra conversa", status="running")
    stored = tmp_path / "conversations.json"
    failing = {"on": True}
    real_replace = os.replace

    def flaky_replace(source: object, target: object) -> None:
        # Disco cheio na troca do arquivo: o `tmp` foi escrito e a troca falha.
        if failing["on"]:
            raise OSError(errno.ENOSPC, SECRET_TEXT)
        real_replace(source, target)  # type: ignore[arg-type]

    monkeypatch.setattr(os, "replace", flaky_replace)
    writer = ConversationWriter(lambda: write_conversations(tmp_path, runs, "pessoal", ()), runs.changes, interval=0.05)
    runs.on_settled = writer.flush
    runs.on_lines = writer.mark
    writer.start()
    try:
        with caplog.at_level(logging.WARNING):
            writer.flush()
            assert not stored.exists()
            assert writer.writes == 0
            # O cancelar e o chat seguem respondendo com o disco falhando: `on_settled` é o `flush`.
            assert runs.cancel("agent-2", "run-1").status == 200
            assert "blocks" in _waiter(runs)("", "", False)  # type: ignore[operator]
        # Só o tipo e o errno vão ao log: nunca o conteúdo da conversa nem o texto do erro do sistema.
        assert SECRET_TEXT not in caplog.text
        assert "OSError" in caplog.text and str(errno.ENOSPC) in caplog.text
        assert writer._thread is not None and writer._thread.is_alive()
        # O disco volta: a rodada seguinte grava, sem outra mudança no fio.
        failing["on"] = False
        assert _until(lambda: stored.is_file())
        record = next(item for item in saved_records(tmp_path) if item["agentId"] == "agent-1")
        assert record["thread"][0]["text"] == SECRET_TEXT
        assert writer.writes >= 1
        assert writer._thread.is_alive()
    finally:
        failing["on"] = False
        writer.stop()


def test_gravador_erro_de_escrita_nao_mata_a_thread() -> None:
    changes = Changes()
    attempts: list[int] = []

    def write() -> None:
        attempts.append(1)
        if len(attempts) == 1:
            raise OSError(errno.EACCES, SECRET_TEXT)

    writer = ConversationWriter(write, changes, interval=0.05)
    writer.start()
    try:
        changes.bump()
        assert _until(lambda: len(attempts) == 1)
        assert _until(lambda: writer._last > float("-inf"))
        assert writer.writes == 0
        assert writer._thread is not None and writer._thread.is_alive()
        # Sem `bump()`: a falha rearma a gravação e a rodada seguinte regrava.
        assert _until(lambda: len(attempts) == 2)
        assert _until(lambda: writer.writes == 1)
    finally:
        writer.stop()


def test_gravador_erro_inesperado_nao_mata_a_thread(caplog: pytest.LogCaptureFixture) -> None:
    """O cinto do `_loop`: nem o que `flush` deixa passar derruba a thread de gravação."""
    changes = Changes()
    attempts: list[int] = []

    def write() -> None:
        attempts.append(1)
        if len(attempts) == 1:
            raise KeyError(SECRET_TEXT)

    writer = ConversationWriter(write, changes, interval=0.05)
    writer.start()
    try:
        with caplog.at_level(logging.WARNING):
            changes.bump()
            assert _until(lambda: len(attempts) == 1)
            assert _until(lambda: "KeyError" in caplog.text)
            assert writer._thread is not None and writer._thread.is_alive()
            # O cinto também rearma: a rodada seguinte grava sem nova mudança.
            assert _until(lambda: writer.writes == 1)
        assert SECRET_TEXT not in caplog.text
    finally:
        writer.stop()


def test_gravador_falha_nao_repete_a_cada_rodada_do_laco() -> None:
    """Uma falha de disco não vira laço de regravação: no máximo uma tentativa por intervalo."""
    changes = Changes()
    attempts: list[int] = []

    def write() -> None:
        attempts.append(1)
        raise OSError(errno.ENOSPC, "cheio")

    writer = ConversationWriter(write, changes, interval=5.0)
    writer.start()
    try:
        changes.bump()
        assert _until(lambda: len(attempts) == 1)
        time.sleep(0.6)
        assert len(attempts) == 1
    finally:
        writer._write = lambda: None
        writer.stop()


def test_gravador_texto_que_o_disco_nao_codifica_nao_sobe(caplog: pytest.LogCaptureFixture) -> None:
    """`UnicodeEncodeError` (um `ValueError`) conta como falha de disco: loga só o tipo e regrava na rodada seguinte."""
    changes = Changes()
    attempts: list[int] = []

    def write() -> None:
        attempts.append(1)
        if len(attempts) == 1:
            "\udc80".encode("utf-8")

    writer = ConversationWriter(write, changes, interval=0.05)
    try:
        with caplog.at_level(logging.WARNING):
            writer.flush()
        assert len(attempts) == 1 and writer.writes == 0
        assert "UnicodeEncodeError" in caplog.text
        assert "\udc80" not in caplog.text
        assert writer._marked.is_set()
        writer.flush()
        assert writer.writes == 1
    finally:
        writer._write = lambda: None
        writer.stop()
