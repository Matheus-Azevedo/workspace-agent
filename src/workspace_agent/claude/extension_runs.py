"""O lado do celular num espaço com extensão do Claude: só leitura (D6). Sem SDK, sem socket, sem segredo gravado.

`ExtensionReadOnly` tem a mesma interface de leitura de `Runs` (`list_folders`, `list_conversations`, `list_commands`,
`follow`, `pending_question`, `scope`, `settle`, `close`), mas lê as sessões que a extensão gravou, pelo leitor de `extension_sessions`, e
recusa tudo o que escreve (`create`, `send`, `cancel`, `answer_question`) com `409` e a frase fixa `READ_ONLY`. Nenhum prompt chega
aqui: a recusa não lê o texto nem toca o disco.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from collections.abc import Callable
from pathlib import Path

from workspace_agent.core.domain import EXTENSION_AGENT_PREFIX, RunLine, Scope
from workspace_agent.claude.extension_sessions import Note, SessionRef, began_on_phone, list_sessions, open_sessions, read_thread, session_title
from workspace_agent.agent.run_types import Outcome
from workspace_agent.agent.transcript import render_line

READ_ONLY = "Este espaço é somente leitura no celular. Continue a conversa na extensão do Claude, no computador."
NO_RUN = "Essa run não existe."
NOT_LISTED = "Essa pasta não está na lista."


def _text(status: int, body: str) -> Outcome:
    return Outcome(status, body, "text/plain; charset=utf-8")


def _json(status: int, payload: dict[str, object]) -> Outcome:
    return Outcome(status, json.dumps(payload, ensure_ascii=False), "application/json")


class ExtensionReadOnly:
    """As conversas da extensão para o celular. `config_dir` é a pasta da conta do espaço, ou `None` se ela não vale."""

    def __init__(
        self,
        scope: Scope,
        config_dir: Path | None,
        hidden: Callable[[], list[str]] | None = None,
        note: Note | None = None,
    ) -> None:
        self._scope = scope
        self._config_dir = config_dir
        self._hidden = hidden if hidden is not None else (lambda: [])
        self._note = note
        self._titles: dict[str, tuple[SessionRef, str]] = {}
        self._phone_born: set[str] = set()

    # Leitura

    def scope(self) -> Scope:
        return self._scope

    def _roots(self) -> list[str]:
        return [item.path for item in self._scope.roots]

    def list_folders(self) -> Outcome:
        """O espaço aparece ao celular como uma pasta: nome do espaço e raiz principal."""
        main = self._scope.main
        folders = [] if main is None or not self._scope.space_name else [{"name": self._scope.space_name, "path": main.path}]
        return _json(200, {"folders": folders})

    def list_commands(self, folder_name: str) -> Outcome:
        """A extensão tem os comandos dela; o celular não manda nada, então a lista é vazia."""
        if not folder_name.strip() or folder_name.strip() != self._scope.space_name:
            return _text(404, NOT_LISTED)
        return _json(200, {"commands": []})

    def list_conversations(self) -> Outcome:
        return _json(200, {"conversations": self._rows()})

    def window_conversations(self) -> list[dict[str, object]]:
        """A lista do botão Conversas, da mais nova para a mais antiga.

        `phone`: o celular está usando e a janela não. `began`: nasceu no celular.
        """
        rows = sorted(self._rows(), key=lambda row: str(row["updatedAt"]), reverse=True)
        return [
            {
                "id": row["runId"],
                "title": row["title"],
                "updatedAt": row["updatedAt"],
                "open": row["open"],
                "phone": row["status"] == "running" and not row["open"],
                "began": self._began(str(row["runId"])),
            }
            for row in rows
        ]

    def _began(self, session: str) -> bool:
        """A origem não muda depois de gravada, mas uma conversa que acabou de nascer pode ainda não ter o registro."""
        if session not in self._phone_born and self._config_dir is not None and began_on_phone(self._config_dir, self._roots(), session):
            self._phone_born.add(session)
        return session in self._phone_born

    def _rows(self) -> list[dict[str, object]]:
        if self._config_dir is None:
            return []
        listed = list_sessions(self._config_dir, self._roots(), note=self._note)
        opened = self._open_now()
        return [
            {
                "agentId": EXTENSION_AGENT_PREFIX + item.session_id,
                "runId": item.session_id,
                "folder": self._scope.space_name,
                # Nada roda por aqui: a extensão, no computador, é quem conversa.
                "status": "finished",
                "title": self._title(item),
                "updatedAt": datetime.fromtimestamp(item.modified, timezone.utc).isoformat(timespec="seconds"),
                "open": item.session_id in opened,
            }
            for item in listed
        ]

    def _open_now(self) -> set[str]:
        return open_sessions(self._config_dir) if self._config_dir is not None else set()

    def _title(self, item: SessionRef) -> str:
        """Lê o arquivo só quando ele mudou desde a última lista."""
        known = self._titles.get(item.session_id)
        if known is not None and known[0] == item:
            return known[1]
        assert self._config_dir is not None
        secrets = [value for value in self._hidden() if value]
        title = session_title(self._config_dir, self._roots(), item, secrets)
        self._titles[item.session_id] = (item, title)
        return title

    def follow(self, agent_id: str, run_id: str) -> Outcome:
        if self._config_dir is None or agent_id != EXTENSION_AGENT_PREFIX + run_id:
            return _text(404, NO_RUN)
        secrets = [item for item in self._hidden() if item]
        lines = read_thread(self._config_dir, self._roots(), run_id, secrets, note=self._note)
        if lines is None:
            return _text(404, NO_RUN)
        lines.append(RunLine("status", state="finished"))
        return _text(200, "\n".join(render_line(line) for line in lines) + "\n")

    def pending_question(self, agent_id: str) -> Outcome:
        """A pergunta da extensão fica na janela dela: para o celular não há pergunta."""
        return _text(204, "")

    def pending_permission(self, agent_id: str) -> Outcome:
        return _text(204, "")

    # Escrita: sempre recusada

    def answer_permission(self, agent_id: str, payload: dict[str, object]) -> Outcome:
        return _text(409, READ_ONLY)

    def answer_question(self, agent_id: str, payload: dict[str, object]) -> Outcome:
        return _text(409, READ_ONLY)

    def create(self, folder_name: str, prompt: str, phone_choice: object | None = None) -> Outcome:
        return _text(409, READ_ONLY)

    def send(self, agent_id: str, prompt: str, delivery: str = "steer", own_model: bool = False) -> Outcome:
        return _text(409, READ_ONLY)

    def cancel(self, agent_id: str, run_id: str) -> Outcome:
        return _text(409, READ_ONLY)

    # Ciclo de vida

    def rescope(self, scope: Scope) -> bool:
        """Os diretórios mudaram no Início: vale na hora. A conta e o nome do espaço não mudam."""
        if scope.account != self._scope.account or scope.space_name != self._scope.space_name:
            return False
        self._scope = scope
        return True

    def settle(self) -> bool:
        return False

    def close(self) -> None:
        return None
