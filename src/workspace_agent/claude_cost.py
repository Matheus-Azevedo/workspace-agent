"""Gasto da organização na API de uso e custo da Anthropic, lido com a chave Admin (D25).

A rede é injetável. Nada aqui grava nem registra a chave nem o corpo da resposta.
"""

from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation

ANALYTICS_URL = "https://api.anthropic.com/v1/organizations/analytics/cost"
LEGACY_URL = "https://api.anthropic.com/v1/organizations/cost_report"
API_VERSION = "2023-06-01"
ANALYTICS_BETA = "analytics-usage-cost-2026-08-24"

OpenUrl = Callable[..., object]


class Unavailable(Exception):
    """A organização não tem o relatório novo: a leitura cai para o antigo."""


class Refused(Exception):
    """401 ou 403: a chave não é de administrador."""


class Unreadable(Exception):
    """Rede, outro código ou corpo ilegível."""


def month_start(now: datetime | None = None) -> datetime:
    moment = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    return moment.replace(day=1, hour=0, minute=0, second=0, microsecond=0)


def _stamp(moment: datetime) -> str:
    return moment.strftime("%Y-%m-%dT%H:%M:%SZ")


def fetch_analytics(admin_key: str, open_url: OpenUrl | None, now: datetime | None = None) -> dict[str, object]:
    """`GET /v1/organizations/analytics/cost` do início do mês UTC, sem `group_by`, e devolve o JSON."""
    query = urllib.parse.urlencode({"starting_at": _stamp(month_start(now))})
    return _get(f"{ANALYTICS_URL}?{query}", admin_key, open_url, beta=True)


def _get(url: str, admin_key: str, open_url: OpenUrl | None, *, beta: bool) -> dict[str, object]:
    headers = {"Accept": "application/json", "x-api-key": admin_key, "anthropic-version": API_VERSION}
    if beta:
        headers["anthropic-beta"] = ANALYTICS_BETA
    request = urllib.request.Request(url, headers=headers, method="GET")
    opener = open_url or urllib.request.urlopen
    try:
        with opener(request, timeout=15) as response:
            status = int(getattr(response, "status", 200))
            raw = response.read()
    except urllib.error.HTTPError as error:
        if error.code in (401, 403):
            raise Refused from None
        if beta and error.code in (400, 404) and _unavailable(error):
            raise Unavailable from None
        raise Unreadable from None
    except (urllib.error.URLError, TimeoutError, OSError):
        raise Unreadable from None
    if status != 200:
        raise Unreadable
    try:
        payload = json.loads(raw.decode("utf-8")) if isinstance(raw, (bytes, bytearray)) else raw
    except (UnicodeError, ValueError):
        raise Unreadable from None
    if not isinstance(payload, dict):
        raise Unreadable
    return payload


def _unavailable(error: urllib.error.HTTPError) -> bool:
    """404 sempre vale como «sem o relatório novo». 400 só com texto de indisponível no corpo (o formato não está na doc)."""
    if error.code == 404:
        return True
    try:
        text = error.read().decode("utf-8", "replace").lower()
    except (OSError, ValueError, AttributeError):
        return False
    return "not available" in text or "unavailable" in text or "not supported" in text


def cents_to_usd(amount: object) -> Decimal | None:
    """`amount` vem em centavos, como texto decimal. Lixo vira `None`."""
    try:
        value = Decimal(str(amount))
    except (InvalidOperation, ValueError):
        return None
    return value / 100 if value.is_finite() else None


def shape_analytics(payload: dict[str, object]) -> dict[str, object]:
    """`{"usd": "12.34", "refreshed": "...Z"}` ou `{"empty": True}` quando a Anthropic ainda não tem dado do mês."""
    rows = payload.get("data")
    refreshed = payload.get("data_refreshed_at")
    rows = rows if isinstance(rows, list) else []
    if not rows and not refreshed:
        return {"empty": True}
    total = Decimal(0)
    for row in rows:
        cost = row.get("cost") if isinstance(row, dict) else None
        usd = cents_to_usd(cost.get("amount")) if isinstance(cost, dict) else None
        if usd is not None:
            total += usd
    return {"usd": f"{total:.2f}", "refreshed": refreshed if isinstance(refreshed, str) else ""}


def _legacy(admin_key: str, open_url: OpenUrl | None, now: datetime | None) -> dict[str, object]:
    """Relatório antigo: um balde por dia, até a última meia-noite UTC. O mês cabe em 31 baldes."""
    start = month_start(now)
    query = urllib.parse.urlencode({"starting_at": _stamp(start), "bucket_width": "1d", "limit": 31})
    payload = _get(f"{LEGACY_URL}?{query}", admin_key, open_url, beta=False)
    buckets = payload.get("data")
    total = Decimal(0)
    last = ""
    for bucket in buckets if isinstance(buckets, list) else []:
        if not isinstance(bucket, dict):
            continue
        end = bucket.get("ending_at")
        if isinstance(end, str) and end > last:
            last = end
        results = bucket.get("results")
        for item in results if isinstance(results, list) else []:
            usd = cents_to_usd(item.get("amount")) if isinstance(item, dict) else None
            if usd is not None:
                total += usd
    if not last:
        return {"empty": True}
    return {"usd": f"{total:.2f}", "refreshed": last, "legacy": True}


def read_org_cost(
    admin_key: str,
    open_url: OpenUrl | None = None,
    now: datetime | None = None,
) -> dict[str, object] | None:
    """O gasto do mês da organização, ou `None` se não leu. O leitor do `PeriodCache` da D25."""
    if not admin_key.strip():
        return None
    try:
        try:
            return shape_analytics(fetch_analytics(admin_key, open_url, now))
        except Unavailable:
            return _legacy(admin_key, open_url, now)
    except (Refused, Unreadable):
        return None
