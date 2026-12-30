"""Reiniciar a janela mantém o tema e a faixa como a pessoa deixou."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from workspace_agent.core.copy_store import ensure_editor_dir, read_editor_settings
from workspace_agent.desktop.window import default_code_oss
from workspace_agent.space.editor_settings import EditorSettings

ROOT = Path(__file__).resolve().parents[1]
SHELL_OUT = default_code_oss() / "out/vs/workbench/contrib/workspaceAgent/browser/shell.contribution.js"

COMMENTED = """{
  // tema da pessoa
  "workbench.colorTheme": "Monokai", /* "x": 1, */
  "minha.url": "http://a//b, }",
  "minha.lista": ["a", "b",], // fim
}
"""

PROBE = """
const fs = require("fs"), Module = require("module");
const [file, action, saved, theme] = process.argv.slice(1);
const updates = {};
const values = JSON.parse(saved);
const vscode = {
  ConfigurationTarget: { Global: 1 },
  workspace: { getConfiguration: () => ({
    inspect: (key) => ({ globalValue: values[key] }),
    update: (key, value) => { updates[key] = value; },
  }) },
};
const load = Module._load;
Module._load = (name, ...rest) => (name === "vscode" ? vscode : load(name, ...rest));
const mod = new Module(file);
mod.filename = file;
mod.paths = [];
mod._compile(fs.readFileSync(file, "utf8") + "\\nmodule.exports.applyTheme = applyTheme;", file);
mod.exports.applyTheme({ action }, { themes: JSON.parse(theme) });
console.log(JSON.stringify(updates));
"""


def _settings(editor: Path, text: str) -> Path:
    path = editor / "User" / "settings.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def _apply(action: str, saved: dict[str, object], theme: dict[str, object]) -> dict[str, object]:
    node = shutil.which("node")
    if node is None:
        pytest.skip("sem node no PATH")
    done = subprocess.run(
        [node, "-e", PROBE, str(ROOT / "editor-extension" / "extension.js"), action, json.dumps(saved), json.dumps(theme)],
        capture_output=True,
        text=True,
        timeout=30,
        check=True,
    )
    return json.loads(done.stdout)


def test_settings_com_comentario_mantem_o_tema(tmp_path: Path) -> None:
    path = _settings(tmp_path, COMMENTED)
    ensure_editor_dir(tmp_path, space_name="Acme", space_color="#00508b")
    saved = json.loads(path.read_text(encoding="utf-8"))
    assert saved["workbench.colorTheme"] == "Monokai"
    assert saved["minha.url"] == "http://a//b, }"
    assert saved["minha.lista"] == ["a", "b"]
    assert saved["workbench.colorCustomizations"]["[Monokai]"] == {"titleBar.activeBackground": "#00508b"}


def test_settings_ilegivel_nao_e_regravado(tmp_path: Path) -> None:
    broken = '{"workbench.colorTheme": "Monokai", '
    path = _settings(tmp_path / "editor", broken)
    ensure_editor_dir(tmp_path / "editor", space_name="Acme")
    EditorSettings(tmp_path).themes.merge(**{"workbench.colorTheme": "Dark+"})
    assert read_editor_settings(path) is None
    assert path.read_text(encoding="utf-8") == broken


def test_settings_vazio_recebe_o_padrao(tmp_path: Path) -> None:
    path = _settings(tmp_path, "")
    ensure_editor_dir(tmp_path)
    assert json.loads(path.read_text(encoding="utf-8"))["workbench.colorTheme"] == "Dark+"


def test_tema_fora_da_aba_aparece_pelo_nome(tmp_path: Path) -> None:
    _settings(tmp_path / "editor", COMMENTED)
    theme = EditorSettings(tmp_path).themes.current()
    assert (theme["current"], theme["label"], theme["colorTheme"]) == ("", "Monokai", "Monokai")


THEME = {"colorTheme": "Dark+", "fileIconId": "material-icon-theme", "productIcon": "Default"}


def test_abrir_configuracoes_nao_troca_o_que_ja_foi_escolhido() -> None:
    chosen = {
        "workbench.colorTheme": "Monokai",
        "workbench.iconTheme": None,
        "workbench.productIconTheme": "outro",
    }
    assert _apply("load", chosen, THEME) == {}
    assert _apply("load", {}, THEME) == {
        "workbench.colorTheme": "Dark+",
        "workbench.iconTheme": "material-icon-theme",
        "workbench.productIconTheme": "Default",
    }
    assert _apply("theme", chosen, THEME) == {"workbench.colorTheme": "Dark+"}


def test_faixa_tem_um_lugar_so_para_os_pins() -> None:
    if not SHELL_OUT.is_file():
        pytest.skip("sem o fork compilado")
    shell = SHELL_OUT.read_text(encoding="utf-8")
    assert "setWindowPinnedViewContainers" not in shell
    # O editor apaga a cópia do workspace a cada início; gravar nela perde a escolha.
    assert "StorageScope.WORKSPACE" not in shell


def test_fechar_com_arquivo_nao_salvo_pergunta(tmp_path: Path) -> None:
    """A janela abre no modo de extensão, sem cópia do que não foi salvo: a saída rápida perderia o texto sem aviso."""
    from workspace_agent.core.copy_store import ensure_editor_dir

    settings = tmp_path / "User" / "settings.json"
    settings.parent.mkdir()
    settings.write_text('{"files.hotExit": "onExit", "editor.fontSize": 15}', encoding="utf-8")
    ensure_editor_dir(tmp_path, space_name="pessoal")
    saved = json.loads(settings.read_text(encoding="utf-8"))
    assert saved["files.hotExit"] == "off" and saved["editor.fontSize"] == 15
