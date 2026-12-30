"""O que o documento lê fora da memória: modelos, consumo, regras, skills e comandos."""

from __future__ import annotations

import logging
import threading
import time
from collections.abc import Callable

from workspace_agent.agent.commands import listed_commands
from workspace_agent.agent.run_roots import RunRoots
from workspace_agent.agent.run_state import RunState
from workspace_agent.agent.run_types import ReadModel

_LOG = logging.getLogger(__name__)
# Quanto vale a leitura das fontes do documento (modelos, regras, skills, comandos `/`). O menu `/` não dispara ação e
# os comandos aninhados não mudam o `mtime` das raízes: o prazo curto é o que traz a edição feita fora do app.
SOURCES_TTL = 2.0


def _same(old: object, new: tuple[object, ...]) -> bool:
    return all(before is now for before, now in zip(old, new))  # type: ignore[call-overload]


class ContextSources:
    """O que o documento lê fora da memória: modelos, consumo, regras, skills e comandos.

    Tem trava própria, que nunca é segurada durante a leitura. Quem usa as duas pede antes a do estado.
    """

    def __init__(self, state: RunState, roots: RunRoots, read_model: ReadModel | None) -> None:
        self.state = state
        self.roots = roots
        self.read_model = read_model if read_model is not None else (lambda: "auto")
        self.read_period = lambda: None
        self.read_models = lambda: []
        self.context_bits = lambda: {"skillsText": "", "rulesText": "", "toolsText": "", "mcpText": ""}
        self.skills_for: Callable[[], list[dict[str, str]]] = lambda: []
        # Fontes do documento lidas em disco (ou na rede), sempre sem a trava do estado.
        self._kept: tuple[float, dict[str, object]] | None = None
        # Anda a cada invalidação: a leitura que começou antes dela não grava o resultado velho.
        self._generation = 0
        self._lock = threading.Lock()
        self._refreshing = False
        self.clock: Callable[[], float] = time.monotonic

    def _readers(self) -> tuple[object, ...]:
        """Trocar um leitor (ou o escopo) vale como invalidar: a leitura guardada é a do leitor antigo."""
        return (
            self.read_models,
            self.context_bits,
            self.read_model,
            self.read_period,
            self.skills_for,
            self.roots.is_dir,
            self.roots.scope,
        )

    def known(self) -> dict[str, object] | None:
        """A última leitura das fontes, mesmo vencida, sem E/S: quem segura a trava (enviar, trocar modelo) usa esta."""
        with self._lock:
            cached = self._kept
        if cached is None or not _same(cached[1]["readers"], self._readers()):
            return None
        return cached[1]

    def invalidate(self) -> None:
        """A próxima montagem do documento relê modelos, regras, skills e comandos (ação que os muda)."""
        with self._lock:
            self._kept = None
            self._generation += 1

    def read(self) -> dict[str, object]:
        """O que o documento lê fora da memória, lido sem a trava do estado.

        A lista de modelos pode ir à rede; os comandos `/` percorrem as raízes. Por isso a leitura vencida volta na
        hora e é refeita em segundo plano, uma por vez. Sem leitura guardada, quem pede lê e espera: duas ao mesmo
        tempo podem repetir o trabalho, nunca travar (o lock do cache só guarda e devolve o dicionário).
        """
        readers = self._readers()
        with self._lock:
            cached = self._kept
            generation = self._generation
            usable = cached is not None and _same(cached[1]["readers"], readers)
            refresh = usable and not self._refreshing and self.clock() - cached[0] >= SOURCES_TTL
            if refresh:
                self._refreshing = True
        if not usable:
            return self._load(readers, generation)
        if refresh:
            threading.Thread(
                target=self._refresh,
                args=(cached[1], readers, generation),
                name="workspace-agent-fontes",
                daemon=True,
            ).start()
        return cached[1]

    def _refresh(self, old: dict[str, object], readers: tuple[object, ...], generation: int) -> None:
        """Refaz em segundo plano a leitura vencida e acorda o chat quando ela mudou."""
        changed = False
        try:
            changed = self._load(readers, generation) != old
        except Exception as exc:
            _LOG.warning("Não atualizou as fontes do chat (%s).", type(exc).__name__)
            with self._lock:
                # Fica a leitura antiga por mais um prazo, para não tentar de novo a cada documento.
                if self._generation == generation:
                    self._kept = (self.clock(), old)
        finally:
            with self._lock:
                self._refreshing = False
        if changed:
            self.state.changes.bump()

    def _load(self, readers: tuple[object, ...], generation: int) -> dict[str, object]:
        models = list(self.read_models() or [])
        bits = self.context_bits() if callable(self.context_bits) else {}
        main = self.roots.scope.main
        commands = (
            [(item.name, item.label) for item in listed_commands(self.roots.paths())]
            if main is not None and self.roots.is_dir(main.path)
            else []
        )
        skills = self.skills_for() if callable(self.skills_for) else []
        sources: dict[str, object] = {
            "models": models,
            "bits": bits if isinstance(bits, dict) else {},
            "stored": self.read_model(),
            "period": self.read_period(),
            "commands": commands,
            "skills": list(skills or []),
            "readers": readers,
        }
        with self._lock:
            if self._generation == generation:
                self._kept = (self.clock(), sources)
        return sources
