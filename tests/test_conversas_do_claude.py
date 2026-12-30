"""Cenários de `conversas-do-claude`: o botão Conversas do espaço com a extensão do Claude. Sem rede, sem editor real."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from workspace_agent.claude.extension_runs import ExtensionReadOnly
from workspace_agent.claude.extension_sessions import encode_project_dir
from workspace_agent.core.domain import Folder, Scope

ROOT = Path(__file__).resolve().parents[1]
EXTENSION = ROOT / "editor-extension"

PROBE = r"""
const Module = require("module");
const seen = { commands: [], warnings: [], errors: [], lists: [] };
const plan = JSON.parse(process.argv[2]);
const vscode = {
  QuickPickItemKind: { Separator: -1 },
  ThemeIcon: class { constructor(id) { this.id = id; } },
  window: {
    createQuickPick() {
      const list = { items: [], activeItems: [], selectedItems: [], on: {}, show() {}, dispose() { this.gone = true; }, hide() { this.on.hide(); } };
      for (const [name, key] of [["onDidTriggerButton", "button"], ["onDidAccept", "accept"], ["onDidHide", "hide"]]) list[name] = (fn) => (list.on[key] = fn);
      seen.lists.push(list);
      return list;
    },
    showWarningMessage: (text) => { seen.warnings.push(text); return Promise.resolve(plan.answer); },
    showErrorMessage: (text) => { seen.errors.push(text); },
  },
  commands: { executeCommand: (...args) => { seen.commands.push(args); return plan.broken ? Promise.reject(new Error("x")) : Promise.resolve(); } },
};
const load = Module._load;
Module._load = function (request) { return request === "vscode" ? vscode : load.apply(this, arguments); };
(async () => {
  const { showConversations } = require(process.argv[1]);
  let reads = 0;
  await showConversations({ space: "Acme", read: async () => plan.answers[Math.min(reads++, plan.answers.length - 1)], column: () => 2, linked: () => plan.linked !== false });
  const list = seen.lists[0];
  if (plan.mark) list.activeItems = [list.items.find((item) => item.id === plan.mark)];
  if (plan.refresh) await list.on.button();
  if (plan.pick) { list.selectedItems = [list.items.find((item) => item.id === plan.pick) || list.items[0]]; await list.on.accept(); }
  const strip = ({ on, ...rest }) => rest;
  process.stdout.write(JSON.stringify({ ...seen, lists: seen.lists.map(strip), reads }));
})();
"""


def _show(tmp_path: Path, **plan: object) -> dict:
    node = shutil.which("node")
    if node is None:
        pytest.skip("sem node no PATH")
    env = {**os.environ, "TZ": "America/Sao_Paulo"}
    done = subprocess.run(
        [node, "-e", PROBE, str(EXTENSION / "conversas.js"), json.dumps(plan)],
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
        env=env,
        cwd=tmp_path,
    )
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def _row(name: str, when: str = "2020-03-05T12:00:00+00:00", **extra: object) -> dict[str, object]:
    return {"id": name, "title": f"Conversa {name}", "updatedAt": when, "open": False, "phone": False, "began": False, **extra}


def _list(*rows: dict[str, object]) -> dict[str, object]:
    return {"conversations": list(rows)}


def test_lista_diz_o_dia_a_hora_e_o_estado(tmp_path: Path) -> None:
    rows = _list(_row("a", open=True), _row("b", phone=True), _row("c", "2020-03-04T15:30:00+00:00"), _row("d", "2020-03-04T14:00:00+00:00", title="$(trash) x"))
    shown = _show(tmp_path, answers=[rows])["lists"][0]
    assert shown["title"] == "Conversas de Acme" and shown["buttons"][0]["tooltip"] == "Atualizar"
    assert [item["label"] for item in shown["items"] if item.get("kind") == -1] == ["05/03/2020", "04/03/2020"]
    lines = [(item["label"], item["description"]) for item in shown["items"] if "kind" not in item]
    assert lines[0] == ("$(circle-filled) Conversa a", "09:00 · Aberta")
    assert lines[1][1] == "09:00 · Em uso no celular" and lines[2][1] == "12:30 · Fechada"
    # O título é da pessoa: não vira ícone.
    assert "$(trash)" not in lines[3][0]


def test_atualizar_rele_sem_fechar_e_mantem_a_linha_marcada(tmp_path: Path) -> None:
    out = _show(tmp_path, answers=[_list(_row("a")), _list(_row("nova"), _row("a"))], mark="a", refresh=True)
    shown = out["lists"][0]
    assert out["reads"] == 2 and len(out["lists"]) == 1 and "gone" not in shown
    assert [item["id"] for item in shown["items"] if "id" in item] == ["nova", "a"]
    assert shown["activeItems"][0]["id"] == "a" and shown["busy"] is False


def test_escolher_abre_pelo_comando_da_extensao(tmp_path: Path) -> None:
    out = _show(tmp_path, answers=[_list(_row("a"))], pick="a")
    assert [call[:4] for call in out["commands"]] == [["claude-vscode.editor.open", "a", None, 2]]
    assert out["warnings"] == [] and out["lists"][0]["gone"] is True
    assert _show(tmp_path, answers=[_list(_row("a"))], pick="a", broken=True)["errors"]


def test_em_uso_no_celular_pergunta_antes(tmp_path: Path) -> None:
    rows = _list(_row("a", phone=True))
    asked = _show(tmp_path, answers=[rows], pick="a")
    assert len(asked["warnings"]) == 1 and asked["commands"] == []
    assert len(_show(tmp_path, answers=[rows], pick="a", answer="Abrir assim mesmo")["commands"]) == 1


def test_sem_a_ponte_a_conversa_do_celular_diz_o_que_fazer(tmp_path: Path) -> None:
    rows = _list(_row("a", began=True), _row("b"))
    out = _show(tmp_path, answers=[rows], pick="a", linked=False)
    assert out["commands"] == [] and "Claude pelo celular" in out["warnings"][0]
    assert len(_show(tmp_path, answers=[rows], pick="b", linked=False)["commands"]) == 1


@pytest.mark.parametrize(("answer", "text"), [(None, "Não foi possível"), ({}, "Não foi possível"), ({"conversations": []}, "Nenhuma conversa")])
def test_vazia_ou_sem_resposta_diz_o_motivo(tmp_path: Path, answer: object, text: str) -> None:
    out = _show(tmp_path, answers=[answer], pick="nenhuma")
    assert out["lists"][0]["items"][0]["label"].startswith(text) and out["commands"] == []


def test_botao_so_na_aba_do_claude() -> None:
    contributes = json.loads((EXTENSION / "package.json").read_text(encoding="utf-8"))["contributes"]
    button = contributes["menus"]["editor/title"][0]
    source = (EXTENSION / "extension.js").read_text(encoding="utf-8")
    panel = re.search(r'viewType: "(\w+)"', source)
    assert panel is not None and f"activeWebviewPanelId == '{panel[1]}'" in button["when"]
    assert "workspaceAgent.extensionSpace" in button["when"] and button["group"].startswith("navigation")
    command = next(item for item in contributes["commands"] if item["command"] == button["command"])
    assert command["title"] == "Conversas" and command["icon"] == "$(history)"


def test_computador_diz_ordem_e_origem(tmp_path: Path) -> None:
    work, config = tmp_path / "loja", tmp_path / "conta"
    folder = config / "projects" / encode_project_dir(str(work))
    folder.mkdir(parents=True)
    for name, origin, when in (("antiga", "claude-vscode", 1000), ("nova", "sdk-cli", 2000)):
        # A citação dentro da mensagem não decide a origem.
        record = {"type": "user", "message": {"role": "user", "content": '"entrypoint":"outra"'}, "entrypoint": origin}
        path = folder / f"{name}.jsonl"
        path.write_text(json.dumps(record) + "\n" + json.dumps({"type": "last-prompt", "lastPrompt": name}) + "\n", encoding="utf-8")
        os.utime(path, (when, when))
    runs = ExtensionReadOnly(Scope("s", "Loja", "c", (Folder("loja", str(work)),)), config)
    rows = runs.window_conversations()
    assert [(row["id"], row["began"], row["open"], row["phone"]) for row in rows] == [("nova", True, False, False), ("antiga", False, False, False)]
