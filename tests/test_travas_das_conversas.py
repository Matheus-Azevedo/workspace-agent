"""Só `Runs` trava o estado das conversas; as partes dela partem do estado já travado (`dividir-classes`)."""

from __future__ import annotations

import ast
from pathlib import Path

AGENT = Path(__file__).resolve().parents[1] / "src" / "workspace_agent" / "agent"
# Quem pode criar trava, e por quê: a do estado; a das fontes, lidas fora dele; e a de cada pull, uma por run.
OWN_LOCKS = {"run_state.py", "context_sources.py", "conversations.py", "reattach.py"}
# A ponte do SDK, a fila de perguntas e as revisões do chat não são partes de `Runs`: a trava delas nunca pede a do estado.
OUTSIDE = {"sdk_run.py", "questions.py", "chat.py"}


def _attributes(name: str) -> set[str]:
    tree = ast.parse((AGENT / name).read_text(encoding="utf-8"))
    return {node.attr for node in ast.walk(tree) if isinstance(node, ast.Attribute)}


def test_so_runs_trava_o_estado() -> None:
    found = {path.name for path in AGENT.glob("*.py") if path.name not in OUTSIDE and "lock" in _attributes(path.name)}
    assert found <= {"runs.py", "run_state.py"}


def test_so_o_estado_solta_a_trava() -> None:
    assert {path.name for path in AGENT.glob("*.py") if "unlocked" in _attributes(path.name)} == {"run_state.py"}


def test_nenhuma_parte_cria_outra_trava() -> None:
    made = {path.name for path in AGENT.glob("*.py") if {"Lock", "RLock", "Condition"} & _attributes(path.name)}
    assert made - OUTSIDE <= OWN_LOCKS
