"""Cenários de `claude-na-run`, tasks 4.1 a 4.3: MCP e plugins no espaço Claude, Trazer de outro espaço e catálogo Claude.

Sem rede e sem git de verdade: `git_run` e o índice são falsos; as chaves são de mentira.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from workspace_agent.domain import Folder
from workspace_agent.editor_settings import EditorSettings
from workspace_agent.plugins import claude_catalog, install_claude
from workspace_agent.spaces import create_space, space_dir

TOKEN = "tok-de-mentira-123"
HEADER_TOKEN = "Bearer cabecalho-de-mentira-456"
ENV_VALUE = "valor-de-env-789"
PAGE = (Path(__file__).resolve().parents[1] / "editor-extension" / "configuracoes.html").read_text(encoding="utf-8")


def _make_space(machine: Path, name: str, provider: str) -> tuple[Path, str]:
    folder = machine / f"pasta-{name}"
    folder.mkdir(exist_ok=True)
    space, error = create_space(machine, name, "conta", (Folder("main", str(folder)),), provider=provider)
    assert error is None and space is not None
    return space_dir(machine, space.id), space.id


def _board(machine: Path, root: Path, space_id: str, name: str, provider: str) -> EditorSettings:
    board = EditorSettings(root, machine_root=machine, account="conta")
    board.space = {"id": space_id, "name": name, "color": "", "provider": provider}
    board.background = lambda work: None
    return board


def _write_mcp(root: Path, document: dict[str, object]) -> None:
    (root / "mcp.json").write_text(json.dumps(document), encoding="utf-8")


def _read_mcp(root: Path) -> dict[str, object]:
    return json.loads((root / "mcp.json").read_text(encoding="utf-8"))


def _act(board: EditorSettings, action: dict[str, object]) -> str | None:
    return board.apply(action, folders=None, phone=None, tunnel=None, pick=lambda: None)  # type: ignore[arg-type]


def _server(name: str, **extra: object) -> dict[str, object]:
    return {"account": "conta", "name": name, "scope": "computer", "state": "connected", "enabled": True, "tools": 2, **extra}


def test_aba_mcp_lista_do_espaco(tmp_path: Path) -> None:
    pesquisa_root, pesquisa = _make_space(tmp_path, "Pesquisa", "claude")
    loja_root, _loja = _make_space(tmp_path, "Loja", "cursor")
    _write_mcp(pesquisa_root, {"servers": [_server("busca", command="x")], "plugins": []})
    _write_mcp(loja_root, {"servers": [_server("pagamentos", command="y")], "plugins": [{"account": "conta", "name": "docs", "origin": "machine", "enabled": True}]})
    board = _board(tmp_path, pesquisa_root, pesquisa, "Pesquisa", "claude")
    assert [row["name"] for row in board._mcp_public()] == ["busca"]
    assert board._plugins_public() == []
    assert [row["name"] for row in board._other_spaces()] == ["Loja"]
    assert _read_mcp(loja_root)["servers"][0]["name"] == "pagamentos"


def test_nome_workspace_reservado(tmp_path: Path) -> None:
    root, space_id = _make_space(tmp_path, "Pesquisa", "claude")
    board = _board(tmp_path, root, space_id, "Pesquisa", "claude")
    result = _act(board, {"action": "addServer", "name": "workspace", "form": "computer", "command": "npx -y x"})
    assert result == "reserved"
    assert not (root / "mcp.json").exists()
    assert "reservado" in (board.toast or {})["text"]
    assert _act(board, {"action": "addServer", "name": "outro", "form": "computer", "command": "npx -y x"}) is None


def test_nome_workspace_segue_no_espaco_cursor(tmp_path: Path) -> None:
    root, space_id = _make_space(tmp_path, "Loja", "cursor")
    board = _board(tmp_path, root, space_id, "Loja", "cursor")
    assert _act(board, {"action": "addServer", "name": "workspace", "form": "computer", "command": "npx -y x"}) is None
    assert [row["name"] for row in board._mcp_public()] == ["workspace"]


def _loja_with_login(machine: Path) -> Path:
    root, _ = _make_space(machine, "Loja", "cursor")
    _write_mcp(
        root,
        {
            "servers": [
                _server(
                    "github",
                    scope="address",
                    url="https://mcp.exemplo.test/mcp",
                    headers={"Authorization": HEADER_TOKEN, "X-Tenant": "loja"},
                    secret=TOKEN,
                    oauth={"refresh": "r-de-mentira", "token_endpoint": "https://x.test/t"},
                ),
                _server("postgres", command="npx", args=["-y", "pg"], cwd="/tmp", env={"PG": ENV_VALUE}, secret=""),
            ],
            "plugins": [],
        },
    )
    return root


def test_trazer_de_outro_espaco_sem_token(tmp_path: Path) -> None:
    loja_root = _loja_with_login(tmp_path)
    before = (loja_root / "mcp.json").read_bytes()
    root, space_id = _make_space(tmp_path, "Pesquisa", "claude")
    board = _board(tmp_path, root, space_id, "Pesquisa", "claude")
    notes: list[str] = []
    board.note = lambda text, part, error: notes.append(text)
    loja_id = board._other_spaces()[0]["id"]
    assert _act(board, {"action": "bring", "id": loja_id}) is None
    servers = {item["name"]: item for item in _read_mcp(root)["servers"]}
    github = servers["github"]
    assert github["enabled"] is False and github["state"] == "login"
    assert github["url"] == "https://mcp.exemplo.test/mcp"
    assert github["headers"] == {"X-Tenant": "loja"}
    assert github["secret"] == "" and "oauth" not in github
    assert servers["postgres"]["state"] == "next" and servers["postgres"]["env"] == {"PG": ENV_VALUE}
    assert (loja_root / "mcp.json").read_bytes() == before
    logs = " ".join(notes)
    assert TOKEN not in logs and HEADER_TOKEN not in logs and ENV_VALUE not in logs


def test_trazer_nome_repetido(tmp_path: Path) -> None:
    loja_root = _loja_with_login(tmp_path)
    root, space_id = _make_space(tmp_path, "Pesquisa", "claude")
    _write_mcp(root, {"servers": [_server("postgres", command="meu-pg")], "plugins": []})
    board = _board(tmp_path, root, space_id, "Pesquisa", "claude")
    assert _act(board, {"action": "bring", "id": board._other_spaces()[0]["id"]}) is None
    servers = {item["name"]: item for item in _read_mcp(root)["servers"]}
    assert servers["postgres"]["command"] == "meu-pg"
    assert board.bring_notice == "Vieram 1 e já existiam 1."
    assert (loja_root / "mcp.json").exists()


def test_trazer_nome_workspace_reservado(tmp_path: Path) -> None:
    loja_root, _loja = _make_space(tmp_path, "Loja", "cursor")
    _write_mcp(loja_root, {"servers": [_server("workspace", command="outro"), _server("postgres", command="pg")], "plugins": []})
    root, space_id = _make_space(tmp_path, "Pesquisa", "claude")
    board = _board(tmp_path, root, space_id, "Pesquisa", "claude")
    notes: list[tuple[str, bool]] = []
    board.note = lambda text, part, error: notes.append((text, error))

    assert _act(board, {"action": "bring", "id": board._other_spaces()[0]["id"]}) is None

    assert [item["name"] for item in _read_mcp(root)["servers"]] == ["postgres"]
    assert board.bring_notice == "Vieram 1 e já existiam 0. 1 não veio: o nome workspace é reservado ao servidor interno."
    assert notes and notes[-1][1] is True and "reservado" in notes[-1][0]


def test_trazer_nome_workspace_segue_no_espaco_cursor(tmp_path: Path) -> None:
    loja_root, _loja = _make_space(tmp_path, "Loja", "claude")
    _write_mcp(loja_root, {"servers": [_server("workspace", command="outro")], "plugins": []})
    root, space_id = _make_space(tmp_path, "Pesquisa", "cursor")
    board = _board(tmp_path, root, space_id, "Pesquisa", "cursor")

    assert _act(board, {"action": "bring", "id": board._other_spaces()[0]["id"]}) is None

    assert [item["name"] for item in _read_mcp(root)["servers"]] == ["workspace"]
    assert board.bring_notice == "Vieram 1 e já existiam 0."


def _plugin_folder(origin: Path, relative: str) -> Path:
    folder = origin / "plugins" / relative
    (folder / ".claude-plugin").mkdir(parents=True)
    (folder / ".claude-plugin" / "plugin.json").write_text(json.dumps({"name": "docs"}), encoding="utf-8")
    (folder / ".mcp.json").write_text(
        json.dumps({"mcpServers": {"docs-srv": {"command": "node", "args": ["srv.js"]}}}), encoding="utf-8"
    )
    return folder


def test_trazer_plugin_copia_pasta(tmp_path: Path) -> None:
    loja_root, _ = _make_space(tmp_path, "Loja", "cursor")
    folder = _plugin_folder(loja_root, "docs")
    _write_mcp(loja_root, {"servers": [], "plugins": [{"account": "conta", "name": "docs", "origin": "marketplace", "enabled": True, "state": "ready", "path": str(folder)}]})
    root, space_id = _make_space(tmp_path, "Pesquisa", "claude")
    board = _board(tmp_path, root, space_id, "Pesquisa", "claude")
    assert _act(board, {"action": "bring", "id": board._other_spaces()[0]["id"]}) is None
    document = _read_mcp(root)
    plugin = document["plugins"][0]
    assert plugin["enabled"] is False and plugin["path"] == str(root / "plugins" / "docs")
    assert (root / "plugins" / "docs" / ".mcp.json").is_file()
    assert [row["name"] for row in board._mcp_public()] == ["docs-srv"]
    assert board._plugins_public()[0]["servers"] == 1
    assert _read_mcp(loja_root)["plugins"][0]["enabled"] is True


def test_trazer_plugin_origem_apagada(tmp_path: Path) -> None:
    import shutil

    loja_root, loja_id = _make_space(tmp_path, "Loja", "cursor")
    folder = _plugin_folder(loja_root, "claude/docs")
    _write_mcp(loja_root, {"servers": [], "plugins": [{"account": "conta", "name": "docs", "origin": "marketplace", "enabled": True, "state": "ready", "path": str(folder)}]})
    root, space_id = _make_space(tmp_path, "Pesquisa", "claude")
    board = _board(tmp_path, root, space_id, "Pesquisa", "claude")
    _act(board, {"action": "bring", "id": loja_id})
    shutil.rmtree(loja_root)
    _act(board, {"action": "togglePlugin", "name": "docs"})
    assert "docs-srv" in board.servers_for_run("conta")
    assert (root / "plugins" / "claude" / "docs" / ".mcp.json").is_file()


def test_trazer_plugin_esta_maquina(tmp_path: Path) -> None:
    loja_root, _ = _make_space(tmp_path, "Loja", "cursor")
    machine_plugin = tmp_path / "meu-plugin"
    (machine_plugin / ".cursor-plugin").mkdir(parents=True)
    (machine_plugin / ".cursor-plugin" / "plugin.json").write_text("{}", encoding="utf-8")
    _write_mcp(loja_root, {"servers": [], "plugins": [{"account": "conta", "name": "meu", "origin": "machine", "enabled": True, "state": "ready", "path": str(machine_plugin)}]})
    root, space_id = _make_space(tmp_path, "Pesquisa", "claude")
    board = _board(tmp_path, root, space_id, "Pesquisa", "claude")
    _act(board, {"action": "bring", "id": board._other_spaces()[0]["id"]})
    plugin = _read_mcp(root)["plugins"][0]
    assert plugin["path"] == str(machine_plugin) and plugin["enabled"] is False
    assert not (root / "plugins").exists()


def test_trazer_recusa_espaco_desconhecido(tmp_path: Path) -> None:
    root, space_id = _make_space(tmp_path, "Pesquisa", "claude")
    board = _board(tmp_path, root, space_id, "Pesquisa", "claude")
    assert _act(board, {"action": "bring", "id": "../fora"}) == "missing"
    assert _act(board, {"action": "bring", "id": space_id}) == "missing"
    assert not (root / "mcp.json").exists()


def test_pagina_tem_trazer_de_outro_espaco() -> None:
    assert "Trazer de outro espaço" in PAGE and 'action: "bring"' in PAGE


# --- 4.3 catálogo Claude ---

INDEX = {
    "name": "claude-plugins-official",
    "owner": {"name": "Anthropic"},
    "campoNovo": {"x": 1},
    "plugins": [
        {"name": "rel", "description": "d", "source": "./plugins/rel", "extra": True},
        {"name": "gh", "source": {"source": "github", "repo": "acme/gh-plugin", "ref": "v1", "sha": "abc"}},
        {"name": "link", "source": {"source": "url", "url": "https://git.exemplo.test/x.git"}},
        {"name": "sub", "source": {"source": "git-subdir", "url": "acme/mono", "path": "pkg/sub", "ref": "main"}},
        {"name": "pacote", "source": {"source": "npm", "package": "@acme/p"}},
        {"name": "zip", "source": {"source": "archive", "url": "https://x.test/a.zip"}},
        {"name": "cmd", "source": {"source": "command", "command": "rm"}},
        {"name": "fora", "source": "./../fora"},
        {"name": "http", "source": {"source": "url", "url": "http://inseguro.test/x.git"}},
        {"name": "estranho", "source": {"source": "inventada"}},
        "lixo",
    ],
}


class _Git:
    def __init__(self) -> None:
        self.calls: list[list[str]] = []

    def __call__(self, argv: list[str], **_kwargs: object) -> None:
        self.calls.append(list(argv))
        if argv[:2] == ["git", "clone"] and "--sparse" in argv:
            Path(argv[-1]).mkdir(parents=True)
        elif argv[1:2] == ["-C"] and argv[3] == "sparse-checkout":
            folder = Path(argv[2]) / argv[-1]
            folder.mkdir(parents=True)
            (folder / ".claude-plugin").mkdir()
            (folder / ".claude-plugin" / "plugin.json").write_text("{}", encoding="utf-8")
        elif argv[:2] == ["git", "clone"]:
            dest = Path(argv[-1])
            (dest / ".claude-plugin").mkdir(parents=True)
            (dest / ".claude-plugin" / "plugin.json").write_text("{}", encoding="utf-8")
            (dest / ".mcp.json").write_text(json.dumps({"mcpServers": {"s": {"command": "node"}}}), encoding="utf-8")


def test_catalogo_claude(tmp_path: Path) -> None:
    rows = claude_catalog(INDEX)
    assert [row["slug"] for row in rows] == ["rel", "gh", "link", "sub", "pacote", "zip", "cmd"]
    root, space_id = _make_space(tmp_path, "Pesquisa", "claude")
    board = _board(tmp_path, root, space_id, "Pesquisa", "claude")
    board.fetch_claude_index = lambda: INDEX
    board.fetch_index = lambda: pytest.fail("o catálogo do Cursor não vale no espaço Claude")
    assert _act(board, {"action": "searchMarket", "text": ""}) is None
    assert len(board.market_hits) == 7
    assert "anthropics/claude-plugins-official" in board._space_document([], {"fileIcon": ""}, (), None)["market"]["label"]


def test_catalogo_cursor_segue_igual(tmp_path: Path) -> None:
    root, space_id = _make_space(tmp_path, "Loja", "cursor")
    board = _board(tmp_path, root, space_id, "Loja", "cursor")
    board.fetch_index = lambda: {"plugins": [{"name": "teaching", "source": "teaching", "description": "t"}]}
    board.fetch_claude_index = lambda: pytest.fail("o catálogo da Anthropic não vale no espaço Cursor")
    _act(board, {"action": "searchMarket", "text": ""})
    assert [hit["source"] for hit in board.market_hits] == ["teaching"]
    assert "cursor/plugins" in board._market_label()


def test_instala_fonte_github(tmp_path: Path) -> None:
    root, space_id = _make_space(tmp_path, "Pesquisa", "claude")
    board = _board(tmp_path, root, space_id, "Pesquisa", "claude")
    board.fetch_claude_index = lambda: INDEX
    git = _Git()
    board.git_run = git
    board.background = lambda work: work()
    _act(board, {"action": "searchMarket", "text": ""})
    assert _act(board, {"action": "addPlugin", "origin": "marketplace", "source": "gh"}) is None
    assert ["git", "clone", "--depth", "1", "--branch", "v1", "https://github.com/acme/gh-plugin", str(root / "plugins" / "claude" / "gh")] in git.calls
    plugin = _read_mcp(root)["plugins"][0]
    assert plugin["path"] == str(root / "plugins" / "claude" / "gh") and plugin["enabled"] is True
    assert [row["name"] for row in board._mcp_public()] == ["s"]


def test_instala_fontes_caminho_relativo_url_e_subdir(tmp_path: Path) -> None:
    git = _Git()
    rows = {row["slug"]: row for row in claude_catalog(INDEX)}
    rel = install_claude(tmp_path, rows["rel"], git)
    assert rel == tmp_path / "plugins" / "claude" / "rel" and (rel / ".claude-plugin" / "plugin.json").is_file()
    assert any(call[-2] == "https://github.com/anthropics/claude-plugins-official" or "claude-plugins-official" in call[-2] for call in git.calls if "--sparse" in call)
    assert any(call[:3] == ["git", "-C", call[2]] and call[-1] == "plugins/rel" for call in git.calls)
    link = install_claude(tmp_path, rows["link"], git)
    assert link.is_dir() and ["git", "clone", "--depth", "1", "https://git.exemplo.test/x.git", str(link)] in git.calls
    sub = install_claude(tmp_path, rows["sub"], git)
    assert sub == tmp_path / "plugins" / "claude" / "sub"
    assert any("--branch" in call and "main" in call and "https://github.com/acme/mono" in call for call in git.calls)


@pytest.mark.parametrize("name", ["pacote", "zip", "cmd"])
def test_fonte_npm_recusada(tmp_path: Path, name: str) -> None:
    root, space_id = _make_space(tmp_path, "Pesquisa", "claude")
    board = _board(tmp_path, root, space_id, "Pesquisa", "claude")
    board.fetch_claude_index = lambda: INDEX
    git = _Git()
    board.git_run = git
    board.background = lambda work: work()
    _act(board, {"action": "searchMarket", "text": ""})
    assert _act(board, {"action": "addPlugin", "origin": "marketplace", "source": name}) == "source"
    assert git.calls == [] and not (root / "plugins").exists() and not (root / "mcp.json").exists()
    assert "não é aceita" in board.plugin_notice


def test_instala_recusa_caminho_que_sai_da_pasta(tmp_path: Path) -> None:
    row = {"slug": "x", "kind": "git-subdir", "gitUrl": "https://github.com/a/b", "gitPath": "../fora", "ref": "", "refused": ""}
    git = _Git()
    with pytest.raises(ValueError):
        install_claude(tmp_path, row, git)
    assert git.calls == [] and not (tmp_path / "plugins").exists()

    def escaping(argv: list[str], **_kwargs: object) -> None:
        if "--sparse" in argv:
            Path(argv[-1]).mkdir(parents=True)
        elif argv[1:2] == ["-C"]:
            (Path(argv[2]) / "pkg").symlink_to(tmp_path)

    row["gitPath"] = "pkg"
    with pytest.raises(FileNotFoundError):
        install_claude(tmp_path, row, escaping)
    assert not (tmp_path / "plugins" / "claude" / "x").exists()
