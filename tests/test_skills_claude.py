"""Cenários de `claude-na-run`, tasks 4.4 a 4.6: skills, regras do Cursor e menu `/` pelo provedor.

Sem rede e sem o SDK de verdade: `HOME` e as raízes são de `tmp_path`; nada lê o `~/.claude` nem o `~/.cursor` reais.
"""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

import pytest
from conftest import space_scope
from test_chat import _Port
from test_claude_run import _Setup

from workspace_agent import rules
from workspace_agent.domain import Folder, KeyGate, KeyRecord
from workspace_agent.editor_settings import EditorSettings
from workspace_agent.runs import Runs

PAGE = (Path(__file__).resolve().parents[1] / "editor-extension" / "configuracoes.html").read_text(encoding="utf-8")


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


def _board(tmp_path: Path, provider: str, home: Path) -> EditorSettings:
    root = tmp_path / f"espaco-{provider}"
    root.mkdir(exist_ok=True)
    installed = (
        {"group": "editor", "name": "create-rule", "summary": "Cria regra", "path": str(home / ".cursor" / "skills-cursor" / "create-rule" / "SKILL.md")},
        {"group": "agent", "name": "agente-skill", "summary": "Do agente", "path": str(home / ".agents" / "skills" / "agente-skill" / "SKILL.md")},
    )
    board = EditorSettings(root, machine_root=tmp_path, account="conta", installed=installed)
    board.space = {"id": provider, "name": provider, "color": "", "provider": provider}
    return board


def _groups(board: EditorSettings) -> dict[str, list[str]]:
    view = board._skills_public()
    return {group["label"]: [item["name"] for item in group["items"]] for group in view["groups"]}  # type: ignore[index]


def _claude_home(home: Path) -> None:
    _skill(home / ".claude" / "skills", "resumir")
    _skill(home / ".cursor" / "skills-cursor", "create-rule")
    _skill(home / ".agents" / "skills", "agente-skill")
    _skill(home / "pessoal", "suas")


# ---- 4.4 ----


def test_skills_espaco_claude(tmp_path: Path, home: Path) -> None:
    _claude_home(home)
    _skill(tmp_path / "pessoal", "minha")
    board = _board(tmp_path, "claude", home)
    groups = _groups(board)
    assert groups["Claude"] == ["resumir"]
    assert "Cursor" not in groups
    assert groups["Agente"] == ["agente-skill"]
    assert groups["Suas"] == ["minha"]
    assert "Plugin" in groups
    names = {item["name"] for item in board.run_skills()}
    assert {"resumir", "agente-skill", "minha"} <= names
    assert "create-rule" not in names


def test_skills_espaco_cursor(tmp_path: Path, home: Path) -> None:
    _claude_home(home)
    board = _board(tmp_path, "cursor", home)
    groups = _groups(board)
    assert groups["Cursor"] == ["create-rule"]
    assert "Claude" not in groups
    names = {item["name"] for item in board.run_skills()}
    assert "create-rule" in names
    assert "resumir" not in names


# ---- 4.5 ----


def _rule(base: Path, name: str, front: str, body: str = "Corpo da regra.") -> None:
    _file(base / ".cursor" / "rules" / name, f"---\n{front}\n---\n{body}\n")


def test_regra_sempre_no_append(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    _rule(repo, "estilo.mdc", "alwaysApply: true", "Use aspas simples.")
    before = sorted(path.relative_to(repo).as_posix() for path in repo.rglob("*"))
    text = rules.append_text([str(repo)])
    assert "## estilo" in text and "Use aspas simples." in text
    assert sorted(path.relative_to(repo).as_posix() for path in repo.rglob("*")) == before


def test_cursorrules_no_append(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    _file(repo / ".cursorrules", "Responda em português.")
    assert "Responda em português." in rules.append_text([str(repo)])


def test_regra_por_glob_em_read_rule(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    _rule(repo, "api.mdc", "globs: src/api/**\nalwaysApply: false", "Valide a entrada.")
    _rule(repo, "docs.mdc", "description: Escrever docs", "Doc curta.")
    listed = {item["name"]: item["hint"] for item in rules.listed_rules([str(repo)])}
    assert "src/api/**" in listed["api"]
    assert listed["docs"] == "Escrever docs"
    assert rules.read_rule([str(repo)], "api") == "Valide a entrada."
    assert "api" not in rules.append_text([str(repo)])


def test_regra_manual_fora(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    _rule(repo, "manual.mdc", "alwaysApply: false", "Só por menção.")
    assert "manual" not in rules.append_text([str(repo)])
    assert rules.listed_rules([str(repo)]) == []
    assert rules.read_rule([str(repo)], "manual") is None


def test_agents_md_com_claude_md(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    _file(repo / "AGENTS.md", "Instruções do agente.")
    _file(repo / "CLAUDE.md", "Instruções do Claude.")
    assert "Instruções do agente." in rules.append_text([str(repo)])


def test_agents_md_sozinho_fora(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    _file(repo / "AGENTS.md", "Instruções do agente.")
    assert "Instruções do agente." not in rules.append_text([str(repo)])


def test_regras_de_dois_diretorios(tmp_path: Path) -> None:
    api, web = tmp_path / "loja-api", tmp_path / "loja-web"
    _rule(api, "estilo.mdc", "alwaysApply: true", "Texto da api.")
    _rule(web, "estilo.mdc", "alwaysApply: true", "Texto da web.")
    text = rules.append_text([str(api), str(web)])
    assert "## loja-api/estilo\n\nTexto da api." in text
    assert "## loja-web/estilo\n\nTexto da web." in text


def test_desligar_regras_do_cursor(tmp_path: Path, home: Path) -> None:
    repo = tmp_path / "repo"
    _rule(repo, "estilo.mdc", "alwaysApply: true", "Use aspas simples.")
    _rule(repo, "api.mdc", "globs: src/**", "Texto.")
    board = _board(tmp_path, "claude", home)
    assert board.cursor_rules_on() and "aspas" in board.rules_append([str(repo)])
    assert board.apply({"action": "toggleCursorRules"}, folders=None, phone=None, tunnel=None, pick=lambda: None) is None  # type: ignore[arg-type]
    saved = json.loads((board.root / "skills.json").read_text(encoding="utf-8"))
    assert saved["cursorRules"] is False
    assert board.rules_append([str(repo)]) == "" and board.rules_for([str(repo)]) == []
    assert board.read_rule([str(repo)], "api") is None
    # desligar uma skill não apaga o interruptor
    board.apply({"action": "toggleSkill", "name": "agente-skill"}, folders=None, phone=None, tunnel=None, pick=lambda: None)  # type: ignore[arg-type]
    assert json.loads((board.root / "skills.json").read_text(encoding="utf-8"))["cursorRules"] is False
    assert board._skills_public()["cursorRules"] is False
    assert "regras-cursor" in PAGE and "toggleCursorRules" in PAGE


def test_interruptor_so_no_espaco_claude(tmp_path: Path, home: Path) -> None:
    repo = tmp_path / "repo"
    _rule(repo, "estilo.mdc", "alwaysApply: true", "Use aspas simples.")
    board = _board(tmp_path, "cursor", home)
    assert board.rules_append([str(repo)]) == ""
    assert board.apply({"action": "toggleCursorRules"}, folders=None, phone=None, tunnel=None, pick=lambda: None) == "unknown"  # type: ignore[arg-type]


def test_regras_chegam_a_run_claude(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, home: Path) -> None:
    setup = _Setup(tmp_path, monkeypatch)
    try:
        _rule(setup.api, "estilo.mdc", "alwaysApply: true", "Use aspas simples.")
        _rule(setup.web, "api.mdc", "globs: src/**", "Texto secreto da regra.")
        board = _board(tmp_path, "claude", home)
        roots = [str(setup.api), str(setup.web)]
        setup.port.append_text = lambda: board.rules_append(roots)
        setup.port.rules_for = lambda: board.rules_for(roots)
        setup.port.read_rule = lambda name: board.read_rule(roots, name)
        _status, agent, run = setup.create()
        options = setup.sdk.clients[0].options
        assert "loja-api/estilo" in options.system_prompt["append"]
        server = options.mcp_servers["workspace"]
        tools = {tool.name: tool for tool in server["instance"]["tools"]}
        assert "loja-web/api" in tools["read_rule"].description and "src/**" in tools["read_rule"].description
        out = asyncio.run(tools["read_rule"].handler({"name": "loja-web/api"}))["content"][0]["text"]
        assert out == "Texto secreto da regra."
        setup.finish(agent, run)
        assert "Texto secreto da regra." not in json.dumps(setup.journal.__dict__, default=str)
    finally:
        setup.close()


# ---- 4.6 ----


def _runs(tmp_path: Path, provider: str, *folders: Folder) -> Runs:
    runs = Runs(
        space_scope(*folders, account="conta"),
        KeyGate(KeyRecord("Ana", None)),
        lambda: "chave-de-teste-abcdef",
        lambda path: Path(path).is_dir(),
        _Port(),
        lambda: "auto",
    )
    runs.provider = provider
    return runs


def _menu(runs: Runs, name: str = "repo") -> dict[str, dict[str, str]]:
    return {item["name"]: item for item in runs._slash_items(name)}


def test_comando_claude_da_pasta(tmp_path: Path, home: Path) -> None:
    repo = tmp_path / "repo"
    _file(repo / ".claude" / "commands" / "revisar.md", "---\ndescription: Revisa\n---\nRevise o diff.\n")
    runs = _runs(tmp_path, "claude", Folder("repo", str(repo)))
    assert "/revisar" in _menu(runs)
    assert runs._for_agent("/revisar") == "Revise o diff."


def test_menu_conta_cursor_so_cursor(tmp_path: Path, home: Path) -> None:
    repo = tmp_path / "repo"
    _file(repo / ".claude" / "commands" / "revisar.md", "Revise.")
    _skill(repo / ".claude" / "skills", "testar")
    _file(repo / ".cursor" / "commands" / "opsx-fluxo.md", "Fluxo.")
    _skill(home / ".claude" / "skills", "resumir")
    runs = _runs(tmp_path, "cursor", Folder("repo", str(repo)))
    board = EditorSettings(tmp_path / "e", account="conta")
    board.space = {"id": "x", "name": "x", "color": "", "provider": "cursor"}
    runs.skills_for = board.run_skills
    menu = _menu(runs)
    assert "/opsx-fluxo" in menu
    assert not {"/revisar", "/testar", "/resumir"} & set(menu)
    assert runs._for_agent("/revisar") == "/revisar"


def test_menu_conta_claude_sem_skills_cursor(tmp_path: Path, home: Path) -> None:
    _claude_home(home)
    _skill(tmp_path / "pessoal", "minha")
    repo = tmp_path / "repo"
    repo.mkdir()
    board = _board(tmp_path, "claude", home)
    runs = _runs(tmp_path, "claude", Folder("repo", str(repo)))
    runs.skills_for = board.run_skills
    menu = _menu(runs)
    assert "/create-rule" not in menu
    assert {"/resumir", "/agente-skill", "/minha"} <= set(menu)


def test_menu_skill_claude_da_pasta(tmp_path: Path, home: Path) -> None:
    repo = tmp_path / "repo"
    _skill(repo / ".claude" / "skills", "testar", "Roda os testes")
    runs = _runs(tmp_path, "claude", Folder("repo", str(repo)))
    assert "/testar" in _menu(runs)
    assert "Texto de testar." in runs._for_agent("/testar")
    assert runs._for_agent("/testar").startswith("---\nname: testar")


def test_menu_comando_claude_projeto_filho(tmp_path: Path, home: Path) -> None:
    repo = tmp_path / "repo"
    _file(repo / "app" / ".claude" / "commands" / "subir.md", "---\ndescription: Sobe\n---\nSuba o app.\n")
    runs = _runs(tmp_path, "claude", Folder("repo", str(repo)))
    item = _menu(runs)["/subir"]
    assert item["description"] == "app · Sobe"


def test_menu_claude_vence_cursor(tmp_path: Path, home: Path) -> None:
    repo = tmp_path / "repo"
    _file(repo / ".cursor" / "commands" / "revisar.md", "Do cursor.")
    _file(repo / ".claude" / "commands" / "revisar.md", "Do claude.")
    runs = _runs(tmp_path, "claude", Folder("repo", str(repo)))
    assert [item["name"] for item in runs._slash_items("repo")].count("/revisar") == 1
    assert runs._for_agent("/revisar") == "Do claude."


def test_menu_comando_da_maquina_claude(tmp_path: Path, home: Path) -> None:
    _file(home / ".claude" / "commands" / "global.md", "Texto global.")
    repo = tmp_path / "repo"
    repo.mkdir()
    claude = _runs(tmp_path, "claude", Folder("repo", str(repo)))
    cursor = _runs(tmp_path, "cursor", Folder("repo", str(repo)))
    assert "/global" in _menu(claude) and claude._for_agent("/global") == "Texto global."
    assert "/global" not in _menu(cursor)


def test_celular_comandos_pelo_provedor(tmp_path: Path, home: Path) -> None:
    repo = tmp_path / "repo"
    _file(repo / ".claude" / "commands" / "revisar.md", "Revise.")
    cursor = _runs(tmp_path, "cursor", Folder("repo", str(repo)))
    claude = _runs(tmp_path, "claude", Folder("repo", str(repo)))
    assert "revisar" not in cursor.list_commands("repo").body
    assert "revisar" in claude.list_commands("repo").body


def test_comandos_cursor_como_hoje(tmp_path: Path, home: Path) -> None:
    from workspace_agent.commands import expand_command, listed_commands

    repo = tmp_path / "repo"
    _file(repo / ".cursor" / "commands" / "ops" / "fluxo.md", "---\ndescription: Fluxo\n---\nCorpo.\n")
    _file(repo / ".claude" / "commands" / "x.md", "X.")
    _skill(repo / ".claude" / "skills", "y")
    _file(home / ".claude" / "commands" / "z.md", "Z.")
    names = [item.name for item in listed_commands(str(repo))]
    assert names == ["/ops/fluxo"]
    assert [item.name for item in listed_commands(str(repo), "cursor")] == ["/ops/fluxo"]
    assert expand_command(str(repo), "/x") == "/x"
