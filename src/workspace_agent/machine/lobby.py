"""O Início: a lista de espaços, as contas da máquina e os lançadores. O domínio não abre socket.

`Lobby` junta os casos de uso, um por ação, e devolve o documento que a página do Início desenha.
`LobbyListener` serve esse documento em `127.0.0.1`, com a credencial interna, como a escuta de um espaço.
Quem sobe o Início é `python -m workspace_agent --inicio`. A seção Celular fala com o guia pela porta
de controle dele (`GuideLink`): o segredo, a escuta da casa e o túnel são do guia.
"""

from __future__ import annotations

import json
import os
import secrets
import shutil
import subprocess
import threading
import time
import urllib.error
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass, replace
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

from workspace_agent.core import spaces
from workspace_agent.desktop import shortcut
from workspace_agent.machine import migration, prepare, switch
from workspace_agent.machine.updates import Updates, read_app
from workspace_agent.core.copy_store import (
    account_ready,
    data_home,
    account_record,
    forget_account,
    key_file,
    provider_of,
    put_account,
    put_extension_account,
    read_accounts,
    read_conversations,
    rename_account,
    sign_out,
)
from workspace_agent.core.domain import PROVIDERS, RETIRED_NOTE, Folder, Space, is_extension, is_retired, validate_space
from workspace_agent.space.settings.texts import DESKTOP_COPY, EXTENSION_NOTE, INSTALL
from workspace_agent.claude.extension_account import (
    CONFIG_ROOT,
    DEFAULT_CONFIG,
    config_dir_of,
    config_root,
    create_account_dir,
    has_default_account,
    own_config,
)
from workspace_agent.claude.extension_install import NOT_INSTALLED, ExtensionInstaller, version_phrase
from workspace_agent.core.folders import Pick, default_pick
from workspace_agent.tools.gallery import GalleryClient, OpenVsxClient
from workspace_agent.machine.guide import GuideLink, read_app_version
from workspace_agent.space.http import REFUSED_BODY, credential_accepted
from workspace_agent.desktop.installer import ADMIN, ASK, Installer
from workspace_agent.accounts.keys import Confirmation, confirm_account
from workspace_agent.core.spaces import SpaceBusy, SpaceLock
from workspace_agent.desktop.window import Launch, Which, lobby_profile_dir, space_profile_dir, open_window, window_environment

# As cores da barra de título que o Início oferece, na ordem do desenho.
PALETTE = ("#8b0000", "#00508b", "#3a7d44", "#6c3483", "#9a6700", "#3c3c3c")
MISSING_SPACE = "Esse espaço não existe mais. O atalho pode ser apagado."
REASONS = {
    "empty_name": ("name", "Informe o nome do espaço."),
    "duplicate_space": ("name", "Já existe um espaço com esse nome."),
    "no_account": ("account", "Escolha uma conta."),
    "no_folder": ("folders", "Escolha pelo menos um diretório."),
    "empty_folder_name": ("folders", "Dê um nome a cada diretório."),
    "duplicate_name": ("folders", "Dois diretórios têm o mesmo nome neste espaço."),
    "relative_path": ("folders", "Informe o caminho completo do diretório."),
    "missing_path": ("folders", "Esse diretório não existe neste computador."),
    "wrong_provider": ("account", "Essa conta é de outro provedor. O provedor do espaço não muda."),
    "discontinued": ("account", RETIRED_NOTE),
}
# O que o espaço descontinuado não aceita: nele só há Apagar espaço, e nada dele é regravado.
RETIRED_SPACE_REFUSED = ("openSpace", "stopSpace", "updateFolders", "renameSpace", "recreateShortcut", "chooseAccount")
RETIRED_ADMIN_KEY = "Há uma chave Admin gravada nesta conta; Apagar a remove."
KEY_REFUSED = "A conta não aceitou essa chave. Nada foi gravado."
KEY_OFFLINE = "Não foi possível conferir a chave na conta. Nada foi gravado."
# O provedor aparece como «Claude», nunca como «Claude Code» (diretriz da Anthropic).
PROVIDER_LABELS = {"cursor": "Cursor", "claude": "Claude (descontinuado)", "claude-extension": "Extensão do Claude"}
DEFAULT_CONFIG_LABEL = "Conta padrão da máquina (~/.claude)"
OWN_CONFIG_LABEL = "Pasta própria"
UNTRUSTED = (
    "O lançador foi gravado, mas o ambiente não o marcou como confiável. "
    "Clique com o botão direito nele e escolha Permitir iniciar."
)
NO_LAUNCHER = "Não foi possível criar o atalho. "
GUIDE_DOWN = "O guia não está no ar. O celular não alcança os espaços até ele subir."
GUIDE_UP = "O guia subiu. O celular alcança os espaços de novo."
GUIDE_FAILED = "O guia não subiu. Veja os logs em scripts/abrir-janela."
HEADLESS = "Sem janela, atendendo o celular"
# Quanto o Início espera o lock de um espaço que ele mandou encerrar.
STOP_WAIT = 3.0
# As ações da seção Celular: o Início as entrega ao guia, que é o dono do segredo e do túnel.
GUIDE_ACTIONS = ("replaceSecret", "tunnelOn", "tunnelOff", "tunnelCheck", "tunnelInstall", "autostart", "claudePhone", "retention", "stopGuide")
API_ACTIONS = ("api", "apiClear", "apiTest")
UPDATE_ACTIONS = ("updates", "updatesSearch", "updatesDaily", "updatesPrepare", "updatesCancel", "updatesSwitch")
GUIDE_OLD = "O guia no ar é anterior a esta página. Em Celular, encerre o guia e suba de novo, sem run em curso."

SWITCH_FAILED = "A troca não começou. Nada mudou."
# Mais do que a troca espera este Início fechar.
SWITCH_LIMIT = 35.0

Spawn = Callable[[str], bool]
Confirmer = Callable[[str], Confirmation]
Launcher = Callable[[Space], str | None]
Reload = Callable[[str], bool | None]


ACCOUNT_NAME_MAX = 80


EXTENSION_SPACE_OPEN = "O espaço está aberto: a extensão do Claude é cuidada pela janela dele. Feche o espaço para tentar daqui."


def _notice(text: str, kind: str = "ok", field: str = "") -> dict[str, object]:
    return {"text": text, "kind": kind, "field": field}


def _slug(text: str) -> str:
    import re

    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def default_spawn(script: Path) -> Spawn:
    """Abrir ou Trazer: o mesmo script do lançador do espaço, desligado deste processo."""

    def spawn(space_id: str) -> bool:
        if not script.is_file():
            return False
        try:
            subprocess.Popen(
                [str(script), "--espaco", space_id],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
            )
        except OSError:
            return False
        return True

    return spawn


def call_runtime(root: Path, space_id: str, path: str) -> dict[str, object] | None:
    """POST no runtime do espaço, em `127.0.0.1`. `None` se não responde; resposta sem corpo é `{}`."""
    info = spaces.read_runtime(spaces.space_dir(root, space_id) / spaces.RUNTIME_FILE)
    if info is None:
        return None
    port, credential = info.get("port"), info.get("credential")
    if not isinstance(port, int) or not isinstance(credential, str):
        return None
    request = urllib.request.Request(
        f"http://127.0.0.1:{port}{path}",
        data=b"{}",
        headers={"Authorization": f"Bearer {credential}", "Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=5) as response:
            payload = json.loads(response.read().decode("utf-8") or "{}")
    except (urllib.error.URLError, TimeoutError, OSError, UnicodeError, json.JSONDecodeError):
        return None
    return payload if isinstance(payload, dict) else None


def ask_runtime_to_reload(root: Path, space_id: str) -> bool | None:
    """Pede ao runtime do espaço que adote os diretórios novos. `None` se não responde."""
    payload = call_runtime(root, space_id, "/espaco/recarregar")
    return None if payload is None else bool(payload.get("applied"))


class Lobby:
    def __init__(
        self,
        root: Path,
        *,
        pick: Pick = default_pick,
        confirm: Confirmer = confirm_account,
        spawn: Spawn | None = None,
        launcher: Launcher | None = None,
        remove_launcher: Callable[[str], None] | None = None,
        reload: Reload | None = None,
        is_dir: Callable[[str], bool] = lambda path: Path(path).is_dir(),
        notice: str = "",
        guide: object | None = None,
        ensure_guide: Callable[[], object] | None = None,
        installer: Installer | None = None,
        adopt: Callable[[Path, Space, bool], object] | None = None,
        home: Path | None = None,
        extension_client: GalleryClient | None = None,
        updates: Updates | None = None,
        prepare_version: Callable[[str], object] = prepare.spawn,
        switch_version: Callable[[str], object] = switch.spawn,
    ) -> None:
        self.root = root
        self.updates = updates if updates is not None else Updates(root)
        self.prepare_version = prepare_version
        self.switch_version = switch_version
        self._switching = 0.0
        self._seen = False
        self._prepare_asked = 0.0
        # O Open VSX do Início; os testes injetam o deles, nunca o real.
        self._extension_client = extension_client
        # A pasta da conta padrão é `<home>/.claude`; o app nunca escreve nela.
        self._home = home
        self.adopt = adopt if adopt is not None else (lambda machine, space, bring: migration.adopt(machine, space, bring=bring))
        self.pick = pick
        self.confirm = confirm
        self.spawn = spawn if spawn is not None else default_spawn(shortcut.repo_script())
        self.launcher = launcher if launcher is not None else shortcut.launcher_for
        self.remove_launcher = (
            remove_launcher
            if remove_launcher is not None
            else lambda space_id: shortcut.remove_space_entries(
                shortcut.default_desktop(), shortcut.default_applications(), space_id
            )
        )
        self.reload = reload if reload is not None else (lambda space_id: ask_runtime_to_reload(root, space_id))
        self.is_dir = is_dir
        self.start_notice = notice
        self.guide = guide if guide is not None else GuideLink(root)
        self.ensure_guide = ensure_guide if ensure_guide is not None else self._ensure_real_guide
        self.installer = installer if installer is not None else Installer(root / "instalar.log")
        self._lock = threading.RLock()

    def _ensure_real_guide(self) -> object:
        from workspace_agent.machine import guide

        return guide.ensure_guide(self.root)

    # --- leitura -----------------------------------------------------------------------------

    def _accounts_path(self) -> Path:
        return key_file(self.root)

    def _accounts(self) -> list[dict[str, object]]:
        raw = read_accounts(self._accounts_path()).get("accounts")
        return [item for item in raw if isinstance(item, dict)] if isinstance(raw, list) else []

    @property
    def home(self) -> Path:
        return self._home if self._home is not None else Path.home()

    def _ready(self, account_id: str) -> bool:
        """A conta está pronta: com chave, ou, na de extensão, sem chave nenhuma."""
        return account_ready(account_record(self._accounts_path(), account_id))

    def is_open(self, space_id: str) -> bool:
        """O espaço tem runtime no ar: o lock dele está tomado."""
        return not spaces.lock_is_free(spaces.space_dir(self.root, space_id) / spaces.LOCK_FILE)

    def _headless(self, space_id: str) -> bool:
        """O guia subiu o runtime sem janela: ele só atende o celular."""
        stored = spaces.read_runtime(spaces.space_dir(self.root, space_id) / spaces.RUNTIME_FILE)
        return stored is not None and stored.get("window") is False

    def _celular(self) -> dict[str, object]:
        try:
            found = self.guide.document()  # type: ignore[attr-defined]
        except Exception:
            found = None
        if not isinstance(found, dict):
            return {"guide": False, "text": GUIDE_DOWN}
        return found

    def _desktop(self) -> dict[str, object]:
        return {
            "text": DESKTOP_COPY,
            "button": INSTALL,
            "ask": ASK,
            "admin": ADMIN,
            "steps": [{"id": key, "label": label, "admin": admin} for key, admin, label in self.installer.steps],
            "install": self.installer.view(),
        }

    def _account_row(self, item: dict[str, object]) -> dict[str, object]:
        name = item.get("name") if isinstance(item.get("name"), str) else ""
        email = item.get("email") if isinstance(item.get("email"), str) else ""
        label = item.get("label") if isinstance(item.get("label"), str) else ""
        provider = provider_of(item)
        extra: dict[str, object] = {"extension": False}
        if is_extension(provider):
            kind = "default" if item.get("configDir") == DEFAULT_CONFIG else "own"
            extra = {
                "extension": True,
                "configKind": kind,
                "configLabel": DEFAULT_CONFIG_LABEL if kind == "default" else OWN_CONFIG_LABEL,
                "configNote": EXTENSION_NOTE,
            }
        if is_retired(provider):
            # Só diz que a chave Admin existe; o valor não vai ao documento.
            warning = f"{RETIRED_NOTE} {RETIRED_ADMIN_KEY}" if item.get("adminKey") else RETIRED_NOTE
            extra.update(discontinued=True, note=warning)
        return {
            **extra,
            "id": item.get("id"),
            "name": name,
            "email": email,
            "label": label,
            "initial": name.strip()[:1].upper() or "?",
            "provider": provider,
            "providerLabel": PROVIDER_LABELS[provider],
        }

    def _choices(self, space: Space, accounts: list[dict[str, object]]) -> list[dict[str, object]]:
        """Escolher conta: só as contas prontas do provedor do espaço. O descontinuado não escolhe."""
        if is_retired(space.provider):
            return []
        return [self._account_row(item) for item in accounts if provider_of(item) == space.provider and account_ready(item)]

    def document(self, **extra: object) -> dict[str, object]:
        accounts = self._accounts()
        listed = spaces.list_spaces(self.root)
        by_id = {str(item["id"]): item for item in accounts}
        rows: list[dict[str, object]] = []
        used: dict[str, list[str]] = {}
        for space in listed:
            account = by_id.get(space.account)
            has_account = account is not None and account_ready(account)
            used.setdefault(space.account, []).append(space.name)
            retired = is_retired(space.provider)
            # A sondagem do lock criaria `espaco.lock`; o descontinuado não sobe runtime.
            opened = not retired and self.is_open(space.id)
            headless = opened and self._headless(space.id)
            rows.append(
                {
                    **({"discontinued": True, "note": RETIRED_NOTE} if retired else {}),
                    "id": space.id,
                    "name": space.name,
                    "provider": space.provider,
                    "providerLabel": PROVIDER_LABELS[space.provider],
                    "choices": [] if has_account else self._choices(space, accounts),
                    "color": space.color or PALETTE[-1],
                    "account": self._account_row(account) if has_account and account is not None else None,
                    "noAccount": not has_account,
                    "folders": [{"name": item.name, "path": item.path} for item in space.folders],
                    "more": max(0, len(space.folders) - 1),
                    "open": opened,
                    "state": "headless" if headless else "open" if opened else "closed",
                    "stateText": HEADLESS if headless else "Aberto" if opened else "Fechado",
                }
            )
        notice = extra.pop("notice", None)
        celular = extra.pop("celular", None)
        if notice is None and self.start_notice:
            notice = _notice(self.start_notice, "leve")
            self.start_notice = ""
        document: dict[str, object] = {
            "previous": self._previous(accounts),
            "pages": ["Espaços", "Contas", "Celular", "API", "Atualizações"],
            "palette": list(PALETTE),
            "spaces": rows,
            "accounts": [{**self._account_row(item), "usedBy": used.get(str(item["id"]), [])} for item in accounts],
            # Já existe a conta padrão da máquina? Então o formulário não a oferece de novo (D2).
            "hasDefaultAccount": has_default_account(accounts),
            "notice": notice,
            "celular": celular if isinstance(celular, dict) else self._celular(),
            "desktop": self._desktop(),
            "appVersion": read_app(self.root),
        }
        document.update(extra)
        return document

    def _previous(self, accounts: list[dict[str, object]]) -> dict[str, object] | None:
        """«Dados da versão anterior» (D14): ausente quando não há migração ou ela foi descartada."""
        try:
            data = migration.previous_data(self.root)
        except Exception:  # noqa: BLE001
            return None
        if data is None:
            return None
        by_id = {str(item["id"]): self._account_row(item) for item in accounts}
        pairs: list[dict[str, object]] = []
        raw_pairs = data.get("pairs")
        for pair in raw_pairs if isinstance(raw_pairs, list) else []:
            if not isinstance(pair, dict):
                continue
            account = str(pair.get("account") or "")
            row = by_id.get(account)
            label = (str(row["email"] or row["name"]) if row else "") or account
            count = pair.get("conversations")
            pairs.append(
                {
                    "account": account,
                    "accountLabel": label,
                    "folder": str(pair.get("folder") or ""),
                    "path": str(pair.get("path") or ""),
                    "conversations": count if isinstance(count, int) else 0,
                }
            )
        bring = {str(item["id"]): migration.bring_counts(self.root, str(item["id"])) for item in accounts}
        bring[""] = migration.bring_counts(self.root, "")
        return {
            "pairs": pairs,
            "bring": bring,
            "leftovers": migration.leftovers(self.root),
            "pending": bool(data.get("pending")),
        }

    def _discard_old(self, action: dict[str, object]) -> dict[str, object]:
        """«Descartar dados antigos»: com confirmação; recusa enquanto uma adoção está pela metade."""
        if action.get("confirm") is not True:
            return self.document(notice=_notice("Confirme para descartar os dados antigos.", "leve"))
        if migration.previous_data(self.root) is None:
            return self.document(notice=_notice("Não há dados antigos para descartar.", "leve"))
        try:
            done = migration.discard(self.root)
        except Exception:  # noqa: BLE001
            done = False
        if not done:
            return self.document(
                notice=_notice("Há uma adoção pela metade. Ela termina na próxima subida do guia; descarte depois.", "falha"),
                refused="pending",
            )
        return self.document(notice=_notice("Dados antigos descartados."), discarded=True)

    # --- ações -------------------------------------------------------------------------------

    def apply(self, action: dict[str, object]) -> dict[str, object]:
        with self._lock:
            kind = str(action.get("action") or "load")
            handler = {
                "load": self._load,
                "pickFolder": self._pick_folder,
                "createSpace": self._create_space,
                "discardOld": self._discard_old,
                "updateFolders": self._update_folders,
                "renameSpace": self._rename_space,
                "recreateShortcut": self._recreate_shortcut,
                "deleteSpace": self._delete_space,
                "openSpace": self._open_space,
                "refresh": self._refresh,
                "stopSpace": self._stop_space,
                "installExtension": self._retry_extension,
                "addAccount": self._add_account,
                "signOut": self._sign_out,
                "eraseAccount": self._erase_account,
                "chooseAccount": self._choose_account,
                "renameAccount": self._rename_account,
                "startGuide": self._start_guide,
                "installComputer": self._install_computer,
                **{name: self._guide_act for name in GUIDE_ACTIONS},
                **{name: self._api for name in API_ACTIONS},
                **{name: self._updates for name in UPDATE_ACTIONS},
            }.get(kind)
            if handler is None:
                return self.document(notice=_notice("Ação desconhecida.", "falha"))
            if kind in RETIRED_SPACE_REFUSED:
                space = self._space(action)
                if space is not None and is_retired(space.provider):
                    return self._refused("discontinued")
            return handler(action)

    def _space(self, action: dict[str, object]) -> Space | None:
        return spaces.read_space(self.root, str(action.get("id") or ""))

    def _pick_folder(self, _action: dict[str, object]) -> dict[str, object]:
        """O seletor de diretório desta máquina. O caminho mostrado é o que ele devolveu."""
        chosen = self.pick()
        if not chosen or not chosen.strip():
            return self.document()
        path = chosen.strip()
        return self.document(picked={"path": path, "name": Path(path).name})

    def _folders_of(self, action: dict[str, object]) -> tuple[Folder, ...]:
        raw = action.get("folders")
        found: list[Folder] = []
        if isinstance(raw, list):
            for item in raw:
                if isinstance(item, dict):
                    name, path = item.get("name"), item.get("path")
                    if isinstance(name, str) and isinstance(path, str):
                        found.append(Folder(name.strip(), path.strip()))
        return tuple(found)

    def _refused(self, reason: str) -> dict[str, object]:
        field, text = REASONS.get(reason, ("", "Nada foi gravado."))
        return self.document(notice=_notice(text, "falha", field), refused=reason)

    def _launcher_issues(self, space: Space) -> list[dict[str, object]]:
        """Grava o lançador do espaço. Só o que deu errado vira aviso; o espaço fica de qualquer jeito."""
        failure = self.launcher(space)
        if failure is None:
            return []
        if failure == "untrusted":
            return [_notice(UNTRUSTED, "leve")]
        return [_notice(NO_LAUNCHER + shortcut.FAILURES.get(failure, shortcut.FAILURES["write_failed"]), "leve")]

    def _create_space(self, action: dict[str, object]) -> dict[str, object]:
        """Criar espaço grava o espaço e, na mesma ação, o lançador dele. Sem lançador, o espaço fica."""
        account = str(action.get("account") or "").strip()
        if not account or not self._ready(account):
            return self._refused("no_account")
        color = str(action.get("color") or "").strip() or PALETTE[len(spaces.list_spaces(self.root)) % len(PALETTE)]
        space, error = spaces.create_space(
            self.root,
            str(action.get("name") or ""),
            account,
            self._folders_of(action),
            color=color,
            # O provedor do espaço é o da conta escolhida e não muda depois.
            provider=provider_of(account_record(self._accounts_path(), account)),
            is_dir=self.is_dir,
        )
        if error or space is None:
            return self._refused(error or "no_folder")
        # O espaço com extensão não herda conversa do workspace: a extensão guarda as dela na pasta da conta.
        adoption = [] if is_extension(space.provider) else self._adopt_old(space, action.get("bringOld") is not False)
        issues = self._launcher_issues(space)
        head = f"{space.name} criado."
        if not issues:
            head += " O lançador está na área de trabalho e no menu de aplicações."
        notices = [_notice(head), *adoption, *issues]
        if is_extension(space.provider):
            # Sem rede o espaço fica criado; o aviso diz o que faltou e o Tentar de novo repete só a instalação.
            notices.insert(1, self._install_extension(space))
        return self.document(notice=notices[0], notices=notices, created=space.id)

    def _install_extension(self, space: Space) -> dict[str, object]:
        """Instala a extensão do Claude no `extensions/` do espaço. Devolve o aviso; nunca desfaz o espaço.

        Com o espaço aberto não instala: o runtime dele é quem cuida da pasta (versões antigas em uso, `.part`),
        e dois processos não a mexem ao mesmo tempo.
        """
        if self.is_open(space.id):
            return _notice(EXTENSION_SPACE_OPEN, "falha", "extension")
        installer = ExtensionInstaller(
            space_profile_dir(self.root, space.id) / "extensions",
            self._extension_client if self._extension_client is not None else OpenVsxClient(),
        )
        failure = installer.ensure()
        version = installer.installed_version()
        if failure is None and version is not None:
            return _notice(version_phrase(version))
        return _notice(f"{NOT_INSTALLED} {failure or ''}".strip(), "falha", "extension")

    def _retry_extension(self, action: dict[str, object]) -> dict[str, object]:
        space = self._space(action)
        if space is None or not is_extension(space.provider):
            return self.document(notice=_notice(MISSING_SPACE, "falha"))
        return self.document(notice=self._install_extension(space))

    def _adopt_old(self, space: Space, bring: bool) -> list[dict[str, object]]:
        """Adoção dos dados da versão anterior (D14). Falhar não desfaz o espaço: a próxima subida do guia retoma."""
        try:
            result = self.adopt(self.root, space, bring)
        except Exception:  # noqa: BLE001
            return [_notice("Os dados da versão anterior ficaram pendentes e entram na próxima subida do guia.", "leve")]
        count = getattr(result, "conversations", 0)
        if isinstance(count, int) and count > 0:
            return [_notice(f"{count} conversas da versão anterior entraram neste espaço.")]
        return []

    def _update_folders(self, action: dict[str, object]) -> dict[str, object]:
        """Editar diretórios: acrescentar, retirar e reordenar. Um espaço nunca fica sem diretório."""
        space = self._space(action)
        if space is None:
            return self.document(notice=_notice(MISSING_SPACE, "falha"))
        folders = self._folders_of(action)
        error = validate_space(space.name, space.account or "-", folders)
        if error is None and any(not self.is_dir(item.path) for item in folders):
            error = "missing_path"
        if error:
            return self._refused(error)
        changed = replace(space, folders=folders)
        spaces.write_space(self.root, changed)
        if not self.is_open(space.id):
            return self.document(notice=_notice("Diretórios gravados. Valem na próxima vez que o espaço abrir."))
        applied = self.reload(space.id)
        if applied:
            return self.document(notice=_notice("Diretórios gravados. A janela do espaço já mostra a mudança."), applied=True)
        return self.document(
            notice=_notice(
                "Diretórios gravados. O espaço está aberto com uma run em curso: a mudança vale quando ele abrir de novo.",
                "leve",
            ),
            applied=False,
        )

    def _rename_space(self, action: dict[str, object]) -> dict[str, object]:
        """O nome e a cor mudam; o id não. O lançador é regravado."""
        space = self._space(action)
        if space is None:
            return self.document(notice=_notice(MISSING_SPACE, "falha"))
        name = str(action.get("name") or "").strip()
        others = tuple(item.name for item in spaces.list_spaces(self.root) if item.id != space.id)
        error = validate_space(name, space.account or "-", space.folders, others)
        if error:
            return self._refused(error)
        color = str(action.get("color") or "").strip() or space.color
        changed = replace(space, name=name, color=color)
        opened = self.is_open(space.id)
        # Com a janela aberta o `.code-workspace` dela não muda de nome: o novo vale quando abrir de novo.
        spaces.write_space(self.root, changed, workspace=not opened)
        text = "Nome e cor gravados."
        if opened:
            text += " A janela mostra o novo nome e a nova cor quando o espaço abrir de novo."
        notices = [_notice(text), *self._launcher_issues(changed)]
        return self.document(notice=notices[0], notices=notices)

    def _recreate_shortcut(self, action: dict[str, object]) -> dict[str, object]:
        space = self._space(action)
        if space is None:
            return self.document(notice=_notice(MISSING_SPACE, "falha"))
        issues = self._launcher_issues(space)
        notices = [_notice("O lançador do espaço foi gravado de novo." if not issues else "O lançador não foi gravado.", "ok" if not issues else "falha"), *issues]
        return self.document(notice=notices[0], notices=notices)

    def _delete_space(self, action: dict[str, object]) -> dict[str, object]:
        """Apagar espaço: `espacos/<id>/` e o lançador saem. Os diretórios e a conta continuam."""
        space = self._space(action)
        if space is None:
            return self.document(notice=_notice(MISSING_SPACE, "falha"))
        if action.get("confirm") is not True:
            return self.document(notice=_notice("Confirme para apagar o espaço.", "leve"))
        if self.is_open(space.id):
            text = (
                "O espaço está sem janela, atendendo o celular. Use Encerrar e apague depois."
                if self._headless(space.id)
                else "Feche o espaço antes de apagar."
            )
            return self.document(notice=_notice(text, "falha"))
        shutil.rmtree(spaces.space_dir(self.root, space.id), ignore_errors=True)
        self.remove_launcher(space.id)
        return self.document(notice=_notice(f"{space.name} apagado. Os diretórios e a conta continuam."), deleted=space.id)

    def _open_space(self, action: dict[str, object]) -> dict[str, object]:
        """Abrir ou Trazer: abre o espaço e fecha o Início."""
        space = self._space(action)
        if space is None:
            return self.document(notice=_notice(MISSING_SPACE, "falha"))
        if not self.spawn(space.id):
            return self.document(notice=_notice("Não foi possível abrir o espaço. O script scripts/abrir-janela não respondeu.", "falha"))
        return self.document(opened=space.id, closing=True)

    def _wait_closed(self, space_ids: list[str]) -> bool:
        """Espera os locks soltarem, até `STOP_WAIT` no total."""
        deadline = time.monotonic() + STOP_WAIT
        while any(self.is_open(space_id) for space_id in space_ids):
            if time.monotonic() >= deadline:
                return False
            time.sleep(0.1)
        return True

    def _refresh(self, _action: dict[str, object]) -> dict[str, object]:
        """Atualizar: o runtime sem janela que o celular deixou encerra. Quem não responde fica como está."""
        stopped: list[str] = []
        for space in spaces.list_spaces(self.root):
            if is_retired(space.provider) or not self.is_open(space.id) or not self._headless(space.id):
                continue
            answer = call_runtime(self.root, space.id, "/controle/celular")
            if answer is not None and answer.get("stopped") is True:
                stopped.append(space.id)
        self._wait_closed(stopped)
        done = f"Encerrei {len(stopped)} espaço(s) sem celular conectado." if stopped else "Nenhum espaço sem janela para encerrar."
        return self.document(notice=_notice(f"Atualizado. {done}"))

    def _stop_space(self, action: dict[str, object]) -> dict[str, object]:
        """Encerrar: só o espaço sem janela. Com run em curso, o runtime desce quando ela terminar."""
        space = self._space(action)
        if space is None:
            return self.document(notice=_notice(MISSING_SPACE, "falha"))
        if not self.is_open(space.id):
            return self.document(notice=_notice("Este espaço já está fechado.", "leve"))
        if not self._headless(space.id):
            return self.document(notice=_notice("Este espaço tem janela. Feche a janela dele.", "falha"))
        if call_runtime(self.root, space.id, "/aplicativo/fechar") is None:
            return self.document(notice=_notice("O espaço não respondeu. Nada foi encerrado.", "falha"))
        if self._wait_closed([space.id]):
            return self.document(notice=_notice(f"{space.name} encerrado."))
        return self.document(
            notice=_notice("Encerrando o espaço. Se houver uma run em curso, ele fecha quando ela terminar.", "leve")
        )

    def _add_account(self, action: dict[str, object]) -> dict[str, object]:
        """Adicionar confere a chave no provedor antes de gravar e nunca a devolve."""
        provider = str(action.get("provider") or "cursor")
        if provider not in PROVIDERS:
            return self.document(notice=_notice("Escolha o provedor da conta.", "falha", "provider"), refused="provider")
        if is_extension(provider):
            return self._add_extension_account(action)
        key = str(action.get("key") or "").strip()
        if not key:
            return self.document(notice=_notice("Informe a chave da plataforma.", "falha", "key"))
        outcome = self.confirm(key)
        if outcome.kind != "accepted" or outcome.account is None:
            if outcome.kind in {"rejected", "forbidden", "unconfirmed"}:
                return self.document(notice=_notice(KEY_REFUSED, "falha", "key"), refused="key")
            return self.document(notice=_notice(KEY_OFFLINE, "falha", "key"), refused="offline")
        account_id = self._id_for(outcome.account.name, outcome.account.email)
        put_account(self._accounts_path(), account_id, outcome.account.name, outcome.account.email, key, active=False)
        return self.document(notice=_notice(f"Conta {outcome.account.name} adicionada."), added=account_id)

    def _add_extension_account(self, action: dict[str, object]) -> dict[str, object]:
        """A conta de extensão pede só o nome e a pasta (padrão da máquina ou própria). Sem chave, sem rede, sem login."""
        name = str(action.get("name") or "").strip()[:ACCOUNT_NAME_MAX].strip()
        if not name:
            return self.document(notice=_notice("Informe o nome da conta.", "falha", "name"), refused="name")
        kind = str(action.get("configKind") or "own")
        if kind not in {"default", "own"}:
            return self.document(notice=_notice("Escolha a conta padrão da máquina ou uma nova conta.", "falha", "configKind"), refused="configKind")
        accounts = self._accounts()
        if kind == "default" and has_default_account(accounts):
            return self.document(
                notice=_notice("Já existe a conta padrão da máquina. Crie uma nova conta, com pasta própria.", "falha", "configKind"),
                refused="configKind",
            )
        account_id = self._extension_id(name)
        created: Path | None = None
        if kind == "own":
            try:
                created = create_account_dir(self.root, account_id)
            except (OSError, ValueError):
                return self.document(notice=_notice("Não foi possível criar a pasta da conta. Nada foi gravado.", "falha"), refused="folder")
        config_dir = DEFAULT_CONFIG if kind == "default" else own_config(account_id)
        try:
            put_extension_account(self._accounts_path(), account_id, name, config_dir)
        except OSError:
            if created is not None:
                try:
                    created.rmdir()
                except OSError:
                    pass
            return self.document(notice=_notice("Não foi possível gravar a conta. Nada foi gravado.", "falha"), refused="write")
        return self.document(notice=_notice(f"Conta {name} adicionada."), added=account_id)

    def _extension_id(self, name: str) -> str:
        """O id da conta de extensão; nunca o de uma pasta que já existe (a de uma conta apagada ficou no disco)."""
        base = _slug(name) or secrets.token_hex(4)
        taken = {str(item["id"]) for item in self._accounts()}
        folders = config_root(self.root)

        def free(candidate: str) -> bool:
            return candidate not in taken and not (folders / candidate).exists() and not (folders / candidate).is_symlink()

        if free(base):
            return base
        while True:
            candidate = f"{base}-{secrets.token_hex(2)}"
            if free(candidate):
                return candidate

    def _id_for(self, name: str, email: str | None) -> str:
        """A mesma conta que entra de novo mantém o id: o espaço dela volta a ter conta."""
        existing = self._accounts()
        if email:
            for item in existing:
                if str(item.get("email") or "").strip().casefold() == email.strip().casefold():
                    return str(item["id"])
        base = _slug(email or name) or secrets.token_hex(4)
        taken = {str(item["id"]) for item in existing}
        if base not in taken:
            return base
        return f"{base}-{secrets.token_hex(2)}"

    def _sign_out(self, action: dict[str, object]) -> dict[str, object]:
        account_id = str(action.get("id") or "")
        if account_record(self._accounts_path(), account_id) is None:
            return self.document(notice=_notice("Essa conta não está nesta máquina.", "falha"))
        sign_out(self.root, account_id)
        return self.document(notice=_notice("A chave saiu da lista. O resto da conta continua neste computador."))

    def _erase_account(self, action: dict[str, object]) -> dict[str, object]:
        """Apagar: a chave e o perfil do navegador saem; os espaços ficam, sem conta."""
        account_id = str(action.get("id") or "")
        if account_record(self._accounts_path(), account_id) is None:
            return self.document(notice=_notice("Essa conta não está nesta máquina.", "falha"))
        if action.get("confirm") is not True:
            return self.document(notice=_notice("Confirme para apagar a conta.", "leve"))
        record = account_record(self._accounts_path(), account_id)
        retired = is_retired(provider_of(record))
        # A pasta da conta de extensão fica: o app só tira o registro e diz onde ela está.
        where = self._extension_folder_note(record)
        forget_account(self.root, account_id)
        if where:
            return self.document(notice=_notice(where))
        if retired:
            return self.document(notice=_notice("A chave desta conta saiu deste computador. Os espaços dela ficam sem conta, com as conversas."))
        return self.document(notice=_notice("A chave e o login do navegador desta conta saíram deste computador."))

    def _extension_folder_note(self, record: dict[str, object] | None) -> str:
        """O aviso de Apagar a conta de extensão. Vazio para as outras contas. Nunca toca na pasta."""
        if record is None or not is_extension(provider_of(record)):
            return ""
        if record.get("configDir") == DEFAULT_CONFIG:
            return (
                "A conta saiu da lista. A pasta ~/.claude continua como estava, com o login. "
                "Os espaços dela ficam sem conta, com as conversas."
            )
        folder = config_dir_of(self.root, record, self.home)
        shown = str(folder) if folder is not None else f"{self.root / CONFIG_ROOT}"
        return (
            f"A conta saiu da lista. A pasta {shown} e o login dela continuam neste computador; apague-a à mão se quiser. "
            "Os espaços dela ficam sem conta, com as conversas."
        )

    def _choose_account(self, action: dict[str, object]) -> dict[str, object]:
        """Escolher conta: a única troca de conta que existe, para o espaço que ficou sem conta."""
        space = self._space(action)
        if space is None:
            return self.document(notice=_notice(MISSING_SPACE, "falha"))
        account_id = str(action.get("account") or "").strip()
        if self._ready(space.account):
            return self.document(notice=_notice("Este espaço já tem conta. A conta de um espaço não muda.", "falha"))
        if not account_id or not self._ready(account_id):
            return self._refused("no_account")
        if provider_of(account_record(self._accounts_path(), account_id)) != space.provider:
            return self._refused("wrong_provider")
        if self.is_open(space.id):
            return self.document(notice=_notice("Feche o espaço antes de escolher a conta.", "falha"))
        hidden = self._other_account_conversations(space, account_id)
        if hidden and action.get("confirm") is not True:
            return self.document(
                notice=_notice(
                    f"{hidden} conversas da conta {space.account} deixam de aparecer neste espaço. "
                    "Elas voltam se você escolher a conta original de novo. Nada é apagado.",
                    "leve",
                ),
                refused="confirm",
                confirmAccount={"id": space.id, "account": account_id, "from": space.account, "count": hidden},
            )
        spaces.write_space(self.root, replace(space, account=account_id))
        return self.document(notice=_notice(f"{space.name} passou a usar essa conta."))

    def _other_account_conversations(self, space: Space, account_id: str) -> int:
        """Conversas do espaço que guardam outra conta que não a escolhida: somem da lista, sem apagar."""
        found = read_conversations(spaces.space_dir(self.root, space.id) / "conversations.json", threads=False)
        return sum(1 for item in found if isinstance(item.get("account"), str) and item["account"] and item["account"] != account_id)

    def _rename_account(self, action: dict[str, object]) -> dict[str, object]:
        """Renomear: só o nome de exibição; e-mail, id e chave não mudam."""
        account_id = str(action.get("account") or "")
        name = str(action.get("name") or "").strip()[:ACCOUNT_NAME_MAX].strip()
        if not name:
            return self.document(notice=_notice("Informe o nome da conta.", "falha", "name"), refused="name")
        if is_retired(provider_of(account_record(self._accounts_path(), account_id))):
            return self._refused("discontinued")
        outcome = rename_account(self._accounts_path(), account_id, name)
        if outcome == "missing":
            return self.document(notice=_notice("Essa conta não está nesta máquina.", "falha"), refused="missing")
        if outcome == "same":
            return self.document(notice=_notice("O nome continua o mesmo.", "leve"))
        return self.document(notice=_notice(f"Conta renomeada para {name}."), renamed=account_id)


    # --- seção Celular: o guia ----------------------------------------------------------------

    def _guide_act(self, action: dict[str, object]) -> dict[str, object]:
        """Gerar outro, túnel, cloudflared, Subir com a sessão e Encerrar o guia: quem faz é o guia."""
        try:
            answer = self.guide.act(dict(action))  # type: ignore[attr-defined]
        except Exception:
            answer = None
        if not isinstance(answer, dict):
            return self.document(notice=_notice(GUIDE_DOWN, "falha"), celular={"guide": False, "text": GUIDE_DOWN})
        if answer.get("stopping"):
            return self.document(
                notice=_notice("O guia encerrou. A escuta da casa e o túnel fecharam; os espaços abertos continuam."),
                celular={"guide": False, "text": GUIDE_DOWN},
            )
        toast = answer.get("toast")
        if isinstance(toast, dict) and isinstance(toast.get("text"), str):
            return self.document(notice=_notice(toast["text"], "falha" if toast.get("error") else "ok"), celular=answer)
        return self.document(celular=answer)

    def _api(self, action: dict[str, object]) -> dict[str, object]:
        """A página API. Só a parte dela volta: a página pergunta a cada poucos segundos."""
        try:
            if action.get("action") == "api":
                found = self.guide.api()  # type: ignore[attr-defined]
            else:
                found = self.guide.api_act({"action": action.get("action"), "route": action.get("route")})  # type: ignore[attr-defined]
        except Exception:
            found = None
        if not isinstance(found, dict):
            alive = self._celular().get("guide") is True
            found = {"guide": False, "old": alive, "text": GUIDE_OLD if alive else GUIDE_DOWN}
        return {"only": "api", "api": found}

    def _updates(self, action: dict[str, object]) -> dict[str, object]:
        """A página Atualizações. Só a parte dela volta, para não desmanchar um formulário aberto noutra."""
        found = self.updates.act(action)
        found["app"] = read_app_version(self.root)
        latest = found["latest"]
        if found["status"] in ("new", "failed") and isinstance(latest, dict) and found["newer"]:
            version = str(latest["version"])
            step = prepare.progress(self.root, version, self._prepare_asked)
            if action.get("action") == "updatesPrepare" and step["state"] in ("idle", "failed"):
                self._prepare_asked = time.time()
                try:
                    self.prepare_version(version)
                    step = {"state": "running", "step": prepare.STEPS[0], "got": 0, "failure": ""}
                except OSError:
                    self._prepare_asked = 0.0
                    step = {**step, "state": "failed", "failure": prepare.INTERRUPTED}
            elif action.get("action") == "updatesCancel":
                prepare.cancel(self.root)
            found["prepare"] = step
            if step["state"] == "ready":
                self._switch(action, version, step)
        return {"only": "updates", "updates": found}

    def _switch(self, action: dict[str, object], version: str, step: dict[str, object]) -> None:
        """Reiniciar e atualizar: só com todos os espaços fechados. Quem fecha as janelas é a pessoa."""
        if self._switching and time.monotonic() - self._switching > SWITCH_LIMIT:
            # A troca não fechou este Início: ela desistiu e disse por quê.
            self._switching = 0.0
            step["failure"] = str((switch.take_outcome(self.root) or {}).get("text") or SWITCH_FAILED)
        if not self._switching:
            asked = action.get("action") == "updatesSwitch"
            waiting = [space for space in spaces.list_spaces(self.root) if not is_retired(space.provider) and self.is_open(space.id)]
            if asked:
                # O espaço sem janela, que o celular deixou, encerra aqui; com run em curso ou em uso, ele fica.
                stopped = [
                    space.id
                    for space in waiting
                    if self._headless(space.id)
                    and (call_runtime(self.root, space.id, "/controle/celular") or {}).get("stopped") is True
                ]
                self._wait_closed(stopped)
                waiting = [space for space in waiting if self.is_open(space.id)]
            step["windows"] = [space.name for space in waiting if not self._headless(space.id)]
            step["headless"] = [space.name for space in waiting if self._headless(space.id)]
            step["refused"] = asked and bool(waiting)
            if asked and not waiting:
                try:
                    if switch.current_version(self.root) != self.updates.installed_release():
                        raise OSError("a cópia em uso não é a que o atalho aponta")
                    self.switch_version(version)
                    self._switching = time.monotonic()
                except OSError:
                    step["failure"] = SWITCH_FAILED
        if self._switching:
            step["state"] = "switching"

    def _load(self, _action: dict[str, object]) -> dict[str, object]:
        """A página está desenhada. Numa versão instalada, é o sinal de que ela abriu."""
        if self._seen:
            return self.document()
        self._seen = True
        version = self.updates.installed_release()
        if not version:
            return self.document()
        outcome = switch.take_outcome(self.root)
        try:
            switch.note_opened(self.root, version)
        except OSError:
            pass
        if outcome is None:
            return self.document()
        return self.document(notice=_notice(str(outcome["text"]), "ok" if outcome.get("ok") is True else "falha"))

    def _start_guide(self, _action: dict[str, object]) -> dict[str, object]:
        try:
            found = self.ensure_guide()
        except Exception:
            found = None
        if found is None:
            return self.document(notice=_notice(GUIDE_FAILED, "falha"))
        return self.document(notice=_notice(GUIDE_UP))

    def _install_computer(self, _action: dict[str, object]) -> dict[str, object]:
        """Instalar este computador: `scripts/instalar --app`, fora da resposta. A página acompanha os passos."""
        self.installer.start()
        return self.document()


class LobbyListener:
    """`127.0.0.1`, porta 0, credencial interna em toda rota. Serve só o Início."""

    def __init__(self, lobby: Lobby, credential: str) -> None:
        self.lobby = lobby
        self.credential = credential
        self.on_close: Callable[[], None] | None = None
        self._httpd = ThreadingHTTPServer(("127.0.0.1", 0), self._handler())
        self._thread: threading.Thread | None = None

    def _handler(self) -> type[BaseHTTPRequestHandler]:
        listener = self

        class _Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def _allowed(self, parsed: object) -> bool:
                header = self.headers.get("Authorization", "")
                if credential_accepted(listener.credential, header, getattr(parsed, "path", ""), ""):
                    return True
                length = int(self.headers.get("Content-Length", "0") or "0")
                if length > 0:
                    self.rfile.read(length)
                self._send(REFUSED_BODY, "text/plain; charset=utf-8", 401)
                return False

            def do_GET(self) -> None:
                parsed = urlparse(self.path)
                if not self._allowed(parsed):
                    return
                if parsed.path == "/inicio":
                    self._json(listener.lobby.apply({"action": "load"}))
                    return
                self.send_error(404)

            def do_POST(self) -> None:
                parsed = urlparse(self.path)
                if not self._allowed(parsed):
                    return
                if parsed.path == "/aplicativo/fechar":
                    self._send(b"", "text/plain; charset=utf-8", 204)
                    if listener.on_close is not None:
                        listener.on_close()
                    return
                if parsed.path == "/inicio":
                    length = int(self.headers.get("Content-Length", "0") or "0")
                    raw = self.rfile.read(length)
                    try:
                        action = json.loads(raw.decode("utf-8"))
                    except (UnicodeError, json.JSONDecodeError):
                        action = {}
                    document = listener.lobby.apply(action if isinstance(action, dict) else {})
                    self._json(document)
                    if document.get("closing") and listener.on_close is not None:
                        # Abrir um espaço fecha o Início: a resposta já saiu.
                        listener.on_close()
                    return
                self.send_error(404)

            def _json(self, payload: dict[str, object]) -> None:
                self._send(json.dumps(payload, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")

            def _send(self, body: bytes, content_type: str = "text/html; charset=utf-8", status: int = 200) -> None:
                self.send_response(status)
                self.send_header("Content-Type", content_type)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, format: str, *args: object) -> None:
                return

        return _Handler

    @property
    def host(self) -> str:
        return str(self._httpd.server_address[0])

    @property
    def port(self) -> int:
        return int(self._httpd.server_address[1])

    @property
    def url(self) -> str:
        return f"http://{self.host}:{self.port}/"

    def serve(self) -> None:
        self._thread = threading.Thread(target=self._httpd.serve_forever, name="workspace-agent-inicio", daemon=True)
        self._thread.start()

    def close(self) -> None:
        self._httpd.shutdown()
        self._httpd.server_close()
        if self._thread is not None:
            self._thread.join(timeout=5)
            self._thread = None


LOBBY_LOCK = "inicio.lock"
LOBBY_RUNTIME = "runtime.json"


@dataclass
class RunningLobby:
    lobby: Lobby
    listener: LobbyListener
    lock: SpaceLock
    folder: Path
    profile: Path
    credential: str
    window_open: bool
    editor: object | None


def start_lobby(
    *,
    root: Path | None = None,
    launch: Launch = subprocess.Popen,
    which: Which = shutil.which,
    launch_window: bool = True,
    notice: str = "",
    **parts: object,
) -> RunningLobby:
    """Sobe o Início: lock em `inicio/inicio.lock`, escuta local com credencial e a janela dele.

    Um Início só por máquina: o segundo encontra o lock tomado e levanta `SpaceBusy`, sem gravar nada.
    """
    machine = root if root is not None else data_home()
    folder = machine / "inicio"
    lock = SpaceLock(folder / LOBBY_LOCK)
    if not lock.acquire():
        raise SpaceBusy(str(folder))
    try:
        credential = spaces.new_credential()
        lobby = Lobby(machine, notice=notice, **parts)  # type: ignore[arg-type]
        listener = LobbyListener(lobby, credential)
        listener.serve()
        profile = lobby_profile_dir(machine)
        profile.mkdir(parents=True, exist_ok=True)
        spaces.write_runtime(folder / LOBBY_RUNTIME, os.getpid(), listener.port, credential)
        spaces._atomic(
            profile / "workspace-agent-listener.json",
            (json.dumps({"url": listener.url, "credential": credential}, ensure_ascii=False) + "\n").encode("utf-8"),
            0o600,
        )
        window_open, editor = (False, None)
        if launch_window:
            window_open, editor = open_window(
                launch=launch,
                which=which,
                profile_dir=profile,
                lobby=True,
                env=window_environment(listener_url=listener.url, credential=credential, lobby=True),
            )
    except BaseException:
        spaces.remove_runtime(folder / LOBBY_RUNTIME)
        lock.release()
        raise
    return RunningLobby(lobby, listener, lock, folder, profile, credential, window_open, editor)


def stop_lobby(running: RunningLobby) -> None:
    """Fecha a escuta, tira `runtime.json` e solta o lock. Os dados dos espaços já estão no disco."""
    running.lobby.updates.stop()
    try:
        running.listener.close()
    finally:
        spaces.remove_runtime(running.folder / LOBBY_RUNTIME)
        running.lock.release()


def bring_lobby_to_front(
    root: Path | None = None,
    *,
    launch: Launch = subprocess.Popen,
    which: Which = shutil.which,
) -> bool:
    """Já há um Início: relança o Code-OSS com o mesmo `--user-data-dir`, sem gravar nada."""
    machine = root if root is not None else data_home()
    opened, _editor = open_window(
        launch=launch,
        which=which,
        profile_dir=lobby_profile_dir(machine),
        lobby=True,
        prepare=False,
    )
    return opened
