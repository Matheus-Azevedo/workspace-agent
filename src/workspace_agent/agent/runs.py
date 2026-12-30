"""Caso de uso da run local. O domínio não vê a chave nem o SDK."""

from __future__ import annotations

import functools
from collections.abc import Callable
from pathlib import Path

from workspace_agent.agent.chat_tabs import ChatTabs
from workspace_agent.agent.commands import listed_commands
from workspace_agent.agent.context_sources import ContextSources
from workspace_agent.agent.conversations import Conversations
from workspace_agent.agent.editor_chat import EditorChat
from workspace_agent.agent.model_choice import ModelChoice
from workspace_agent.agent.reattach import Reattacher
from workspace_agent.agent.rewrite import Rewriter
from workspace_agent.agent.run_questions import RunQuestions
from workspace_agent.agent.run_roots import RunRoots
from workspace_agent.agent.run_state import RunState
from workspace_agent.agent.run_types import IsDir, Outcome, ReadKey, ReadModel, as_json, plain_text
from workspace_agent.core.domain import Folder, KeyGate, Scope


def _guarded(method: Callable[..., object]) -> Callable[..., object]:
    """Entrada pública de `Runs`: roda com o estado travado (a E/S do SDK solta a trava por dentro)."""

    @functools.wraps(method)
    def wrapper(self: "Runs", *args: object, **kwargs: object) -> object:
        with self.state.lock:
            return method(self, *args, **kwargs)

    return wrapper


class _Forward:
    """Um atributo de uma das partes que o runtime lê ou liga pela própria `Runs`."""

    def __init__(self, part: str) -> None:
        self.part = part

    def __set_name__(self, _owner: type, name: str) -> None:
        self.name = name

    def __get__(self, runs: Runs | None, _owner: type) -> object:
        return self if runs is None else getattr(getattr(runs, self.part), self.name)

    def __set__(self, runs: Runs, value: object) -> None:
        setattr(getattr(runs, self.part), self.name, value)


class Runs:
    """A porta pública das conversas de um espaço: trava o estado e entrega a cada parte."""

    board = _Forward("state")
    port = _Forward("state")
    changes = _Forward("state")
    on_lines = _Forward("state")
    on_settled = _Forward("state")
    retired = _Forward("state")
    is_dir = _Forward("roots")
    read_models = _Forward("sources")
    context_bits = _Forward("sources")
    read_model = _Forward("sources")
    read_period = _Forward("sources")
    skills_for = _Forward("sources")
    clock = _Forward("sources")
    save_model = _Forward("model")
    questions = _Forward("asking")
    worktrees = _Forward("editor")
    image_base = _Forward("editor")
    image_query = _Forward("editor")
    gate = _Forward("conversations")
    read_key = _Forward("conversations")
    read_skill = _Forward("conversations")
    pause = _Forward("reattacher")

    def __init__(
        self,
        scope: Scope,
        gate: KeyGate,
        read_key: ReadKey,
        is_dir: IsDir,
        port: object,
        read_model: ReadModel | None = None,
    ) -> None:
        self.state = RunState(port)
        self.roots = RunRoots(self.state, scope, is_dir)
        self.sources = ContextSources(self.state, self.roots, read_model)
        self.tabs = ChatTabs(self.state, self.roots)
        self.model = ModelChoice(self.sources, self.tabs)
        self.asking = RunQuestions(self.state)
        self.conversations = Conversations(self.state, self.roots, self.tabs, self.model, self.asking, gate, read_key)
        self.rewriter = Rewriter(self.state, self.roots, self.tabs, self.model, self.conversations)
        self.reattacher = Reattacher(self.state, self.roots, self.model, self.asking, self.conversations)
        self.editor = EditorChat(
            self.state,
            self.roots,
            self.sources,
            self.tabs,
            self.model,
            self.asking,
            self.conversations,
            self.rewriter,
        )

    def close(self) -> None:
        closer = getattr(self.state.port, "close", None)
        if closer is not None:
            closer()

    def list_folders(self) -> Outcome:
        """O espaço aparece ao celular como uma pasta: nome do espaço e raiz principal."""
        main = self.roots.scope.main
        folders = [] if main is None or not self.roots.scope.space_name else [
            {"name": self.roots.scope.space_name, "path": main.path}
        ]
        return as_json(200, {"folders": folders})

    def list_commands(self, folder_name: str) -> Outcome:
        main = self.roots.space_main(folder_name)
        if main is None:
            return plain_text(404, "Essa pasta não está na lista.")
        if not self.roots.is_dir(main.path):
            return plain_text(404, "Essa pasta não existe.")
        payload = {
            "commands": [
                {"name": item.name, "description": item.label}
                for item in listed_commands(self.roots.paths())
            ]
        }
        return as_json(200, payload)

    @_guarded
    def create(self, folder_name: str, prompt: str, phone_choice: object | None = None) -> Outcome:
        return self.conversations.create(folder_name, prompt, phone_choice)

    @_guarded
    def list_conversations(self) -> Outcome:
        payload = {
            "conversations": [
                {
                    "agentId": item.agent_id,
                    "runId": item.run_id,
                    "folder": item.folder,
                    "status": item.status,
                    "title": item.title,
                    "open": item.tab_open,
                }
                for item in self.state.board.listed()
                if not item.agent_id.startswith("draft-")
            ]
        }
        return as_json(200, payload)

    @_guarded
    def settle(self) -> bool:
        return self.conversations.settle()

    @_guarded
    def follow(self, agent_id: str, run_id: str) -> Outcome:
        return self.conversations.follow(agent_id, run_id)

    @_guarded
    def send(self, agent_id: str, prompt: str, delivery: str = "steer", own_model: bool = False) -> Outcome:
        return self.conversations.send(agent_id, prompt, delivery, own_model)

    @_guarded
    def summarize(self, agent_id: str) -> Outcome:
        return self.rewriter.summarize(agent_id)

    @_guarded
    def edit(self, agent_id: str, line: object, original: str, text: str) -> Outcome:
        return self.rewriter.edit(agent_id, line, original, text)

    @_guarded
    def pending_question(self, agent_id: str) -> Outcome:
        return self.asking.pending(agent_id)

    @_guarded
    def answer_question(self, agent_id: str, payload: dict[str, object]) -> Outcome:
        return self.asking.answer(agent_id, payload)

    @_guarded
    def cancel(self, agent_id: str, run_id: str) -> Outcome:
        return self.conversations.cancel(agent_id, run_id)

    @_guarded
    def restore(self, path: Path, legacy: tuple[Folder, ...] = ()) -> None:
        self.reattacher.restore(path, legacy)

    @_guarded
    def reattach(self) -> None:
        self.reattacher.reattach()

    @_guarded
    def drop_account(self, account_id: str) -> None:
        self.state.board.drop_account(account_id)
        self.conversations.prune_pulls()
        self.tabs.focus = {key: value for key, value in self.tabs.focus.items() if key[1] != account_id}

    @_guarded
    def rescope(self, scope: Scope) -> bool:
        """Os diretórios do espaço mudaram no Início: vale na hora se não há run em curso.

        A conta e o nome do espaço não mudam. Com run em curso, nada muda e vale na próxima subida.
        """
        if self.state.board.any_running():
            return False
        if scope.account != self.roots.scope.account or scope.space_name != self.roots.scope.space_name:
            return False
        self.roots.scope = scope
        self.sources.invalidate()
        self.state.changes.bump()
        return True

    def scope(self) -> Scope:
        """O escopo recebido na subida. Não lê `folders.json` nem a conta ativa de `accounts.json`."""
        return self.roots.scope

    @_guarded
    def patch(self, agent: str, since: str) -> object:
        """O sufixo de blocos que mudou depois da revisão `since`. Sob a trava, porque `editor_document` atualiza o mesmo estado."""
        return self.editor.snapshots.patch(agent, since)

    @_guarded
    def stale_fields(self, agent: str, since: str) -> set[str] | None:
        """Os campos do topo que mudaram depois de `since`; `None` quando o cliente precisa de tudo."""
        return self.editor.snapshots.stale(agent, since)

    def invalidate_sources(self) -> None:
        self.sources.invalidate()

    def _read_prompt_context(self) -> tuple[str, dict[str, object] | None]:
        """A ocupação que o SDK informou da run mais recente do chat em foco. Chama a porta sem a trava do estado."""
        reader = getattr(self.state.port, "prompt_context", None)
        if not callable(reader):
            return "", None
        with self.state.lock:
            focus = self.tabs.focused()
            if focus is None:
                return "", None
            run_id = (self.state.board.active(focus.agent_id) or focus).run_id
        return run_id, reader(run_id)

    def editor_document(self) -> dict[str, object]:
        sources = self.sources.read()
        context = self._read_prompt_context()
        with self.state.lock:
            return self.editor.document(sources, context)

    def editor_act(self, action: dict[str, object]) -> dict[str, object]:
        """A ação roda com a trava; o documento é montado depois de soltá-la (a leitura das fontes vai ao disco)."""
        with self.state.lock:
            self.editor.act(action)
        if action.get("action") in {"model", "param"}:
            self.sources.invalidate()
        return self.editor_document()

    @_guarded
    def image_file(self, index: int) -> Path | None:
        return self.editor.image_file(index)

    @_guarded
    def send_now(self, agent_id: str, text: str) -> Outcome:
        return self.conversations.send_now(agent_id, text)
