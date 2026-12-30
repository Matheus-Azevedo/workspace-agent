"""Os diretórios do espaço e os checkouts abertos no lugar deles."""

from __future__ import annotations

from pathlib import Path

from workspace_agent.agent.run_state import RunState
from workspace_agent.agent.run_types import IsDir
from workspace_agent.core.domain import Folder, LocalRun, Scope


class RunRoots:
    """Os diretórios do espaço e os checkouts abertos no lugar deles."""

    def __init__(self, state: RunState, scope: Scope, is_dir: IsDir) -> None:
        self.state = state
        # Espaço, conta e raízes deste runtime. Lido uma vez na subida; não muda.
        self.scope = scope
        self.is_dir = is_dir
        # Caminho do repositório → checkout aberto por /worktree. Substitui só a raiz desse repositório.
        self.checkouts: dict[str, str] = {}

    def key(self) -> tuple[str, str]:
        return self.scope.space_name, self.scope.account

    def space_main(self, name: str) -> Folder | None:
        if not name.strip() or name.strip() != self.scope.space_name:
            return None
        return self.scope.main

    def paths(self) -> list[str]:
        """As raízes do espaço que existem, a principal primeiro."""
        main = self.scope.main
        return [item.path for item in self.scope.roots if item is main or self.is_dir(item.path)]

    def _checkout_for(self, root: str) -> str:
        base = Path(root)
        for repo, checkout in self.checkouts.items():
            owner = Path(repo)
            if (owner == base or base in owner.parents) and self.is_dir(checkout):
                return checkout
        return ""

    def effective(self) -> tuple[str, tuple[str, ...]]:
        """`cwd` na raiz principal e `dirs` nas outras; o checkout substitui só a raiz do repositório dele."""
        paths = [self._checkout_for(path) or path for path in self.paths()]
        if not paths:
            return "", ()
        return paths[0], tuple(dict.fromkeys(item for item in paths[1:] if item != paths[0]))

    def for_conversation(self, owned: LocalRun | None) -> tuple[str, tuple[str, ...]]:
        """A conversa volta no `cwd` em que nasceu: o armazém do agente é escopado por ele."""
        if owned is not None and owned.cwd:
            dirs = tuple(item for item in owned.dirs if item != owned.cwd and self.is_dir(item))
            return owned.cwd, dirs
        return self.effective()

    def last_checkout(self) -> str:
        return next(reversed(self.checkouts.values()), "") if self.checkouts else ""

    def path_of(self, agent_id: str) -> str:
        """O `cwd` da conversa; sem ele, a raiz principal efetiva do espaço."""
        owned = next((item for item in self.state.board.listed() if item.agent_id == agent_id), None)
        if owned is not None and owned.cwd:
            return owned.cwd
        return self.effective()[0]
