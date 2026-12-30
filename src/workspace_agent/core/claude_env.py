"""O que uma sessão do Claude Code de fora deixa no ambiente e não pode passar adiante."""

from __future__ import annotations

from collections.abc import Mapping


def inherited_from_claude(source: Mapping[str, str]) -> tuple[str, ...]:
    """Chave da Anthropic, `CLAUDECODE`, `CLAUDE_*` (socket, token e pid da sessão) e a pasta de outra conta."""
    names = ["ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "CLAUDECODE"]
    names += sorted(name for name in source if name.startswith("CLAUDE_") and name != "CLAUDE_CONFIG_DIR")
    names.append("CLAUDE_CONFIG_DIR")
    return tuple(names)
