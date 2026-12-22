"""Estado do processo, dos espaços e da lista de pastas, sem socket e sem disco."""

import re
import unicodedata
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import PurePath


class Process:
    def __init__(self) -> None:
        self._running = False

    def mark_up(self) -> None:
        self._running = True

    def mark_stopped(self) -> None:
        self._running = False

    @property
    def running(self) -> bool:
        return self._running


def mark_process_up(process: Process) -> None:
    process.mark_up()


class KeyRecord:
    def __init__(self, name: str, email: str | None) -> None:
        self.name = name
        self.email = email


class KeyGate:
    """Presença da chave, sem o segredo e sem rede."""

    def __init__(self, record: KeyRecord | None = None) -> None:
        self.record = record

    def allows_local_run(self) -> bool:
        return self.record is not None

    def remember(self, name: str, email: str | None) -> None:
        self.record = KeyRecord(name, email)

    def forget(self) -> None:
        self.record = None


class Folder:
    def __init__(self, name: str, path: str) -> None:
        self.name = name
        self.path = path

    def __eq__(self, other: object) -> bool:
        return isinstance(other, Folder) and other.name == self.name and other.path == self.path


class Catalog:
    def __init__(self, folders: tuple[Folder, ...] = (), chosen: str | None = None) -> None:
        self._folders = list(folders)
        self.chosen = chosen if isinstance(chosen, str) and chosen.strip() else None

    def list(self) -> tuple[Folder, ...]:
        return tuple(self._folders)

    def add(self, name: str, path: str) -> str | None:
        cleaned = name.strip()
        if cleaned == "":
            return "empty_name"
        if any(item.name == cleaned for item in self._folders):
            return "duplicate_name"
        if not PurePath(path).is_absolute():
            return "relative_path"
        self._folders.append(Folder(cleaned, path))
        return None

    def select(self, name: str) -> str | None:
        cleaned = name.strip()
        if not any(item.name == cleaned for item in self._folders):
            return "missing_name"
        self.chosen = cleaned
        return None

    def remove(self, name: str) -> str | None:
        cleaned = name.strip()
        for index, item in enumerate(self._folders):
            if item.name == cleaned:
                del self._folders[index]
                if self.chosen == cleaned:
                    self.chosen = None
                return None
        return "missing_name"


# `claude-extension` vem aqui antes de qualquer leitor: sem ele `provider_from` leria a conta como `cursor`.
EXTENSION_PROVIDER = "claude-extension"
# Os provedores com que se cria conta e espaço.
PROVIDERS = ("cursor", EXTENSION_PROVIDER)
# Descontinuado (ADR-008), mas ainda reconhecido no que já está gravado: lido como `cursor`, a chave da Anthropic da
# conta antiga iria para `api.cursor.com`.
RETIRED_PROVIDERS = ("claude",)
# A frase do Início, do atalho e do celular para o que foi gravado com um provedor descontinuado.
RETIRED_NOTE = "O provedor Claude foi descontinuado. Crie um espaço com a Extensão do Claude."
DEFAULT_PROVIDER = "cursor"
# O id de agente de uma sessão da extensão do Claude, lida do disco, começa assim.
EXTENSION_AGENT_PREFIX = "ext-"


def is_extension(provider: str) -> bool:
    """O espaço (ou a conta) é do método «Extensão do Claude»: sem chave, sem porta de run."""
    return provider == EXTENSION_PROVIDER


def is_retired(provider: str) -> bool:
    """O espaço (ou a conta) é de um provedor descontinuado: não abre e nada dele é apagado nem regravado."""
    return provider in RETIRED_PROVIDERS


def provider_from(raw: object) -> str:
    """O provedor gravado; ausente ou desconhecido vale `cursor`, como o arquivo de antes da `claude-na-run`."""
    return raw if isinstance(raw, str) and raw in PROVIDERS + RETIRED_PROVIDERS else DEFAULT_PROVIDER


@dataclass(frozen=True, eq=False)
class Space:
    """Nome, conta fixa e diretórios. `folders[0]` é a raiz principal. O provedor é o da conta e não muda."""

    id: str
    name: str
    account: str
    folders: tuple[Folder, ...]
    color: str = ""
    provider: str = DEFAULT_PROVIDER

    @property
    def main(self) -> Folder:
        return self.folders[0]


@dataclass(frozen=True, eq=False)
class Scope:
    """O que um runtime usa enquanto está no ar. Não muda depois da subida."""

    space_id: str
    space_name: str
    account: str
    roots: tuple[Folder, ...]

    @property
    def main(self) -> Folder | None:
        return self.roots[0] if self.roots else None

    def root_named(self, name: str) -> Folder | None:
        cleaned = name.strip()
        return next((item for item in self.roots if item.name == cleaned), None)


def scope_of(space: Space) -> Scope:
    return Scope(space.id, space.name, space.account, space.folders)


def validate_space(
    name: str,
    account: str,
    folders: tuple[Folder, ...],
    taken_names: tuple[str, ...] = (),
) -> str | None:
    """Recusa o espaço sem consultar o disco: o caminho só precisa ser absoluto."""
    cleaned = name.strip()
    if cleaned == "":
        return "empty_name"
    if cleaned.casefold() in {item.strip().casefold() for item in taken_names}:
        return "duplicate_space"
    if account.strip() == "":
        return "no_account"
    if not folders:
        return "no_folder"
    seen: set[str] = set()
    for item in folders:
        folder_name = item.name.strip()
        if folder_name == "":
            return "empty_folder_name"
        if folder_name in seen:
            return "duplicate_name"
        seen.add(folder_name)
        if not PurePath(item.path).is_absolute():
            return "relative_path"
    return None


def space_id_for(name: str, taken_ids: tuple[str, ...] = ()) -> str:
    """O id nasce do nome em minúsculas com `-` e ganha sufixo se repetir."""
    plain = unicodedata.normalize("NFKD", name.strip()).encode("ascii", "ignore").decode("ascii")
    base = re.sub(r"[^a-z0-9]+", "-", plain.lower()).strip("-") or "espaco"
    taken = set(taken_ids)
    if base not in taken:
        return base
    number = 2
    while f"{base}-{number}" in taken:
        number += 1
    return f"{base}-{number}"


# Teto, em caracteres, da saída de um comando do agente no fio e no disco: vale a cauda.
SHELL_OUTPUT_LIMIT = 8000
# Estados com que a linha `status` fecha uma run.
RUN_END = frozenset({"finished", "completed", "error", "cancelled", "expired"})
# Estados com que uma ferramenta termina.
TOOL_END = frozenset({"completed", "error"})


def output_tail(text: str) -> str:
    """A cauda da saída. O corte cai num começo de linha, para não partir um segredo que a gravação tiraria."""
    if len(text) <= SHELL_OUTPUT_LIMIT:
        return text
    cut = text[-(SHELL_OUTPUT_LIMIT - 2) :]
    newline = cut.find("\n")
    if 0 <= newline < len(cut) - 1:
        cut = cut[newline + 1 :]
    return "…\n" + cut


def live_tools(lines: Sequence[object], name: str) -> list[object]:
    """As ferramentas `name` sem fim da run em curso, na ordem do fio. As de uma run anterior ficaram interrompidas."""
    live: list[object] = []
    for line in reversed(lines):
        kind, state = getattr(line, "kind", ""), getattr(line, "state", "")
        # A run em curso começa no último pedido (ou depois do fim da anterior).
        if (kind == "user" and state == "") or (kind == "status" and state in RUN_END):
            break
        if kind == "tool" and getattr(line, "name", "") == name and state not in TOOL_END:
            live.append(line)
    return live[::-1]


class AgentGone(Exception):
    """O agente gravado não existe mais no SDK."""


class RunLine:
    def __init__(
        self,
        kind: str,
        text: str = "",
        name: str = "",
        state: str = "",
        extra: dict[str, object] | None = None,
        delta: bool = False,
    ) -> None:
        self.kind = kind
        self.text = text
        self.name = name
        self.state = state
        self.extra = dict(extra or {})
        # Pedaço do stream: continua a linha anterior tal como veio, sem heurística de eco.
        self.delta = delta


class LocalRun:
    def __init__(
        self,
        agent_id: str,
        run_id: str,
        status: str,
        folder: str = "",
        account: str = "",
    ) -> None:
        self.agent_id = agent_id
        self.run_id = run_id
        self.status = status
        self.folder = folder
        self.account = account
        self.title = ""
        self.tab_open = True
        self.mode = "Agente"
        self.model_id = ""
        # Os pontos do modelo gravado na conversa (id, valor).
        self.model_params: tuple[tuple[str, str], ...] = ()
        # Raízes com que a conversa nasceu: a retomada volta nesse `cwd`.
        self.cwd = ""
        self.dirs: tuple[str, ...] = ()
        self.lines: list[RunLine] = []
        # Textos que o SDK pediu para mandar como follow-up (revert_to_followup).
        self.pending_followups: list[str] = []
        # Até onde o stream da run foi lido: string opaca do SDK, nunca comparada nem cortada. Só vale com a run em curso.
        self.offset: str | None = None
        # A run voltou do disco em curso e ainda não foi reanexada ao SDK (`Runs.reattach`); `reattach_failures` conta
        # as tentativas que falharam na rede.
        self.reattach = False
        self.reattach_failures = 0


class RunBoard:
    """Agente, run, estado e linhas. Sem SDK, sem socket e sem segredo."""

    def __init__(self) -> None:
        self._runs: dict[tuple[str, str], LocalRun] = {}
        self._active: dict[str, str] = {}

    def record(self, agent_id: str, run_id: str, status: str, folder: str = "") -> LocalRun:
        item = LocalRun(agent_id, run_id, status, folder)
        self._runs[(agent_id, run_id)] = item
        if status == "running":
            self._active[agent_id] = run_id
        return item

    def get(self, agent_id: str, run_id: str) -> LocalRun | None:
        return self._runs.get((agent_id, run_id))

    def active(self, agent_id: str) -> LocalRun | None:
        run_id = self._active.get(agent_id)
        if run_id is None:
            return None
        return self._runs.get((agent_id, run_id))

    def knows(self, agent_id: str) -> bool:
        return any(key[0] == agent_id for key in self._runs)

    def listed(self) -> tuple[LocalRun, ...]:
        latest: dict[str, LocalRun] = {}
        order: list[str] = []
        for item in self._runs.values():
            if item.agent_id not in latest:
                order.append(item.agent_id)
            latest[item.agent_id] = item
        return tuple(latest[agent_id] for agent_id in order)

    def thread(self, agent_id: str) -> list[RunLine]:
        lines: list[RunLine] = []
        for item in self._runs.values():
            if item.agent_id == agent_id:
                lines.extend(item.lines)
        return lines

    def release(self, agent_id: str, run_id: str) -> None:
        if self._active.get(agent_id) == run_id:
            del self._active[agent_id]

    def rebind(self, agent_id: str, old_run_id: str, new_run_id: str) -> LocalRun | None:
        """Troca o id da run ativa quando o SDK enfileira outra (`SteerQueued`)."""
        if not new_run_id or new_run_id == old_run_id:
            return self.get(agent_id, old_run_id)
        item = self._runs.pop((agent_id, old_run_id), None)
        if item is None:
            return None
        item.run_id = new_run_id
        # O offset era do stream da run antiga: a nova tem outro `_read`.
        item.offset = None
        self._runs[(agent_id, new_run_id)] = item
        if self._active.get(agent_id) == old_run_id:
            self._active[agent_id] = new_run_id
        return item

    def hold(self, item: LocalRun) -> None:
        run_id = item.run_id or item.agent_id
        item.run_id = run_id
        self._runs[(item.agent_id, run_id)] = item
        if item.status == "running":
            self._active[item.agent_id] = run_id

    def any_running(self) -> bool:
        return any(item.status == "running" for item in self._runs.values())

    def drop_agent(self, agent_id: str) -> None:
        doomed = [key for key in self._runs if key[0] == agent_id]
        for key in doomed:
            self._runs.pop(key, None)
        self._active.pop(agent_id, None)

    def runs_of(self, agent_id: str) -> list[LocalRun]:
        """Todas as runs do agente, na ordem em que entraram."""
        return [item for item in self._runs.values() if item.agent_id == agent_id]

    def replace_agent(self, old_id: str, item: LocalRun) -> None:
        """Troca todas as runs de `old_id` por `item`, na posição do agente antigo (a aba não muda de lugar).

        A troca é uma só: nunca há um instante em que nenhum dos dois agentes está no quadro.
        """
        rebuilt: dict[tuple[str, str], LocalRun] = {}
        placed = False
        for key, run in self._runs.items():
            if key[0] != old_id:
                rebuilt[key] = run
            elif not placed:
                rebuilt[(item.agent_id, item.run_id)] = item
                placed = True
        if not placed:
            rebuilt[(item.agent_id, item.run_id)] = item
        self._runs = rebuilt
        self._active.pop(old_id, None)
        if item.status == "running":
            self._active[item.agent_id] = item.run_id

    def drop_account(self, account_id: str) -> None:
        doomed = [key for key, item in self._runs.items() if item.account == account_id]
        for key in doomed:
            item = self._runs.pop(key)
            if self._active.get(item.agent_id) == item.run_id:
                del self._active[item.agent_id]
