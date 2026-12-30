"""As telas do editor, em `editor-extension/telas/<nome>/`, lidas como uma página só."""

from __future__ import annotations

import re
from pathlib import Path

PAGES = Path(__file__).resolve().parents[1] / "editor-extension" / "telas"
_STYLE = re.compile(r' *<link rel="stylesheet" href="(\.\.?/[^"]+)" />\n')
_SCRIPT = re.compile(r' *<script src="(\.\.?/[^"]+)"></script>\n')


def files_of(name: str) -> list[Path]:
    """Os arquivos que a tela carrega, na ordem em que o editor os lê."""
    text = (PAGES / name / f"{name}.html").read_text(encoding="utf-8")
    return [(PAGES / name / file).resolve() for pattern in (_STYLE, _SCRIPT) for file in pattern.findall(text)]


def page(name: str) -> str:
    """A tela com o estilo e o código no lugar das ligações, no recuo que teriam dentro do HTML."""
    text = (PAGES / name / f"{name}.html").read_text(encoding="utf-8")

    def inside(kind: str, suffix: str) -> str:
        parts = [path.read_text(encoding="utf-8") for path in files_of(name) if path.suffix == suffix]
        lines = [f"      {line}" if line else "" for part in parts for line in part.splitlines()]
        return f"    <{kind}>\n" + "\n".join(lines) + f"\n    </{kind}>\n"

    for pattern, kind, suffix in ((_STYLE, "style", ".css"), (_SCRIPT, "script", ".js")):
        first = pattern.search(text)
        assert first is not None, f"{name} não carrega nenhum {suffix}"
        rest = pattern.sub("", text[first.end() :])
        text = text[: first.start()] + inside(kind, suffix) + rest
    return text
