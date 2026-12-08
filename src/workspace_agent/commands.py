"""Comandos da máquina e de uma pasta cadastrada. Sem socket, sem chave e sem segredo."""

from __future__ import annotations

from pathlib import Path


class FolderCommand:
    def __init__(self, name: str, description: str, body: str) -> None:
        self.name = name
        self.description = description
        self.body = body


def user_commands_dir() -> Path:
    return Path.home() / ".cursor" / "commands"


def listed_commands(folder_path: str) -> list[FolderCommand]:
    by_name = {item.name: item for item in _read_dir(user_commands_dir())}
    for item in _read_dir(Path(folder_path) / ".cursor" / "commands"):
        by_name[item.name] = item
    return sorted(by_name.values(), key=lambda item: item.name)


def _read_dir(root: Path) -> list[FolderCommand]:
    try:
        resolved = root.resolve()
    except OSError:
        return []
    if not resolved.is_dir():
        return []
    found: list[FolderCommand] = []
    for path in sorted(resolved.glob("*.md")):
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
        name, description, body = _parts(text, path.stem)
        found.append(FolderCommand(name, description, body))
    return found


def expand_command(folder_path: str, prompt: str) -> str:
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
