from pathlib import Path

import pytest


@pytest.fixture(autouse=True)
def _no_real_code_oss(tmp_path_factory: pytest.TempPathFactory, monkeypatch: pytest.MonkeyPatch) -> None:
    """Nenhum teste acha o Electron compilado desta máquina por acaso."""
    empty: Path = tmp_path_factory.mktemp("sem-code-oss")
    monkeypatch.setenv("WORKSPACE_AGENT_CODE_OSS", str(empty))
