"""A data de cada conversa e a limpeza das antigas.

A limpeza vem desligada. `conversasDias` em `guia.json` diz quantos dias sem atividade uma conversa fica guardada, e
vale para a máquina. As conversas do Cursor são apagadas aqui; as do Claude, pelo próprio Claude, com o prazo dele.
"""

from __future__ import annotations

import json
import os
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

from workspace_agent.core.copy_store import conversation_file, read_conversations, rewrite_index
from workspace_agent.core.spaces import GUIDE_FILE

DAYS = "conversasDias"
CLAUDE_DAYS = "cleanupPeriodDays"
_AGENT = re.compile(r"^[A-Za-z0-9-]{1,120}$")


def retention_days(machine: Path) -> int | None:
    """Os dias que uma conversa parada fica guardada, ou `None` com a limpeza desligada."""
    try:
        found = json.loads((machine / GUIDE_FILE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    days = found.get(DAYS) if isinstance(found, dict) else None
    return days if isinstance(days, int) and not isinstance(days, bool) and 1 <= days <= 3650 else None


def _moment(text: object) -> datetime | None:
    try:
        found = datetime.fromisoformat(text) if isinstance(text, str) else None
    except ValueError:
        return None
    return found if found is not None and found.tzinfo is not None else None


def last_activity(space_dir: Path, record: dict[str, object], home: Path | None = None) -> datetime | None:
    """A última atividade: a gravada; numa conversa de antes desta versão, a do arquivo do Cursor; por fim, a do fio."""
    found = _moment(record.get("updatedAt"))
    if found is not None:
        return found
    agent = str(record.get("agentId"))
    times: list[float] = []
    if _AGENT.match(agent):
        projects = (home if home is not None else Path.home()) / ".cursor" / "projects"
        for path in projects.glob(f"*/agent-transcripts/{agent}/{agent}.jsonl"):
            try:
                times.append(path.stat().st_mtime)
            except OSError:
                continue
    if not times:
        try:
            times.append(conversation_file(space_dir, agent).stat().st_mtime)
        except OSError:
            return None
    return datetime.fromtimestamp(max(times), timezone.utc)


def tidy(space_dir: Path, days: int | None, *, now: datetime | None = None, home: Path | None = None) -> int:
    """Grava a data nas conversas que não a têm e apaga as paradas há mais de `days`. Devolve quantas apagou.

    Só quem segura o lock do espaço chama. A conversa em andamento e a que não tem data nenhuma ficam. O índice é
    gravado antes de apagar os arquivos: uma queda no meio deixa um arquivo sobrando, nunca um registro sem fio.
    """
    path = space_dir / "conversations.json"
    limit = (now if now is not None else datetime.now(timezone.utc)) - timedelta(days=days) if days else None
    kept: list[dict[str, object]] = []
    old: list[str] = []
    changed = False
    for record in read_conversations(path, threads=False):
        moment = last_activity(space_dir, record, home)
        if limit is not None and moment is not None and moment < limit and record.get("status") != "running":
            old.append(str(record["agentId"]))
            continue
        if moment is not None and _moment(record.get("updatedAt")) is None:
            record = {**record, "updatedAt": moment.isoformat(timespec="seconds")}
            changed = True
        kept.append(record)
    if not old and not changed:
        return 0
    rewrite_index(space_dir, kept)
    for agent in old:
        conversation_file(space_dir, agent).unlink(missing_ok=True)
    return len(old)


def has_old(space_dir: Path, days: int, *, now: datetime | None = None, home: Path | None = None) -> bool:
    """Se há o que apagar, sem lock e sem mudar nada."""
    limit = (now if now is not None else datetime.now(timezone.utc)) - timedelta(days=days)
    for record in read_conversations(space_dir / "conversations.json", threads=False):
        moment = last_activity(space_dir, record, home)
        if moment is not None and moment < limit and record.get("status") != "running":
            return True
    return False


def set_claude_days(config_dir: Path, days: int | None, before: int | None = None) -> bool:
    """Põe o prazo nas configurações do Claude de uma conta do workspace-agent. O resto do arquivo fica como está.

    Com `days` vazio, tira o prazo que este programa pôs (`before`); um que a pessoa escolheu lá fica.
    """
    path = config_dir / "settings.json"
    try:
        found = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        found = {}
    except (OSError, ValueError):
        return False
    if not isinstance(found, dict) or found.get(CLAUDE_DAYS) == days:
        return False
    if days is None and (before is None or found.get(CLAUDE_DAYS) != before):
        return False
    kept = {key: value for key, value in found.items() if key != CLAUDE_DAYS}
    raw = (json.dumps({**kept, **({CLAUDE_DAYS: days} if days is not None else {})}, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    _replace(path, raw)
    return True


def _replace(path: Path, raw: bytes) -> None:
    temporary = path.with_name(path.name + ".tmp")
    mode = path.stat().st_mode & 0o777 if path.exists() else 0o600
    descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, mode)
    with os.fdopen(descriptor, "wb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(temporary, path)
