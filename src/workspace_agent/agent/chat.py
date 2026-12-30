"""Chat do editor. Sem SDK, sem socket e sem segredo."""

from __future__ import annotations

import html
import json
import re
import secrets
import threading
from collections import OrderedDict
from functools import lru_cache
from itertools import groupby
from collections.abc import Callable, Sequence

from workspace_agent.core.domain import live_tools

MODES = (
    ("Agente", "Edita arquivos e executa comandos."),
    ("Plan", "Planeja antes de alterar."),
    ("Debug", "Investiga com a execução."),
    ("Ask", "Responde sem editar."),
)
NOTICE_LIMIT = "Trocou para o Composer. O limite dos outros modelos acabou."
NOTICE_EMPTY = "Não há consumo."
SPENDING_URL = "https://cursor.com/dashboard?tab=spending"
ACCOUNT_URL = "https://cursor.com/dashboard"
REFUSED = "A mensagem não entrou."
STEER_MARK = "Direcionamento"
QUEUE_MARK = "Na fila"
QUEUE_DROPPED_MARK = "Fila descartada"
SEED_TRIMMED_MARK = "Conversa anterior cortada"
EMPTY = "Nenhum chat aberto nesta pasta e nesta conta."
PLACEHOLDER = "Pedir uma continuação"
SEARCH = "Search models"
AUTO_DETAIL = "Balanced quality and speed, recommended for most tasks"

_CITE = re.compile(r"(?<![\w/])((?:[\w.-]+/)*[\w.-]+\.[A-Za-z0-9]+):(\d+)(?:-\d+)?")
_FENCE = re.compile(r"^\s*(`{3,}|~{3,})\s*([^\s`]*)")
_RANGE = re.compile(r"^(\d+):(\d+):(.+)$")
_LIST = re.compile(r"^(\s*)([-*+]|\d+[.)])\s+(.*)$")
_TASK = re.compile(r"^\[([ xX])\]\s+(.*)$")
_HEADING = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")
_RULE = re.compile(r"^([-*_])(\s*\1){2,}$")
_SLASH_CMD = re.compile(
    r"(?<![A-Za-z0-9_./-])(/[A-Za-z0-9][A-Za-z0-9._-]*(?:/[A-Za-z0-9][A-Za-z0-9._-]*)*)"
)
_URL_IN_USER = re.compile(r"https?://[^\s<>\"']+")
_VERBS = {
    "read": ("Lendo", "Leu"),
    "edit": ("Editando", "Editou"),
    "write": ("Criando", "Criou"),
    "delete": ("Apagando", "Apagou"),
    "grep": ("Buscando", "Buscou"),
    "glob": ("Procurando", "Procurou"),
    "ls": ("Listando", "Listou"),
    "shell": ("Executando", "Executou"),
    "mcp": ("Chamando MCP", "Chamou MCP"),
    "semsearch": ("Buscando", "Buscou"),
    "readlints": ("Lendo os problemas", "Leu os problemas"),
    "task": ("Delegando", "Delegou"),
    "websearch": ("Pesquisando na web", "Pesquisou na web"),
    "webfetch": ("Abrindo", "Abriu"),
    "skill": ("Lendo a skill", "Leu a skill"),
    "generateimage": ("Gerando imagem", "Gerou imagem"),
    "recordscreen": ("Gravando a tela", "Gravou a tela"),
    "computeruse": ("Usando o computador", "Usou o computador"),
}
_STEPS = (
    ("read", "Lendo", "Leu"),
    ("grep", "Buscando", "Buscou"),
    ("search", "Buscando", "Buscou"),
    ("edit", "Editando", "Editou"),
    ("write", "Editando", "Editou"),
    ("shell", "Executando", "Executou"),
    ("mcp", "Chamando MCP", "Chamou MCP"),
)
_TOOL_GROUP = {
    "read": "files",
    "grep": "files",
    "glob": "files",
    "ls": "files",
    "semsearch": "files",
    "webfetch": "files",
    "websearch": "files",
    "readlints": "files",
    "edit": "edits",
    "write": "edits",
    "delete": "edits",
    "shell": "shell",
    "mcp": "mcp",
    "skill": "skills",
    "task": "tasks",
    "generateimage": "media",
    "recordscreen": "media",
    "computeruse": "computer",
}
_GROUP_LABEL = {
    "files": ("Explorando", "Explorou"),
    "edits": ("Alterando", "Alterou"),
    "shell": ("Executando", "Rodou"),
    "mcp": ("Chamando MCP", "Chamou MCP"),
    "skills": ("Lendo skills", "Leu skills"),
    "tasks": ("Delegando", "Delegou"),
    "media": ("Gerando mídia", "Gerou mídia"),
    "computer": ("Usando o computador", "Usou o computador"),
    "other": ("Trabalhando", "Fez"),
}
_GROUP_UNIT = {
    "files": ("arquivo", "arquivos"),
    "edits": ("arquivo", "arquivos"),
    "shell": ("comando", "comandos"),
    "mcp": ("ferramenta", "ferramentas"),
    "skills": ("skill", "skills"),
    "tasks": ("tarefa", "tarefas"),
    "media": ("item", "itens"),
    "computer": ("ação", "ações"),
    "other": ("passo", "passos"),
}
_DONE = {"done", "completed", "complete"}
_NOW = {"now", "inprogress", "in_progress", "running"}
_CANCEL = {"cancelled", "canceled"}


# O Auto com modos (Router) que o SDK lista como modelo; vale como Auto, não como modelo nomeado.
AUTO_ROUTER = "auto-smart"


def model_identity(choice: object) -> str | None:
    if choice is None or choice == "auto":
        return None
    if isinstance(choice, str):
        cleaned = choice.strip()
        return None if cleaned in {"", "auto"} else cleaned
    if isinstance(choice, dict):
        ident = choice.get("id")
        if not isinstance(ident, str) or ident.strip() in {"", "auto"}:
            return None
        return ident.strip()
    return None


def is_composer(ident: str | None) -> bool:
    return bool(ident) and ident.lower().startswith("composer")


def _is_house(ident: str) -> bool:
    return is_composer(ident) or ident.lower().startswith("grok")


def decide_model(choice: object, period: object, composer_id: str) -> tuple[object, str | None, bool]:
    """Devolve o modelo do envio, o aviso e se a run nomeada fica bloqueada.

    Com os dois bolsos cheios o Cursor ainda deixa Auto (e Composer) escrever;
    só o modelo nomeado fica bloqueado.
    """
    if not isinstance(period, dict) or period.get("limited") is not True:
        return choice, None, False
    other = period.get("other")
    auto = period.get("auto")
    other_full = isinstance(other, int) and other >= 100
    auto_full = isinstance(auto, int) and auto >= 100
    ident = model_identity(choice)
    named = ident is not None and ident != AUTO_ROUTER and not is_composer(ident)
    if other_full and auto_full:
        return choice, NOTICE_EMPTY, named
    if other_full and named:
        return composer_id, NOTICE_LIMIT, False
    return choice, None, False


def choice_param_map(choice: object) -> dict[str, str]:
    if isinstance(choice, dict):
        raw = choice.get("params")
        if not isinstance(raw, list):
            return {}
        out: dict[str, str] = {}
        for item in raw:
            if not isinstance(item, dict):
                continue
            key = item.get("id")
            value = item.get("value")
            if isinstance(key, str) and isinstance(value, str) and key and value:
                out[key] = value
        return out
    raw_params = getattr(choice, "params", None)
    if isinstance(raw_params, tuple):
        return {key: value for key, value in raw_params if isinstance(key, str) and isinstance(value, str)}
    return {}


def _param_values(param: object) -> list[dict[str, str]]:
    values = []
    for item in getattr(param, "values", ()) or ():
        value = getattr(item, "value", "")
        if not isinstance(value, str) or not value:
            continue
        display = getattr(item, "display_name", "") or value
        values.append({"value": value, "displayName": str(display)})
    return values


def _param_row(param: object, current: dict[str, str], defaults: dict[str, str]) -> dict[str, object]:
    param_id = str(getattr(param, "id", ""))
    values = _param_values(param)
    fallback = defaults.get(param_id, values[0]["value"] if values else "")
    value = current.get(param_id, fallback)
    display = next((item["displayName"] for item in values if item["value"] == value), value)
    options = {item["value"] for item in values}
    kind = (
        "toggle"
        if param_id == "fast" or (options and options <= {"true", "false"})
        else "menu"
    )
    return {
        "id": param_id,
        "displayName": getattr(param, "display_name", param_id) or param_id,
        "value": value,
        "displayValue": display,
        "kind": kind,
        "values": values,
    }


def _ordered_params(parameters: Sequence[object]) -> list[object]:
    rank = {"fast": 0, "context": 1, "reasoning_effort": 2, "effort": 2, "reasoning": 2}
    indexed = list(enumerate(parameters))
    indexed.sort(key=lambda item: (rank.get(str(getattr(item[1], "id", "")), 50), item[0]))
    return [item[1] for item in indexed]


def _param_rows(model: object, current: dict[str, str]) -> list[dict[str, object]]:
    defaults = getattr(model, "defaults", {}) or {}
    return [
        _param_row(param, current, defaults)
        for param in _ordered_params(getattr(model, "parameters", ()) or ())
    ]


def _suffix(rows: Sequence[dict[str, object]]) -> str:
    """O texto apagado ao lado do nome: contexto acima do menor, esforço e Fast ligado."""
    context = effort = fast = ""
    for row in rows:
        param_id, value, shown = str(row["id"]), row["value"], str(row["displayValue"])
        if param_id == "context":
            values: list[dict[str, str]] = row["values"]  # type: ignore[assignment]
            if values and value != values[0]["value"]:
                context = shown
        elif param_id in {"optimize_for", "reasoning"} or "effort" in param_id:
            effort = shown
        elif param_id == "fast" and value == "true":
            fast = "Fast"
    return " ".join(part for part in (context, effort, fast) if part)


def chip_label(choice: object, models: Sequence[object]) -> str:
    ident = model_identity(choice)
    if ident is None:
        return "Auto"
    for model in models:
        if getattr(model, "id", None) == ident:
            name = str(getattr(model, "display_name", "") or ident)
            return f"{name} {_suffix(_param_rows(model, choice_param_map(choice)))}".strip()
    if ident == AUTO_ROUTER:
        return "Auto"
    if is_composer(ident):
        return "Composer"
    return ident


def model_rows(models: Sequence[object], marked: object) -> list[dict[str, object]]:
    ident = model_identity(marked)
    current = choice_param_map(marked)
    rows: list[dict[str, object]] = [
        {
            "id": "auto",
            "displayName": "Auto",
            "detail": AUTO_DETAIL,
            "parameters": [],
            "on": ident is None,
        }
    ]
    for model in models:
        params = _param_rows(model, current if ident == getattr(model, "id", None) else {})
        model_id = str(getattr(model, "id", ""))
        display = str(getattr(model, "display_name", "") or model_id)
        if model_id == AUTO_ROUTER:
            rows[0].update(id=model_id, parameters=params, on=ident in {None, model_id})
            # A descrição do Auto é a do modo equilibrado; nos outros modos ela mentiria.
            if any(row["id"] == "optimize_for" and row["value"] != "balanced" for row in params):
                rows[0]["detail"] = ""
            continue
        if model_id.lower() in {"auto", "default"} or display.lower() == "auto":
            continue
        rows.append(
            {
                "id": model_id,
                "displayName": getattr(model, "display_name", model_id),
                "parameters": params,
                "on": ident == model_id,
                "suffix": _suffix(params),
                # O SDK não diz o grupo do modelo: os da casa saem do id.
                "group": "Cursor Models" if _is_house(model_id) else "Other Models",
            }
        )
    rows[1:] = sorted(rows[1:], key=lambda row: row["group"] != "Cursor Models")
    return rows


def default_params_for(model: object) -> list[dict[str, str]]:
    defaults = getattr(model, "defaults", {}) or {}
    rows = []
    for param in getattr(model, "parameters", ()) or ():
        param_id = str(getattr(param, "id", ""))
        values = _param_values(param)
        value = defaults.get(param_id, values[0]["value"] if values else "")
        if param_id and value:
            rows.append({"id": param_id, "value": value})
    return rows


CONVERSATION_KINDS = frozenset({"user", "assistant", "thinking", "tool", "plan", "question"})

# Ordem, rótulos e cores do cartão «Context Usage» do Cursor.
CONTEXT_ROWS = (
    ("system", "System prompt", "#979797"),
    ("tools", "Tool definitions", "#b180d7"),
    ("rules", "Rules", "#89d185"),
    ("skills", "Skills", "#cca700"),
    ("mcp", "MCP & dynamic tools", "#bc3fbc"),
    ("subagents", "Subagent definitions", "#2472c8"),
    ("conversation", "Conversation", "#db7526"),
)


def last_summary(lines: Sequence[object]) -> str:
    """O texto da linha `summary` mais recente do fio (entra em «~Conversation» na estimativa); vazio sem resumo."""
    for line in reversed(lines):
        if getattr(line, "kind", "") == "summary":
            return str(getattr(line, "text", "") or "")
    return ""


def _tokens_of(text: str) -> int:
    return max(0, (len(text) + 3) // 4)


def _format_tokens(count: int) -> str:
    if count < 1000:
        return str(count)
    if count >= 999_500:
        return f"{count / 1_000_000:.1f}".rstrip("0").rstrip(".") + "M"
    value = count / 1000
    if value < 10:
        shown = f"{value:.1f}".rstrip("0").rstrip(".")
    elif value < 100:
        shown = f"{value:.1f}".rstrip("0").rstrip(".")
    else:
        shown = str(int(round(value)))
    return f"{shown}K"


def _context_limit(choice: object, models: Sequence[object]) -> int | None:
    """O limite vem só do parâmetro `context` do modelo escolhido; sem ele (Auto incluso) ou ilegível, `None`."""
    ident = model_identity(choice)
    current = choice_param_map(choice)
    for model in models:
        if getattr(model, "id", None) != ident:
            continue
        defaults = getattr(model, "defaults", {}) or {}
        for param in getattr(model, "parameters", ()) or ():
            if str(getattr(param, "id", "")) != "context":
                continue
            raw = current.get("context", defaults.get("context", ""))
            cleaned = str(raw).strip().lower().replace(",", "")
            try:
                if cleaned.endswith("k"):
                    value = int(float(cleaned[:-1]) * 1000)
                elif cleaned.endswith("m"):
                    value = int(float(cleaned[:-1]) * 1_000_000)
                else:
                    value = int(cleaned)
            except (ValueError, OverflowError):
                return None
            return value if value > 0 else None
        break
    return None


def _is_count(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value > 0


def context_usage(
    lines: Sequence[object],
    choice: object,
    models: Sequence[object],
    *,
    skills_text: str = "",
    rules_text: str = "",
    mcp_text: str = "",
    tools_text: str = "",
    subagents_text: str = "",
    summary_text: str = "",
    real: dict[str, object] | None = None,
) -> dict[str, object] | None:
    """O cartão «Context Usage»: as linhas do Cursor, na ordem dele; linha com zero não aparece.

    `real` é o que o SDK entregou (`used`, `max`, `breakdown` por categoria). Com os três, os números são dele
    (`approx=False`, sem «~»). Sem isso, estimativa por chars/4 do texto de cada fonte (`approx=True`, com «~»), e o
    `breakdown` parcial, se houver, preenche o que não tem texto de fonte.
    """
    measured = real.get("breakdown") if real else None
    measured = measured if isinstance(measured, dict) else {}
    measured = {key: value for key, value in measured.items() if _is_count(value)}
    used = real.get("used") if real else None
    limit = real.get("max") if real else None
    exact = bool(measured) and _is_count(used) and _is_count(limit)
    if exact:
        counts = measured
    else:
        # O que o modelo vê da conversa: as linhas `status` (erro da run, fila descartada) ficam fora.
        spoken = [
            str(getattr(line, "text", "") or "")
            for line in lines
            if getattr(line, "kind", "") in CONVERSATION_KINDS and getattr(line, "text", "")
        ]
        if summary_text:
            spoken.append(summary_text)
        texts = {
            "tools": tools_text,
            "rules": rules_text,
            "skills": skills_text,
            "mcp": mcp_text,
            "subagents": subagents_text,
            "conversation": "\n".join(spoken),
        }
        counts = {key: _tokens_of(text) for key, text in texts.items()}
        counts.update(measured)
    mark = "" if exact else "~"
    rows = [
        {
            "id": key,
            "label": f"{mark}{label}",
            "color": color,
            "tokens": counts[key],
            "display": _format_tokens(counts[key]),
        }
        for key, label, color in CONTEXT_ROWS
        if counts.get(key, 0) > 0
    ]
    if not rows:
        return None
    if not exact:
        used = sum(row["tokens"] for row in rows)
        limit = _context_limit(choice, models)
    return {
        "approx": not exact,
        "percent": None if limit is None else min(100, int(round(100 * used / limit))),
        "used": used,
        "limit": limit,
        "usedDisplay": f"{mark}{_format_tokens(used)}",
        "limitDisplay": None if limit is None else _format_tokens(limit),
        "parts": rows,
        "reportHref": "https://cursor.com/dashboard?tab=usage",
    }


def merge_model_choice(model_id: str, params: object, models: Sequence[object]) -> object:
    if model_id in {"", "auto"}:
        return "auto"
    model = next((item for item in models if getattr(item, "id", None) == model_id), None)
    if model is None:
        return model_id
    incoming: dict[str, str] = {}
    if isinstance(params, list):
        for item in params:
            if not isinstance(item, dict):
                continue
            key = item.get("id")
            value = item.get("value")
            if isinstance(key, str) and isinstance(value, str) and key and value:
                incoming[key] = value
    elif isinstance(params, dict):
        for key, value in params.items():
            if isinstance(key, str) and isinstance(value, str) and key and value:
                incoming[key] = value
    defaults = getattr(model, "defaults", {}) or {}
    merged: list[dict[str, str]] = []
    for param in getattr(model, "parameters", ()) or ():
        param_id = str(getattr(param, "id", ""))
        allowed = {item["value"] for item in _param_values(param)}
        value = incoming.get(param_id, defaults.get(param_id, next(iter(allowed), "")))
        if value not in allowed:
            value = defaults.get(param_id, next(iter(allowed), ""))
        if param_id and value:
            merged.append({"id": param_id, "value": value})
    return {"id": model_id, "params": merged}


def short_target(target: str) -> str:
    """Caminho curto no fio: últimos segmentos, sem o prefixo absoluto."""
    text = (target or "").strip()
    if not text:
        return ""
    if "\n" in text:
        text = text.split("\n", 1)[0].strip()
    if " " in text and not text.startswith(("/", ".", "~")):
        return text if len(text) <= 72 else text[:69] + "…"
    normalized = text.replace("\\", "/")
    parts = [part for part in normalized.split("/") if part]
    if len(parts) <= 2:
        return "/".join(parts)
    return "/".join(parts[-2:])


def step_phrase(name: str, target: str, running: bool) -> str:
    key = name.lower()
    verb = name or "Passo"
    pair = _VERBS.get(key)
    if pair is None:
        for prefix, now, done in _STEPS:
            if key.startswith(prefix):
                pair = (now, done)
                break
    if pair is not None:
        verb = pair[0] if running else pair[1]
    if key == "task":
        # O alvo é a descrição do subagente, não um caminho.
        flat = " ".join((target or "").split())
        shown = flat if len(flat) <= 72 else flat[:69] + "…"
    else:
        shown = short_target(target)
    return f"{verb} {shown}".strip()


def _tool_group(name: str) -> str:
    key = (name or "").lower()
    found = _TOOL_GROUP.get(key)
    if found is not None:
        return found
    for prefix, group in _TOOL_GROUP.items():
        if key.startswith(prefix):
            return group
    return "other"


def _group_title(group: str, count: int, running: bool) -> str:
    now, done = _GROUP_LABEL.get(group, _GROUP_LABEL["other"])
    one, many = _GROUP_UNIT.get(group, _GROUP_UNIT["other"])
    unit = one if count == 1 else many
    head = now if running else done
    return f"{head} {count} {unit}"


def _activity_title(batch: Sequence[object], live: bool) -> str:
    """Um título para a janela única: grupos mistos entram separados por ·."""
    order: list[str] = []
    counts: dict[str, int] = {}
    for line in batch:
        group = _tool_group(str(getattr(line, "name", "") or ""))
        if group not in counts:
            order.append(group)
            counts[group] = 0
        counts[group] += 1
    if not order:
        return _group_title("other", 0, live)
    if len(order) == 1:
        return _group_title(order[0], counts[order[0]], live)
    parts = [
        _group_title(group, counts[group], live and group == order[-1])
        for group in order
    ]
    return " · ".join(parts)


def _user_html(text: str, commands: frozenset[str] | None = None) -> str:
    """Escapa o pedido e marca `/comando` (chip) e URLs como no Cursor.

    Com `commands`, só o nome conhecido vira chip: um caminho de pasta tem a mesma forma.
    """
    hits: list[tuple[int, int, str, str]] = []
    for match in _SLASH_CMD.finditer(text):
        start, token = match.start(1), match.group(1)
        if commands is not None:
            token = token.rstrip(".")
            if token not in commands or text.startswith("/", start + len(token)):
                continue
        hits.append((start, start + len(token), "slash", token))
    for match in _URL_IN_USER.finditer(text):
        hits.append((match.start(), match.end(), "link", match.group(0)))
    hits.sort(key=lambda item: (item[0], -item[1]))
    kept: list[tuple[int, int, str, str]] = []
    cursor = 0
    for start, end, kind, token in hits:
        if start < cursor:
            continue
        kept.append((start, end, kind, token))
        cursor = end
    pieces: list[str] = []
    last = 0
    for start, end, kind, token in kept:
        pieces.append(html.escape(text[last:start]))
        if kind == "slash":
            pieces.append(f'<span class="slash-cmd">{html.escape(token)}</span>')
        else:
            pieces.append(f'<span class="composer-link">{html.escape(token)}</span>')
        last = end
    pieces.append(html.escape(text[last:]))
    return "".join(pieces)


@lru_cache(maxsize=1024)
def render_markdown(text: str) -> str:
    # Memo: só a bolha que está a chegar volta a ser renderizada; as antigas saem do cache.
    return _blocks(text.replace("\r\n", "\n").split("\n"))


def _codeblock(info: str, code: str) -> str:
    ranged = _RANGE.match(info)
    if ranged:
        path = html.escape(ranged.group(3), quote=True)
        line = ranged.group(1)
        head = f'<button class="cite" type="button" data-path="{path}" data-line="{line}">{path}:{line}</button>'
    else:
        head = "<span>" + html.escape(info or "texto") + "</span>"
    return (
        '<div class="codeblock"><div class="codehead">'
        + head
        + '<button type="button" data-copy>Copiar</button></div><pre>'
        + html.escape(code)
        + "</pre></div>"
    )


def _starts_block(line: str) -> bool:
    stripped = line.strip()
    return bool(
        _FENCE.match(line)
        or _HEADING.match(stripped)
        or _RULE.match(stripped)
        or stripped.startswith(">")
        or _LIST.match(line)
        or stripped.startswith("|")
    )


def _blocks(lines: list[str]) -> str:
    built: list[str] = []
    index = 0
    while index < len(lines):
        line = lines[index]
        stripped = line.strip()
        if stripped == "":
            index += 1
            continue
        fence = _FENCE.match(line)
        if fence:
            marker = fence.group(1)
            body: list[str] = []
            index += 1
            while index < len(lines) and not lines[index].strip().startswith(marker):
                body.append(lines[index])
                index += 1
            index += 1
            built.append(_codeblock(fence.group(2), "\n".join(body)))
            continue
        heading = _HEADING.match(stripped)
        if heading:
            level = len(heading.group(1))
            built.append(f"<h{level}>{_inline(heading.group(2))}</h{level}>")
            index += 1
            continue
        if _RULE.match(stripped):
            built.append("<hr />")
            index += 1
            continue
        if stripped.startswith(">"):
            quoted: list[str] = []
            while index < len(lines) and lines[index].strip().startswith(">"):
                quoted.append(re.sub(r"^\s*>\s?", "", lines[index]))
                index += 1
            built.append("<blockquote>" + _blocks(quoted) + "</blockquote>")
            continue
        if stripped.startswith("|") and index + 1 < len(lines) and _rule(lines[index + 1]):
            header = _cells(line)
            index += 2
            rows: list[str] = []
            while index < len(lines) and lines[index].strip().startswith("|"):
                rows.append("<tr>" + "".join(f"<td>{_inline(cell)}</td>" for cell in _cells(lines[index])) + "</tr>")
                index += 1
            head = "".join(f"<th>{_inline(cell)}</th>" for cell in header)
            built.append("<table><tr>" + head + "</tr>" + "".join(rows) + "</table>")
            continue
        opening = _LIST.match(line)
        if opening:
            block = [line]
            base = len(opening.group(1).expandtabs(4))
            ordered = opening.group(2)[0].isdigit()

            def sibling_kind_changes(candidate: str) -> bool:
                match = _LIST.match(candidate)
                if not match or len(match.group(1).expandtabs(4)) > base + 1:
                    return False
                return match.group(2)[0].isdigit() != ordered

            index += 1
            while index < len(lines):
                follow = lines[index]
                if follow.strip() == "":
                    ahead = lines[index + 1] if index + 1 < len(lines) else ""
                    if ahead.startswith((" ", "\t")) or (_LIST.match(ahead) and not sibling_kind_changes(ahead)):
                        block.append(follow)
                        index += 1
                        continue
                    break
                if sibling_kind_changes(follow):
                    break
                if _LIST.match(follow) or follow.startswith((" ", "\t")):
                    block.append(follow)
                    index += 1
                    continue
                break
            built.append(_list(block))
            continue
        paragraph = [stripped]
        index += 1
        while index < len(lines) and lines[index].strip() and not _starts_block(lines[index]):
            paragraph.append(lines[index].strip())
            index += 1
        built.append("<p>" + "<br />".join(_inline(part) for part in paragraph) + "</p>")
    return "".join(built)


def _list(lines: list[str]) -> str:
    first = _LIST.match(lines[0])
    assert first is not None
    base = len(first.group(1).expandtabs(4))
    ordered = first.group(2)[0].isdigit()
    items: list[dict[str, object]] = []
    for line in lines:
        match = _LIST.match(line)
        indent = len(match.group(1).expandtabs(4)) if match else -1
        if match and indent <= base + 1:
            items.append({"text": match.group(3), "children": []})
        elif items:
            children = items[-1]["children"]
            assert isinstance(children, list)
            children.append(line)
    rendered: list[str] = []
    for item in items:
        text = str(item["text"])
        children = item["children"]
        assert isinstance(children, list)
        nested = _blocks(_dedent(children)) if any(child.strip() for child in children) else ""
        task = _TASK.match(text)
        if task:
            checked = " checked" if task.group(1) in {"x", "X"} else ""
            rendered.append(
                f'<li class="task"><input type="checkbox" disabled{checked} /> {_inline(task.group(2))}{nested}</li>'
            )
        else:
            rendered.append(f"<li>{_inline(text)}{nested}</li>")
    tag = "ol" if ordered else "ul"
    start = ""
    if ordered:
        number = int(re.match(r"\d+", first.group(2)).group(0))  # type: ignore[union-attr]
        start = f' start="{number}"' if number != 1 else ""
    return f"<{tag}{start}>" + "".join(rendered) + f"</{tag}>"


def _dedent(lines: list[str]) -> list[str]:
    indents = [len(line) - len(line.lstrip()) for line in lines if line.strip()]
    cut = min(indents) if indents else 0
    return [line[cut:] if len(line) >= cut else line.strip() for line in lines]


def _rule(line: str) -> bool:
    return "-" in line and set(line.replace("|", "").replace(":", "").replace("-", "").strip()) <= set()


def _cells(line: str) -> list[str]:
    return [cell.strip() for cell in line.strip().strip("|").split("|")]


def _cite(path: str, line: str, code: bool = False) -> str:
    safe = html.escape(path, quote=True)
    klass = "cite code" if code else "cite"
    return f'<button class="{klass}" type="button" data-path="{safe}" data-line="{line}">{safe}:{line}</button>'


def _link(label: str, url: str) -> str:
    target = url.strip()
    if target.startswith(("http://", "https://", "mailto:")):
        return f'<a href="{html.escape(target, quote=True)}" data-link>{label}</a>'
    cited = _CITE.fullmatch(target)
    if cited:
        return _cite(cited.group(1), cited.group(2))
    return label


def _inline(text: str) -> str:
    stash: list[str] = []

    def keep(piece: str) -> str:
        stash.append(piece)
        return f"\x00{len(stash) - 1}\x00"

    def code(match: re.Match[str]) -> str:
        inner = match.group(2).strip()
        cited = _CITE.fullmatch(inner)
        if cited:
            return keep(_cite(cited.group(1), cited.group(2), code=True))
        return keep(f"<code>{html.escape(inner)}</code>")

    def image(match: re.Match[str]) -> str:
        alt, url = match.group(1), match.group(2)
        if url.startswith(("http://", "https://")):
            return keep(f'<img src="{html.escape(url, quote=True)}" alt="{html.escape(alt, quote=True)}" />')
        return keep(html.escape(alt))

    def link(match: re.Match[str]) -> str:
        return keep(_link(_format(match.group(1)), match.group(2)))

    def bare(match: re.Match[str]) -> str:
        url = match.group(1)
        return keep(_link(html.escape(url), url))

    def cite(match: re.Match[str]) -> str:
        return keep(_cite(match.group(1), match.group(2)))

    text = re.sub(r"(`+)(.+?)\1", code, text)
    text = re.sub(r"!\[([^\]]*)\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)", image, text)
    text = re.sub(r"\[([^\]]+)\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)", link, text)
    text = re.sub(r"<(https?://[^>\s]+)>", bare, text)
    text = re.sub(r"(?<![\w\"'=/])(https?://[^\s<>()]+[^\s<>().,;:!?'\"])", bare, text)
    text = _CITE.sub(cite, text)
    formatted = _format(text)
    return re.sub(r"\x00(\d+)\x00", lambda match: stash[int(match.group(1))], formatted)


def _format(text: str) -> str:
    escaped = html.escape(text, quote=False)
    escaped = re.sub(r"\*\*(?=\S)(.+?)(?<=\S)\*\*", r"<strong>\1</strong>", escaped)
    escaped = re.sub(r"(?<!\w)__(?=\S)(.+?)(?<=\S)__(?!\w)", r"<strong>\1</strong>", escaped)
    escaped = re.sub(r"~~(?=\S)(.+?)(?<=\S)~~", r"<del>\1</del>", escaped)
    escaped = re.sub(r"(?<![*\w])\*(?=[^\s*])(.+?)(?<=[^\s*])\*(?![*\w])", r"<em>\1</em>", escaped)
    escaped = re.sub(r"(?<![\w])_(?=\S)(.+?)(?<=\S)_(?![\w])", r"<em>\1</em>", escaped)
    return escaped


# As linhas `status` que o fio mostra como marca discreta, e o texto de reserva de cada uma.
_MARKED_STATUS = {
    "queue_dropped": QUEUE_DROPPED_MARK,
    "seed_trimmed": SEED_TRIMMED_MARK,
}


def _raw_attr(text: str) -> str:
    r"""O texto cru da linha como valor de atributo: aspas escapadas e o CR como `&#13;`.

    O parser de HTML troca `\r\n` e `\r` por `\n` antes de ler o atributo, mas não mexe no que vem como referência de
    caractere: com `&#13;` o `getAttribute` devolve exatamente o texto da linha, que é o que o servidor compara.
    """
    return html.escape(text, quote=True).replace("\r", "&#13;")


def _user_row(index: int, text: str, commands: frozenset[str] | None) -> str:
    """A mensagem do usuário editável: o `data-line` (posição da linha no fio) fica no wrapper, nunca no `<p class="user">`.

    `fioTemPedido` e o envio otimista da tela do chat procuram a string exata `<p class="user">` + texto + `</p>`. O botão
    sai sempre habilitado: quem o desabilita com a run em curso ou durante o resumo é a tela, para a run não reescrever
    o HTML (e o patch do fio) de todas as mensagens a cada início e fim.
    """
    return (
        f'<div class="user-linha" data-line="{index}" data-original="{_raw_attr(text)}">'
        f'<p class="user">{_user_html(text, commands)}</p>'
        '<button class="user-editar" type="button" data-editar title="Editar mensagem">Editar</button></div>'
    )


def _queued_row(text: str, commands: frozenset[str] | None, waiting: bool) -> str:
    """A mensagem «Na fila». «Enviar já» só sai enquanto o pedido ainda espera na fila da run em curso."""
    button = (
        f'<button class="fila-agora" type="button" data-send-now="{_raw_attr(text)}">Enviar já</button>' if waiting else ""
    )
    return f'<p class="steer-mark fila">{QUEUE_MARK}{button}</p><p class="user">{_user_html(text, commands)}</p>'


def _summary(text: str) -> str:
    """A linha `summary`: bloco recolhido «Resumo da conversa» com o texto em markdown e o tamanho em tokens (chars/4)."""
    return (
        '<section class="resumo" data-resumo><button class="resumo-top" type="button" aria-expanded="false">'
        f"<b>Resumo da conversa</b><small>~{_tokens_of(text)} tokens</small></button>"
        f'<div class="resumo-corpo md">{render_markdown(text)}</div></section>'
    )


def _state(value: object) -> str:
    key = str(value or "").lower()
    if key in _DONE:
        return "done"
    if key in _NOW:
        return "now"
    if key in _CANCEL:
        return "cancel"
    return ""


class LineCache:
    """O HTML de cada peça do fio pela chave do seu conteúdo. A chave carrega tudo o que a peça grava no HTML.

    Devolve o mesmo objeto `str` a cada acerto: `ThreadSnapshots.update` compara bloco a bloco e fecha por identidade.
    """

    def __init__(self, limit: int = 2048) -> None:
        self.limit = limit
        self._items: OrderedDict[tuple[object, ...], str] = OrderedDict()
        self._lock = threading.Lock()
        self.hits = 0
        self.misses = 0

    def __len__(self) -> int:
        return len(self._items)

    def get(self, key: tuple[object, ...], build: Callable[[], str]) -> str:
        with self._lock:
            found = self._items.get(key)
            if found is not None:
                self._items.move_to_end(key)
                self.hits += 1
                return found
        built = build()
        with self._lock:
            self.misses += 1
            self._items[key] = built
            self._items.move_to_end(key)
            while len(self._items) > self.limit:
                self._items.popitem(last=False)
        return built

    def clear(self) -> None:
        with self._lock:
            self._items.clear()
            self.hits = 0
            self.misses = 0


LINE_CACHE = LineCache()
_DEFAULT_CACHE = object()


def _extra_key(line: object) -> str:
    extra = getattr(line, "extra", {}) or {}
    return json.dumps(extra, sort_keys=True, ensure_ascii=False, default=str)


def _line_key(line: object) -> tuple[object, ...]:
    return (
        getattr(line, "kind", ""),
        getattr(line, "state", ""),
        getattr(line, "text", ""),
        getattr(line, "name", ""),
        _extra_key(line),
    )


def _live_markdown(text: str) -> str:
    """O texto que ainda chega: renderizado direto, sem entrar no LRU do markdown (cada delta seria uma chave nova)."""
    return _blocks(text.replace("\r\n", "\n").split("\n"))


def thread_view(
    lines: Sequence[object],
    status: str,
    pending: dict[str, object] | None = None,
    image_url: Callable[[str], str] | None = None,
    line_cache: object = _DEFAULT_CACHE,
    commands: frozenset[str] | None = None,
    waiting: Sequence[object] = (),
) -> dict[str, object]:
    """O fio em blocos HTML. `line_cache=None` refaz tudo (o teste compara as duas vistas).

    `waiting` são as linhas «Na fila» que ainda estão na fila da run em curso.
    """
    cache: LineCache | None = LINE_CACHE if line_cache is _DEFAULT_CACHE else line_cache  # type: ignore[assignment]

    def piece(key: tuple[object, ...] | None, build: Callable[[], str]) -> str:
        if cache is None or key is None:
            return build()
        return cache.get(key, build)

    running = status == "running"
    steps = []
    tools = [line for line in lines if getattr(line, "kind", "") == "tool"]
    current_tool: object | None = None
    live_tasks = {id(line) for line in live_tools(lines, "task")} if running else set()
    live_shells = {id(line) for line in live_tools(lines, "shell")} if running else set()
    for index, line in enumerate(tools):
        state = getattr(line, "state", "")
        active = state == "running" or (
            running and state not in {"completed", "error"} and index == len(tools) - 1
        )
        if state == "completed":
            active = False
        if _is_subagent(line):
            active = id(line) in live_tasks
        elif getattr(line, "name", "") == "shell" and not active:
            # Dois comandos em paralelo: o primeiro segue em curso mesmo não sendo o último passo.
            active = id(line) in live_shells and state == "running"
        if active:
            current_tool = line
        steps.append(
            {
                "text": _tool_phrase(line, active),
                "current": active,
                "fail": state == "error",
            }
        )
    kinds = [getattr(line, "kind", "") for line in lines]
    last_todos = max((index for index, kind in enumerate(kinds) if kind == "todos"), default=-1)
    todo_states: dict[str, str] = {}
    if last_todos >= 0:
        for todo in getattr(lines[last_todos], "extra", {}).get("todos") or []:
            if isinstance(todo, dict):
                todo_states[str(todo.get("text") or "")] = str(todo.get("state") or "")
    last_real = max((index for index, kind in enumerate(kinds) if kind != "status"), default=-1)
    pieces: list[str] = []
    activity = 0
    index = 0
    while index < len(lines):
        line = lines[index]
        kind = getattr(line, "kind", "")
        text = getattr(line, "text", "")
        if kind == "user" and getattr(line, "state", "") == "steer":
            pieces.append(
                piece(
                    ("steer", text, commands),
                    lambda: f'<p class="steer-mark">{STEER_MARK}</p><p class="user">{_user_html(text, commands)}</p>',
                )
            )
            index += 1
        elif kind == "user" and getattr(line, "state", "") == "queued":
            held = line in waiting
            pieces.append(piece(("queued", text, commands, held), lambda: _queued_row(text, commands, held)))
            index += 1
        elif kind == "user" and getattr(line, "state", "") == "":
            # O `data-line` grava a posição da linha no HTML: o índice entra na chave.
            row = index
            pieces.append(piece(("user", row, text, commands), lambda: _user_row(row, text, commands)))
            index += 1
        elif kind == "user":
            pieces.append(piece(("user-x", text, commands), lambda: f'<p class="user">{_user_html(text, commands)}</p>'))
            index += 1
        elif kind == "summary" and text.strip():
            pieces.append(piece(("summary", text), lambda: _summary(text)))
            index += 1
        elif kind == "assistant" and text:
            if running and index == last_real:
                pieces.append('<div class="assistant md">' + _live_markdown(text) + "</div>")
            else:
                pieces.append(
                    piece(("assistant", text), lambda: '<div class="assistant md">' + render_markdown(text) + "</div>")
                )
            index += 1
        elif kind in {"tool", "thinking"}:
            # Como no Cursor: um resumo de ferramentas e no máximo um «Pensou»
            # até o próximo texto do assistente (thinking no meio não parte a caixa).
            tools_batch: list[object] = []
            thoughts: list[object] = []
            cursor = index
            while cursor < len(lines) and getattr(lines[cursor], "kind", "") in {"tool", "thinking"}:
                item = lines[cursor]
                if getattr(item, "kind", "") == "tool":
                    tools_batch.append(item)
                else:
                    thoughts.append(item)
                cursor += 1
            live_here = running and last_real >= index and last_real < cursor
            # Subagentes e comandos consecutivos saem da caixa de ferramentas, na ordem em que vieram.
            for shape, group in groupby(tools_batch, _tool_shape):
                batch = list(group)
                if shape == "terminal":
                    for item in batch:
                        state_of = _terminal_state(item, id(item) in live_shells)
                        # Em curso a saída muda a cada pedaço: fora do LRU.
                        key = None if state_of == "rodando" else ("term", state_of, _line_key(item))
                        pieces.append(piece(key, lambda: _terminal(item, state_of)))
                    continue
                if shape == "subagent":
                    states = tuple(_subagent_state(item, id(item) in live_tasks) for item in batch)
                    pieces.append(
                        piece(
                            ("subs", states, tuple(_line_key(item) for item in batch)),
                            lambda: _subagents(batch, states),
                        )
                    )
                    continue
                # A caixa grava o próprio número e marca a ferramenta em curso pela posição dentro do lote.
                box_id = activity
                current_pos = next((spot for spot, item in enumerate(batch) if item is current_tool), -1)
                pieces.append(
                    piece(
                        ("box", box_id, current_pos, tuple(_line_key(item) for item in batch)),
                        lambda: _activity_box(batch, current_tool, box_id, running),
                    )
                )
                activity += 1
            merged = _merge_thinking(thoughts)
            if merged is not None:
                thinking_live = live_here and getattr(lines[last_real], "kind", "") == "thinking"
                thought, think_at = merged, index
                if thinking_live:
                    pieces.append(_thinking(thought, think_at, True))
                else:
                    pieces.append(
                        piece(
                            ("think", think_at, getattr(thought, "text", ""), _extra_key(thought)),
                            lambda: _thinking(thought, think_at, False),
                        )
                    )
            index = cursor
        elif kind == "plan":
            todo_key = tuple(sorted(todo_states.items()))
            pieces.append(piece(("plan", _line_key(line), todo_key), lambda: _plan(line, todo_states)))
            index += 1
        elif kind == "todos" and index == last_todos:
            pieces.append(piece(("todos", _line_key(line)), lambda: _todos(line)))
            index += 1
        elif kind == "todos":
            index += 1
        elif kind == "question":
            if getattr(line, "state", "") in {"answered", "skipped"}:
                pieces.append(piece(("answered", _line_key(line)), lambda: _answered(line)))
            else:
                pieces.append(piece(("question", _line_key(line)), lambda: _question(line)))
            index += 1
        elif kind == "image":
            pieces.append(_image(line, image_url))
            index += 1
        elif kind == "status" and (
            getattr(line, "state", "") in _MARKED_STATUS or (getattr(line, "state", "") == "cancelled" and text)
        ):
            # Linha discreta, com a classe da marca «Na fila»: o erro da run não desenha nada no fio (vai acima do compositor).
            # `cancelled` só aparece com texto (a nota da run órfã); o cancelar comum não leva texto e segue sem desenho.
            fallback = _MARKED_STATUS.get(getattr(line, "state", ""), "")
            pieces.append(f'<p class="steer-mark">{html.escape(text or fallback)}</p>')
            index += 1
        else:
            index += 1
    if pending is not None:
        items = pending.get("items")
        pieces.append(_question_form(str(pending.get("title") or ""), items if isinstance(items, list) else []))
    if running:
        step = html.escape(_tool_phrase(current_tool, True)) if current_tool is not None else ""
        pieces.append(
            '<p class="working"><i class="spin"></i>Trabalhando'
            + (f'<span class="working-step">{step}</span>' if step else "")
            + "</p>"
        )
    return {
        "header": "Trabalhando" if running else "Pensou",
        "steps": steps,
        "html": "".join(pieces),
        "blocks": pieces,
        "sendLabel": "Parar" if running else "Enviar",
    }


# Campos do documento que só vão ao cliente em dia quando mudaram; ausentes, valem os que ele já tem.
# Os outros (estado da run, avisos, conta, pasta, modelo escolhido) vão sempre.
TOP_FIELDS = (
    "models",
    "modes",
    "slash",
    "search",
    "tabs",
    "history",
    "steps",
    "terminals",
    "contextUsage",
    "placeholder",
    "emptyText",
)


class ThreadSnapshots:
    """Revisão do documento do chat e a revisão em que cada bloco do fio mudou.

    O cliente devolve a revisão que mostra; a resposta leva só o sufixo de blocos que mudou
    depois dela. Revisão desconhecida (outra conversa, processo novo) recebe o fio inteiro.
    """

    _SKIP = frozenset({"threadHtml", "blocks", "rev"})

    def __init__(self) -> None:
        self.epoch = secrets.token_hex(4)
        self._rev = 0
        self._agent: object = None
        self._since = 0
        self._blocks: list[str] = []
        self._revs: list[int] = []
        self._sig = ""
        # Campo do topo → revisão em que mudou, e a assinatura dele; a conta e a pasta junto do agente.
        self._fields: dict[str, int] = {}
        self._fsig: dict[str, str] = {}
        self._place: tuple[object, object] = (None, None)

    def _mark_fields(self, document: dict[str, object], everything: bool) -> None:
        for field in TOP_FIELDS:
            sig = json.dumps(document.get(field), sort_keys=True, ensure_ascii=False, default=str)
            if everything or self._fsig.get(field) != sig:
                self._fields[field] = self._rev
                self._fsig[field] = sig

    def token(self) -> str:
        return f"{self.epoch}.{self._rev}"

    def update(self, agent: object, blocks: Sequence[str], document: dict[str, object]) -> str:
        sig = json.dumps(
            {key: value for key, value in document.items() if key not in self._SKIP},
            sort_keys=True,
            ensure_ascii=False,
            default=str,
        )
        place = (document.get("account"), document.get("folder"))
        if agent != self._agent:
            self._rev += 1
            self._agent = agent
            self._since = self._rev
            self._blocks = list(blocks)
            self._revs = [self._rev] * len(blocks)
            self._sig = sig
            self._place = place
            self._mark_fields(document, True)
            return self.token()
        old = self._blocks
        changed = [index for index, block in enumerate(blocks) if index >= len(old) or old[index] != block]
        if changed or len(blocks) != len(old) or sig != self._sig:
            self._rev += 1
            revs = self._revs[: len(blocks)]
            revs.extend([self._rev] * (len(blocks) - len(revs)))
            for index in changed:
                revs[index] = self._rev
            self._revs = revs
            self._blocks = list(blocks)
            if sig != self._sig:
                self._mark_fields(document, place != self._place)
            self._place = place
            self._sig = sig
        return self.token()

    def stale(self, agent: object, token: str) -> set[str] | None:
        """Os campos do topo que mudaram depois da revisão `token`. `None`: revisão desconhecida, vai tudo."""
        epoch, _, raw = str(token or "").partition(".")
        if agent != self._agent or epoch != self.epoch or not raw.isdigit():
            return None
        seen = int(raw)
        if seen < self._since or seen > self._rev:
            return None
        return {field for field in TOP_FIELDS if self._fields.get(field, 0) > seen}

    def patch(self, agent: object, token: str) -> dict[str, object] | None:
        epoch, _, raw = str(token or "").partition(".")
        if agent != self._agent or epoch != self.epoch or not raw.isdigit():
            return None
        seen = int(raw)
        if seen < self._since or seen > self._rev:
            return None
        start = next((index for index, rev in enumerate(self._revs) if rev > seen), len(self._revs))
        return {"base": token, "from": start, "blocks": self._blocks[start:]}


def _tool_phrase(line: object, running: bool) -> str:
    name = getattr(line, "name", "")
    target = getattr(line, "text", "")
    extra = getattr(line, "extra", {}) or {}
    if name == "mcp" and isinstance(extra.get("server"), str) and extra.get("server"):
        target = f"{extra['server']} · {target}" if target else str(extra["server"])
    return step_phrase(name, target, running)


def _tool_line(line: object, current: bool) -> str:
    state = getattr(line, "state", "")
    klass = "tool fail" if state == "error" else "tool now" if current else "tool"
    extra = getattr(line, "extra", {}) or {}
    diff = ""
    if isinstance(extra.get("added"), int) and isinstance(extra.get("removed"), int):
        diff = f' <span class="diff">+{extra["added"]} <i>−{extra["removed"]}</i></span>'
    return f'<li class="{klass}">{html.escape(_tool_phrase(line, current))}{diff}</li>'


def _activity_box(batch: Sequence[object], current_tool: object | None, box_id: int, _running: bool) -> str:
    live = any(line is current_tool for line in batch)
    title = _activity_title(batch, live)
    spin = '<i class="spin"></i>' if live else ""
    items = "".join(_tool_line(line, line is current_tool) for line in batch)
    expanded = "true" if live else "false"
    return (
        f'<section class="atividade{" now" if live else ""}" data-atividade="{box_id}">'
        f'<button class="atividade-top" type="button" aria-expanded="{expanded}">'
        f"<div><b>{spin}{html.escape(title)}</b></div></button>"
        f'<ul class="atividade-lista">{items}</ul></section>'
    )


def _is_subagent(line: object) -> bool:
    return getattr(line, "kind", "") == "tool" and getattr(line, "name", "") == "task"


def _tool_shape(line: object) -> str:
    """Como a ferramenta aparece no fio: bloco de subagente, bloco de terminal ou item da caixa."""
    if _is_subagent(line):
        return "subagent"
    extra = getattr(line, "extra", {}) or {}
    # Fio gravado antes de o comando ir para o `extra`: segue na caixa.
    if getattr(line, "name", "") == "shell" and extra.get("command"):
        return "terminal"
    return "box"


# Sequências ANSI (cor, cursor, título da janela): o bloco mostra texto puro.
_ANSI = re.compile(r"\x1b(?:\[[0-?]*[ -/]*[@-~]|\][^\x07\x1b]*(?:\x07|\x1b\\)?|[@-_])")


def _plain_output(text: str) -> str:
    """Sem ANSI; numa linha reescrita com `\r` (barra de progresso) vale o que ficou por último."""
    lines = _ANSI.sub("", text).replace("\r\n", "\n").split("\n")
    return "\n".join(line.rstrip("\r").rsplit("\r", 1)[-1] for line in lines).rstrip("\n")


def _terminal_state(line: object, live: bool) -> str:
    extra = getattr(line, "extra", {}) or {}
    exit_code = extra.get("exit")
    if getattr(line, "state", "") == "error" or (isinstance(exit_code, int) and exit_code != 0):
        return "erro"
    if getattr(line, "state", "") == "completed":
        return "feito"
    return "rodando" if live else "parado"


def _terminal(line: object, state: str) -> str:
    """O bloco de um comando: «>_ título» no cabeçalho e, recolhível, o comando com a cauda da saída."""
    extra = getattr(line, "extra", {}) or {}

    def text_of(key: str) -> str:
        value = extra.get(key)
        return value if isinstance(value, str) else ""

    command = text_of("command")
    title = text_of("description") or " ".join(command.split())
    exit_code = extra.get("exit")
    if state == "rodando":
        status = '<i class="spin"></i>'
    elif state == "parado":
        status = '<span class="term-status">Interrompido</span>'
    elif isinstance(exit_code, int) and exit_code != 0:
        signal_name = f" ({text_of('signal')})" if text_of("signal") else ""
        status = f'<span class="term-status">código {exit_code}{html.escape(signal_name)}</span>'
    elif state == "erro":
        status = '<span class="term-status">Erro</span>'
    else:
        status = ""
    output = _plain_output(text_of("output"))
    body = f'<span class="term-cmd">$ {html.escape(command)}</span>'
    if output:
        body += "\n" + html.escape(output)
    error = f'<p class="term-erro">{html.escape(text_of("error"))}</p>' if text_of("error") else ""
    call = html.escape(text_of("call"), quote=True)
    cwd = html.escape(text_of("cwd"), quote=True)
    where = f' title="{cwd}"' if cwd else ""
    opened = " open" if state == "rodando" else ""
    return (
        f'<details class="terminal {state}" data-call="{call}"{opened}>'
        f'<summary{where}><span class="term-ico" aria-hidden="true">&gt;_</span>'
        f'<span class="term-titulo">{html.escape(title)}</span>{status}</summary>'
        f'<div class="term-saida"><pre>{body}</pre></div>{error}</details>'
    )


def _subagent_state(line: object, live: bool) -> str:
    state = getattr(line, "state", "")
    if state == "error":
        return "erro"
    if state == "completed":
        return "fundo" if (getattr(line, "extra", {}) or {}).get("background") else "feito"
    return "rodando" if live else "parado"


# Estado → (rótulo, marca).
_SUBAGENT_LOOK = {
    "rodando": ("Rodando", ""),
    "feito": ("Concluído", "✓"),
    "fundo": ("Em segundo plano", "↻"),
    "erro": ("Erro", "✕"),
    "parado": ("Interrompido", "■"),
}


def _duration(ms: int) -> str:
    seconds = max(1, round(ms / 1000))
    return f"{seconds}s" if seconds < 60 else f"{seconds // 60}min {seconds % 60:02d}s"


def _subagent(line: object, state: str) -> str:
    extra = getattr(line, "extra", {}) or {}
    label, mark = _SUBAGENT_LOOK[state]

    def text_of(key: str) -> str:
        value = extra.get(key)
        return value if isinstance(value, str) else ""

    call = html.escape(text_of("call"), quote=True)
    icon = f'<i class="sub-ico" aria-hidden="true">{mark}</i>' if mark else '<i class="spin"></i>'
    meta = [f'<span class="sub-estado">{label}</span>']
    meta.extend(f"<span>{html.escape(value)}</span>" for value in (text_of("agentType"), text_of("model")) if value)
    ms = extra.get("ms")
    # Em segundo plano a duração seria só a do disparo.
    if isinstance(ms, int) and state != "fundo":
        meta.append(f"<span>{_duration(ms)}</span>")
    body: list[str] = []
    if text_of("error"):
        body.append(f'<p class="sub-erro">{html.escape(text_of("error"))}</p>')
    if text_of("prompt"):
        body.append(
            f'<details class="sub-prompt" data-sub="{call}:prompt"><summary>Prompt</summary>'
            f"<pre>{html.escape(text_of('prompt'))}</pre></details>"
        )
    if text_of("report"):
        body.append(
            '<div class="sub-relatorio"><p class="sub-rotulo">Relatório</p>'
            f'<div class="md">{render_markdown(text_of("report"))}</div></div>'
        )
    elif state == "rodando":
        body.append('<p class="sub-vazio">O relatório chega quando o subagente terminar.</p>')
    elif not text_of("error"):
        body.append('<p class="sub-vazio">Sem relatório.</p>')
    return (
        f'<details class="subagente {state}" data-sub="{call}"><summary>{icon}'
        f'<span class="sub-titulo">{html.escape(getattr(line, "text", "") or "Subagente")}</span>'
        f'<span class="sub-meta">{"".join(meta)}</span></summary>'
        f'<div class="sub-corpo">{"".join(body)}</div></details>'
    )


def _subagents(batch: Sequence[object], states: Sequence[str]) -> str:
    """Um bloco por subagente. Com mais de um, o cabeçalho conta o grupo; sozinho, o título dele já é o cabeçalho."""
    head = ""
    if len(batch) > 1:
        notes = [
            f"{states.count(state)} {words}"
            for state, words in (("rodando", "rodando"), ("erro", "com erro"), ("parado", "sem terminar"))
            if state in states
        ]
        note = f"<small>{' · '.join(notes)}</small>" if notes else ""
        head = f'<p class="subagentes-top">{len(batch)} subagentes{note}</p>'
    items = "".join(_subagent(line, state) for line, state in zip(batch, states))
    return f'<section class="subagentes">{head}{items}</section>'


def _merge_thinking(thoughts: Sequence[object]) -> object | None:
    """Um só «Pensou» por bloco de trabalho. Sem texto e sem duração, some."""
    if not thoughts:
        return None
    texts: list[str] = []
    total_ms = 0
    has_ms = False
    for item in thoughts:
        text = str(getattr(item, "text", "") or "")
        if text and text not in texts:
            texts.append(text)
        extra = getattr(item, "extra", {}) or {}
        ms = extra.get("ms")
        if isinstance(ms, int) and ms > 0:
            total_ms += ms
            has_ms = True
    if not texts and not has_ms:
        return None
    payload: dict[str, object] = {"ms": total_ms} if has_ms else {}
    return type(
        "_Thought",
        (),
        {"kind": "thinking", "text": "\n\n".join(texts), "extra": payload},
    )()


def _thinking(line: object, index: int, live: bool) -> str:
    extra = getattr(line, "extra", {}) or {}
    ms = extra.get("ms")
    if isinstance(ms, int) and ms > 0:
        label = f"Pensou por {max(1, round(ms / 1000))}s"
    elif live:
        label = "Pensando"
    else:
        label = "Pensou"
    spin = '<i class="spin"></i>' if live and not isinstance(ms, int) else ""
    body = html.escape(getattr(line, "text", ""))
    return (
        f'<button class="think" type="button" data-think="{index}" aria-expanded="false">{spin}{label}</button>'
        f'<div class="think-body">{body}</div>'
    )


def _frontmatter(text: str) -> tuple[dict[str, object], str]:
    if not text.startswith("---"):
        return {}, text
    end = text.find("\n---", 3)
    if end == -1:
        return {}, text
    head = text[3:end].strip("\n").splitlines()
    body = text[end + 4 :].lstrip("\n")
    meta: dict[str, object] = {}
    todos: list[dict[str, str]] = []
    in_todos = False
    for raw in head:
        if not raw.strip():
            continue
        if not raw.startswith((" ", "-")):
            key, _, value = raw.partition(":")
            in_todos = key.strip() == "todos"
            if not in_todos:
                meta[key.strip()] = value.strip().strip("\"'")
            continue
        if not in_todos:
            continue
        entry = raw.strip()
        if entry.startswith("- "):
            todos.append({})
            entry = entry[2:]
        if todos and ":" in entry:
            key, _, value = entry.partition(":")
            todos[-1][key.strip()] = value.strip().strip("\"'")
    meta["todos"] = todos
    return meta, body


def _plan(line: object, todo_states: dict[str, str] | None = None) -> str:
    todo_states = todo_states or {}
    extra = getattr(line, "extra", {}) or {}
    text = getattr(line, "text", "") or ""
    tasks: list[tuple[str, str]] = []
    body_html = ""
    overview = ""
    raw_tasks = extra.get("tasks") if isinstance(extra, dict) else None
    if isinstance(raw_tasks, list):
        name = getattr(line, "name", "") or text or "Plano"
        for task in raw_tasks:
            if isinstance(task, dict):
                label = str(task.get("text") or "")
                tasks.append((label, todo_states.get(label) or str(task.get("state") or "")))
            else:
                tasks.append((str(task), todo_states.get(str(task), "")))
    else:
        meta, body = _frontmatter(text)
        heading = re.search(r"^#{1,3}\s+(.+)$", body, re.M)
        name = str(meta.get("name") or (heading.group(1) if heading else "") or getattr(line, "name", "") or "Plano")
        if name == "createPlan":
            name = "Plano"
        overview = str(meta.get("overview") or "")
        for todo in meta.get("todos") or []:
            if isinstance(todo, dict):
                label = str(todo.get("content") or todo.get("id") or "")
                tasks.append((label, todo_states.get(label) or str(todo.get("status") or "")))
        if body.strip() and getattr(line, "name", "") == "createPlan":
            body_html = (
                '<details class="plano-doc"><summary>Ver o plano</summary><div class="md">'
                + render_markdown(body)
                + "</div></details>"
            )
    items = [f'<li class="{_state(state)}">{html.escape(label)}</li>' for label, state in tasks if label]
    done = sum(1 for label, state in tasks if label and _state(state) == "done")
    meta_text = f"{done} de {len(items)} tarefas" if items else ""
    built = getattr(line, "state", "") == "built"
    button = (
        '<button class="acao" type="button" disabled>Construindo</button>'
        if built
        else '<button class="acao" type="button" data-build>Construir</button>'
    )
    return (
        '<section class="plano"><div class="plano-top"><div><b>'
        + html.escape(str(name))
        + "</b><small>"
        + html.escape(overview or meta_text)
        + ("</small><small>" + html.escape(meta_text) if overview and meta_text else "")
        + "</small></div>"
        + button
        + "</div><ul>"
        + "".join(items)
        + "</ul>"
        + body_html
        + "</section>"
    )


def _todos(line: object) -> str:
    extra = getattr(line, "extra", {}) or {}
    todos = [todo for todo in extra.get("todos") or [] if isinstance(todo, dict)]
    items = [
        f'<li class="{_state(todo.get("state"))}">{html.escape(str(todo.get("text") or ""))}</li>'
        for todo in todos
        if todo.get("text")
    ]
    done = sum(1 for todo in todos if todo.get("text") and _state(todo.get("state")) == "done")
    return (
        '<section class="plano tarefas"><div class="plano-top"><div><b>Tarefas</b><small>'
        + f"{done} de {len(items)} tarefas"
        + "</small></div></div><ul>"
        + "".join(items)
        + "</ul></section>"
    )


def _image(line: object, image_url: Callable[[str], str] | None) -> str:
    extra = getattr(line, "extra", {}) or {}
    description = getattr(line, "text", "") or ""
    path = extra.get("path") if isinstance(extra.get("path"), str) else ""
    url = image_url(path) if image_url is not None and path else ""
    caption = html.escape(description or "Gerou uma imagem")
    if not url:
        return f'<figure class="shot"><figcaption>{caption}</figcaption></figure>'
    return (
        f'<figure class="shot"><img src="{html.escape(url, quote=True)}" alt="{caption}" />'
        f"<figcaption>{caption}</figcaption></figure>"
    )


def _question_form(title: str, items: list[object]) -> str:
    blocks: list[str] = []
    for position, item in enumerate(items):
        if not isinstance(item, dict):
            continue
        kind = "checkbox" if item.get("multiple") else "radio"
        options = item.get("options") if isinstance(item.get("options"), list) else []
        labels = [
            f'<label><input type="{kind}" name="alternativa-{position}" value="{html.escape(str(option), quote=True)}" /> '
            f"{html.escape(str(option))}</label>"
            for option in options
            if str(option)
        ]
        labels.append(f'<label><input type="{kind}" name="alternativa-{position}" value="outro" /> Outro</label>')
        blocks.append(
            f'<div class="ask-item" data-q="{position}"><p>{html.escape(str(item.get("prompt") or ""))}</p>'
            + "".join(labels)
            + '<input class="ask-other" type="text" placeholder="Outro" hidden /></div>'
        )
    heading = f'<p class="ask-title">{html.escape(title)}</p>' if title and len(blocks) > 1 else ""
    return (
        '<form class="ask">'
        + heading
        + "".join(blocks)
        + '<div class="ask-actions"><button class="novo" type="button" data-ask="skip">Pular</button>'
        + '<button class="acao" type="button" data-ask="continue">Continuar</button></div></form>'
    )


def _question(line: object) -> str:
    extra = getattr(line, "extra", {}) or {}
    options = extra.get("options") if isinstance(extra, dict) else []
    if not isinstance(options, list):
        options = []
    item = {"prompt": getattr(line, "text", ""), "options": [option for option in options if isinstance(option, str)]}
    return _question_form("", [item])


def _answered(line: object) -> str:
    extra = getattr(line, "extra", {}) or {}
    skipped = getattr(line, "state", "") == "skipped"
    items = extra.get("items") if isinstance(extra.get("items"), list) else None
    answers = extra.get("answers") if isinstance(extra.get("answers"), list) else None
    if items is None:
        items = [{"prompt": getattr(line, "text", "")}]
        chosen = extra.get("chosen")
        answers = [str(chosen)] if isinstance(chosen, str) else []
    rows: list[str] = []
    for position, item in enumerate(items):
        prompt = str(item.get("prompt") or "") if isinstance(item, dict) else ""
        answer = "Pulou" if skipped else (str(answers[position]) if answers and position < len(answers) else "")
        rows.append(
            f'<p>{html.escape(prompt)}</p><p class="ask-answer">{html.escape(answer or "Sem resposta")}</p>'
        )
    if extra.get("phone") is True:
        rows.append(f"<p>{'Pulada' if skipped else 'Respondida'} pelo celular</p>")
    return '<div class="ask done">' + "".join(rows) + "</div>"
