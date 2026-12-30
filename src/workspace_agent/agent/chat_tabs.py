"""As abas do chat: a conversa em foco, abrir e fechar, e os avisos da última ação."""

from __future__ import annotations

from workspace_agent.agent.chat import MODES, REFUSED
from workspace_agent.agent.run_roots import RunRoots
from workspace_agent.agent.run_state import RunState
from workspace_agent.agent.run_types import Outcome
from workspace_agent.core.domain import LocalRun


class ChatTabs:
    """As abas do chat: a conversa em foco, abrir e fechar, e os avisos da última ação."""

    def __init__(self, state: RunState, roots: RunRoots) -> None:
        self.state = state
        self.roots = roots
        self.focus: dict[tuple[str, str], str] = {}
        self._drafts = 0
        self.refused = ""
        self.error = ""

    def ensure(self) -> None:
        folder, account = self.roots.key()
        items = [
            item
            for item in self.state.board.listed()
            if item.folder == folder and item.account == account
        ]
        if any(item.tab_open for item in items):
            return
        draft = next((item for item in items if item.agent_id.startswith("draft-")), None)
        if draft is None:
            self.new()
            return
        draft.tab_open = True
        self.set_focus((folder, account), draft.agent_id)

    def set_focus(self, key: tuple[str, str], agent_id: str) -> None:
        """Muda a conversa em foco; vazio é nenhuma."""
        if agent_id:
            self.focus[key] = agent_id
        else:
            self.focus.pop(key, None)

    def focused(self, items: list[LocalRun] | None = None) -> LocalRun | None:
        folder, account = self.roots.key()
        if items is None:
            items = [
                item
                for item in self.state.board.listed()
                if item.folder == folder and item.account == account
            ]
        focus_id = self.focus.get((folder, account), "")
        found = next((item for item in items if item.agent_id == focus_id and item.tab_open), None)
        if found is not None:
            return found
        opened = [item for item in items if item.tab_open]
        if not opened:
            return None
        self.set_focus((folder, account), opened[-1].agent_id)
        return opened[-1]

    def new(self) -> None:
        folder, account = self.roots.key()
        self._drafts += 1
        agent_id = f"draft-{self._drafts}"
        item = LocalRun(agent_id, agent_id, "idle", folder, account)
        item.title = "Novo chat"
        self.state.board.hold(item)
        self.set_focus((folder, account), agent_id)

    def close(self, agent_id: str) -> None:
        if agent_id.startswith("draft-"):
            self.state.board.drop_agent(agent_id)
        for item in self.state.board.listed():
            if item.agent_id == agent_id:
                item.tab_open = False
        folder, account = self.roots.key()
        if self.focus.get((folder, account)) == agent_id:
            self.set_focus((folder, account), "")

    def reopen(self, agent_id: str) -> None:
        folder, account = self.roots.key()
        for item in self.state.board.listed():
            if item.agent_id == agent_id and item.folder == folder and item.account == account:
                item.tab_open = True
                self.set_focus((folder, account), agent_id)

    def select(self, agent_id: str) -> None:
        folder, account = self.roots.key()
        if any(item.agent_id == agent_id and item.tab_open for item in self.state.board.listed()):
            self.set_focus((folder, account), agent_id)

    def set_mode(self, mode: str) -> None:
        names = {name for name, _detail in MODES}
        if mode not in names:
            return
        item = self.focused()
        if item is not None:
            item.mode = mode

    def dismiss_error(self) -> None:
        """O X do aviso de erro: marca a última linha de erro da conversa em foco como dispensada. Grava com a conversa."""
        focus = self.focused()
        if focus is None:
            return
        for line in reversed(self.state.board.thread(focus.agent_id)):
            if line.kind == "status" and line.state == "error":
                line.extra["dismissed"] = True
                return

    def keep(self, outcome: Outcome) -> None:
        if outcome.body == REFUSED:
            self.refused = REFUSED
        elif outcome.status >= 400:
            self.error = outcome.body

    def next_mode(self) -> str:
        focus = self.focused()
        if focus is None:
            return "Agente"
        return focus.mode or "Agente"
