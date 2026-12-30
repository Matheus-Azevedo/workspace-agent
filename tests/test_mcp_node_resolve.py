"""Resolve node/npx dos MCP stdio sem rede e sem PATH da sessão."""

from __future__ import annotations

import os
from pathlib import Path

from workspace_agent.tools.mcp_servers import find_node, harden_stdio, run_config
from workspace_agent.tools.plugins import plugin_servers


def _exe(path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    path.chmod(0o755)
    return path


def test_find_node_prefers_nvm_without_path(tmp_path: Path) -> None:
    node = _exe(tmp_path / "nvm" / "versions" / "node" / "v24.18.0" / "bin" / "node")
    _exe(tmp_path / "nvm" / "versions" / "node" / "v24.18.0" / "bin" / "npx")
    found = find_node({"PATH": "/usr/bin", "NVM_DIR": str(tmp_path / "nvm")}, home=tmp_path)
    assert found == node


def test_harden_npx_and_plugin_data(tmp_path: Path) -> None:
    node = _exe(tmp_path / "nvm" / "versions" / "node" / "v24.18.0" / "bin" / "node")
    npx = _exe(tmp_path / "nvm" / "versions" / "node" / "v24.18.0" / "bin" / "npx")
    plugin = tmp_path / "plugin"
    plugin.mkdir()
    environ = {"PATH": "/usr/bin", "NVM_DIR": str(tmp_path / "nvm"), "DISPLAY": ":0"}
    hardened = harden_stdio(
        {
            "command": "npx",
            "args": ["--prefix", "${PLUGIN_DATA}", "chrome-devtools-mcp@1.16.0"],
            "cwd": str(plugin),
        },
        plugin_root=str(plugin),
        environ=environ,
        home=tmp_path,
    )
    assert hardened["command"] == str(npx)
    assert hardened["args"] == ["--prefix", str(plugin), "chrome-devtools-mcp@1.16.0"]
    assert str(node.parent) in str(hardened["env"]["PATH"]).split(os.pathsep)
    assert "/usr/bin" in str(hardened["env"]["PATH"])


def test_run_config_hardens_before_session_env(tmp_path: Path) -> None:
    node = _exe(tmp_path / "nvm" / "versions" / "node" / "v24.18.0" / "bin" / "node")
    _exe(tmp_path / "nvm" / "versions" / "node" / "v24.18.0" / "bin" / "npx")
    environ = {
        "PATH": "/usr/bin",
        "NVM_DIR": str(tmp_path / "nvm"),
        "DISPLAY": ":0",
        "WAYLAND_DISPLAY": "wayland-0",
    }
    config = run_config({"command": "npx", "args": ["-y", "pacote"]}, environ=environ)
    assert config is not None
    assert config["command"] == str(node.parent / "npx")
    env = config["env"]
    assert isinstance(env, dict)
    assert env["DISPLAY"] == ":0"
    assert env["WAYLAND_DISPLAY"] == "wayland-0"
    assert str(node.parent) in str(env["PATH"]).split(os.pathsep)


def test_plugin_servers_resolve_npx(tmp_path: Path, monkeypatch) -> None:
    node = _exe(tmp_path / "nvm" / "versions" / "node" / "v24.18.0" / "bin" / "node")
    npx = _exe(tmp_path / "nvm" / "versions" / "node" / "v24.18.0" / "bin" / "npx")
    monkeypatch.setenv("NVM_DIR", str(tmp_path / "nvm"))
    monkeypatch.setenv("PATH", "/usr/bin")
    folder = tmp_path / "devtools"
    folder.mkdir()
    (folder / "mcp.json").write_text(
        '{"mcpServers":{"chrome-devtools":{"command":"npx","args":["--prefix","${PLUGIN_DATA}","pkg"]}}}',
        encoding="utf-8",
    )
    found = plugin_servers(folder)
    assert found["chrome-devtools"]["command"] == str(npx)
    assert found["chrome-devtools"]["args"][1] == str(folder.resolve())
    assert str(node.parent) in str(found["chrome-devtools"]["env"]["PATH"])
