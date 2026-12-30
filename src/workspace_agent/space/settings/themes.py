"""O tema e os ícones do editor do espaço."""

from __future__ import annotations

from pathlib import Path

from workspace_agent.core.copy_store import _write, read_editor_settings
from workspace_agent.space.settings.context import SpaceContext
from workspace_agent.space.settings.texts import FILE_ICONS, THEMES, THEME_MARK, _ICON_ID, _THEME_NAME
from workspace_agent.tools.gallery import icon_theme_paints


def paint_icons(names: tuple[str, ...], file_icon: str) -> tuple[dict[str, object], ...]:
    show = file_icon != "None"
    painted: list[dict[str, object]] = []
    for name in names:
        folder = "." not in name
        icon = show and (folder or name.endswith(".ts"))
        painted.append({"name": name, "icon": icon})
    return tuple(painted)


class ThemesTab:
    """O tema e os ícones do editor do espaço."""

    def __init__(self, ctx: SpaceContext) -> None:
        self.ctx = ctx

    def _path(self) -> Path:
        return self.ctx.root / "editor" / "User" / "settings.json"

    def current(self) -> dict[str, object]:
        data = read_editor_settings(self._path()) or {}
        stored = data.get("workbench.colorTheme")
        if stored == "Default Dark+":
            stored = _THEME_NAME["darkplus"]
        # Um tema fora da aba (de uma extensão, escolhido no próprio editor) aparece pelo nome, sem cartão marcado.
        other = stored if isinstance(stored, str) and stored and stored not in _THEME_NAME.values() else ""
        current = "" if other else "darkplus"
        for key, label in _THEME_NAME.items():
            if stored == label:
                current = key
        icon_stored = data.get("workbench.iconTheme")
        file_icon = "Material Icon Theme"
        if "workbench.iconTheme" in data and not icon_stored:
            file_icon = "None"
        for label, value in _ICON_ID.items():
            if value and icon_stored == value:
                file_icon = label
        product = data.get("workbench.productIconTheme")
        product_icon = "Default" if product in {None, "", "Default"} else str(product)
        return {
            "current": current,
            "label": other or dict(THEMES)[current],
            "mark": THEME_MARK,
            "options": [{"id": key, "label": label} for key, label in THEMES],
            "fileIcon": file_icon,
            "fileIconId": _ICON_ID[file_icon],
            "fileIconPaints": icon_theme_paints(file_icon, self.ctx.extensions_dir),
            "colorTheme": other or _THEME_NAME[current],
            "fileIcons": list(FILE_ICONS),
            "productIcon": "Default" if product_icon == "Default" else product_icon,
            "productIcons": ["Default"],
        }

    def merge(self, **values: object) -> None:
        path = self._path()
        data = read_editor_settings(path)
        # Arquivo que não dá para ler: quem grava é o editor, que recebe a mesma escolha pela extensão.
        if data is None:
            return
        data.update(values)
        _write(path, data, False)

    def choose(self, theme_id: str) -> str | None:
        label = _THEME_NAME.get(theme_id)
        if label is None:
            return "missing"
        self.merge(**{"workbench.colorTheme": label})
        return None

    def choose_file_icon(self, name: str) -> str | None:
        if name not in _ICON_ID:
            return "missing"
        self.merge(**{"workbench.iconTheme": _ICON_ID[name] or None})
        return None

    def choose_product_icon(self, name: str) -> str | None:
        if name != "Default":
            return "missing"
        self.merge(**{"workbench.productIconTheme": "Default"})
        return None
