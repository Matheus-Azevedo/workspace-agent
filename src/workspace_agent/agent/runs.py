"""Caso de uso da run local. O domínio não vê a chave nem o SDK."""

from __future__ import annotations

import functools
import inspect
import json
import logging
import threading
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager

from pathlib import Path

from workspace_agent.agent import terminals
from workspace_agent.agent.chat import (
    AUTO_ROUTER,
    ACCOUNT_URL,
    EMPTY,
    MODES,
    NOTICE_EMPTY,
    NOTICE_LIMIT,
    PLACEHOLDER,
    QUEUE_DROPPED_MARK,
    REFUSED,
    SEARCH,
    SPENDING_URL,
    ThreadSnapshots,
    chip_label,
    choice_param_map,
    context_usage,
    decide_model,
    is_composer,
    last_summary,
    merge_model_choice,
    model_identity,
    model_rows,
    thread_view,
)
from workspace_agent.agent.commands import expand_command, listed_commands
from workspace_agent.core.copy_store import read_conversations
from workspace_agent.core.domain import (
    TOOL_END,
    AgentGone,
    Folder,
    KeyGate,
    LocalRun,
    RunBoard,
    RunLine,
    Scope,
    live_tools,
    output_tail,
)
from workspace_agent.agent.questions import Questions
from workspace_agent.agent.worktrees import AMBIGUOUS, interpret

_LOG = logging.getLogger(__name__)

BUILD_PROMPT = "Construa o plano."
BUILTIN_SLASH = (
    ("/worktree", "Cria um worktree deste repositório."),
    ("/apply-worktree", "Aplica o worktree de volta à pasta."),
    ("/delete-worktree", "Remove o worktree."),
    ("/best-of-n", "Abre várias tentativas em paralelo."),
)

# O compositor não envia estes dois textos ao SDK: viram a ação `summarize`. O menu `/` só tem o primeiro.
SUMMARY_COMMANDS = ("/summarize", "/compact")
SUMMARY_ITEM = ("/summarize", "Resume a conversa para liberar contexto.")
# Quanto vale a leitura das fontes do documento (modelos, regras, skills, comandos `/`). O menu `/` não dispara ação e
# os comandos aninhados não mudam o `mtime` das raízes: o prazo curto é o que traz a edição feita fora do app.
SOURCES_TTL = 2.0

IsDir = Callable[[str], bool]
ReadKey = Callable[[], str | None]
ReadModel = Callable[[], object]


def _worktree_hint(rest: str) -> tuple[str, str]:
    cleaned = rest.strip()
    if not cleaned:
        return "", ""
    first, _, follow = cleaned.partition(" ")
    return first.strip(), follow.strip()


class RunRequest:
    def __init__(self, api_key: str, cwd: str, prompt: str, dirs: tuple[str, ...] = ()) -> None:
        self.api_key = api_key
        self.cwd = cwd
        # As outras raízes do espaço, na ordem dele.
        self.dirs: tuple[str, ...] = tuple(dirs)
        self.prompt = prompt
        self.model: object = "auto"
        self.cloud = None
        self.account = ""
        self.agent_id = ""
        self.mode = ""
        # Só o `reattach`: a run a religar e o offset (opaco) até onde o fio dela já foi gravado.
        self.run_id = ""
        self.offset = ""


class Opened:
    def __init__(self, agent_id: str, run_id: str) -> None:
        self.agent_id = agent_id
        self.run_id = run_id


class Outcome:
    def __init__(self, status: int, body: str, content_type: str) -> None:
        self.status = status
        self.body = body
        self.content_type = content_type


def _line_from_json(raw: object) -> RunLine | None:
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


# Mensagem por código do erro do SDK (`RunStartError.code`). A frase fixa vale só para o que não cabe nos outros.
MESSAGES = {
    "auth": "A chave foi recusada. Confira a chave da conta.",
    "limit": "Limite de uso atingido.",
    "busy": "O agente está ocupado com outra run.",
    "network": "Sem conexão com o Cursor. Tente de novo.",
    "timeout": "O Cursor não respondeu a tempo.",
    "other": "A run não começou.",
    # `summarize`: só estas frases, nunca o texto do SDK (que pode trazer a conversa).
    "not_local": "O resumo não vale para esse agente.",
    "empty": "Ainda não há conversa a resumir.",
    "no_summary": "O resumo não veio. Tente de novo.",
}
SUMMARY_RUNNING = "Pare a run antes de resumir."
# `edit`: só estas frases.
EDIT_RUNNING = "Pare a run antes de editar."
EDIT_CHANGED = "O fio mudou."
EDIT_SUMMARIZING = "Aguarde o resumo antes de editar."
# Aviso no fio quando a transcrição semeada perdeu as trocas mais antigas.
SEED_NOTICE = "Conversa anterior cortada"
# Limite, em caracteres, das mensagens anteriores que o agente novo recebe no primeiro prompt. Sem fonte no SDK
# (tarefa 2.12 aberta): valor proposto no `code-spec.md`, a confirmar com o SDK real.
SEED_LIMIT = 60_000
SEED_HEAD = (
    "Esta conversa recomeçou a partir de uma mensagem editada. As mensagens anteriores estão abaixo, só em texto "
    "(as saídas de ferramentas e de arquivos não vêm)."
)
SEED_TAIL = "Mensagem atual do usuário (responda a esta):"
RUN_FAILED = "A run terminou com erro."
# Reanexar a run depois de reiniciar o app (tasks 4.3 e 4.4). Redação e prazos escolhidos aqui (TBD do code-spec).
REATTACH_FAILED = "Não foi possível reconectar a esta run depois de reiniciar."
ORPHAN_NOTE = "A run perdeu o processo dono ao reiniciar e foi cancelada."
REATTACHING = "Reconectando a run. Tente de novo em instantes."
# `error_code` com que o SDK fecha a run cujo processo dono morreu (lido no bundle do SDK).
ORPHAN_CODE = "orphaned_process"
# Tentativas de reanexar quando a rede falha (a primeira mais as repetições) e o recuo, em segundos, antes de cada repetição.
REATTACH_TRIES = 3
REATTACH_BACKOFF = (2.0, 5.0)
CANCEL_TIMEOUT = "O Cursor não confirmou o cancelamento. Tente de novo."
TERMINAL_GONE = "Esse terminal já terminou."
# Por quanto tempo, em segundos, a busca de processos em segundo plano vale.
TERMINALS_TTL = 1.0
SENDING = "Enviando…"
CANCELLING = "Cancelando…"
# Quanto o cancelar espera um pull já em curso da mesma run: acima do prazo do pull na porta (5 s).
PULL_WAIT = 6.0
ERROR_LIMIT = 300
# Prompt curto demais ("oi") some de dentro de palavras; só se tira da mensagem o que é longo o bastante.
PROMPT_MIN = 8


def explain(exc: object, entered: bool = True) -> str:
    """A mensagem em português do erro da porta. Nunca repassa o texto do SDK, que pode ter o prompt.

    `entered=False` é o steer: no limite de uso a mensagem não entrou, e a tela diz isso.
    """
    code = getattr(exc, "code", "other")
    text = MESSAGES.get(code if isinstance(code, str) else "other", MESSAGES["other"])
    if code == "limit":
        wait = str(getattr(exc, "retry_after", "") or "")
        if wait.isdigit():
            text += f" Tente de novo em {wait} s."
        if not entered:
            text += " A mensagem não entrou."
    return text


def _text(status: int, body: str) -> Outcome:
    return Outcome(status, body, "text/plain; charset=utf-8")


def _json(status: int, payload: dict[str, object]) -> Outcome:
    return Outcome(status, json.dumps(payload, ensure_ascii=False), "application/json")


class Changes:
    """Contador de mudanças do fio. Quem espera acorda no aviso, não num relógio."""

    def __init__(self) -> None:
        self._cond = threading.Condition()
        self.count = 0

    def bump(self) -> None:
        with self._cond:
            self.count += 1
            self._cond.notify_all()

    def wait(self, seen: int, timeout: float) -> int:
        with self._cond:
            self._cond.wait_for(lambda: self.count != seen, timeout)
            return self.count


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


def _terminal_rows(lines: list[RunLine], status: str, background: list[terminals.Background]) -> list[dict[str, str]]:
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


QUESTION_DONE = "Essa pergunta já foi respondida."
QUESTION_INCOMPLETE = "Responda todas as perguntas."


class _State:
    """Trava do estado de `Runs`: reentrante, e dá para soltar por inteiro em volta de uma chamada ao SDK.

    Cobre só a memória (quadro, foco, avisos). Quem chama a porta usa `unlocked()`, para uma bridge
    pendurada não segurar as outras conversas; ao voltar, retoma a mesma profundidade.
    """

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._local = threading.local()

    def _depth(self) -> int:
        return int(getattr(self._local, "depth", 0))

    def __enter__(self) -> "_State":
        self._lock.acquire()
        self._local.depth = self._depth() + 1
        return self

    def __exit__(self, *_exc: object) -> None:
        self._local.depth = self._depth() - 1
        self._lock.release()

    @contextmanager
    def unlocked(self) -> Iterator[None]:
        depth = self._depth()
        self._local.depth = 0
        for _ in range(depth):
            self._lock.release()
        try:
            yield
        finally:
            for _ in range(depth):
                self._lock.acquire()
            self._local.depth = depth


def _guarded(method: Callable[..., object]) -> Callable[..., object]:
    """Entrada pública de `Runs`: roda com o estado travado (a E/S do SDK solta a trava por dentro)."""

    @functools.wraps(method)
    def wrapper(self: "Runs", *args: object, **kwargs: object) -> object:
        with self._state:
            return method(self, *args, **kwargs)

    return wrapper


class Runs:
    def __init__(
        self,
        scope: Scope,
        gate: KeyGate,
        read_key: ReadKey,
        is_dir: IsDir,
        port: object,
        read_model: ReadModel | None = None,
    ) -> None:
        # Espaço, conta e raízes deste runtime. Lido uma vez na subida; não muda.
        self._scope = scope
        self.gate = gate
        self.read_key = read_key
        self.is_dir = is_dir
        self.port = port
        self.read_model = read_model if read_model is not None else (lambda: "auto")
        self.read_period = lambda: None
        self.read_models = lambda: []
        self.context_bits = lambda: {"skillsText": "", "rulesText": "", "toolsText": "", "mcpText": ""}
        self.skills_for: Callable[[], list[dict[str, str]]] = lambda: []
        self.read_skill: Callable[[str], str | None] = lambda _name: None
        self.save_model = None
        self.notice: str | None = None
        self.notice_hidden = False
        self._model_override: object | None = None
        self._focus: dict[tuple[str, str], str] = {}
        self._drafts = 0
        self._refused = ""
        self._error = ""
        self.composer_fallback = "composer-2"
        self.board = RunBoard()
        self.worktrees = None
        # Caminho do repositório → checkout aberto por /worktree. Substitui só a raiz desse repositório.
        self._checkout: dict[str, str] = {}
        # Avisado com o agente quando uma run dele termina, para gravar o fio na hora. Roda com a trava do estado:
        # quem grava em disco não pode fazê-lo aqui (o `__main__` liga o `settled` do gravador, que só marca e acorda).
        self.on_settled: Callable[[str], None] = lambda _agent: None
        # Avisado com o agente quando o fio dele muda no quadro. O aviso da porta chega antes das linhas.
        self.on_lines: Callable[[str], None] = lambda _agent: None
        self._state = _State()
        # Fontes do documento lidas em disco (ou na rede), sempre sem a trava do estado.
        self._sources: tuple[float, dict[str, object]] | None = None
        # Anda a cada invalidação: a leitura que começou antes dela não grava o resultado velho.
        self._sources_generation = 0
        self._sources_lock = threading.Lock()
        self._sources_refreshing = False
        self.clock: Callable[[], float] = time.monotonic
        # O recuo entre as tentativas de `reattach`: os testes trocam por um que não dorme.
        self.pause: Callable[[float], None] = time.sleep
        # A última busca de processos em segundo plano: (chave, quando, achados).
        self._terminals: tuple[tuple[object, ...], float, list[terminals.Background]] | None = None
        # Um lock de pull por run: puxar uma run pendurada não impede as outras.
        self._pulls: dict[tuple[str, str], threading.Lock] = {}
        # Agentes com uma ação ao SDK em curso (enviar, steer, continuar): a segunda recebe 409.
        self._inflight: set[str] = set()
        self._cancelling: set[str] = set()
        # Agentes com `summarize` em curso: a tela mostra «Resumindo…» sem haver run.
        self._summarizing: set[str] = set()
        # Agentes que uma edição substituiu por outro: `conversations.json` não os traz de volta (`copy_store`).
        self.retired: set[str] = set()
        # Agente → (a linha editada, o prompt semeado que o SDK recebeu). Só em memória: leva texto da conversa e serve
        # a `_clean_error`, para o erro do SDK não repetir a transcrição. Vale enquanto aquela linha for o último pedido.
        self._seeds: dict[str, tuple[RunLine, str]] = {}
        self.questions = Questions()
        self.image_base = ""
        self.image_query = ""
        self._images: list[str] = []
        self.changes = Changes()
        self.snapshots = ThreadSnapshots()
        if hasattr(port, "on_change"):
            port.on_change = self.changes.bump  # type: ignore[attr-defined]

    def close(self) -> None:
        closer = getattr(self.port, "close", None)
        if closer is not None:
            closer()

    def list_folders(self) -> Outcome:
        """O espaço aparece ao celular como uma pasta: nome do espaço e raiz principal."""
        main = self._scope.main
        folders = [] if main is None or not self._scope.space_name else [
            {"name": self._scope.space_name, "path": main.path}
        ]
        return _json(200, {"folders": folders})

    def list_commands(self, folder_name: str) -> Outcome:
        main = self._space_main(folder_name)
        if main is None:
            return _text(404, "Essa pasta não está na lista.")
        if not self.is_dir(main.path):
            return _text(404, "Essa pasta não existe.")
        payload = {
            "commands": [
                {"name": item.name, "description": item.label}
                for item in listed_commands(self._root_paths())
            ]
        }
        return _json(200, payload)

    @_guarded
    def create(self, folder_name: str, prompt: str, phone_choice: object | None = None) -> Outcome:
        """Chat novo. `phone_choice` é a escolha do celular, já conferida na lista do espaço; sem ela, a do espaço."""
        if not self.gate.allows_local_run():
            return _text(409, "Sem chave gravada, uma run local não começa.")
        if prompt.strip() == "":
            return _text(400, "Informe o prompt.")
        main = self._space_main(folder_name)
        if main is None:
            return _text(404, "Essa pasta não está na lista.")
        if not self.is_dir(main.path):
            return _text(404, "Essa pasta não existe.")
        key = self.read_key()
        if key is None:
            return _text(409, "Sem chave gravada, uma run local não começa.")
        prepared, blocked = self._prepare_model(phone_choice)
        if blocked:
            return _text(403, NOTICE_EMPTY)
        cwd, dirs = self._effective_roots()
        request = RunRequest(key, cwd, self._for_agent(prompt), dirs)
        request.model = prepared
        request.account = self._scope.account
        # O modo vale o da aba de agora: lido uma vez, antes do I/O, para a troca de aba no meio não gravar outro.
        mode = self._next_mode()
        request.mode = self._sdk_mode(mode)
        try:
            with self._io():
                opened = self.port.open(request)  # type: ignore[attr-defined]
        except Exception as exc:
            return _text(502, explain(exc))
        item = self.board.record(opened.agent_id, opened.run_id, "running", self._scope.space_name)
        item.account = request.account
        item.cwd = request.cwd
        item.dirs = tuple(request.dirs)
        item.mode = mode
        # A conversa grava o modelo com que nasceu: a continuação usa esse.
        item.model_id, item.model_params = _model_record(prepared)
        item.title = prompt.strip()[:48]
        item.lines.append(RunLine("user", text=prompt.strip()))
        self._set_focus(self._key(), item.agent_id)
        self.changes.bump()
        return _json(
            201,
            {"agentId": item.agent_id, "runId": item.run_id, "status": item.status},
        )

    @_guarded
    def list_conversations(self) -> Outcome:
        payload = {
            "conversations": [
                {
                    "agentId": item.agent_id,
                    "runId": item.run_id,
                    "folder": item.folder,
                    "status": item.status,
                }
                for item in self.board.listed()
                if not item.agent_id.startswith("draft-")
            ]
        }
        return _json(200, payload)

    def _io(self):  # type: ignore[no-untyped-def]
        """Solta a trava do estado em volta de uma chamada à porta (SDK). Ao voltar, o estado pode ter mudado."""
        return self._state.unlocked()

    def _take(
        self, agent_id: str, run_id: str, patient: bool = False, failed: list[BaseException] | None = None
    ) -> bool:
        """Puxa da porta as linhas novas da run em curso. Falso quando a porta falha.

        O pull corre sem a trava do estado. Se outra thread já puxa esta run, volta sem esperar
        (`patient` espera até o prazo do pull: o cancelar quer a linha final). O resultado entra
        de volta conferindo que a run ainda existe. `failed` recebe o erro da porta, para quem
        quer dizer o motivo.
        """
        item = self.board.get(agent_id, run_id)
        if item is None or item.status != "running":
            return True
        if item.reattach:
            # A run voltou do disco e ainda não existe na porta: o `pull` levantaria erro. `reattach()` religa e puxa.
            return True
        gate = self._pulls.setdefault((agent_id, run_id), threading.Lock())
        if not gate.acquire(blocking=False):
            if not patient:
                return True
            with self._io():
                got = gate.acquire(timeout=PULL_WAIT)
            if not got:
                return True
        settled = False
        try:
            item = self.board.get(agent_id, run_id)
            if item is None or item.status != "running" or item.reattach:
                return True
            offset: object = None
            try:
                with self._io():
                    fresh = coalesce(list(self.port.pull(agent_id, run_id)))  # type: ignore[attr-defined]
                    # Logo depois do pull, com o lock de pull preso: é o offset das linhas que acabaram de sair.
                    offset_of = getattr(self.port, "offset_of", None)
                    offset = offset_of(run_id) if callable(offset_of) else None
            except Exception as exc:
                if failed is not None:
                    failed.append(exc)
                return False
            item = self.board.get(agent_id, run_id)
            if item is None:
                # A run foi religada a outro id durante o pull (steer enfileirado): as linhas puxadas são da mesma
                # conversa e entram na run que a assumiu. O estado final da run antiga não vale para a nova.
                rebound = self.board.active(agent_id)
                if rebound is not None and rebound.status == "running":
                    self._apply_lines(agent_id, rebound, [line for line in fresh if line.kind != "status"])
            else:
                was_running = item.status == "running"
                self._apply_lines(agent_id, item, fresh)
                # Depois das linhas: quem grava lê o offset antes do fio, e o offset nunca passa do que já entrou nele.
                if item.status != "running":
                    item.offset = None
                elif isinstance(offset, str) and offset:
                    item.offset = offset
                settled = was_running and item.status != "running"
        finally:
            gate.release()
        # Com o lock solto: a run que saiu do quadro ou acabou não deixa o lock de pull para trás.
        self._prune_pulls()
        if settled and item is not None:
            self.board.release(agent_id, run_id)
            self.questions.skip(agent_id)
            self._flush_followups(item)
            self.on_settled(agent_id)
        return True

    def _prune_pulls(self) -> None:
        """Esquece o lock de pull das runs que já não estão em curso no quadro (e que ninguém segura)."""
        for key, gate in list(self._pulls.items()):
            item = self.board.get(*key)
            if (item is None or item.status != "running") and not gate.locked():
                self._pulls.pop(key, None)

    def _apply_lines(self, agent_id: str, item: LocalRun, fresh: list[RunLine]) -> None:
        folder = self._path_of(agent_id)
        for line in fresh:
            if line.kind == "image" and isinstance(line.extra.get("path"), str) and folder:
                path = Path(str(line.extra["path"]))
                line.extra["path"] = str(path if path.is_absolute() else Path(folder) / path)
            if line.kind == "status":
                if line.state == "error":
                    line.text = self._clean_error(agent_id, line.text)
                    line.extra.setdefault("dismissed", False)
                elif line.state == "cancelled" and line.extra.get("code") == ORPHAN_CODE:
                    # Run reanexada cujo processo dono morreu: não é erro, e o fio diz o que houve (`thread_view` a desenha).
                    line.text = ORPHAN_NOTE
                item.lines.append(line)
                if line.state:
                    item.status = line.state
                continue
            absorb(item.lines, line)
        if fresh:
            self.on_lines(agent_id)

    def _clean_error(self, agent_id: str, text: str) -> str:
        """O motivo do erro como vai ao fio e ao disco: sem a chave nem trechos do último pedido, e curto.

        O texto vem do SDK e pode ter o prompt, inteiro ou em pedaços. Tira primeiro, corta depois, para um
        pedaço não sobrar na borda.
        """
        try:
            key = self.read_key()
        except Exception:
            key = None
        if key:
            text = text.replace(key, "")
        prompts: list[str] = []
        for line in reversed(self.board.thread(agent_id)):
            if line.kind == "user" and line.state == "":
                typed = line.text
                prompts.append(typed)
                try:
                    # O que o SDK recebeu é o pedido já expandido (comando, skill): o erro pode citar esse texto.
                    expanded = self._for_agent(typed)
                except Exception:
                    expanded = typed
                if expanded != typed:
                    prompts.append(expanded)
                break
        seeded = self._seeds.get(agent_id)
        if seeded is not None:
            lines = self.board.thread(agent_id)
            last = next((line for line in reversed(lines) if line.kind == "user" and line.state == ""), None)
            if last is seeded[0]:
                # O SDK recebeu a transcrição junto com o pedido: o erro pode citar trechos dela.
                prompts.append(seeded[1])
        text = text[: ERROR_LIMIT * 4]
        for prompt in prompts:
            text = _without_shared(text, prompt)
        return text.strip()[:ERROR_LIMIT]

    @_guarded
    def settle(self) -> bool:
        """Puxa as runs em curso, sem janela nem celular. Verdadeiro enquanto alguma continua.

        Uma run que a porta não consegue mais puxar (a ponte caiu) não segura o runtime no ar.
        """
        followed = False
        for item in list(self.board.listed()):
            active = self.board.active(item.agent_id)
            if active is not None and active.status == "running":
                if self._take(active.agent_id, active.run_id) and active.status == "running":
                    followed = True
        return followed and self.board.any_running()

    @_guarded
    def follow(self, agent_id: str, run_id: str) -> Outcome:
        item = self.board.get(agent_id, run_id)
        if item is None:
            return _text(404, "Essa run não existe.")
        if item.status == "running":
            # O celular lê o fio inteiro: espera o pull em curso (o de outra leitura) em vez de devolver o fio velho.
            failed: list[BaseException] = []
            if not self._take(agent_id, run_id, patient=True, failed=failed):
                # A mensagem é a do tipo do erro da porta; a frase fixa só vale para o que não cabe em nenhum.
                return _text(502, explain(failed[0]) if failed else MESSAGES["other"])
            item = self.board.get(agent_id, run_id) or item
            if not item.lines or item.lines[-1].kind != "status":
                item.lines.append(RunLine("status", state=item.status))
        # A linha `summary`, o aviso de transcrição cortada e a nota `checkpoint_restored` (gravada por versão anterior)
        # não vão ao celular: `render_line` os mostraria como `status`.
        body = "\n".join(
            render_line(line)
            for line in self.board.thread(agent_id)
            if line.kind != "summary" and line.state not in {"seed_trimmed", "checkpoint_restored"}
        )
        if body:
            body += "\n"
        return _text(200, body)

    @_guarded
    def send(self, agent_id: str, prompt: str, delivery: str = "steer", own_model: bool = False) -> Outcome:
        """Continua a conversa. Com `own_model` (pedido do celular), a run usa o modelo gravado nela."""
        if not self.board.knows(agent_id):
            return _text(404, "Essa run não existe.")
        if prompt.strip() == "":
            return _text(400, "Informe o prompt.")
        if agent_id in self._inflight:
            return _text(409, SENDING)
        self._inflight.add(agent_id)
        try:
            return self._send(agent_id, prompt, delivery, own_model)
        finally:
            self._inflight.discard(agent_id)

    def _send(self, agent_id: str, prompt: str, delivery: str, own_model: bool) -> Outcome:
        active = self.board.active(agent_id)
        if active is not None and active.status == "running":
            mode = (delivery or "steer").strip().lower()
            if mode == "queue":
                return self._queue(agent_id, active, prompt)
            if mode == "parallel":
                folder = next(
                    (item.folder for item in self.board.listed() if item.agent_id == agent_id),
                    "",
                )
                if not folder:
                    return _text(404, "Essa run não existe.")
                return self.create(folder, prompt)
            return self._steer(agent_id, active, prompt)
        folder = next((item.folder for item in self.board.listed() if item.agent_id == agent_id), "")
        owned = next((item for item in self.board.listed() if item.agent_id == agent_id), None)
        prepared, blocked = self._prepare_model(_conversation_model(owned) if own_model else None)
        if blocked:
            return _text(403, NOTICE_EMPTY)
        try:
            run_id = self._continue(agent_id, prompt, prepared, owned)
        except AgentGone:
            return _text(404, "O agente salvo não foi encontrado.")
        except Exception as exc:
            return _text(502, explain(exc))
        if not self.board.knows(agent_id):
            # A conversa saiu do quadro durante a chamada (conta apagada, espaço trocado).
            return _text(404, "Essa run não existe.")
        item = self.board.record(agent_id, run_id, "running", folder)
        if owned is not None:
            _carry(owned, item)
        item.lines.append(RunLine("user", text=prompt.strip()))
        # O prompt semeado da edição só serve ao erro da primeira run do agente novo.
        self._seeds.pop(agent_id, None)
        self.changes.bump()
        return _json(
            201,
            {"agentId": item.agent_id, "runId": item.run_id, "status": item.status},
        )

    @_guarded
    def summarize(self, agent_id: str) -> Outcome:
        """Resume a conversa do agente local (`agent.summarize()`), sem enviar mensagem e sem abrir run.

        O resultado entra no fio como linha `summary`. Usa `_inflight` e `_io()` como o `send`, e não barra o cancelar.
        """
        if not self.board.knows(agent_id):
            return _text(404, "Essa run não existe.")
        active = self.board.active(agent_id)
        if active is not None and active.status == "running":
            return _text(409, SUMMARY_RUNNING)
        if agent_id in self._inflight:
            return _text(409, SENDING)
        if agent_id in self._cancelling:
            return _text(409, CANCELLING)
        owned = next((item for item in self.board.listed() if item.agent_id == agent_id), None)
        if agent_id.startswith("draft-") or not any(line.kind == "user" for line in self.board.thread(agent_id)):
            # Sem conversa não há o que resumir: nada é chamado, o fio não muda e nenhuma run abre.
            return _json(200, {"summarized": False})
        prepared, blocked = self._prepare_model(_conversation_model(owned))
        if blocked:
            return _text(403, NOTICE_EMPTY)
        cwd, dirs = self._resume_roots(owned)
        request = RunRequest(self.read_key() or "", cwd, "", dirs)
        request.model = prepared
        request.account = (owned.account if owned is not None else "") or self._scope.account
        request.agent_id = agent_id
        self._inflight.add(agent_id)
        self._summarizing.add(agent_id)
        self.changes.bump()
        try:
            try:
                with self._io():
                    text = self.port.summarize(request)  # type: ignore[attr-defined]
            except AgentGone:
                return _text(404, "O agente salvo não foi encontrado.")
            except Exception as exc:
                return _text(502, explain(exc))
            owned = next((item for item in self.board.listed() if item.agent_id == agent_id), None)
            if owned is None:
                # A conversa saiu do quadro durante a chamada (conta apagada, espaço trocado).
                return _text(404, "Essa run não existe.")
            owned.lines.append(RunLine("summary", text=text))
        finally:
            self._inflight.discard(agent_id)
            self._summarizing.discard(agent_id)
        self.changes.bump()
        self.on_lines(agent_id)
        self.on_settled(agent_id)
        return _json(200, {"summarized": True})

    @_guarded
    def edit(self, agent_id: str, line: object, original: str, text: str) -> Outcome:
        """Edita uma mensagem do usuário: trunca o fio a partir dela e recomeça com o texto editado, num agente novo.

        O SDK do Cursor não tem rewind: a conversa passa a um agente semeado com as mensagens anteriores (transcrição de
        texto) e o `agentId` muda. A aba e o histórico seguem a conversa; o registro antigo ganha a marca `retired`.
        `line` é o índice da linha `user` em `board.thread`; `original` é o texto dela, para detectar fio que mudou.
        Usa `_inflight` e `_io()` como o `send`, e não barra o cancelar de outra conversa. Falha da porta não muda nada.
        """
        if not self.board.knows(agent_id):
            return _text(404, "Essa run não existe.")
        if text.strip() == "":
            return _text(400, "Informe o prompt.")
        active = self.board.active(agent_id)
        if active is not None and active.status == "running":
            return _text(409, EDIT_RUNNING)
        if agent_id in self._summarizing:
            return _text(409, EDIT_SUMMARIZING)
        if agent_id in self._inflight:
            return _text(409, SENDING)
        if agent_id in self._cancelling:
            return _text(409, CANCELLING)
        thread = self.board.thread(agent_id)
        index = _line_index(line)
        if index is None or not 0 <= index < len(thread):
            return _text(409, EDIT_CHANGED)
        target = thread[index]
        if target.kind != "user" or target.state != "" or target.text.strip() != original.strip():
            return _text(409, EDIT_CHANGED)
        if not self.gate.allows_local_run():
            return _text(409, "Sem chave gravada, uma run local não começa.")
        key = self.read_key()
        if key is None:
            return _text(409, "Sem chave gravada, uma run local não começa.")
        owned = next((item for item in self.board.listed() if item.agent_id == agent_id), None)
        prepared, blocked = self._prepare_model(_conversation_model(owned))
        if blocked:
            return _text(403, NOTICE_EMPTY)
        first = next(position for position, entry in enumerate(thread) if entry.kind == "user" and entry.state == "")
        kept = list(thread[:index])
        waiting = [entry for run in self.board.runs_of(agent_id) for entry in run.pending_followups if entry.strip()]
        dropped_queue = bool(waiting) or any(
            entry.kind == "user" and entry.state in {"queued", "steer"} and entry.extra.get("followup")
            for entry in thread[index + 1 :]
        )
        # Os pedidos «Na fila» que ficam antes da editada e nunca foram enviados passam a descartados, como no cancelar
        # (a marca só entra com a troca feita; a transcrição já os deixa de fora).
        left = list(waiting)
        unsent: list[RunLine] = []
        for entry in reversed(kept):
            if entry.kind == "user" and entry.state in {"queued", "steer"} and entry.extra.get("followup") and entry.text in left:
                left.remove(entry.text)
                unsent.append(entry)
        edited = text.strip()
        expanded = self._for_agent(text)
        prompt, trimmed = seed_prompt([entry for entry in kept if not any(entry is gone for gone in unsent)], expanded)
        cwd, dirs = self._resume_roots(owned)
        request = RunRequest(key, cwd, prompt, dirs)
        request.model = prepared
        request.account = (owned.account if owned is not None else "") or self._scope.account
        request.mode = self._sdk_mode(owned.mode if owned is not None else "Agente")
        self._inflight.add(agent_id)
        try:
            try:
                with self._io():
                    opened = self.port.open(request)  # type: ignore[attr-defined]
            except Exception as exc:
                return _text(502, explain(exc))
            # Com a trava de volta, o fio pode ter mudado. O agente novo que ficou para trás é órfão no SDK, como no `send`.
            current = self.board.thread(agent_id)
            still = self.board.active(agent_id)
            if (
                not self.board.knows(agent_id)
                or index >= len(current)
                or current[index] is not target
                or (still is not None and still.status == "running")
            ):
                return _text(409, EDIT_CHANGED)
            owned = next((item for item in self.board.listed() if item.agent_id == agent_id), owned)
            item = LocalRun(opened.agent_id, opened.run_id, "running", owned.folder if owned is not None else "")
            if owned is not None:
                _carry(owned, item)
            item.account = request.account
            item.cwd = request.cwd
            item.dirs = tuple(request.dirs)
            item.pending_followups = []
            for run in self.board.runs_of(agent_id):
                run.pending_followups = []
            if index == first:
                item.title = edited[:48]
            for entry in unsent:
                entry.state = "dropped"
            item.lines.extend(kept)
            if trimmed:
                item.lines.append(RunLine("status", text=SEED_NOTICE, state="seed_trimmed"))
            if dropped_queue:
                item.lines.append(RunLine("status", text=QUEUE_DROPPED_MARK, state="queue_dropped"))
            fresh = RunLine("user", text=edited)
            item.lines.append(fresh)
            self.board.replace_agent(agent_id, item)
            self.retired.add(agent_id)
            self._seeds.pop(agent_id, None)
            if prompt != expanded:
                self._seeds[item.agent_id] = (fresh, prompt)
            for focus_key, focused in list(self._focus.items()):
                if focused == agent_id:
                    self._set_focus(focus_key, item.agent_id)
            self._prune_pulls()
        finally:
            self._inflight.discard(agent_id)
        self.changes.bump()
        # O agente velho sai do índice e o arquivo dele é apagado na mesma gravação (`retired`).
        self.on_lines(agent_id)
        self.on_settled(item.agent_id)
        return _json(201, {"agentId": item.agent_id, "runId": item.run_id, "status": item.status})

    @_guarded
    def pending_question(self, agent_id: str) -> Outcome:
        """A pergunta que segura a run deste agente, para o celular. `204` sem pergunta."""
        if not self.board.knows(agent_id):
            return _text(404, "Essa run não existe.")
        pending = self.questions.pending(agent_id)
        if pending is None:
            return _text(204, "")
        return _json(200, {"id": pending.id, "title": pending.title, "questions": pending.items})

    @_guarded
    def answer_question(self, agent_id: str, payload: dict[str, object]) -> Outcome:
        """A resposta do celular. Vale a primeira, do editor ou do celular: o `id` diz qual pergunta é."""
        if not self.board.knows(agent_id):
            return _text(404, "Essa run não existe.")
        pending = self.questions.pending(agent_id)
        question_id = payload.get("id")
        if pending is None or not isinstance(question_id, str) or question_id != pending.id:
            return _text(409, QUESTION_DONE)
        if payload.get("skip") is True:
            taken = self.questions.skip_by_id(agent_id, question_id)
            given: list[str] = []
        else:
            raw = payload.get("answers")
            given = [item.strip() for item in raw if isinstance(item, str)] if isinstance(raw, list) else []
            if len(given) != len(pending.items) or not all(given):
                return _text(400, QUESTION_INCOMPLETE)
            taken = self.questions.answer_by_id(agent_id, question_id, given)
        if taken is None:
            return _text(409, QUESTION_DONE)
        state = "skipped" if taken.skipped else "answered"
        self._record_question(agent_id, taken.title, taken.items, given, state, phone=True)
        self.on_lines(agent_id)
        self.changes.bump()
        return _json(200, {"id": taken.id, "status": state})

    @_guarded
    def cancel(self, agent_id: str, run_id: str) -> Outcome:
        item = self.board.get(agent_id, run_id)
        if item is None:
            return _text(404, "Essa run não existe.")
        if item.status != "running":
            return _text(409, "Essa run já não pode ser cancelada.")
        if item.reattach:
            # A porta ainda não tem esta run: o cancelar falharia sem dizer por quê.
            return _text(409, REATTACHING)
        if agent_id in self._cancelling:
            return _text(409, CANCELLING)
        self._cancelling.add(agent_id)
        try:
            return self._cancel(agent_id, run_id, item)
        finally:
            self._cancelling.discard(agent_id)

    def _cancel(self, agent_id: str, run_id: str, item: LocalRun) -> Outcome:
        self.questions.skip(agent_id)
        # A fila sai já, para um fim natural da run durante a espera não a enviar; volta se o cancelar falhar.
        waiting = item.pending_followups
        item.pending_followups = []
        try:
            # A porta devolve o estado final quando o SDK confirmou o término; `None` conta como confirmado.
            with self._io():
                self.port.cancel(agent_id, run_id)  # type: ignore[attr-defined]
        except Exception as exc:
            if getattr(exc, "code", "other") == "other":
                # Uma run que acabou na janela já não aceita cancelar (e a porta pode tê-la esquecido):
                # o pull final diz o estado real.
                self._take(agent_id, run_id, patient=True)
            if item.status == "running":
                # A run segue em curso: a fila volta, e só para um item que ainda está em curso.
                item.pending_followups = waiting + item.pending_followups
                if getattr(exc, "code", "") == "timeout":
                    return _text(504, CANCEL_TIMEOUT)
                return _text(502, explain(exc))
            # Terminou sozinha enquanto cancelava: o resultado é o estado real, e a fila segue descartada.
            if waiting:
                self._drop_queue(agent_id, item, waiting)
            self.changes.bump()
            return _json(200, {"status": item.status})
        if waiting:
            self._drop_queue(agent_id, item, waiting)
        # Último pull: traz a linha final do SDK (`cancelled`) e solta a run.
        self._take(agent_id, run_id, patient=True)
        if item.status == "running":
            item.status = "cancelled"
            self.board.release(agent_id, item.run_id)
            item.lines.append(RunLine("status", state="cancelled"))
            self._prune_pulls()
            self.on_settled(agent_id)
        self.changes.bump()
        return _json(200, {"status": item.status})

    def _drop_queue(self, agent_id: str, item: LocalRun, waiting: list[str]) -> None:
        """Cancelar descarta a fila «Na fila». Os pedidos ficam no fio, marcados, e uma linha avisa."""
        left = list(waiting)
        for line in reversed(self.board.thread(agent_id)):
            if line.kind == "user" and line.state in {"queued", "steer"} and line.extra.get("followup") and line.text in left:
                left.remove(line.text)
                line.state = "dropped"
        item.lines.append(RunLine("status", text=QUEUE_DROPPED_MARK, state="queue_dropped"))

    @_guarded
    def restore(self, path: Path, legacy: tuple[Folder, ...] = ()) -> None:
        """Lê o fio gravado. `legacy` dá o caminho das conversas antigas, gravadas sem `cwd`."""
        paths = {item.name: item.path for item in legacy}
        for raw in read_conversations(path):
            agent_id = raw.get("agentId")
            if not isinstance(agent_id, str) or not agent_id:
                continue
            run_id = raw.get("runId")
            if not isinstance(run_id, str) or not run_id:
                run_id = agent_id
            status = raw.get("status") if isinstance(raw.get("status"), str) else "finished"
            offset = raw.get("offset")
            # Só marca «a reanexar»: não chama o SDK (o boot segue só de memória). Sem offset, ou numa porta sem
            # `reattach`, a run em curso vira `finished`, como sempre.
            reattach = (
                status == "running"
                and isinstance(offset, str)
                and bool(offset)
                and getattr(self.port, "reattach", None) is not None
            )
            if status == "running" and not reattach:
                status = "finished"
            folder = raw.get("folder") if isinstance(raw.get("folder"), str) else ""
            account = raw.get("account") if isinstance(raw.get("account"), str) else ""
            item = LocalRun(agent_id, run_id, status, folder, account)
            if reattach:
                item.offset = offset  # type: ignore[assignment]
                item.reattach = True
            title = raw.get("title")
            item.title = title if isinstance(title, str) and title else agent_id
            item.tab_open = raw.get("open") is not False
            mode = raw.get("mode")
            item.mode = mode if isinstance(mode, str) and mode else "Agente"
            model_id = raw.get("model")
            item.model_id = model_id if isinstance(model_id, str) else ""
            params = raw.get("modelParams")
            if isinstance(params, list):
                item.model_params = tuple(
                    (entry["id"], entry["value"])
                    for entry in params
                    if isinstance(entry, dict) and isinstance(entry.get("id"), str) and isinstance(entry.get("value"), str)
                )
            cwd = raw.get("cwd")
            item.cwd = cwd if isinstance(cwd, str) and cwd else paths.get(folder, "")
            dirs = raw.get("dirs")
            item.dirs = tuple(entry for entry in dirs if isinstance(entry, str) and entry) if isinstance(dirs, list) else ()
            thread = raw.get("thread")
            if isinstance(thread, list):
                for line in thread:
                    parsed = _line_from_json(line)
                    if parsed is not None:
                        item.lines.append(parsed)
            self.board.hold(item)

    @_guarded
    def reattach(self) -> None:
        """Religa à porta as runs que `restore` marcou «a reanexar». Roda em thread (`__main__`), nunca no boot.

        O SDK diz o estado real de cada run: terminal reproduz o que faltou no fio e fixa `finished`, `error` ou
        `cancelled`; a órfã vira `cancelled` com a nota. Falha de rede repete até `REATTACH_TRIES`; o resto, ou as
        tentativas esgotadas, deixa a run em `error` com `REATTACH_FAILED`. Nunca inventa `finished`.
        """
        pending = [(item.agent_id, item.run_id) for item in self.board.listed() if item.reattach and item.status == "running"]
        for agent_id, run_id in pending:
            try:
                self._reattach_one(agent_id, run_id)
            except Exception:
                # A thread não morre por nada que a porta deixe passar: a run sai de `running` com o erro.
                self._reattach_failed(agent_id, run_id)

    def _reattach_one(self, agent_id: str, run_id: str) -> None:
        item = self.board.get(agent_id, run_id)
        if item is None or not item.reattach or item.status != "running":
            return
        gate = self._pulls.setdefault((agent_id, run_id), threading.Lock())
        # Nunca esperar o lock de pull com a trava do estado: quem o segura precisa dela para aplicar as linhas.
        with self._io():
            got = gate.acquire(timeout=PULL_WAIT)
        if not got:
            return
        outcome = ""
        try:
            while True:
                item = self.board.get(agent_id, run_id)
                # Com o lock de pull, reconfere: dois `reattach()` seguidos chamam o SDK uma vez.
                if item is None or item.status != "running" or not item.reattach:
                    break
                request = self._reattach_request(item)
                try:
                    with self._io():
                        self.port.reattach(request)  # type: ignore[attr-defined]
                except AgentGone:
                    outcome = "failed"
                    break
                except Exception as exc:
                    item = self.board.get(agent_id, run_id)
                    if item is None or item.status != "running":
                        break
                    if getattr(exc, "code", "other") in {"network", "timeout"}:
                        item.reattach_failures += 1
                        if item.reattach_failures < REATTACH_TRIES:
                            pause = REATTACH_BACKOFF[min(item.reattach_failures, len(REATTACH_BACKOFF)) - 1]
                            with self._io():
                                self.pause(pause)
                            continue
                    outcome = "failed"
                    break
                item = self.board.get(agent_id, run_id)
                if item is not None and item.status == "running":
                    item.reattach = False
                    outcome = "ok"
                break
        finally:
            gate.release()
        if outcome == "ok":
            # A leitura segue pelo caminho de sempre, pelo mesmo lock de pull.
            self._take(agent_id, run_id, patient=True)
        elif outcome == "failed":
            self._reattach_failed(agent_id, run_id)

    def _reattach_request(self, item: LocalRun) -> "RunRequest":
        """O pedido como o `_continue` o monta, sem o prompt e sem `_prepare_model` (que lê o período de uso)."""
        cwd, dirs = self._resume_roots(item)
        request = RunRequest(self.read_key() or "", cwd, "", dirs)
        model = _conversation_model(item)
        request.model = model if model is not None else "auto"
        request.account = item.account or self._scope.account
        request.agent_id = item.agent_id
        request.mode = self._sdk_mode(item.mode)
        request.run_id = item.run_id
        request.offset = item.offset or ""
        return request

    def _reattach_failed(self, agent_id: str, run_id: str) -> None:
        item = self.board.get(agent_id, run_id)
        if item is None or item.status != "running":
            return
        item.reattach = False
        line = RunLine("status", text=REATTACH_FAILED, state="error", extra={"code": "reattach"})
        self._apply_lines(agent_id, item, [line])
        self.board.release(agent_id, run_id)
        self.questions.skip(agent_id)
        self._prune_pulls()
        self.changes.bump()
        self.on_settled(agent_id)

    @_guarded
    def drop_account(self, account_id: str) -> None:
        self.board.drop_account(account_id)
        self._prune_pulls()
        self._focus = {key: value for key, value in self._focus.items() if key[1] != account_id}

    @_guarded
    def rescope(self, scope: Scope) -> bool:
        """Os diretórios do espaço mudaram no Início: vale na hora se não há run em curso.

        A conta e o nome do espaço não mudam. Com run em curso, nada muda e vale na próxima subida.
        """
        if self.board.any_running():
            return False
        if scope.account != self._scope.account or scope.space_name != self._scope.space_name:
            return False
        self._scope = scope
        self.invalidate_sources()
        self.changes.bump()
        return True

    def scope(self) -> Scope:
        """O escopo recebido na subida. Não lê `folders.json` nem a conta ativa de `accounts.json`."""
        return self._scope

    def _key(self) -> tuple[str, str]:
        return self._scope.space_name, self._scope.account

    def _space_main(self, name: str) -> Folder | None:
        if not name.strip() or name.strip() != self._scope.space_name:
            return None
        return self._scope.main

    def _root_paths(self) -> list[str]:
        """As raízes do espaço que existem, a principal primeiro."""
        main = self._scope.main
        return [item.path for item in self._scope.roots if item is main or self.is_dir(item.path)]

    def _checkout_for(self, root: str) -> str:
        base = Path(root)
        for repo, checkout in self._checkout.items():
            owner = Path(repo)
            if (owner == base or base in owner.parents) and self.is_dir(checkout):
                return checkout
        return ""

    def _effective_roots(self) -> tuple[str, tuple[str, ...]]:
        """`cwd` na raiz principal e `dirs` nas outras; o checkout substitui só a raiz do repositório dele."""
        paths = [self._checkout_for(path) or path for path in self._root_paths()]
        if not paths:
            return "", ()
        return paths[0], tuple(dict.fromkeys(item for item in paths[1:] if item != paths[0]))

    def _ensure_tab(self) -> None:
        folder, account = self._key()
        items = [
            item
            for item in self.board.listed()
            if item.folder == folder and item.account == account
        ]
        if any(item.tab_open for item in items):
            return
        draft = next((item for item in items if item.agent_id.startswith("draft-")), None)
        if draft is None:
            self._new_tab()
            return
        draft.tab_open = True
        self._set_focus((folder, account), draft.agent_id)

    @_guarded
    def patch(self, agent: str, since: str) -> object:
        """O sufixo de blocos que mudou depois da revisão `since`. Sob a trava, porque `editor_document` atualiza o mesmo estado."""
        return self.snapshots.patch(agent, since)

    @_guarded
    def stale_fields(self, agent: str, since: str) -> set[str] | None:
        """Os campos do topo que mudaram depois de `since`; `None` quando o cliente precisa de tudo."""
        return self.snapshots.stale(agent, since)

    def _readers(self) -> tuple[object, ...]:
        """Trocar um leitor (ou o escopo) vale como invalidar: a leitura guardada é a do leitor antigo."""
        return (
            self.read_models,
            self.context_bits,
            self.read_model,
            self.read_period,
            self.skills_for,
            self.is_dir,
            self._scope,
        )

    def _known_sources(self) -> dict[str, object] | None:
        """A última leitura das fontes, mesmo vencida, sem E/S: quem segura a trava (enviar, trocar modelo) usa esta."""
        with self._sources_lock:
            cached = self._sources
        if cached is None or not _same(cached[1]["readers"], self._readers()):
            return None
        return cached[1]

    def invalidate_sources(self) -> None:
        """A próxima montagem do documento relê modelos, regras, skills e comandos (ação que os muda)."""
        with self._sources_lock:
            self._sources = None
            self._sources_generation += 1

    def _read_sources(self) -> dict[str, object]:
        """O que o documento lê fora da memória, lido sem a trava do estado.

        A lista de modelos pode ir à rede; os comandos `/` percorrem as raízes. Por isso a leitura vencida volta na
        hora e é refeita em segundo plano, uma por vez. Sem leitura guardada, quem pede lê e espera: duas ao mesmo
        tempo podem repetir o trabalho, nunca travar (o lock do cache só guarda e devolve o dicionário).
        """
        readers = self._readers()
        with self._sources_lock:
            cached = self._sources
            generation = self._sources_generation
            usable = cached is not None and _same(cached[1]["readers"], readers)
            refresh = usable and not self._sources_refreshing and self.clock() - cached[0] >= SOURCES_TTL
            if refresh:
                self._sources_refreshing = True
        if not usable:
            return self._load_sources(readers, generation)
        if refresh:
            threading.Thread(
                target=self._refresh_sources,
                args=(cached[1], readers, generation),
                name="workspace-agent-fontes",
                daemon=True,
            ).start()
        return cached[1]

    def _refresh_sources(self, old: dict[str, object], readers: tuple[object, ...], generation: int) -> None:
        """Refaz em segundo plano a leitura vencida e acorda o chat quando ela mudou."""
        changed = False
        try:
            changed = self._load_sources(readers, generation) != old
        except Exception as exc:
            _LOG.warning("Não atualizou as fontes do chat (%s).", type(exc).__name__)
            with self._sources_lock:
                # Fica a leitura antiga por mais um prazo, para não tentar de novo a cada documento.
                if self._sources_generation == generation:
                    self._sources = (self.clock(), old)
        finally:
            with self._sources_lock:
                self._sources_refreshing = False
        if changed:
            self.changes.bump()

    def _load_sources(self, readers: tuple[object, ...], generation: int) -> dict[str, object]:
        models = list(self.read_models() or [])
        bits = self.context_bits() if callable(self.context_bits) else {}
        main = self._scope.main
        commands = (
            [(item.name, item.label) for item in listed_commands(self._root_paths())]
            if main is not None and self.is_dir(main.path)
            else []
        )
        skills = self.skills_for() if callable(self.skills_for) else []
        sources: dict[str, object] = {
            "models": models,
            "bits": bits if isinstance(bits, dict) else {},
            "stored": self.read_model(),
            "period": self.read_period(),
            "commands": commands,
            "skills": list(skills or []),
            "readers": readers,
        }
        with self._sources_lock:
            if self._sources_generation == generation:
                self._sources = (self.clock(), sources)
        return sources

    def _read_prompt_context(self) -> tuple[str, dict[str, object] | None]:
        """A ocupação que o SDK informou da run mais recente do chat em foco. Chama a porta sem a trava do estado."""
        reader = getattr(self.port, "prompt_context", None)
        if not callable(reader):
            return "", None
        with self._state:
            focus = self._focused()
            if focus is None:
                return "", None
            run_id = (self.board.active(focus.agent_id) or focus).run_id
        return run_id, reader(run_id)

    def editor_document(self) -> dict[str, object]:
        sources = self._read_sources()
        context = self._read_prompt_context()
        with self._state:
            return self._document(sources, context)

    def _document(
        self, sources: dict[str, object], context: tuple[str, dict[str, object] | None]
    ) -> dict[str, object]:
        self._ensure_tab()
        folder, account = self._key()
        items = [
            item
            for item in self.board.listed()
            if item.folder == folder and item.account == account
        ]
        focus = self._focused(items)
        if focus is not None:
            active = self.board.active(focus.agent_id)
            if active is not None and active.status == "running":
                self._take(active.agent_id, active.run_id)
                focus = self._focused()
        # Depois do pull, para o comando que acabou de voltar já entrar. A leitura de `/proc` solta a trava.
        background: list[terminals.Background] = []
        if focus is not None:
            scanned = focus.agent_id
            background = self._background(focus)
            focus = self._focused()
            if focus is None or focus.agent_id != scanned:
                background = []
        opened = [item for item in items if item.tab_open]
        listed = [
            {
                "id": item.agent_id,
                "title": item.title or "Novo chat",
                "folder": item.folder,
                "account": item.account,
                "open": item.tab_open,
            }
            for item in items
        ]
        tabs = [item for item in listed if item["open"]]
        history = [item for item in listed if not str(item["id"]).startswith("draft-")]
        lines = self.board.thread(focus.agent_id) if focus is not None else []
        status = focus.status if focus is not None else "idle"
        if focus is not None:
            current = self.board.active(focus.agent_id)
            if current is not None:
                status = current.status
        pending = self.questions.pending(focus.agent_id) if focus is not None else None
        slash = self._slash_items(folder, sources)
        waiting: list[RunLine] = []
        if focus is not None:
            current = self.board.active(focus.agent_id)
            if current is not None and current.status == "running":
                waiting = self._waiting_lines(focus.agent_id, current.pending_followups)
        view = thread_view(
            lines,
            status,
            pending={"title": pending.title, "items": pending.items} if pending is not None else None,
            image_url=self._image_url,
            commands=frozenset(item["name"] for item in slash).union(SUMMARY_COMMANDS),
            waiting=waiting,
        )
        models = list(sources["models"])  # type: ignore[call-overload]
        prepared, blocked = self._prepare_model(sources=sources)
        notice = self._notice(blocked)
        bits: dict[str, object] = sources["bits"]  # type: ignore[assignment]
        # Sem mensagem do usuário não há consumo a marcar (as skills e as regras sozinhas não contam como uso).
        started = any(line.kind == "user" for line in lines)
        # O número do SDK é de uma run: não vale para outro chat, nem depois de um resumo encolher a conversa.
        run_id, real = context
        if focus is None or run_id != (self.board.active(focus.agent_id) or focus).run_id:
            real = None
        for line in reversed(lines):
            if line.kind in {"user", "summary"}:
                if line.kind == "summary":
                    real = None
                break
        usage = None if not started else context_usage(
            lines,
            prepared,
            models,
            skills_text=str(bits.get("skillsText") or ""),
            rules_text=str(bits.get("rulesText") or ""),
            mcp_text=str(bits.get("mcpText") or ""),
            tools_text=str(bits.get("toolsText") or ""),
            summary_text=last_summary(lines),
            real=real,
        )
        document: dict[str, object] = {
            "folder": folder,
            "account": account,
            "empty": not opened,
            "emptyText": EMPTY,
            "tabs": tabs,
            "focused": focus.agent_id if focus is not None else "",
            "history": history,
            "mode": focus.mode if focus is not None else "Agente",
            "modes": [{"name": name, "detail": detail} for name, detail in MODES],
            "model": chip_label(prepared, models),
            "modelId": model_identity(prepared) or "auto",
            "models": model_rows(models, prepared),
            "contextUsage": usage,
            "slash": slash,
            "search": SEARCH,
            "placeholder": PLACEHOLDER,
            "header": view["header"],
            "steps": view["steps"],
            "terminals": _terminal_rows(lines, status, background),
            "threadHtml": view["html"],
            "sendLabel": view["sendLabel"],
            "working": status == "running",
            "asking": pending is not None,
            "summarizing": focus is not None and focus.agent_id in self._summarizing,
            "runError": _run_error(lines, status),
            "notice": notice,
            "refused": self._refused,
            "error": self._error,
        }
        blocks = view["blocks"]
        document["rev"] = self.snapshots.update(document["focused"], blocks, document)  # type: ignore[arg-type]
        document["blocks"] = blocks
        return document

    def editor_act(self, action: dict[str, object]) -> dict[str, object]:
        """A ação roda com a trava; o documento é montado depois de soltá-la (a leitura das fontes vai ao disco)."""
        with self._state:
            self._act(action)
        if action.get("action") in {"model", "param"}:
            self.invalidate_sources()
        return self.editor_document()

    def _act(self, action: dict[str, object]) -> None:
        self._refused = ""
        self._error = ""
        kind = action.get("action")
        if kind == "new":
            self._new_tab()
        elif kind == "close":
            self._close_tab(str(action.get("id") or ""))
        elif kind == "open":
            self._reopen(str(action.get("id") or ""))
        elif kind == "select":
            self._select_tab(str(action.get("id") or ""))
        elif kind == "mode":
            self._set_mode(str(action.get("mode") or ""))
        elif kind == "model":
            self._set_model(str(action.get("id") or "auto"), action.get("params"))
        elif kind == "param":
            self._set_param(str(action.get("id") or ""), str(action.get("value") or ""))
        elif kind == "dismiss":
            self.notice_hidden = True
        elif kind == "dismissError":
            self._dismiss_error()
        elif kind == "retry":
            self._retry()
        elif kind == "send":
            self._editor_send(
                str(action.get("text") or ""),
                str(action.get("delivery") or "steer"),
            )
        elif kind == "stop":
            self._editor_stop()
        elif kind == "stopTerminal":
            self._stop_terminal(str(action.get("id") or ""))
        elif kind == "sendNow":
            self._editor_send_now(str(action.get("text") or ""))
        elif kind == "answer":
            raw = action.get("answers")
            answers = [str(item) for item in raw] if isinstance(raw, list) else None
            self._answer(str(action.get("option") or ""), str(action.get("other") or ""), answers)
        elif kind == "skip":
            self._skip_question()
        elif kind == "build":
            self._build()
        elif kind == "summarize":
            self._editor_summarize()
        elif kind == "edit":
            self._editor_edit(action)
        self.changes.bump()

    @_guarded
    def image_file(self, index: int) -> Path | None:
        if 0 <= index < len(self._images):
            path = Path(self._images[index])
            if path.is_file():
                return path
        return None

    def _image_url(self, path: str) -> str:
        if not path or not self.image_base:
            return ""
        if path not in self._images:
            self._images.append(path)
        base = self.image_base if self.image_base.endswith("/") else self.image_base + "/"
        tail = f"?{self.image_query}" if self.image_query else ""
        return f"{base}editor/imagem/{self._images.index(path)}{tail}"

    def _queue(self, agent_id: str, active: LocalRun, prompt: str) -> Outcome:
        if agent_id in self._cancelling:
            # A fila foi descartada com o cancelar: o que entrar agora escaparia do descarte.
            return _text(409, CANCELLING)
        text = prompt.strip()
        active.pending_followups.append(text)
        active.lines.append(RunLine("user", text=text, state="queued", extra={"followup": True}))
        self.changes.bump()
        return _json(
            200,
            {"agentId": agent_id, "runId": active.run_id, "status": "running"},
        )

    def _steer(self, agent_id: str, active: LocalRun, prompt: str) -> Outcome:
        steer = getattr(self.port, "steer", None)
        if steer is None:
            return _text(422, REFUSED)
        text = prompt.strip()
        try:
            with self._io():
                accepted = steer(agent_id, active.run_id, self._for_agent(prompt))
        except Exception as exc:
            return _text(502, explain(exc, entered=False))
        if accepted is False:
            return _text(422, REFUSED)
        if accepted == "followup":
            if agent_id in self._cancelling or active.status == "cancelled":
                # Cancelar em curso (ou feito): o texto não vira continuação depois do Parar.
                return _text(409, CANCELLING)
            # SDK: a run não engoliu o texto agora — entra quando ela terminar.
            active.pending_followups.append(text)
            active.lines.append(RunLine("user", text=text, state="steer", extra={"followup": True}))
            if active.status != "running":
                # A run acabou durante a chamada: ninguém mais vai soltar a fila. O `send` já marcou `_inflight`.
                self._flush_followups(active, marked=True)
            self.changes.bump()
            return _json(
                200,
                {"agentId": agent_id, "runId": active.run_id, "status": "running"},
            )
        if isinstance(accepted, str):
            rebound = self.board.rebind(agent_id, active.run_id, accepted)
            if rebound is not None:
                active = rebound
                self._prune_pulls()
        active.lines.append(RunLine("user", text=text, state="steer"))
        self.changes.bump()
        return _json(
            200,
            {"agentId": agent_id, "runId": active.run_id, "status": "running"},
        )

    def _waiting_lines(self, agent_id: str, waiting: list[str]) -> list[RunLine]:
        """As linhas «Na fila» dos textos de `waiting`. Casa de trás para a frente, como em `_drop_queue`."""
        left = list(waiting)
        found: list[RunLine] = []
        for line in reversed(self.board.thread(agent_id)):
            if line.kind == "user" and line.state in {"queued", "steer"} and line.extra.get("followup") and line.text in left:
                left.remove(line.text)
                if line.state == "queued":
                    found.append(line)
        return found[::-1]

    def _take_line(self, agent_id: str, line: RunLine) -> tuple[LocalRun, int] | None:
        """Tira a linha do fio e devolve a run e a posição em que estava; `None` se ela já não está lá."""
        for run in self.board.runs_of(agent_id):
            if line in run.lines:
                index = run.lines.index(line)
                del run.lines[index]
                return run, index
        return None

    @_guarded
    def send_now(self, agent_id: str, text: str) -> Outcome:
        """«Enviar já»: tira um pedido da fila da run em curso e o direciona. Fora da fila, não faz nada."""
        active = self.board.active(agent_id)
        line = None
        if active is not None and active.status == "running" and text in active.pending_followups:
            waiting = self._waiting_lines(agent_id, active.pending_followups)
            line = next((entry for entry in waiting if entry.text == text), None)
        if active is None or line is None:
            return _json(200, {"sent": False})
        if agent_id in self._inflight:
            return _text(409, SENDING)
        if agent_id in self._cancelling:
            return _text(409, CANCELLING)
        position = active.pending_followups.index(text)
        del active.pending_followups[position]
        taken = self._take_line(agent_id, line)
        self._inflight.add(agent_id)
        try:
            outcome = self._steer(agent_id, active, text)
            current = self.board.active(agent_id) or active
            if outcome.status >= 400:
                # Não entrou: o pedido volta à fila, ou fica descartado se a run foi cancelada na espera.
                if taken is not None:
                    taken[0].lines.insert(taken[1], line)
                if agent_id in self._cancelling or current.status == "cancelled":
                    line.state = "dropped"
                else:
                    current.pending_followups.insert(position, text)
            elif text in current.pending_followups:
                # O SDK pediu para esperar a run acabar: «já» ainda é o primeiro da fila.
                current.pending_followups.remove(text)
                current.pending_followups.insert(0, text)
            if current.status != "running":
                # A run acabou durante a chamada, e o flush dela deixou a fila por causa do `_inflight`.
                self._flush_followups(current, marked=True)
        finally:
            self._inflight.discard(agent_id)
        self.changes.bump()
        self.on_lines(agent_id)
        return outcome

    def _flush_followups(self, finished: LocalRun, marked: bool = False) -> None:
        """Depois que a run acaba, manda o que o SDK pediu como follow-up.

        `marked`: o chamador (o `send` do steer) já marcou o agente em `_inflight`. Fora isso, a espera pelo SDK
        marca o agente aqui, para um `send` do usuário não abrir outra run ao mesmo tempo.
        """
        pending = [item for item in finished.pending_followups if item.strip()]
        finished.pending_followups = []
        if not pending:
            return
        agent_id = finished.agent_id
        if not self.board.knows(agent_id):
            # A conversa saiu do quadro (conta apagada, aba de rascunho): não se recria.
            return
        active = self.board.active(agent_id)
        if active is not None and active is not finished and active.status == "running":
            # Outra run já assumiu o agente: a fila segue com ela e sai quando ela acabar.
            active.pending_followups = pending + active.pending_followups
            return
        if not marked and agent_id in self._inflight:
            # Um envio do usuário está em curso: ele adota a fila (`_carry`) ao abrir a run.
            finished.pending_followups = pending
            return
        text = pending[0]
        rest = pending[1:]
        prepared, blocked = self._prepare_model()
        if blocked:
            self._error = NOTICE_EMPTY
            return
        if not marked:
            self._inflight.add(agent_id)
        try:
            run_id = self._continue(agent_id, text, prepared, finished)
        except AgentGone:
            self._error = "O agente salvo não foi encontrado."
            return
        except Exception as exc:
            self._error = explain(exc)
            return
        finally:
            if not marked:
                self._inflight.discard(agent_id)
        if not self.board.knows(agent_id):
            return
        sent = next((line for line in self._waiting_lines(agent_id, pending) if line.text == text), None)
        item = self.board.record(agent_id, run_id, "running", finished.folder)
        _carry(finished, item)
        item.pending_followups = rest + item.pending_followups
        # A linha do usuário já entrou no fio. A que saiu da fila vira mensagem comum, na run que a atende.
        if sent is not None and self._take_line(agent_id, sent) is not None:
            sent.state = ""
            sent.extra.pop("followup", None)
            item.lines.append(sent)
        self.changes.bump()

    def _continue(self, agent_id: str, prompt: str, model: object, owned: LocalRun | None) -> str:
        expanded = self._for_agent(prompt)
        if self._should_resume(agent_id):
            key = self.read_key() or ""
            cwd, dirs = self._resume_roots(owned)
            request = RunRequest(key, cwd, expanded, dirs)
            request.model = model
            request.account = (owned.account if owned is not None else "") or self._scope.account
            request.agent_id = agent_id
            request.mode = self._sdk_mode(owned.mode if owned is not None else "Agente")
            with self._io():
                return self.port.resume(request)  # type: ignore[attr-defined]
        mode = self._sdk_mode(owned.mode if owned is not None else "Agente") or "agent"
        sender = self.port.send  # type: ignore[attr-defined]
        try:
            accepted = inspect.signature(sender).parameters
        except (TypeError, ValueError):
            accepted = {}
        # Só a porta que declara `mode` o recebe.
        extra: dict[str, object] = {"mode": mode} if "mode" in accepted else {}
        with self._io():
            return sender(agent_id, expanded, **extra)

    def _resume_roots(self, owned: LocalRun | None) -> tuple[str, tuple[str, ...]]:
        """A conversa volta no `cwd` em que nasceu: o armazém do agente é escopado por ele."""
        if owned is not None and owned.cwd:
            dirs = tuple(item for item in owned.dirs if item != owned.cwd and self.is_dir(item))
            return owned.cwd, dirs
        return self._effective_roots()

    def _should_resume(self, agent_id: str) -> bool:
        if getattr(self.port, "resume", None) is None:
            return False
        live = getattr(self.port, "live", None)
        if live is None:
            return False
        return not live(agent_id)

    def _prepare_model(self, wanted: object | None = None, sources: dict[str, object] | None = None) -> tuple[object, bool]:
        """`wanted` vem do celular (chat novo) ou da conversa; sem ele, a escolha do espaço.

        `sources` traz a escolha gravada, a lista e o consumo já lidos fora da trava (`_read_sources`).
        """
        if wanted is not None:
            choice = wanted
        elif self._model_override is not None:
            choice = self._model_override
        else:
            choice = sources["stored"] if sources is not None else self.read_model()
        # Fora do documento (enviar, chat novo) vale a última leitura da lista e do consumo: a lista
        # pode ir à rede, e aqui a trava está presa. A escolha gravada é um arquivo pequeno e segue lida na hora.
        known = sources if sources is not None else self._known_sources()
        if known is not None:
            period, models = known["period"], known["models"]
        else:
            period, models = self.read_period(), None
        model, notice, blocked = decide_model(choice, period, self._composer_id(models))  # type: ignore[arg-type]
        if notice == NOTICE_LIMIT and not self.notice_hidden:
            self.notice = notice
        elif notice == NOTICE_EMPTY:
            self.notice = notice
        return model, blocked

    def _composer_id(self, models: list[object] | None = None) -> str:
        for model in (models if models is not None else self.read_models()) or []:
            ident = getattr(model, "id", "")
            name = getattr(model, "display_name", "")
            if isinstance(ident, str) and is_composer(ident):
                return ident
            if isinstance(name, str) and name.lower().startswith("composer"):
                return ident if isinstance(ident, str) and ident else name
        return self.composer_fallback

    def _notice(self, blocked: bool) -> dict[str, str] | None:
        if self.notice_hidden and not blocked:
            return None
        if self.notice == NOTICE_EMPTY or blocked:
            return {"text": NOTICE_EMPTY, "href": ACCOUNT_URL, "link": "Abrir a conta"}
        if self.notice == NOTICE_LIMIT and not self.notice_hidden:
            return {"text": NOTICE_LIMIT, "href": SPENDING_URL, "link": "Mais uso"}
        return None

    def _set_focus(self, key: tuple[str, str], agent_id: str) -> None:
        """Muda a conversa em foco; vazio é nenhuma."""
        if agent_id:
            self._focus[key] = agent_id
        else:
            self._focus.pop(key, None)

    def _focused(self, items: list[LocalRun] | None = None) -> LocalRun | None:
        folder, account = self._key()
        if items is None:
            items = [
                item
                for item in self.board.listed()
                if item.folder == folder and item.account == account
            ]
        focus_id = self._focus.get((folder, account), "")
        found = next((item for item in items if item.agent_id == focus_id and item.tab_open), None)
        if found is not None:
            return found
        opened = [item for item in items if item.tab_open]
        if not opened:
            return None
        self._set_focus((folder, account), opened[-1].agent_id)
        return opened[-1]

    def _new_tab(self) -> None:
        folder, account = self._key()
        self._drafts += 1
        agent_id = f"draft-{self._drafts}"
        item = LocalRun(agent_id, agent_id, "idle", folder, account)
        item.title = "Novo chat"
        self.board.hold(item)
        self._set_focus((folder, account), agent_id)

    def _close_tab(self, agent_id: str) -> None:
        if agent_id.startswith("draft-"):
            self.board.drop_agent(agent_id)
        for item in self.board.listed():
            if item.agent_id == agent_id:
                item.tab_open = False
        folder, account = self._key()
        if self._focus.get((folder, account)) == agent_id:
            self._set_focus((folder, account), "")

    def _reopen(self, agent_id: str) -> None:
        folder, account = self._key()
        for item in self.board.listed():
            if item.agent_id == agent_id and item.folder == folder and item.account == account:
                item.tab_open = True
                self._set_focus((folder, account), agent_id)

    def _select_tab(self, agent_id: str) -> None:
        folder, account = self._key()
        if any(item.agent_id == agent_id and item.tab_open for item in self.board.listed()):
            self._set_focus((folder, account), agent_id)

    def _set_mode(self, mode: str) -> None:
        names = {name for name, _detail in MODES}
        if mode not in names:
            return
        item = self._focused()
        if item is not None:
            item.mode = mode

    def _set_model(self, model_id: str, params: object = None) -> None:
        known = self._known_sources()
        models = list(known["models"] if known is not None else self.read_models() or [])  # type: ignore[call-overload]
        if model_id == "auto" and any(getattr(model, "id", None) == AUTO_ROUTER for model in models):
            model_id = AUTO_ROUTER
        choice: object = merge_model_choice(model_id, params, models)
        period = known["period"] if known is not None else self.read_period()
        model, notice, blocked = decide_model(choice, period, self._composer_id(models))
        if notice == NOTICE_LIMIT:
            self.notice_hidden = False
            self.notice = notice
            choice = merge_model_choice(str(model_identity(model) or model), None, models)
        elif blocked:
            self.notice_hidden = False
            self.notice = NOTICE_EMPTY
        else:
            self.notice = None
            self.notice_hidden = False
        self._model_override = choice
        save = self.save_model
        if save is not None:
            save(choice)
        item = self._focused()
        if item is not None:
            item.model_id, item.model_params = _model_record(choice)

    def _set_param(self, param_id: str, value: str) -> None:
        if not param_id or not value:
            return
        prepared, _blocked = self._prepare_model()
        ident = model_identity(prepared) or "auto"
        current = choice_param_map(prepared)
        current[param_id] = value
        self._set_model(ident, [{"id": key, "value": val} for key, val in current.items()])

    def _editor_summarize(self) -> None:
        """`/summarize`, `/compact` e a ação `summarize`: resume a conversa em foco, sem mensagem do usuário."""
        focus = self._focused()
        if focus is None or focus.agent_id.startswith("draft-"):
            # Aba nova: nada a resumir, e o texto nunca vira uma conversa.
            return
        self._keep(self.summarize(focus.agent_id))

    def _editor_edit(self, action: dict[str, object]) -> None:
        """A ação `edit {line, original, text}` da conversa em foco (ou de `agent`, se vier)."""
        focus = self._focused()
        agent = action.get("agent")
        agent_id = agent if isinstance(agent, str) and agent else (focus.agent_id if focus is not None else "")
        if not agent_id:
            return
        outcome = self.edit(agent_id, action.get("line"), str(action.get("original") or ""), str(action.get("text") or ""))
        if outcome.status == 409:
            # Recusa por regra (run em curso, fio mudou): aviso, sem apagar o que a pessoa digitou.
            self._refused = outcome.body
        else:
            self._keep(outcome)

    def _editor_send(self, text: str, delivery: str = "steer") -> None:
        if text.strip() in SUMMARY_COMMANDS:
            self._editor_summarize()
            return
        parsed = interpret(text)
        if parsed is not None:
            self._worktree_command(parsed[0], parsed[1])
            return
        folder, account = self._key()
        focus = self._focused()
        mode = (delivery or "steer").strip().lower()
        if focus is None or focus.agent_id.startswith("draft-"):
            outcome = self.create(folder, text)
            self._keep(outcome)
            if outcome.status == 201 and focus is not None and focus.agent_id.startswith("draft-"):
                self.board.drop_agent(focus.agent_id)
            return
        if mode == "parallel":
            active = self.board.active(focus.agent_id)
            if active is not None and active.status == "running":
                outcome = self.create(folder, text)
                self._keep(outcome)
                return
        outcome = self.send(focus.agent_id, text, delivery=mode)
        self._keep(outcome)

    def _dismiss_error(self) -> None:
        """O X do aviso de erro: marca a última linha de erro da conversa em foco como dispensada. Grava com a conversa."""
        focus = self._focused()
        if focus is None:
            return
        for line in reversed(self.board.thread(focus.agent_id)):
            if line.kind == "status" and line.state == "error":
                line.extra["dismissed"] = True
                return

    def _retry(self) -> None:
        """«Tentar de novo»: manda outra vez o último pedido da conversa em foco. O turno que falhou fica no fio."""
        focus = self._focused()
        if focus is None or focus.agent_id.startswith("draft-"):
            return
        # A linha `user` sem marca guarda o texto digitado, antes de `_for_agent` expandir comando e skill.
        prompt = next(
            (line.text for line in reversed(self.board.thread(focus.agent_id)) if line.kind == "user" and line.state == ""),
            "",
        )
        if not prompt.strip():
            return
        self._keep(self.send(focus.agent_id, prompt))

    def _editor_stop(self) -> None:
        focus = self._focused()
        if focus is None:
            return
        active = self.board.active(focus.agent_id)
        if active is None:
            return
        outcome = self.cancel(focus.agent_id, active.run_id)
        self._keep(outcome)

    def _terminal_query(self, item: LocalRun) -> tuple[list[tuple[str, str]], list[str]]:
        """Os comandos da conversa que já voltaram, como `(call, comando)`, e os em curso."""
        lines = self.board.thread(item.agent_id)
        current = self.board.active(item.agent_id)
        running = current is not None and current.status == "running"
        live = {id(line) for line in live_tools(lines, "shell")} if running else set()
        done: list[tuple[str, str]] = []
        busy: list[str] = []
        for line in lines:
            if line.kind != "tool" or line.name != "shell":
                continue
            call, command = line.extra.get("call"), line.extra.get("command")
            if not isinstance(call, str) or not isinstance(command, str):
                continue
            if id(line) in live:
                busy.append(command)
            else:
                done.append((call, command))
        return done, busy

    def _background(self, item: LocalRun) -> list[terminals.Background]:
        """Os processos em segundo plano da conversa. Chamado com a trava; a leitura de `/proc` corre sem ela."""
        host_of = getattr(self.port, "terminal_host", None)
        if not callable(host_of):
            return []
        done, busy = self._terminal_query(item)
        if not done:
            return []
        key = (item.agent_id, tuple(done), tuple(busy))
        now = self.clock()
        cached = self._terminals
        if cached is not None and cached[0] == key and now - cached[1] < TERMINALS_TTL:
            return cached[2]
        account, cwd = item.account, item.cwd
        with self._io():
            found = terminals.background(host_of(account, cwd), done, busy)
        self._terminals = (key, now, found)
        return found

    def _stop_terminal(self, ident: str) -> None:
        """«Parar» de um terminal. Em curso: para a run. Em segundo plano: encerra só o processo dele."""
        focus = self._focused()
        if focus is None:
            return
        if ident.startswith("run:"):
            current = self.board.active(focus.agent_id)
            live = live_tools(self.board.thread(focus.agent_id), "shell")
            if current is not None and current.status == "running" and any(
                line.extra.get("call") == ident[4:] for line in live
            ):
                self._editor_stop()
            else:
                self._refused = TERMINAL_GONE
            return
        host_of = getattr(self.port, "terminal_host", None)
        done, busy = self._terminal_query(focus)
        stopped = False
        if callable(host_of) and done:
            account, cwd = focus.account, focus.cwd

            def forced() -> None:
                self._terminals = None
                self.changes.bump()

            with self._io():
                # Lido de novo: o id vale só para um processo que ainda é dessa conversa.
                host = host_of(account, cwd)
                target = next((item for item in terminals.background(host, done, busy) if item.id == ident), None)
                stopped = target is not None and terminals.kill(host, target, done=forced)
        self._terminals = None
        if not stopped:
            self._refused = TERMINAL_GONE

    def _editor_send_now(self, text: str) -> None:
        focus = self._focused()
        if focus is None:
            return
        self._keep(self.send_now(focus.agent_id, text))

    def _answer(self, option: str, other: str, answers: list[str] | None = None) -> None:
        focus = self._focused()
        if focus is None:
            return
        pending = self.questions.pending(focus.agent_id)
        if pending is not None:
            given = [item.strip() for item in answers] if answers else []
            if not given:
                single = other.strip() if option == "outro" else option.strip()
                given = [single] if single else []
            if not given or not any(given):
                return
            while len(given) < len(pending.items):
                given.append("")
            self.questions.answer(focus.agent_id, given)
            self._record_question(focus.agent_id, pending.title, pending.items, given, "answered")
            return
        chosen = other.strip() if option == "outro" else option.strip()
        if not chosen:
            return
        if focus.status == "running":
            self._keep(self.send(focus.agent_id, chosen))
            self._mark_question(focus.agent_id, chosen)
            return
        target = next(
            (item for item in self.board.listed() if item.agent_id == focus.agent_id),
            focus,
        )
        target.lines.append(RunLine("user", text=chosen))
        self._mark_question(focus.agent_id, chosen)

    def _mark_question(self, agent_id: str, chosen: str) -> None:
        for line in self.board.thread(agent_id):
            if line.kind == "question" and line.state not in {"answered", "skipped"}:
                line.state = "answered"
                line.extra["chosen"] = chosen
                break

    def _record_question(
        self,
        agent_id: str,
        title: str,
        items: list[dict[str, object]],
        answers: list[str],
        state: str,
        phone: bool = False,
    ) -> None:
        target = self.board.active(agent_id) or next(
            (item for item in self.board.listed() if item.agent_id == agent_id), None
        )
        if target is None:
            return
        first = str(items[0].get("prompt") or "") if items else ""
        target.lines.append(
            RunLine(
                "question",
                text=title or first,
                state=state,
                extra={"items": items, "answers": answers, **({"phone": True} if phone else {})},
            )
        )

    def _build(self) -> None:
        """Construir: a conversa passa para Agente e a run executa o plano."""
        focus = self._focused()
        if focus is None or focus.agent_id.startswith("draft-"):
            return
        for line in reversed(self.board.thread(focus.agent_id)):
            if line.kind == "plan":
                line.state = "built"
                break
        focus.mode = "Agente"
        for item in self.board.listed():
            if item.agent_id == focus.agent_id:
                item.mode = "Agente"
        self._keep(self.send(focus.agent_id, BUILD_PROMPT))

    def _skip_question(self) -> None:
        focus = self._focused()
        if focus is None:
            return
        pending = self.questions.skip(focus.agent_id)
        if pending is not None:
            self._record_question(focus.agent_id, pending.title, pending.items, [], "skipped")
            return
        for line in self.board.thread(focus.agent_id):
            if line.kind == "question" and line.state not in {"answered", "skipped"}:
                line.state = "skipped"
                break

    def _keep(self, outcome: Outcome) -> None:
        if outcome.body == REFUSED:
            self._refused = REFUSED
        elif outcome.status >= 400:
            self._error = outcome.body

    def _next_mode(self) -> str:
        focus = self._focused()
        if focus is None:
            return "Agente"
        return focus.mode or "Agente"

    def _sdk_mode(self, mode: str) -> str:
        if mode == "Plan":
            return "plan"
        return ""

    def _worktree_command(self, command: str, rest: str) -> None:
        roots = self._root_paths()
        trees = self.worktrees
        if not roots or trees is None:
            self._note_worktree("A pasta escolhida não tem checkout.")
            return
        hint, follow = _worktree_hint(rest)
        if command == "/worktree":
            if trees.ambiguous(roots, hint):
                self._note_worktree(AMBIGUOUS)
                return
            if not trees.discover(roots):
                self._note_worktree("Nenhum repositório git nesta pasta nem nas subpastas.")
                return
            repo = trees.pick_repo(roots, hint)
            if hint and repo is None:
                self._note_worktree("Não achou esse repositório nesta pasta.")
                return
            checkout = trees.open_for_chat(roots, hint)
            if not checkout:
                self._note_worktree("Não criou o checkout.")
                return
            self._checkout[str(repo) if repo is not None else roots[0]] = checkout
            self._note_worktree("A conversa continua no checkout. A pasta principal permanece intocada.")
            if follow:
                self._editor_send(follow)
            return
        if command == "/apply-worktree":
            checkout = hint or self._last_checkout()
            if not checkout and trees.rows(roots):
                checkout = trees.rows(roots)[-1]["path"]
            if not trees.apply_to_main(roots, checkout):
                self._note_worktree("Não há checkout para trazer.")
                return
            self._note_worktree("As alterações entraram na pasta principal.")
            return
        if command == "/delete-worktree":
            checkout = hint or self._last_checkout()
            if not checkout and trees.rows(roots):
                checkout = trees.rows(roots)[-1]["path"]
            if not trees.delete(roots, checkout):
                self._note_worktree("Não há checkout para remover.")
                return
            self._checkout = {repo: path for repo, path in self._checkout.items() if path != checkout}
            self._note_worktree("O checkout foi removido.")
            return
        if trees.ambiguous(roots, hint):
            self._note_worktree(AMBIGUOUS)
            return
        models = []
        for model in self.read_models() or []:
            ident = getattr(model, "id", "")
            if isinstance(ident, str):
                models.append(ident)
        made = trees.best_of_n(roots, models, hint)
        self._note_worktree(f"Cada modelo ficou com um checkout. {len(made)} no total.")

    def _last_checkout(self) -> str:
        return next(reversed(self._checkout.values()), "") if self._checkout else ""

    def _note_worktree(self, text: str) -> None:
        focus = self._focused()
        if focus is None:
            self._new_tab()
            focus = self._focused()
        if focus is None:
            return
        focus.lines.append(RunLine("assistant", text=text))

    def _path_of(self, agent_id: str) -> str:
        """O `cwd` da conversa; sem ele, a raiz principal efetiva do espaço."""
        owned = next((item for item in self.board.listed() if item.agent_id == agent_id), None)
        if owned is not None and owned.cwd:
            return owned.cwd
        return self._effective_roots()[0]

    def _slash_items(self, folder_name: str, sources: dict[str, object] | None = None) -> list[dict[str, str]]:
        """O menu `/`. Com `sources`, os comandos e as skills vêm da leitura feita fora da trava."""
        items: list[dict[str, str]] = []
        seen: set[str] = set()
        for name, description in BUILTIN_SLASH:
            items.append({"name": name, "description": description, "kind": "builtin"})
            seen.add(name)
        # O builtin vence o comando de pasta de mesmo nome: `/compact` também é interceptado no compositor.
        seen.update(SUMMARY_COMMANDS)
        items.append({"name": SUMMARY_ITEM[0], "description": SUMMARY_ITEM[1], "kind": "builtin"})
        main = self._space_main(folder_name)
        if sources is not None:
            commands: list[tuple[str, str]] = list(sources["commands"]) if main is not None else []  # type: ignore[call-overload]
            skills: list[dict[str, str]] = list(sources["skills"])  # type: ignore[call-overload]
        else:
            commands = (
                [(item.name, item.label) for item in listed_commands(self._root_paths())]
                if main is not None and self.is_dir(main.path)
                else []
            )
            skills = self.skills_for() if callable(self.skills_for) else []
        for name, label in commands:
            if name in seen:
                continue
            items.append({"name": name, "description": label, "kind": "command"})
            seen.add(name)
        for skill in sorted(skills, key=lambda item: str(item.get("name") or "")):
            name = str(skill.get("name") or "").strip()
            if not name:
                continue
            token = name if name.startswith("/") else f"/{name}"
            if token in seen:
                continue
            items.append(
                {
                    "name": token,
                    "description": str(skill.get("summary") or ""),
                    "kind": "skill",
                }
            )
            seen.add(token)
        return items

    def _for_agent(self, prompt: str) -> str:
        stripped = prompt.strip()
        roots = self._root_paths()
        if not roots:
            return stripped
        expanded = expand_command(roots, prompt)
        if expanded != stripped:
            return expanded
        if not stripped.startswith("/"):
            return stripped
        token, _, extra = stripped.partition(" ")
        skill_name = token[1:]
        body = self.read_skill(skill_name) if callable(self.read_skill) else None
        if not body:
            return stripped
        if extra.strip() == "":
            return body
        return f"{body}\n\n{extra.strip()}"


def _same(old: object, new: tuple[object, ...]) -> bool:
    return all(before is now for before, now in zip(old, new))  # type: ignore[call-overload]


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


def _line_index(raw: object) -> int | None:
    """O índice de linha que o webview manda: inteiro (ou texto de dígitos); qualquer outra coisa não vale."""
    if isinstance(raw, bool):
        return None
    if isinstance(raw, int):
        return raw
    if isinstance(raw, str) and raw.strip().isdigit():
        return int(raw.strip())
    return None


def _without_shared(text: str, prompt: str) -> str:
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


def _run_error(lines: list[RunLine], status: str) -> dict[str, str] | None:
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


def _model_record(choice: object) -> tuple[str, tuple[tuple[str, str], ...]]:
    """O modelo que a conversa grava: id (ou `auto`) e os pontos."""
    ident = model_identity(choice)
    if ident is None:
        return "auto", ()
    return ident, tuple(choice_param_map(choice).items())


def _conversation_model(owned: LocalRun | None) -> object | None:
    """O modelo gravado na conversa; `None` quando ela não gravou, e vale a escolha do espaço."""
    if owned is None or not owned.model_id:
        return None
    if owned.model_id == "auto":
        return "auto"
    choice: dict[str, object] = {"id": owned.model_id}
    if owned.model_params:
        choice["params"] = [{"id": key, "value": value} for key, value in owned.model_params]
    return choice


def _carry(owned: LocalRun, item: LocalRun) -> None:
    """A run seguinte do mesmo agente herda a conversa: conta, modo, título, aba, modelo e raízes."""
    item.account = owned.account
    item.mode = owned.mode
    item.title = owned.title
    item.tab_open = owned.tab_open
    item.model_id = owned.model_id
    item.model_params = owned.model_params
    item.cwd = owned.cwd
    item.dirs = owned.dirs
    # A fila que ficou com a run anterior (devolvida por um flush que achou o agente ocupado) segue com a nova.
    item.pending_followups = owned.pending_followups + item.pending_followups
    owned.pending_followups = []
