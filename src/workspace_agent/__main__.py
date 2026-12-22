"""Sobe e encerra o processo nesta máquina."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from workspace_agent import shortcut, spaces
from workspace_agent.claude_keys import claude_models
from workspace_agent.claude_run import ClaudePort
from workspace_agent.claude_spend import record_spend
from workspace_agent.copy_store import (
    ConversationWriter,
    account_record,
    adopted_key_path,
    data_home,
    existing_active_id,
    persist_copy,
    secrets_in,
    write_conversations,
)
from workspace_agent.domain import DEFAULT_PROVIDER, Catalog, Process, Scope, Space, is_extension, mark_process_up, scope_of
from workspace_agent.folders import Folders, Pick, default_pick
from workspace_agent.extension_account import DEFAULT_CONFIG, config_dir_of
from workspace_agent import extension_install
from workspace_agent.extension_install import ExtensionInstaller, UpdateLoop
from workspace_agent.extension_runs import ExtensionReadOnly
from workspace_agent.extension_sessions import default_folder_warning
from workspace_agent.gallery import GalleryClient, OpenVsxClient
from workspace_agent.http import HomeListener, Listener, PhoneRoutes
from workspace_agent.journal import Journal
from workspace_agent.keys import load_gate, PlatformKeys, read_platform_key
from workspace_agent.models import (
    MODEL_LIST,
    ModelChoice,
    fetch_models,
    load_choice,
    read_model_list,
    save_choice,
    write_model_list,
)
from workspace_agent.phone import load_phone
from workspace_agent.runs import Runs
from workspace_agent.sdk_run import SdkPort, skills_listing
from workspace_agent.spaces import SpaceBusy, SpaceLock, SpaceMissing
from workspace_agent.tunnel import Link, Tunnel
from workspace_agent.window import Launch, Which, open_window, window_environment, window_unset

USAGE = (
    "Uso: python -m workspace_agent --espaco <id> [--joined | --sem-janela]\n"
    "     python -m workspace_agent --inicio\n"
    "workspace-agent: sem --espaco nem --inicio não há o que abrir. Use scripts/abrir-janela."
)
LOCK_FILE = spaces.LOCK_FILE
RUNTIME_FILE = spaces.RUNTIME_FILE


def _period(listener: object, account: str) -> dict[str, object] | None:
    settings = getattr(listener, "editor_settings", None)
    usage = getattr(settings, "usage", None)
    if usage is None or not account:
        return None
    try:
        period = usage(account)
    except Exception:
        return None
    if not isinstance(period, dict):
        return None
    return period


MODEL_TTL = 24 * 3600.0


def _claude_model_reader(
    stored: Path,
    read_key: Callable[[], str | None],
    fetch: object,
    now: Callable[[], float] = time.time,
) -> Callable[[], list[object]]:
    """A lista de modelos Claude do espaço: a guardada em `modelos.json` ou, sem ela, a da conta.

    A lista vale `MODEL_TTL` (24 h, contadas da leitura ou da data do arquivo) e some quando a chave Claude da conta
    muda (Trocar) ou sai (Retirar): o cache e o `modelos.json` são da chave que os leu. Passado o prazo, uma leitura
    que falha mantém a lista velha. A leitura que falha só se repete depois de um minuto: a janela pede a lista a
    cada desenho, e nenhum desenho faz rede enquanto a lista vale.
    """
    cache: list[object] = []
    loaded: list[float] = []
    last_failure: list[float] = []
    # A impressão da chave com que a lista foi lida; vazia antes da primeira leitura deste processo.
    seen: list[str | None] = []

    def forget() -> None:
        cache.clear()
        loaded.clear()
        last_failure.clear()
        try:
            stored.unlink()
        except OSError:
            pass

    def read() -> list[object]:
        secret = read_key()
        mark = hashlib.sha256(secret.encode("utf-8")).hexdigest() if secret else None
        if seen and seen[0] != mark:
            forget()
        seen[:] = [mark]
        if cache and loaded and now() - loaded[0] < MODEL_TTL:
            return list(cache)
        if not cache:
            kept = read_model_list(stored)
            if kept:
                try:
                    written = stored.stat().st_mtime
                except OSError:
                    written = 0.0
                cache.extend(kept)
                loaded[:] = [written]
                if now() - written < MODEL_TTL:
                    return list(cache)
        if last_failure and time.monotonic() - last_failure[0] < 60:
            return list(cache)
        if secret is None:
            return list(cache)
        try:
            listed = fetch(secret)  # type: ignore[operator]
        except Exception:
            listed = None
        if listed:
            cache[:] = list(listed)
            loaded[:] = [now()]
            last_failure.clear()
            try:
                write_model_list(stored, list(listed))
            except OSError:
                pass
        else:
            last_failure[:] = [time.monotonic()]
        return list(cache)

    return read


def _no_tunnel(_port: int, _on_drop: Callable[[], None]) -> Link:
    """O runtime não abre túnel: quem liga o túnel é o guia."""
    return Link(None, lambda: None, lambda: False)


@dataclass
class Running:
    process: Process
    listener: Listener
    window_open: bool
    # Sempre `None` em produção: a escuta da casa é do guia. Os testes põem aqui uma escuta diante
    # das rotas do celular deste runtime, como o guia faria, para conferir o contrato.
    home: HomeListener | None
    tunnel: Tunnel
    runs: Runs | ExtensionReadOnly
    copy_root: Path
    editor: object | None
    key_path: Path
    scope: Scope | None = None
    machine_root: Path | None = None
    lock: SpaceLock | None = None
    writer: ConversationWriter | None = None
    credential: str = ""
    profile: Path | None = None
    window_target: str | None = None
    space: Space | None = None
    launch: Launch | None = None
    which: Which | None = None
    # Espaço com extensão: a conferência de 24 h, parada em `stop`.
    extension_loop: UpdateLoop | None = None
    extension_installer: ExtensionInstaller | None = None
    # Frase da recusa de abrir a janela (pasta da conta de extensão inválida); vazia quando não houve.
    window_refusal: str = ""


def _folder_warning(runs: ExtensionReadOnly, journal: Journal, since: float) -> Callable[[], str]:
    """Aviso de pasta errada (D5): sessão do espaço no `~/.claude` padrão numa conta que não é a padrão.

    Só a data de modificação; vai a Detalhes e, uma vez, a Logs com a frase fixa (sem caminho da pessoa).
    """
    noted = False

    def check() -> str:
        nonlocal noted
        text = default_folder_warning(Path.home(), [item.path for item in runs.scope().roots], since)
        if text and not noted:
            noted = True
            journal.record(text, error=True, part="Extensão")
        return text

    return check


ACCOUNT_FOLDER_REFUSED = (
    "A janela não abriu: a pasta da conta do Claude não é segura ou não existe mais. "
    "Escolha outra conta ou crie o espaço de novo."
)


def _extension_window(machine: Path, accounts: Path, found: Space) -> tuple[str, tuple[str, ...], str]:
    """`CLAUDE_CONFIG_DIR`, o que sai do ambiente da janela e a recusa (task 3.6). Vazio fora do espaço com extensão.

    A conta padrão não leva a variável (e a herdada sai); outra conta leva o caminho absoluto da pasta dela.
    Se a pasta de outra conta não vale (link simbólico, conta apagada), a recusa vem preenchida: a janela não
    abre, para a extensão não cair no `~/.claude` da conta padrão.
    """
    if not is_extension(found.provider):
        return "", (), ""
    record = account_record(accounts, found.account)
    standard = _is_default_account(record)
    folder = None if standard else config_dir_of(machine, record, Path.home())
    refused = "" if standard or folder is not None else ACCOUNT_FOLDER_REFUSED
    return (str(folder) if folder is not None else ""), window_unset(found.provider, standard), refused


def _is_default_account(record: dict[str, object] | None) -> bool:
    return record is not None and record.get("configDir") == DEFAULT_CONFIG


def show_window(running: Running) -> dict[str, object]:
    """`/controle/janela`: o runtime que o guia subiu sem janela abre a dele. Com janela, nada muda."""
    if running.window_open and not editor_has_left(running.editor):
        return {"opened": False, "window": True}
    if running.launch is None or running.which is None or running.profile is None:
        return {"opened": False, "window": False}
    scope = running.scope
    if running.extension_loop is not None:
        running.extension_loop.wait_first(extension_install.FIRST_WAIT)
    window_config = (
        _extension_window(running.machine_root, running.key_path, running.space)
        if running.space is not None and running.machine_root is not None
        else ("", (), "")
    )
    if window_config[2]:
        running.window_refusal = window_config[2]
        running.listener.journal.record(window_config[2], error=True, part="Extensão")
        return {"opened": False, "window": False}
    opened, editor = open_window(
        launch=running.launch,
        which=running.which,
        profile_dir=running.profile,
        folder=running.window_target,
        space=running.space,
        env=(
            window_environment(
                listener_url=running.listener.url,
                credential=running.credential,
                space_id=scope.space_id,
                config_dir=window_config[0],
            )
            if scope is not None and scope.space_id
            else None
        ),
        unset=window_config[1],
    )
    if opened:
        running.editor = editor
        running.window_open = True
        spaces.write_runtime(running.copy_root / RUNTIME_FILE, os.getpid(), running.listener.port, running.credential, True)
        running.listener.journal.record("A janela abriu no runtime que já atendia o celular.", part="Aplicativo")
    return {"opened": opened, "window": opened}


def ask_for_window(space: str, *, data_root: Path | None = None, timeout: float = 5.0) -> bool:
    """O espaço já tem runtime: pede a ele que abra a janela. Falso se ele já tinha janela ou não respondeu."""
    import http.client

    machine = data_root if data_root is not None else data_home()
    try:
        stored = spaces.read_runtime(spaces.space_dir(machine, space) / RUNTIME_FILE)
    except ValueError:
        return False
    if stored is None or not isinstance(stored.get("port"), int) or not isinstance(stored.get("credential"), str):
        return False
    connection = http.client.HTTPConnection("127.0.0.1", int(stored["port"]), timeout=timeout)  # type: ignore[arg-type]
    try:
        connection.request(
            "POST",
            "/controle/janela",
            body=b"{}",
            headers={"Authorization": f"Bearer {stored['credential']}", "Content-Type": "application/json", "Content-Length": "2"},
        )
        response = connection.getresponse()
        answer = json.loads(response.read().decode("utf-8")) if response.status == 200 else {}
    except (OSError, http.client.HTTPException, UnicodeError, json.JSONDecodeError):
        return False
    finally:
        connection.close()
    return isinstance(answer, dict) and answer.get("opened") is True


def start(
    *,
    launch: Launch = subprocess.Popen,
    which: Which = shutil.which,
    profile_dir: Path | None = None,
    pick: Pick | None = None,
    key_path: Path | None = None,
    phone_path: Path | None = None,
    run_port: object | None = None,
    list_models: object | None = None,
    list_claude_models: object | None = None,
    launch_window: bool = True,
    space: str,
    data_root: Path | None = None,
    headless: bool = False,
    extension_client: GalleryClient | None = None,
    extension_loop_interval: float | None = None,
    extension_stop: threading.Event | None = None,
) -> Running:
    """Sobe o runtime do espaço `space`, que tem de existir em `espacos/`. Sem espaço o runtime não sobe: não há mais dados na raiz antiga.

    O lock do espaço vem antes de qualquer gravação: o segundo runtime sai com `SpaceBusy` sem gravar.
    O runtime não abre a escuta da casa nem o túnel: o celular chega pelo guia, em `/celular/<rota>`.
    """
    machine = data_root if data_root is not None else data_home()
    found = spaces.read_space(machine, space)
    if found is None:
        raise SpaceMissing(space)
    root = spaces.space_dir(machine, space)
    lock = SpaceLock(root / LOCK_FILE)
    if not lock.acquire():
        raise SpaceBusy(str(root))
    try:
        return _start_locked(
            lock=lock,
            found=found,
            root=root,
            machine=machine,
            launch=launch,
            which=which,
            profile_dir=profile_dir,
            pick=pick,
            key_path=key_path,
            phone_path=phone_path,
            run_port=run_port,
            list_models=list_models,
            list_claude_models=list_claude_models,
            launch_window=launch_window,
            headless=headless,
            extension_client=extension_client,
            extension_loop_interval=extension_loop_interval,
            extension_stop=extension_stop,
        )
    except BaseException:
        spaces.remove_runtime(root / RUNTIME_FILE)
        lock.release()
        raise


def _start_locked(
    *,
    lock: SpaceLock,
    found: Space,
    root: Path,
    machine: Path,
    launch: Launch,
    which: Which,
    profile_dir: Path | None,
    pick: Pick | None,
    key_path: Path | None,
    phone_path: Path | None,
    run_port: object | None,
    list_models: object | None,
    launch_window: bool,
    list_claude_models: object | None = None,
    headless: bool = False,
    extension_client: GalleryClient | None = None,
    extension_loop_interval: float | None = None,
    extension_stop: threading.Event | None = None,
) -> Running:
    process = Process()
    mark_process_up(process)
    stored_key = key_path if key_path is not None else adopted_key_path(machine)
    scope = scope_of(found)
    folders = Folders(Catalog(scope.roots, scope.roots[0].name), root / "folders.json")
    stored_model = root / "model.json"
    stored_phone = phone_path if phone_path is not None else machine / "phone-secret.json"
    profile = profile_dir if profile_dir is not None else root / "editor"
    window_target: str | None = str(spaces.write_workspace(machine, found))
    account = scope.account
    keys = PlatformKeys(load_gate(stored_key, account), stored_key)
    keys.account = account
    # O segredo do celular é do guia: o runtime só lê o arquivo, para tirá-lo dos logs se ele aparecer.
    phone = load_phone(stored_phone)
    # Quem fala com `api.cursor.com` (modelos, consumo, run do Cursor) só recebe a chave de conta do Cursor:
    # num espaço Claude a chave é da Anthropic e não sai por esses caminhos.
    claude_space = found.provider == "claude"
    extension_space = is_extension(found.provider)
    # Só a conta do Cursor lê a chave desse caminho; a de extensão nem tem chave (D11).
    cursor_space = found.provider == DEFAULT_PROVIDER
    read_key = lambda: read_platform_key(keys.path, account) if cursor_space else None  # noqa: E731
    # A run lê a chave da conta do espaço, do provedor dele: o Cursor nunca recebe a do Claude (`read_key`), nem o contrário.
    run_key = lambda: read_platform_key(keys.path, account)  # noqa: E731
    # A escolha do Cursor fica no topo de `model.json`; a do Claude, na chave `claude` (a do topo não vale num espaço Claude).
    choice_key = "claude" if claude_space else None
    journal = Journal()
    journal.record("Processo no ar. A janela e a escuta local subiram.", part="Processo")
    credential = spaces.new_credential()
    runs: Runs | ExtensionReadOnly
    if extension_space:
        # Espaço com extensão: sem porta de run, sem `Runs`, sem `conversations.json` e sem modelos (D6). O celular só lê.
        runs = ExtensionReadOnly(
            scope,
            config_dir_of(machine, account_record(stored_key, account), Path.home()),
            hidden=lambda: [phone.secret or "", credential],
            note=lambda text: journal.record(text, error=True, part="Extensão"),
        )
        phone_routes = PhoneRoutes(runs, journal, hidden=lambda: [phone.secret or "", credential])
    else:
        port_made = run_port if run_port is not None else (ClaudePort(root / "claude") if claude_space else SdkPort())
        runs = Runs(
            scope,
            keys.gate,
            run_key,
            folders.is_dir,
            port_made,
            lambda: load_choice(stored_model, choice_key).for_run(),
        )
        runs.restore(root / "conversations.json")

        def _save_model(choice: object) -> None:
            if choice in (None, "auto", ""):
                save_choice(stored_model, ModelChoice(None, ()), choice_key)
                return
            if isinstance(choice, dict):
                model_id = choice.get("id")
                if not isinstance(model_id, str) or model_id.strip() in {"", "auto"}:
                    save_choice(stored_model, ModelChoice(None, ()), choice_key)
                    return
                params: list[tuple[str, str]] = []
                raw_params = choice.get("params")
                if isinstance(raw_params, list):
                    for item in raw_params:
                        if not isinstance(item, dict):
                            continue
                        key = item.get("id")
                        value = item.get("value")
                        if isinstance(key, str) and isinstance(value, str) and key and value:
                            params.append((key, value))
                save_choice(stored_model, ModelChoice(model_id.strip(), tuple(params)), choice_key)
                return
            if isinstance(choice, str):
                save_choice(stored_model, ModelChoice(choice, ()), choice_key)

        runs.save_model = _save_model
        phone_routes = PhoneRoutes(
            runs,
            journal,
            (list_claude_models if list_claude_models is not None else claude_models)
            if claude_space
            else (list_models if list_models is not None else fetch_models),
            stored_model,
            run_key if claude_space else read_key,
            hidden=lambda: [phone.secret or ""],
            on_models=lambda listed: write_model_list(root / MODEL_LIST, listed),
        )
    tunnel = Tunnel(_no_tunnel)
    listener = Listener(
        folders,
        pick if pick is not None else default_pick,
        keys,
        phone,
        None,
        tunnel,
        None,
        journal,
        list_models if list_models is not None else fetch_models,
        space_root=root,
        machine_root=machine,
        account=account,
        credential=credential,
    )
    listener.phone_routes = phone_routes
    if not extension_space:
        listener.chat_runs = runs
        listener.on_models = lambda listed: write_model_list(root / MODEL_LIST, listed)
        phone_routes.space_models = listener.models_now
    if extension_space and not _is_default_account(account_record(stored_key, account)):
        listener.editor_settings.extension_warning = _folder_warning(runs, journal, time.time())
    listener.editor_settings.space = {"id": found.id, "name": found.name, "color": found.color, "provider": found.provider}
    listener.editor_settings.recreate_shortcut = lambda: _recreate_launcher(machine, found.id)

    def _reload_roots() -> bool:
        """Os diretórios mudaram no Início: o runtime os adota na hora se não há run em curso."""
        current = spaces.read_space(machine, found.id)
        if current is None or current.account != scope.account:
            return False
        wanted = Scope(scope.space_id, scope.space_name, scope.account, current.folders)
        if not runs.rescope(wanted):
            return False
        folders.catalog = Catalog(wanted.roots, wanted.roots[0].name)
        return True

    listener.on_reload = _reload_roots
    writer: ConversationWriter | None = None
    if not extension_space:
        assert isinstance(runs, Runs)
        runs.image_base = listener.url
        runs.image_query = f"credencial={credential}"
        port = runs.port
        settings = listener.editor_settings
        if isinstance(port, (SdkPort, ClaudePort)):
            port.questions = runs.questions
            port.servers_for = settings.servers_for_run
            port.skills_for = settings.run_skills
            port.read_skill = settings.read_skill
        if isinstance(port, ClaudePort):
            # As regras recebem as raízes atuais do espaço, lidas a cada run (o Início pode trocá-las).
            port.append_text = lambda: settings.rules_append(runs._root_paths())
            port.rules_for = lambda: settings.rules_for(runs._root_paths())
            port.read_rule = lambda name: settings.read_rule(runs._root_paths(), name)
            # Logs recebe só as frases fixas da porta; o texto de erro do SDK (traz `stderr`) nunca chega aqui.
            port.log = lambda text: journal.record(text, error=True, part="Claude")
            port.on_spend = lambda who, _session, spent: record_spend(
                machine,
                who or scope.account,
                cost_usd=spent.cost_usd,
                input_tokens=spent.input_tokens,
                output_tokens=spent.output_tokens,
                cache_read=spent.cache_read,
                cache_write=spent.cache_write,
            )
        runs.provider = found.provider
        runs.skills_for = listener.editor_settings.run_skills
        runs.read_skill = listener.editor_settings.read_skill
        runs.worktrees = listener.editor_settings.trees
        # O limite do período é do Cursor: o espaço Claude não lê o consumo dele.
        runs.read_period = (lambda: None) if claude_space else (lambda: _period(listener, account))
        runs.read_models = lambda: list(listener._models or [])
        if claude_space:
            # No espaço Claude a lista da janela, a do /best-of-n e a do celular são a lista Claude.
            claude_list = _claude_model_reader(
                root / MODEL_LIST, run_key, list_claude_models if list_claude_models is not None else claude_models
            )
            runs.read_models = claude_list
            runs.read_provider_models = claude_list
            phone_routes.space_models = claude_list
            phone_routes.choice_key = "claude"

        def _context_bits() -> dict[str, object]:
            settings = listener.editor_settings
            skills = settings.run_skills() if hasattr(settings, "run_skills") else []
            # Rules fica fora por padrão: o projeto não envia regras ao Cursor (`sdk_run._local_options`), então a linha
            # não tem fonte contável. `rules_text` segue em `context_usage` e em `rules_text(roots)` para a task 1.6b.
            return {"skillsText": skills_listing(skills), "rulesText": ""}

        runs.context_bits = _context_bits

        def _redactions() -> tuple[str, ...]:
            hidden = [*secrets_in(stored_key), credential]
            if phone.secret:
                hidden.append(phone.secret)
            return tuple(hidden)

        # Hash dos bytes de cada arquivo gravado nesta subida: a conversa que não mudou não volta ao disco.
        digests: dict[str, str] = {}
        writer = ConversationWriter(
            lambda: write_conversations(root, runs, account, _redactions(), digests=digests),
            runs.changes,
            write_some=lambda batch: write_conversations(root, runs, account, _redactions(), batch, digests),
        )
        # `on_settled` roda com a trava do estado: `settled` só marca e acorda a thread do gravador.
        runs.on_settled = writer.settled
        runs.on_lines = writer.mark
        writer.start()
        # `restore` só marcou as runs em curso «a reanexar» (sem chamar o SDK); religar à porta é E/S e roda fora do boot.
        threading.Thread(target=runs.reattach, name="workspace-agent-reanexar", daemon=True).start()
    listener.extensions_dir = profile / "extensions"
    listener.editor_settings.extensions_dir = listener.extensions_dir
    listener.gallery_client = OpenVsxClient()
    update_loop, extension_installer = _setup_extension(
        found, listener, journal, profile / "extensions", extension_client, extension_loop_interval, extension_stop
    )
    listener.serve()
    spaces.write_runtime(root / RUNTIME_FILE, os.getpid(), listener.port, credential, not headless)
    os.environ["WORKSPACE_AGENT_LISTENER"] = listener.url
    os.environ["WORKSPACE_AGENT_CREDENTIAL"] = credential
    if scope.space_id:
        os.environ["WORKSPACE_AGENT_ESPACO"] = scope.space_id
    profile.mkdir(parents=True, exist_ok=True)
    notice: dict[str, object] = {"url": listener.url, "credential": credential}
    spaces._atomic(
        profile / "workspace-agent-listener.json",
        (json.dumps(notice, ensure_ascii=False) + "\n").encode("utf-8"),
        0o600,
    )
    window_refusal = ""
    if launch_window:
        # A janela só abre com a extensão já em disco (ela é lida na subida do Code-OSS); o celular não espera por isso.
        if update_loop is not None:
            update_loop.wait_first(extension_install.FIRST_WAIT)
        window_config = _extension_window(machine, stored_key, found)
        window_refusal = window_config[2]
        if window_refusal:
            journal.record(window_refusal, error=True, part="Extensão")
            window_open, editor = False, None
        else:
            window_open, editor = open_window(
                launch=launch,
                which=which,
                profile_dir=profile,
                folder=window_target,
                space=found,
                env=(
                    window_environment(
                        listener_url=listener.url,
                        credential=credential,
                        space_id=scope.space_id,
                        config_dir=window_config[0],
                    )
                    if scope.space_id
                    else None
                ),
                unset=window_config[1],
            )
    else:
        window_open, editor = False, None
    running = Running(
        process=process,
        listener=listener,
        window_open=window_open,
        home=None,
        tunnel=tunnel,
        runs=runs,
        copy_root=root,
        editor=editor,
        key_path=stored_key,
        scope=scope,
        machine_root=machine,
        lock=lock,
        writer=writer,
        credential=credential,
        profile=profile,
        window_target=window_target,
        space=found,
        launch=launch,
        which=which,
        extension_loop=update_loop,
        extension_installer=extension_installer,
        window_refusal=window_refusal,
    )
    listener.on_window = lambda: show_window(running)
    return running


def _setup_extension(
    found: Space,
    listener: Listener,
    journal: Journal,
    extensions_dir: Path,
    client: GalleryClient | None,
    interval: float | None,
    stop_event: threading.Event | None,
) -> tuple[UpdateLoop | None, ExtensionInstaller | None]:
    """Espaço com extensão: instala a do Claude se falta e confere a versão nova ao subir e a cada 24 h.

    Tudo numa thread: o runtime serve o celular (a lista de conversas) sem esperar a rede.

    Logs recebe só a frase fixa da versão ou a recusa curta, nunca URL nem caminho. Sem rede o espaço sobe do mesmo jeito.
    """
    if not is_extension(found.provider):
        return None, None
    installer = ExtensionInstaller(
        extensions_dir,
        client if client is not None else OpenVsxClient(),
        note=lambda text, failed: journal.record(text, error=failed, part="Extensão"),
    )

    loop = UpdateLoop(
        installer.check_update,
        **({"interval": interval} if interval is not None else {}),
        stop_event=stop_event,
        first=installer.ensure,
    )

    def read() -> dict[str, object]:
        # Só a janela pergunta isto: espera a primeira instalação um tempo limitado. A lista do celular não passa por aqui.
        loop.wait_first(extension_install.FIRST_WAIT)
        pending = installer.pending_version
        return {
            "state": installer.state(),
            "version": installer.installed_version() or "",
            "pendingReload": bool(pending),
            "pendingVersion": pending,
        }

    def retry() -> dict[str, object]:
        installer.retry()
        return read()

    listener.read_extension = read
    listener.on_extension = retry
    loop.start()
    return loop, installer


def _recreate_launcher(machine: Path, space_id: str) -> str | None:
    """Recriar atalho deste espaço: grava de novo o lançador dele. Devolve o texto do problema, ou `None`."""
    current = spaces.read_space(machine, space_id)
    if current is None:
        return shortcut.FAILURES["write_failed"]
    failure = shortcut.launcher_for(current)
    return shortcut.FAILURES.get(failure, shortcut.FAILURES["write_failed"]) if failure else None


def rules_text(roots: list[str]) -> str:
    """`.cursor/rules` de cada raiz do espaço, na ordem delas."""
    text = ""
    for raw in roots:
        rules = Path(raw) / ".cursor" / "rules"
        if not rules.is_dir():
            continue
        for path in sorted(rules.glob("*")):
            if path.is_file():
                try:
                    text += path.read_text(encoding="utf-8")
                except (OSError, UnicodeError):
                    pass
    return text


def editor_has_left(editor: object | None) -> bool:
    if editor is None:
        return False
    poll = getattr(editor, "poll", None)
    if not callable(poll):
        return False
    return poll() is not None


def stop(running: Running) -> None:
    """Grava o espaço e encerra só este runtime: escuta local, ponte do SDK, `runtime.json` e o lock."""
    try:
        if running.extension_loop is not None:
            running.extension_loop.stop()
        if running.writer is not None:
            running.writer.stop()
        redact = list(secrets_in(running.key_path))
        phone_secret = running.listener.phone.secret or (running.home.phone.secret if running.home is not None else None)
        if phone_secret:
            redact.append(phone_secret)
        if running.credential:
            redact.append(running.credential)
        persist_copy(
            running.copy_root,
            running.runs,
            tuple(redact),
            running.scope.account if running.scope is not None else existing_active_id(running.key_path),
            running.machine_root,
            provider=running.space.provider if running.space is not None else DEFAULT_PROVIDER,
        )
    finally:
        running.runs.close()
        running.tunnel.disconnect()
        running.listener.close()
        if running.home is not None:
            running.home.close()
        spaces.remove_runtime(running.copy_root / RUNTIME_FILE)
        if running.lock is not None:
            running.lock.release()
        running.process.mark_stopped()


def window_failed(editor: object | None) -> bool:
    """A janela terminou sozinha com erro (o Electron não arrancou ou caiu)."""
    poll = getattr(editor, "poll", None)
    if not callable(poll):
        return False
    code = poll()
    return isinstance(code, int) and code > 0


@dataclass(frozen=True)
class Arguments:
    space: str | None = None
    joined: bool = False
    headless: bool = False
    lobby: bool = False
    notice: str = ""


def parse_arguments(argv: list[str], env: dict[str, str] | None = None) -> Arguments:
    """`--espaco <id>`, `--joined` (a janela subiu o runtime) e `--sem-janela`."""
    import argparse

    parser = argparse.ArgumentParser(prog="workspace_agent", add_help=False)
    parser.add_argument("--espaco", dest="space", default=None)
    parser.add_argument("--joined", action="store_true")
    parser.add_argument("--sem-janela", dest="headless", action="store_true")
    parser.add_argument("--inicio", dest="lobby", action="store_true")
    parser.add_argument("--aviso", dest="notice", default="")
    known, _rest = parser.parse_known_args(argv)
    environ = env if env is not None else dict(os.environ)
    space = known.space.strip() if isinstance(known.space, str) and known.space.strip() else None
    return Arguments(
        space,
        known.joined or environ.get("WORKSPACE_AGENT_JOINED") == "1",
        known.headless,
        known.lobby,
        known.notice.strip() if isinstance(known.notice, str) else "",
    )


def bring_to_front(
    space: str,
    *,
    data_root: Path | None = None,
    launch: Launch = subprocess.Popen,
    which: Which = shutil.which,
) -> bool:
    """O espaço já tem runtime: relança o Code-OSS com o mesmo `--user-data-dir`, sem gravar nada.

    O Code-OSS entrega o pedido à janela aberta, que vem para a frente, e o relançamento sai sozinho.
    """
    machine = data_root if data_root is not None else data_home()
    found = spaces.read_space(machine, space)
    if found is None:
        return False
    target = spaces.workspace_file(machine, found)
    opened, _editor = open_window(
        launch=launch,
        which=which,
        profile_dir=spaces.space_dir(machine, space) / "editor",
        folder=str(target) if target.is_file() else found.main.path if found.main else None,
        prepare=False,
    )
    return opened


def main_lobby(args: Arguments) -> None:
    """`--inicio`: o Início, uma janela só com a lista de espaços e as contas. Fechar a janela o encerra."""
    from workspace_agent.application import _end_editor
    from workspace_agent import lobby as lobby_module

    try:
        running = lobby_module.start_lobby(launch_window=not args.joined, notice=args.notice)
    except SpaceBusy:
        # Já há um Início: este sai sem gravar nada, e a janela dele vem para a frente.
        if not args.joined:
            lobby_module.bring_lobby_to_front()
        sys.exit(0)
    if not args.joined and not running.window_open:
        print(
            "workspace-agent: a janela não abriu. Não há ../code-oss/.build/electron/code-oss nem code-oss no PATH. "
            "Corra scripts/instalar.",
            file=sys.stderr,
            flush=True,
        )
        lobby_module.stop_lobby(running)
        sys.exit(1)
    # O Início mostra na seção Celular se o guia não subiu.
    threading.Thread(target=_ensure_guide_quietly, args=(None,), name="workspace-agent-garantir-guia", daemon=True).start()
    closed = threading.Event()
    running.listener.on_close = closed.set
    left = threading.Event()

    def watch() -> None:
        while not closed.is_set():
            time.sleep(0.5)
            if editor_has_left(running.editor):
                left.set()
                closed.set()

    threading.Thread(target=watch, name="workspace-agent-inicio-window", daemon=True).start()
    try:
        while not closed.is_set():
            closed.wait(0.5)
    except KeyboardInterrupt:
        pass
    finally:
        failed = left.is_set() and window_failed(running.editor)
        _end_editor(running.editor)
        lobby_module.stop_lobby(running)
    if failed:
        print("workspace-agent: a janela terminou com erro. A saída dela está acima.", file=sys.stderr, flush=True)
        sys.exit(1)


def _ensure_guide_quietly(journal: Journal | None) -> None:
    """O espaço subiu e o guia não respondeu: sobe o guia. Falhar fica só no log."""
    from workspace_agent import guide

    try:
        found = guide.ensure_guide()
    except Exception:
        found = None
    if journal is None:
        return
    if found is None:
        journal.record("O guia não subiu. O celular não alcança os espaços até ele subir.", error=True, part="Guia")
    elif found.get("homeBusy") is True:
        journal.record(guide.HOME_BUSY, error=True, part="Guia")


def main(argv: list[str] | None = None) -> None:
    from workspace_agent.application import IdleWatch, close_application, idle_over, open_application

    args = parse_arguments(list(sys.argv[1:] if argv is None else argv))
    if args.lobby:
        main_lobby(args)
        return
    if args.space is None:
        # Não há mais runtime sobre os dados antigos: o processo é de um espaço (`--espaco`) ou o Início (`--inicio`).
        print(USAGE, file=sys.stderr, flush=True)
        sys.exit(2)
    try:
        app = open_application(joined=args.joined, headless=args.headless and not args.joined, space=args.space)
    except SpaceBusy:
        # Um runtime deste espaço já está no ar: este sai sem gravar nada. Se ele está sem janela,
        # abre a dele; se já tem janela, o relançamento a traz para a frente.
        if not args.joined and not args.headless and not ask_for_window(args.space):
            bring_to_front(args.space)
        sys.exit(0)
    except SpaceMissing:
        print("workspace-agent: esse espaço não existe mais. O atalho pode ser apagado.", file=sys.stderr, flush=True)
        sys.exit(2)
    if args.headless:
        app.running.window_open = False
    if not (args.joined or args.headless) and not app.running.window_open and app.running.window_refusal:
        print(f"workspace-agent: {app.running.window_refusal}", file=sys.stderr, flush=True)
        close_application(app)
        sys.exit(1)
    if not (args.joined or args.headless) and not app.running.window_open:
        app.running.listener.journal.record(
            "A janela não abriu: nem o Electron compilado do code-oss nem code-oss no PATH. Corra scripts/instalar.",
            error=True,
            part="Aplicativo",
        )
        print(
            "workspace-agent: a janela não abriu. Não há ../code-oss/.build/electron/code-oss nem code-oss no PATH. "
            "Corra scripts/instalar.",
            file=sys.stderr,
            flush=True,
        )
        close_application(app)
        sys.exit(1)
    if not args.headless:
        threading.Thread(
            target=_ensure_guide_quietly,
            args=(app.running.listener.journal,),
            name="workspace-agent-garantir-guia",
            daemon=True,
        ).start()
    closed = threading.Event()
    app.running.listener.on_close = closed.set
    idle = IdleWatch()
    app.running.listener.on_phone = idle.touch
    left = threading.Event()

    def watch() -> None:
        while not closed.is_set():
            time.sleep(0.5)
            if editor_has_left(app.running.editor):
                left.set()
                closed.set()
            elif idle_over(app, idle):
                # Sem janela, sem run em curso e sem pedido do celular há 10 minutos.
                app.running.listener.journal.record("Espaço ocioso sem janela. O runtime encerra.", part="Aplicativo")
                closed.set()

    threading.Thread(target=watch, name="workspace-agent-window", daemon=True).start()
    try:
        while not closed.is_set():
            closed.wait(0.5)
    except KeyboardInterrupt:
        pass
    finally:
        failed = left.is_set() and window_failed(app.running.editor)
        close_application(app)
    if failed:
        print("workspace-agent: a janela terminou com erro. A saída dela está acima.", file=sys.stderr, flush=True)
        sys.exit(1)


if __name__ == "__main__":
    main()
