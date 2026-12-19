"""Regras do Cursor para a run Claude (D18). Puro: sem SDK, socket nem segredo; só lê arquivos das raízes dadas."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

RULE_LIMIT = 60000
RULES_TITLE = "Regras do Cursor deste espaço"
_SUFFIXES = {".mdc", ".md"}


@dataclass(frozen=True)
class Rule:
    name: str
    text: str
    always: bool = False
    globs: str = ""
    description: str = ""

    @property
    def listed(self) -> bool:
        """Entra em `read_rule` quando não é sempre aplicada e tem `globs` ou `description`."""
        return not self.always and bool(self.globs or self.description)

    @property
    def hint(self) -> str:
        if self.globs:
            return f"leia antes de mexer em arquivos que casem com {self.globs}"
        return self.description


def read_rules(roots: Sequence[str]) -> list[Rule]:
    """`.cursor/rules/**/*.mdc|md` e `.cursorrules` de cada raiz, sem as regras manuais.

    Com mais de uma raiz, o nome leva o nome do diretório (`loja-api/estilo`).
    """
    unique = list(dict.fromkeys(item for item in roots if isinstance(item, str) and item.strip()))
    many = len(unique) > 1
    found: list[Rule] = []
    for raw in unique:
        root = Path(raw)
        prefix = f"{root.name}/" if many else ""
        found.extend(_folder_rules(root, prefix))
    return found


def agents_bridge(roots: Sequence[str]) -> list[Rule]:
    """`AGENTS.md` da raiz só quando a pasta também tem `CLAUDE.md`: sem ele o Claude já lê o `AGENTS.md`."""
    unique = list(dict.fromkeys(item for item in roots if isinstance(item, str) and item.strip()))
    many = len(unique) > 1
    found: list[Rule] = []
    for raw in unique:
        root = Path(raw)
        if not ((root / "CLAUDE.md").is_file() or (root / ".claude" / "CLAUDE.md").is_file()):
            continue
        text = _read(root / "AGENTS.md")
        if text.strip():
            found.append(Rule(f"{root.name}/AGENTS.md" if many else "AGENTS.md", text.strip(), always=True))
    return found


MEMORY_TITLE = "Instruções das pastas deste espaço"


def project_memory(roots: Sequence[str]) -> str:
    """`CLAUDE.md` de cada pasta (ou `AGENTS.md`, sem `CLAUDE.md`) para o `append` do prompt Claude.

    A run não carrega as configurações da pasta (`setting_sources=[]`): o `.claude/settings.json` de um repositório
    clonado teria `env` e hooks sem confiança. Por isso o texto das instruções entra por aqui. Só lê os arquivos da
    própria pasta (`CLAUDE.md`, `.claude/CLAUDE.md`, `AGENTS.md`), sem seguir link simbólico para fora, no limite de
    `RULE_LIMIT`. Não segue `@arquivo` de importação.
    """
    unique = list(dict.fromkeys(item for item in roots if isinstance(item, str) and item.strip()))
    many = len(unique) > 1
    blocks: list[str] = []
    for raw in unique:
        root = Path(raw)
        try:
            resolved = root.resolve()
        except OSError:
            continue
        if not resolved.is_dir():
            continue
        prefix = f"{root.name}/" if many else ""
        # Mesma regra de `agents_bridge`: com `CLAUDE.md` na pasta o `AGENTS.md` só entra pela ponte.
        has_claude = (root / "CLAUDE.md").is_file() or (root / ".claude" / "CLAUDE.md").is_file()
        for name in ("CLAUDE.md", ".claude/CLAUDE.md"):
            text = _own_file(resolved, name).strip()
            if text:
                blocks.append(f"## {prefix}{name}\n\n{text}")
        if not has_claude:
            text = _own_file(resolved, "AGENTS.md").strip()
            if text:
                blocks.append(f"## {prefix}AGENTS.md\n\n{text}")
    if not blocks:
        return ""
    return f"# {MEMORY_TITLE}\n\n" + "\n\n".join(blocks)


def _own_file(root: Path, relative: str) -> str:
    """O texto de um arquivo dentro de `root` (já resolvido); vazio se o link simbólico sai da pasta."""
    path = root / relative
    try:
        target = path.resolve()
    except OSError:
        return ""
    if not target.is_relative_to(root) or not target.is_file():
        return ""
    return _read(target)


def append_text(roots: Sequence[str]) -> str:
    """O texto que vai no `append` do prompt: as regras sempre aplicadas, o `.cursorrules` e o `AGENTS.md` da ponte."""
    chosen = [rule for rule in [*read_rules(roots), *agents_bridge(roots)] if rule.always]
    if not chosen:
        return ""
    blocks = [f"## {rule.name}\n\n{rule.text}" for rule in chosen]
    return f"# {RULES_TITLE}\n\n" + "\n\n".join(blocks)


def listed_rules(roots: Sequence[str]) -> list[dict[str, str]]:
    """As regras de `read_rule`: nome e quando ler (globs ou descrição)."""
    return [{"name": rule.name, "hint": rule.hint} for rule in read_rules(roots) if rule.listed]


def read_rule(roots: Sequence[str], name: str) -> str | None:
    for rule in read_rules(roots):
        if rule.listed and rule.name == name:
            return rule.text[:RULE_LIMIT]
    return None


def _folder_rules(root: Path, prefix: str) -> list[Rule]:
    try:
        resolved = root.resolve()
    except OSError:
        return []
    if not resolved.is_dir():
        return []
    found: list[Rule] = []
    legacy = _read(resolved / ".cursorrules")
    if legacy.strip():
        found.append(Rule(f"{prefix}.cursorrules", legacy.strip(), always=True))
    folder = resolved / ".cursor" / "rules"
    if not folder.is_dir():
        return found
    for path in sorted(folder.rglob("*")):
        if path.suffix not in _SUFFIXES or not path.is_file():
            continue
        try:
            target = path.resolve()
        except OSError:
            continue
        if not target.is_relative_to(folder.resolve()):
            continue
        text = _read(target)
        fields, body = _front(text)
        always = fields.get("alwaysApply", "").lower() == "true"
        globs = fields.get("globs", "")
        description = fields.get("description", "")
        if not (always or globs or description) or not body.strip():
            continue
        stem = target.relative_to(folder.resolve()).with_suffix("").as_posix()
        found.append(Rule(f"{prefix}{stem}", body.strip(), always, globs, description))
    return found


def _read(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")[:RULE_LIMIT]
    except (OSError, UnicodeError):
        return ""


def _front(text: str) -> tuple[dict[str, str], str]:
    """Cabeçalho `---` do Cursor: só `alwaysApply`, `globs` e `description`, em valor simples ou lista."""
    if not text.startswith("---"):
        return {}, text
    end = text.find("\n---", 3)
    if end == -1:
        return {}, text
    fields: dict[str, str] = {}
    key = ""
    items: list[str] = []
    for line in text[3:end].splitlines():
        stripped = line.strip()
        if stripped.startswith("- ") and key:
            items.append(_unquote(stripped[2:]))
            fields[key] = ", ".join(items)
            continue
        if ":" not in line or line[:1].isspace():
            continue
        key, _, value = line.partition(":")
        key = key.strip()
        items = []
        fields[key] = _unquote(value.strip().strip("[]"))
    return fields, text[end + 4 :]


def _unquote(value: str) -> str:
    parts = [part.strip().strip("\"'") for part in value.split(",")]
    return ", ".join(part for part in parts if part)
