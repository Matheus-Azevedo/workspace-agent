"""Conferência da chave da API da Anthropic. A rede é injetável; nada aqui grava nem registra a chave."""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from collections.abc import Callable

from workspace_agent import claude_cost
from workspace_agent.models import ModelOption

# `limit=1000` traz a lista inteira numa resposta só (o padrão da API são 20 por página).
MODELS_URL = "https://api.anthropic.com/v1/models?limit=1000"
API_VERSION = "2023-06-01"

OpenUrl = Callable[..., object]


class ClaudeConfirmation:
    """`accepted`, `rejected` (401), `forbidden` (403) ou `offline` (rede ou outro código).

    A mesma resposta de `GET /v1/models` que aceita a chave traz a lista de modelos dela.
    """

    def __init__(self, kind: str, models: list[ModelOption] | None = None) -> None:
        self.kind = kind
        self.models = models if models is not None else []


ClaudeConfirm = Callable[[str], ClaudeConfirmation]


def confirm_claude_key(secret: str, open_url: OpenUrl | None = None) -> ClaudeConfirmation:
    opener = open_url or urllib.request.urlopen
    request = urllib.request.Request(
        MODELS_URL,
        headers={
            "Accept": "application/json",
            "x-api-key": secret,
            "anthropic-version": API_VERSION,
        },
        method="GET",
    )
    try:
        with opener(request, timeout=10) as response:
            status = int(getattr(response, "status", 200))
            raw = response.read()
    except urllib.error.HTTPError as error:
        if error.code == 401:
            return ClaudeConfirmation("rejected")
        if error.code == 403:
            return ClaudeConfirmation("forbidden")
        return ClaudeConfirmation("offline")
    except (urllib.error.URLError, TimeoutError, OSError):
        return ClaudeConfirmation("offline")
    if status != 200:
        return ClaudeConfirmation("offline")
    return ClaudeConfirmation("accepted", models_from(raw))


def claude_models(secret: str, open_url: OpenUrl | None = None) -> list[ModelOption] | None:
    """A lista de modelos Claude da conta (`GET /v1/models`); `None` quando a chave não passa ou a rede falha."""
    found = confirm_claude_key(secret, open_url)
    return found.models if found.kind == "accepted" else None


def models_from(raw: object) -> list[ModelOption]:
    """`{"data": [{"id", "display_name"}]}` vira a lista. Corpo ilegível ou item sem `id` não derruba a conferência."""
    try:
        payload = json.loads(raw.decode("utf-8")) if isinstance(raw, (bytes, bytearray)) else raw
    except (UnicodeError, json.JSONDecodeError):
        return []
    items = payload.get("data") if isinstance(payload, dict) else None
    if not isinstance(items, list):
        return []
    found: list[ModelOption] = []
    for item in items:
        if not isinstance(item, dict):
            continue
        model_id = item.get("id")
        if not isinstance(model_id, str) or not model_id.strip():
            continue
        shown = item.get("display_name")
        found.append(ModelOption(model_id.strip(), shown.strip() if isinstance(shown, str) and shown.strip() else model_id.strip(), (), {}))
    return found


class AdminConfirmation:
    """`accepted` (200, com o primeiro valor em `cost`), `rejected` (401 ou 403) ou `offline`."""

    def __init__(self, kind: str, cost: dict[str, object] | None = None) -> None:
        self.kind = kind
        self.cost = cost


AdminConfirm = Callable[[str], AdminConfirmation]


def confirm_admin_key(secret: str, open_url: OpenUrl | None = None) -> AdminConfirmation:
    """`GET /v1/organizations/analytics/cost` do mês UTC. Só chave Admin passa; a chave comum leva 401 ou 403."""
    try:
        payload = claude_cost.fetch_analytics(secret, open_url)
    except claude_cost.Refused:
        return AdminConfirmation("rejected")
    except claude_cost.Unavailable:
        # A chave é de administrador, mas a organização só tem o relatório antigo: a leitura cai para ele.
        return AdminConfirmation("accepted")
    except claude_cost.Unreadable:
        return AdminConfirmation("offline")
    return AdminConfirmation("accepted", claude_cost.shape_analytics(payload))
