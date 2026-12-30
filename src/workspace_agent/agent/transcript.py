"""As linhas do fio de uma conversa: juntar, desenhar e transcrever. Só funções, sem estado."""

from __future__ import annotations

import json

from workspace_agent.agent import terminals
from workspace_agent.agent.run_types import RUN_FAILED
from workspace_agent.core.domain import RunLine, TOOL_END, live_tools, output_tail

# Limite, em caracteres, das mensagens anteriores que o agente novo recebe no primeiro prompt. Sem fonte no SDK
# (tarefa 2.12 aberta): valor proposto no `code-spec.md`, a confirmar com o SDK real.
SEED_LIMIT = 60_000
SEED_HEAD = (
    "Esta conversa recomeçou a partir de uma mensagem editada. As mensagens anteriores estão abaixo, só em texto "
    "(as saídas de ferramentas e de arquivos não vêm)."
)
SEED_TAIL = "Mensagem atual do usuário (responda a esta):"
# Prompt curto demais ("oi") some de dentro de palavras; só se tira da mensagem o que é longo o bastante.
PROMPT_MIN = 8


def line_from_json(raw: object) -> RunLine | None:
    if not isinstance(raw, dict):
        return None
    kind = raw.get("kind")
    if not isinstance(kind, str):
        return None
    text = raw.get("text") if isinstance(raw.get("text"), str) else ""
    name = raw.get("name") if isinstance(raw.get("name"), str) else ""
    state = raw.get("state") if isinstance(raw.get("state"), str) else ""
    if raw.get("mark") == "Direcionamento":
        state = "steer"
    elif raw.get("mark") == "Na fila":
        state = "queued"
    extra = raw.get("extra") if isinstance(raw.get("extra"), dict) else {}
    hidden = {"key", "secret", "token", "api_key", "apiKey"}
    clean = {str(key): value for key, value in extra.items() if str(key) not in hidden}
    return RunLine(kind, text, name, state, clean)


def coalesce(lines: list[RunLine]) -> list[RunLine]:
    merged: list[RunLine] = []
    for line in lines:
        if line.kind == "assistant" and line.text == "":
            continue
        absorb(merged, line)
    return merged


def absorb(lines: list[RunLine], line: RunLine) -> None:
    """Junta o pedaço que continua a linha anterior: texto, pensamento ou a mesma ferramenta."""
    call = line.extra.get("call")
    if call:
        for index, old in enumerate(lines):
            if old.extra.get("call") == call:
                if line.name == "task" and old.name == "task":
                    # O fim do subagente pode vir sem `args`: o que o começo trouxe (título, prompt, tipo) fica.
                    line.extra = {**old.extra, **line.extra}
                    line.text = line.text or old.text
                elif line.name == "shell" and old.name == "shell":
                    line = _merge_shell(old, line)
                lines[index] = line
                return
    previous = next((old for old in reversed(lines) if old.kind != "status"), None)
    if line.delta and previous is not None and previous.kind == line.kind:
        # Token do stream: concatena tal como veio. A heurística abaixo é para mensagens
        # completas (eco de messages() e histórico) e apagaria tokens repetidos.
        if line.kind == "assistant" or (line.kind == "thinking" and "ms" not in previous.extra):
            previous.text += line.text
            return
    if line.kind == "assistant" and previous is not None and previous.kind == "assistant":
        previous.text = _join_answer(previous.text, line.text)
        return
    if line.kind == "thinking" and previous is not None and previous.kind == "thinking":
        if "ms" in previous.extra:
            # Pensamento já fechado: duração repetida ou texto igual não abre outro bloco.
            if not line.text:
                if "ms" in line.extra:
                    previous.extra["ms"] = line.extra["ms"]
                return
            if line.text == previous.text or previous.text.startswith(line.text) or line.text.startswith(previous.text):
                if "ms" in line.extra:
                    previous.extra["ms"] = line.extra["ms"]
                return
            lines.append(line)
            return
        if line.text:
            previous.text = _join_answer(previous.text, line.text)
        if "ms" in line.extra:
            previous.extra["ms"] = line.extra["ms"]
        return
    lines.append(line)


def _merge_shell(old: RunLine, new: RunLine) -> RunLine:
    """A linha de um comando: o pedaço ao vivo soma à saída, e o fim não apaga o comando nem a saída já lida."""
    if old.state in TOOL_END and new.state not in TOOL_END:
        return old
    extra = {**old.extra, **new.extra}
    before, after = str(old.extra.get("output") or ""), str(new.extra.get("output") or "")
    # No fim vale a saída do resultado; antes dele, cada linha traz só o pedaço novo.
    output = (after or before) if new.state in TOOL_END else output_tail(before + after)
    if output:
        extra["output"] = output
    return RunLine(
        "tool",
        text=new.text or old.text,
        name="shell",
        state=new.state or old.state,
        extra=extra,
        delta=old.delta and new.delta,
    )


def _terminal_title(command: str) -> str:
    flat = " ".join(command.split())
    return flat if len(flat) <= 60 else flat[:59] + "…"


def terminal_rows(lines: list[RunLine], status: str, background: list[terminals.Background]) -> list[dict[str, str]]:
    """As linhas da faixa acima do compositor: os comandos em curso e os que seguem em segundo plano."""
    rows: list[dict[str, str]] = []
    for line in live_tools(lines, "shell") if status == "running" else []:
        call = line.extra.get("call")
        if isinstance(call, str):
            title = str(line.extra.get("description") or line.extra.get("command") or line.text or "Comando")
            rows.append({"id": f"run:{call}", "title": _terminal_title(title), "state": "running", "call": call})
    rows.extend(
        {"id": item.id, "title": _terminal_title(item.command), "state": "background", "call": item.call}
        for item in background
    )
    return rows


def _join_answer(previous: str, incoming: str) -> str:
    if not incoming:
        return previous
    if not previous:
        return incoming
    if incoming == previous or incoming.startswith(previous):
        return incoming
    if previous.startswith(incoming):
        return previous
    if incoming in previous:
        return previous
    if previous in incoming:
        return incoming
    return previous + incoming


def render_line(line: RunLine) -> str:
    payload: dict[str, object]
    if line.kind == "assistant":
        payload = {"kind": "assistant", "text": line.text}
    elif line.kind == "user":
        payload = {"kind": "user", "text": line.text}
        if line.state == "steer":
            payload["mark"] = "Direcionamento"
        elif line.state == "queued":
            payload["mark"] = "Na fila"
    elif line.kind == "tool":
        payload = {"kind": "tool", "name": line.name, "state": line.state}
        added = line.extra.get("added")
        removed = line.extra.get("removed")
        if isinstance(added, int) and isinstance(removed, int):
            payload["added"] = added
            payload["removed"] = removed
    elif line.kind == "thinking":
        payload = {"kind": "thinking", "text": line.text}
    elif line.kind == "plan":
        payload = {"kind": "plan", "name": line.name, "text": line.text, "state": line.state}
    elif line.kind == "question":
        options = line.extra.get("options")
        payload = {
            "kind": "question",
            "text": line.text,
            "options": list(options) if isinstance(options, list) else [],
        }
    elif line.kind == "image":
        payload = {"kind": "image", "text": line.text or "Gerou uma imagem"}
    elif line.kind == "todos":
        todos = line.extra.get("todos")
        payload = {"kind": "todos", "todos": list(todos) if isinstance(todos, list) else []}
    else:
        payload = {"kind": "status", "state": line.state}
        if line.text:
            payload["message"] = line.text
    return json.dumps(payload, ensure_ascii=False)


def _seed_messages(kept: list[RunLine]) -> list[tuple[str, str]]:
    """As mensagens que o modelo guardava, em texto: usuário e assistente (e o resumo, se houver).

    Com uma linha `summary` mantida, vale o resumo e só o que veio depois dele. Fora: ferramenta, pensamento, plano,
    pergunta, imagem, status e o pedido descartado.
    """
    summaries = [index for index, line in enumerate(kept) if line.kind == "summary" and line.text.strip()]
    messages: list[tuple[str, str]] = []
    rest = kept
    if summaries:
        messages.append(("Resumo da conversa anterior", kept[summaries[-1]].text.strip()))
        rest = kept[summaries[-1] + 1 :]
    for line in rest:
        text = line.text.strip()
        if not text:
            continue
        if line.kind == "user" and line.state != "dropped":
            messages.append(("Usuário", text))
        elif line.kind == "assistant":
            messages.append(("Assistente", text))
    return messages


def seed_prompt(kept: list[RunLine], edited: str, limit: int | None = None) -> tuple[str, bool]:
    """O primeiro prompt do agente novo: as mensagens anteriores como transcrição e, depois, o texto editado.

    Sem mensagem anterior (editar a primeira) o prompt é só `edited`. Passando de `limit` caracteres, corta as trocas
    mais antigas, inteiras (uma troca começa numa mensagem do usuário); a última, se ainda não couber, perde o começo.
    Devolve o prompt e se houve corte.
    """
    messages = _seed_messages(kept)
    if not messages:
        return edited, False
    cap = SEED_LIMIT if limit is None else limit
    groups: list[list[str]] = []
    for role, text in messages:
        block = f"{role}: {text}"
        if role == "Usuário" or not groups:
            groups.append([block])
        else:
            groups[-1].append(block)

    def size() -> int:
        return sum(len(block) + 2 for group in groups for block in group)

    trimmed = False
    while len(groups) > 1 and size() > cap:
        groups.pop(0)
        trimmed = True
    body = "\n\n".join(block for group in groups for block in group)
    if len(body) > cap:
        body = "…" + body[len(body) - max(cap - 1, 0) :] if cap > 1 else ""
        trimmed = True
    if not body:
        return edited, trimmed
    return f"{SEED_HEAD}\n\n{body}\n\n{SEED_TAIL}\n{edited}", trimmed


def line_index(raw: object) -> int | None:
    """O índice de linha que o webview manda: inteiro (ou texto de dígitos); qualquer outra coisa não vale."""
    if isinstance(raw, bool):
        return None
    if isinstance(raw, int):
        return raw
    if isinstance(raw, str) and raw.strip().isdigit():
        return int(raw.strip())
    return None


def without_shared(text: str, prompt: str) -> str:
    """Tira de `text` todo trecho de pelo menos `PROMPT_MIN` caracteres que também está em `prompt`.

    Prompt curto demais ("oi") some de dentro de palavras: só o que é longo o bastante é tirado.
    """
    if len(prompt) < PROMPT_MIN:
        return text
    kept: list[str] = []
    index = 0
    while index < len(text):
        end = index + PROMPT_MIN
        if end <= len(text) and text[index:end] in prompt:
            while end < len(text) and text[index : end + 1] in prompt:
                end += 1
            index = end
            continue
        kept.append(text[index])
        index += 1
    return "".join(kept)


def run_error(lines: list[RunLine], status: str) -> dict[str, str] | None:
    """O erro da última run para o aviso acima do compositor. Some com a run em curso, com o X e com a ação seguinte."""
    if status == "running" or not lines:
        return None
    last = lines[-1]
    if last.kind != "status" or last.state != "error" or last.extra.get("dismissed"):
        return None
    code = last.extra.get("code")
    request = last.extra.get("request_id")
    return {
        "title": "Falha na run",
        "message": last.text or RUN_FAILED,
        "code": code if isinstance(code, str) else "",
        "requestId": request if isinstance(request, str) else "",
    }
