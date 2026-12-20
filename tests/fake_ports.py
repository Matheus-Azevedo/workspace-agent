"""Os métodos novos dos portos em Python puro dos testes de `Runs` (`chat-completo`, tarefa 0.8).

Os portos `_Port` (`tests/test_run.py`), `_ResumePort` (`tests/test_chat.py`) e `_FakePort` (`tests/test_melhorias.py`)
NÃO mudam: o produto decide `summarize`, `reattach` e `rewind` pela PRESENÇA do método (`getattr(port, nome, None)`), então pôr
os métodos na classe base daria a TODOS os testes de hoje um porto «com checkpoint». Em vez disso, cada teste que precisa da
capacidade monta o porto com `port_with(...)`:

    port = port_with(_ResumePort, SummarizeMixin, ReattachMixin, RewindMixin)()

O porto sem o mixin continua sem o método (é o caso «porta sem `summarize`», «Claude sem `reattach`»).

Os nomes seguem o code-spec da `chat-completo`: `summarize(request) -> str`, `reattach(request) -> None` e
`rewind(request, user_message_uuid) -> None`. Cada mixin grava as chamadas, deixa o teste injetar falha e, opcionalmente,
segura a chamada (`*_gate`) até o teste liberar, com um `threading.Event` de aviso de chegada (`summarizing`, `reattaching`,
`rewinding`), para os testes de concorrência não dormirem.
"""

from __future__ import annotations

import threading


class SummarizeMixin:
    """`summarize(request) -> str`: o texto do resumo (`summary_text`), ou levanta `summarize_error`."""

    def __init__(self, *args: object, **kwargs: object) -> None:
        super().__init__(*args, **kwargs)  # type: ignore[call-arg]
        self.summarized: list[object] = []
        self.summary_text = "resumo"
        self.summarize_error: BaseException | None = None
        self.summarize_gate: threading.Event | None = None
        self.summarizing = threading.Event()

    def summarize(self, request: object) -> str:
        self.summarized.append(request)
        self.summarizing.set()
        if self.summarize_gate is not None:
            self.summarize_gate.wait(5)
        if self.summarize_error is not None:
            raise self.summarize_error
        return self.summary_text


class ReattachMixin:
    """`reattach(request) -> None`: religa a leitura de uma run que sobreviveu ao reinício.

    `reattach_errors` é uma fila: cada chamada tira a primeira e, se for exceção, a levanta (falha, falha, depois sucesso).
    """

    def __init__(self, *args: object, **kwargs: object) -> None:
        super().__init__(*args, **kwargs)  # type: ignore[call-arg]
        self.reattached: list[object] = []
        self.reattach_errors: list[BaseException | None] = []
        self.reattach_gate: threading.Event | None = None
        self.reattaching = threading.Event()

    def reattach(self, request: object) -> None:
        self.reattached.append(request)
        self.reattaching.set()
        if self.reattach_gate is not None:
            self.reattach_gate.wait(5)
        outcome = self.reattach_errors.pop(0) if self.reattach_errors else None
        if outcome is not None:
            raise outcome


class RewindMixin:
    """`rewind(request, user_message_uuid) -> None`: restaura os arquivos ao ponto da mensagem (só o Claude)."""

    def __init__(self, *args: object, **kwargs: object) -> None:
        super().__init__(*args, **kwargs)  # type: ignore[call-arg]
        self.rewound: list[tuple[object, str]] = []
        self.rewind_error: BaseException | None = None
        self.rewind_gate: threading.Event | None = None
        self.rewinding = threading.Event()

    def rewind(self, request: object, user_message_uuid: str) -> None:
        self.rewound.append((request, user_message_uuid))
        self.rewinding.set()
        if self.rewind_gate is not None:
            self.rewind_gate.wait(5)
        if self.rewind_error is not None:
            raise self.rewind_error


def port_with(base: type, *mixins: type) -> type:
    """Uma subclasse de `base` (`_Port`, `_ResumePort`, `_FakePort`) com os mixins pedidos."""
    return type(f"{base.__name__}Plus", (*mixins, base), {})
