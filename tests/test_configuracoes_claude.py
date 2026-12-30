"""Configurações do espaço com extensão: listar e gerenciar o que é da conta do Claude."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest
from test_extensao_janela import _extension_board

from workspace_agent.accounts.cli_logins import CliLogins
from workspace_agent.claude.claude_config import ClaudeConfig, Refused
from workspace_agent.core.domain import Catalog
from workspace_agent.core.folders import Folders

SECRET = "segredo-de-teste"


def _config(tmp_path: Path, fail: tuple[str, ...] = ()) -> tuple[ClaudeConfig, list[tuple[list[str], str]]]:
    calls: list[tuple[list[str], str]] = []

    def run(command: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
        stdin = str(kwargs.get("input") or "")
        calls.append((command[1:], stdin))
        failed = any(text in stdin for text in fail)
        return subprocess.CompletedProcess(command, 1 if failed else 0, "", "")

    account = tmp_path / "conta"
    account.mkdir()
    entry = {"type": "stdio", "command": "npx", "args": ["servidor"], "env": {"TOKEN": SECRET}}
    (account / ".claude.json").write_text(json.dumps({"mcpServers": {"um": entry}}))
    config = ClaudeConfig(account, home=tmp_path, folders={"repo": tmp_path / "repo"}, binary="claude", run=run)
    return config, calls


def test_lista_sem_segredo(tmp_path: Path) -> None:
    config, _ = _config(tmp_path)
    assert config.servers() == [{"name": "um", "scope": "user", "folder": "", "transport": "stdio", "target": "npx"}]


def test_segredo_vai_por_stdin(tmp_path: Path) -> None:
    config, calls = _config(tmp_path)
    config.save_server({"name": "dois", "command": "npx outro", "secrets": f"TOKEN={SECRET}"})
    args, stdin = calls[0]
    assert SECRET in stdin and SECRET not in " ".join(args)


def test_editar_restaura(tmp_path: Path) -> None:
    config, calls = _config(tmp_path, fail=("outro",))
    with pytest.raises(Refused):
        config.save_server({"name": "um", "editing": True, "command": "npx outro", "secrets": "A=b"})
    assert [args[1] for args, _ in calls] == ["remove", "add-json", "add-json"]
    assert SECRET in calls[-1][1]


def test_destino_novo_nao_herda_segredo(tmp_path: Path) -> None:
    config, calls = _config(tmp_path)
    with pytest.raises(Refused):
        config.save_server({"name": "um", "editing": True, "command": "npx outro"})
    assert calls == []


def test_skill_com_caminho_recusada(tmp_path: Path) -> None:
    config, _ = _config(tmp_path)
    with pytest.raises(Refused):
        config.save_skill({"name": "../x", "group": "account", "content": "texto"})
    assert not (config.config / "x").exists()


def test_skill_criar_editar_excluir(tmp_path: Path) -> None:
    config, _ = _config(tmp_path)
    skill = {"name": "minha", "group": "account", "content": "---\ndescription: Uma coisa. Outra.\n---\n"}
    config.save_skill(skill)
    assert config.skills()[0]["summary"] == "Uma coisa"
    config.save_skill({**skill, "editing": True, "content": "novo"})
    assert config.read_skill(skill) == "novo"
    config.delete_skill(skill)
    assert config.skills() == []


def test_logout_por_host(tmp_path: Path) -> None:
    calls: list[list[str]] = []

    def run(command: list[str], **_: object) -> subprocess.CompletedProcess[str]:
        calls.append(command)
        return subprocess.CompletedProcess(command, 0, "", "  ✓ Logged in to git.exemplo as pessoa (keyring)\n")

    logins = CliLogins(lambda work: work(), run=run, which=lambda tool: tool if tool == "glab" else None)
    logins.listed()
    assert logins.listed() == [{"tool": "glab", "host": "git.exemplo", "user": "pessoa"}]
    assert logins.logout("glab", "git.exemplo", "pessoa")
    assert calls[-1] == ["glab", "auth", "logout", "--hostname", "git.exemplo"]
    assert not logins.logout("glab", "outro", "pessoa")


def test_documento_do_espaco_com_extensao(tmp_path: Path) -> None:
    board, _space = _extension_board(tmp_path)
    folders = Folders(Catalog(), tmp_path / "folders.json")
    document = board._claude_document(folders)
    assert document["notice"] == "" and document["servers"] == []
