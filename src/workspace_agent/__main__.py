"""Sobe e encerra o processo nesta máquina."""

from __future__ import annotations

import shutil
import signal
import subprocess
from dataclasses import dataclass
from pathlib import Path

from workspace_agent.domain import Process, mark_process_up
from workspace_agent.folders import Folders, Pick, default_folders_path, default_pick, load_catalog
from workspace_agent.http import Listener
from workspace_agent.keys import Confirm, confirm_account, default_key_path, load_gate, PlatformKeys
from workspace_agent.window import Launch, Which, default_profile_dir, open_window


@dataclass
class Running:
    process: Process
    listener: Listener
    window_open: bool


def start(
    *,
    launch: Launch = subprocess.Popen,
    which: Which = shutil.which,
    profile_dir: Path | None = None,
    folders_path: Path | None = None,
    pick: Pick | None = None,
    key_path: Path | None = None,
    confirm: Confirm | None = None,
) -> Running:
    process = Process()
    mark_process_up(process)
    stored = folders_path if folders_path is not None else default_folders_path()
    folders = Folders(load_catalog(stored), stored)
    stored_key = key_path if key_path is not None else default_key_path()
    keys = PlatformKeys(load_gate(stored_key), stored_key)
    listener = Listener(
        folders,
        pick if pick is not None else default_pick,
        keys,
        confirm if confirm is not None else confirm_account,
    )
    listener.serve()
    window_open = open_window(
        listener.url,
        launch=launch,
        which=which,
        profile_dir=profile_dir if profile_dir is not None else default_profile_dir(),
    )
    return Running(process=process, listener=listener, window_open=window_open)


def stop(running: Running) -> None:
    running.listener.close()
    running.process.mark_stopped()


def main() -> None:
    running = start()
    try:
        signal.pause()
    except KeyboardInterrupt:
        pass
    finally:
        stop(running)


if __name__ == "__main__":
    main()
