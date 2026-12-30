"""O contrato do celular na versão 1: o prefixo, o cabeçalho e os erros em JSON.

`/v1/<rota>` devolve o erro como `{"error": {"code", "message"}}`. A rota sem prefixo é a do app
anterior e continua com o erro em texto. O corpo de uma resposta boa é o mesmo nas duas.
"""

from __future__ import annotations

import json
import re

from workspace_agent.core.domain import RETIRED_NOTE

API_VERSION = "1"
API_HEADER = "X-Workspace-Agent-Api"
PREFIX = "/v1"
IDENTITY = "/identidade"
# O app diz a versão dele no `User-Agent` de cada pedido.
_APP = re.compile(r"cloud-agent/(\d{1,6}\.\d{1,6}\.\d{1,6})(?: .*)?", re.ASCII)
JSON_TYPE = "application/json; charset=utf-8"

BY_STATUS = {
    400: "bad_request",
    401: "unauthorized",
    403: "forbidden",
    404: "not_found",
    405: "method_not_allowed",
    409: "conflict",
    413: "too_large",
    422: "refused",
    426: "encryption_required",
    429: "too_many_requests",
    500: "internal",
    502: "upstream_failed",
    504: "timeout",
}
# O app decide pelo código; o texto é para a pessoa e pode mudar. O teste confere estas frases com as do código.
BY_TEXT = {
    "Informe o prompt.": "prompt_required",
    "Essa pasta não está na lista.": "space_not_found",
    "Essa pasta não existe.": "space_not_found",
    "Essa run não existe.": "conversation_not_found",
    "O agente salvo não foi encontrado.": "conversation_not_found",
    "O computador não tem essa rota.": "route_not_found",
    "Esse modelo não está na lista.": "model_not_found",
    "A lista de modelos não veio.": "models_unavailable",
    "Sem chave gravada, uma run local não começa.": "no_key",
    "Este espaço é somente leitura no celular. Continue a conversa na extensão do Claude, no computador.": "read_only",
    RETIRED_NOTE: "space_retired",
    "Enviando…": "busy",
    "Cancelando…": "busy",
    "Reconectando a run. Tente de novo em instantes.": "busy",
    "Essa run já não pode ser cancelada.": "not_running",
    "Essa pergunta já foi respondida.": "question_done",
    "Responda todas as perguntas.": "question_incomplete",
    "Esse pedido já foi respondido.": "permission_done",
    "Esta conversa está aberta no computador sem ligação com o celular. Feche-a lá e envie de novo.": "open_elsewhere",
    "A extensão do Claude ainda não está instalada. Abra este espaço no computador uma vez.": "claude_not_ready",
    "O Claude ainda não confia na pasta deste espaço. Abra uma conversa no computador e confirme.": "claude_not_ready",
    "A conta deste espaço está sem login. Entre pela extensão do Claude, no computador.": "claude_not_ready",
    "O espaço não respondeu.": "space_unreachable",
    "A run não começou.": "run_not_started",
}


def app_version(agent: str) -> str:
    """A versão no `User-Agent` do app. Vazio se quem pede é outro programa ou um app que ainda não a diz."""
    found = _APP.fullmatch(agent)
    return found[1] if found else ""


def split_version(path: str) -> tuple[bool, str]:
    """`(é da versão 1, rota sem o prefixo)`."""
    if path.startswith(PREFIX + "/"):
        return True, path[len(PREFIX) :]
    return False, path


def error_code(status: int, text: str) -> str:
    return BY_TEXT.get(text.strip()) or BY_STATUS.get(status, "error")


def error_body(status: int, text: str) -> str:
    return json.dumps({"error": {"code": error_code(status, text), "message": text}}, ensure_ascii=False)
