"""Instala e atualiza a extensão do Claude no Code-OSS do espaço. Sem segredo; Logs nunca recebe URL nem caminho."""

from __future__ import annotations

import shutil
import threading
from collections.abc import Callable
from pathlib import Path

from workspace_agent.tools.gallery import (
    UNSUPPORTED,
    ExtensionRefused,
    GalleryClient,
    StableVersion,
    claude_platform,
    download_stable,
    fetch_stable,
    folder_of,
    installed_folder,
    installed_versions,
    remove_older,
    restore_executables,
)

NAMESPACE = "Anthropic"
NAME = "claude-code"
INSTALLED = "installed"
MISSING = "missing"
INSTALLING = "installing"
UNSUPPORTED_STATE = "unsupported"
CHECK_EVERY = 24 * 60 * 60.0
# Quanto `GET /extensao` espera a primeira instalação do runtime; só a janela pergunta isso, nunca a lista do celular.
FIRST_WAIT = 20.0
NEEDS_REPAIR = "Extensão do Claude com binário sem permissão de execução. O reparo fica para a próxima abertura do espaço."
REPAIRED = "Extensão do Claude reparada: o binário voltou a ser executável."
NOT_INSTALLED = "A extensão do Claude não foi instalada."


def version_phrase(version: str) -> str:
    """A frase fixa que liga um defeito do leitor de sessões a uma versão da extensão."""
    return f"Extensão do Claude na versão {version}."


def update_phrase(version: str) -> str:
    """Versão nova extraída ao lado com a janela aberta: só vale quando a janela recarrega."""
    return f"Extensão do Claude na versão {version} instalada. Vale na próxima abertura da janela."


def _key(version: str) -> tuple[int, ...]:
    parts: list[int] = []
    for piece in version.split("."):
        digits = "".join(char for char in piece if char.isdigit())
        parts.append(int(digits) if digits else 0)
    return tuple(parts)


def _executable_ok(folder: Path) -> bool:
    binaries = folder / "resources" / "native-binary"
    if not binaries.is_dir() or binaries.is_symlink():
        return True
    return all(
        item.stat().st_mode & 0o100 for item in binaries.rglob("*") if item.is_file() and not item.is_symlink()
    )


class ExtensionInstaller:
    """`note(texto, falha)` recebe só a frase fixa da versão ou a recusa curta, nunca URL nem caminho."""

    def __init__(
        self,
        extensions_dir: Path,
        client: GalleryClient,
        machine: str | None = None,
        note: Callable[[str, bool], None] | None = None,
    ) -> None:
        self.extensions_dir = extensions_dir
        self.client = client
        self.platform = claude_platform(machine)
        self._note = note if note is not None else (lambda _text, _failed: None)
        self._lock = threading.Lock()
        self.failure = ""
        self._installing = False
        # Versão nova extraída ao lado, esperando a janela recarregar; zera na subida que limpa as antigas.
        self.pending_version = ""

    def installed_version(self) -> str | None:
        found = installed_versions(self.extensions_dir, NAMESPACE, NAME)
        return max(found, key=_key) if found else None

    def state(self) -> str:
        if self.installed_version() is not None:
            return INSTALLED
        if self.platform is None:
            return UNSUPPORTED_STATE
        return INSTALLING if self._installing else MISSING

    def ensure(self) -> str | None:
        """Instala quando falta. Devolve a frase de falha, ou `None`. Com a extensão no lugar, só registra a versão."""
        with self._lock:
            have = self.installed_version()
            if have is not None:
                # Na subida, antes de a janela abrir, só a versão mais nova fica; as antigas saem agora.
                kept = installed_folder(self.extensions_dir, NAMESPACE, NAME, have)
                if kept is not None:
                    remove_older(self.extensions_dir, NAMESPACE, NAME, kept.name)
                self.pending_version = ""
                self._repair(have)
                self._note(version_phrase(have), False)
                return None
            return self._install(announce=True)

    def retry(self) -> str:
        """Tentar de novo da janela: o mesmo `ensure`. Devolve o estado."""
        self.ensure()
        return self.state()

    def check_update(self) -> str | None:
        """Instala a `latest` estável ao lado. A anterior fica: com a janela aberta, apagá-la quebra o próximo painel."""
        with self._lock:
            have = self.installed_version()
            if have is None:
                return self._install(announce=True)
            # Janela aberta: a pasta em uso não pode ser apagada nem reinstalada; o defeito só vai ao registro.
            folder = installed_folder(self.extensions_dir, NAMESPACE, NAME, have)
            if folder is not None and not _executable_ok(folder):
                self._note(NEEDS_REPAIR, False)
            if self.platform is None:
                return UNSUPPORTED
            return self._install(announce=False, newer_than=have)

    def _install(self, *, announce: bool, newer_than: str | None = None) -> str | None:
        self._installing = newer_than is None
        try:
            return self._install_now(newer_than)
        finally:
            self._installing = False

    def _install_now(self, newer_than: str | None) -> str | None:
        if self.platform is None:
            self.failure = UNSUPPORTED
            self._note(UNSUPPORTED, True)
            return UNSUPPORTED
        try:
            found = fetch_stable(NAMESPACE, NAME, self.platform, self.client)
            if isinstance(found, StableVersion):
                if newer_than is not None and _key(found.version) <= _key(newer_than):
                    # A instalada já é a mais nova (ou passa dela): nada a baixar.
                    return None
                found = download_stable(self.extensions_dir, NAME, found, self.client)
        except (ExtensionRefused, OSError, ValueError, TypeError) as exc:
            reason = exc.reason if isinstance(exc, ExtensionRefused) else NOT_INSTALLED
            return self._failed(reason, newer_than is None)
        if isinstance(found, str):
            return self._failed(found, newer_than is None)
        self.failure = ""
        if newer_than is not None:
            # Atualização com o runtime no ar: as antigas só saem na próxima subida (`ensure`).
            self.pending_version = found.version
            self._note(update_phrase(found.version), False)
            return None
        fresh = installed_folder(self.extensions_dir, NAMESPACE, NAME, found.version)
        remove_older(
            self.extensions_dir,
            NAMESPACE,
            NAME,
            fresh.name if fresh is not None else folder_of(NAMESPACE, NAME, found.version),
        )
        self._note(version_phrase(found.version), False)
        return None

    def _repair(self, version: str) -> None:
        """Binário sem `x` (pacote extraído antes de o modo ser guardado): chmod sem rede; se falhar, reinstala a mesma versão."""
        folder = installed_folder(self.extensions_dir, NAMESPACE, NAME, version)
        if folder is None or _executable_ok(folder):
            return
        if restore_executables(folder) and _executable_ok(folder):
            self._note(REPAIRED, False)
            return
        if self.platform is None:
            return
        shutil.rmtree(folder, ignore_errors=True)
        if self._install(announce=False) is None:
            self._note(REPAIRED, False)

    def _failed(self, reason: str, report: bool) -> str:
        self.failure = reason
        # Falha ao atualizar não é erro de Logs: a instalada segue valendo e a conferência volta no próximo ciclo.
        self._note(reason, report)
        return reason


class UpdateLoop:
    """Confere ao subir e a cada 24 h. `stop_event` injetável (`wait`, `set`, `is_set`): sem sleep real nos testes."""

    def __init__(
        self,
        check: Callable[[], object],
        interval: float = CHECK_EVERY,
        stop_event: threading.Event | None = None,
        first: Callable[[], object] | None = None,
    ) -> None:
        self.check = check
        # A primeira instalação, na mesma thread e antes da conferência: o runtime não espera por ela para atender.
        self.first = first
        self.first_done = threading.Event()
        if first is None:
            self.first_done.set()
        self.interval = interval
        self.stop_event = stop_event if stop_event is not None else threading.Event()
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        self._thread = threading.Thread(target=self._run, name="workspace-agent-extensao", daemon=True)
        self._thread.start()

    def wait_first(self, timeout: float) -> bool:
        """Espera a primeira instalação acabar. Falso se ainda corre depois de `timeout`."""
        return self.first_done.wait(timeout)

    def _run(self) -> None:
        if self.first is not None:
            try:
                self.first()
            except Exception:  # noqa: BLE001 - a instalação nunca derruba o runtime
                pass
            finally:
                self.first_done.set()
        while not self.stop_event.is_set():
            try:
                self.check()
            except Exception:  # noqa: BLE001 - a conferência nunca derruba o runtime
                pass
            if self.stop_event.wait(self.interval):
                return

    def stop(self) -> None:
        self.stop_event.set()
        thread = self._thread
        if thread is not None and thread is not threading.current_thread():
            thread.join(timeout=2)
