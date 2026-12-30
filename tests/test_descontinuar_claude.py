"""Change `descontinuar-claude-sdk` (ADR-008): o provedor `claude` saiu, e o que ele gravou continua legível.

Sem rede e sem SDK de verdade; as chaves são de mentira.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import fake_sdk
import pytest

from test_atalho import _Scripts
from test_chat import _hold, _runs
from test_espacos import _Launches, _board, _close, _fake_electron, _lobby, _open_space, _space
from test_extensao_conta import _snapshot
from test_extensao_instalacao import _extension_space, _open, _publish
from test_extensoes import FakeGallery
from test_guia import _ask, _guide, _Spawns
from workspace_agent.__main__ import main, start
from workspace_agent.core import spaces
from workspace_agent.core.copy_store import (
    account_record,
    existing_cursor_id,
    provider_of,
    put_account,
    read_accounts,
    write_accounts,
    write_conversations,
)
from workspace_agent.agent.models import MODEL_LIST, ModelOption, write_model_list
from workspace_agent.claude.extension_account import create_account_dir
from workspace_agent.core.domain import PROVIDERS, RETIRED_NOTE, Folder, RunLine, Space, provider_from
from workspace_agent.machine.lobby import RETIRED_ADMIN_KEY, start_lobby, stop_lobby
from workspace_agent.space.editor_settings import EditorSettings

# Texto que a versão anterior gravava na linha `checkpoint_restored` (Restore checkpoint, só no Claude).
OLD_NOTE = "Arquivos restaurados ao ponto desta mensagem."
CURSOR_KEY = "crsr_ana_chave_123456"
LEGACY_KEY = "sk-ant-api03-legada-de-mentira-123456"
ADMIN_KEY = "sk-ant-admin01-de-mentira-654321"
ROOT = Path(__file__).resolve().parents[1]


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _legacy_space(machine: Path, disk: Path) -> Path:
    """O espaço `claude` «Velho» como a versão anterior o deixou no disco; `create_space` já não o cria."""
    project = disk / "velho"
    _write(project / ".claude" / "commands" / "revisar.md", "Revise.\n")
    space = Space("velho", "Velho", "antiga", (Folder("velho", str(project)),), "#888888", "claude")
    spaces.write_space(machine, space)
    root = spaces.space_dir(machine, "velho")
    runs, _port = _runs()
    _hold(runs, "claude-1", "velho", "antiga", "conversa antiga")
    write_conversations(root, runs, "antiga", ())
    server = {"account": "antiga", "name": "busca", "scope": "computer", "command": "npx", "state": "connected", "enabled": True, "tools": 1}
    _write(root / "mcp.json", json.dumps({"servers": [server], "plugins": []}))
    _write(root / "skills.json", json.dumps({"disabled": [], "cursorRules": True}))
    write_model_list(root / MODEL_LIST, [ModelOption("claude-antigo", "Claude antigo", (), {})])
    _write(root / "claude" / "projects" / "sessao.jsonl", "{}\n")
    return root


def _legacy_machine(tmp_path: Path) -> tuple[Path, Path]:
    """Máquina com a conta do Cursor, o espaço Cursor «Loja», a conta `claude` legada com chave Admin e o espaço dela."""
    machine = tmp_path / "maquina"
    machine.mkdir()
    path = machine / "accounts.json"
    put_account(path, "ana", "Ana", None, CURSOR_KEY, active=True)
    put_account(path, "antiga", "Antiga", None, LEGACY_KEY, active=False, provider="claude")
    document = read_accounts(path)
    accounts = document["accounts"]
    next(item for item in accounts if item["id"] == "antiga")["adminKey"] = ADMIN_KEY  # type: ignore[union-attr,index]
    write_accounts(path, accounts, "ana")  # type: ignore[arg-type]
    _space(machine, "Loja", "ana", "loja")
    return machine, _legacy_space(machine, tmp_path / "disco")


# -- o que a versão anterior gravou continua legível ------------------------------------------------


def test_conversa_com_uuid_e_nota_de_checkpoint_abre_sem_erro_e_sem_a_nota(tmp_path: Path) -> None:
    """[chat-do-editor] Linha antiga: `extra.uuid` e `checkpoint_restored` carregam e não aparecem em tela nenhuma."""
    before, _port = _runs()
    item = _hold(before, "agent-1", "repo", "pessoal", "oi")
    item.lines[0].extra["uuid"] = "uuid-antigo"
    item.lines.append(RunLine("assistant", text="pronto"))
    item.lines.append(RunLine("status", text=OLD_NOTE, state="checkpoint_restored"))
    write_conversations(tmp_path, before, "pessoal", ())

    runs, _port = _runs()
    runs.restore(tmp_path / "conversations.json")
    document = runs.editor_act({"action": "select", "id": "agent-1"})

    assert document["error"] == ""
    assert '<p class="user">oi</p>' in document["threadHtml"]
    for hidden in (OLD_NOTE, "data-checkpoint", "uuid-antigo", "Restore checkpoint"):
        assert hidden not in document["threadHtml"]
    followed = runs.follow("agent-1", "run-1")
    assert followed.status == 200
    for hidden in (OLD_NOTE, "checkpoint_restored", "uuid-antigo"):
        assert hidden not in followed.body


def test_conta_e_espaco_legados_nunca_sao_lidos_como_cursor(tmp_path: Path) -> None:
    """[espacos] Conta legada não vira Cursor: registro e espaço seguem `claude`, e chave nenhuma sai."""
    assert provider_from("claude") == "claude" and "claude" not in PROVIDERS
    accounts = tmp_path / "accounts.json"
    record = {"id": "antiga", "name": "Ana", "email": None, "key": "sk-ant-legada", "provider": "claude"}
    write_accounts(accounts, [record], "antiga")
    assert provider_of(account_record(accounts, "antiga")) == "claude"
    assert existing_cursor_id(accounts) is None
    assert "key" not in json.loads(accounts.read_text(encoding="utf-8"))

    space = Space("velho", "velho", "antiga", (Folder("repo", str(tmp_path)),), "", "claude")
    spaces.write_space(tmp_path, space, workspace=False)
    assert spaces.read_space(tmp_path, "velho").provider == "claude"

    settings = EditorSettings(tmp_path / "editor", machine_root=tmp_path, account="antiga")
    asked: list[str] = []
    settings.confirm = asked.append
    assert settings.key_of("antiga") == ""
    assert settings.accounts.replace_key("antiga", "sk-ant-nova", False) == "unavailable"
    assert asked == [] and account_record(accounts, "antiga")["key"] == "sk-ant-legada"


# -- o espaço legado não abre: Início, atalho, runtime e guia ----------------------------------------


def test_inicio_mostra_o_espaco_descontinuado_e_nao_o_abre(tmp_path: Path) -> None:
    machine, root = _legacy_machine(tmp_path)
    before = _snapshot(root)
    spawned: list[str] = []
    launched: list[str] = []
    lobby = _lobby(machine, spawn=lambda space_id: spawned.append(space_id) or True, launcher=lambda space: launched.append(space.id))

    document = lobby.document()
    row = next(item for item in document["spaces"] if item["id"] == "velho")
    assert row["discontinued"] is True and row["note"] == RETIRED_NOTE
    assert row["providerLabel"] == "Claude (descontinuado)" and row["open"] is False and row["choices"] == []
    account = next(item for item in document["accounts"] if item["id"] == "antiga")
    assert account["discontinued"] is True and account["note"] == f"{RETIRED_NOTE} {RETIRED_ADMIN_KEY}"
    shown = json.dumps(document, ensure_ascii=False)
    assert LEGACY_KEY not in shown and ADMIN_KEY not in shown

    for action in ("openSpace", "updateFolders", "renameSpace", "recreateShortcut", "chooseAccount"):
        answer = lobby.apply({"action": action, "id": "velho", "name": "Outro", "account": "ana", "folders": []})
        assert answer["refused"] == "discontinued", action
    assert lobby.apply({"action": "renameAccount", "account": "antiga", "name": "Outra"})["refused"] == "discontinued"
    assert spawned == [] and launched == []
    assert _snapshot(root) == before
    assert not (root / spaces.LOCK_FILE).exists()


def test_apagar_o_espaco_descontinuado(tmp_path: Path) -> None:
    machine, root = _legacy_machine(tmp_path)
    removed: list[str] = []
    lobby = _lobby(machine, remove_launcher=removed.append)

    document = lobby.apply({"action": "deleteSpace", "id": "velho", "confirm": True})

    assert document["deleted"] == "velho" and removed == ["velho"]
    assert not root.exists()
    assert account_record(machine / "accounts.json", "antiga")["key"] == LEGACY_KEY  # type: ignore[index]


def test_runtime_recusa_o_espaco_descontinuado_sem_gravar(tmp_path: Path) -> None:
    machine, root = _legacy_machine(tmp_path)
    before = _snapshot(root)

    with pytest.raises(spaces.SpaceRetired):
        start(space="velho", data_root=machine, launch_window=False)

    assert _snapshot(root) == before


def test_linha_de_comando_mostra_a_frase(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "xdg"))
    root = _legacy_space(tmp_path / "xdg" / "workspace-agent", tmp_path / "disco")
    before = _snapshot(root)

    with pytest.raises(SystemExit) as stopped:
        main(["--espaco", "velho"])

    assert stopped.value.code == 2
    assert RETIRED_NOTE in capsys.readouterr().err
    assert _snapshot(root) == before


def test_atalho_antigo_abre_o_inicio_com_a_frase(tmp_path: Path) -> None:
    scripts = _Scripts(tmp_path)
    root = _legacy_space(scripts.data, tmp_path / "disco")
    before = _snapshot(root)

    done = scripts.run("--espaco", "velho")

    assert done.returncode == 0, done.stderr
    assert scripts.started()[1].split("-m workspace_agent ")[1] == f"--inicio --aviso {RETIRED_NOTE}"
    assert _snapshot(root) == before


def test_guia_nao_lista_o_espaco_descontinuado_e_responde_409(tmp_path: Path) -> None:
    machine, root = _legacy_machine(tmp_path)
    write_model_list(spaces.space_dir(machine, "loja") / MODEL_LIST, [ModelOption("composer", "Composer", (), {})])
    before = _snapshot(root)
    spawns = _Spawns(machine)
    guide = _guide(machine, spawns)
    try:
        status, body = _ask(guide, "GET", "/pastas")
        assert status == 200 and [item["name"] for item in json.loads(body)["folders"]] == ["Loja"]
        status, body = _ask(guide, "GET", "/conversas")
        assert status == 200 and "claude-1" not in body
        status, body = _ask(guide, "GET", "/modelos")
        assert status == 200 and "composer" in body and "claude-antigo" not in body
        for method, path, payload in (
            ("GET", "/comandos?pasta=Velho", None),
            ("POST", "/runs", {"folder": "Velho", "prompt": "oi"}),
            ("GET", "/runs/claude-1/run-1", None),
            ("POST", "/runs/claude-1", {"prompt": "oi"}),
            ("POST", "/runs/claude-1/run-1/cancel", {}),
        ):
            assert _ask(guide, method, path, payload) == (409, RETIRED_NOTE), (method, path)
        assert spawns.calls == []
    finally:
        guide.stop()
        spawns.close()
    assert _snapshot(root) == before


def test_trazer_de_um_espaco_descontinuado_nao_toca_na_origem(tmp_path: Path) -> None:
    machine, root = _legacy_machine(tmp_path)
    before = _snapshot(root)
    loja = spaces.read_space(machine, "loja")
    assert loja is not None
    board = _board(machine, loja)
    board.space = {"id": loja.id, "name": loja.name, "color": "", "provider": "cursor"}
    board.background = lambda work: None

    assert "velho" in [item["id"] for item in board.plugins.other_spaces()]
    answer = board.apply({"action": "bring", "id": "velho"}, folders=None, phone=None, tunnel=None, pick=lambda: None)  # type: ignore[arg-type]

    assert answer is None
    assert [item["name"] for item in board.servers.listed()] == ["busca"]
    assert _snapshot(root) == before


# -- criar conta ou espaço `claude` é recusado; a chave legada não vai a pedido nenhum ---------------


def test_criar_conta_ou_espaco_claude_recusado(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    machine, _root = _legacy_machine(tmp_path)

    def refused(*_args: object, **_kwargs: object) -> object:
        raise AssertionError("a chave da Anthropic não vai a pedido nenhum")

    monkeypatch.setattr("urllib.request.urlopen", refused)
    lobby = _lobby(machine, confirm=refused)

    account = lobby.apply({"action": "addAccount", "provider": "claude", "name": "Nova", "key": LEGACY_KEY})
    assert account["refused"] == "provider"
    folder = tmp_path / "disco" / "novo"
    folder.mkdir()
    space = lobby.apply(
        {"action": "createSpace", "name": "Novo", "account": "antiga", "folders": [{"name": "novo", "path": str(folder)}]}
    )
    assert space["refused"] == "discontinued"
    assert spaces.read_space(machine, "novo") is None
    created, error = spaces.create_space(machine, "Novo", "antiga", (Folder("novo", str(folder)),), provider="claude")
    assert created is None and error == "discontinued"
    assert [item["id"] for item in read_accounts(machine / "accounts.json")["accounts"]] == ["ana", "antiga"]  # type: ignore[union-attr]


def test_telas_sem_o_provedor_claude() -> None:
    pages = ROOT / "editor-extension"
    chat = (pages / "chat.html").read_text(encoding="utf-8")
    assert 'provedor === "claude"' not in chat and "sem-editar" not in chat
    settings = (pages / "configuracoes.html").read_text(encoding="utf-8")
    for gone in ("fichaClaude", "uso-claude", "admin-gravar", "toggleCursorRules"):
        assert gone not in settings, gone
    home = (pages / "inicio.html").read_text(encoding="utf-8")
    assert '["claude", "Claude"]' not in home and "item.discontinued" in home
    assert "modelsLabel" not in (pages / "extension.js").read_text(encoding="utf-8")


# -- nada depende do pacote `claude-agent-sdk`; a extensão segue igual --------------------------------


def test_tudo_sobe_sem_o_pacote_claude_agent_sdk(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Runtime do Cursor, runtime da extensão, guia e Início, com `import claude_agent_sdk` impossível."""
    monkeypatch.setitem(sys.modules, "claude_agent_sdk", None)
    fake_sdk.install(monkeypatch)
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    _fake_electron(tmp_path, monkeypatch)
    machine, extension = _extension_space(tmp_path)
    account_folder = create_account_dir(machine, "empresa")
    put_account(machine / "accounts.json", "ana", "Ana", None, CURSOR_KEY, active=False)
    cursor = _space(machine, "Loja", "ana", "loja")
    commands = Path(extension.folders[0].path) / ".claude" / "commands" / "revisar.md"
    _write(commands, "Revise.\n")
    claude_folder = _snapshot(commands.parents[1])
    launches = _Launches()
    gallery = FakeGallery()
    _publish(gallery, "2.1.353")

    apps = [_open_space(machine, cursor, None)]
    try:
        apps.append(_open(machine, extension, gallery, launches))
        assert launches.options[0]["env"]["CLAUDE_CONFIG_DIR"] == str(account_folder)  # type: ignore[index]
        guide = _guide(machine)
        try:
            status, body = _ask(guide, "GET", "/pastas")
            assert status == 200 and len(json.loads(body)["folders"]) == 2
        finally:
            guide.stop()
    finally:
        for app in apps:
            _close(app)
    lobby = start_lobby(root=machine, launch_window=False)
    try:
        assert len(lobby.lobby.document()["spaces"]) == 2
    finally:
        stop_lobby(lobby)
    assert _snapshot(commands.parents[1]) == claude_folder
