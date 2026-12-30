"""As conversas: criar, enviar, puxar a resposta, fila, direcionar e cancelar."""

from __future__ import annotations

import inspect
import threading
from collections.abc import Callable
from pathlib import Path

from workspace_agent.agent.chat import NOTICE_EMPTY, QUEUE_DROPPED_MARK, REFUSED
from workspace_agent.agent.chat_tabs import ChatTabs
from workspace_agent.agent.commands import expand_command
from workspace_agent.agent.model_choice import ModelChoice, conversation_model, model_record
from workspace_agent.agent.run_questions import RunQuestions
from workspace_agent.agent.run_roots import RunRoots
from workspace_agent.agent.run_state import RunState
from workspace_agent.agent.run_types import (
    CANCELLING,
    MESSAGES,
    ORPHAN_CODE,
    Outcome,
    ReadKey,
    RunRequest,
    SENDING,
    as_json,
    explain,
    plain_text,
)
from workspace_agent.agent.transcript import absorb, coalesce, render_line, without_shared
from workspace_agent.core.domain import AgentGone, KeyGate, LocalRun, RunLine

ORPHAN_NOTE = "A run perdeu o processo dono ao reiniciar e foi cancelada."
REATTACHING = "Reconectando a run. Tente de novo em instantes."
CANCEL_TIMEOUT = "O Cursor não confirmou o cancelamento. Tente de novo."
# Quanto o cancelar espera um pull já em curso da mesma run: acima do prazo do pull na porta (5 s).
PULL_WAIT = 6.0
ERROR_LIMIT = 300


def carry(owned: LocalRun, item: LocalRun) -> None:
    """A run seguinte do mesmo agente herda a conversa: conta, modo, título, aba, modelo e raízes."""
    item.account = owned.account
    item.mode = owned.mode
    item.title = owned.title
    item.tab_open = owned.tab_open
    item.model_id = owned.model_id
    item.model_params = owned.model_params
    item.cwd = owned.cwd
    item.dirs = owned.dirs
    # A fila que ficou com a run anterior (devolvida por um flush que achou o agente ocupado) segue com a nova.
    item.pending_followups = owned.pending_followups + item.pending_followups
    owned.pending_followups = []


class Conversations:
    """As conversas: criar, enviar, puxar a resposta, fila, direcionar e cancelar."""

    def __init__(
        self,
        state: RunState,
        roots: RunRoots,
        tabs: ChatTabs,
        model: ModelChoice,
        asking: RunQuestions,
        gate: KeyGate,
        read_key: ReadKey,
    ) -> None:
        self.state = state
        self.roots = roots
        self.tabs = tabs
        self.model = model
        self.asking = asking
        self.gate = gate
        self.read_key = read_key
        self.read_skill: Callable[[str], str | None] = lambda _name: None
        # Um lock de pull por run: puxar uma run pendurada não impede as outras.
        self.pulls: dict[tuple[str, str], threading.Lock] = {}
        # Agente → (a linha editada, o prompt semeado que o SDK recebeu). Só em memória: leva texto da conversa e serve
        # a `_clean_error`, para o erro do SDK não repetir a transcrição. Vale enquanto aquela linha for o último pedido.
        self.seeds: dict[str, tuple[RunLine, str]] = {}

    def create(self, folder_name: str, prompt: str, phone_choice: object | None = None) -> Outcome:
        """Chat novo. `phone_choice` é a escolha do celular, já conferida na lista do espaço; sem ela, a do espaço."""
        if not self.gate.allows_local_run():
            return plain_text(409, "Sem chave gravada, uma run local não começa.")
        if prompt.strip() == "":
            return plain_text(400, "Informe o prompt.")
        main = self.roots.space_main(folder_name)
        if main is None:
            return plain_text(404, "Essa pasta não está na lista.")
        if not self.roots.is_dir(main.path):
            return plain_text(404, "Essa pasta não existe.")
        key = self.read_key()
        if key is None:
            return plain_text(409, "Sem chave gravada, uma run local não começa.")
        prepared, blocked = self.model.prepare(phone_choice)
        if blocked:
            return plain_text(403, NOTICE_EMPTY)
        cwd, dirs = self.roots.effective()
        request = RunRequest(key, cwd, self.for_agent(prompt), dirs)
        request.model = prepared
        request.account = self.roots.scope.account
        # O modo vale o da aba de agora: lido uma vez, antes do I/O, para a troca de aba no meio não gravar outro.
        mode = self.tabs.next_mode()
        request.mode = self.model.sdk_mode(mode)
        try:
            with self.state.io():
                opened = self.state.port.open(request)  # type: ignore[attr-defined]
        except Exception as exc:
            return plain_text(502, explain(exc))
        item = self.state.board.record(opened.agent_id, opened.run_id, "running", self.roots.scope.space_name)
        item.account = request.account
        item.cwd = request.cwd
        item.dirs = tuple(request.dirs)
        item.mode = mode
        # A conversa grava o modelo com que nasceu: a continuação usa esse.
        item.model_id, item.model_params = model_record(prepared)
        item.title = prompt.strip()[:48]
        item.lines.append(RunLine("user", text=prompt.strip()))
        self.tabs.set_focus(self.roots.key(), item.agent_id)
        self.state.changes.bump()
        return as_json(
            201,
            {"agentId": item.agent_id, "runId": item.run_id, "status": item.status},
        )

    def take(
        self, agent_id: str, run_id: str, patient: bool = False, failed: list[BaseException] | None = None
    ) -> bool:
        """Puxa da porta as linhas novas da run em curso. Falso quando a porta falha.

        O pull corre sem a trava do estado. Se outra thread já puxa esta run, volta sem esperar
        (`patient` espera até o prazo do pull: o cancelar quer a linha final). O resultado entra
        de volta conferindo que a run ainda existe. `failed` recebe o erro da porta, para quem
        quer dizer o motivo.
        """
        item = self.state.board.get(agent_id, run_id)
        if item is None or item.status != "running":
            return True
        if item.reattach:
            # A run voltou do disco e ainda não existe na porta: o `pull` levantaria erro. `reattach()` religa e puxa.
            return True
        gate = self.pulls.setdefault((agent_id, run_id), threading.Lock())
        if not gate.acquire(blocking=False):
            if not patient:
                return True
            with self.state.io():
                got = gate.acquire(timeout=PULL_WAIT)
            if not got:
                return True
        settled = False
        try:
            item = self.state.board.get(agent_id, run_id)
            if item is None or item.status != "running" or item.reattach:
                return True
            offset: object = None
            try:
                with self.state.io():
                    fresh = coalesce(list(self.state.port.pull(agent_id, run_id)))  # type: ignore[attr-defined]
                    # Logo depois do pull, com o lock de pull preso: é o offset das linhas que acabaram de sair.
                    offset_of = getattr(self.state.port, "offset_of", None)
                    offset = offset_of(run_id) if callable(offset_of) else None
            except Exception as exc:
                if failed is not None:
                    failed.append(exc)
                return False
            item = self.state.board.get(agent_id, run_id)
            if item is None:
                # A run foi religada a outro id durante o pull (steer enfileirado): as linhas puxadas são da mesma
                # conversa e entram na run que a assumiu. O estado final da run antiga não vale para a nova.
                rebound = self.state.board.active(agent_id)
                if rebound is not None and rebound.status == "running":
                    self.apply_lines(agent_id, rebound, [line for line in fresh if line.kind != "status"])
            else:
                was_running = item.status == "running"
                self.apply_lines(agent_id, item, fresh)
                # Depois das linhas: quem grava lê o offset antes do fio, e o offset nunca passa do que já entrou nele.
                if item.status != "running":
                    item.offset = None
                elif isinstance(offset, str) and offset:
                    item.offset = offset
                settled = was_running and item.status != "running"
        finally:
            gate.release()
        # Com o lock solto: a run que saiu do quadro ou acabou não deixa o lock de pull para trás.
        self.prune_pulls()
        if settled and item is not None:
            self.state.board.release(agent_id, run_id)
            self.asking.questions.skip(agent_id)
            self.flush_followups(item)
            self.state.on_settled(agent_id)
        return True

    def prune_pulls(self) -> None:
        """Esquece o lock de pull das runs que já não estão em curso no quadro (e que ninguém segura)."""
        for key, gate in list(self.pulls.items()):
            item = self.state.board.get(*key)
            if (item is None or item.status != "running") and not gate.locked():
                self.pulls.pop(key, None)

    def apply_lines(self, agent_id: str, item: LocalRun, fresh: list[RunLine]) -> None:
        folder = self.roots.path_of(agent_id)
        for line in fresh:
            if line.kind == "image" and isinstance(line.extra.get("path"), str) and folder:
                path = Path(str(line.extra["path"]))
                line.extra["path"] = str(path if path.is_absolute() else Path(folder) / path)
            if line.kind == "status":
                if line.state == "error":
                    line.text = self._clean_error(agent_id, line.text)
                    line.extra.setdefault("dismissed", False)
                elif line.state == "cancelled" and line.extra.get("code") == ORPHAN_CODE:
                    # Run reanexada cujo processo dono morreu: não é erro, e o fio diz o que houve (`thread_view` a desenha).
                    line.text = ORPHAN_NOTE
                item.lines.append(line)
                if line.state:
                    item.status = line.state
                continue
            absorb(item.lines, line)
        if fresh:
            self.state.on_lines(agent_id)

    def _clean_error(self, agent_id: str, text: str) -> str:
        """O motivo do erro como vai ao fio e ao disco: sem a chave nem trechos do último pedido, e curto.

        O texto vem do SDK e pode ter o prompt, inteiro ou em pedaços. Tira primeiro, corta depois, para um
        pedaço não sobrar na borda.
        """
        try:
            key = self.read_key()
        except Exception:
            key = None
        if key:
            text = text.replace(key, "")
        prompts: list[str] = []
        for line in reversed(self.state.board.thread(agent_id)):
            if line.kind == "user" and line.state == "":
                typed = line.text
                prompts.append(typed)
                try:
                    # O que o SDK recebeu é o pedido já expandido (comando, skill): o erro pode citar esse texto.
                    expanded = self.for_agent(typed)
                except Exception:
                    expanded = typed
                if expanded != typed:
                    prompts.append(expanded)
                break
        seeded = self.seeds.get(agent_id)
        if seeded is not None:
            lines = self.state.board.thread(agent_id)
            last = next((line for line in reversed(lines) if line.kind == "user" and line.state == ""), None)
            if last is seeded[0]:
                # O SDK recebeu a transcrição junto com o pedido: o erro pode citar trechos dela.
                prompts.append(seeded[1])
        text = text[: ERROR_LIMIT * 4]
        for prompt in prompts:
            text = without_shared(text, prompt)
        return text.strip()[:ERROR_LIMIT]

    def settle(self) -> bool:
        """Puxa as runs em curso, sem janela nem celular. Verdadeiro enquanto alguma continua.

        Uma run que a porta não consegue mais puxar (a ponte caiu) não segura o runtime no ar.
        """
        followed = False
        for item in list(self.state.board.listed()):
            active = self.state.board.active(item.agent_id)
            if active is not None and active.status == "running":
                if self.take(active.agent_id, active.run_id) and active.status == "running":
                    followed = True
        return followed and self.state.board.any_running()

    def follow(self, agent_id: str, run_id: str) -> Outcome:
        item = self.state.board.get(agent_id, run_id)
        if item is None:
            return plain_text(404, "Essa run não existe.")
        if item.status == "running":
            # O celular lê o fio inteiro: espera o pull em curso (o de outra leitura) em vez de devolver o fio velho.
            failed: list[BaseException] = []
            if not self.take(agent_id, run_id, patient=True, failed=failed):
                # A mensagem é a do tipo do erro da porta; a frase fixa só vale para o que não cabe em nenhum.
                return plain_text(502, explain(failed[0]) if failed else MESSAGES["other"])
            item = self.state.board.get(agent_id, run_id) or item
            if not item.lines or item.lines[-1].kind != "status":
                item.lines.append(RunLine("status", state=item.status))
        # A linha `summary`, o aviso de transcrição cortada e a nota `checkpoint_restored` (gravada por versão anterior)
        # não vão ao celular: `render_line` os mostraria como `status`.
        body = "\n".join(
            render_line(line)
            for line in self.state.board.thread(agent_id)
            if line.kind != "summary" and line.state not in {"seed_trimmed", "checkpoint_restored"}
        )
        if body:
            body += "\n"
        return plain_text(200, body)

    def send(self, agent_id: str, prompt: str, delivery: str = "steer", own_model: bool = False) -> Outcome:
        """Continua a conversa. Com `own_model` (pedido do celular), a run usa o modelo gravado nela."""
        if not self.state.board.knows(agent_id):
            return plain_text(404, "Essa run não existe.")
        if prompt.strip() == "":
            return plain_text(400, "Informe o prompt.")
        if agent_id in self.state.inflight:
            return plain_text(409, SENDING)
        self.state.inflight.add(agent_id)
        try:
            return self._send(agent_id, prompt, delivery, own_model)
        finally:
            self.state.inflight.discard(agent_id)

    def _send(self, agent_id: str, prompt: str, delivery: str, own_model: bool) -> Outcome:
        active = self.state.board.active(agent_id)
        if active is not None and active.status == "running":
            mode = (delivery or "steer").strip().lower()
            if mode == "queue":
                return self._queue(agent_id, active, prompt)
            if mode == "parallel":
                folder = next(
                    (item.folder for item in self.state.board.listed() if item.agent_id == agent_id),
                    "",
                )
                if not folder:
                    return plain_text(404, "Essa run não existe.")
                return self.create(folder, prompt)
            outcome = self._steer(agent_id, active, prompt)
            current = self.state.board.active(agent_id) or active
            if current.status != "running":
                # A run acabou durante a chamada, e o flush dela deixou a fila por causa do `inflight`.
                self.flush_followups(current, marked=True)
            return outcome
        folder = next((item.folder for item in self.state.board.listed() if item.agent_id == agent_id), "")
        owned = next((item for item in self.state.board.listed() if item.agent_id == agent_id), None)
        prepared, blocked = self.model.prepare(conversation_model(owned) if own_model else None)
        if blocked:
            return plain_text(403, NOTICE_EMPTY)
        try:
            run_id = self._continue(agent_id, prompt, prepared, owned)
        except AgentGone:
            return plain_text(404, "O agente salvo não foi encontrado.")
        except Exception as exc:
            return plain_text(502, explain(exc))
        if not self.state.board.knows(agent_id):
            # A conversa saiu do quadro durante a chamada (conta apagada, espaço trocado).
            return plain_text(404, "Essa run não existe.")
        item = self.state.board.record(agent_id, run_id, "running", folder)
        if owned is not None:
            carry(owned, item)
        item.lines.append(RunLine("user", text=prompt.strip()))
        # O prompt semeado da edição só serve ao erro da primeira run do agente novo.
        self.seeds.pop(agent_id, None)
        self.state.changes.bump()
        return as_json(
            201,
            {"agentId": item.agent_id, "runId": item.run_id, "status": item.status},
        )

    def cancel(self, agent_id: str, run_id: str) -> Outcome:
        item = self.state.board.get(agent_id, run_id)
        if item is None:
            return plain_text(404, "Essa run não existe.")
        if item.status != "running":
            return plain_text(409, "Essa run já não pode ser cancelada.")
        if item.reattach:
            # A porta ainda não tem esta run: o cancelar falharia sem dizer por quê.
            return plain_text(409, REATTACHING)
        if agent_id in self.state.cancelling:
            return plain_text(409, CANCELLING)
        self.state.cancelling.add(agent_id)
        try:
            return self._cancel(agent_id, run_id, item)
        finally:
            self.state.cancelling.discard(agent_id)

    def _cancel(self, agent_id: str, run_id: str, item: LocalRun) -> Outcome:
        self.asking.questions.skip(agent_id)
        # A fila sai já, para um fim natural da run durante a espera não a enviar; volta se o cancelar falhar.
        waiting = item.pending_followups
        item.pending_followups = []
        try:
            # A porta devolve o estado final quando o SDK confirmou o término; `None` conta como confirmado.
            with self.state.io():
                self.state.port.cancel(agent_id, run_id)  # type: ignore[attr-defined]
        except Exception as exc:
            if getattr(exc, "code", "other") == "other":
                # Uma run que acabou na janela já não aceita cancelar (e a porta pode tê-la esquecido):
                # o pull final diz o estado real.
                self.take(agent_id, run_id, patient=True)
            if item.status == "running":
                # A run segue em curso: a fila volta, e só para um item que ainda está em curso.
                item.pending_followups = waiting + item.pending_followups
                if getattr(exc, "code", "") == "timeout":
                    return plain_text(504, CANCEL_TIMEOUT)
                return plain_text(502, explain(exc))
            # Terminou sozinha enquanto cancelava: o resultado é o estado real, e a fila segue descartada.
            if waiting:
                self._drop_queue(agent_id, item, waiting)
            self.state.changes.bump()
            return as_json(200, {"status": item.status})
        if waiting:
            self._drop_queue(agent_id, item, waiting)
        # Último pull: traz a linha final do SDK (`cancelled`) e solta a run.
        self.take(agent_id, run_id, patient=True)
        if item.status == "running":
            item.status = "cancelled"
            self.state.board.release(agent_id, item.run_id)
            item.lines.append(RunLine("status", state="cancelled"))
            self.prune_pulls()
            self.state.on_settled(agent_id)
        self.state.changes.bump()
        return as_json(200, {"status": item.status})

    def _drop_queue(self, agent_id: str, item: LocalRun, waiting: list[str]) -> None:
        """Cancelar descarta a fila «Na fila». Os pedidos ficam no fio, marcados, e uma linha avisa."""
        left = list(waiting)
        for line in reversed(self.state.board.thread(agent_id)):
            if line.kind == "user" and line.state in {"queued", "steer"} and line.extra.get("followup") and line.text in left:
                left.remove(line.text)
                line.state = "dropped"
        item.lines.append(RunLine("status", text=QUEUE_DROPPED_MARK, state="queue_dropped"))

    def _queue(self, agent_id: str, active: LocalRun, prompt: str) -> Outcome:
        if agent_id in self.state.cancelling:
            # A fila foi descartada com o cancelar: o que entrar agora escaparia do descarte.
            return plain_text(409, CANCELLING)
        text = prompt.strip()
        active.pending_followups.append(text)
        active.lines.append(RunLine("user", text=text, state="queued", extra={"followup": True}))
        self.state.changes.bump()
        return as_json(
            200,
            {"agentId": agent_id, "runId": active.run_id, "status": "running"},
        )

    def _steer(self, agent_id: str, active: LocalRun, prompt: str) -> Outcome:
        steer = getattr(self.state.port, "steer", None)
        if steer is None:
            return plain_text(422, REFUSED)
        text = prompt.strip()
        try:
            with self.state.io():
                accepted = steer(agent_id, active.run_id, self.for_agent(prompt))
        except Exception as exc:
            return plain_text(502, explain(exc, entered=False))
        if accepted is False:
            return plain_text(422, REFUSED)
        if accepted == "followup":
            if agent_id in self.state.cancelling or active.status == "cancelled":
                # Cancelar em curso (ou feito): o texto não vira continuação depois do Parar.
                return plain_text(409, CANCELLING)
            # SDK: a run não engoliu o texto agora — entra quando ela terminar.
            active.pending_followups.append(text)
            active.lines.append(RunLine("user", text=text, state="steer", extra={"followup": True}))
            if active.status != "running":
                # A run acabou durante a chamada: ninguém mais vai soltar a fila. O `send` já marcou `state.inflight`.
                self.flush_followups(active, marked=True)
            self.state.changes.bump()
            return as_json(
                200,
                {"agentId": agent_id, "runId": active.run_id, "status": "running"},
            )
        if isinstance(accepted, str):
            rebound = self.state.board.rebind(agent_id, active.run_id, accepted)
            if rebound is not None:
                active = rebound
                self.prune_pulls()
        active.lines.append(RunLine("user", text=text, state="steer"))
        self.state.changes.bump()
        return as_json(
            200,
            {"agentId": agent_id, "runId": active.run_id, "status": "running"},
        )

    def waiting_lines(self, agent_id: str, waiting: list[str]) -> list[RunLine]:
        """As linhas «Na fila» dos textos de `waiting`. Casa de trás para a frente, como em `_drop_queue`."""
        left = list(waiting)
        found: list[RunLine] = []
        for line in reversed(self.state.board.thread(agent_id)):
            if line.kind == "user" and line.state in {"queued", "steer"} and line.extra.get("followup") and line.text in left:
                left.remove(line.text)
                if line.state == "queued":
                    found.append(line)
        return found[::-1]

    def _take_line(self, agent_id: str, line: RunLine) -> tuple[LocalRun, int] | None:
        """Tira a linha do fio e devolve a run e a posição em que estava; `None` se ela já não está lá."""
        for run in self.state.board.runs_of(agent_id):
            if line in run.lines:
                index = run.lines.index(line)
                del run.lines[index]
                return run, index
        return None

    def send_now(self, agent_id: str, text: str) -> Outcome:
        """«Enviar já»: tira um pedido da fila da run em curso e o direciona. Fora da fila, não faz nada."""
        active = self.state.board.active(agent_id)
        line = None
        if active is not None and active.status == "running" and text in active.pending_followups:
            waiting = self.waiting_lines(agent_id, active.pending_followups)
            line = next((entry for entry in waiting if entry.text == text), None)
        if active is None or line is None:
            return as_json(200, {"sent": False})
        if agent_id in self.state.inflight:
            return plain_text(409, SENDING)
        if agent_id in self.state.cancelling:
            return plain_text(409, CANCELLING)
        position = active.pending_followups.index(text)
        del active.pending_followups[position]
        taken = self._take_line(agent_id, line)
        self.state.inflight.add(agent_id)
        try:
            outcome = self._steer(agent_id, active, text)
            current = self.state.board.active(agent_id) or active
            if outcome.status >= 400:
                # Não entrou: o pedido volta à fila, ou fica descartado se a run foi cancelada na espera.
                if taken is not None:
                    taken[0].lines.insert(taken[1], line)
                if agent_id in self.state.cancelling or current.status == "cancelled":
                    line.state = "dropped"
                else:
                    current.pending_followups.insert(position, text)
            elif text in current.pending_followups:
                # O SDK pediu para esperar a run acabar: «já» ainda é o primeiro da fila.
                current.pending_followups.remove(text)
                current.pending_followups.insert(0, text)
            if current.status != "running":
                # A run acabou durante a chamada, e o flush dela deixou a fila por causa do `state.inflight`.
                self.flush_followups(current, marked=True)
        finally:
            self.state.inflight.discard(agent_id)
        self.state.changes.bump()
        self.state.on_lines(agent_id)
        return outcome

    def flush_followups(self, finished: LocalRun, marked: bool = False) -> None:
        """Depois que a run acaba, manda o que o SDK pediu como follow-up.

        `marked`: o chamador (o `send` do steer) já marcou o agente em `state.inflight`. Fora isso, a espera pelo SDK
        marca o agente aqui, para um `send` do usuário não abrir outra run ao mesmo tempo.
        """
        pending = [item for item in finished.pending_followups if item.strip()]
        finished.pending_followups = []
        if not pending:
            return
        agent_id = finished.agent_id
        if not self.state.board.knows(agent_id):
            # A conversa saiu do quadro (conta apagada, aba de rascunho): não se recria.
            return
        active = self.state.board.active(agent_id)
        if active is not None and active is not finished and active.status == "running":
            # Outra run já assumiu o agente: a fila segue com ela e sai quando ela acabar.
            active.pending_followups = pending + active.pending_followups
            return
        if not marked and agent_id in self.state.inflight:
            # Um envio do usuário está em curso: ele adota a fila (`carry`) ao abrir a run.
            finished.pending_followups = pending
            return
        text = pending[0]
        rest = pending[1:]
        prepared, blocked = self.model.prepare()
        if blocked:
            self.tabs.error = NOTICE_EMPTY
            return
        if not marked:
            self.state.inflight.add(agent_id)
        try:
            run_id = self._continue(agent_id, text, prepared, finished)
        except AgentGone:
            self.tabs.error = "O agente salvo não foi encontrado."
            return
        except Exception as exc:
            self.tabs.error = explain(exc)
            return
        finally:
            if not marked:
                self.state.inflight.discard(agent_id)
        if not self.state.board.knows(agent_id):
            return
        sent = next((line for line in self.waiting_lines(agent_id, pending) if line.text == text), None)
        item = self.state.board.record(agent_id, run_id, "running", finished.folder)
        carry(finished, item)
        item.pending_followups = rest + item.pending_followups
        # A linha do usuário já entrou no fio. A que saiu da fila vira mensagem comum, na run que a atende.
        if sent is not None and self._take_line(agent_id, sent) is not None:
            sent.state = ""
            sent.extra.pop("followup", None)
            item.lines.append(sent)
        self.state.changes.bump()

    def _continue(self, agent_id: str, prompt: str, model: object, owned: LocalRun | None) -> str:
        expanded = self.for_agent(prompt)
        if self._should_resume(agent_id):
            key = self.read_key() or ""
            cwd, dirs = self.roots.for_conversation(owned)
            request = RunRequest(key, cwd, expanded, dirs)
            request.model = model
            request.account = (owned.account if owned is not None else "") or self.roots.scope.account
            request.agent_id = agent_id
            request.mode = self.model.sdk_mode(owned.mode if owned is not None else "Agente")
            with self.state.io():
                return self.state.port.resume(request)  # type: ignore[attr-defined]
        mode = self.model.sdk_mode(owned.mode if owned is not None else "Agente") or "agent"
        sender = self.state.port.send  # type: ignore[attr-defined]
        try:
            accepted = inspect.signature(sender).parameters
        except (TypeError, ValueError):
            accepted = {}
        # Só a porta que declara `mode` o recebe.
        extra: dict[str, object] = {"mode": mode} if "mode" in accepted else {}
        with self.state.io():
            return sender(agent_id, expanded, **extra)

    def _should_resume(self, agent_id: str) -> bool:
        if getattr(self.state.port, "resume", None) is None:
            return False
        live = getattr(self.state.port, "live", None)
        if live is None:
            return False
        return not live(agent_id)

    def for_agent(self, prompt: str) -> str:
        stripped = prompt.strip()
        roots = self.roots.paths()
        if not roots:
            return stripped
        expanded = expand_command(roots, prompt)
        if expanded != stripped:
            return expanded
        if not stripped.startswith("/"):
            return stripped
        token, _, extra = stripped.partition(" ")
        skill_name = token[1:]
        body = self.read_skill(skill_name) if callable(self.read_skill) else None
        if not body:
            return stripped
        if extra.strip() == "":
            return body
        return f"{body}\n\n{extra.strip()}"
