"""A ponte entre a janela e o Claude: o programa que a extensão chama no lugar do binário dela.

`claudeCode.claudeProcessWrapper` faz a extensão rodar `ponte <pasta> <binário> <argumentos>`. A ponte roda o binário
sem mudar nada e repassa cada linha tal como veio, nos dois sentidos. Num socket só da pessoa (`0600`), o runtime do
espaço pergunta o estado da conversa e entrega o que veio do celular: mensagem, resposta e parar.

Este arquivo roda sozinho, com `python -I`, e por isso só usa a biblioteca padrão. O que ele não entende, repassa. Nada do
que passa por aqui é gravado. `Wire` também serve ao runtime, quando é ele quem abre o Claude (`phone_process`).
"""

from __future__ import annotations

import ctypes
import json
import os
import signal
import socket
import subprocess
import sys
import threading
import uuid
from collections.abc import Callable
from pathlib import Path

PHONE_ID = "celular-"
STREAM = "stream-json"
LIMIT = 8 * 1024 * 1024
_DELTA = b'{"type":"stream_event"'


class Wire:
    """O que se sabe de uma conversa pelas linhas que passam. Só o pedido pendente é guardado, e na memória."""

    def __init__(self, session: str = "") -> None:
        self.lock = threading.RLock()
        self.session = session
        self.busy = False
        self.failed = False
        # Na ordem em que o Claude pediu: `request_id` -> o pedido (`tool_name`, `input`).
        self.pending: dict[str, dict[str, object]] = {}
        self._answered: set[str] = set()

    def from_claude(self, raw: bytes) -> bool:
        """Lê uma linha do Claude. Falso se ela é resposta a um pedido do celular, que a janela não fez."""
        if raw.startswith(_DELTA):
            return True
        item = _object(raw)
        if item is None:
            return True
        kind = item.get("type")
        with self.lock:
            if isinstance(item.get("session_id"), str) and item["session_id"] and kind in {"system", "result", "assistant"}:
                self.session = str(item["session_id"])
            if kind == "assistant" or (kind == "system" and item.get("subtype") == "init"):
                self.busy = True
            elif kind == "result":
                self.busy = False
                self.failed = item.get("is_error") is True and item.get("subtype") != "error_during_execution"
                self.pending.clear()
            elif kind == "control_request":
                request = item.get("request")
                if isinstance(request, dict) and request.get("subtype") == "can_use_tool" and isinstance(item.get("request_id"), str):
                    self.pending[str(item["request_id"])] = request
            elif kind == "control_cancel_request":
                self.pending.pop(str(item.get("request_id")), None)
            elif kind == "control_response":
                return not _response_id(item).startswith(PHONE_ID)
        return True

    def from_window(self, raw: bytes) -> bool:
        """Lê uma linha da janela. Falso se ela responde a um pedido que o celular já respondeu."""
        item = _object(raw)
        if item is None:
            return True
        with self.lock:
            if item.get("type") == "user":
                self.busy = True
            elif item.get("type") == "control_response":
                request_id = _response_id(item)
                if request_id in self._answered:
                    return False
                self.pending.pop(request_id, None)
        return True

    def answer(self, request_id: str, response: dict[str, object]) -> list[bytes] | None:
        """As linhas para o Claude e para a janela, nesta ordem. `None` se o pedido já não espera."""
        with self.lock:
            if self.pending.pop(request_id, None) is None:
                return None
            self._answered.add(request_id)
        return [
            _line({"type": "control_response", "response": {"subtype": "success", "request_id": request_id, "response": response}}),
            _line({"type": "control_cancel_request", "request_id": request_id}),
        ]

    def said(self) -> None:
        with self.lock:
            self.busy = True
            self.failed = False

    def state(self) -> dict[str, object]:
        with self.lock:
            return {
                "session": self.session,
                "busy": self.busy,
                "failed": self.failed,
                "pending": [{"id": key, "request": value} for key, value in self.pending.items()],
            }


def _object(raw: bytes) -> dict[str, object] | None:
    try:
        item = json.loads(raw)
    except (ValueError, RecursionError):
        return None
    return item if isinstance(item, dict) else None


def _response_id(item: dict[str, object]) -> str:
    response = item.get("response")
    return str(response.get("request_id") or "") if isinstance(response, dict) else ""


def _line(item: dict[str, object]) -> bytes:
    return json.dumps(item, ensure_ascii=False).encode("utf-8") + b"\n"


def user_line(text: str) -> bytes:
    return _line(
        {
            "type": "user",
            "message": {"role": "user", "content": text},
            "parent_tool_use_id": None,
            "session_id": "",
            "uuid": str(uuid.uuid4()),
        }
    )


def interrupt_line() -> bytes:
    return _line({"type": "control_request", "request_id": PHONE_ID + uuid.uuid4().hex, "request": {"subtype": "interrupt"}})


def handle(wire: Wire, asked: dict[str, object], to_claude: Callable[[bytes], None], to_window: Callable[[bytes], None]) -> dict[str, object]:
    """Um pedido do runtime: `state`, `send`, `answer` ou `interrupt`."""
    kind = asked.get("op")
    if kind == "state":
        return {"ok": True, **wire.state()}
    if kind == "send" and isinstance(asked.get("text"), str) and str(asked["text"]).strip():
        to_claude(user_line(str(asked["text"])))
        wire.said()
        return {"ok": True}
    if kind == "answer" and isinstance(asked.get("id"), str) and isinstance(asked.get("response"), dict):
        lines = wire.answer(str(asked["id"]), dict(asked["response"]))  # type: ignore[call-overload]
        if lines is None:
            return {"ok": False}
        to_claude(lines[0])
        to_window(lines[1])
        return {"ok": True}
    if kind == "interrupt":
        if not wire.state()["busy"]:
            return {"ok": False}
        to_claude(interrupt_line())
        return {"ok": True}
    return {"ok": False}


# --- o socket ----------------------------------------------------------------------------------------


def _short(folder: Path, name: str, act: Callable[[str], None]) -> None:
    """O endereço de um socket tem no máximo 108 letras, e a pasta do espaço pode passar disso: vai pelo descritor."""
    descriptor = os.open(folder, os.O_RDONLY | os.O_DIRECTORY)
    try:
        act(f"/proc/self/fd/{descriptor}/{name}")
    finally:
        os.close(descriptor)


def ask(path: Path, payload: dict[str, object], timeout: float = 3.0) -> dict[str, object] | None:
    """Um pedido à ponte. `None` se ela não está no ar ou não respondeu."""
    client = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    client.settimeout(timeout)
    try:
        _short(path.parent, path.name, client.connect)
        client.sendall(_line(payload))
        with client.makefile("rb") as answers:
            return _object(answers.readline(LIMIT))
    except OSError:
        return None
    finally:
        client.close()


def _serve(folder: Path, answer: Callable[[dict[str, object]], dict[str, object]]) -> Path | None:
    """Escuta em `<pasta>/<pid>.sock`. Sem conseguir, a conversa segue só na janela."""
    path = folder / f"{os.getpid()}.sock"
    server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    try:
        folder.mkdir(mode=0o700, parents=True, exist_ok=True)
        path.unlink(missing_ok=True)
        before = os.umask(0o177)
        try:
            _short(folder, path.name, server.bind)
        finally:
            os.umask(before)
        server.listen(8)
    except OSError:
        server.close()
        return None

    def talk(client: socket.socket) -> None:
        with client:
            try:
                client.settimeout(5.0)
                with client.makefile("rb") as asked:
                    item = _object(asked.readline(LIMIT))
                client.sendall(_line(answer(item) if item is not None else {"ok": False}))
            except OSError:
                return

    def work() -> None:
        while True:
            try:
                client, _peer = server.accept()
            except OSError:
                return
            threading.Thread(target=talk, args=(client,), daemon=True).start()

    threading.Thread(target=work, daemon=True).start()
    return path


# --- o programa --------------------------------------------------------------------------------------


def die_with_parent() -> None:
    """Se a ponte for morta à força, o Claude dela também sai: nenhum fica solto escrevendo na conversa."""
    try:
        ctypes.CDLL(None).prctl(1, signal.SIGTERM)
    except (AttributeError, OSError):
        pass


def session_in(arguments: list[str]) -> str:
    for index, item in enumerate(arguments):
        for name in ("--resume", "--session-id"):
            if item.startswith(name + "="):
                return item.split("=", 1)[1]
            if item == name and index + 1 < len(arguments) and not arguments[index + 1].startswith("-"):
                return arguments[index + 1]
    return ""


def run(folder: Path, command: list[str]) -> int:
    child = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, preexec_fn=die_with_parent)
    assert child.stdin is not None and child.stdout is not None
    for number in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
        signal.signal(number, lambda got, _frame: child.send_signal(got))
    wire = Wire(session_in(command))
    inward, outward = threading.Lock(), threading.Lock()
    window = sys.stdout.buffer

    def to_claude(raw: bytes) -> None:
        with inward:
            child.stdin.write(raw)  # type: ignore[union-attr]
            child.stdin.flush()  # type: ignore[union-attr]

    def to_window(raw: bytes) -> None:
        with outward:
            window.write(raw)
            window.flush()

    def answer(asked: dict[str, object]) -> dict[str, object]:
        try:
            return handle(wire, asked, to_claude, to_window)
        except (OSError, ValueError):
            return {"ok": False}

    def read_window() -> None:
        try:
            for raw in sys.stdin.buffer:
                if wire.from_window(raw):
                    to_claude(raw)
        except (OSError, ValueError):
            pass
        try:
            with inward:
                child.stdin.close()  # type: ignore[union-attr]
        except OSError:
            pass

    path = _serve(folder, answer)
    threading.Thread(target=read_window, daemon=True).start()
    try:
        for raw in child.stdout:
            if wire.from_claude(raw):
                to_window(raw)
    except (OSError, ValueError):
        # A janela saiu: o Claude recebe o fim da entrada e termina.
        child.terminate()
    finally:
        if path is not None:
            path.unlink(missing_ok=True)
    code = child.wait()
    return code if code >= 0 else 128 - code


def main(arguments: list[str]) -> int:
    if len(arguments) < 2:
        return 2
    folder, command = Path(arguments[0]), arguments[1:]
    if STREAM not in command:
        # Login, confiança, versão: não é conversa, e a ponte sai do caminho.
        os.execv(command[0], command)
    return run(folder, command)


if __name__ == "__main__":
    code = main(sys.argv[1:])
    # A thread que lê a janela pode estar parada numa leitura: sair sem esperar por ela.
    try:
        sys.stdout.flush()
    except OSError:
        pass
    os._exit(code)
