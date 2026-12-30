"""Os tipos, as frases e as respostas que as partes de `Runs` e a porta do SDK dividem."""

from __future__ import annotations

import json
from collections.abc import Callable

IsDir = Callable[[str], bool]
ReadKey = Callable[[], str | None]
ReadModel = Callable[[], object]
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
RUN_FAILED = "A run terminou com erro."
# Reanexar a run depois de reiniciar o app (tasks 4.3 e 4.4). Redação e prazos escolhidos aqui (TBD do code-spec).
REATTACH_FAILED = "Não foi possível reconectar a esta run depois de reiniciar."
# `error_code` com que o SDK fecha a run cujo processo dono morreu (lido no bundle do SDK).
ORPHAN_CODE = "orphaned_process"
SENDING = "Enviando…"
CANCELLING = "Cancelando…"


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


def plain_text(status: int, body: str) -> Outcome:
    return Outcome(status, body, "text/plain; charset=utf-8")


def as_json(status: int, payload: dict[str, object]) -> Outcome:
    return Outcome(status, json.dumps(payload, ensure_ascii=False), "application/json")
