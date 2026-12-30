"""Catálogo e instalação de plugins do marketplace."""

from __future__ import annotations

from pathlib import Path

import pytest

from workspace_agent.tools.plugins import (
    catalog,
    install_marketplace,
    lookup_market_row,
    search,
)


def test_catalog_keeps_third_party_github_sources() -> None:
    rows = catalog(
        {
            "plugins": [
                {"name": "teaching", "source": "teaching", "description": "Aulas."},
                {"name": "gmail", "source": "third_party/gmail", "description": "Gmail MCP."},
                {"name": "bad", "source": "../escape", "description": "x"},
            ]
        }
    )
    assert [row["source"] for row in rows] == ["teaching", "third_party/gmail"]
    assert search(rows, "gmail")[0]["name"] == "gmail"
    assert search(rows, "third_party")[0]["source"] == "third_party/gmail"


def test_catalog_maps_cursor_api_plugins() -> None:
    rows = catalog(
        {
            "plugins": [
                {
                    "id": "1",
                    "name": "gmail",
                    "displayName": "Gmail",
                    "description": "Lê o Gmail.",
                    "gitUrl": "https://github.com/cursor/plugins",
                    "gitPath": "third_party/gmail",
                    "mcpServers": [{"name": "gmail"}],
                    "skills": [],
                },
                {
                    "id": "2",
                    "name": "atlassian",
                    "displayName": "Atlassian",
                    "description": "Jira e Confluence.",
                    "gitUrl": "https://github.com/atlassian/atlassian-mcp-server",
                    "gitPath": ".",
                    "mcpServers": [{"name": "atlassian"}],
                    "skills": [{"name": "triage"}],
                },
                {
                    "id": "3",
                    "name": "datadog",
                    "displayName": "Datadog",
                    "description": "Logs.",
                    "gitUrl": "https://github.com/datadog-labs/cursor-plugin",
                    "mcpServers": [],
                    "skills": [{"name": "logs"}],
                },
            ]
        }
    )
    by_slug = {row["slug"]: row for row in rows}
    assert by_slug["gmail"]["source"] == "gmail"
    assert by_slug["gmail"]["gitPath"] == "third_party/gmail"
    assert by_slug["gmail"]["mcp"] == "1"
    assert by_slug["atlassian"]["name"] == "Atlassian"
    assert by_slug["atlassian"]["gitPath"] == ""
    assert by_slug["atlassian"]["skills"] == "1"
    assert by_slug["datadog"]["gitUrl"].endswith("cursor-plugin")
    assert search(rows, "atlassian")[0]["slug"] == "atlassian"
    assert search(rows, "jira")[0]["slug"] == "atlassian"


def test_install_marketplace_sparse_and_clone(tmp_path: Path) -> None:
    calls: list[list[str]] = []
    repos: dict[str, Path] = {}

    def fake_run(argv: list[str], **_kwargs: object) -> None:
        calls.append(list(argv))
        if argv[:2] == ["git", "clone"] and "--sparse" in argv:
            work = Path(argv[-1])
            work.mkdir(parents=True)
            repos[str(work)] = work
        elif len(argv) >= 6 and argv[1] == "-C" and "sparse-checkout" in argv and argv[4] == "set":
            work = Path(argv[2])
            rel = argv[5]
            folder = work / rel
            folder.mkdir(parents=True)
            (folder / "plugin.json").write_text("{}", encoding="utf-8")
        elif argv[:2] == ["git", "clone"]:
            dest = Path(argv[-1])
            dest.mkdir(parents=True)
            (dest / "plugin.json").write_text("{}", encoding="utf-8")

    sparse = install_marketplace(
        tmp_path,
        "gmail",
        fake_run,
        git_url="https://github.com/cursor/plugins",
        git_path="third_party/gmail",
    )
    assert sparse == tmp_path / "plugins" / "gmail"
    assert (sparse / "plugin.json").is_file()

    cloned = install_marketplace(
        tmp_path,
        "atlassian",
        fake_run,
        git_url="https://github.com/atlassian/atlassian-mcp-server",
        git_path="",
    )
    assert cloned == tmp_path / "plugins" / "atlassian"
    assert any(call[:2] == ["git", "clone"] and "--sparse" not in call for call in calls)

    mono = install_marketplace(tmp_path, "teaching", fake_run)
    assert mono == tmp_path / "plugins" / "teaching"
    assert (mono / "plugin.json").is_file()


def test_lookup_market_row_by_source_or_slug() -> None:
    rows = catalog(
        {
            "plugins": [
                {
                    "name": "gmail",
                    "displayName": "Gmail",
                    "description": "",
                    "gitUrl": "https://github.com/cursor/plugins",
                    "gitPath": "third_party/gmail",
                }
            ]
        }
    )
    assert lookup_market_row(rows, "gmail") is not None
    assert lookup_market_row(rows, "Gmail") is not None
    assert lookup_market_row(rows, "missing") is None


def test_fetch_index_falls_back_to_github(monkeypatch: pytest.MonkeyPatch) -> None:
    from workspace_agent.tools import plugins as mod

    def boom() -> object:
        raise RuntimeError("offline")

    monkeypatch.setattr(mod, "fetch_cursor_api", boom)
    monkeypatch.setattr(
        mod,
        "fetch_github_index",
        lambda: {"plugins": [{"name": "teaching", "source": "teaching", "description": "ok"}]},
    )
    rows = catalog(mod.fetch_index())
    assert rows[0]["source"] == "teaching"
