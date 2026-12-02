"""Estado do processo e da lista de pastas, sem socket e sem disco."""

from pathlib import Path


class Process:
    def __init__(self) -> None:
        self._running = False

    def mark_up(self) -> None:
        self._running = True

    def mark_stopped(self) -> None:
        self._running = False

    @property
    def running(self) -> bool:
        return self._running


def mark_process_up(process: Process) -> None:
    process.mark_up()


class KeyRecord:
    def __init__(self, name: str, email: str | None) -> None:
        self.name = name
        self.email = email


class KeyGate:
    """Presença da chave, sem o segredo e sem rede."""

    def __init__(self, record: KeyRecord | None = None) -> None:
        self.record = record

    def allows_local_run(self) -> bool:
        return self.record is not None

    def remember(self, name: str, email: str | None) -> None:
        self.record = KeyRecord(name, email)

    def forget(self) -> None:
        self.record = None


class Folder:
    def __init__(self, name: str, path: str) -> None:
        self.name = name
        self.path = path

    def __eq__(self, other: object) -> bool:
        return isinstance(other, Folder) and other.name == self.name and other.path == self.path


class Catalog:
    def __init__(self, folders: tuple[Folder, ...] = ()) -> None:
        self._folders = list(folders)

    def list(self) -> tuple[Folder, ...]:
        return tuple(self._folders)

    def add(self, name: str, path: str) -> str | None:
        cleaned = name.strip()
        if cleaned == "":
            return "empty_name"
        if any(item.name == cleaned for item in self._folders):
            return "duplicate_name"
        if not Path(path).is_absolute():
            return "relative_path"
        self._folders.append(Folder(cleaned, path))
        return None

    def remove(self, name: str) -> str | None:
        cleaned = name.strip()
        for index, item in enumerate(self._folders):
            if item.name == cleaned:
                del self._folders[index]
                return None
        return "missing_name"
