"""O Início ocupa a janela inteira e abre maximizado."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from workspace_agent.core.copy_store import ensure_editor_dir
from workspace_agent.desktop.window import default_code_oss

ROOT = Path(__file__).resolve().parents[1]
CODE = default_code_oss()


def _stored(editor: Path) -> Path:
    path = editor / "User" / "globalStorage" / "storage.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def _state(mode: int) -> dict[str, object]:
    return {"uiState": {"mode": mode, "x": 16, "y": 10, "width": 1200, "height": 800, "zoomLevel": 2}}


def test_inicio_sem_janela_gravada_abre_maximizado(tmp_path: Path) -> None:
    ensure_editor_dir(tmp_path, lobby=True)
    settings = json.loads((tmp_path / "User" / "settings.json").read_text(encoding="utf-8"))
    assert settings["window.newWindowDimensions"] == "maximized"
    assert not (tmp_path / "User" / "globalStorage" / "storage.json").exists()


def test_inicio_troca_so_o_modo_da_janela_gravada(tmp_path: Path) -> None:
    path = _stored(tmp_path)
    before = {
        "telemetry.x": "é",
        "windowsState": {
            "lastActiveWindow": _state(1),
            "lastPluginDevelopmentHostWindow": _state(3),
            "openedWindows": [],
        },
    }
    path.write_text(json.dumps(before), encoding="utf-8")
    ensure_editor_dir(tmp_path, lobby=True)
    before["windowsState"]["lastActiveWindow"]["uiState"]["mode"] = 0  # type: ignore[index]
    before["windowsState"]["lastPluginDevelopmentHostWindow"]["uiState"]["mode"] = 0  # type: ignore[index]
    assert json.loads(path.read_text(encoding="utf-8")) == before


def test_estado_ilegivel_ou_de_outro_formato_fica_como_esta(tmp_path: Path) -> None:
    path = _stored(tmp_path)
    for raw in ("{", "[]", '{"windowsState": 1}', '{"windowsState": {"lastActiveWindow": []}}'):
        path.write_text(raw, encoding="utf-8")
        ensure_editor_dir(tmp_path, lobby=True)
        assert path.read_text(encoding="utf-8") == raw


def test_janela_do_espaco_guarda_o_tamanho_dela(tmp_path: Path) -> None:
    path = _stored(tmp_path)
    raw = json.dumps({"windowsState": {"lastActiveWindow": _state(1)}})
    path.write_text(raw, encoding="utf-8")
    ensure_editor_dir(tmp_path, space_name="Acme")
    assert path.read_text(encoding="utf-8") == raw
    assert "newWindowDimensions" not in (tmp_path / "User" / "settings.json").read_text(encoding="utf-8")


def test_pagina_e_desenho_usam_cartoes_na_largura_toda() -> None:
    page = (ROOT / "editor-extension" / "inicio.html").read_text(encoding="utf-8")
    design = (ROOT / "docs" / "design" / "inicio.html").read_text(encoding="utf-8")
    columns = "grid-template-columns: repeat(auto-fill, minmax(min(340px, 100%), 1fr));"
    assert columns in page and columns in design
    assert "max-width: 880px" not in page
    assert page.count('<div class="grade">') == 2
    for name in ("novo", "pastas", "renomear"):
        assert f"""'<div class="form-largo">' + {name}() + "</div>\"""" in page
    assert "Nenhuma conta ainda." in page


def test_so_o_conteudo_rola_em_todas_as_paginas() -> None:
    page = (ROOT / "editor-extension" / "inicio.html").read_text(encoding="utf-8")
    window = page.split("      .inicio {", 1)[1].split("}", 1)[0]
    body = page.split("      .inicio-body {", 1)[1].split("}", 1)[0]
    assert "\n        height: calc(100vh / var(--z));" in window
    assert "overflow: auto;" in body and "scrollbar-gutter: stable;" in body
    assert "padding-block" not in page
    assert "min-height: calc(100vh" not in page


def test_celular_tem_titulo_e_cartoes_como_as_outras_paginas() -> None:
    page = (ROOT / "editor-extension" / "inicio.html").read_text(encoding="utf-8")
    design = (ROOT / "docs" / "design" / "inicio.html").read_text(encoding="utf-8")
    assert 'html += celular();' in page
    for text in ("Como o app alcança este computador, em casa e na rua.", '<div class="grade larga">', "Fora do ar", "Desligado"):
        assert text in " ".join(page.split()) and text in " ".join(design.split())
    for button, field in (("copiar-casa", "endereco-casa"), ("copiar-segredo", "segredo"), ("copiar-endereco", "endereco-tunel")):
        assert f'on("{button}", () => copiar("{field}"));' in page


def test_espacos_nao_gasta_altura_a_toa() -> None:
    page = (ROOT / "editor-extension" / "inicio.html").read_text(encoding="utf-8")
    # Caminho numa linha só, com o inteiro no `title`; dados antigos sem conversa ocupam uma linha.
    assert 'class="mono caminho" title="' in page
    assert '<section class="vazio" id="dados-antigos">' in page
    assert ".inicio-body > .head-row {\n        position: sticky;" in page


def test_o_fork_nao_trava_o_tamanho_do_inicio() -> None:
    source = CODE / "src/vs/platform/windows/electron-main/windowImpl.ts"
    if not source.is_file():
        pytest.skip("sem o editor montado")
    window = source.read_text(encoding="utf-8")
    assert "isLobbyUserData" not in window
    assert "options.resizable = false" not in window
