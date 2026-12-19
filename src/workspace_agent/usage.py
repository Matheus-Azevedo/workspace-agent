"""Consumo do período da conta, o mesmo que o painel do Cursor lê. A chave não sai deste módulo."""

from __future__ import annotations

import json
import threading
import time
import urllib.error
import urllib.request
from collections.abc import Callable
from datetime import datetime, timezone

BASE = "https://api2.cursor.sh"
LOADING: dict[str, object] = {"loading": True}
_MONTHS = ("jan.", "fev.", "mar.", "abr.", "mai.", "jun.", "jul.", "ago.", "set.", "out.", "nov.", "dez.")

Post = Callable[[str, str], dict[str, object]]


def post_json(path: str, token: str) -> dict[str, object]:
    request = urllib.request.Request(
        BASE + path,
        data=b"{}",
        method="POST",
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "Connect-Protocol-Version": "1",
            "x-cursor-client-type": "sdk",
        },
    )
    with urllib.request.urlopen(request, timeout=15) as response:  # noqa: S310
        data = json.loads(response.read() or b"{}")
    return data if isinstance(data, dict) else {}


def read_period(api_key: str, post: Post = post_json, today: datetime | None = None) -> dict[str, object] | None:
    """Troca a chave por um token de acesso e lê o período. Falha de rede ou de chave devolve None."""
    if not api_key.strip():
        return None
    try:
        token = post("/auth/exchange_user_api_key", api_key).get("accessToken")
        if not isinstance(token, str) or not token:
            return None
        period = post("/aiserver.v1.DashboardService/GetCurrentPeriodUsage", token)
        plan = post("/aiserver.v1.DashboardService/GetPlanInfo", token)
    except (urllib.error.URLError, OSError, ValueError):
        return None
    return shape(period, plan, today or datetime.now(timezone.utc))


def shape(period: dict[str, object], plan: dict[str, object], today: datetime) -> dict[str, object] | None:
    usage = period.get("planUsage")
    if not isinstance(usage, dict):
        return None
    info = _mapping(plan.get("planInfo"))
    start = _when(period.get("billingCycleStart"))
    end = _when(period.get("billingCycleEnd"))
    renews = _when(info.get("renewsAt")) or _when(info.get("billingCycleEnd")) or end
    spend = _mapping(period.get("spendLimitUsage"))
    limit_cents = _number(spend.get("individualLimit")) or _number(spend.get("overallLimit"))
    used_cents = _number(spend.get("individualUsed")) or _number(spend.get("totalSpend"))
    bucket = period.get("autoBucketModels")
    grok = isinstance(bucket, list) and any("grok" in str(item).lower() for item in bucket)
    shaped: dict[str, object] = {
        "plan": str(info.get("planName") or ""),
        "price": str(info.get("price") or ""),
        "autoLabel": "dos modelos Grok" if grok else "do Auto e Composer",
        "auto": _percent(usage.get("autoPercentUsed")),
        "other": _percent(usage.get("apiPercentUsed")),
        "renews": _date(renews),
        "resets": _date(end),
        "limited": True,
    }
    if limit_cents:
        shaped["onDemand"] = {
            "spent": f"{used_cents / 100:.2f}",
            "limit": f"{limit_cents / 100:.2f}",
            "period": f"{_date(start)} – {_date(today)}" if start else "",
        }
    return shaped


class PeriodCache:
    """Lê o consumo fora da resposta da aba. Enquanto lê, devolve LOADING; a aba pergunta de novo."""

    def __init__(
        self,
        key_of: Callable[[str], str],
        read: Callable[[str], dict[str, object] | None] = read_period,
        background: Callable[[Callable[[], None]], None] | None = None,
        ttl: float = 60.0,
        failure_ttl: float = 60.0,
    ) -> None:
        self.key_of = key_of
        self.read = read
        self.background = background or (lambda work: threading.Thread(target=work, daemon=True).start())
        self.ttl = ttl
        # Falha (`None`) não fica guardada pelo `ttl` inteiro: com 15 minutos, uma queda de rede escondia o dado por tudo isso.
        self.failure_ttl = min(ttl, failure_ttl)
        self._lock = threading.Lock()
        self._values: dict[str, tuple[float, dict[str, object] | None]] = {}
        self._loading: set[str] = set()

    def __call__(self, account: str) -> dict[str, object] | None:
        with self._lock:
            entry = self._values.get(account)
            fresh = entry is not None and time.monotonic() - entry[0] < (self.ttl if entry[1] is not None else self.failure_ttl)
            if not fresh and account not in self._loading:
                self._loading.add(account)
                start = True
            else:
                start = False
        if start:
            self.background(lambda: self._load(account))
        with self._lock:
            entry = self._values.get(account)
            if entry is not None:
                return entry[1]
            return LOADING if account in self._loading else None

    def loading(self) -> bool:
        with self._lock:
            return bool(self._loading)

    def forget(self, account: str) -> None:
        with self._lock:
            self._values.pop(account, None)

    def seed(self, account: str, value: dict[str, object] | None) -> None:
        """Guarda um valor já lido (a conferência da chave Admin traz o primeiro), sem novo pedido."""
        with self._lock:
            self._values[account] = (time.monotonic(), value)

    def _load(self, account: str) -> None:
        try:
            value = self.read(self.key_of(account))
        except Exception:  # noqa: BLE001 - a página diz que não leu
            value = None
        with self._lock:
            self._values[account] = (time.monotonic(), value)
            self._loading.discard(account)


def _mapping(raw: object) -> dict[str, object]:
    return raw if isinstance(raw, dict) else {}


def _number(raw: object) -> float:
    try:
        return float(raw)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return 0.0


def _percent(raw: object) -> int:
    return max(0, min(100, round(_number(raw))))


def _when(raw: object) -> datetime | None:
    millis = _number(raw)
    if millis <= 0:
        return None
    return datetime.fromtimestamp(millis / 1000, tz=timezone.utc)


def _date(moment: datetime | None) -> str:
    if moment is None:
        return ""
    return f"{moment.day} de {_MONTHS[moment.month - 1]} de {moment.year}"
