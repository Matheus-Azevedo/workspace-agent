"""Várias conversas enviando, enfileirando, cancelando e lendo o chat ao mesmo tempo, com o SDK falso lento.

Guarda a regra das travas de `Runs`: a porta nunca é chamada com o estado travado, uma run nunca é puxada por duas threads
ao mesmo tempo, e o que uma conversa recebe não some, não repete e não aparece em outra.
"""

from __future__ import annotations

import json
import random
import re
import threading
import time
from collections import Counter, defaultdict

import pytest

from conftest import space_scope
from workspace_agent.agent.run_types import Opened, RunRequest
from workspace_agent.agent.runs import Runs
from workspace_agent.core.domain import Folder, KeyGate, KeyRecord, RunLine

CHATS = 6
ROUNDS = 8
PULLS = 4
DEADLINE = 40.0
TAG = re.compile(r"<(\d+):(\d+)>")


class _SlowPort:
    """Cada run responde em `PULLS` pedaços marcados com a conversa, e então termina."""

    def __init__(self) -> None:
        self.runs: Runs | None = None
        self.faults: list[str] = []
        self.owner: dict[str, str] = {}
        self.emitted: dict[str, list[str]] = defaultdict(list)
        self.received: list[str] = []
        self._left: dict[str, int] = {}
        self._pulling: set[str] = set()
        self._cancelled: set[str] = set()
        self._count = 0
        self._lock = threading.Lock()

    def _call(self, name: str) -> None:
        assert self.runs is not None
        if self.runs.state.lock._depth():
            self.faults.append(f"{name} com o estado travado")
        time.sleep(random.uniform(0.0005, 0.003))

    def _start(self, agent_id: str, prompt: str) -> str:
        with self._lock:
            self._count += 1
            run_id = f"run-{self._count}"
            self._left[run_id] = PULLS
            self.received.append(prompt)
        return run_id

    def open(self, request: RunRequest) -> Opened:
        self._call("open")
        chat = request.prompt.split()[1]
        agent_id = f"agent-{chat}"
        self.owner[agent_id] = chat
        return Opened(agent_id, self._start(agent_id, request.prompt))

    def send(self, agent_id: str, prompt: str) -> str:
        self._call("send")
        if prompt.split()[1] != self.owner[agent_id]:
            self.faults.append(f"{agent_id} recebeu «{prompt}»")
        return self._start(agent_id, prompt)

    def pull(self, agent_id: str, run_id: str) -> list[RunLine]:
        with self._lock:
            if run_id in self._pulling:
                self.faults.append(f"dois pulls de {run_id}")
            self._pulling.add(run_id)
        try:
            self._call("pull")
            with self._lock:
                if run_id in self._cancelled:
                    return [RunLine("status", state="cancelled")]
                if self._left[run_id] == 0:
                    return [RunLine("status", state="finished")]
                self._left[run_id] -= 1
                piece = f"<{self.owner[agent_id]}:{len(self.emitted[agent_id])}>"
                self.emitted[agent_id].append(piece)
            return [RunLine("assistant", text=piece, delta=True)]
        finally:
            with self._lock:
                self._pulling.discard(run_id)

    def steer(self, agent_id: str, _run_id: str, text: str) -> bool | str:
        self._call("steer")
        if text.split()[1] != self.owner[agent_id]:
            self.faults.append(f"{agent_id} recebeu «{text}»")
        if random.random() < 0.5:
            return "followup"
        with self._lock:
            self.received.append(text)
        return True

    def cancel(self, _agent_id: str, run_id: str) -> None:
        self._call("cancel")
        with self._lock:
            self._cancelled.add(run_id)

    def close(self) -> None:
        return None


@pytest.mark.parametrize("seed", range(3))
def test_conversas_ao_mesmo_tempo_nao_travam_nem_se_misturam(seed: int) -> None:
    random.seed(seed)
    port = _SlowPort()
    runs = Runs(
        space_scope(Folder("repo", "/tmp/repo"), account="ana"),
        KeyGate(KeyRecord("Ana", None)),
        lambda: "chave-de-teste-abcdef",
        lambda _path: True,
        port,
        lambda: "auto",
    )
    port.runs = runs
    done = threading.Event()
    failures: list[BaseException] = []
    accepted: dict[str, list[str]] = defaultdict(list)

    def watch(work, *args: object) -> threading.Thread:  # type: ignore[no-untyped-def]
        def body() -> None:
            try:
                work(*args)
            except BaseException as exc:
                failures.append(exc)

        thread = threading.Thread(target=body, daemon=True)
        thread.start()
        return thread

    def chat(index: int) -> None:
        dice = random.Random(seed * 100 + index)
        first = f"pedido {index} zero"
        outcome = runs.create("repo", first)
        assert outcome.status == 201, outcome.body
        agent_id = json.loads(outcome.body)["agentId"]
        accepted[agent_id].append(first)
        for turn in range(ROUNDS):
            text = f"pedido {index} volta{turn}"
            outcome = runs.send(agent_id, text, delivery=dice.choice(["queue", "steer"]))
            # 409: outra ação da mesma conversa (a fila saindo, um cancelar) está em curso.
            assert outcome.status in {200, 201, 409}, outcome.body
            if outcome.status != 409:
                accepted[agent_id].append(text)
            active = runs.board.active(agent_id)
            if active is not None and dice.random() < 0.3:
                assert runs.cancel(agent_id, active.run_id).status in {200, 404, 409}
            time.sleep(dice.uniform(0, 0.01))

    def read_document() -> None:
        while not done.is_set():
            document = runs.editor_document()
            chat_id = str(document["focused"]).removeprefix("agent-")
            found = {match[0] for match in TAG.findall(str(document["threadHtml"]).replace("&lt;", "<").replace("&gt;", ">"))}
            assert found <= {chat_id}, (chat_id, found)

    def read_phone(index: int) -> None:
        while not done.is_set():
            agent_id = f"agent-{index}"
            active = runs.board.active(agent_id)
            if active is None:
                time.sleep(0.001)
                continue
            outcome = runs.follow(agent_id, active.run_id)
            assert outcome.status in {200, 404}, outcome.body
            assert {match[0] for match in TAG.findall(outcome.body)} <= {str(index)}

    def change_tabs() -> None:
        while not done.is_set():
            runs.editor_act({"action": "select", "id": f"agent-{random.randrange(CHATS)}"})
            time.sleep(0.002)

    def settle() -> None:
        while not done.is_set():
            runs.settle()
            time.sleep(0.001)

    def busy() -> bool:
        # Entre o fim de uma run e a próxima da fila, o quadro fica sem run em curso: o envio ainda está marcado.
        with runs.state.lock:
            return runs.board.any_running() or bool(runs.state.inflight)

    limit = time.monotonic() + DEADLINE
    chats = [watch(chat, index) for index in range(CHATS)]
    readers = [watch(read_document), watch(read_document), watch(change_tabs), watch(settle)]
    readers += [watch(read_phone, index) for index in range(CHATS)]
    for thread in chats:
        thread.join(max(0.0, limit - time.monotonic()))
    assert not any(thread.is_alive() for thread in chats), "uma conversa travou"
    while busy() and time.monotonic() < limit and not failures:
        time.sleep(0.005)
    done.set()
    for thread in readers:
        thread.join(max(0.0, limit - time.monotonic()))
    assert failures == []
    assert not any(thread.is_alive() for thread in readers), "uma leitura travou"
    assert port.faults == []
    assert not runs.board.any_running()
    assert not runs.state.inflight and not runs.state.cancelling

    assert len(port.owner) == CHATS
    repeated = [text for text, count in Counter(port.received).items() if count > 1]
    assert repeated == []
    for agent_id, chat_id in port.owner.items():
        thread = runs.board.thread(agent_id)
        # Todo pedaço que a porta entregou está no fio desta conversa, uma vez e na ordem.
        text = "".join(line.text for line in thread if line.kind == "assistant")
        assert TAG.findall(text) == [(chat_id, str(number)) for number in range(len(port.emitted[agent_id]))]
        # Todo pedido aceito está no fio uma vez; o que a porta não recebeu está marcado como descartado.
        users = [line for line in thread if line.kind == "user"]
        assert Counter(line.text for line in users) == Counter(accepted[agent_id])
        # Falha conhecida (design da `dividir-classes`): a run que acaba durante um direcionar aceito deixa a fila parada
        # até o próximo envio. O pedido não se perde: segue em `pending_followups`.
        stuck = {text for run in runs.board.runs_of(agent_id) for text in run.pending_followups}
        for line in users:
            waiting = line.state in {"queued", "steer"} and line.text in stuck
            places = [line.text in port.received, line.state == "dropped", waiting]
            assert places.count(True) == 1, (line.text, line.state, places)
