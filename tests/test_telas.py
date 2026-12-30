"""Uma pasta por tela, e cada tela só executa código da extensão (`dividir-telas`)."""

from __future__ import annotations

import re

import pytest

import telas

NAMES = sorted(path.name for path in telas.PAGES.iterdir() if path.is_dir() and path.name != "comum")


def test_toda_pasta_e_uma_tela() -> None:
    assert NAMES == ["chat", "configuracoes", "extensao", "extensoes", "inicio", "logs"]


@pytest.mark.parametrize("name", NAMES)
def test_tela_so_executa_codigo_da_extensao(name: str) -> None:
    text = (telas.PAGES / name / f"{name}.html").read_text(encoding="utf-8")
    policy = re.search(r'http-equiv="Content-Security-Policy"\s+content="([^"]+)"', text)
    assert policy is not None
    rules = dict(rule.strip().split(" ", 1) for rule in policy[1].split(";") if rule.strip())
    assert rules["default-src"] == "'none'"
    assert rules["script-src"] == "{{origem}}"
    # Nada embutido na página: nem bloco de código, nem atributo de evento.
    assert re.findall(r"<script(?! src=\"\.\.?/[^\"]+\"></script>)", text) == []
    whole = telas.page(name)
    assert re.search(r"<[a-z][^>]*\son[a-z]+\s*=", whole) is None
    assert "javascript:" not in whole and "new Function(" not in whole and not re.search(r"\beval\(", whole)


def test_todo_arquivo_e_carregado() -> None:
    loaded = {path for name in NAMES for path in telas.files_of(name)}
    files = {path.resolve() for path in telas.PAGES.rglob("*") if path.suffix in {".css", ".js"}}
    assert loaded == files
