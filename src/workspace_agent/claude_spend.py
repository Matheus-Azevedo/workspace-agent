"""Gasto das runs Claude por conta e por mês UTC, em `claude-spend.json` na raiz da cópia (D24).

O arquivo não guarda chave, segredo, prompt, espaço nem caminho. Cada gravação segura `claude-spend.lock`.
"""

from __future__ import annotations

import fcntl
import json
import os
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

SPEND_FILE = "claude-spend.json"
SPEND_LOCK = "claude-spend.lock"
_FIELDS = ("costUsd", "input", "output", "cacheRead", "cacheWrite", "runs")


def month_key(moment: datetime | None = None) -> str:
    """`2026-12`, no mês UTC, como a API da Anthropic."""
    now = moment or datetime.now(timezone.utc)
    now = now.astimezone(timezone.utc) if now.tzinfo else now
    return f"{now.year:04d}-{now.month:02d}"


def add_spend(
    document: dict[str, object],
    account: str,
    month: str,
    *,
    cost_usd: float,
    input_tokens: int = 0,
    output_tokens: int = 0,
    cache_read: int = 0,
    cache_write: int = 0,
) -> dict[str, object]:
    """Soma uma resposta no documento e devolve outro; o de entrada não muda. Sem disco, sem relógio."""
    result: dict[str, object] = {key: dict(value) if isinstance(value, dict) else value for key, value in document.items()}
    months = dict(result.get(account)) if isinstance(result.get(account), dict) else {}
    current = months.get(month) if isinstance(months.get(month), dict) else {}
    total = {field: _number(current.get(field)) for field in _FIELDS}
    total["costUsd"] = round(float(total["costUsd"]) + max(0.0, float(cost_usd)), 6)
    total["input"] = int(total["input"]) + max(0, int(input_tokens))
    total["output"] = int(total["output"]) + max(0, int(output_tokens))
    total["cacheRead"] = int(total["cacheRead"]) + max(0, int(cache_read))
    total["cacheWrite"] = int(total["cacheWrite"]) + max(0, int(cache_write))
    total["runs"] = int(total["runs"]) + 1
    months[month] = total
    result[account] = months
    return result


def spend_path(root: Path) -> Path:
    return root / SPEND_FILE


@contextmanager
def spend_lock(root: Path) -> Iterator[None]:
    lock_path = root / SPEND_LOCK
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    descriptor = os.open(lock_path, os.O_RDWR | os.O_CREAT, 0o600)
    try:
        fcntl.flock(descriptor, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(descriptor, fcntl.LOCK_UN)
    finally:
        os.close(descriptor)


def read_spend(root: Path) -> dict[str, object]:
    try:
        data = json.loads(spend_path(root).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def record_spend(
    root: Path,
    account: str,
    *,
    cost_usd: float,
    input_tokens: int = 0,
    output_tokens: int = 0,
    cache_read: int = 0,
    cache_write: int = 0,
    now: datetime | None = None,
) -> None:
    """Ler, somar e gravar de modo atômico, sob `claude-spend.lock`."""
    if not account:
        return
    with spend_lock(root):
        updated = add_spend(
            read_spend(root),
            account,
            month_key(now),
            cost_usd=cost_usd,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            cache_read=cache_read,
            cache_write=cache_write,
        )
        _write(root, updated)


def month_of(root: Path, account: str, now: datetime | None = None) -> dict[str, object] | None:
    """A soma do mês corrente da conta, ou `None` sem run no mês."""
    months = read_spend(root).get(account)
    entry = months.get(month_key(now)) if isinstance(months, dict) else None
    return entry if isinstance(entry, dict) else None


def forget_spend(root: Path, account: str) -> None:
    """Apagar a conta tira a conta do arquivo. Sair e Apagar espaço não chamam isto."""
    with spend_lock(root):
        document = read_spend(root)
        if account not in document:
            return
        del document[account]
        _write(root, document)


def _write(root: Path, document: dict[str, object]) -> None:
    path = spend_path(root)
    temporary = path.with_suffix(".json.tmp")
    raw = (json.dumps(document, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    try:
        os.write(descriptor, raw)
        os.fsync(descriptor)
    finally:
        os.close(descriptor)
    os.replace(temporary, path)


def _number(raw: object) -> float:
    return float(raw) if isinstance(raw, (int, float)) and not isinstance(raw, bool) else 0.0
