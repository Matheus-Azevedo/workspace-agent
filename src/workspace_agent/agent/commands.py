"""Comandos da máquina e dos diretórios de um espaço. Sem socket, sem chave e sem segredo."""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Sequence
from pathlib import Path

Roots = str | Sequence[str]

_SKIP = {
    ".git",
    "node_modules",
    ".venv",
    "venv",
    "__pycache__",
    ".tox",
    ".mypy_cache",
    ".pytest_cache",
    "dist",
    "build",
    ".next",
    "target",
}
_MAX_DEPTH = 8


class FolderCommand:
    def __init__(self, name: str, description: str, body: str, project: str = "") -> None:
        self.name = name
        self.description = description
        self.body = body
        self.project = project

    @property
    def label(self) -> str:
        """Texto abaixo do nome no menu `/`: projeto e, se houver, a descrição."""
        if self.project and self.description:
            return f"{self.project} · {self.description}"
        return self.project or self.description


def user_commands_dir() -> Path:
    return Path.home() / ".cursor" / "commands"


def roots_of(folder_path: Roots) -> list[str]:
    """Uma pasta ou as raízes de um espaço, na ordem, sem repetir e sem vazio."""
    raw = [folder_path] if isinstance(folder_path, str) else list(folder_path)
    return [item for item in dict.fromkeys(raw) if isinstance(item, str) and item.strip()]


def listed_commands(folder_path: Roots) -> list[FolderCommand]:
    """`~/.cursor/commands` e cada `.cursor/commands` sob cada raiz do espaço.

    Inclui projetos filhos (ex. `workspace-agent/.cursor/commands`). Dentro de cada
    `commands/`, subpastas entram no nome (`ops/foo.md` → `/ops/foo`).

    Com o mesmo nome em mais de um projeto, o token fica `/{projeto}/opsx-fluxo`
    para todos com projeto, para a listagem e a expansão não se sobrescreverem.
    """
    collected: list[FolderCommand] = list(_read_dir(user_commands_dir(), ""))
    seen: set[Path] = set()
    for raw in roots_of(folder_path):
        root = Path(raw)
        for found_dir in _command_dirs(root):
            try:
                key = found_dir.resolve()
            except OSError:
                continue
            if key in seen:
                continue
            seen.add(key)
            collected.extend(_read_dir(found_dir, _project_name(root, found_dir)))
    return sorted(_dedupe_names(_first_of_project(collected)), key=lambda item: item.name)


def _first_of_project(items: list[FolderCommand]) -> list[FolderCommand]:
    """No mesmo projeto e nome vale o primeiro."""
    first: dict[tuple[str, str], FolderCommand] = {}
    for item in items:
        first.setdefault((item.project, item.name), item)
    return list(first.values())


def _dedupe_names(items: list[FolderCommand]) -> list[FolderCommand]:
    """Pasta vence máquina no mesmo nome. Vários projetos: `/{projeto}/nome`."""
    groups: dict[str, list[FolderCommand]] = {}
    for item in items:
        groups.setdefault(item.name, []).append(item)
    unique: list[FolderCommand] = []
    for group in groups.values():
        if len(group) == 1:
            unique.append(group[0])
            continue
        from_folder = [item for item in group if item.project]
        if len(from_folder) == 1:
            unique.append(from_folder[0])
            continue
        if len(from_folder) > 1:
            for item in from_folder:
                stem = item.name[1:] if item.name.startswith("/") else item.name
                unique.append(
                    FolderCommand(
                        f"/{_ascii_slug(item.project)}/{stem}",
                        item.description,
                        item.body,
                        item.project,
                    )
                )
            continue
        unique.append(group[0])
    return unique


def _ascii_slug(name: str) -> str:
    """Token de comando só com ASCII: `Justiça` → `Justica`, espaço e símbolo → `-`."""
    plain = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    return re.sub(r"[^A-Za-z0-9._-]+", "-", plain).strip("-") or "projeto"


def _project_name(folder_root: Path, commands_dir: Path) -> str:
    """Nome do projeto dono de `{projeto}/.cursor/commands` (ex. workspace-agent)."""
    try:
        root = folder_root.resolve()
        project = commands_dir.resolve().parent.parent
    except OSError:
        return ""
    if project == root:
        return root.name
    try:
        return project.name
    except OSError:
        return ""


def _is_dir(path: Path) -> bool:
    # Pasta bloqueada (ex.: Cofre Pessoal do OneDrive) dá EIO no stat.
    try:
        return path.is_dir()
    except OSError:
        return False


def _is_file(path: Path) -> bool:
    try:
        return path.is_file()
    except OSError:
        return False


def _command_dirs(root: Path) -> list[Path]:
    """As pastas `.cursor/commands` sob `root`."""
    try:
        resolved = root.resolve()
    except OSError:
        return []
    if not _is_dir(resolved):
        return []
    found: list[Path] = []

    def walk(current: Path, depth: int) -> None:
        if depth > _MAX_DEPTH:
            return
        target = current / ".cursor" / "commands"
        if _is_dir(target):
            found.append(target)
        try:
            entries = list(current.iterdir())
        except OSError:
            return
        children = [item for item in entries if _is_dir(item) and item.name not in _SKIP]
        for child in sorted(children, key=lambda item: item.name.lower()):
            walk(child, depth + 1)

    walk(resolved, 0)
    return sorted(found, key=lambda path: (len(path.parts), str(path).lower()))


def _read_dir(root: Path, project: str) -> list[FolderCommand]:
    try:
        resolved = root.resolve()
    except OSError:
        return []
    if not _is_dir(resolved):
        return []
    found: list[FolderCommand] = []
    for path in sorted(resolved.rglob("*.md")):
        if not _is_file(path):
            continue
        try:
            target = path.resolve()
        except OSError:
            continue
        if not target.is_relative_to(resolved):
            continue
        try:
            text = target.read_text(encoding="utf-8")
        except (OSError, UnicodeError):
            continue
        relative = target.relative_to(resolved).with_suffix("").as_posix()
        name, description, body = _parts(text, relative)
        found.append(FolderCommand(name, description, body, project))
    return found


def expand_command(folder_path: Roots, prompt: str) -> str:
    stripped = prompt.strip()
    if not stripped.startswith("/"):
        return stripped
    token, _, extra = stripped.partition(" ")
    match = next((item for item in listed_commands(folder_path) if item.name == token), None)
    if match is None or match.body == "":
        return stripped
    if extra.strip() == "":
        return match.body
    return f"{match.body}\n\n{extra.strip()}"


def _parts(text: str, stem: str) -> tuple[str, str, str]:
    name = f"/{stem}"
    description = ""
    body = text.strip()
    if text.startswith("---"):
        end = text.find("\n---", 3)
        if end != -1:
            for line in text[3:end].splitlines():
                if line.startswith("name:"):
                    parsed = _value(line)
                    if parsed:
                        name = parsed if parsed.startswith("/") else f"/{parsed}"
                elif line.startswith("description:"):
                    description = _value(line)
            body = text[end + 4 :].strip()
    return name, description, body


def _value(line: str) -> str:
    value = line.split(":", 1)[1].strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in {'"', "'"}:
        return value[1:-1]
    return value
