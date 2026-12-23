"""MCP, plugins e skills de uma conta do Claude, para as Configurações do espaço com extensão.

A leitura tira dos arquivos só o que a tela mostra; `.credentials.json` nunca é aberto. MCP e plugins mudam só
pelos comandos do Claude Code. Skills não têm comando: o app grava o `SKILL.md`.
"""

from __future__ import annotations

import json
import os
import re
import shlex
import shutil
import subprocess
from collections.abc import Callable
from pathlib import Path
from urllib.parse import urlsplit

SCOPES = ("user", "local", "project")
_NAME = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_-]{0,63}")
_SKILL = re.compile(r"[a-z0-9][a-z0-9-]{0,63}")
_PLUGIN = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.-]*(@[A-Za-z0-9_][A-Za-z0-9_.-]*)?")
_SKILL_LIMIT = 60000
_PLUGIN_OPS = ("install", "enable", "disable", "update", "uninstall")

Run = Callable[..., "subprocess.CompletedProcess[str]"]


class Refused(Exception):
    """A ação não foi feita; a mensagem vai para a tela."""


def _read(path: Path) -> dict[str, object]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError):
        return {}
    return data if isinstance(data, dict) else {}


def _dict(value: object) -> dict[str, object]:
    return value if isinstance(value, dict) else {}


def find_binary(extensions_dirs: tuple[Path, ...]) -> str | None:
    """O `claude` que vem na extensão instalada (a versão mais nova), ou o do PATH."""

    def version(path: Path) -> tuple[int, ...]:
        return tuple(int(part) for part in re.findall(r"\d+", path.parents[2].name))

    for folder in extensions_dirs:
        found = list(folder.glob("[Aa]nthropic.claude-code-*/resources/native-binary/claude"))
        if found:
            return str(max(found, key=version))
    return shutil.which("claude")


class ClaudeConfig:
    def __init__(
        self,
        config: Path,
        *,
        home: Path,
        folders: dict[str, Path],
        binary: str | None,
        run: Run = subprocess.run,
    ) -> None:
        self.config = config
        self.home = home
        self.folders = folders
        self.binary = binary
        self.run = run
        self.default = config == home / ".claude"

    @property
    def state_file(self) -> Path:
        return self.home / ".claude.json" if self.default else self.config / ".claude.json"

    # Leitura

    def _raw_servers(self, scope: str, folder: str) -> dict[str, object]:
        if scope == "user":
            return _dict(_read(self.state_file).get("mcpServers"))
        path = self.folders.get(folder)
        if path is None:
            return {}
        if scope == "project":
            return _dict(_read(path / ".mcp.json").get("mcpServers"))
        projects = _dict(_read(self.state_file).get("projects"))
        return _dict(_dict(projects.get(str(path))).get("mcpServers"))

    def servers(self) -> list[dict[str, str]]:
        places = [("user", "")] + [(scope, name) for name in self.folders for scope in ("local", "project")]
        return [
            {"name": name, "scope": scope, "folder": folder, **_public_server(_dict(entry))}
            for scope, folder in places
            for name, entry in sorted(self._raw_servers(scope, folder).items())
        ]

    def connectors(self) -> list[str]:
        value = _read(self.state_file).get("claudeAiMcpEverConnected")
        return [item for item in value if isinstance(item, str)] if isinstance(value, list) else []

    def _installed(self) -> dict[str, object]:
        return _dict(_read(self.config / "plugins" / "installed_plugins.json").get("plugins"))

    def plugins(self) -> list[dict[str, object]]:
        enabled = _dict(_read(self.config / "settings.json").get("enabledPlugins"))
        return [{"id": name, "enabled": enabled.get(name) is True} for name in sorted(self._installed())]

    def skills(self) -> list[dict[str, object]]:
        rows: list[dict[str, object]] = []
        own = self.config / "skills"
        rows += self._skill_rows(own.glob("*/SKILL.md"), "account", "", True)
        rows += self._skill_rows(own.glob("synced/*/*/SKILL.md"), "synced", "", False)
        for name, path in self.folders.items():
            rows += self._skill_rows(path.glob(".claude/skills/*/SKILL.md"), "project", name, True)
        for plugin, records in sorted(self._installed().items()):
            for record in records if isinstance(records, list) else []:
                where = _dict(record).get("installPath")
                if isinstance(where, str):
                    rows += self._skill_rows(Path(where).glob("skills/*/SKILL.md"), "plugin", plugin, False)
        return rows

    def _skill_rows(self, files, group: str, folder: str, editable: bool) -> list[dict[str, object]]:
        rows: list[dict[str, object]] = []
        for skill in sorted(files):
            if group == "account" and skill.parent.name == "synced":
                continue
            try:
                head = skill.read_text(encoding="utf-8")[:4000]
            except (OSError, UnicodeError):
                head = ""
            rows.append(
                {
                    "name": skill.parent.name,
                    "group": group,
                    "folder": folder,
                    "summary": _description(head),
                    "editable": editable and not (skill.is_symlink() or skill.parent.is_symlink()),
                }
            )
        return rows

    # Comandos do Claude Code

    def _env(self) -> dict[str, str]:
        env = dict(os.environ)
        for key in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "CLAUDE_CONFIG_DIR"):
            env.pop(key, None)
        if not self.default:
            env["CLAUDE_CONFIG_DIR"] = str(self.config)
        return env

    def _cwd(self, scope: str, folder: str) -> Path:
        if scope == "user":
            return self.home
        path = self.folders.get(folder)
        if path is None:
            raise Refused("Escolha um diretório do espaço.")
        return path

    def _cli(self, args: list[str], *, cwd: Path, stdin: str | None = None, timeout: int = 60) -> None:
        if not self.binary:
            raise Refused("O Claude Code não foi encontrado nesta máquina.")
        try:
            done = self.run(
                [self.binary, *args],
                cwd=str(cwd),
                env=self._env(),
                input=stdin if stdin is not None else "",
                capture_output=True,
                text=True,
                timeout=timeout,
            )
        except (OSError, subprocess.TimeoutExpired):
            raise Refused("O Claude Code não respondeu.") from None
        if done.returncode != 0:
            if "inside a Claude Code session" in (done.stderr or ""):
                raise Refused("O workspace foi aberto de dentro de uma sessão do Claude Code. Abra-o pelo atalho.")
            # A saída pode repetir o que foi digitado: só a primeira linha, e nunca quando houve stdin.
            lines = (done.stderr or done.stdout or "").strip().splitlines()
            detail = lines[0][:200] if lines and stdin is None else ""
            raise Refused(f"O Claude Code recusou. {detail}".strip())

    def save_server(self, action: dict[str, object]) -> None:
        """Adiciona, ou edita quando `editing` vem: remove e adiciona, devolvendo o anterior se falhar."""
        name, scope, folder = _target(action)
        cwd = self._cwd(scope, folder)
        editing = action.get("editing") is True
        current = _dict(self._raw_servers(scope, folder).get(name))
        if editing and not current:
            raise Refused("Esse servidor não existe mais.")
        if not editing and current:
            raise Refused("Já existe um servidor com esse nome.")
        entry = _entry(action, current)
        if editing:
            self._cli(["mcp", "remove", name, "-s", scope], cwd=cwd)
        add = ["mcp", "add-json", name, "-", "-s", scope]
        try:
            self._cli(add, cwd=cwd, stdin=json.dumps(entry))
        except Refused:
            if editing:
                self._cli(add, cwd=cwd, stdin=json.dumps(current))
            raise

    def remove_server(self, action: dict[str, object]) -> None:
        name, scope, folder = _target(action)
        self._cli(["mcp", "remove", name, "-s", scope], cwd=self._cwd(scope, folder))

    def login_command(self, action: dict[str, object], verb: str) -> tuple[str, str]:
        """O login abre o navegador e pode perguntar algo: roda num terminal da janela."""
        name, scope, folder = _target(action)
        if not self.binary:
            raise Refused("O Claude Code não foi encontrado nesta máquina.")
        prefix = [] if self.default else [f"CLAUDE_CONFIG_DIR={shlex.quote(str(self.config))}"]
        command = " ".join([*prefix, shlex.quote(self.binary), "mcp", verb, shlex.quote(name)])
        return command, str(self._cwd(scope, folder))

    def plugin(self, op: str, name: str) -> None:
        if op not in _PLUGIN_OPS or not _PLUGIN.fullmatch(name):
            raise Refused("Informe o plugin como nome@marketplace.")
        self._cli(["plugin", op, name], cwd=self.home, timeout=300)

    def add_marketplace(self, source: str) -> None:
        if not source or source.startswith("-"):
            raise Refused("Informe o endereço do marketplace.")
        self._cli(["plugin", "marketplace", "add", source], cwd=self.home, timeout=300)

    # Skills

    def _skill_file(self, action: dict[str, object]) -> Path:
        name = str(action.get("name") or "")
        if not _SKILL.fullmatch(name) or name == "synced":
            raise Refused("Use letras minúsculas, números e hífen no nome da skill.")
        if action.get("group") == "account":
            base = self.config / "skills"
        else:
            path = self.folders.get(str(action.get("folder") or ""))
            if action.get("group") != "project" or path is None:
                raise Refused("Essa skill é só de leitura.")
            base = path / ".claude" / "skills"
        skill = base / name / "SKILL.md"
        if base.is_symlink() or skill.parent.is_symlink() or skill.is_symlink():
            raise Refused("Essa skill é um link: edite o original.")
        return skill

    def read_skill(self, action: dict[str, object]) -> str:
        try:
            return self._skill_file(action).read_text(encoding="utf-8")
        except (OSError, UnicodeError):
            raise Refused("Não foi possível ler a skill.") from None

    def save_skill(self, action: dict[str, object]) -> None:
        skill = self._skill_file(action)
        content = str(action.get("content") or "")
        if not content.strip() or len(content) > _SKILL_LIMIT:
            raise Refused("O texto da skill está vazio ou grande demais.")
        if action.get("editing") is not True and skill.exists():
            raise Refused("Já existe uma skill com esse nome.")
        skill.parent.mkdir(parents=True, exist_ok=True)
        skill.write_text(content, encoding="utf-8")

    def delete_skill(self, action: dict[str, object]) -> None:
        skill = self._skill_file(action)
        if not skill.is_file():
            raise Refused("Essa skill não existe mais.")
        shutil.rmtree(skill.parent)


def _target(action: dict[str, object]) -> tuple[str, str, str]:
    name = str(action.get("name") or "")
    scope = str(action.get("scope") or "user")
    if not _NAME.fullmatch(name) or scope not in SCOPES:
        raise Refused("Use letras, números, hífen e sublinhado no nome do servidor.")
    return name, scope, str(action.get("folder") or "") if scope != "user" else ""


def _host(url: str) -> str:
    try:
        return urlsplit(url).hostname or ""
    except ValueError:
        return ""


def _public_server(entry: dict[str, object]) -> dict[str, str]:
    """Tipo e alvo. Argumentos, variáveis, cabeçalhos e a query do endereço podem ter segredo: não saem."""
    url = entry.get("url")
    if isinstance(url, str):
        return {"transport": str(entry.get("type") or "http"), "target": _host(url)}
    return {"transport": "stdio", "target": Path(str(entry.get("command") or "")).name}


def _entry(action: dict[str, object], current: dict[str, object]) -> dict[str, object]:
    """A entrada nova. Campo vazio mantém o anterior só quando o programa ou o host não mudam."""
    transport = str(action.get("transport") or "stdio")
    pairs = str(action.get("secrets") or "")
    if transport == "stdio":
        try:
            words = shlex.split(str(action.get("command") or ""))
        except ValueError:
            raise Refused("O comando tem aspas sem fechar.") from None
        if words:
            entry: dict[str, object] = {"type": "stdio", "command": words[0], "args": words[1:]}
        elif current.get("command"):
            entry = {"type": "stdio", "command": current["command"], "args": current.get("args") or []}
        else:
            raise Refused("Informe o comando do servidor.")
        same = entry["command"] == current.get("command") and entry["args"] == (current.get("args") or [])
        field, separator = "env", "="
    elif transport in {"http", "sse"}:
        url = str(action.get("url") or "").strip() or str(current.get("url") or "")
        if urlsplit(url).scheme not in {"http", "https"} or not _host(url):
            raise Refused("Informe o endereço do servidor.")
        entry = {"type": transport, "url": url}
        old = urlsplit(str(current.get("url") or ""))
        same = (old.scheme, old.netloc) == (urlsplit(url).scheme, urlsplit(url).netloc)
        field, separator = "headers", ":"
    else:
        raise Refused("Tipo de servidor desconhecido.")
    values = {}
    for item in pairs.split(";"):
        key, found, value = item.partition(separator)
        if found and key.strip():
            values[key.strip()] = value.strip()
    if values:
        entry[field] = values
    elif same and current.get(field):
        entry[field] = current[field]
    elif current.get(field):
        raise Refused("O destino mudou: digite de novo as variáveis ou o cabeçalho.")
    return entry


def _description(text: str) -> str:
    match = re.search(r"^description:[ \t]*(.*(?:\n[ \t]+.*)*)", text, re.MULTILINE)
    if not match:
        return ""
    value = " ".join(match.group(1).split()).lstrip(">|- ").strip("\"'").replace('\\"', '"')
    return value.split(". ")[0][:200]
