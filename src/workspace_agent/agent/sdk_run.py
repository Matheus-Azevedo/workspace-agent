"""Adaptador do cursor-sdk. O import acontece só ao abrir uma run."""

from __future__ import annotations

import asyncio
import hashlib
import importlib
import inspect
import json
import re
import secrets
import threading
import time
from collections.abc import Callable, Mapping
from contextvars import ContextVar

from workspace_agent.agent import terminals
from workspace_agent.core.domain import AgentGone, RunLine, output_tail
from workspace_agent.agent.questions import Questions, parse_items
from workspace_agent.agent.run_types import ORPHAN_CODE, Opened, REATTACH_FAILED, RUN_FAILED, RunRequest, explain

SDK_NAME = "cursor-sdk"
RUNTIME = "local"
SKILL_TOOL = "read_skill"
QUESTION_TOOL = "ask_question"
_OWN = {SKILL_TOOL, QUESTION_TOOL}
_TARGETS = ("path", "file", "target", "pattern", "globPattern", "query", "command", "url", "description", "toolName")


# Prazo, em segundos, de cada chamada ao SDK. Sempre acima do prazo interno do SDK (unário 60 s, `launch_bridge` 30 s),
# para o erro tipado dele chegar antes. O de `cancel` inclui a espera de `CONFIRM_WAIT`; somado ao que `Runs.cancel`
# ainda gasta depois (`PULL_WAIT` + o pull final, 11 s), fica abaixo dos 30 s que a extensão dá a «Parar».
# O de `summarize` inclui acordar o agente (`resume`) e o resumo do modelo; a extensão dá mais que launch + este.
DEADLINES = {
    "launch": 45.0,
    "open": 90.0,
    "resume": 90.0,
    "send": 75.0,
    "steer": 30.0,
    "cancel": 15.0,
    "pull": 5.0,
    "summarize": 120.0,
    # `reattach`: `get_run`, o `resume` que fecha a órfã e a segunda `get_run`, cada uma com o prazo interno do SDK.
    "attach": 90.0,
    # Roda dentro de `editor_document`: curto, para a tela não esperar pelo cartão de contexto.
    "context": 2.0,
}
# Idade, em segundos, a partir da qual o `tokenDetails` guardado de uma run em curso é pedido de novo.
CONTEXT_STALE = 30.0
# Quantas runs o cache do contexto guarda (ele sobrevive ao fim da run, para o cartão não voltar à estimativa).
CONTEXT_KEPT = 64
# A bridge do cursor-sdk 1.5.3 não declara nenhum destes no `sdk.v1`; ficam para a que passar a declarar.
CONTEXT_METHODS = ("GetPromptContextUsage", "GetRunPromptContextUsage")
# Quanto o `_read` espera `run.wait()` depois do stream (só quando o estado ainda não é conhecido), e quanto o cancelar
# espera o fim do `_read`. `CONFIRM_WAIT` fica acima de `RESULT_WAIT`: o cancelar não perde a corrida para o `_result`.
RESULT_WAIT = 5.0
CONFIRM_WAIT = 10.0
CLOSE_WAIT = 5.0
# Teto do replay (`observe`) de uma run que já terminou: um stream que não fecha não prende a run, e o estado vem do snapshot.
REPLAY_WAIT = 30.0


class RunStartError(Exception):
    """A porta não conseguiu a operação.

    `code`: `auth`, `limit`, `busy`, `network`, `timeout` ou `other`; o resumo soma `not_local` (agente de nuvem),
    `empty` (sem conversa salva) e `no_summary` (o SDK não devolveu o texto).
    """

    def __init__(self, code: str = "other", retry_after: str | None = None) -> None:
        super().__init__()
        self.code = code
        self.retry_after = retry_after


def _names(exc: BaseException | None) -> set[str]:
    return {item.__name__ for item in type(exc).__mro__} if exc is not None else set()


def classify(exc: BaseException) -> str:
    """O código curto do erro do SDK. Lê o nome da classe: o import do SDK só acontece ao abrir uma run."""
    names = _names(exc)
    if isinstance(exc, TimeoutError) or "APITimeoutError" in names:
        return "timeout"
    if names & {"AuthenticationError", "PermissionDeniedError"}:
        return "auth"
    if "RateLimitError" in names:
        return "limit"
    if "AgentBusyError" in names:
        return "busy"
    if "NetworkError" in names:
        return "network"
    return "other"


def typed(exc: BaseException) -> RunStartError:
    """`RunStartError` com o código do erro e, no limite de uso, o `retry_after` do SDK."""
    code = classify(exc)
    wait = getattr(exc, "retry_after", None) if code == "limit" else None
    return RunStartError(code, str(wait) if wait is not None else None)


def _text_of(value: object) -> str:
    return value if isinstance(value, str) else ""


def _error_line(result: object) -> RunLine:
    """A linha `status` de erro com o motivo e o código do `RunResult` (ou do snapshot) do SDK."""
    message = getattr(result, "error_message", None)
    return RunLine(
        "status",
        text=message if isinstance(message, str) else "",
        state="error",
        extra={
            "code": _text_of(getattr(result, "error_code", None)),
            "request_id": _text_of(getattr(result, "request_id", None)),
        },
    )


def _is_network(exc: BaseException) -> bool:
    return "NetworkError" in _names(exc)


def _before_reaching(exc: BaseException) -> bool:
    """A conexão recusada (`httpx.ConnectError`) prova que a chamada nem chegou à ponte."""
    return "ConnectError" in _names(exc.__cause__)


# Códigos do erro do `steer` que sobem ao chamador; os outros viram recusa (`False`).
_STEER_RAISES = {"auth", "limit", "busy", "network", "timeout"}


class _Finish(asyncio.Event):
    """Disparado no fim do `_read` da run. `state` é o estado final que o `_read` achou."""

    state = ""


class _Replay:
    """O que o `_read` de uma run reanexada precisa: de onde reproduzir e com quem falar.

    `terminal`: a run já tinha acabado no `get_run` (o replay tem teto, `REPLAY_WAIT`). `on_delta` é o do par próprio da
    run: o `observe` devolve eventos crus, sem passar pelo `_handle_event` do SDK que o chamaria.
    """

    def __init__(
        self, client: object, offset: str, options: dict[str, str], on_delta: Callable[[object], None], terminal: bool
    ) -> None:
        self.client = client
        self.offset = offset
        self.options = options
        self.on_delta = on_delta
        self.terminal = terminal


def slot_for(account: str, cwd: str) -> tuple[str, str]:
    return (account, cwd)


# O marcador da ponte que está subindo (ver `_mark_bridge_env`). Por contexto: duas pontes não trocam o marcador.
_BRIDGE_MARK: ContextVar[str] = ContextVar("workspace_agent_bridge_mark", default="")


def _mark_bridge_env() -> None:
    """Põe o marcador no ambiente só do processo da ponte; os comandos dela o herdam (`terminals.MARK`).

    É o que ainda liga à ponte um `cmd &` adotado pelo init. O SDK 1.5.3 não aceita `env` no `launch_bridge`: troca a
    função privada que monta o ambiente. Sem ela (outra versão, fake), só os descendentes diretos são reconhecidos.
    """
    try:
        module = importlib.import_module("cursor_sdk._async_bridge")
    except Exception:
        return
    original = getattr(module, "_bridge_subprocess_env", None)
    if not callable(original) or getattr(original, "marks", False):
        return

    def marked() -> dict[str, str]:
        env = dict(original())
        mark = _BRIDGE_MARK.get()
        if mark:
            env[terminals.MARK] = mark
        return env

    marked.marks = True  # type: ignore[attr-defined]
    module._bridge_subprocess_env = marked  # type: ignore[attr-defined]


def _local_options(factory: Callable[..., object], request: RunRequest, tools: dict[str, object]) -> object:
    """`cwd` é a raiz principal (escopa o armazém do agente); `dirs`, as outras raízes, sem repetir."""
    dirs = [item for item in dict.fromkeys(request.dirs) if item and item != request.cwd]
    return factory(cwd=request.cwd, dirs=dirs or None, custom_tools=tools)


def lines_from_message(message: object) -> list[RunLine]:
    kind = getattr(message, "type", None)
    if kind == "assistant":
        content = getattr(getattr(message, "message", None), "content", ()) or ()
        lines: list[RunLine] = []
        for block in content:
            if getattr(block, "type", None) == "text":
                text = getattr(block, "text", "")
                if isinstance(text, str) and text:
                    lines.append(RunLine("assistant", text=text))
        return lines
    if kind == "thinking":
        text = getattr(message, "text", "")
        duration = getattr(message, "thinking_duration_ms", None)
        extra = {"ms": duration} if isinstance(duration, int) else {}
        return [RunLine("thinking", text=text if isinstance(text, str) else "", extra=extra)]
    if kind == "task":
        text = getattr(message, "text", "")
        status = getattr(message, "status", "")
        return [
            RunLine(
                "plan",
                text=text if isinstance(text, str) else "",
                state=status if isinstance(status, str) else "",
            )
        ]
    if kind == "tool_call":
        return _tool_lines(message)
    return []


def lines_from_delta(update: object) -> list[RunLine]:
    """Pedacos do on_delta: texto e pensamento entram no fio antes da mensagem completa."""
    kind = getattr(update, "type", None)
    if kind == "text-delta":
        text = getattr(update, "text", "")
        if isinstance(text, str) and text:
            return [RunLine("assistant", text=text, delta=True)]
        return []
    if kind == "thinking-delta":
        text = getattr(update, "text", "")
        if isinstance(text, str) and text:
            return [RunLine("thinking", text=text, delta=True)]
        return []
    if kind == "thinking-completed":
        duration = getattr(update, "thinking_duration_ms", None)
        if isinstance(duration, int):
            return [RunLine("thinking", text="", extra={"ms": duration})]
        return []
    if kind == "shell-tool-call-delta":
        call = getattr(update, "call_id", "")
        content = getattr(update, "content", "")
        if isinstance(call, str) and call and isinstance(content, str) and content:
            extra = {"call": call, "output": output_tail(content)}
            return [RunLine("tool", name="shell", state="running", delta=True, extra=extra)]
    return []


# Teto, em caracteres, do comando de um shell no fio e no disco (a saída usa `SHELL_OUTPUT_LIMIT`).
COMMAND_LIMIT = 4000


def _shell_line(args: object, result: object, state: str, call: str) -> RunLine:
    """A linha de um comando do agente. Só entram as chaves com valor, todas no primeiro nível do `extra`."""
    args = args if isinstance(args, dict) else {}
    result = result if isinstance(result, dict) else {}
    value = result.get("value") if isinstance(result.get("value"), dict) else {}
    error = result.get("error") if isinstance(result.get("error"), dict) else {}
    command = _text_of(args.get("command")) or _text_of(error.get("command"))
    extra: dict[str, object] = {}
    for key, text in (
        ("call", call),
        ("command", command[:COMMAND_LIMIT]),
        ("cwd", _text_of(args.get("workingDirectory"))),
        ("description", _text_of(args.get("description"))[:200]),
        ("output", output_tail("".join(_text_of(value.get(key)) for key in ("stdout", "stderr")))),
        ("signal", _text_of(value.get("signal"))),
        ("error", _text_of(error.get("message"))[:500]),
    ):
        if text:
            extra[key] = text
    for key, source in (("exit", "exitCode"), ("ms", "executionTime")):
        number = value.get(source)
        if isinstance(number, (int, float)) and not isinstance(number, bool):
            extra[key] = int(number)
    failed = state == "error" or result.get("status") == "error"
    return RunLine("tool", text=command[:COMMAND_LIMIT], name="shell", state="error" if failed else state, extra=extra)


# Teto, em caracteres, do prompt, do relatório e do erro de um subagente no fio e no disco.
SUBAGENT_LIMIT = 20_000


def _clip(value: object) -> str:
    if not isinstance(value, str):
        return ""
    return value if len(value) <= SUBAGENT_LIMIT else value[: SUBAGENT_LIMIT - 1] + "…"


def _agent_type(raw: object) -> str:
    """`subagentType` é `{kind, name?}`; no `custom` vale o nome."""
    if not isinstance(raw, dict):
        return ""
    kind = raw.get("kind")
    if kind == "custom" and isinstance(raw.get("name"), str) and raw["name"]:
        return raw["name"]
    return kind if isinstance(kind, str) and kind != "unspecified" else ""


def _subagent_report(value: dict[str, object]) -> str:
    """O último `assistantMessage` dos passos do subagente; sem passos, o `resultSuffix`."""
    steps = value.get("conversationSteps")
    for step in reversed(steps if isinstance(steps, list) else []):
        if not isinstance(step, dict):
            continue
        # A ponte manda o JSON do protobuf (`{assistantMessage: …}`); o tipo do SDK TS é `{type, message}`.
        message = step.get("message") if step.get("type") == "assistantMessage" else step.get("assistantMessage")
        if isinstance(message, dict) and isinstance(message.get("text"), str) and message["text"].strip():
            return message["text"]
    suffix = value.get("resultSuffix")
    return suffix if isinstance(suffix, str) else ""


def _task_line(args: object, result: object, state: str, call: str) -> RunLine:
    """A linha de um subagente. Só entram as chaves com valor: o fim sem `args` não apaga o prompt do começo.

    `prompt` e `report` ficam como texto no primeiro nível do `extra`, onde a gravação tira os segredos.
    """
    args = args if isinstance(args, dict) else {}
    result = result if isinstance(result, dict) else {}
    value = result.get("value") if isinstance(result.get("value"), dict) else {}
    error = result.get("error") if isinstance(result.get("error"), dict) else {}
    description = args.get("description")
    extra: dict[str, object] = {}
    for key, text in (
        ("call", call),
        ("agentType", _agent_type(args.get("subagentType"))),
        ("model", args.get("model")),
        ("prompt", _clip(args.get("prompt"))),
        ("report", _clip(_subagent_report(value))),
        ("error", _clip(error.get("message"))),
    ):
        if isinstance(text, str) and text:
            extra[key] = text
    ms = value.get("durationMs")
    if isinstance(ms, (int, float)) and not isinstance(ms, bool) and ms >= 0:
        extra["ms"] = int(ms)
    if isinstance(value.get("isBackground"), bool):
        extra["background"] = value["isBackground"]
    failed = state == "error" or result.get("status") == "error"
    return RunLine(
        "tool",
        text=description if isinstance(description, str) else "",
        name="task",
        state="error" if failed else state,
        extra=extra,
    )


def _tool_lines(message: object) -> list[RunLine]:
    name = getattr(message, "name", "")
    state = getattr(message, "status", "")
    name = name if isinstance(name, str) else ""
    state = state if isinstance(state, str) else ""
    args = getattr(message, "args", None)
    result = getattr(message, "result", None)
    call = getattr(message, "call_id", "")
    call = call if isinstance(call, str) else ""
    if name == "task":
        return [_task_line(args, result, state, call)]
    if name == "shell":
        return [_shell_line(args, result, state, call)]
    own = name
    if name == "mcp" and isinstance(args, dict) and isinstance(args.get("toolName"), str):
        own = args["toolName"]
    if own.endswith(QUESTION_TOOL):
        return []
    if own.endswith(SKILL_TOOL):
        inner = args.get("args") if isinstance(args, dict) and isinstance(args.get("args"), dict) else args
        skill = inner.get("name") if isinstance(inner, dict) and isinstance(inner.get("name"), str) else ""
        return [RunLine("tool", text=skill, name="skill", state=state, extra={"call": call} if call else {})]
    if isinstance(args, dict):
        options = args.get("options")
        if isinstance(options, list) and all(isinstance(item, str) for item in options):
            prompt = args.get("prompt") if isinstance(args.get("prompt"), str) else ""
            if not prompt and isinstance(args.get("title"), str):
                prompt = args["title"]
            return [RunLine("question", text=prompt, extra={"options": list(options)})]
    failed = state == "error" or (isinstance(result, dict) and result.get("status") == "error")
    value = result.get("value") if isinstance(result, dict) and isinstance(result.get("value"), dict) else {}
    extra: dict[str, object] = {"call": call} if call else {}
    if name in {"generateImage", "generate_image", "image"} and not failed:
        path = value.get("filePath") or (args.get("filePath") if isinstance(args, dict) else "")
        description = args.get("description") if isinstance(args, dict) else ""
        if isinstance(path, str) and path:
            extra["path"] = path
        return [RunLine("image", text=description if isinstance(description, str) else "", name=name, state=state, extra=extra)]
    if name == "createPlan" and isinstance(args, dict) and isinstance(args.get("plan"), str):
        return [RunLine("plan", text=args["plan"], name=name, state=state, extra=extra)]
    if name == "updateTodos" and isinstance(args, dict) and isinstance(args.get("todos"), list):
        todos = [
            {"text": str(item.get("content") or ""), "state": str(item.get("status") or "pending")}
            for item in args["todos"]
            if isinstance(item, dict)
        ]
        return [RunLine("todos", name=name, state=state, extra={**extra, "todos": todos})]
    target = _tool_target(args)
    extra.update(_tool_counts(result))
    if name == "mcp" and isinstance(args, dict) and isinstance(args.get("providerIdentifier"), str):
        extra["server"] = args["providerIdentifier"]
    return [RunLine("tool", text=target, name=name, state="error" if failed else state, extra=extra)]


def _tool_target(args: object) -> str:
    if not isinstance(args, dict):
        return ""
    for key in _TARGETS:
        value = args.get(key)
        if isinstance(value, str) and value:
            return value
    return ""


def _tool_counts(result: object) -> dict[str, object]:
    if not isinstance(result, dict):
        return {}
    added = result.get("added")
    removed = result.get("removed")
    if isinstance(added, int) and isinstance(removed, int):
        return {"added": added, "removed": removed}
    value = result.get("value")
    if not isinstance(value, dict):
        return {}
    added = value.get("linesAdded")
    removed = value.get("linesRemoved")
    if isinstance(added, int) or isinstance(removed, int):
        return {"added": added if isinstance(added, int) else 0, "removed": removed if isinstance(removed, int) else 0}
    created = value.get("linesCreated")
    if isinstance(created, int):
        return {"added": created, "removed": 0}
    return {}


def skills_listing(skills: list[dict[str, str]]) -> str:
    """As linhas `- nome: resumo` que a run recebe das skills; sem o texto fixo da ferramenta e sem «- nenhuma»."""
    return "\n".join(f"- {item['name']}: {item.get('summary') or ''}".rstrip() for item in skills)


def _skill_description(skills: list[dict[str, str]]) -> str:
    listed = skills_listing(skills)
    return (
        "Lê o SKILL.md de uma skill ligada nesta máquina. Quando o pedido combinar com a descrição "
        "de uma skill, chame com o nome dela antes de seguir e siga o que o arquivo diz. "
        "Sem nome, devolve a lista atual das skills ligadas.\n\nSkills ligadas:\n" + (listed or "- nenhuma")
    )


SKILL_SCHEMA = {"type": "object", "properties": {"name": {"type": "string"}}}

QUESTION_DESCRIPTION = (
    "Faz à pessoa uma ou mais perguntas com alternativas no chat do editor e espera a "
    "resposta. Use quando precisar que a pessoa escolha antes de seguir. A pessoa pode "
    "escrever outra resposta ou pular."
)

QUESTION_SCHEMA = {
    "type": "object",
    "properties": {
        "title": {"type": "string"},
        "questions": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "prompt": {"type": "string"},
                    "options": {"type": "array", "items": {"type": "string"}},
                    "allow_multiple": {"type": "boolean"},
                },
                "required": ["prompt", "options"],
            },
        },
    },
    "required": ["questions"],
}


def tools_listing_text(skills: list[dict[str, str]]) -> str:
    """As definições das ferramentas do processo (`SdkPort._tools`), sem a listagem das skills: ela é a linha Skills."""
    described = _skill_description(skills)
    listing = skills_listing(skills)
    if listing:
        described = described.replace(listing, "")
    return "\n".join(
        (
            SKILL_TOOL,
            described,
            json.dumps(SKILL_SCHEMA),
            QUESTION_TOOL,
            QUESTION_DESCRIPTION,
            json.dumps(QUESTION_SCHEMA),
        )
    )


def _context_category(name: object) -> str:
    """O id ou rótulo de uma categoria do SDK na linha do cartão; vazio quando não se reconhece."""
    flat = re.sub(r"[^a-z]", "", str(name or "").lower())
    # A ordem importa: «subagent definitions», «MCP & dynamic tools» e «system tools» têm mais de uma marca.
    for mark, category in (
        ("subagent", "subagents"),
        ("mcp", "mcp"),
        ("dynamic", "mcp"),
        ("skill", "skills"),
        ("rule", "rules"),
        ("tool", "tools"),
        ("system", "system"),
        ("conversation", "conversation"),
        ("summar", "conversation"),
        ("message", "conversation"),
    ):
        if mark in flat:
            return category
    return ""


def _first_count(source: object, *keys: str) -> int | None:
    """O primeiro inteiro não negativo entre as chaves; o JSON do proto pode trazê-lo como texto."""
    if not isinstance(source, Mapping):
        return None
    for key in keys:
        value = source.get(key)
        if isinstance(value, str) and value.isascii() and value.isdigit():
            return int(value)
        if isinstance(value, int) and not isinstance(value, bool) and value >= 0:
            return value
    return None


def _context_breakdown(raw: object) -> dict[str, int]:
    """Categoria do cartão → tokens. Aceita `categories`/`parts`, `tree.nodes` (só as raízes), lista ou id → tokens."""
    nodes = False
    if isinstance(raw, Mapping):
        nodes = isinstance(raw.get("nodes"), list)
        inner = next((raw[key] for key in ("categories", "parts", "nodes") if isinstance(raw.get(key), list)), None)
        if inner is None:
            inner = [
                {"id": key, **value} if isinstance(value, Mapping) else {"id": key, "tokens": value}
                for key, value in raw.items()
            ]
        raw = inner
    if not isinstance(raw, list):
        return {}
    found: dict[str, int] = {}
    for item in raw:
        if not isinstance(item, Mapping) or (nodes and (item.get("parentId") or item.get("parent_id"))):
            continue
        names = (item.get(key) for key in ("categoryId", "category_id", "category", "id", "label"))
        category = next((hit for hit in map(_context_category, names) if hit), "")
        count = _first_count(item, "estimatedTokens", "estimated_tokens", "tokens", "usedTokens", "used_tokens")
        if category and count:
            found[category] = found.get(category, 0) + count
    return found


_CONTEXT_WRAPPERS = (
    "update",
    "conversationState",
    "conversation_state",
    "checkpoint",
    "promptContextUsage",
    "prompt_context_usage",
    "tokenDetails",
    "token_details",
)


def parse_prompt_context(payload: object) -> dict[str, object] | None:
    """`{used, max, breakdown}` do que a bridge mandar. `None` sem o par used/max e sem nenhuma categoria.

    Só desce por chaves conhecidas: o resultado de uma ferramenta com um campo parecido não vira ocupação.
    """
    used = limit = None
    breakdown: dict[str, int] = {}
    queue: list[tuple[object, int]] = [(payload, 0)]
    for source, depth in queue:
        if not isinstance(source, Mapping):
            continue
        raw = source.get("breakdown") or source.get("parts") or source.get("tree")
        used = used or _first_count(source, "usedTokens", "used_tokens")
        limit = limit or _first_count(source, "maxTokens", "max_tokens")
        used = used or _first_count(raw, "totalUsedTokens", "total_used_tokens")
        limit = limit or _first_count(raw, "maxTokens", "max_tokens")
        breakdown = breakdown or _context_breakdown(raw)
        if depth < 4:
            queue.extend((source[key], depth + 1) for key in _CONTEXT_WRAPPERS if key in source)
    if not breakdown and not (used and limit):
        return None
    return {"used": used, "max": limit, "breakdown": breakdown}


class SdkPort:
    def __init__(self) -> None:
        self._loop: asyncio.AbstractEventLoop | None = None
        self._thread: threading.Thread | None = None
        # Uma ponte por (conta, cwd). Cada chamada leva o slot dela: não há conta corrente compartilhada.
        self._lanes: dict[tuple[str, str], dict[str, object]] = {}
        self._agents: dict[str, object] = {}
        self._slots: dict[str, tuple[str, str]] = {}
        self._runs: dict[str, object] = {}
        self._inbox: dict[str, list[RunLine]] = {}
        self._readers: set[str] = set()
        self._streamed: dict[str, set[str]] = {}
        # Disparado no fim do `_read` de cada run: é o que o cancelar espera (não `run.wait()`, que drenaria o mesmo stream).
        self._done: dict[str, _Finish] = {}
        self._run_slots: dict[str, tuple[str, str]] = {}
        # A tarefa `_read` de cada run: `close()` as cancela, para nenhuma ficar pendente com o laço parado.
        self._reads: dict[str, asyncio.Task[None]] = {}
        # Base do marcador de cada ponte: nova a cada processo do app.
        self._mark_seed = secrets.token_hex(8)
        # Um por slot, criado na thread do laço: `_ensure_slot` e `_launch` não lançam duas pontes.
        self._slot_locks: dict[tuple[str, str], asyncio.Lock] = {}
        # Offset (opaco) do último evento que o `_read` leu, e o que já saiu no `pull` junto das linhas (só este é gravado).
        self._offsets: dict[str, str] = {}
        self._pulled: dict[str, str] = {}
        # Runs reanexadas: o `_read` delas reproduz com `observe(after_offset=...)` em vez de `events()`.
        self._replay: dict[str, _Replay] = {}
        self._attach_locks: dict[str, asyncio.Lock] = {}
        self._lock = threading.Lock()
        # Ocupação do contexto por run, e quando ela foi recebida ou pedida pela última vez.
        self._prompt_context: dict[str, dict[str, object]] = {}
        self._context_at: dict[str, float] = {}
        self._context_lock = threading.Lock()
        self._accounts: dict[str, str] = {}
        self.questions: Questions | None = None
        self.servers_for: Callable[[str], dict[str, dict[str, object]]] = lambda _account: {}
        self.skills_for: Callable[[], list[dict[str, str]]] = lambda: []
        self.read_skill: Callable[[str], str | None] = lambda _name: None
        # Chamado a cada linha nova no inbox: acorda quem espera o fio, sem poll.
        self.on_change: Callable[[], None] = lambda: None

    def open(self, request: RunRequest) -> Opened:
        slot = slot_for(request.account, request.cwd)
        self._ensure_slot(slot)
        agent_id, run_id = self._call(
            self._on_lane(slot, lambda reached: self._open(request, slot, reached), repeat=True),
            DEADLINES["open"],
        )
        return Opened(agent_id, run_id)

    def send(self, agent_id: str, prompt: str, mode: str = "") -> str:
        # Nunca repete: depois de a chamada chegar à ponte, repetir duplicaria o pedido.
        slot = self._slots.get(agent_id)
        return self._call(self._on_lane(slot, lambda _reached: self._send(agent_id, prompt, mode)), DEADLINES["send"])

    def summarize(self, request: RunRequest) -> str:
        """O texto-resumo da conversa do agente local (`agent.summarize()`), sem enviar mensagem.

        Nunca repete: a chamada pode ter chegado à ponte. `ConfigurationError` (nuvem) vira `not_local` e `BadRequestError`
        (antes de haver conversa salva), `empty`; o texto do SDK não sobe, pois pode trazer a conversa.
        """
        slot = self._slots.get(request.agent_id) or slot_for(request.account, request.cwd)
        self._ensure_slot(slot)
        return self._call(  # type: ignore[return-value]
            self._on_lane(slot, lambda reached: self._summarize(request, slot, reached)),
            DEADLINES["summarize"],
        )

    def _tools(self, holder: dict[str, str]) -> dict[str, object]:
        """As ferramentas do processo: a skill ligada e a pergunta que segura a run."""
        from cursor_sdk import CustomTool

        def skill(args: object, _context: object) -> str:
            name = args.get("name") if isinstance(args, dict) else ""
            if not isinstance(name, str) or not name.strip():
                listed = self.skills_for()
                return "\n".join(f"- {item['name']}: {item.get('summary') or ''}" for item in listed) or "Nenhuma skill ligada."
            text = self.read_skill(name.strip())
            return text if text else f"A skill {name} não está ligada nesta máquina."

        def ask(args: object, _context: object) -> str:
            questions = self.questions
            title, items = parse_items(args)
            if questions is None or not items or not holder.get("agent"):
                return "A pergunta não chegou ao chat."
            question = questions.ask(holder["agent"], title, items)
            self.on_change()
            question.wait()
            return question.reply()

        return {
            SKILL_TOOL: CustomTool(
                execute=skill,
                description=_skill_description(self.skills_for()),
                input_schema=SKILL_SCHEMA,
            ),
            QUESTION_TOOL: CustomTool(
                execute=ask,
                description=QUESTION_DESCRIPTION,
                input_schema=QUESTION_SCHEMA,
            ),
        }

    def _servers(self, agent_id: str) -> dict[str, dict[str, object]] | None:
        account = self._accounts.get(agent_id, "")
        found = self.servers_for(account) if account else {}
        return found or None

    def resume(self, request: RunRequest) -> str:
        slot = slot_for(request.account, request.cwd)
        self._ensure_slot(slot)
        return self._call(
            self._on_lane(slot, lambda reached: self._resume(request, slot, reached), repeat=True),
            DEADLINES["resume"],
        )

    def live(self, agent_id: str) -> bool:
        return agent_id in self._agents

    def steer(self, agent_id: str, run_id: str, text: str) -> bool | str:
        """Entrega o texto na run em curso.

        True — entrou na mesma run (`complete_delivered` ou fila sem run nova).
        str «followup» — a run não aceitou agora; o chamador deve mandar como
        continuação quando a run atual terminar.
        str (outro) — id da run nova quando o SDK enfileirou (`SteerQueued`).
        False — recusa real (sem método, conta, erro).
        """
        del agent_id
        slot = self._run_slots.get(run_id)
        try:
            return self._call(self._on_lane(slot, lambda _reached: self._steer(run_id, text)), DEADLINES["steer"])
        except RunStartError as exc:
            # Chave, limite, ocupado, rede e prazo sobem com a mensagem própria. O resto segue como recusa.
            if exc.code in _STEER_RAISES:
                raise
            return False

    def pull(self, agent_id: str, run_id: str) -> list[RunLine]:
        del agent_id
        return self._call(self._pull(run_id), DEADLINES["pull"])

    def prompt_context(self, run_id: str) -> dict[str, object] | None:
        """O último `tokenDetails` da run. Em curso e sem dado recente, pergunta à ponte; falha fica em silêncio."""
        now = time.monotonic()
        finish = self._done.get(run_id)
        with self._context_lock:
            seen = self._context_at.get(run_id)
            wanted = finish is not None and not finish.is_set() and (seen is None or now - seen >= CONTEXT_STALE)
            if wanted:
                # Marcado antes de pedir: duas leituras juntas não pedem duas vezes, e a falha espera o mesmo prazo.
                self._context_at[run_id] = now
        if wanted:
            slot = self._run_slots.get(run_id)
            client = self._client(slot) if slot is not None else None
            if client is not None:
                try:
                    self._call(self._fetch_prompt_context(client, run_id), DEADLINES["context"])
                except Exception:
                    pass
        with self._context_lock:
            found = self._prompt_context.get(run_id)
            return None if found is None else {**found, "breakdown": dict(found["breakdown"])}  # type: ignore[call-overload]

    def offset_of(self, run_id: str) -> str | None:
        """O offset do último evento cujas linhas já saíram no `pull`. Opaco: nunca comparado nem cortado."""
        return self._pulled.get(run_id)

    def reattach(self, request: RunRequest) -> None:
        """Religa a leitura de uma run que sobreviveu ao reinício do app (`request.run_id`, a partir de `request.offset`).

        Idempotente por run: com a run já registrada, não toca o SDK. Nunca repete sozinha (quem chama decide, com recuo).
        """
        slot = slot_for(request.account, request.cwd)
        self._ensure_slot(slot)
        self._call(self._on_lane(slot, lambda _reached: self._reattach(request, slot)), DEADLINES["attach"])

    def cancel(self, agent_id: str, run_id: str) -> str:
        """Pede o cancelamento e espera o término confirmado pelo SDK. Devolve o estado final da run.

        Sem confirmação no prazo, levanta `RunStartError("timeout")` e a run segue como estava.
        """
        del agent_id
        slot = self._run_slots.get(run_id)
        return self._call(self._on_lane(slot, lambda _reached: self._cancel(run_id), repeat=True), DEADLINES["cancel"])

    def close(self) -> None:
        loop = self._loop
        if loop is None:
            return
        if self._lanes or self._reads:
            # O laço para só depois de `_leave` devolver: parar dentro da corrotina deixava o future sem resultado.
            future = asyncio.run_coroutine_threadsafe(self._leave(), loop)
            try:
                future.result(timeout=10)
            except Exception:
                pass
        loop.call_soon_threadsafe(loop.stop)
        if self._thread is not None:
            self._thread.join(timeout=5)
        self._loop = None
        self._thread = None
        self._lanes = {}
        self._slots = {}

    def _ensure_slot(self, slot: tuple[str, str]) -> None:
        self._ensure_loop()
        if slot in self._lanes:
            return
        self._call(self._launch(slot[0], slot[1]), DEADLINES["launch"])

    def _ensure_loop(self) -> None:
        with self._lock:
            if self._loop is not None:
                return
            ready = threading.Event()

            def runner() -> None:
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)
                self._loop = loop
                loop.call_soon(ready.set)
                loop.run_forever()

            self._thread = threading.Thread(target=runner, name="workspace-agent-sdk", daemon=True)
            self._thread.start()
            ready.wait()

    def _call(self, coro: object, timeout: float | None = None) -> object:
        """Roda `coro` no laço do SDK com prazo. O erro tipado do SDK vira `RunStartError` com o código dele."""
        loop = self._loop
        if loop is None:
            raise RunStartError
        future = asyncio.run_coroutine_threadsafe(coro, loop)  # type: ignore[arg-type]
        try:
            return future.result(timeout)
        except AgentGone:
            raise
        except RunStartError:
            raise
        except TimeoutError:
            # Prazo da chamada ou prazo de dentro dela: nos dois, a chamada deixa de valer.
            future.cancel()
            raise RunStartError("timeout") from None
        except Exception as exc:
            raise typed(exc) from exc

    def _mark_of(self, slot: tuple[str, str]) -> str:
        return hashlib.sha256("\0".join((self._mark_seed, *slot)).encode()).hexdigest()[:24]

    def terminal_host(self, account: str, cwd: str) -> terminals.Host:
        """Quem é dono dos comandos da conversa: o pid da ponte do slot (se viva) e o marcador dela.

        O SDK não expõe o processo: `AsyncClient._owned_bridge.process` é privado, lido com `getattr`.
        """
        slot = slot_for(account, cwd)
        lane = self._lanes.get(slot)
        owned = getattr(lane.get("bridge") if lane else None, "_owned_bridge", None)
        pid = getattr(getattr(owned, "process", None), "pid", None)
        return terminals.Host(pid if isinstance(pid, int) else None, self._mark_of(slot))

    def _client(self, slot: tuple[str, str]) -> object | None:
        lane = self._lanes.get(slot)
        if lane is None:
            return None
        return lane.get("client")

    def _slot_lock(self, slot: tuple[str, str]) -> asyncio.Lock:
        """Só chamado de dentro do laço: sem corrida na criação."""
        return self._slot_locks.setdefault(slot, asyncio.Lock())

    async def _launch(self, account: str, workspace: str) -> None:
        from cursor_sdk import AsyncClient

        slot = (account, workspace)
        async with self._slot_lock(slot):
            if slot in self._lanes:
                return
            # Falha de rede ao lançar é falha antes do envio: tenta mais uma vez. O resto sobe com o código dele.
            _mark_bridge_env()
            _BRIDGE_MARK.set(self._mark_of(slot))
            for attempt in (0, 1):
                try:
                    bridge = await AsyncClient.launch_bridge(workspace=workspace)
                    client = await bridge.__aenter__()
                    break
                except Exception as exc:
                    if attempt == 0 and classify(exc) == "network":
                        continue
                    raise typed(exc) from exc
            if slot in self._lanes:
                # Corrida que o lock não pegou (lane posta por outro caminho): a perdedora é fechada.
                await self._close_bridge(bridge)
                return
            self._lanes[slot] = {"bridge": bridge, "client": client}

    async def _close_bridge(self, bridge: object) -> None:
        try:
            await asyncio.wait_for(bridge.__aexit__(None, None, None), CLOSE_WAIT)  # type: ignore[attr-defined]
        except Exception:
            pass

    async def _drop_lane(self, slot: tuple[str, str], failed: dict[str, object] | None) -> None:
        """A ponte `failed` do slot morreu: fecha, esquece e deixa `live()` falso, para a próxima ação retomar o agente.

        Só descarta a ponte que falhou: se outra chamada já pôs uma nova no slot, a nova fica.
        `_runs` fica: o `_read` de cada run termina sozinho com o erro e o `_pull` entrega a linha final.
        """
        if failed is None or self._lanes.get(slot) is not failed:
            return
        lane = self._lanes.pop(slot)
        for agent_id, owner in list(self._slots.items()):
            if owner == slot:
                self._agents.pop(agent_id, None)
                self._slots.pop(agent_id, None)
        if lane.get("bridge") is not None:
            await self._close_bridge(lane["bridge"])

    async def _on_lane(self, slot: tuple[str, str] | None, make: Callable[[dict[str, bool]], object], repeat: bool = False) -> object:
        """Roda a operação. `NetworkError` descarta a ponte do slot.

        Com `repeat`, relança a ponte e repete uma única vez, mas só quando a falha foi antes de a chamada chegar
        (`ConnectError` e a operação ainda sem resposta da ponte: `reached`). `cancel` não marca `reached`, pois é
        seguro repetir. `send` e `steer` nunca passam `repeat`.
        """
        for attempt in (0, 1):
            reached = {"value": False}
            # A ponte desta tentativa: só ela é descartada se a chamada cair.
            lane = self._lanes.get(slot) if slot is not None else None
            try:
                return await make(reached)  # type: ignore[misc]
            except Exception as exc:
                if slot is None or not _is_network(exc):
                    raise
                await self._drop_lane(slot, lane)
                if not repeat or attempt == 1 or reached["value"] or not _before_reaching(exc):
                    raise
            await self._launch(slot[0], slot[1])
        raise RunStartError  # pragma: no cover

    def _delta_pair(self) -> tuple[Callable[[object], None], Callable[[str], None]]:
        """on_delta pode disparar antes do send devolver o run_id; guarda os pedaços até ligar."""
        pending: list[RunLine] = []
        flags: set[str] = set()
        bound: dict[str, str] = {"id": ""}

        def on_delta(update: object) -> None:
            kind = getattr(update, "type", None)
            if kind == "text-delta":
                flags.add("assistant")
            elif kind in {"thinking-delta", "thinking-completed"}:
                flags.add("thinking")
            lines = lines_from_delta(update)
            if not lines:
                return
            run_id = bound["id"]
            if not run_id:
                pending.extend(lines)
                return
            self._streamed.setdefault(run_id, set()).update(flags)
            self._inbox.setdefault(run_id, []).extend(lines)
            self.on_change()

        def bind(run_id: str) -> None:
            bound["id"] = run_id
            if flags:
                self._streamed.setdefault(run_id, set()).update(flags)
            if pending:
                self._inbox.setdefault(run_id, []).extend(pending)
                pending.clear()
                self.on_change()

        return on_delta, bind

    async def _open(
        self, request: RunRequest, slot: tuple[str, str], reached: dict[str, bool] | None = None
    ) -> tuple[str, str]:
        from cursor_sdk import AgentOptions, LocalAgentOptions, SendOptions

        client = self._client(slot)
        if client is None:
            raise RunStartError
        holder: dict[str, str] = {"agent": ""}
        servers = self.servers_for(request.account) if request.account else {}
        options = AgentOptions(
            model=request.model,  # type: ignore[arg-type]
            api_key=request.api_key,
            local=_local_options(LocalAgentOptions, request, self._tools(holder)),
            mcp_servers=servers or None,
            mode="plan" if request.mode == "plan" else None,
        )
        agent = await client.agents.create(options)  # type: ignore[attr-defined]
        if reached is not None:
            # O agente já existe na ponte: daqui em diante, repetir o open o duplicaria.
            reached["value"] = True
        agent_id = agent.agent_id
        holder["agent"] = agent_id
        self._accounts[agent_id] = request.account
        self._slots[agent_id] = slot
        on_delta, bind = self._delta_pair()
        send = SendOptions(
            mcp_servers=servers or None,
            mode="plan" if request.mode == "plan" else None,
            on_delta=on_delta,
        )
        try:
            run = await agent.send(request.prompt, send)  # type: ignore[attr-defined]
        except BaseException:
            # O agente não chegou a quem chamou: não deixa conta nem slot dele para trás.
            self._accounts.pop(agent_id, None)
            self._slots.pop(agent_id, None)
            raise
        bind(run.id)
        self._agents[agent_id] = agent
        self._runs[run.id] = run
        self._arm(run.id, slot)
        return agent_id, run.id

    async def _send(self, agent_id: str, prompt: str, mode: str = "") -> str:
        from cursor_sdk import SendOptions

        agent = self._agents.get(agent_id)
        if agent is None:
            raise RunStartError
        on_delta, bind = self._delta_pair()
        options = SendOptions(
            mcp_servers=self._servers(agent_id),
            mode=mode or None,
            on_delta=on_delta,
        )  # type: ignore[arg-type]
        run = await agent.send(prompt, options)  # type: ignore[attr-defined]
        bind(run.id)
        self._runs[run.id] = run
        self._arm(run.id, self._slots.get(agent_id))
        return run.id

    async def _wake(
        self, request: RunRequest, slot: tuple[str, str], reached: dict[str, bool] | None = None
    ) -> tuple[object, dict[str, dict[str, object]]]:
        """Reabre o agente salvo (`AsyncAgent.resume`), sem enviar. Devolve o agente e os servidores MCP da conta."""
        from cursor_sdk import AgentOptions, AsyncAgent, LocalAgentOptions

        client = self._client(slot)
        if client is None:
            raise RunStartError
        holder = {"agent": request.agent_id}
        servers = self.servers_for(request.account) if request.account else {}
        # Local send exige model explícito; sem ele o resume sobe e o send falha.
        options = AgentOptions(
            model=request.model,
            api_key=request.api_key or None,
            local=_local_options(LocalAgentOptions, request, self._tools(holder)),
            mcp_servers=servers or None,
            mode="plan" if request.mode == "plan" else None,
        )
        try:
            agent = await AsyncAgent.resume(request.agent_id, options, client=client)
        except Exception as exc:
            if type(exc).__name__ in {"AgentNotFoundError", "NotFoundError"}:
                raise AgentGone() from exc
            raise
        if reached is not None:
            reached["value"] = True
        self._accounts[agent.agent_id] = request.account
        self._slots[agent.agent_id] = slot
        return agent, servers

    async def _resume(
        self, request: RunRequest, slot: tuple[str, str], reached: dict[str, bool] | None = None
    ) -> str:
        from cursor_sdk import SendOptions

        agent, servers = await self._wake(request, slot, reached)
        on_delta, bind = self._delta_pair()
        run = await agent.send(  # type: ignore[attr-defined]
            request.prompt,
            SendOptions(
                mcp_servers=servers or None,
                mode="plan" if request.mode == "plan" else None,
                on_delta=on_delta,
            ),  # type: ignore[arg-type]
        )
        bind(run.id)
        self._agents[agent.agent_id] = agent  # type: ignore[attr-defined]
        self._runs[run.id] = run
        self._arm(run.id, slot)
        return run.id

    async def _get_run(self, client: object, run_id: str, options: dict[str, str]) -> object:
        """O snapshot da run. Run ou agente que o SDK não conhece vira `AgentGone`: não há o que reanexar."""
        try:
            return await client.get_run(run_id, options)  # type: ignore[attr-defined]
        except Exception as exc:
            if _names(exc) & {"AgentNotFoundError", "NotFoundError"}:
                raise AgentGone() from exc
            raise

    async def _reattach(self, request: RunRequest, slot: tuple[str, str]) -> None:
        run_id = request.run_id
        if not run_id:
            raise AgentGone()
        # Uma chamada por run de cada vez: as outras esperam aqui e, ao entrar, acham a run já registrada.
        async with self._attach_locks.setdefault(run_id, asyncio.Lock()):
            await self._reattach_locked(request, slot)

    async def _reattach_locked(self, request: RunRequest, slot: tuple[str, str]) -> None:
        run_id = request.run_id
        if run_id in self._readers or run_id in self._runs:
            # Já religada (outra chamada chegou antes): um só consumidor por run, sem tocar o SDK de novo.
            return
        client = self._client(slot)
        if client is None:
            raise RunStartError
        options = {"runtime": RUNTIME, "cwd": request.cwd}
        run = await self._get_run(client, run_id, options)
        if getattr(run, "status", "") == "running" and request.agent_id not in self._agents:
            # Run «em curso» sem dono: o SDK só a fecha como órfã ao reabrir o agente (`resume`), não em `get_run`.
            # Com o dono vivo (`busy`) a run segue de verdade e o `observe` a acompanha.
            try:
                agent, _servers = await self._wake(request, slot)
            except Exception as exc:
                if classify(exc) != "busy":
                    raise
            else:
                self._agents[request.agent_id] = agent
                run = await self._get_run(client, run_id, options)
        on_delta, bind = self._delta_pair()
        bind(run_id)
        self._runs[run_id] = run
        self._replay[run_id] = _Replay(client, request.offset, options, on_delta, getattr(run, "status", "") != "running")
        self._arm(run_id, slot)

    async def _summarize(
        self, request: RunRequest, slot: tuple[str, str], reached: dict[str, bool] | None = None
    ) -> str:
        agent = self._agents.get(request.agent_id)
        if agent is None:
            agent, _servers = await self._wake(request, slot, reached)
            # O agente reaberto fica vivo: o próximo envio usa `send`, sem outro `resume`.
            self._agents[request.agent_id] = agent
        summarize = getattr(agent, "summarize", None)
        if not callable(summarize):
            # Ponte antiga, sem o método.
            raise RunStartError("not_local")
        try:
            run = await summarize()
        except Exception as exc:
            names = _names(exc)
            if "ConfigurationError" in names:
                raise RunStartError("not_local") from exc
            if "BadRequestError" in names:
                raise RunStartError("empty") from exc
            raise
        # A run do resumo não é do quadro: não entra em `_runs` nem em `_arm`; este é o único consumidor do stream.
        failed = False
        async for message in run.messages():  # type: ignore[attr-defined]
            if getattr(message, "type", None) == "summary" and getattr(message, "status", "") == "error":
                failed = True
        # `SDKSummaryMessage` não traz o texto: ele só existe em `RunResult.result`.
        result = await run.wait()  # type: ignore[attr-defined]
        text = _text_of(getattr(result, "result", None)).strip()
        if failed or getattr(result, "status", "") == "error" or not text:
            raise RunStartError("no_summary")
        return text

    async def _steer(self, run_id: str, text: str) -> bool | str:
        run = self._runs.get(run_id)
        if run is None:
            return False
        # supports("steer") no cursor-sdk 1.5.x nunca inclui steer (só stream/wait/
        # cancel/conversation); o método existe e deve ser chamado mesmo assim.
        steer = getattr(run, "steer", None)
        if not callable(steer):
            return False
        try:
            outcome = await steer(text)
        except Exception as exc:
            # Chave, limite, ocupado, rede e prazo sobem com o código: a mensagem não entrou e a tela diz isso.
            if classify(exc) in _STEER_RAISES:
                raise
            return False
        if outcome == "complete_delivered":
            return True
        if outcome == "revert_to_followup":
            return "followup"
        if type(outcome).__name__ == "SteerQueued":
            queued = getattr(outcome, "run", None)
            queued_id = getattr(queued, "id", None)
            if queued is not None and isinstance(queued_id, str):
                self._runs[queued_id] = queued
                self._arm(queued_id, self._run_slots.get(run_id))
                return queued_id
            return True
        return False

    def _arm(self, run_id: str, slot: tuple[str, str] | None = None) -> None:
        if slot is not None:
            self._run_slots.setdefault(run_id, slot)
        if run_id in self._readers:
            return
        self._readers.add(run_id)
        self._done.setdefault(run_id, _Finish())
        task = asyncio.get_running_loop().create_task(self._read(run_id))
        self._reads[run_id] = task
        task.add_done_callback(lambda done: self._reads.pop(run_id, None) if self._reads.get(run_id) is done else None)

    async def _result(self, run: object) -> object | None:
        """O `RunResult` de `run.wait()`; `None` para bridge antiga, fake sem `wait` ou espera que falhou."""
        waiter = getattr(run, "wait", None)
        if not callable(waiter):
            return None
        try:
            return await asyncio.wait_for(waiter(), RESULT_WAIT)
        except Exception:
            return None

    def _on_message(self, run_id: str, message: object, bucket: list[RunLine]) -> None:
        """Uma mensagem do stream vira linhas no inbox. Igual no stream ao vivo e no replay."""
        kind = getattr(message, "type", None)
        streamed = self._streamed.get(run_id, set())
        # on_delta já mostrou o texto; messages() repetiria e gerava 1212 / dois "Pensou".
        if kind == "assistant" and "assistant" in streamed:
            return
        if kind == "thinking" and "thinking" in streamed:
            duration = getattr(message, "thinking_duration_ms", None)
            if isinstance(duration, int):
                bucket.append(RunLine("thinking", text="", extra={"ms": duration}))
                self.on_change()
            return
        fresh = lines_from_message(message)
        if fresh:
            bucket.extend(fresh)
            self.on_change()

    async def _fetch_prompt_context(self, client: object, run_id: str) -> None:
        """Tenta os RPCs candidatos. Chamada direta, fora do `_on_lane`: um erro aqui não derruba a ponte da run."""
        unary = getattr(client, "_agent_unary", None)
        if not callable(unary):
            return
        for method in CONTEXT_METHODS:
            try:
                response = await unary(method, {"runId": run_id})
            except Exception:
                continue
            if self._note_context(run_id, response):
                return

    def _note_context(self, run_id: str, payload: object) -> bool:
        fresh = parse_prompt_context(payload)
        if fresh is None:
            return False
        with self._context_lock:
            old = self._prompt_context.pop(run_id, None)
            merged = {key: value or (old or {}).get(key) for key, value in fresh.items()}
            self._prompt_context[run_id] = merged
            self._context_at[run_id] = time.monotonic()
            while len(self._prompt_context) > CONTEXT_KEPT:
                gone = next(iter(self._prompt_context))
                self._prompt_context.pop(gone)
                self._context_at.pop(gone, None)
        if merged != old:
            self.on_change()
        return True

    def _note_update(self, run_id: str, event: object) -> None:
        """O `tokenDetails` que vier num `interaction_update` cru (`UnknownInteractionUpdate` ou mapa)."""
        update = getattr(event, "interaction_update", None)
        payload = update if isinstance(update, Mapping) else getattr(update, "update", None)
        if isinstance(payload, Mapping):
            self._note_context(run_id, payload)

    def _remember(self, run_id: str, event: object) -> None:
        """Guarda o offset do evento já tratado (as linhas dele já estão no inbox). Opaco: só se for texto não vazio."""
        offset = getattr(event, "offset", None)
        if isinstance(offset, str) and offset:
            self._offsets[run_id] = offset

    async def _stream(self, run_id: str, run: object, bucket: list[RunLine]) -> None:
        """O stream ao vivo da run: `events()` (o `on_delta` dispara dentro dele), com o offset de cada evento.

        Sem `events` (bridge antiga, fake simples) cai em `messages()` e não guarda offset: a run não será reanexada.
        """
        events = getattr(run, "events", None)
        if not callable(events):
            async for message in run.messages():  # type: ignore[attr-defined]
                self._on_message(run_id, message, bucket)
            return
        async for event in events():
            message = getattr(event, "sdk_message", None)
            if message is not None:
                self._on_message(run_id, message, bucket)
            self._note_update(run_id, event)
            # Depois das linhas: o offset nunca passa do que já está no inbox.
            self._remember(run_id, event)

    async def _read_replay(
        self, run_id: str, run: object, replay: _Replay, bucket: list[RunLine]
    ) -> tuple[str, RunLine | None]:
        """Reproduz o que veio depois do offset (`observe`, um stream só, por este `_read`) e acha o estado real."""
        observe = getattr(run, "observe", None)
        if callable(observe):
            stream = observe(after_offset=replay.offset)
            if inspect.isawaitable(stream):
                stream = await stream

            async def drain() -> None:
                async for event in stream:  # type: ignore[union-attr]
                    # O `observe` não passa pelo `_handle_event` do SDK: o `on_delta` é chamado aqui.
                    update = getattr(event, "interaction_update", None)
                    if update is not None:
                        replay.on_delta(update)
                        self._note_update(run_id, event)
                    message = getattr(event, "sdk_message", None)
                    if message is not None:
                        self._on_message(run_id, message, bucket)
                    self._remember(run_id, event)

            try:
                if replay.terminal:
                    try:
                        await asyncio.wait_for(drain(), REPLAY_WAIT)
                    except TimeoutError:
                        # Um stream que não fecha numa run terminal não a prende: o snapshot diz como acabou.
                        pass
                else:
                    await drain()
            finally:
                closer = getattr(stream, "aclose", None)
                if callable(closer):
                    try:
                        await closer()
                    except Exception:
                        pass
        return await self._replay_final(run_id, replay)

    async def _replay_final(self, run_id: str, replay: _Replay) -> tuple[str, RunLine | None]:
        """O estado depois do stream, pelo `get_run`. Run ainda `running` com o stream fechado vira erro, não `finished`."""
        snapshot = await replay.client.get_run(run_id, replay.options)  # type: ignore[attr-defined]
        state = getattr(snapshot, "status", "")
        state = state if isinstance(state, str) else ""
        info: object = snapshot
        if state in {"error", "cancelled"} and not isinstance(getattr(snapshot, "error_code", None), str):
            # O `AsyncRun` do `get_run` guarda só o status: o código e o motivo vêm de `wait()`.
            info = await self._result(snapshot) or snapshot
        if state == "finished":
            return "finished", None
        if state == "error":
            return "error", _error_line(info)
        if state == "cancelled":
            if getattr(info, "error_code", None) == ORPHAN_CODE:
                return "cancelled", RunLine("status", state="cancelled", extra={"code": ORPHAN_CODE})
            return "cancelled", None
        if state == "expired":
            return "cancelled", None
        return "error", RunLine("status", text=REATTACH_FAILED, state="error", extra={"code": "reattach"})

    async def _read(self, run_id: str) -> None:
        run = self._runs.get(run_id)
        bucket = self._inbox.setdefault(run_id, [])
        finish = self._done.setdefault(run_id, _Finish())
        slot = self._run_slots.get(run_id)
        # A ponte desta run: se a conexão cair no stream, só ela é descartada.
        lane = self._lanes.get(slot) if slot is not None else None
        if run is None:
            bucket.append(RunLine("status", state="error"))
            finish.state = "error"
            finish.set()
            return
        error: RunLine | None = None
        network = False
        replay = self._replay.get(run_id)
        try:
            if replay is not None:
                # Run reanexada: o estado vem do snapshot, nunca de um `finished` presumido.
                state, error = await self._read_replay(run_id, run, replay, bucket)
            else:
                await self._stream(run_id, run, bucket)
                # Só o `_read` consome o stream. `wait()` depois dele devolve o estado final e o motivo do erro.
                state = getattr(run, "status", "")
                result = None
                if not isinstance(state, str) or state in {"", "running", "error"}:
                    # Estado ainda não conhecido (ou erro, que precisa do motivo): pergunta ao SDK. Estado terminal sem
                    # erro já basta: o cancelar não espera o `wait()` à toa.
                    result = await self._result(run)
                    state = getattr(result, "status", None)
                    if not isinstance(state, str) or state in {"", "running"}:
                        state = getattr(run, "status", "")
                if not isinstance(state, str) or state in {"", "running"}:
                    state = "finished"
                if state == "error":
                    error = _error_line(result)
        except Exception as exc:
            # A mensagem é a fixa do tipo: o texto do SDK pode trazer o prompt.
            state = "error"
            cause = typed(exc)
            # Só a conexão perdida (`ConnectError`) derruba a ponte; um erro de leitura não mata as runs irmãs.
            network = cause.code == "network" and _before_reaching(exc)
            error = RunLine(
                "status",
                text=RUN_FAILED if cause.code == "other" else explain(cause),
                state="error",
                extra={"code": _text_of(getattr(exc, "code", None)), "request_id": _text_of(getattr(exc, "request_id", None))},
            )
        bucket.append(error if error is not None else RunLine("status", state=state))
        self._streamed.pop(run_id, None)
        finish.state = state
        finish.set()
        self.on_change()
        if network and slot is not None:
            # A ponte caiu com a run: a próxima ação do agente retoma em ponte nova.
            await self._drop_lane(slot, lane)

    async def _pull(self, run_id: str) -> list[RunLine]:
        if run_id not in self._runs:
            raise RunStartError
        self._arm(run_id)
        await asyncio.sleep(0)
        bucket = self._inbox.setdefault(run_id, [])
        # Sem `await` daqui até a cópia: o offset é lido antes das linhas, e as linhas de um evento entram no inbox antes de o
        # offset dele andar. Logo, offset entregue ≤ linhas entregues (cair aqui só repete linhas depois, nunca perde).
        offset = self._offsets.get(run_id)
        lines = bucket[:]
        # on_delta pode vir de outra thread: tira só o que foi copiado.
        del bucket[: len(lines)]
        if offset is not None:
            self._pulled[run_id] = offset
        finish = self._done.get(run_id)
        if finish is not None and finish.is_set():
            # A linha final já saiu: a run acabou e nada mais a consulta. O estado dela não fica no porto.
            self._forget(run_id)
        return lines

    def _forget(self, run_id: str) -> None:
        self._inbox.pop(run_id, None)
        self._runs.pop(run_id, None)
        self._readers.discard(run_id)
        self._streamed.pop(run_id, None)
        self._done.pop(run_id, None)
        self._reads.pop(run_id, None)
        self._run_slots.pop(run_id, None)
        self._offsets.pop(run_id, None)
        self._pulled.pop(run_id, None)
        self._replay.pop(run_id, None)
        self._attach_locks.pop(run_id, None)

    async def _cancel(self, run_id: str) -> str:
        run = self._runs.get(run_id)
        if run is None:
            raise RunStartError
        finish = self._done.get(run_id)
        if finish is None:
            self._arm(run_id)
            finish = self._done[run_id]
        if not finish.is_set() and run.supports("cancel") and run.status == "running":  # type: ignore[attr-defined]
            try:
                await run.cancel()  # type: ignore[attr-defined]
            except Exception as exc:
                # A run acabou entre a conferência e o `CancelRun`: não há mais o que cancelar, e o fim da leitura confirma.
                if "UnsupportedRunOperationError" not in _names(exc):
                    raise
        # Confirmado é o fim da leitura da run (`_read`). `run.wait()` não serve: drenaria o mesmo stream do `_read`.
        # TBD: confirmar com o SDK real que `messages()` fecha depois do `CancelRun`; se não fechar, cai no 504.
        try:
            await asyncio.wait_for(finish.wait(), CONFIRM_WAIT)
        except TimeoutError:
            raise RunStartError("timeout") from None
        return finish.state or "cancelled"

    async def _leave(self) -> None:
        """Cancela as leituras pendentes e fecha a ponte de cada (conta, cwd). Uma ponte que falha não segura as outras."""
        reads = list(self._reads.values())
        for task in reads:
            task.cancel()
        if reads:
            await asyncio.gather(*reads, return_exceptions=True)
        self._reads.clear()
        for lane in list(self._lanes.values()):
            bridge = lane.get("bridge")
            if bridge is None:
                continue
            try:
                await bridge.__aexit__(None, None, None)  # type: ignore[attr-defined]
            except Exception:
                continue
        self._lanes.clear()
