"""O menu `/` e as skills do Cursor não leem as pastas do Claude (`~/.claude`, `.claude/` do projeto).

Sem rede e sem o SDK de verdade: `HOME` e as raízes são de `tmp_path`; nada lê o `~/.claude` nem o `~/.cursor` reais.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from conftest import space_scope
from test_chat import _Port

from workspace_agent.agent.runs import Runs
from workspace_agent.core.domain import Folder, KeyGate, KeyRecord
from workspace_agent.space.editor_settings import EditorSettings


def _file(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def _skill(base: Path, name: str, summary: str = "Resumo.") -> None:
    _file(base / name / "SKILL.md", f"---\nname: {name}\ndescription: {summary}\n---\nTexto de {name}.\n")


@pytest.fixture
def home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    folder = tmp_path / "home"
    folder.mkdir()
    monkeypatch.setenv("HOME", str(folder))
    return folder


def _board(tmp_path: Path, home: Path) -> EditorSettings:
    root = tmp_path / "espaco-cursor"
    root.mkdir(exist_ok=True)
    installed = (
        {"group": "editor", "name": "create-rule", "summary": "Cria regra", "path": str(home / ".cursor" / "skills-cursor" / "create-rule" / "SKILL.md")},
        {"group": "agent", "name": "agente-skill", "summary": "Do agente", "path": str(home / ".agents" / "skills" / "agente-skill" / "SKILL.md")},
    )
    board = EditorSettings(root, machine_root=tmp_path, account="conta", installed=installed)
    board.space = {"id": "cursor", "name": "cursor", "color": "", "provider": "cursor"}
    return board


def _groups(board: EditorSettings) -> dict[str, list[str]]:
    view = board.skills.listed()
    return {group["label"]: [item["name"] for item in group["items"]] for group in view["groups"]}  # type: ignore[index]


def test_skills_do_claude_ficam_fora(tmp_path: Path, home: Path) -> None:
    _skill(home / ".claude" / "skills", "resumir")
    _skill(home / ".cursor" / "skills-cursor", "create-rule")
    _skill(home / ".agents" / "skills", "agente-skill")
    board = _board(tmp_path, home)
    groups = _groups(board)
    assert groups["Cursor"] == ["create-rule"]
    assert "Claude" not in groups
    names = {item["name"] for item in board.run_skills()}
    assert "create-rule" in names
    assert "resumir" not in names


def _runs(tmp_path: Path, *folders: Folder) -> Runs:
    return Runs(
        space_scope(*folders, account="conta"),
        KeyGate(KeyRecord("Ana", None)),
        lambda: "chave-de-teste-abcdef",
        lambda path: Path(path).is_dir(),
        _Port(),
        lambda: "auto",
    )


def _menu(runs: Runs, name: str = "repo") -> dict[str, dict[str, str]]:
    return {item["name"]: item for item in runs.editor.slash_items(name)}


def test_menu_so_cursor(tmp_path: Path, home: Path) -> None:
    repo = tmp_path / "repo"
    _file(repo / ".claude" / "commands" / "revisar.md", "Revise.")
    _skill(repo / ".claude" / "skills", "testar")
    _file(repo / ".cursor" / "commands" / "opsx-fluxo.md", "Fluxo.")
    _skill(home / ".claude" / "skills", "resumir")
    _file(home / ".claude" / "commands" / "global.md", "Texto global.")
    runs = _runs(tmp_path, Folder("repo", str(repo)))
    board = EditorSettings(tmp_path / "e", account="conta")
    board.space = {"id": "x", "name": "x", "color": "", "provider": "cursor"}
    runs.skills_for = board.run_skills
    menu = _menu(runs)
    assert "/opsx-fluxo" in menu
    assert not {"/revisar", "/testar", "/resumir", "/global"} & set(menu)
    assert runs.conversations.for_agent("/revisar") == "/revisar"
    assert "revisar" not in runs.list_commands("repo").body


def test_comandos_cursor_como_hoje(tmp_path: Path, home: Path) -> None:
    from workspace_agent.agent.commands import expand_command, listed_commands

    repo = tmp_path / "repo"
    _file(repo / ".cursor" / "commands" / "ops" / "fluxo.md", "---\ndescription: Fluxo\n---\nCorpo.\n")
    _file(repo / ".claude" / "commands" / "x.md", "X.")
    _skill(repo / ".claude" / "skills", "y")
    _file(home / ".claude" / "commands" / "z.md", "Z.")
    names = [item.name for item in listed_commands(str(repo))]
    assert names == ["/ops/fluxo"]
    assert expand_command(str(repo), "/x") == "/x"
