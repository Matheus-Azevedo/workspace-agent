"""Adaptador do claude-agent-sdk. O import só acontece ao abrir ou retomar uma run Claude."""

from __future__ import annotations

import asyncio
import itertools
import os
import re
import threading
import uuid
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from workspace_agent import rules
from workspace_agent.domain import CLAUDE_AGENT_PREFIX, AgentGone, RunLine
from workspace_agent.questions import SKIPPED, Questions, parse_items
from workspace_agent.runs import Opened, RunRequest
from workspace_agent.sdk_run import RunStartError, _skill_description

AGENT_PREFIX = CLAUDE_AGENT_PREFIX
QUESTION_TOOL = "AskUserQuestion"
PLAN_TOOL = "ExitPlanMode"
# O nome do servidor interno; um servidor da pessoa com esse nome não entra (D14).
WORKSPACE_SERVER = "workspace"
_TARGETS = ("file_path", "path", "pattern", "command", "url", "query", "description")
# SPIKE-1.5: quanto tempo o Parar espera a resposta fechar depois do `interrupt()`.
DRAIN_SECONDS = 5.0
# Quanto o `rewind` espera (conectar o cliente parado e `rewind_files`). A extensão espera mais (`restoreCheckpoint`).
REWIND_WAIT = 30.0

MISSING_BINARY = "O Claude Agent não foi encontrado nesta máquina."
NOT_INSTALLED = "O pacote claude-agent-sdk não está instalado nesta máquina."
PROCESS_FAILED = "O Claude Agent parou com erro."
START_FAILED = "O Claude Agent não abriu a sessão."
MODE_FAILED = "O Claude Agent não aplicou o modo ou o modelo da conversa."
SPEND_FAILED = "O gasto da run Claude não foi registrado."
DUPLICATE_SERVER = "Dois servidores têm o mesmo nome para o Claude Agent: só o primeiro entrou na run."
RESERVED_SERVER = "Um servidor chamado workspace não entrou na run Claude: o nome é reservado."
DRAIN_FAILED = "O Claude Agent não esvaziou a resposta depois de Parar: a sessão foi solta e volta pelo resume."
PLAN_DENIED = "O plano foi mostrado; espere Construir."
REWIND_FAILED = "O Claude Agent não restaurou os arquivos."
REWIND_TIMEOUT = "O Claude Agent não restaurou os arquivos a tempo."


# ---------------------------------------------------------------------------
# Mensagem do SDK para linha do fio. Puro: sem import do SDK, campos lidos com `getattr`.
# ---------------------------------------------------------------------------


@dataclass
class StreamState:
    """O que o mapeamento lembra entre uma mensagem e outra."""

    # Blocos de texto e pensamento que vieram em pedaços e ainda não chegaram completos.
    pending: dict[str, int] = field(default_factory=dict)
    # Linha de cada ferramenta pelo id da chamada, para o resultado mudar o estado dela.
    tools: dict[str, RunLine] = field(default_factory=dict)
    # Nome que o SDK dá ao servidor (`meu_servidor`) para o nome da aba (`meu.servidor`).
    servers: dict[str, str] = field(default_factory=dict)
    # O turno ainda espera o eco do prompt (`UserMessage.uuid`, só com `replay-user-messages`): o primeiro basta.
    await_uuid: bool = True


def lines_from_stream_event(event: object, state: StreamState) -> list[RunLine]:
    """`StreamEvent`: o texto e o pensamento entram na hora, como pedaços do fio."""
    raw = getattr(event, "event", None)
    if not isinstance(raw, dict):
        return []
    kind = raw.get("type")
    if kind == "message_start":
        state.pending.clear()
        return []
    if kind == "content_block_start":
        block = raw.get("content_block")
        block_type = block.get("type") if isinstance(block, dict) else None
        if block_type in {"text", "thinking"}:
            _bump(state, "assistant" if block_type == "text" else "thinking")
        return []
    if kind != "content_block_delta":
        return []
    delta = raw.get("delta")
    if not isinstance(delta, dict):
        return []
    if delta.get("type") == "text_delta":
        text = delta.get("text")
        if isinstance(text, str) and text:
            _bump(state, "assistant", opened=True)
            return [RunLine("assistant", text=text, delta=True)]
    if delta.get("type") == "thinking_delta":
        text = delta.get("thinking")
        if isinstance(text, str) and text:
            _bump(state, "thinking", opened=True)
            return [RunLine("thinking", text=text, delta=True)]
    return []


def _bump(state: StreamState, kind: str, opened: bool = False) -> None:
    """`opened`: o pedaço prova que o bloco existe, mesmo sem o evento de início."""
    if opened:
        state.pending[kind] = max(state.pending.get(kind, 0), 1)
    else:
        state.pending[kind] = state.pending.get(kind, 0) + 1


def _streamed(state: StreamState, kind: str) -> bool:
    """Gasta um bloco que já entrou em pedaços; verdadeiro quando o completo deve ser pulado."""
    left = state.pending.get(kind, 0)
    if left <= 0:
        return False
    state.pending[kind] = left - 1
    return True


def _rule_description(rules: list[dict[str, str]]) -> str:
    listed = "\n".join(f"- {item['name']}: {item.get('hint') or ''}".rstrip() for item in rules)
    return (
        "Lê uma regra do Cursor deste espaço. Chame com o nome dela quando o trabalho combinar com o "
        "que a lista diz, e siga o que ela diz.\n\nRegras:\n" + listed
    )


def lines_from_claude(message: object, state: StreamState) -> list[RunLine]:
    """`AssistantMessage`, `UserMessage` (resultado de ferramenta) e `ResultMessage`; o resto não entra no fio."""
    name = type(message).__name__
    if name == "StreamEvent":
        return lines_from_stream_event(message, state)
    if name == "AssistantMessage":
        lines: list[RunLine] = []
        for block in getattr(message, "content", None) or ():
            block_name = type(block).__name__
            if block_name == "TextBlock":
                text = getattr(block, "text", "")
                if isinstance(text, str) and text and not _streamed(state, "assistant"):
                    lines.append(RunLine("assistant", text=text))
            elif block_name == "ThinkingBlock":
                text = getattr(block, "thinking", "")
                if isinstance(text, str) and text and not _streamed(state, "thinking"):
                    lines.append(RunLine("thinking", text=text))
            elif block_name == "ToolUseBlock":
                lines.extend(_tool_use_lines(block, state))
        return lines
    if name == "UserMessage":
        content = getattr(message, "content", None)
        marker = _prompt_marker(message, content, state)
        if marker:
            return marker
        if not isinstance(content, list):
            return []
        return [line for block in content if type(block).__name__ == "ToolResultBlock" for line in _tool_result_lines(block, state)]
    if name == "ResultMessage":
        return [RunLine("status", state="error" if getattr(message, "is_error", False) else "finished")]
    return []


def _prompt_marker(message: object, content: object, state: StreamState) -> list[RunLine]:
    """O eco do prompt do turno vira uma linha `checkpoint` com o `uuid` que o `rewind_files` aceita.

    Resultado de ferramenta e mensagem de subagente (`parent_tool_use_id`) não contam. A linha não vai ao fio:
    `Runs` a consome e grava o `uuid` na linha `user` do turno.
    """
    uuid_ = getattr(message, "uuid", None)
    if not state.await_uuid or not isinstance(uuid_, str) or not uuid_:
        return []
    if getattr(message, "parent_tool_use_id", None):
        return []
    if isinstance(content, list) and any(type(block).__name__ == "ToolResultBlock" for block in content):
        return []
    state.await_uuid = False
    return [RunLine("checkpoint", extra={"uuid": uuid_})]


def _tool_use_lines(block: object, state: StreamState) -> list[RunLine]:
    name = getattr(block, "name", "")
    name = name if isinstance(name, str) else ""
    args = getattr(block, "input", None)
    args = args if isinstance(args, dict) else {}
    call = getattr(block, "id", "")
    extra: dict[str, object] = {"call": call} if isinstance(call, str) and call else {}
    if name == QUESTION_TOOL:
        # A pergunta já entrou no chat por `can_use_tool`.
        return []
    if name == "TodoWrite":
        todos = [
            {"text": str(item.get("content") or ""), "state": str(item.get("status") or "pending")}
            for item in args.get("todos") or ()
            if isinstance(item, dict)
        ]
        line = RunLine("todos", name=name, state="running", extra={**extra, "todos": todos})
    elif name == PLAN_TOOL:
        plan = args.get("plan")
        line = RunLine("plan", text=plan if isinstance(plan, str) else "", name=name, state="running", extra=extra)
    elif name.startswith("mcp__"):
        line = _mcp_line(name, args, extra, state)
    else:
        line = RunLine("tool", text=_target_of(args), name=name, state="running", extra=extra)
    if extra:
        state.tools[str(call)] = line
    return [line]


def server_key(name: str) -> str:
    """Como o SDK escreve o nome do servidor no nome da ferramenta: o que não é letra, número, `_` ou `-` vira `_`."""
    return re.sub(r"[^A-Za-z0-9_-]", "_", name)


def _mcp_line(name: str, args: dict[str, object], extra: dict[str, object], state: StreamState) -> RunLine:
    """`mcp__<servidor>__<ferramenta>`: a linha mostra a ferramenta e o servidor como está na aba."""
    rest = name[len("mcp__") :]
    server, tool = "", ""
    for key in sorted(state.servers, key=len, reverse=True):
        if rest.startswith(f"{key}__"):
            server, tool = state.servers[key], rest[len(key) + 2 :]
            break
    if not server:
        key, _, tool = rest.partition("__")
        server = state.servers.get(key, key)
    if server == WORKSPACE_SERVER and tool in {"read_skill", "read_rule"}:
        target = args.get("name")
        return RunLine(
            "tool",
            text=target if isinstance(target, str) else "",
            name="skill" if tool == "read_skill" else "regra",
            state="running",
            extra=extra,
        )
    return RunLine("tool", text=_target_of(args), name=tool or name, state="running", extra={**extra, "server": server})


def _tool_result_lines(block: object, state: StreamState) -> list[RunLine]:
    call = getattr(block, "tool_use_id", "")
    known = state.tools.get(call) if isinstance(call, str) else None
    if known is None:
        return []
    # O cartão do plano nasce da chamada; a negação do `ExitPlanMode` (D19) não o torna um erro.
    failed = getattr(block, "is_error", False) and known.kind != "plan"
    done = RunLine(known.kind, text=known.text, name=known.name, state="error" if failed else "completed", extra=known.extra)
    state.tools[str(call)] = done
    return [done]


def _target_of(args: dict[str, object]) -> str:
    for key in _TARGETS:
        value = args.get(key)
        if isinstance(value, str) and value:
            return value
    return ""


# ---------------------------------------------------------------------------
# A porta
# ---------------------------------------------------------------------------


def _model_id(model: object) -> str | None:
    """O id do modelo Claude escolhido; Padrão (`auto` ou vazio) deixa o Claude Code decidir."""
    if isinstance(model, dict):
        model = model.get("id")
    elif not isinstance(model, str):
        model = getattr(model, "id", None)
    if isinstance(model, str) and model.strip() and model.strip() != "auto":
        return model.strip()
    return None


def _session_missing(exc: BaseException) -> bool:
    """SPIKE-1.5: como o Claude Code diz que a sessão do `resume` não existe. Só compara; nunca registra o texto."""
    text = f"{exc} {getattr(exc, 'stderr', '') or ''}".lower()
    return "no conversation found" in text


def permission_mode(mode: str) -> str:
    """O modo do SDK para o da conversa: `plan` no Plan; `acceptEdits` nos outros (paridade com `Runs._sdk_mode`)."""
    return "plan" if mode == "plan" else "acceptEdits"


def claude_server_config(config: dict[str, object]) -> dict[str, object]:
    """O servidor de comando do SDK não tem `cwd`: com `cwd`, o comando vira `env -C <cwd> <comando> <args>`, sem shell."""
    cwd = config.get("cwd")
    command = config.get("command")
    if not (isinstance(command, str) and command and isinstance(cwd, str) and cwd):
        return {key: value for key, value in config.items() if key != "cwd"}
    args = [str(arg) for arg in config.get("args") or () if isinstance(arg, (str, int, float))]
    rest = {key: value for key, value in config.items() if key not in {"cwd", "command", "args"}}
    return {**rest, "command": "env", "args": ["-C", cwd, command, *args]}


@dataclass(frozen=True)
class Spend:
    """Custo e uso de uma resposta, o que `on_spend` recebe. Fora do fio e do celular (D24)."""

    cost_usd: float = 0.0
    input_tokens: int = 0
    output_tokens: int = 0
    cache_read: int = 0
    cache_write: int = 0


def _count(raw: object) -> int:
    return raw if isinstance(raw, int) and not isinstance(raw, bool) and raw > 0 else 0


def spend_of(message: object) -> Spend | None:
    """Custo e uso lidos do `ResultMessage`; `None` quando ele não traz nenhum dos dois."""
    cost = getattr(message, "total_cost_usd", None)
    usage = getattr(message, "usage", None)
    usage = usage if isinstance(usage, dict) else None
    if not isinstance(cost, (int, float)) and usage is None:
        return None
    usage = usage or {}
    return Spend(
        cost_usd=float(cost) if isinstance(cost, (int, float)) and not isinstance(cost, bool) and cost > 0 else 0.0,
        input_tokens=_count(usage.get("input_tokens")),
        output_tokens=_count(usage.get("output_tokens")),
        cache_read=_count(usage.get("cache_read_input_tokens")),
        cache_write=_count(usage.get("cache_creation_input_tokens")),
    )


def spend_since(last: Spend | None, now: Spend) -> Spend:
    """SPIKE-1.5: sem saber se `total_cost_usd` e `usage` são do turno ou da sessão, assume acumulado e soma só a diferença.

    Valor menor que o anterior (cliente novo, contagem zerada) entra inteiro, para nunca contar duas vezes.
    """
    if last is None or now.cost_usd < last.cost_usd:
        return now
    return Spend(
        cost_usd=round(now.cost_usd - last.cost_usd, 6),
        input_tokens=max(0, now.input_tokens - last.input_tokens),
        output_tokens=max(0, now.output_tokens - last.output_tokens),
        cache_read=max(0, now.cache_read - last.cache_read),
        cache_write=max(0, now.cache_write - last.cache_write),
    )


@dataclass
class _Live:
    """O modo e o modelo que o cliente está usando agora; o `can_use_tool` e os envios leem daqui."""

    mode: str
    model: str | None


@dataclass
class _Servers:
    configs: dict[str, object]
    allowed: list[str]
    # Nome do SDK (`meu_servidor`) para o nome da aba (`meu.servidor`).
    names: dict[str, str]


# Sem modelo no envio: o adaptador mantém o do cliente. `None` é Padrão.
_KEEP: object = object()


class _Session:
    """Um agente: o cliente, o fio da run em curso e a conta dos turnos."""

    def __init__(self, agent_id: str, client: object, live: _Live, account: str, servers: dict[str, str]) -> None:
        self.agent_id = agent_id
        self.client = client
        self.live = live
        self.account = account
        self.servers = servers
        # Último custo e uso lidos do `ResultMessage` desta sessão, para somar só a diferença.
        self.spent: Spend | None = None
        self.state = StreamState(servers=servers)
        self.run_id = ""
        # Turnos pedidos ao cliente (o primeiro, mais os direcionamentos) e turnos já fechados por `ResultMessage`.
        self.sent = 0
        self.done = 0
        # Dono da conta de turnos: `_steer` (soma o turno e pede ao cliente) e a leitura (decide se acabou) não se
        # cruzam. Quem decide que a run fechou e quem pede mais um turno passam por aqui.
        self.turns = asyncio.Lock()
        self.finished = True
        self.cancelled = False
        self.reader: asyncio.Task[None] | None = None


class ClaudePort:
    def __init__(self, config_dir: Path | str) -> None:
        # `espacos/<id>/claude/`: o `CLAUDE_CONFIG_DIR` da sessão, só do espaço.
        self.config_dir = Path(config_dir)
        self._loop: asyncio.AbstractEventLoop | None = None
        self._thread: threading.Thread | None = None
        self._lock = threading.Lock()
        self._sessions: dict[str, _Session] = {}
        self._runs: dict[str, _Session] = {}
        self._inbox: dict[str, list[RunLine]] = {}
        self._counter = itertools.count(1)
        self.questions: Questions | None = None
        # Chamado a cada linha nova no inbox: acorda quem espera o fio, sem poll.
        self.on_change: Callable[[], None] = lambda: None
        # Frases fixas para Logs. Nunca recebe o texto de uma exceção do SDK (traz `stderr`).
        self.log: Callable[[str], None] = lambda _text: None
        # Ligados por `__main__` (task 5.3): servidores ligados do espaço por conta, skills, texto do `append`
        # (regras do Cursor, D18) e o retorno de gasto `on_spend(conta, sessão, Spend)`.
        self.servers_for: Callable[[str], dict[str, dict[str, object]]] = lambda _account: {}
        self.skills_for: Callable[[], list[dict[str, str]]] = lambda: []
        self.read_skill: Callable[[str], str | None] = lambda _name: None
        self.append_text: Callable[[], str] = lambda: ""
        # `rules_for` lista as regras de `read_rule` (nome e quando ler); `read_rule` devolve o texto (D18).
        self.rules_for: Callable[[], list[dict[str, str]]] = lambda: []
        self.read_rule: Callable[[str], str | None] = lambda _name: None
        self.on_spend: Callable[[str, str, Spend], None] = lambda _account, _session, _spend: None
        # A conversa em foco: o único cliente parado que fica conectado (D22).
        self._focus = ""

    # -- a interface que `Runs` usa ------------------------------------------------

    def open(self, request: RunRequest) -> Opened:
        self._ensure_loop()
        agent_id, run_id = self._call(self._open(request))
        return Opened(agent_id, run_id)

    def send(self, agent_id: str, prompt: str, mode: str = "", model: object = _KEEP) -> str:
        """`mode` é o da conversa (`plan` ou `agent`) e `model` o dela; só o que mudou chega ao cliente (D20)."""
        return self._call(self._send(agent_id, prompt, mode, model))

    def focus(self, agent_id: str) -> None:
        """A conversa em foco mudou (D22): os clientes parados das outras são desconectados."""
        self._focus = agent_id
        if self._loop is None or not self._sessions:
            return
        self._call(self._refocus())

    def resume(self, request: RunRequest) -> str:
        self._ensure_loop()
        return self._call(self._resume(request))

    def rewind(self, request: RunRequest, user_message_uuid: str) -> None:
        """Restore checkpoint: devolve os arquivos ao estado da mensagem do usuário (`rewind_files`).

        Sessão parada (viva ou reconectada por `resume`); com run em curso levanta `RunStartError`, e sem sessão
        `AgentGone`. O texto de uma falha do SDK (traz `stderr`) nunca sai daqui.
        """
        self._ensure_loop()
        self._call(self._rewind(request, user_message_uuid))

    def live(self, agent_id: str) -> bool:
        return agent_id in self._sessions

    def steer(self, agent_id: str, run_id: str, text: str) -> bool | str:
        """Manda o texto à mesma sessão. Falso quando o SDK recusa ou a run já fechou."""
        del agent_id
        try:
            return self._call(self._steer(run_id, text))
        except RunStartError:
            return False

    def pull(self, agent_id: str, run_id: str) -> list[RunLine]:
        del agent_id
        return self._call(self._pull(run_id))

    def cancel(self, agent_id: str, run_id: str) -> None:
        del agent_id
        self._call(self._cancel(run_id))

    def close(self) -> None:
        loop = self._loop
        if loop is None:
            return
        # Quem espera uma resposta do chat não pode segurar o fim do processo.
        if self.questions is not None:
            for agent_id in list(self._sessions):
                self.questions.skip(agent_id)
        if self._sessions:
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
        self._sessions = {}

    # -- laço asyncio numa thread -------------------------------------------------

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

            self._thread = threading.Thread(target=runner, name="workspace-agent-claude", daemon=True)
            self._thread.start()
            ready.wait()

    def _call(self, coro: object) -> object:
        loop = self._loop
        if loop is None:
            raise RunStartError
        future = asyncio.run_coroutine_threadsafe(coro, loop)  # type: ignore[arg-type]
        try:
            return future.result()
        except (AgentGone, RunStartError):
            raise
        except Exception as exc:
            raise RunStartError from exc

    # -- opções da sessão ---------------------------------------------------------

    def _sdk(self) -> object:
        """O único import do `claude_agent_sdk`: só uma run Claude chega aqui."""
        try:
            import claude_agent_sdk
        except ImportError as exc:
            self.log(NOT_INSTALLED)
            raise RunStartError from exc
        return claude_agent_sdk

    def _prepare_config_dir(self) -> None:
        self.config_dir.mkdir(parents=True, exist_ok=True)
        os.chmod(self.config_dir, 0o700)

    def _env(self, api_key: str) -> dict[str, str]:
        """A chave vai só no `env` do subprocesso. Nunca em `os.environ`; a chave Admin nem passa por aqui."""
        return {
            "ANTHROPIC_API_KEY": api_key,
            "ANTHROPIC_AUTH_TOKEN": "",
            "CLAUDE_CODE_USE_BEDROCK": "",
            "CLAUDE_CODE_USE_VERTEX": "",
            "CLAUDE_CODE_USE_FOUNDRY": "",
            "CLAUDE_CONFIG_DIR": str(self.config_dir),
            "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1",
        }

    def _options(
        self,
        sdk: object,
        request: RunRequest,
        agent_id: str,
        session: dict[str, str],
        live: _Live,
        servers: _Servers,
    ) -> object:
        """`cwd` na raiz principal e `add_dirs` nas outras; `session` traz `session_id` (abrir) ou `resume` (retomar)."""
        self._prepare_config_dir()
        dirs = [item for item in dict.fromkeys(request.dirs) if item and item != request.cwd]
        # Sem `system_prompt`, o SDK usa um prompt mínimo, sem as instruções de segurança do Claude Code (D5).
        prompt: dict[str, object] = {"type": "preset", "preset": "claude_code"}
        # `setting_sources=[]` abaixo: as configurações da pasta não valem; o `CLAUDE.md` delas entra aqui.
        appended = "\n\n".join(
            part for part in (rules.project_memory([request.cwd, *dirs]), self.append_text()) if part
        )
        if appended:
            prompt["append"] = appended
        kwargs: dict[str, object] = {
            "cwd": request.cwd,
            "add_dirs": dirs,
            "env": self._env(request.api_key),
            # Lista vazia é o modo de isolamento do SDK (`--setting-sources=`): nenhuma configuração de arquivo
            # (nem `.claude/settings.json` da pasta, com `env` e hooks) vale. `None` leria `user` e `project`.
            "setting_sources": [],
            "include_partial_messages": True,
            "system_prompt": prompt,
            "permission_mode": live.mode,
            "mcp_servers": servers.configs,
            # SPIKE-1.5: `mcp__<servidor>__*` libera as ferramentas no `acceptEdits` e no Plan. `AskUserQuestion` fica de fora
            # para passar por `can_use_tool`.
            "allowed_tools": servers.allowed,
            "can_use_tool": self._permission(sdk, agent_id, live),
            # `rewind_files` (Restore checkpoint) exige as duas: o CLI guarda os arquivos de cada mensagem e devolve o
            # eco do prompt com o `uuid` (`client.py` do SDK). Ponto a confirmar com o SDK real (E1 a E3).
            "enable_file_checkpointing": True,
            "extra_args": {"replay-user-messages": None},
            **session,
        }
        if live.model is not None:
            kwargs["model"] = live.model
        return sdk.ClaudeAgentOptions(**kwargs)  # type: ignore[attr-defined]

    def _servers(self, sdk: object, account: str) -> _Servers:
        """O servidor interno `workspace` mais os ligados do espaço, no formato do SDK (D14)."""
        configs: dict[str, object] = {WORKSPACE_SERVER: self._workspace_server(sdk)}
        allowed = [f"mcp__{WORKSPACE_SERVER}__*"]
        names = {WORKSPACE_SERVER: WORKSPACE_SERVER}
        for name, config in (self.servers_for(account) if account else {}).items():
            if name == WORKSPACE_SERVER:
                self.log(RESERVED_SERVER)
                continue
            key = server_key(name)
            if key in names:
                self.log(DUPLICATE_SERVER)
                continue
            configs[name] = claude_server_config(config)
            allowed.append(f"mcp__{key}__*")
            names[key] = name
        return _Servers(configs, allowed, names)

    def _workspace_server(self, sdk: object) -> object:
        """`workspace`: `read_skill` como na run do Cursor. `read_rule` entra com as regras do Cursor (D18)."""

        async def read_skill(args: dict[str, object]) -> dict[str, object]:
            name = args.get("name") if isinstance(args, dict) else ""
            if not isinstance(name, str) or not name.strip():
                listed = self.skills_for()
                text = "\n".join(f"- {item['name']}: {item.get('summary') or ''}" for item in listed) or "Nenhuma skill ligada."
            else:
                text = self.read_skill(name.strip()) or f"A skill {name} não está ligada nesta máquina."
            return {"content": [{"type": "text", "text": text}]}

        skill = sdk.tool(  # type: ignore[attr-defined]
            "read_skill",
            _skill_description(self.skills_for()),
            {"type": "object", "properties": {"name": {"type": "string"}}},
        )(read_skill)
        tools = [skill]
        listed_rules = self.rules_for()
        if listed_rules:

            async def read_rule(args: dict[str, object]) -> dict[str, object]:
                name = args.get("name") if isinstance(args, dict) else ""
                found = self.read_rule(name.strip()) if isinstance(name, str) and name.strip() else None
                return {"content": [{"type": "text", "text": found or f"A regra {name} não está disponível."}]}

            tools.append(
                sdk.tool(  # type: ignore[attr-defined]
                    "read_rule",
                    _rule_description(listed_rules),
                    {"type": "object", "properties": {"name": {"type": "string"}}},
                )(read_rule)
            )
        return sdk.create_sdk_mcp_server(name=WORKSPACE_SERVER, version="1.0.0", tools=tools)  # type: ignore[attr-defined]

    def _permission(self, sdk: object, agent_id: str, live: _Live) -> Callable[..., object]:
        """`can_use_tool`: a pergunta vai ao chat, `ExitPlanMode` no Plan espera Construir; o resto passa, como no Cursor."""

        async def can_use_tool(tool_name: str, tool_input: dict[str, object], _context: object) -> object:
            if tool_name == QUESTION_TOOL:
                return await self._ask(sdk, agent_id, tool_input)
            if tool_name == PLAN_TOOL and live.mode == "plan":
                # SPIKE-1.5: negar sem `interrupt` termina a resposta com o plano mostrado e sem editar nada (D19).
                return sdk.PermissionResultDeny(message=PLAN_DENIED, interrupt=False)  # type: ignore[attr-defined]
            return sdk.PermissionResultAllow(updated_input=tool_input)  # type: ignore[attr-defined]

        return can_use_tool

    async def _ask(self, sdk: object, agent_id: str, tool_input: dict[str, object]) -> object:
        questions = self.questions
        title, items = parse_items(tool_input)
        if questions is None or not items:
            return sdk.PermissionResultDeny(message="A pergunta não chegou ao chat.", interrupt=False)  # type: ignore[attr-defined]
        question = questions.ask(agent_id, title, items)
        self.on_change()
        await asyncio.to_thread(question.wait)
        if question.skipped or not question.answers:
            return sdk.PermissionResultDeny(message=SKIPPED, interrupt=False)  # type: ignore[attr-defined]
        answers = {
            str(item.get("prompt") or ""): answer for item, answer in zip(items, question.answers)
        }
        return sdk.PermissionResultAllow(updated_input={**tool_input, "answers": answers})  # type: ignore[attr-defined]

    # -- abrir, enviar, retomar -----------------------------------------------------

    async def _connect(self, sdk: object, options: object) -> object:
        """Sobe o subprocesso. Binário ausente e falha de abertura viram `RunStartError` com frase fixa no log."""
        client = sdk.ClaudeSDKClient(options)  # type: ignore[attr-defined]
        try:
            await client.connect()  # type: ignore[attr-defined]
        except sdk.CLINotFoundError as exc:  # type: ignore[attr-defined]
            self.log(MISSING_BINARY)
            raise RunStartError from exc
        except Exception as exc:
            if _session_missing(exc):
                raise AgentGone() from exc
            self.log(START_FAILED)
            raise RunStartError from exc
        return client

    async def _start(self, session: _Session, prompt: str) -> str:
        """Pede o turno ao cliente e arma a leitura. Devolve o id local da run."""
        run_id = f"claude-run-{next(self._counter)}"
        session.run_id = run_id
        session.sent = 1
        session.done = 0
        session.finished = False
        session.cancelled = False
        session.state = StreamState(tools=session.state.tools, servers=session.servers)
        self._runs[run_id] = session
        self._inbox[run_id] = []
        try:
            await session.client.query(prompt)  # type: ignore[attr-defined]
        except Exception as exc:
            session.finished = True
            self._forget(run_id)
            if _session_missing(exc):
                raise AgentGone() from exc
            self.log(START_FAILED)
            raise RunStartError from exc
        session.reader = asyncio.get_running_loop().create_task(self._read(session, run_id))
        return run_id

    async def _open(self, request: RunRequest) -> tuple[str, str]:
        sdk = self._sdk()
        identity = str(uuid.uuid4())
        agent_id = f"{AGENT_PREFIX}{identity}"
        live = _Live(permission_mode(request.mode), _model_id(request.model))
        servers = self._servers(sdk, request.account)
        # SPIKE-1.5: o `--session-id` pedido é o id que a sessão usa? Se não, `resume` precisa do id lido do `ResultMessage`.
        options = self._options(sdk, request, agent_id, {"session_id": identity}, live, servers)
        client = await self._connect(sdk, options)
        session = _Session(agent_id, client, live, request.account, servers.names)
        try:
            run_id = await self._start(session, request.prompt)
        except BaseException:
            await self._disconnect(client)
            raise
        # O chat novo nasce na aba em foco.
        self._focus = agent_id
        self._sessions[agent_id] = session
        return agent_id, run_id

    async def _send(self, agent_id: str, prompt: str, mode: str, model: object) -> str:
        session = self._sessions.get(agent_id)
        if session is None or not (session.finished or session.cancelled):
            raise RunStartError
        if not await self._settle(session):
            # O fluxo antigo não esvaziou: um resultado velho poderia ser lido como começo do turno novo.
            # Solta o cliente; a próxima mensagem usa `resume`.
            self.log(DRAIN_FAILED)
            self._sessions.pop(agent_id, None)
            await self._drop([session])
            raise RunStartError
        await self._apply(session, mode, model)
        return await self._start(session, prompt)

    async def _apply(self, session: _Session, mode: str, model: object) -> None:
        """Modo e modelo da conversa antes do envio (D20, D19): só chama o que mudou, e Padrão é `set_model(None)`."""
        live = session.live
        wanted_mode = permission_mode(mode) if mode else live.mode
        change_model = model is not _KEEP
        wanted_model = _model_id(model) if change_model else live.model
        try:
            # SPIKE-1.5: `set_permission_mode` e `set_model` entre turnos valem para o turno seguinte.
            if wanted_mode != live.mode:
                await session.client.set_permission_mode(wanted_mode)  # type: ignore[attr-defined]
                live.mode = wanted_mode
            if wanted_model != live.model:
                await session.client.set_model(wanted_model)  # type: ignore[attr-defined]
                live.model = wanted_model
        except Exception as exc:
            self.log(MODE_FAILED)
            raise RunStartError from exc

    async def _resume(self, request: RunRequest) -> str:
        sdk = self._sdk()
        if not request.agent_id.startswith(AGENT_PREFIX):
            raise AgentGone()
        identity = request.agent_id[len(AGENT_PREFIX) :]
        live = _Live(permission_mode(request.mode), _model_id(request.model))
        servers = self._servers(sdk, request.account)
        # SPIKE-1.5: o `resume` acha a sessão com os mesmos `cwd` e `add_dirs` da abertura.
        options = self._options(sdk, request, request.agent_id, {"resume": identity}, live, servers)
        client = await self._connect(sdk, options)
        session = _Session(request.agent_id, client, live, request.account, servers.names)
        try:
            run_id = await self._start(session, request.prompt)
        except BaseException:
            await self._disconnect(client)
            raise
        self._sessions[request.agent_id] = session
        return run_id

    async def _rewind(self, request: RunRequest, user_message_uuid: str) -> None:
        sdk = self._sdk()
        if not request.agent_id.startswith(AGENT_PREFIX):
            raise AgentGone()
        session = self._sessions.get(request.agent_id)
        if session is not None and not (session.finished or session.cancelled):
            # Run em curso: o cliente está lendo a resposta; rebobinar os arquivos agora os trocaria por baixo dela.
            raise RunStartError("rewind")
        try:
            await asyncio.wait_for(self._rewind_files(sdk, request, session, user_message_uuid), REWIND_WAIT)
        except asyncio.TimeoutError as exc:
            self.log(REWIND_TIMEOUT)
            raise RunStartError("rewind") from exc

    async def _rewind_files(
        self, sdk: object, request: RunRequest, session: _Session | None, user_message_uuid: str
    ) -> None:
        if session is not None:
            if not await self._settle(session):
                # Depois do Parar o fluxo antigo não esvaziou: solta o cliente; a próxima mensagem usa `resume`.
                self.log(DRAIN_FAILED)
                self._sessions.pop(request.agent_id, None)
                await self._drop([session])
                raise RunStartError("rewind")
            await self._rewind_client(session.client, user_message_uuid)
            return
        # Sem sessão (depois de reiniciar ou fora de foco): um cliente novo com `resume`, sem pedir turno.
        live = _Live(permission_mode(request.mode), _model_id(request.model))
        servers = self._servers(sdk, request.account)
        identity = request.agent_id[len(AGENT_PREFIX) :]
        options = self._options(sdk, request, request.agent_id, {"resume": identity}, live, servers)
        try:
            client = await self._connect(sdk, options)
        except RunStartError as exc:
            # `_connect` já registrou a frase fixa (binário ausente, falha de abertura).
            raise RunStartError("rewind") from exc
        kept = False
        try:
            await self._rewind_client(client, user_message_uuid)
            if self._focus == request.agent_id:
                # D22: só a conversa em foco guarda o cliente parado.
                self._sessions[request.agent_id] = _Session(request.agent_id, client, live, request.account, servers.names)
                kept = True
        finally:
            if not kept:
                await self._disconnect(client)

    async def _rewind_client(self, client: object, user_message_uuid: str) -> None:
        try:
            await client.rewind_files(user_message_uuid)  # type: ignore[attr-defined]
        except Exception as exc:
            self.log(REWIND_FAILED)
            raise RunStartError("rewind") from exc

    async def _settle(self, session: _Session) -> bool:
        """Espera a leitura anterior esvaziar o fluxo por completo (depois de Parar). Falso se não esvaziou a tempo."""
        reader = session.reader
        if reader is None or reader.done():
            return True
        try:
            await asyncio.wait_for(asyncio.shield(reader), DRAIN_SECONDS)
        except (asyncio.TimeoutError, Exception):
            reader.cancel()
            return False
        return True

    async def _disconnect(self, client: object) -> None:
        try:
            await client.disconnect()  # type: ignore[attr-defined]
        except Exception:
            return

    async def _refocus(self) -> None:
        """Desconecta os clientes parados fora de foco. Uma run em curso, em foco ou não, mantém o seu (D22)."""
        # SPIKE-1.5: vários clientes (um subprocesso cada) vivos ao mesmo tempo no processo, sem se atrapalhar.
        idle = [item for item in self._sessions.values() if item.agent_id != self._focus and item.finished]
        for item in idle:
            self._sessions.pop(item.agent_id, None)
        await self._drop(idle)

    async def _drop(self, sessions: list[_Session]) -> None:
        # Tira da lista antes de esperar: `live` já diz falso e a próxima mensagem usa `resume`.
        await asyncio.gather(
            *(asyncio.wait_for(self._disconnect(item.client), DRAIN_SECONDS) for item in sessions), return_exceptions=True
        )

    # -- direcionar, puxar, parar ---------------------------------------------------

    async def _steer(self, run_id: str, text: str) -> bool:
        session = self._runs.get(run_id)
        if session is None or session.finished or session.cancelled or session.run_id != run_id:
            return False
        # Com a trava, a leitura só decide «acabou» depois que este turno foi aceito (ou desfeito): nem fica esperando
        # um resultado que nunca vem (pedido recusado), nem fecha antes de ler o resultado do turno aceito.
        async with session.turns:
            if session.finished or session.cancelled or session.run_id != run_id:
                return False
            session.sent += 1
            accepted = False
            try:
                # SPIKE-1.5: `query()` durante `receive_response()` entra como direcionamento do turno em curso.
                await session.client.query(text)  # type: ignore[attr-defined]
                accepted = True
            except Exception:
                return False
            finally:
                if not accepted:
                    session.sent -= 1
        return True

    async def _pull(self, run_id: str) -> list[RunLine]:
        bucket = self._inbox.get(run_id)
        if bucket is None:
            raise RunStartError
        await asyncio.sleep(0)
        lines = bucket[:]
        del bucket[: len(lines)]
        session = self._runs.get(run_id)
        if session is not None and session.run_id == run_id and session.finished and not bucket:
            # Run fechada e fio esvaziado: nada mais vai ser puxado. `resume` usa o id da sessão, não o da run.
            self._forget(run_id)
        return lines

    def _forget(self, run_id: str) -> None:
        self._runs.pop(run_id, None)
        self._inbox.pop(run_id, None)

    async def _cancel(self, run_id: str) -> None:
        session = self._runs.get(run_id)
        if session is None:
            raise RunStartError
        if session.finished:
            return
        session.cancelled = True
        # SPIKE-1.5: como o `interrupt()` fecha a resposta (com `ResultMessage` ou só o fim do iterador).
        await session.client.interrupt()  # type: ignore[attr-defined]

    async def _leave(self) -> None:
        for session in list(self._sessions.values()):
            if session.reader is not None and not session.reader.done():
                session.reader.cancel()
            await self._disconnect(session.client)
        self._sessions.clear()

    # -- leitura da resposta -------------------------------------------------------

    async def _read(self, session: _Session, run_id: str) -> None:
        """Lê a resposta até cada turno pedido ter o seu `ResultMessage`. Depois do Parar só esvazia o fluxo."""
        bucket = self._inbox[run_id]
        sdk = self._sdk()
        outcome = "finished"
        try:
            while True:
                closed = False
                async for message in session.client.receive_response():  # type: ignore[attr-defined]
                    if type(message).__name__ == "ResultMessage":
                        # O custo é da conta e vale mesmo se o Parar chegou antes do resultado.
                        self._spend(session, message)
                        closed = True
                        session.done += 1
                    if session.cancelled:
                        # Depois do Parar a resposta só é esvaziada: nada entra no fio.
                        continue
                    fresh = lines_from_claude(message, session.state)
                    for line in fresh:
                        if line.kind == "status":
                            outcome = line.state
                        else:
                            bucket.append(line)
                    if fresh:
                        self.on_change()
                # A decisão de fechar espera um `_steer` em andamento: ele soma o turno e o desfaz se o cliente recusar.
                async with session.turns:
                    if not closed:
                        # SPIKE-1.5: resposta que acaba sem `ResultMessage` e sem Parar é falha do subprocesso.
                        # Com Parar, o iterador fechou sem resultado: não resta o que esvaziar.
                        if not session.cancelled:
                            outcome = "error"
                        break
                    # Turno direcionado durante a resposta (ou ainda no fluxo depois do Parar): o outro
                    # `ResultMessage` ainda vem.
                    if session.done >= session.sent:
                        break
        except asyncio.CancelledError:
            raise
        except sdk.CLINotFoundError:  # type: ignore[attr-defined]
            self.log(MISSING_BINARY)
            outcome = "error"
        except Exception:
            # O texto da exceção do SDK traz o `stderr` do subprocesso: Logs só recebe a frase fixa.
            self.log(PROCESS_FAILED)
            outcome = "error"
        session.finished = True
        if session.cancelled:
            # Ninguém puxa o fio de uma run parada: solta as entradas.
            self._forget(run_id)
        else:
            bucket.append(RunLine("status", state=outcome))
        self.on_change()
        # Run que acaba fora de foco solta o cliente (D22); a próxima mensagem usa `resume`.
        if self._focus != session.agent_id and self._sessions.get(session.agent_id) is session:
            del self._sessions[session.agent_id]
            await self._drop([session])

    def _spend(self, session: _Session, message: object) -> None:
        """`ResultMessage` para `on_spend`, só a diferença do que a sessão já entregou. Nunca vai ao fio."""
        found = spend_of(message)
        if found is None:
            return
        delta = spend_since(session.spent, found)
        session.spent = found
        try:
            self.on_spend(session.account, session.agent_id, delta)
        except Exception:
            self.log(SPEND_FAILED)
