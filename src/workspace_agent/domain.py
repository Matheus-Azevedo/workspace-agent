"""Estado do processo, sem socket, sem ambiente e sem navegador."""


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
