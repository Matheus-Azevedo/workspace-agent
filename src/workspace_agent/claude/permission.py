"""O que o Claude pede, em texto para o celular. Puro: recebe o pedido `can_use_tool` e devolve o cartão."""

from __future__ import annotations

import json
import os
from collections.abc import Callable

QUESTION_TOOL = "AskUserQuestion"
PERMISSION_DONE = "Esse pedido já foi respondido."
MAX_PREVIEW = 4000
MAX_WHERE = 300

Clean = Callable[[str], str]


def _text(value: object) -> str:
    return value if isinstance(value, str) else ""


def _where(path: str, root: str) -> str:
    """O caminho a partir da pasta do espaço. Fora dela, inteiro: a pessoa precisa ver que é fora."""
    if root and path.startswith(root.rstrip("/") + "/"):
        return path[len(root.rstrip("/")) + 1 :]
    return path


def _marked(mark: str, text: str) -> str:
    return "\n".join(f"{mark} {line}" for line in text.splitlines())


def _change(old: str, new: str) -> str:
    return "\n".join(part for part in (_marked("-", old), _marked("+", new)) if part)


def permission_of(request: dict[str, object], root: str, clean: Clean) -> dict[str, object]:
    name = _text(request.get("tool_name"))
    raw = request.get("input")
    given: dict[str, object] = raw if isinstance(raw, dict) else {}
    path = _where(_text(given.get("file_path")) or _text(given.get("notebook_path")), root)
    if name == "Bash":
        title, where, preview = "Rodar este comando?", f"Na pasta {os.path.basename(root)}" if root else "", _text(given.get("command"))
    elif name == "Write":
        title, where, preview = "Gravar este arquivo?", path, _text(given.get("content"))
    elif name == "Edit":
        title, where, preview = "Alterar este arquivo?", path, _change(_text(given.get("old_string")), _text(given.get("new_string")))
    elif name == "NotebookEdit":
        title, where, preview = "Alterar este arquivo?", path, _text(given.get("new_source"))
    elif name == "Read":
        title, where, preview = "Ler este arquivo?", path, path
    elif name == "WebFetch":
        title, where, preview = "Abrir este endereço?", "", _text(given.get("url"))
    elif name == "WebSearch":
        title, where, preview = "Pesquisar na internet?", "", _text(given.get("query"))
    elif name == "ExitPlanMode":
        title, where, preview = "Seguir com este plano?", "", _text(given.get("plan"))
    else:
        title, where, preview = "Usar esta ferramenta?", name, json.dumps(given, ensure_ascii=False, indent=2) if given else ""
    # A limpeza vem antes do corte: um segredo partido ao meio não casaria com o padrão.
    shown = clean(preview)
    return {
        "title": title,
        "where": clean(where)[:MAX_WHERE],
        "preview": shown[:MAX_PREVIEW],
        "truncated": len(shown) > MAX_PREVIEW,
    }


def _questions(request: dict[str, object]) -> list[dict[str, object]]:
    given = request.get("input")
    raw = given.get("questions") if isinstance(given, dict) else None
    return [item for item in raw if isinstance(item, dict) and _text(item.get("question"))] if isinstance(raw, list) else []


def question_of(request: dict[str, object], clean: Clean) -> dict[str, object]:
    """No formato da pergunta do Cursor, que o app já mostra."""
    items = []
    for item in _questions(request):
        options = item.get("options")
        labels = [_text(option.get("label")) for option in options if isinstance(option, dict)] if isinstance(options, list) else []
        items.append(
            {
                "prompt": clean(_text(item.get("question"))),
                "options": [clean(label) for label in labels if label],
                "multiple": item.get("multiSelect") is True,
            }
        )
    return {"title": "", "questions": items}


def answers_for(request: dict[str, object], given: object) -> dict[str, object] | None:
    """A entrada da pergunta com as respostas, na ordem. `None` se falta alguma."""
    questions = _questions(request)
    answers = [item.strip() for item in given if isinstance(item, str)] if isinstance(given, list) else []
    if not questions or len(answers) != len(questions) or not all(answers):
        return None
    raw = request.get("input")
    return {
        **(raw if isinstance(raw, dict) else {}),
        "answers": {_text(item.get("question")): answer for item, answer in zip(questions, answers, strict=True)},
    }
