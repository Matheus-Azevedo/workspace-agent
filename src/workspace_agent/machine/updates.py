"""Atualizações: o que está instalado e a última versão publicada no GitHub. Aqui só se procura; nada é instalado.

A busca é um GET público, sem conta nem dado da pessoa ou do computador. Cada versão publicada traz um
`versao.json` com a versão do editor e o arquivo a baixar. A mesma ficha, na raiz de uma cópia instalada,
diz que ela veio de uma versão publicada; sem a ficha, ou com `.git`, a cópia é de desenvolvimento.
"""

from __future__ import annotations

import json
import re
import threading
import time
import urllib.error
import urllib.request
from collections.abc import Callable
from dataclasses import asdict, dataclass
from datetime import date, datetime
from pathlib import Path

from workspace_agent.claude.extension_install import NAME, NAMESPACE
from workspace_agent.core import spaces
from workspace_agent.core.domain import is_extension
from workspace_agent.tools.gallery import installed_versions

REPO = "Matheus-Azevedo/workspace-agent"
APP_REPO = "Matheus-Azevedo/cloud-agent"
APP_PAGE = f"https://github.com/{APP_REPO}/releases"
APP_LATEST = f"https://api.github.com/repos/{APP_REPO}/releases/latest"
# O nome não muda entre versões: o QR code da página Celular é um desenho fixo deste endereço.
APP_FILE = "cloud-agent.apk"
LATEST = f"https://api.github.com/repos/{REPO}/releases/latest"
DOWNLOADS = f"https://github.com/{REPO}/releases/download/"
MANIFEST = "versao.json"
STATE_FILE = "atualizacoes.json"
CHECK_EVERY = 24 * 60 * 60.0
# De quanto em quanto tempo o Início aberto vê se a busca do dia já venceu.
WAKE_EVERY = 60 * 60.0
MAX_BYTES = 1_000_000
MAX_NOTES = 20_000

OFFLINE = "Sem resposta do GitHub. Confira a internet e procure de novo."
BUSY = "O GitHub pediu para esperar. Procure de novo mais tarde."
INCOMPLETE = "A última versão publicada está incompleta. Procure de novo mais tarde."

_VERSION = re.compile(r"v?(\d{1,6})\.(\d{1,6})\.(\d{1,6})")

Fetch = Callable[[str], bytes]


class SearchFailed(Exception):
    """A frase curta que a página mostra."""


class NothingPublished(Exception):
    """O repositório ainda não tem versão publicada."""


@dataclass(frozen=True)
class Release:
    version: str
    editor: str
    file: str
    size: int
    notes: str
    sha256: str
    tag: str


def version_key(text: object) -> tuple[int, int, int] | None:
    """`1.2.3` ou `v1.2.3`. Qualquer outra forma não é versão nossa."""
    found = _VERSION.fullmatch(text) if isinstance(text, str) else None
    return (int(found[1]), int(found[2]), int(found[3])) if found else None


def fetch(url: str) -> bytes:
    request = urllib.request.Request(
        url, headers={"User-Agent": "workspace-agent", "Accept": "application/vnd.github+json, application/json"}
    )
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            raw = response.read(MAX_BYTES + 1)
    except urllib.error.HTTPError as error:
        if error.code == 404 and url in (LATEST, APP_LATEST):
            raise NothingPublished from None
        raise SearchFailed(BUSY if error.code in (403, 429) else INCOMPLETE if error.code == 404 else OFFLINE) from None
    except (OSError, ValueError):
        raise SearchFailed(OFFLINE) from None
    if len(raw) > MAX_BYTES:
        raise SearchFailed(INCOMPLETE)
    return raw


def _document(raw: bytes) -> dict[str, object]:
    try:
        found = json.loads(raw.decode("utf-8"))
    except (UnicodeError, json.JSONDecodeError):
        found = None
    if not isinstance(found, dict):
        raise SearchFailed(INCOMPLETE)
    return found


def latest_release(get: Fetch) -> Release:
    """A última versão publicada, com a ficha dela. Endereço fora do nosso repositório não é seguido."""
    found = _document(get(LATEST))
    raw_assets = found.get("assets")
    assets = {item.get("name"): item for item in raw_assets if isinstance(item, dict)} if isinstance(raw_assets, list) else {}
    address = assets.get(MANIFEST, {}).get("browser_download_url")
    version = version_key(found.get("tag_name"))
    if version is None or not isinstance(address, str) or not address.startswith(DOWNLOADS):
        raise SearchFailed(INCOMPLETE)
    manifest = _document(get(address))
    file = manifest.get("arquivo")
    sha256 = manifest.get("sha256")
    size = assets.get(file, {}).get("size") if isinstance(file, str) else None
    name = ".".join(str(part) for part in version)
    if manifest.get("programa") != name or version_key(manifest.get("editor")) is None or type(size) is not int:
        raise SearchFailed(INCOMPLETE)
    if not isinstance(sha256, str) or not re.fullmatch(r"[0-9a-f]{64}", sha256):
        raise SearchFailed(INCOMPLETE)
    notes = found.get("body")
    return Release(
        version=name,
        editor=str(manifest["editor"]),
        file=str(file),
        size=size,
        notes=notes[:MAX_NOTES] if isinstance(notes, str) else "",
        sha256=sha256,
        tag=str(found["tag_name"]),
    )


def latest_app(get: Fetch) -> str:
    """A última versão publicada do app do celular, ou vazio se não há uma com o arquivo para baixar."""
    try:
        found = _document(get(APP_LATEST))
    except NothingPublished:
        return ""
    version = version_key(found.get("tag_name"))
    assets = found.get("assets")
    names = [item.get("name") for item in assets if isinstance(item, dict)] if isinstance(assets, list) else []
    return ".".join(str(part) for part in version) if version is not None and APP_FILE in names else ""


def read_app(root: Path) -> str:
    """A versão do app que a última busca achou publicada."""
    found = read_state(root).get("app")
    return found if version_key(found) is not None else ""  # type: ignore[return-value]


def read_state(root: Path) -> dict[str, object]:
    try:
        found = json.loads((root / STATE_FILE).read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError):
        return {}
    return found if isinstance(found, dict) else {}


def read_latest(root: Path) -> Release | None:
    """A versão que a última busca achou, como ficou gravada."""
    found = read_state(root).get("latest")
    try:
        release = Release(**found) if isinstance(found, dict) else None
    except TypeError:
        return None
    return release if release is not None and version_key(release.version) is not None else None


def when_text(moment: float, today: date | None = None) -> str:
    then = datetime.fromtimestamp(moment)
    days = ((today if today is not None else date.today()) - then.date()).days
    day = {0: "hoje", 1: "ontem"}.get(days, then.strftime("%d/%m/%Y"))
    return f"{day}, {then:%H:%M}"


def default_copy() -> Path:
    return Path(__file__).resolve().parents[3]


class Updates:
    """O que a página Atualizações mostra. O que a última busca achou fica em `atualizacoes.json`."""

    def __init__(
        self,
        root: Path,
        *,
        copy: Path | None = None,
        get: Fetch | None = None,
        clock: Callable[[], float] = time.time,
    ) -> None:
        self.root = root
        self.copy = copy if copy is not None else default_copy()
        self._get = get if get is not None else fetch
        self._clock = clock
        self._lock = threading.RLock()
        self._searching = False
        self._stop = threading.Event()

    # --- o que está gravado --------------------------------------------------------------------

    def _put(self, **changes: object) -> None:
        with self._lock:
            payload = {**read_state(self.root), **changes}
            raw = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
            spaces._atomic(self.root / STATE_FILE, raw.encode("utf-8"), 0o644)

    # --- o que está instalado ------------------------------------------------------------------

    def _installed(self) -> tuple[str, str, bool]:
        """Programa, editor e se a cópia é de desenvolvimento."""
        try:
            manifest = json.loads((self.copy / MANIFEST).read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError):
            manifest = None
        if isinstance(manifest, dict) and not (self.copy / ".git").exists():
            program, editor = manifest.get("programa"), manifest.get("editor")
            if version_key(program) is not None and version_key(editor) is not None:
                return str(program), str(editor), False
        try:
            found = re.search(r'^version = "([^"]+)"', (self.copy / "pyproject.toml").read_text(encoding="utf-8"), re.M)
            editor = (self.copy / "editor" / "VERSAO").read_text(encoding="utf-8").split()[0]
        except (OSError, UnicodeError, IndexError):
            return "", "", True
        return found[1] if found else "", editor, True

    def installed_release(self) -> str:
        """A versão desta cópia, se ela veio de uma versão publicada. Vazio na de desenvolvimento."""
        program, _editor, development = self._installed()
        return "" if development else program

    def _claude(self) -> list[dict[str, str]]:
        """A versão da extensão do Claude; por espaço só quando elas diferem."""
        found: list[tuple[str, str]] = []
        for space in spaces.list_spaces(self.root):
            if not is_extension(space.provider):
                continue
            versions = installed_versions(
                spaces.space_dir(self.root, space.id) / "editor" / "extensions", NAMESPACE, NAME
            )
            if versions:
                found.append((space.name, max(versions, key=lambda item: version_key(item) or (0, 0, 0))))
        if len({version for _name, version in found}) == 1:
            return [{"label": "Instalada", "version": found[0][1]}]
        return [{"label": name, "version": version} for name, version in found]

    # --- a busca -------------------------------------------------------------------------------

    def due(self) -> bool:
        """A busca do dia venceu. Uma busca que falhou também conta: não insiste sozinha."""
        state = read_state(self.root)
        tried = state.get("tried")
        if state.get("daily") is False:
            return False
        return not isinstance(tried, (int, float)) or not 0 <= self._clock() - tried < CHECK_EVERY

    def search(self) -> None:
        """Procura agora. Uma busca de cada vez; a segunda sai sem pedir nada."""
        with self._lock:
            if self._searching:
                return
            self._searching = True
        self._search()

    def _search(self) -> None:
        try:
            now = self._clock()
            try:
                found: dict[str, object] | None = asdict(latest_release(self._get))
            except NothingPublished:
                found = None
            except SearchFailed as failure:
                self._put(tried=now, failure=str(failure))
                return
            self._put(tried=now, done=now, failure="", latest=found)
            try:
                self._put(app=latest_app(self._get))
            except SearchFailed:
                # Fica o que a busca anterior achou: isto não é falha da versão deste programa.
                pass
        finally:
            self._searching = False

    def search_soon(self) -> None:
        """Procura fora da resposta. A página pergunta de novo enquanto `searching`."""
        with self._lock:
            if self._searching:
                return
            self._searching = True
        threading.Thread(target=self._search, name="workspace-agent-procurar-versao", daemon=True).start()

    def watch(self) -> None:
        """A busca diária, enquanto o Início está aberto."""
        while not self._stop.is_set():
            try:
                if self.due():
                    self.search()
            except Exception:  # noqa: BLE001 - procurar versão nunca derruba o Início
                pass
            self._stop.wait(WAKE_EVERY)

    def stop(self) -> None:
        self._stop.set()

    # --- a página ------------------------------------------------------------------------------

    def act(self, action: dict[str, object]) -> dict[str, object]:
        kind = action.get("action")
        if kind == "updatesSearch":
            self.search_soon()
        elif kind == "updatesDaily" and isinstance(action.get("on"), bool):
            self._put(daily=action["on"])
        return self.document()

    def document(self) -> dict[str, object]:
        searching = self._searching
        state = read_state(self.root)
        program, editor, development = self._installed()
        latest = read_latest(self.root)
        done = state.get("done")
        done = done if isinstance(done, (int, float)) else None
        failure = state.get("failure") if isinstance(state.get("failure"), str) else ""
        newer = latest is not None and (version_key(latest.version) or ()) > (version_key(program) or ())
        if development:
            status = "development"
        elif failure:
            status = "failed"
        elif done is None:
            status = "never"
        elif newer:
            status = "new"
        else:
            status = "current"
        return {
            "status": status,
            "newer": newer and not development,
            "searching": searching,
            "daily": state.get("daily") is not False,
            "when": when_text(done) if done is not None else "",
            "failure": failure,
            "program": program,
            "editor": editor,
            "latest": asdict(latest) if latest is not None else None,
            "claude": self._claude(),
            "appPage": APP_PAGE,
        }
