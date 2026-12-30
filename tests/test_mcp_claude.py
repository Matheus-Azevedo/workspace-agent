"""MCP e plugins por espaço e «Trazer de outro espaço».

Sem rede e sem git de verdade: `git_run` e o índice são falsos; as chaves são de mentira.
"""

from __future__ import annotations

import json
from pathlib import Path

from workspace_agent.core.domain import Folder
from workspace_agent.core.spaces import create_space, space_dir
from workspace_agent.space.editor_settings import EditorSettings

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
    pesquisa_root, pesquisa = _make_space(tmp_path, "Pesquisa", "cursor")
    loja_root, _loja = _make_space(tmp_path, "Loja", "cursor")
    _write_mcp(pesquisa_root, {"servers": [_server("busca", command="x")], "plugins": []})
    _write_mcp(loja_root, {"servers": [_server("pagamentos", command="y")], "plugins": [{"account": "conta", "name": "docs", "origin": "machine", "enabled": True}]})
    board = _board(tmp_path, pesquisa_root, pesquisa, "Pesquisa", "cursor")
    assert [row["name"] for row in board.servers.listed()] == ["busca"]
    assert board.plugins.listed() == []
    assert [row["name"] for row in board.plugins.other_spaces()] == ["Loja"]
    assert _read_mcp(loja_root)["servers"][0]["name"] == "pagamentos"


def test_nome_workspace_segue_no_espaco_cursor(tmp_path: Path) -> None:
    root, space_id = _make_space(tmp_path, "Loja", "cursor")
    board = _board(tmp_path, root, space_id, "Loja", "cursor")
    assert _act(board, {"action": "addServer", "name": "workspace", "form": "computer", "command": "npx -y x"}) is None
    assert [row["name"] for row in board.servers.listed()] == ["workspace"]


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
    root, space_id = _make_space(tmp_path, "Pesquisa", "cursor")
    board = _board(tmp_path, root, space_id, "Pesquisa", "cursor")
    notes: list[str] = []
    board.note = lambda text, part, error: notes.append(text)
    loja_id = board.plugins.other_spaces()[0]["id"]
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
    root, space_id = _make_space(tmp_path, "Pesquisa", "cursor")
    _write_mcp(root, {"servers": [_server("postgres", command="meu-pg")], "plugins": []})
    board = _board(tmp_path, root, space_id, "Pesquisa", "cursor")
    assert _act(board, {"action": "bring", "id": board.plugins.other_spaces()[0]["id"]}) is None
    servers = {item["name"]: item for item in _read_mcp(root)["servers"]}
    assert servers["postgres"]["command"] == "meu-pg"
    assert board.plugins.bring_notice == "Vieram 1 e já existiam 1."
    assert (loja_root / "mcp.json").exists()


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
    root, space_id = _make_space(tmp_path, "Pesquisa", "cursor")
    board = _board(tmp_path, root, space_id, "Pesquisa", "cursor")
    assert _act(board, {"action": "bring", "id": board.plugins.other_spaces()[0]["id"]}) is None
    document = _read_mcp(root)
    plugin = document["plugins"][0]
    assert plugin["enabled"] is False and plugin["path"] == str(root / "plugins" / "docs")
    assert (root / "plugins" / "docs" / ".mcp.json").is_file()
    assert [row["name"] for row in board.servers.listed()] == ["docs-srv"]
    assert board.plugins.listed()[0]["servers"] == 1
    assert _read_mcp(loja_root)["plugins"][0]["enabled"] is True


def test_trazer_plugin_origem_apagada(tmp_path: Path) -> None:
    import shutil

    loja_root, loja_id = _make_space(tmp_path, "Loja", "cursor")
    folder = _plugin_folder(loja_root, "extra/docs")
    _write_mcp(loja_root, {"servers": [], "plugins": [{"account": "conta", "name": "docs", "origin": "marketplace", "enabled": True, "state": "ready", "path": str(folder)}]})
    root, space_id = _make_space(tmp_path, "Pesquisa", "cursor")
    board = _board(tmp_path, root, space_id, "Pesquisa", "cursor")
    _act(board, {"action": "bring", "id": loja_id})
    shutil.rmtree(loja_root)
    _act(board, {"action": "togglePlugin", "name": "docs"})
    assert "docs-srv" in board.servers_for_run("conta")
    assert (root / "plugins" / "extra" / "docs" / ".mcp.json").is_file()


def test_trazer_plugin_esta_maquina(tmp_path: Path) -> None:
    loja_root, _ = _make_space(tmp_path, "Loja", "cursor")
    machine_plugin = tmp_path / "meu-plugin"
    (machine_plugin / ".cursor-plugin").mkdir(parents=True)
    (machine_plugin / ".cursor-plugin" / "plugin.json").write_text("{}", encoding="utf-8")
    _write_mcp(loja_root, {"servers": [], "plugins": [{"account": "conta", "name": "meu", "origin": "machine", "enabled": True, "state": "ready", "path": str(machine_plugin)}]})
    root, space_id = _make_space(tmp_path, "Pesquisa", "cursor")
    board = _board(tmp_path, root, space_id, "Pesquisa", "cursor")
    _act(board, {"action": "bring", "id": board.plugins.other_spaces()[0]["id"]})
    plugin = _read_mcp(root)["plugins"][0]
    assert plugin["path"] == str(machine_plugin) and plugin["enabled"] is False
    assert not (root / "plugins").exists()


def test_trazer_recusa_espaco_desconhecido(tmp_path: Path) -> None:
    root, space_id = _make_space(tmp_path, "Pesquisa", "cursor")
    board = _board(tmp_path, root, space_id, "Pesquisa", "cursor")
    assert _act(board, {"action": "bring", "id": "../fora"}) == "missing"
    assert _act(board, {"action": "bring", "id": space_id}) == "missing"
    assert not (root / "mcp.json").exists()


def test_pagina_tem_trazer_de_outro_espaco() -> None:
    assert "Trazer de outro espaço" in PAGE and 'action: "bring"' in PAGE


def test_catalogo_do_cursor(tmp_path: Path) -> None:
    root, space_id = _make_space(tmp_path, "Loja", "cursor")
    board = _board(tmp_path, root, space_id, "Loja", "cursor")
    board.fetch_index = lambda: {"plugins": [{"name": "teaching", "source": "teaching", "description": "t"}]}
    _act(board, {"action": "searchMarket", "text": ""})
    assert [hit["source"] for hit in board.plugins.market_hits] == ["teaching"]
    market = board._space_document([], {"fileIcon": ""}, (), None)["market"]
    assert "cursor/plugins" in market["label"]  # type: ignore[index]
