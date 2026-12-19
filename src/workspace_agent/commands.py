"""Comandos da máquina e dos diretórios de um espaço. Sem socket, sem chave e sem segredo."""

from __future__ import annotations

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
    def __init__(self, name: str, description: str, body: str, project: str = "", rank: int = 0) -> None:
        self.name = name
        self.description = description
        self.body = body
        self.project = project
        # 0 vem de `.cursor`, 1 de `.claude`: com o mesmo nome e projeto, `.claude` vence.
        self.rank = rank

    @property
    def label(self) -> str:
        """Texto abaixo do nome no menu `/`: projeto e, se houver, a descrição."""
        if self.project and self.description:
            return f"{self.project} · {self.description}"
        return self.project or self.description


def user_commands_dir() -> Path:
    return Path.home() / ".cursor" / "commands"


def claude_commands_dir() -> Path:
    return Path.home() / ".claude" / "commands"


def roots_of(folder_path: Roots) -> list[str]:
    """Uma pasta ou as raízes de um espaço, na ordem, sem repetir e sem vazio."""
    raw = [folder_path] if isinstance(folder_path, str) else list(folder_path)
    return [item for item in dict.fromkeys(raw) if isinstance(item, str) and item.strip()]


def listed_commands(folder_path: Roots, provider: str = "cursor") -> list[FolderCommand]:
    """`~/.cursor/commands` e cada `.cursor/commands` sob cada raiz do espaço.

    Inclui projetos filhos (ex. `workspace-agent/.cursor/commands`). Dentro de cada
    `commands/`, subpastas entram no nome (`ops/foo.md` → `/ops/foo`).

    Com `provider == "claude"` soma `~/.claude/commands`, `.claude/commands` e as skills de
    `.claude/skills/<nome>/SKILL.md` de cada diretório. Com `cursor`, nada de `.claude` é lido.

    Com o mesmo nome em mais de um projeto, o token fica `/{projeto}/opsx-fluxo`
    para todos com projeto, para a listagem e a expansão não se sobrescreverem.
    """
    claude = provider == "claude"
    collected: list[FolderCommand] = list(_read_dir(user_commands_dir(), ""))
    if claude:
        collected.extend(_read_dir(claude_commands_dir(), "", 1))
    seen: set[Path] = set()
    for raw in roots_of(folder_path):
        root = Path(raw)
        for found_dir, kind in _folder_dirs(root, claude):
            try:
                key = found_dir.resolve()
            except OSError:
                continue
            if key in seen:
                continue
            seen.add(key)
            project = _project_name(root, found_dir)
            if kind == "skills":
                collected.extend(_read_skills(found_dir, project))
            else:
                collected.extend(_read_dir(found_dir, project, 1 if kind == "claude" else 0))
    return sorted(_dedupe_names(_strongest(collected)), key=lambda item: item.name)


def _strongest(items: list[FolderCommand]) -> list[FolderCommand]:
    """No mesmo projeto e nome, `.claude` vence `.cursor`."""
    best: dict[tuple[str, str], FolderCommand] = {}
    for item in items:
        key = (item.project, item.name)
        current = best.get(key)
        if current is None or item.rank > current.rank:
            best[key] = item
    return list(best.values())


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
                        f"/{item.project}/{stem}",
                        item.description,
                        item.body,
                        item.project,
                        item.rank,
                    )
                )
            continue
        unique.append(group[0])
    return unique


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


_KINDS = (("cursor", (".cursor", "commands")), ("claude", (".claude", "commands")), ("skills", (".claude", "skills")))


def _folder_dirs(root: Path, claude: bool) -> list[tuple[Path, str]]:
    """Pastas de comandos (e, no Claude, de skills) sob `root`, com o tipo de cada uma."""
    try:
        resolved = root.resolve()
    except OSError:
        return []
    if not resolved.is_dir():
        return []
    kinds = _KINDS if claude else _KINDS[:1]
    found: list[tuple[Path, str]] = []

    def walk(current: Path, depth: int) -> None:
        if depth > _MAX_DEPTH:
            return
        for kind, parts in kinds:
            target = current.joinpath(*parts)
            if target.is_dir():
                found.append((target, kind))
        try:
            entries = list(current.iterdir())
        except OSError:
            return
        children = [item for item in entries if item.is_dir() and item.name not in _SKIP]
        for child in sorted(children, key=lambda item: item.name.lower()):
            walk(child, depth + 1)

    walk(resolved, 0)
    return sorted(found, key=lambda pair: (len(pair[0].parts), str(pair[0]).lower()))


def _read_skills(skills_dir: Path, project: str) -> list[FolderCommand]:
    """`<skills>/<nome>/SKILL.md` como comando `/nome`, com o texto inteiro do arquivo."""
    try:
        resolved = skills_dir.resolve()
    except OSError:
        return []
    found: list[FolderCommand] = []
    for path in sorted(resolved.glob("*/SKILL.md")):
        try:
            target = path.resolve()
            if not target.is_relative_to(resolved):
                continue
            text = target.read_text(encoding="utf-8")
        except (OSError, UnicodeError):
            continue
        _name, description, _body = _parts(text, path.parent.name)
        found.append(FolderCommand(f"/{path.parent.name}", description, text.strip(), project, 1))
    return found


def _read_dir(root: Path, project: str, rank: int = 0) -> list[FolderCommand]:
    try:
        resolved = root.resolve()
    except OSError:
        return []
    if not resolved.is_dir():
        return []
    found: list[FolderCommand] = []
    for path in sorted(resolved.rglob("*.md")):
        if not path.is_file():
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
        found.append(FolderCommand(name, description, body, project, rank))
    return found


def expand_command(folder_path: Roots, prompt: str, provider: str = "cursor") -> str:
    stripped = prompt.strip()
    if not stripped.startswith("/"):
        return stripped
    token, _, extra = stripped.partition(" ")
    match = next((item for item in listed_commands(folder_path, provider) if item.name == token), None)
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
