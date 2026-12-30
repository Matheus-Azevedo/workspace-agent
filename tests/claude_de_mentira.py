#!/usr/bin/env python3
"""Um Claude de mentira que fala `stream-json` como o da extensão. O texto do pedido escolhe o que ele faz.

PERMITIR pede licença para um comando; PERGUNTA pergunta; ESPERE só termina quando é parado; QUEBRE sai com erro.
"""

import json
import os
import re
import sys
import uuid
from pathlib import Path

BASE = Path(os.environ["CLAUDE_CONFIG_DIR"])
args = sys.argv[1:]


def note(kind, **fields):
    with (BASE / "mentira.log").open("a", encoding="utf-8") as out:
        out.write(json.dumps({"kind": kind, "pid": os.getpid(), "cwd": os.getcwd(), **fields}) + "\n")


if "workspace-trust" in args:
    print(json.dumps({"trusted": not (BASE / "sem-confianca").exists()}))
    sys.exit(0)
if "auth" in args:
    print(json.dumps({"loggedIn": not (BASE / "sem-login").exists()}))
    sys.exit(0)

session = next(item.split("=", 1)[1] for item in args if item.startswith(("--session-id=", "--resume=")))
project = BASE / "projects" / re.sub(r"[^A-Za-z0-9]", "-", os.getcwd())
project.mkdir(parents=True, exist_ok=True)
registro = BASE / "sessions" / f"{os.getpid()}.json"
registro.parent.mkdir(exist_ok=True)
comecou = Path("/proc/self/stat").read_text(encoding="utf-8").rsplit(")", 1)[1].split()[19]
registro.write_text(json.dumps({"pid": os.getpid(), "sessionId": session, "procStart": comecou}), encoding="utf-8")


note("abriu", args=args, env=sorted(name for name in os.environ if name.startswith(("ANTHROPIC", "CLAUDE", "WORKSPACE_AGENT"))))


def out(item):
    print(json.dumps(item), flush=True)


def keep(kind, content):
    row = {"type": kind, "uuid": str(uuid.uuid4()), "sessionId": session, "message": {"role": kind, "content": content}}
    with (project / f"{session}.jsonl").open("a", encoding="utf-8") as thread:
        thread.write(json.dumps(row) + "\n")


def said():
    return [json.loads(line) for line in (project / f"{session}.jsonl").read_text(encoding="utf-8").splitlines()]


# Mensagem que chega no meio de um pedido espera a vez, como no Claude.
fila = []


def read():
    line = sys.stdin.readline()
    return json.loads(line) if line else None


def ask(name, given):
    """Espera a resposta; `None` se foi parado antes."""
    request_id = uuid.uuid4().hex
    out({"type": "control_request", "request_id": request_id, "request": {"subtype": "can_use_tool", "tool_name": name, "input": given}})
    while (item := read()) is not None:
        if item["type"] == "control_response" and item["response"]["request_id"] == request_id:
            return item["response"]["response"]
        if stopped(item):
            return None
        if item["type"] == "user":
            fila.append(item)
    sys.exit(0)


def stopped(item):
    if item["type"] != "control_request" or item["request"]["subtype"] != "interrupt":
        return False
    out({"type": "control_response", "response": {"subtype": "success", "request_id": item["request_id"]}})
    return True


def turn(text):
    out({"type": "system", "subtype": "init", "session_id": session})
    keep("user", text)
    if "QUEBRE" in text:
        sys.exit(3)
    if "ESPERE" in text:
        while (item := read()) is not None:
            if stopped(item):
                note("parou")
                out({"type": "result", "subtype": "error_during_execution", "is_error": True, "session_id": session})
                return
        sys.exit(0)
    answer = f"mensagens até aqui: {sum(1 for row in said() if row['type'] == 'user')}"
    for _ in range(text.count("PERMITIR")):
        got = ask("Bash", {"command": "echo feito ghp_tokenfalsodasaida1234567890"})
        if got is None:
            out({"type": "result", "subtype": "error_during_execution", "is_error": True, "session_id": session})
            return
        note("licenca", got=got)
        answer = "rodou" if got["behavior"] == "allow" else "não rodou"
    if "PERGUNTA" in text:
        question = {"question": "Qual cor?", "options": [{"label": "Azul"}, {"label": "Verde"}], "multiSelect": False}
        got = ask("AskUserQuestion", {"questions": [question]})
        note("resposta", got=got)
        answer = "respondido"
    keep("assistant", [{"type": "text", "text": answer}])
    out({"type": "assistant", "session_id": session, "message": {"role": "assistant", "content": [{"type": "text", "text": answer}]}})
    out({"type": "result", "subtype": "success", "is_error": False, "session_id": session})


try:
    while (item := fila.pop(0) if fila else read()) is not None:
        if item["type"] == "user":
            turn(item["message"]["content"])
finally:
    registro.unlink(missing_ok=True)
    note("saiu")
