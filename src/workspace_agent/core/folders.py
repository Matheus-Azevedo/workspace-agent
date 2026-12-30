"""Casos de uso da lista de pastas. O domínio não consulta o disco."""

from __future__ import annotations

import json
import shutil
import subprocess
from collections.abc import Callable
from pathlib import Path

from workspace_agent.core.copy_store import data_home
from workspace_agent.core.domain import Catalog, Folder

Pick = Callable[[], str | None]
IsDir = Callable[[str], bool]
Which = Callable[[str], str | None]
Run = Callable[..., subprocess.CompletedProcess[str]]

_SELECTORS = (
    ("zenity", "--file-selection", "--directory"),
    ("kdialog", "--getexistingdirectory"),
)


def default_folders_path() -> Path:
    return data_home() / "folders.json"


def load_catalog(path: Path) -> Catalog:
    if not path.is_file():
        return Catalog()
    data = json.loads(path.read_text(encoding="utf-8"))
    folders = tuple(Folder(item["name"], item["path"]) for item in data["folders"])
    chosen = data.get("chosen")
    if not isinstance(chosen, str) or chosen.strip() == "":
        chosen = None
    else:
        chosen = chosen.strip()
    return Catalog(folders, chosen)


def save_catalog(path: Path, catalog: Catalog) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "folders": [{"name": item.name, "path": item.path} for item in catalog.list()],
        "chosen": catalog.chosen,
    }
    temporary = path.with_suffix(".json.tmp")
    temporary.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    temporary.replace(path)


def directory_exists(path: str) -> bool:
    return Path(path).is_dir()


def default_pick(
    which: Which = shutil.which,
    run: Run = subprocess.run,
) -> str | None:
    for command in _SELECTORS:
        binary = which(command[0])
        if not binary:
            continue
        completed = run(
            [binary, *command[1:]],
            capture_output=True,
            text=True,
            check=False,
        )
        if completed.returncode != 0:
            return None
        chosen = (completed.stdout or "").strip()
        return chosen or None
    return None


class Folders:
    def __init__(
        self,
        catalog: Catalog,
        path: Path,
        is_dir: IsDir = directory_exists,
    ) -> None:
        self.catalog = catalog
        self.path = path
        self.is_dir = is_dir
        self.pending: str | None = None
        self.form_name: str | None = None
        self.notice: str | None = None
        self.reason: str | None = None

    def list(self) -> tuple[Folder, ...]:
        return self.catalog.list()

    def register(self, name: str, path: str) -> str | None:
        cleaned_path = path.strip()
        absolute = Path(cleaned_path).is_absolute()
        if absolute and not self.is_dir(cleaned_path):
            self._refuse(name, cleaned_path, "missing_path")
            return "missing_path"
        error = self.catalog.add(name, cleaned_path)
        if error:
            self._refuse(name, cleaned_path if absolute else None, error)
            return error
        save_catalog(self.path, self.catalog)
        self.pending = None
        self.form_name = None
        self.notice = None
        self.reason = None
        return None

    def remove(self, name: str) -> str | None:
        error = self.catalog.remove(name)
        if error:
            return error
        save_catalog(self.path, self.catalog)
        return None

    def choose(self, pick: Pick) -> str | None:
        chosen = pick()
        if not chosen or not chosen.strip():
            self.pending = None
            self.form_name = None
            self.reason = None
            return None
        self.pending = chosen.strip()
        self.form_name = Path(self.pending).name
        self.notice = None
        self.reason = None
        return self.pending

    def _refuse(self, name: str, pending: str | None, reason: str) -> None:
        self.notice = "Nada foi gravado."
        self.form_name = name
        self.pending = pending
        self.reason = reason
