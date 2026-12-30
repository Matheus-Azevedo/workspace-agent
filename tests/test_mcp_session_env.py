"""Ambiente de sessão gráfica nos MCP stdio — sem rede."""

from __future__ import annotations

from workspace_agent.tools.mcp_servers import run_config, session_env


def test_session_env_only_keeps_present_keys() -> None:
    found = session_env(
        {
            "DISPLAY": ":0",
            "WAYLAND_DISPLAY": "wayland-0",
            "XAUTHORITY": "/tmp/xauth",
            "PATH": "/usr/bin",
            "OTHER": "no",
        }
    )
    assert found == {
        "DISPLAY": ":0",
        "WAYLAND_DISPLAY": "wayland-0",
        "XAUTHORITY": "/tmp/xauth",
        "PATH": "/usr/bin",
    }
    assert "OTHER" not in found
    assert "DBUS_SESSION_BUS_ADDRESS" not in found


def test_run_config_stdio_without_own_env_gets_session(tmp_path) -> None:
    # Sem nvm no ambiente do teste: isola o merge da sessão do resolve do Node.
    environ = {
        "DISPLAY": ":0",
        "WAYLAND_DISPLAY": "wayland-0",
        "XAUTHORITY": "/tmp/xauth",
        "PATH": "/usr/bin",
        "NVM_DIR": str(tmp_path / "nvm-vazio"),
        "XDG_DATA_HOME": str(tmp_path / "share"),
    }
    config = run_config(
        {"command": "echo", "args": ["ok"]},
        environ=environ,
    )
    assert config is not None
    env = config["env"]
    assert isinstance(env, dict)
    assert env["DISPLAY"] == ":0"
    assert env["WAYLAND_DISPLAY"] == "wayland-0"
    assert env["XAUTHORITY"] == "/tmp/xauth"
    assert env["PATH"] == "/usr/bin"


def test_run_config_stored_display_wins_and_keeps_wayland(tmp_path) -> None:
    environ = {
        "DISPLAY": ":0",
        "WAYLAND_DISPLAY": "wayland-0",
        "XAUTHORITY": "/tmp/xauth",
        "PATH": "/usr/bin",
        "NVM_DIR": str(tmp_path / "nvm-vazio"),
        "XDG_DATA_HOME": str(tmp_path / "share"),
    }
    config = run_config(
        {
            "command": "echo",
            "args": ["ok"],
            "env": {"DISPLAY": ":1"},
        },
        environ=environ,
    )
    assert config is not None
    env = config["env"]
    assert isinstance(env, dict)
    assert env["DISPLAY"] == ":1"
    assert env["WAYLAND_DISPLAY"] == "wayland-0"
    assert env["XAUTHORITY"] == "/tmp/xauth"
