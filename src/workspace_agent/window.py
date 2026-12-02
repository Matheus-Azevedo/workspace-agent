"""Abre a página desta subida no Chrome ou no Edge, em modo aplicativo."""

from __future__ import annotations

import os
from collections.abc import Callable
from pathlib import Path

BROWSERS = (
    "google-chrome",
    "google-chrome-stable",
    "microsoft-edge",
    "microsoft-edge-stable",
)

Launch = Callable[[list[str]], object]
Which = Callable[[str], str | None]


def default_profile_dir() -> Path:
    base = os.environ.get("XDG_DATA_HOME")
    root = Path(base) if base else Path.home() / ".local" / "share"
    return root / "workspace-agent" / "window-profile"


def find_browser(which: Which) -> str | None:
    for name in BROWSERS:
        found = which(name)
        if found:
            return found
    return None


def open_window(
    url: str,
    *,
    launch: Launch,
    which: Which,
    profile_dir: Path,
) -> bool:
    browser = find_browser(which)
    if browser is None:
        return False
    profile_dir.mkdir(parents=True, exist_ok=True)
    launch(
        [
            browser,
            f"--app={url}",
            f"--user-data-dir={profile_dir}",
        ]
    )
    return True
