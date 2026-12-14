"""Sobe e encerra o processo nesta máquina."""

from __future__ import annotations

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

from workspace_agent.copy_store import adopted_key_path, existing_active_id, persist_copy, secrets_in
from workspace_agent.domain import Process, mark_process_up
from workspace_agent.folders import Folders, Pick, default_folders_path, default_pick, load_catalog
from workspace_agent.gallery import OpenVsxClient
from workspace_agent.http import HOME_PORT, HomeListener, Listener, lan_ipv4
from workspace_agent.journal import Journal
from workspace_agent.installer import Installer
from workspace_agent.keys import load_gate, PlatformKeys, read_platform_key
from workspace_agent.models import ModelChoice, default_model_path, fetch_models, load_choice, save_choice
from workspace_agent.phone import default_phone_path, load_phone
from workspace_agent.runs import Runs
from workspace_agent.sdk_run import SdkPort
from workspace_agent.tunnel import Opener, Tunnel, open_cloudflared
from workspace_agent.window import Launch, Which, default_profile_dir, open_window

Lan = Callable[[], str | None]


def _period(listener: object, key_path: Path) -> dict[str, object] | None:
    settings = getattr(listener, "editor_settings", None)
    usage = getattr(settings, "usage", None)
    account = existing_active_id(key_path) or ""
    if usage is None or not account:
        return None
    try:
        period = usage(account)
    except Exception:
        return None
    if not isinstance(period, dict):
        return None
    return period


@dataclass
class Running:
    process: Process
    listener: Listener
    window_open: bool
    home: HomeListener | None
    tunnel: Tunnel
    runs: Runs
    copy_root: Path
    editor: object | None
    key_path: Path


def start(
    *,
    launch: Launch = subprocess.Popen,
    which: Which = shutil.which,
    profile_dir: Path | None = None,
    folders_path: Path | None = None,
    pick: Pick | None = None,
    key_path: Path | None = None,
    phone_path: Path | None = None,
    home: tuple[str, int] | None = None,
    lan: Lan | None = None,
    open_tunnel: Opener | None = None,
    run_port: object | None = None,
    locate: object | None = None,
    install: object | None = None,
    installer: Installer | None = None,
    list_models: object | None = None,
    launch_window: bool = True,
) -> Running:
    process = Process()
    mark_process_up(process)
    stored = folders_path if folders_path is not None else default_folders_path()
    folders = Folders(load_catalog(stored), stored)
    stored_key = key_path if key_path is not None else adopted_key_path()
    keys = PlatformKeys(load_gate(stored_key), stored_key)
    stored_model = default_model_path(stored_key)
    stored_phone = phone_path if phone_path is not None else default_phone_path()
    phone = load_phone(stored_phone)
    phone.ensure()
    bind = home if home is not None else ("0.0.0.0", HOME_PORT)
    runs = Runs(
        folders.catalog,
        keys.gate,
        lambda: read_platform_key(keys.path),
        folders.is_dir,
        run_port if run_port is not None else SdkPort(),
        lambda: load_choice(stored_model).for_run(),
    )
    runs.restore(stored.parent / "conversations.json")
    runs.read_account = lambda: existing_active_id(stored_key) or ""

    def _save_model(choice: object) -> None:
        if choice in (None, "auto", ""):
            save_choice(stored_model, ModelChoice(None, ()))
            return
        if isinstance(choice, dict):
            model_id = choice.get("id")
            if not isinstance(model_id, str) or model_id.strip() in {"", "auto"}:
                save_choice(stored_model, ModelChoice(None, ()))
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
            save_choice(stored_model, ModelChoice(model_id.strip(), tuple(params)))
            return
        if isinstance(choice, str):
            save_choice(stored_model, ModelChoice(choice, ()))

    runs.save_model = _save_model
    journal = Journal()
    journal.record("Processo no ar. A janela e a escuta da casa subiram.", part="Processo")
    try:
        home_listener: HomeListener | None = HomeListener(
            phone,
            bind,
            runs,
            journal,
            list_models if list_models is not None else fetch_models,
            stored_model,
            lambda: read_platform_key(keys.path),
        )
    except OSError:
        home_listener = None
    else:
        home_listener.serve()
    host = None
    if home_listener is not None:
        try:
            host = (lan if lan is not None else lan_ipv4)()
        except OSError:
            host = None
    address = f"{host}:{home_listener.port}" if home_listener is not None and host else None
    tunnel = Tunnel(
        open_tunnel if open_tunnel is not None else open_cloudflared,
        locate if locate is not None else None,
        install if install is not None else None,
    )
    tunnel.on_note = lambda text, error=False: journal.record(text, error=error, part="Túnel")
    listener = Listener(
        folders,
        pick if pick is not None else default_pick,
        keys,
        phone,
        address,
        tunnel,
        home_listener.port if home_listener is not None else None,
        journal,
        installer,
        list_models if list_models is not None else fetch_models,
    )
    listener.chat_runs = runs
    runs.image_base = listener.url
    port = runs.port
    if isinstance(port, SdkPort):
        settings = listener.editor_settings
        port.questions = runs.questions
        port.servers_for = settings.servers_for_run
        port.skills_for = settings.run_skills
        port.read_skill = settings.read_skill
    runs.skills_for = listener.editor_settings.run_skills
    runs.read_skill = listener.editor_settings.read_skill
    runs.worktrees = listener.editor_settings.trees
    runs.read_period = lambda: _period(listener, stored_key)
    runs.read_models = lambda: list(listener._models or [])

    def _context_bits() -> dict[str, object]:
        settings = listener.editor_settings
        skills = len(settings.run_skills()) if hasattr(settings, "run_skills") else 0
        account = existing_active_id(stored_key) or ""
        servers = settings.servers_for_run(account) if hasattr(settings, "servers_for_run") else {}
        tools = 0
        if isinstance(servers, dict):
            for server in servers.values():
                if isinstance(server, dict):
                    listed = server.get("tools") or server.get("toolCount")
                    if isinstance(listed, list):
                        tools += len(listed)
                    elif isinstance(listed, int):
                        tools += listed
        rules = ""
        folder, _account = runs.scope()
        for item in folders.catalog.list():
            if item.name != folder:
                continue
            root = Path(item.path)
            for path in sorted((root / ".cursor" / "rules").glob("*")) if (root / ".cursor" / "rules").is_dir() else []:
                if path.is_file():
                    try:
                        rules += path.read_text(encoding="utf-8")
                    except OSError:
                        pass
            break
        return {"skills": skills, "mcpTools": tools, "rulesText": rules}

    runs.context_bits = _context_bits
    profile = profile_dir if profile_dir is not None else default_profile_dir()
    listener.extensions_dir = profile / "extensions"
    listener.editor_settings.extensions_dir = listener.extensions_dir
    listener.gallery_client = OpenVsxClient()
    listener.serve()
    os.environ["WORKSPACE_AGENT_LISTENER"] = listener.url
    profile.mkdir(parents=True, exist_ok=True)
    notice: dict[str, object] = {"url": listener.url}
    if home_listener is not None:
        notice["homePort"] = home_listener.port
    (profile / "workspace-agent-listener.json").write_text(
        json.dumps(notice, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    if launch_window:
        window_open, editor = open_window(
            launch=launch,
            which=which,
            profile_dir=profile,
            folder=_chosen_directory(folders),
        )
    else:
        window_open, editor = False, None
    return Running(
        process=process,
        listener=listener,
        window_open=window_open,
        home=home_listener,
        tunnel=tunnel,
        runs=runs,
        copy_root=stored.parent,
        editor=editor,
        key_path=stored_key,
    )


def _chosen_directory(folders: Folders) -> str | None:
    chosen = folders.catalog.chosen
    if not isinstance(chosen, str) or not chosen.strip():
        return None
    for item in folders.catalog.list():
        if item.name == chosen or item.path == chosen:
            return item.path
    return chosen if Path(chosen).is_dir() else None


def editor_has_left(editor: object | None) -> bool:
    if editor is None:
        return False
    poll = getattr(editor, "poll", None)
    if not callable(poll):
        return False
    return poll() is not None


def stop(running: Running) -> None:
    try:
        redact = list(secrets_in(running.key_path))
        if running.home is not None and running.home.phone.secret:
            redact.append(running.home.phone.secret)
        persist_copy(
            running.copy_root,
            running.runs,
            tuple(redact),
            existing_active_id(running.key_path),
        )
    finally:
        running.runs.close()
        running.tunnel.disconnect()
        running.listener.close()
        if running.home is not None:
            running.home.close()
        running.process.mark_stopped()


def window_failed(editor: object | None) -> bool:
    """A janela terminou sozinha com erro (o Electron não arrancou ou caiu)."""
    poll = getattr(editor, "poll", None)
    if not callable(poll):
        return False
    code = poll()
    return isinstance(code, int) and code > 0


def main() -> None:
    from workspace_agent.application import close_application, open_application

    joined = os.environ.get("WORKSPACE_AGENT_JOINED") == "1"
    app = open_application(joined=joined)
    if not joined and not app.running.window_open:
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
    closed = threading.Event()
    app.running.listener.on_close = closed.set
    left = threading.Event()

    def watch() -> None:
        while not closed.is_set():
            time.sleep(0.5)
            if editor_has_left(app.running.editor):
                left.set()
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
