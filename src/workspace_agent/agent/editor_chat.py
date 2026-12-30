"""O chat do editor: o documento, as ações, os worktrees e os terminais."""

from __future__ import annotations

from pathlib import Path

from workspace_agent.agent import terminals
from workspace_agent.agent.chat import (
    EMPTY,
    MODES,
    PLACEHOLDER,
    SEARCH,
    ThreadSnapshots,
    chip_label,
    context_usage,
    last_summary,
    model_identity,
    model_rows,
    thread_view,
)
from workspace_agent.agent.chat_tabs import ChatTabs
from workspace_agent.agent.commands import listed_commands
from workspace_agent.agent.context_sources import ContextSources
from workspace_agent.agent.conversations import Conversations
from workspace_agent.agent.model_choice import ModelChoice
from workspace_agent.agent.rewrite import Rewriter
from workspace_agent.agent.run_questions import RunQuestions
from workspace_agent.agent.run_roots import RunRoots
from workspace_agent.agent.run_state import RunState
from workspace_agent.agent.transcript import run_error, terminal_rows
from workspace_agent.agent.worktrees import AMBIGUOUS, interpret
from workspace_agent.core.domain import LocalRun, RunLine, live_tools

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
TERMINAL_GONE = "Esse terminal já terminou."
# Por quanto tempo, em segundos, a busca de processos em segundo plano vale.
TERMINALS_TTL = 1.0


def _worktree_hint(rest: str) -> tuple[str, str]:
    cleaned = rest.strip()
    if not cleaned:
        return "", ""
    first, _, follow = cleaned.partition(" ")
    return first.strip(), follow.strip()


class EditorChat:
    """O chat do editor: o documento, as ações, os worktrees e os terminais."""

    def __init__(
        self,
        state: RunState,
        roots: RunRoots,
        sources: ContextSources,
        tabs: ChatTabs,
        model: ModelChoice,
        asking: RunQuestions,
        conversations: Conversations,
        rewriter: Rewriter,
    ) -> None:
        self.state = state
        self.roots = roots
        self.sources = sources
        self.tabs = tabs
        self.model = model
        self.asking = asking
        self.conversations = conversations
        self.rewriter = rewriter
        self.worktrees = None
        # A última busca de processos em segundo plano: (chave, quando, achados).
        self._terminals: tuple[tuple[object, ...], float, list[terminals.Background]] | None = None
        self.image_base = ""
        self.image_query = ""
        self._images: list[str] = []
        self.snapshots = ThreadSnapshots()

    def document(
        self, sources: dict[str, object], context: tuple[str, dict[str, object] | None]
    ) -> dict[str, object]:
        self.tabs.ensure()
        folder, account = self.roots.key()
        items = [
            item
            for item in self.state.board.listed()
            if item.folder == folder and item.account == account
        ]
        focus = self.tabs.focused(items)
        if focus is not None:
            active = self.state.board.active(focus.agent_id)
            if active is not None and active.status == "running":
                self.conversations.take(active.agent_id, active.run_id)
                focus = self.tabs.focused()
        # Depois do pull, para o comando que acabou de voltar já entrar. A leitura de `/proc` solta a trava.
        background: list[terminals.Background] = []
        if focus is not None:
            scanned = focus.agent_id
            background = self._background(focus)
            focus = self.tabs.focused()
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
        lines = self.state.board.thread(focus.agent_id) if focus is not None else []
        status = focus.status if focus is not None else "idle"
        if focus is not None:
            current = self.state.board.active(focus.agent_id)
            if current is not None:
                status = current.status
        pending = self.asking.questions.pending(focus.agent_id) if focus is not None else None
        slash = self.slash_items(folder, sources)
        waiting: list[RunLine] = []
        if focus is not None:
            current = self.state.board.active(focus.agent_id)
            if current is not None and current.status == "running":
                waiting = self.conversations.waiting_lines(focus.agent_id, current.pending_followups)
        view = thread_view(
            lines,
            status,
            pending={"title": pending.title, "items": pending.items} if pending is not None else None,
            image_url=self._image_url,
            commands=frozenset(item["name"] for item in slash).union(SUMMARY_COMMANDS),
            waiting=waiting,
        )
        models = list(sources["models"])  # type: ignore[call-overload]
        prepared, blocked = self.model.prepare(sources=sources)
        notice = self.model.shown_notice(blocked)
        bits: dict[str, object] = sources["bits"]  # type: ignore[assignment]
        # Sem mensagem do usuário não há consumo a marcar (as skills e as regras sozinhas não contam como uso).
        started = any(line.kind == "user" for line in lines)
        # O número do SDK é de uma run: não vale para outro chat, nem depois de um resumo encolher a conversa.
        run_id, real = context
        if focus is None or run_id != (self.state.board.active(focus.agent_id) or focus).run_id:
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
            "terminals": terminal_rows(lines, status, background),
            "threadHtml": view["html"],
            "sendLabel": view["sendLabel"],
            "working": status == "running",
            "asking": pending is not None,
            "summarizing": focus is not None and focus.agent_id in self.state.summarizing,
            "runError": run_error(lines, status),
            "notice": notice,
            "refused": self.tabs.refused,
            "error": self.tabs.error,
        }
        blocks = view["blocks"]
        document["rev"] = self.snapshots.update(document["focused"], blocks, document)  # type: ignore[arg-type]
        document["blocks"] = blocks
        return document

    def act(self, action: dict[str, object]) -> None:
        self.tabs.refused = ""
        self.tabs.error = ""
        kind = action.get("action")
        if kind == "new":
            self.tabs.new()
        elif kind == "close":
            self.tabs.close(str(action.get("id") or ""))
        elif kind == "open":
            self.tabs.reopen(str(action.get("id") or ""))
        elif kind == "select":
            self.tabs.select(str(action.get("id") or ""))
        elif kind == "mode":
            self.tabs.set_mode(str(action.get("mode") or ""))
        elif kind == "model":
            self.model.choose(str(action.get("id") or "auto"), action.get("params"))
        elif kind == "param":
            self.model.set_param(str(action.get("id") or ""), str(action.get("value") or ""))
        elif kind == "dismiss":
            self.model.notice_hidden = True
        elif kind == "dismissError":
            self.tabs.dismiss_error()
        elif kind == "retry":
            self._retry()
        elif kind == "send":
            self._send(
                str(action.get("text") or ""),
                str(action.get("delivery") or "steer"),
            )
        elif kind == "stop":
            self._stop()
        elif kind == "stopTerminal":
            self._stop_terminal(str(action.get("id") or ""))
        elif kind == "sendNow":
            self._send_now(str(action.get("text") or ""))
        elif kind == "answer":
            raw = action.get("answers")
            answers = [str(item) for item in raw] if isinstance(raw, list) else None
            self._answer(str(action.get("option") or ""), str(action.get("other") or ""), answers)
        elif kind == "skip":
            self._skip_question()
        elif kind == "build":
            self._build()
        elif kind == "summarize":
            self._summarize()
        elif kind == "edit":
            self._edit(action)
        self.state.changes.bump()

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

    def _summarize(self) -> None:
        """`/summarize`, `/compact` e a ação `summarize`: resume a conversa em foco, sem mensagem do usuário."""
        focus = self.tabs.focused()
        if focus is None or focus.agent_id.startswith("draft-"):
            # Aba nova: nada a resumir, e o texto nunca vira uma conversa.
            return
        self.tabs.keep(self.rewriter.summarize(focus.agent_id))

    def _edit(self, action: dict[str, object]) -> None:
        """A ação `edit {line, original, text}` da conversa em foco (ou de `agent`, se vier)."""
        focus = self.tabs.focused()
        agent = action.get("agent")
        agent_id = agent if isinstance(agent, str) and agent else (focus.agent_id if focus is not None else "")
        if not agent_id:
            return
        outcome = self.rewriter.edit(agent_id, action.get("line"), str(action.get("original") or ""), str(action.get("text") or ""))
        if outcome.status == 409:
            # Recusa por regra (run em curso, fio mudou): aviso, sem apagar o que a pessoa digitou.
            self.tabs.refused = outcome.body
        else:
            self.tabs.keep(outcome)

    def _send(self, text: str, delivery: str = "steer") -> None:
        if text.strip() in SUMMARY_COMMANDS:
            self._summarize()
            return
        parsed = interpret(text)
        if parsed is not None:
            self._worktree_command(parsed[0], parsed[1])
            return
        folder, account = self.roots.key()
        focus = self.tabs.focused()
        mode = (delivery or "steer").strip().lower()
        if focus is None or focus.agent_id.startswith("draft-"):
            outcome = self.conversations.create(folder, text)
            self.tabs.keep(outcome)
            if outcome.status == 201 and focus is not None and focus.agent_id.startswith("draft-"):
                self.state.board.drop_agent(focus.agent_id)
            return
        if mode == "parallel":
            active = self.state.board.active(focus.agent_id)
            if active is not None and active.status == "running":
                outcome = self.conversations.create(folder, text)
                self.tabs.keep(outcome)
                return
        outcome = self.conversations.send(focus.agent_id, text, delivery=mode)
        self.tabs.keep(outcome)

    def _retry(self) -> None:
        """«Tentar de novo»: manda outra vez o último pedido da conversa em foco. O turno que falhou fica no fio."""
        focus = self.tabs.focused()
        if focus is None or focus.agent_id.startswith("draft-"):
            return
        # A linha `user` sem marca guarda o texto digitado, antes de `conversations.for_agent` expandir comando e skill.
        prompt = next(
            (line.text for line in reversed(self.state.board.thread(focus.agent_id)) if line.kind == "user" and line.state == ""),
            "",
        )
        if not prompt.strip():
            return
        self.tabs.keep(self.conversations.send(focus.agent_id, prompt))

    def _stop(self) -> None:
        focus = self.tabs.focused()
        if focus is None:
            return
        active = self.state.board.active(focus.agent_id)
        if active is None:
            return
        outcome = self.conversations.cancel(focus.agent_id, active.run_id)
        self.tabs.keep(outcome)

    def _terminal_query(self, item: LocalRun) -> tuple[list[tuple[str, str]], list[str]]:
        """Os comandos da conversa que já voltaram, como `(call, comando)`, e os em curso."""
        lines = self.state.board.thread(item.agent_id)
        current = self.state.board.active(item.agent_id)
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
        host_of = getattr(self.state.port, "terminal_host", None)
        if not callable(host_of):
            return []
        done, busy = self._terminal_query(item)
        if not done:
            return []
        key = (item.agent_id, tuple(done), tuple(busy))
        now = self.sources.clock()
        cached = self._terminals
        if cached is not None and cached[0] == key and now - cached[1] < TERMINALS_TTL:
            return cached[2]
        account, cwd = item.account, item.cwd
        with self.state.io():
            found = terminals.background(host_of(account, cwd), done, busy)
        self._terminals = (key, now, found)
        return found

    def _stop_terminal(self, ident: str) -> None:
        """«Parar» de um terminal. Em curso: para a run. Em segundo plano: encerra só o processo dele."""
        focus = self.tabs.focused()
        if focus is None:
            return
        if ident.startswith("run:"):
            current = self.state.board.active(focus.agent_id)
            live = live_tools(self.state.board.thread(focus.agent_id), "shell")
            if current is not None and current.status == "running" and any(
                line.extra.get("call") == ident[4:] for line in live
            ):
                self._stop()
            else:
                self.tabs.refused = TERMINAL_GONE
            return
        host_of = getattr(self.state.port, "terminal_host", None)
        done, busy = self._terminal_query(focus)
        stopped = False
        if callable(host_of) and done:
            account, cwd = focus.account, focus.cwd

            def forced() -> None:
                self._terminals = None
                self.state.changes.bump()

            with self.state.io():
                # Lido de novo: o id vale só para um processo que ainda é dessa conversa.
                host = host_of(account, cwd)
                target = next((item for item in terminals.background(host, done, busy) if item.id == ident), None)
                stopped = target is not None and terminals.kill(host, target, done=forced)
        self._terminals = None
        if not stopped:
            self.tabs.refused = TERMINAL_GONE

    def _send_now(self, text: str) -> None:
        focus = self.tabs.focused()
        if focus is None:
            return
        self.tabs.keep(self.conversations.send_now(focus.agent_id, text))

    def _answer(self, option: str, other: str, answers: list[str] | None = None) -> None:
        focus = self.tabs.focused()
        if focus is None:
            return
        pending = self.asking.questions.pending(focus.agent_id)
        if pending is not None:
            given = [item.strip() for item in answers] if answers else []
            if not given:
                single = other.strip() if option == "outro" else option.strip()
                given = [single] if single else []
            if not given or not any(given):
                return
            while len(given) < len(pending.items):
                given.append("")
            self.asking.questions.answer(focus.agent_id, given)
            self.asking.record(focus.agent_id, pending.title, pending.items, given, "answered")
            return
        chosen = other.strip() if option == "outro" else option.strip()
        if not chosen:
            return
        if focus.status == "running":
            self.tabs.keep(self.conversations.send(focus.agent_id, chosen))
            self.asking.mark(focus.agent_id, chosen)
            return
        target = next(
            (item for item in self.state.board.listed() if item.agent_id == focus.agent_id),
            focus,
        )
        target.lines.append(RunLine("user", text=chosen))
        self.asking.mark(focus.agent_id, chosen)

    def _build(self) -> None:
        """Construir: a conversa passa para Agente e a run executa o plano."""
        focus = self.tabs.focused()
        if focus is None or focus.agent_id.startswith("draft-"):
            return
        for line in reversed(self.state.board.thread(focus.agent_id)):
            if line.kind == "plan":
                line.state = "built"
                break
        focus.mode = "Agente"
        for item in self.state.board.listed():
            if item.agent_id == focus.agent_id:
                item.mode = "Agente"
        self.tabs.keep(self.conversations.send(focus.agent_id, BUILD_PROMPT))

    def _skip_question(self) -> None:
        focus = self.tabs.focused()
        if focus is None:
            return
        pending = self.asking.questions.skip(focus.agent_id)
        if pending is not None:
            self.asking.record(focus.agent_id, pending.title, pending.items, [], "skipped")
            return
        for line in self.state.board.thread(focus.agent_id):
            if line.kind == "question" and line.state not in {"answered", "skipped"}:
                line.state = "skipped"
                break

    def _worktree_command(self, command: str, rest: str) -> None:
        roots = self.roots.paths()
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
            self.roots.checkouts[str(repo) if repo is not None else roots[0]] = checkout
            self._note_worktree("A conversa continua no checkout. A pasta principal permanece intocada.")
            if follow:
                self._send(follow)
            return
        if command == "/apply-worktree":
            checkout = hint or self.roots.last_checkout()
            if not checkout and trees.rows(roots):
                checkout = trees.rows(roots)[-1]["path"]
            if not trees.apply_to_main(roots, checkout):
                self._note_worktree("Não há checkout para trazer.")
                return
            self._note_worktree("As alterações entraram na pasta principal.")
            return
        if command == "/delete-worktree":
            checkout = hint or self.roots.last_checkout()
            if not checkout and trees.rows(roots):
                checkout = trees.rows(roots)[-1]["path"]
            if not trees.delete(roots, checkout):
                self._note_worktree("Não há checkout para remover.")
                return
            self.roots.checkouts = {repo: path for repo, path in self.roots.checkouts.items() if path != checkout}
            self._note_worktree("O checkout foi removido.")
            return
        if trees.ambiguous(roots, hint):
            self._note_worktree(AMBIGUOUS)
            return
        models = []
        for model in self.sources.read_models() or []:
            ident = getattr(model, "id", "")
            if isinstance(ident, str):
                models.append(ident)
        made = trees.best_of_n(roots, models, hint)
        self._note_worktree(f"Cada modelo ficou com um checkout. {len(made)} no total.")

    def _note_worktree(self, text: str) -> None:
        focus = self.tabs.focused()
        if focus is None:
            self.tabs.new()
            focus = self.tabs.focused()
        if focus is None:
            return
        focus.lines.append(RunLine("assistant", text=text))

    def slash_items(self, folder_name: str, sources: dict[str, object] | None = None) -> list[dict[str, str]]:
        """O menu `/`. Com `sources`, os comandos e as skills vêm da leitura feita fora da trava."""
        items: list[dict[str, str]] = []
        seen: set[str] = set()
        for name, description in BUILTIN_SLASH:
            items.append({"name": name, "description": description, "kind": "builtin"})
            seen.add(name)
        # O builtin vence o comando de pasta de mesmo nome: `/compact` também é interceptado no compositor.
        seen.update(SUMMARY_COMMANDS)
        items.append({"name": SUMMARY_ITEM[0], "description": SUMMARY_ITEM[1], "kind": "builtin"})
        main = self.roots.space_main(folder_name)
        if sources is not None:
            commands: list[tuple[str, str]] = list(sources["commands"]) if main is not None else []  # type: ignore[call-overload]
            skills: list[dict[str, str]] = list(sources["skills"])  # type: ignore[call-overload]
        else:
            commands = (
                [(item.name, item.label) for item in listed_commands(self.roots.paths())]
                if main is not None and self.roots.is_dir(main.path)
                else []
            )
            skills = self.sources.skills_for() if callable(self.sources.skills_for) else []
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
