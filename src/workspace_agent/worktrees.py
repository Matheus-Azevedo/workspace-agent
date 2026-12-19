"""Worktree do Cursor nos diretórios do espaço. Sem SDK, sem rede e sem segredo."""

from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import sys
from collections.abc import Sequence
from pathlib import Path

Roots = str | Sequence[str]

_KEYS = ("setup-worktree", "setup-worktree-unix", "setup-worktree-windows")
_UNIX = "setup-worktree-unix"
_WINDOWS = "setup-worktree-windows"
_GENERIC = "setup-worktree"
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
AMBIGUOUS = "Há vários repositórios nesta pasta. Use /worktree nome-do-repositório."


def _roots(folder: Roots) -> list[Path]:
    """Uma pasta ou as raízes do espaço; a primeira é a raiz principal."""
    raw = [folder] if isinstance(folder, str) else list(folder)
    return [Path(item) for item in dict.fromkeys(raw) if isinstance(item, str) and item.strip()]


def _main_root(folder: Roots) -> Path | None:
    roots = _roots(folder)
    return roots[0] if roots else None


def interpret(text: str) -> tuple[str, str] | None:
    stripped = text.strip()
    for name in ("/apply-worktree", "/delete-worktree", "/best-of-n", "/worktree"):
        if stripped == name or stripped.startswith(name + " "):
            return name, stripped[len(name) :].strip()
    return None


def digest_of(main: Path) -> str:
    """O nome da pasta das worktrees de um diretório. A migração usa a mesma conta para achar as antigas."""
    return hashlib.sha256(str(main.resolve()).encode("utf-8")).hexdigest()[:12]


class Worktrees:
    def __init__(self, home: Path) -> None:
        self.home = home
        self.last_keys: tuple[str, ...] = ()
        self.last_ran: tuple[str, ...] = ()

    def discover(self, folder: Roots) -> list[Path]:
        """Cada repositório git nas raízes do espaço e nas subpastas delas."""
        found: list[Path] = []
        seen: set[Path] = set()
        for root in _roots(folder):
            if root.is_dir():
                self._walk(root, found, seen)
        return sorted(found, key=lambda item: str(item).lower())

    def _walk(self, root: Path, found: list[Path], seen: set[Path]) -> None:
        root_resolved = root.resolve()

        def walk(current: Path, depth: int) -> None:
            if depth > _MAX_DEPTH:
                return
            try:
                entries = list(current.iterdir())
            except OSError:
                return
            git = current / ".git"
            if git.exists():
                main = self._toplevel(current)
                if main is not None:
                    resolved = main.resolve()
                    if resolved not in seen and (
                        resolved == root_resolved or root_resolved in resolved.parents
                    ):
                        seen.add(resolved)
                        found.append(main)
            children = [item for item in entries if item.is_dir() and item.name not in _SKIP]
            for child in sorted(children, key=lambda item: item.name.lower()):
                walk(child, depth + 1)

        walk(root, 0)

    def repos(self, folder: Roots) -> list[dict[str, str]]:
        rows: list[dict[str, str]] = []
        for main in self.discover(folder):
            relative = self._relative(folder, main)
            if relative in {".", ""}:
                relative = main.name
            rows.append({"name": main.name, "path": str(main), "relative": relative})
        return rows

    def rows(self, folder: Roots) -> list[dict[str, str]]:
        built: list[dict[str, str]] = []
        for main in self.discover(folder):
            for item in self._listed(main):
                built.append({"name": item.name, "path": str(item), "folder": str(main)})
        return built

    def ensure(self, folder: Roots) -> list[dict[str, str]]:
        mains = self.discover(folder)
        main_root = _main_root(folder)
        if not mains or main_root is None:
            return []
        root = main_root.resolve()
        target = next((item for item in mains if item.resolve() == root), None)
        if target is None and len(mains) == 1:
            target = mains[0]
        if target is not None and not self._listed(target):
            self._create(target)
        return self.rows(folder)

    def open_for_chat(self, folder: Roots, hint: str = "") -> str:
        main = self._pick(folder, hint)
        if main is None:
            return ""
        checkout = self._create(main)
        return str(checkout) if checkout is not None else ""

    def pick_repo(self, folder: Roots, hint: str = "") -> Path | None:
        return self._pick(folder, hint)

    def ambiguous(self, folder: Roots, hint: str = "") -> bool:
        """Sem nome, vale o repositório da raiz principal; senão, o único que houver."""
        mains = self.discover(folder)
        main_root = _main_root(folder)
        if hint.strip() or len(mains) <= 1 or main_root is None:
            return False
        return main_root.resolve() not in {item.resolve() for item in mains}

    def apply_to_main(self, folder: Roots, checkout: str) -> bool:
        main = self._repo_of_checkout(folder, checkout)
        target = self._owned(main, checkout) if main is not None else None
        if main is None or target is None:
            return False
        diff = self._git(["diff", "--binary", "HEAD"], target)
        if diff.strip():
            self._git(["apply", "--whitespace=nowarn"], main, diff)
        status = self._git(["status", "--porcelain"], target)
        for line in status.splitlines():
            if not line.startswith("?? "):
                continue
            relative = line[3:].strip()
            source = target / relative
            if not source.is_file():
                continue
            destination = main / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, destination)
        return True

    def delete(self, folder: Roots, checkout: str) -> bool:
        main = self._repo_of_checkout(folder, checkout)
        target = self._owned(main, checkout) if main is not None else None
        if main is None or target is None:
            return False
        self._git(["worktree", "remove", "--force", str(target)], main)
        shutil.rmtree(target, ignore_errors=True)
        return not target.exists()

    def best_of_n(self, folder: Roots, models: list[str], hint: str = "") -> list[dict[str, str]]:
        main = self._pick(folder, hint)
        if main is None:
            return []
        made: list[dict[str, str]] = []
        for model in models:
            cleaned = model.strip()
            if cleaned in {"", "auto"}:
                continue
            checkout = self._create(main)
            if checkout is None:
                continue
            made.append({"name": checkout.name, "path": str(checkout), "model": cleaned, "folder": str(main)})
        return made

    def _pick(self, folder: Roots, hint: str = "") -> Path | None:
        mains = self.discover(folder)
        if not mains:
            return None
        cleaned = hint.strip()
        if cleaned:
            needle = cleaned.lower().rstrip("/")
            for main in mains:
                relative = self._relative(folder, main).lower()
                if needle in {main.name.lower(), relative, str(main).lower(), str(main.resolve()).lower()}:
                    return main
                if relative.endswith("/" + needle) or relative == needle:
                    return main
            return None
        main_root = _main_root(folder)
        root = main_root.resolve() if main_root is not None else None
        for main in mains:
            if main.resolve() == root:
                return main
        if len(mains) == 1:
            return mains[0]
        return None

    def _repo_of_checkout(self, folder: Roots, checkout: str) -> Path | None:
        if not checkout.strip():
            return None
        path = Path(checkout)
        for main in self.discover(folder):
            if self._owned(main, str(path)) is not None:
                return main
        return None

    def _relative(self, folder: Roots, main: Path) -> str:
        """Caminho do repositório dentro da raiz que o contém."""
        resolved = main.resolve()
        for root in _roots(folder):
            try:
                return str(resolved.relative_to(root.resolve()))
            except ValueError:
                continue
        return main.name

    def _toplevel(self, path: Path) -> Path | None:
        raw = self._git(["rev-parse", "--show-toplevel"], path)
        text = raw.strip()
        if not text:
            return None
        found = Path(text)
        return found if found.is_dir() else None

    def _worktree_entries(self, main: Path) -> list[dict[str, object]]:
        raw = self._git(["worktree", "list", "--porcelain"], main)
        entries: list[dict[str, object]] = []
        current: dict[str, object] | None = None
        for line in raw.splitlines():
            if line.startswith("worktree "):
                if current is not None:
                    entries.append(current)
                current = {
                    "path": line[len("worktree ") :].strip(),
                    "branch": "",
                    "detached": False,
                    "head": "",
                }
            elif current is None:
                continue
            elif line.startswith("HEAD "):
                current["head"] = line[len("HEAD ") :].strip()
            elif line.startswith("branch "):
                ref = line[len("branch ") :].strip()
                current["branch"] = ref.removeprefix("refs/heads/")
                current["detached"] = False
            elif line == "detached":
                current["detached"] = True
                if not current.get("branch"):
                    current["branch"] = "detached"
        if current is not None:
            entries.append(current)
        return entries

    def _is_ours(self, main: Path, checkout: Path) -> bool:
        root = self._slug_root(main)
        resolved = checkout.resolve()
        return root in resolved.parents or checkout.parent == root

    def _listed(self, main: Path) -> list[Path]:
        found: list[Path] = []
        for entry in self._worktree_entries(main):
            checkout = Path(str(entry["path"]))
            if checkout.resolve() == main.resolve():
                continue
            if self._is_ours(main, checkout):
                found.append(checkout)
        return found

    def _owned(self, main: Path | None, checkout: str) -> Path | None:
        if main is None or not checkout.strip():
            return None
        path = Path(checkout)
        if path not in self._listed(main):
            return None
        return path

    def _create(self, main: Path) -> Path | None:
        root = self._slug_root(main)
        root.mkdir(parents=True, exist_ok=True)
        counter = root / "next"
        try:
            number = int(counter.read_text(encoding="utf-8").strip())
        except (OSError, ValueError):
            number = 0
        number += 1
        counter.write_text(str(number), encoding="utf-8")
        checkout = root / f"wa-{number}"
        if checkout.exists():
            return None
        if not self._git_ok(["worktree", "add", "--detach", str(checkout), "HEAD"], main):
            shutil.rmtree(checkout, ignore_errors=True)
            return None
        if not checkout.is_dir():
            return None
        self._prepare(main, checkout)
        return checkout

    def _prepare(self, main: Path, checkout: Path) -> None:
        document = self._read_setup(main)
        self.last_keys = _KEYS
        commands = _platform_commands(document)
        self.last_ran = tuple(commands)
        for command in commands:
            subprocess.run(command, cwd=checkout, shell=True, check=False, capture_output=True, text=True)

    def _read_setup(self, main: Path) -> dict[str, object]:
        path = main / ".cursor" / "worktrees.json"
        if not path.is_file():
            return {}
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError):
            return {}
        return data if isinstance(data, dict) else {}

    def _slug_root(self, main: Path) -> Path:
        return self.home / "worktrees" / digest_of(main)

    def _git(self, args: list[str], cwd: Path, stdin: str = "") -> str:
        completed = self._run_git(args, cwd, stdin)
        if completed is None:
            return ""
        return completed.stdout or ""

    def _git_ok(self, args: list[str], cwd: Path) -> bool:
        completed = self._run_git(args, cwd, "")
        return completed is not None and completed.returncode == 0

    def _run_git(self, args: list[str], cwd: Path, stdin: str) -> subprocess.CompletedProcess[str] | None:
        try:
            return subprocess.run(
                ["git", "-C", str(cwd), *args],
                input=stdin,
                check=False,
                capture_output=True,
                text=True,
            )
        except OSError:
            return None


def _platform_commands(document: dict[str, object]) -> list[str]:
    for key in _KEYS:
        document.get(key)
    chosen = document.get(_WINDOWS if sys.platform == "win32" else _UNIX)
    if chosen in (None, "", []):
        chosen = document.get(_GENERIC)
    if isinstance(chosen, str) and chosen.strip():
        return [chosen.strip()]
    if isinstance(chosen, list):
        return [item.strip() for item in chosen if isinstance(item, str) and item.strip()]
    return []

