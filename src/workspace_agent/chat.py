"""Chat do editor. Sem SDK, sem socket e sem segredo."""

from __future__ import annotations

import html
import re
from collections.abc import Sequence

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
EMPTY = "Nenhum chat aberto nesta pasta e nesta conta."
PLACEHOLDER = "Pedir uma continuação"
SEARCH = "Buscar modelos..."

_CITE = re.compile(r"(?<![\w/])((?:[\w.-]+/)*[\w.-]+\.[A-Za-z0-9]+):(\d+)")
_FENCE = re.compile(r"```(\w*)\n(.*?)```", re.S)
_STEPS = (
    ("read", "Lendo", "Leu"),
    ("grep", "Buscando", "Buscou"),
    ("search", "Buscando", "Buscou"),
    ("edit", "Editando", "Editou"),
    ("write", "Editando", "Editou"),
    ("shell", "Executando", "Executou"),
    ("mcp", "Chamando MCP", "Chamou MCP"),
)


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


def decide_model(choice: object, period: object, composer_id: str) -> tuple[object, str | None, bool]:
    """Devolve o modelo do envio, o aviso e se a run nomeada fica bloqueada."""
    if not isinstance(period, dict) or period.get("limited") is not True:
        return choice, None, False
    other = period.get("other")
    auto = period.get("auto")
    other_full = isinstance(other, int) and other >= 100
    auto_full = isinstance(auto, int) and auto >= 100
    if other_full and auto_full:
        return choice, NOTICE_EMPTY, True
    ident = model_identity(choice)
    if other_full and ident is not None and not is_composer(ident):
        return composer_id, NOTICE_LIMIT, False
    return choice, None, False


def chip_label(choice: object, models: Sequence[object]) -> str:
    ident = model_identity(choice)
    if ident is None:
        return "Auto"
    for model in models:
        if getattr(model, "id", None) == ident:
            name = getattr(model, "display_name", "") or ident
            return str(name)
    if is_composer(ident):
        return "Composer"
    return ident


def model_rows(models: Sequence[object], marked: object) -> list[dict[str, object]]:
    ident = model_identity(marked)
    rows: list[dict[str, object]] = [
        {
            "id": "auto",
            "displayName": "Auto",
            "detail": "Padrão da conta",
            "parameters": [],
            "on": ident is None,
        }
    ]
    for model in models:
        params = []
        defaults = getattr(model, "defaults", {}) or {}
        for param in getattr(model, "parameters", ()) or ():
            value = defaults.get(param.id, "")
            params.append(
                {
                    "id": param.id,
                    "displayName": param.display_name,
                    "value": value,
                }
            )
        model_id = str(getattr(model, "id", ""))
        rows.append(
            {
                "id": model_id,
                "displayName": getattr(model, "display_name", model_id),
                "parameters": params,
                "on": ident == model_id,
            }
        )
    return rows


def step_phrase(name: str, target: str, running: bool) -> str:
    key = name.lower()
    verb = name or "Passo"
    for prefix, now, done in _STEPS:
        if key.startswith(prefix):
            verb = now if running else done
            break
    label = f"{verb} {target}".strip()
    return label


def render_markdown(text: str) -> str:
    parts: list[str] = []
    cursor = 0
    for match in _FENCE.finditer(text):
        parts.append(_blocks(text[cursor : match.start()]))
        lang = html.escape(match.group(1) or "texto")
        code = html.escape(match.group(2).strip("\n"))
        parts.append(
            '<div class="codeblock"><div class="codehead"><span>'
            + lang
            + '</span><button type="button" data-copy>Copiar</button></div><pre>'
            + code
            + "</pre></div>"
        )
        cursor = match.end()
    parts.append(_blocks(text[cursor:]))
    return "".join(parts)


def _blocks(text: str) -> str:
    lines = text.splitlines()
    built: list[str] = []
    index = 0
    while index < len(lines):
        line = lines[index]
        if (
            line.strip().startswith("|")
            and index + 1 < len(lines)
            and _rule(lines[index + 1])
        ):
            header = _cells(line)
            index += 2
            body: list[str] = []
            while index < len(lines) and lines[index].strip().startswith("|"):
                body.append(
                    "<tr>"
                    + "".join(f"<td>{_inline(cell)}</td>" for cell in _cells(lines[index]))
                    + "</tr>"
                )
                index += 1
            head = "".join(f"<th>{_inline(cell)}</th>" for cell in header)
            built.append("<table><tr>" + head + "</tr>" + "".join(body) + "</table>")
            continue
        if line.startswith("- "):
            items: list[str] = []
            while index < len(lines) and lines[index].startswith("- "):
                items.append("<li>" + _inline(lines[index][2:]) + "</li>")
                index += 1
            built.append("<ul>" + "".join(items) + "</ul>")
            continue
        if line.strip() == "":
            index += 1
            continue
        built.append("<p>" + _inline(line) + "</p>")
        index += 1
    return "".join(built)


def _rule(line: str) -> bool:
    return "-" in line and set(line.replace("|", "").replace(":", "").replace("-", "").strip()) <= set()


def _cells(line: str) -> list[str]:
    return [cell.strip() for cell in line.strip().strip("|").split("|")]


def _inline(text: str) -> str:
    pieces: list[str] = []
    cursor = 0
    for match in _CITE.finditer(text):
        pieces.append(_format(text[cursor : match.start()]))
        path = html.escape(match.group(1), quote=True)
        line = match.group(2)
        pieces.append(
            f'<button class="cite" type="button" data-path="{path}" data-line="{line}">{path}:{line}</button>'
        )
        cursor = match.end()
    pieces.append(_format(text[cursor:]))
    return "".join(pieces)


def _format(text: str) -> str:
    escaped = html.escape(text)
    escaped = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", escaped)
    escaped = re.sub(r"`([^`]+)`", r"<code>\1</code>", escaped)
    return escaped


def thread_view(lines: Sequence[object], status: str) -> dict[str, object]:
    running = status == "running"
    steps = []
    tools = [line for line in lines if getattr(line, "kind", "") == "tool"]
    for index, line in enumerate(tools):
        state = getattr(line, "state", "")
        active = state == "running" or (
            running and state not in {"completed", "error"} and index == len(tools) - 1
        )
        if state == "completed":
            active = False
        steps.append(
            {
                "text": step_phrase(getattr(line, "name", ""), getattr(line, "text", ""), active),
                "current": active,
                "fail": state == "error",
            }
        )
    pieces: list[str] = []
    if running:
        pieces.append('<p class="working"><i class="spin"></i>Trabalhando</p>')
        for step in steps:
            klass = "tool now" if step["current"] else "tool"
            if step["fail"]:
                klass = "tool fail"
            pieces.append(f'<p class="{klass}">{html.escape(str(step["text"]))}</p>')
    for line in lines:
        kind = getattr(line, "kind", "")
        text = getattr(line, "text", "")
        if kind == "user" and getattr(line, "state", "") == "steer":
            pieces.append(f'<p class="steer-mark">{STEER_MARK}</p>')
            pieces.append(f'<p class="user">{html.escape(text)}</p>')
        elif kind == "user":
            pieces.append(f'<p class="user">{html.escape(text)}</p>')
        elif kind == "assistant" and text:
            pieces.append('<div class="assistant md">' + render_markdown(text) + "</div>")
        elif kind == "thinking":
            pieces.append('<button class="think" type="button" aria-expanded="false">Pensou</button>')
            pieces.append(f'<p class="think-body">{html.escape(text)}</p>')
        elif kind == "plan":
            pieces.append(_plan(line))
        elif kind == "question" and getattr(line, "state", "") not in {"answered", "skipped"}:
            pieces.append(_question(line))
        elif kind == "image":
            pieces.append(
                '<figure class="shot"><figcaption>Gerou uma imagem</figcaption></figure>'
            )
        elif kind == "tool" and not running:
            fail = " fail" if getattr(line, "state", "") == "error" else ""
            extra = getattr(line, "extra", {}) or {}
            diff = ""
            if isinstance(extra.get("added"), int) and isinstance(extra.get("removed"), int):
                diff = f' <span class="diff">+{extra["added"]} <i>−{extra["removed"]}</i></span>'
            pieces.append(
                f'<p class="tool{fail}">{html.escape(step_phrase(getattr(line, "name", ""), text, False))}{diff}</p>'
            )
    if not running and any(getattr(line, "kind", "") == "thinking" for line in lines):
        pass
    return {
        "header": "Trabalhando" if running else "Pensou",
        "steps": steps,
        "html": "".join(pieces),
        "sendLabel": "Parar" if running else "Enviar",
    }


def _plan(line: object) -> str:
    extra = getattr(line, "extra", {}) or {}
    tasks = extra.get("tasks") if isinstance(extra, dict) else None
    name = getattr(line, "name", "") or getattr(line, "text", "") or "Plano"
    items = []
    if isinstance(tasks, list):
        for task in tasks:
            if isinstance(task, dict):
                label = html.escape(str(task.get("text") or ""))
                state = task.get("state")
            else:
                label = html.escape(str(task))
                state = ""
            klass = "done" if state == "done" else "now" if state == "now" else ""
            items.append(f'<li class="{klass}">{label}</li>')
    count = len(items)
    meta = f"{count} de {count} tarefas" if count else ""
    return (
        '<section class="plano"><div class="plano-top"><div><b>'
        + html.escape(str(name))
        + "</b><small>"
        + html.escape(meta)
        + '</small></div><button class="acao" type="button">Construir</button></div><ul>'
        + "".join(items)
        + "</ul></section>"
    )


def _question(line: object) -> str:
    extra = getattr(line, "extra", {}) or {}
    options = extra.get("options") if isinstance(extra, dict) else []
    if not isinstance(options, list):
        options = []
    labels = []
    for option in options:
        if isinstance(option, str) and option:
            labels.append(
                "<label><input type=\"radio\" name=\"alternativa\" value=\""
                + html.escape(option, quote=True)
                + "\" /> "
                + html.escape(option)
                + "</label>"
            )
    labels.append('<label><input type="radio" name="alternativa" value="outro" /> Outro</label>')
    return (
        '<form class="ask"><p>'
        + html.escape(getattr(line, "text", ""))
        + "</p>"
        + "".join(labels)
        + '<input class="ask-other" type="text" placeholder="Outro" hidden />'
        + '<div class="ask-actions"><button class="novo" type="button" data-ask="skip">Pular</button>'
        + '<button class="acao" type="button" data-ask="continue">Continuar</button></div></form>'
    )
