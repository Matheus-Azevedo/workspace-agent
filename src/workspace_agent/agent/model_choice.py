"""O modelo da próxima run: a escolha do espaço, a da conversa e o aviso de troca."""

from __future__ import annotations

from workspace_agent.agent.chat import (
    ACCOUNT_URL,
    AUTO_ROUTER,
    NOTICE_EMPTY,
    NOTICE_LIMIT,
    SPENDING_URL,
    choice_param_map,
    decide_model,
    is_composer,
    merge_model_choice,
    model_identity,
)
from workspace_agent.agent.chat_tabs import ChatTabs
from workspace_agent.agent.context_sources import ContextSources
from workspace_agent.core.domain import LocalRun


def model_record(choice: object) -> tuple[str, tuple[tuple[str, str], ...]]:
    """O modelo que a conversa grava: id (ou `auto`) e os pontos."""
    ident = model_identity(choice)
    if ident is None:
        return "auto", ()
    return ident, tuple(choice_param_map(choice).items())


def conversation_model(owned: LocalRun | None) -> object | None:
    """O modelo gravado na conversa; `None` quando ela não gravou, e vale a escolha do espaço."""
    if owned is None or not owned.model_id:
        return None
    if owned.model_id == "auto":
        return "auto"
    choice: dict[str, object] = {"id": owned.model_id}
    if owned.model_params:
        choice["params"] = [{"id": key, "value": value} for key, value in owned.model_params]
    return choice


class ModelChoice:
    """O modelo da próxima run: a escolha do espaço, a da conversa e o aviso de troca."""

    def __init__(self, sources: ContextSources, tabs: ChatTabs) -> None:
        self.sources = sources
        self.tabs = tabs
        self.save_model = None
        self.notice: str | None = None
        self.notice_hidden = False
        self.override: object | None = None
        self.composer_fallback = "composer-2"

    def prepare(self, wanted: object | None = None, sources: dict[str, object] | None = None) -> tuple[object, bool]:
        """`wanted` vem do celular (chat novo) ou da conversa; sem ele, a escolha do espaço.

        `sources` traz a escolha gravada, a lista e o consumo já lidos fora da trava (`sources.read`).
        """
        if wanted is not None:
            choice = wanted
        elif self.override is not None:
            choice = self.override
        else:
            choice = sources["stored"] if sources is not None else self.sources.read_model()
        # Fora do documento (enviar, chat novo) vale a última leitura da lista e do consumo: a lista
        # pode ir à rede, e aqui a trava está presa. A escolha gravada é um arquivo pequeno e segue lida na hora.
        known = sources if sources is not None else self.sources.known()
        if known is not None:
            period, models = known["period"], known["models"]
        else:
            period, models = self.sources.read_period(), None
        model, notice, blocked = decide_model(choice, period, self._composer_id(models))  # type: ignore[arg-type]
        if notice == NOTICE_LIMIT and not self.notice_hidden:
            self.notice = notice
        elif notice == NOTICE_EMPTY:
            self.notice = notice
        return model, blocked

    def _composer_id(self, models: list[object] | None = None) -> str:
        for model in (models if models is not None else self.sources.read_models()) or []:
            ident = getattr(model, "id", "")
            name = getattr(model, "display_name", "")
            if isinstance(ident, str) and is_composer(ident):
                return ident
            if isinstance(name, str) and name.lower().startswith("composer"):
                return ident if isinstance(ident, str) and ident else name
        return self.composer_fallback

    def shown_notice(self, blocked: bool) -> dict[str, str] | None:
        if self.notice_hidden and not blocked:
            return None
        if self.notice == NOTICE_EMPTY or blocked:
            return {"text": NOTICE_EMPTY, "href": ACCOUNT_URL, "link": "Abrir a conta"}
        if self.notice == NOTICE_LIMIT and not self.notice_hidden:
            return {"text": NOTICE_LIMIT, "href": SPENDING_URL, "link": "Mais uso"}
        return None

    def choose(self, model_id: str, params: object = None) -> None:
        known = self.sources.known()
        models = list(known["models"] if known is not None else self.sources.read_models() or [])  # type: ignore[call-overload]
        if model_id == "auto" and any(getattr(model, "id", None) == AUTO_ROUTER for model in models):
            model_id = AUTO_ROUTER
        choice: object = merge_model_choice(model_id, params, models)
        period = known["period"] if known is not None else self.sources.read_period()
        model, notice, blocked = decide_model(choice, period, self._composer_id(models))
        if notice == NOTICE_LIMIT:
            self.notice_hidden = False
            self.notice = notice
            choice = merge_model_choice(str(model_identity(model) or model), None, models)
        elif blocked:
            self.notice_hidden = False
            self.notice = NOTICE_EMPTY
        else:
            self.notice = None
            self.notice_hidden = False
        self.override = choice
        save = self.save_model
        if save is not None:
            save(choice)
        item = self.tabs.focused()
        if item is not None:
            item.model_id, item.model_params = model_record(choice)

    def set_param(self, param_id: str, value: str) -> None:
        if not param_id or not value:
            return
        prepared, _blocked = self.prepare()
        ident = model_identity(prepared) or "auto"
        current = choice_param_map(prepared)
        current[param_id] = value
        self.choose(ident, [{"id": key, "value": val} for key, val in current.items()])

    def sdk_mode(self, mode: str) -> str:
        if mode == "Plan":
            return "plan"
        return ""
