"""Casca da janela. Sem disco, sem socket e sem segredo."""

from __future__ import annotations

import json
from pathlib import Path

_CONTRACT = Path(__file__).resolve().parents[2] / "editor-extension" / "shell.json"
WORKBENCH = {"arquivos", "terminal", "problemas"}


def contract() -> dict[str, object]:
    data = json.loads(_CONTRACT.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        return {}
    return data


def _number(name: str) -> float:
    value = contract()[name]
    return float(value)  # type: ignore[arg-type]


class Chrome:
    def __init__(self, folder: str = "") -> None:
        self.folder = folder
        self.minimized = False
        self.maximized = False
        self.closed = False
        self.pane = "arquivos"
        self.search_open = False
        self.zoom = 1.0
        self.line = 1
        self.column = 1


def zoom_to(current: float, key: str) -> float:
    tenths = int(round(current * 10))
    if key == "0":
        tenths = 10
    elif key in {"-", "_"}:
        tenths -= 1
    elif key in {"+", "="}:
        tenths += 1
    else:
        return current
    low = int(round(_number("zoomMin") * 10))
    high = int(round(_number("zoomMax") * 10))
    tenths = max(low, min(high, tenths))
    return tenths / 10


def on_minimize(chrome: Chrome) -> None:
    chrome.minimized = True


def on_maximize(chrome: Chrome) -> None:
    chrome.minimized = False
    chrome.maximized = not chrome.maximized


def on_close(chrome: Chrome) -> None:
    chrome.minimized = False
    chrome.maximized = False
    chrome.closed = True


def on_reopen(chrome: Chrome) -> None:
    chrome.closed = False
    chrome.minimized = False


def title_visible(chrome: Chrome) -> bool:
    return not chrome.closed and not chrome.minimized


def body_visible(chrome: Chrome) -> bool:
    return not chrome.closed and not chrome.minimized


def status_visible(chrome: Chrome) -> bool:
    return body_visible(chrome)


def chat_mounted(chrome: Chrome) -> bool:
    return not chrome.closed


def show_pane(chrome: Chrome, name: str) -> None:
    panes = contract().get("panes")
    allowed = set(panes) if isinstance(panes, list) else set()
    allowed.add("problemas")
    if name in allowed:
        chrome.pane = name


def open_search(chrome: Chrome) -> None:
    chrome.search_open = True


def title_field_px() -> int:
    return int(_number("fieldPx"))


def files_of(folder: str, tree: dict[str, tuple[str, ...]]) -> tuple[str, ...]:
    return tree.get(folder, ())


def command_list() -> tuple[str, ...]:
    raw = contract().get("commands")
    if not isinstance(raw, list):
        return ()
    return tuple(item for item in raw if isinstance(item, str))


def checkout_marks(branches: tuple[str, ...], current: str) -> tuple[tuple[str, bool], ...]:
    return tuple((name, name == current) for name in branches)


def apply_line(chrome: Chrome, raw: str) -> bool:
    parts = raw.split(":")
    try:
        line = int(parts[0])
    except ValueError:
        return False
    if line < 1:
        return False
    column = 1
    if len(parts) > 1 and parts[1].strip():
        try:
            column = int(parts[1])
        except ValueError:
            column = 1
    if column < 1:
        column = 1
    chrome.line = line
    chrome.column = column
    return True


def line_label(chrome: Chrome) -> str:
    return f"Ln {chrome.line}, Col {chrome.column}"


def host_of(pane: str) -> str:
    if pane in WORKBENCH:
        return "workbench"
    return "extensao"
