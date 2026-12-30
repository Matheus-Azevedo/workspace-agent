"""As skills que a run do espaço usa."""

from __future__ import annotations

from pathlib import Path

from workspace_agent.core.copy_store import _write
from workspace_agent.space.settings.context import Shelf, SpaceContext, _read_json
from workspace_agent.space.settings.texts import EMPTY_SKILLS, SKILL_LIMIT
from workspace_agent.tools import plugins


def machine_skill_roots() -> tuple[Path, Path, Path]:
    home = Path.home()
    return (
        home / ".cursor" / "skills-cursor",
        home / ".cursor" / "plugins" / "cache",
        home / ".agents" / "skills",
    )


def _skill_summary(text: str) -> str:
    if text.startswith("---"):
        end = text.find("\n---", 3)
        head = text[3:end] if end != -1 else ""
        lines = head.splitlines()
        for index, line in enumerate(lines):
            if line.startswith("description:"):
                value = line.split(":", 1)[1].strip()
                if value[:1] in {">", "|"}:
                    block: list[str] = []
                    for follow in lines[index + 1 :]:
                        if follow.strip() and not follow[:1].isspace():
                            break
                        block.append(follow.strip())
                    value = " ".join(part for part in block if part)
                value = value.strip("\"'")
                sentence = value.split(".")[0].strip()
                return sentence or value
    for line in text.splitlines():
        cleaned = line.strip()
        if cleaned and not cleaned.startswith("#") and not cleaned.startswith("---"):
            return cleaned
    return ""


def discover_skills(
    editor: Path | None,
    plugins: Path | None,
    agent: Path | None,
) -> tuple[dict[str, str], ...]:
    found: list[dict[str, str]] = []
    found.extend(_skills_under(editor, "editor"))
    found.extend(_plugin_skills(plugins))
    found.extend(_skills_under(agent, "agent"))
    return tuple(found)


def _skills_under(folder: Path | None, group: str) -> list[dict[str, str]]:
    if folder is None or not folder.is_dir():
        return []
    rows: list[dict[str, str]] = []
    for skill in sorted(folder.rglob("SKILL.md")):
        if "v1" in skill.parts:
            continue
        rows.append(_skill_row(skill, group))
    return rows


def _plugin_skills(folder: Path | None) -> list[dict[str, str]]:
    if folder is None or not folder.is_dir():
        return []
    rows: list[dict[str, str]] = []
    for skill in sorted(folder.rglob("SKILL.md")):
        if "v1" in skill.parts or "skills" not in skill.parts:
            continue
        index = skill.parts.index("skills")
        group = skill.parts[index - 2] if index >= 2 else "plugin"
        rows.append(_skill_row(skill, group))
    return rows


def _skill_row(skill: Path, group: str) -> dict[str, str]:
    try:
        text = skill.read_text(encoding="utf-8")[:4000]
    except (OSError, UnicodeError):
        text = ""
    return {
        "group": group,
        "name": skill.parent.name,
        "summary": _skill_summary(text),
        "path": str(skill),
    }


class SkillsTab:
    """As skills que a run do espaço usa."""

    def __init__(self, ctx: SpaceContext, shelf: Shelf, installed: tuple[dict[str, str], ...]) -> None:
        self.ctx = ctx
        self.shelf = shelf
        self.installed = installed

    def _document(self) -> dict[str, object]:
        return _read_json(self.ctx.root / "skills.json")

    def _disabled(self) -> set[str]:
        raw = self._document().get("disabled")
        if not isinstance(raw, list):
            return set()
        return {item for item in raw if isinstance(item, str)}

    def personal_dir(self) -> Path:
        return self.ctx.machine_root / "pessoal"

    def _personal(self) -> list[dict[str, str]]:
        folder = self.personal_dir()
        rows: list[dict[str, str]] = []
        if not folder.is_dir():
            return rows
        for skill in sorted(folder.glob("*/SKILL.md")):
            try:
                text = skill.read_text(encoding="utf-8")[:4000]
            except (OSError, UnicodeError):
                text = ""
            rows.append({"name": skill.parent.name, "summary": _skill_summary(text), "path": str(skill)})
        return rows

    def _write(self, disabled: set[str]) -> None:
        _write(self.ctx.root / "skills.json", {"disabled": sorted(disabled)}, False)

    def listed(self) -> dict[str, object]:
        disabled = self._disabled()
        buckets: dict[str, list[dict[str, object]]] = {
            "editor": [],
            "agent": [],
            "personal": [],
        }
        plugins: dict[str, list[dict[str, object]]] = {}
        for item in self.installed:
            group = item.get("group") or "editor"
            name = item.get("name") or ""
            row: dict[str, object] = {
                "name": name,
                "summary": item.get("summary") or "",
                "enabled": name not in disabled,
                "path": item.get("path") or "",
            }
            if group in buckets:
                buckets[group].append(row)
            else:
                plugins.setdefault("" if group == "plugin" else group, []).append(row)
        for item in self._from_plugins():
            plugins.setdefault(item["group"], []).append(
                {
                    "name": item["name"],
                    "summary": item["summary"],
                    "enabled": item["name"] not in disabled,
                    "path": item["path"],
                }
            )
        personal = [
            {
                "name": item["name"],
                "summary": item["summary"],
                "enabled": item["name"] not in disabled,
                "path": item.get("path") or "",
            }
            for item in self._personal()
        ]
        buckets["personal"] = personal
        plugin_groups = [
            {
                "id": "plugin",
                "label": f"Plugin {source[:1].upper()}{source[1:]}".strip(),
                "items": rows,
            }
            for source, rows in plugins.items()
        ] or [{"id": "plugin", "label": "Plugin", "items": []}]
        return {
            "groups": [
                {"id": "editor", "label": "Cursor", "items": buckets["editor"]},
                *plugin_groups,
                {"id": "agent", "label": "Agente", "items": buckets["agent"]},
                {"id": "personal", "label": "Suas", "items": buckets["personal"]},
            ],
            "personalEmpty": not personal,
            "emptyText": EMPTY_SKILLS,
            "add": "Adicionar skill",
        }

    def none(self) -> dict[str, object]:
        """Espaço com extensão: a aba Skills só mostra o aviso; nada é lido nem gravado."""
        return {
            "groups": [],
            "personalEmpty": True,
            "emptyText": "",
            "add": "",
        }

    def _from_plugins(self) -> list[dict[str, str]]:
        rows: list[dict[str, str]] = []
        for item in self.shelf.plugins_on(self.ctx.own_account()):
            folder = Path(str(item["path"]))
            for skill in plugins.plugin_skills(folder) if folder.is_dir() else []:
                row = _skill_row(skill, str(item.get("name") or "plugin"))
                rows.append(row)
        return rows

    def for_run(self) -> list[dict[str, str]]:
        """As skills ligadas que a run pode ler: editor, plugins, agente e a pasta da pessoa."""
        disabled = self._disabled()
        rows: list[dict[str, str]] = []
        seen: set[str] = set()
        candidates = [
            *[
                {"name": str(i.get("name") or ""), "summary": str(i.get("summary") or ""), "path": str(i.get("path") or "")}
                for i in self.installed
            ],
            *self._from_plugins(),
            *self._personal(),
        ]
        for item in candidates:
            name = item["name"]
            if not name or name in disabled or name in seen or not item.get("path"):
                continue
            seen.add(name)
            rows.append({"name": name, "summary": item.get("summary") or "", "path": item["path"]})
        return rows

    def read(self, name: str) -> str | None:
        for item in self.for_run():
            if item["name"] == name:
                try:
                    return Path(item["path"]).read_text(encoding="utf-8")[:SKILL_LIMIT]
                except (OSError, UnicodeError):
                    return None
        return None

    def toggle(self, name: str) -> str | None:
        disabled = self._disabled()
        if name in disabled:
            disabled.remove(name)
        else:
            disabled.add(name)
        self._write(disabled)
        return None

    def add(self, name: str) -> str | None:
        cleaned = name.strip()
        if not cleaned or "/" in cleaned or cleaned in {".", ".."}:
            return "empty"
        folder = self.personal_dir() / cleaned
        folder.mkdir(parents=True, exist_ok=True)
        skill = folder / "SKILL.md"
        if not skill.exists():
            skill.write_text(f"---\nname: {cleaned}\ndescription: \n---\n", encoding="utf-8")
        disabled = self._disabled()
        disabled.discard(cleaned)
        self._write(disabled)
        return None
