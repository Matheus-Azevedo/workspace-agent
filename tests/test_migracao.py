"""Migração (4.1) e adoção (4.3) dos dados da versão anterior, com falha injetada em cada passo.

Tudo em `tmp_path`: a raiz de dados é sempre injetada e nada aqui resolve o diretório real. Sem rede;
o guia em teste escuta só em `127.0.0.1`, porta 0.
"""

from __future__ import annotations

import json
import os
import threading
from pathlib import Path

import pytest

from test_espacos import _create, _lobby, _machine
from workspace_agent import migration
from workspace_agent.domain import Folder, RunLine, Space
from workspace_agent.spaces import create_space, read_space, space_dir
from workspace_agent.worktrees import digest_of

DATE = "2026-12-18"
ANA_TOKEN = "ghp_token-da-ana"
SERVER_SECRET = "segredo-do-servidor"


class Crash(Exception):
    """A queda injetada: o processo morre exatamente neste ponto."""


def _crash_at(point: str):
    def checkpoint(name: str) -> None:
        if name == point:
            raise Crash(name)

    return checkpoint


def _dump(path: Path, payload: object, mode: int = 0o644) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload), encoding="utf-8")
    path.chmod(mode)


def _conv(agent: str, folder: str, account: str, **extra: object) -> dict[str, object]:
    return {"agentId": agent, "runId": agent, "folder": folder, "account": account, "title": agent, "status": "finished", "thread": [], **extra}


def _legacy(machine: Path) -> dict[str, Path]:
    """Raiz com o formato antigo: 3 pastas, 12 conversas em 3 pares e uma sem conta, MCP, plugin, token, editor e worktree."""
    dirs = {name: machine.parent / "diretorios" / name for name in ("neoron-direct", "loja-api", "solo")}
    for path in dirs.values():
        path.mkdir(parents=True)
    _dump(machine / "folders.json", {"folders": [{"name": n, "path": str(p)} for n, p in dirs.items()], "chosen": "solo"})
    conversations = (
        [_conv(f"n{i}", "neoron-direct", "ana", cwd=str(dirs["neoron-direct"])) for i in range(5)]
        + [_conv(f"l{i}", "loja-api", "ana") for i in range(2)]
        + [_conv("orfa", "loja-api", "")]
        + [_conv(f"s{i}", "solo", "bia") for i in range(3)]
        + [_conv("draft-x", "solo", "bia"), {"agentId": "cur", "folder": "solo", "account": "bia", "source": "cursor"}]
    )
    _dump(machine / "conversations.json", {"conversations": conversations})
    plugin_dir = machine / "plugins" / "foo"
    (plugin_dir / ".cursor-plugin").mkdir(parents=True)
    (plugin_dir / ".cursor-plugin" / "plugin.json").write_text("{}", encoding="utf-8")
    mcp = {
        "servers": [
            {"account": "ana", "name": "jira", "enabled": True, "env": {"TOKEN": SERVER_SECRET}},
            {"account": "ana", "name": "docs", "enabled": True},
            {"account": "", "name": "solto", "enabled": True},
            {"account": "ana", "name": "do-plugin", "plugin": "foo", "scope": "plugin", "args": [str(plugin_dir / "run.js")]},
            {"account": "bia", "name": "da-bia", "enabled": True},
        ],
        "plugins": [{"account": "ana", "name": "foo", "origin": "repository", "enabled": True, "path": str(plugin_dir)}],
    }
    _dump(machine / "mcp.json", mcp, 0o600)
    _dump(machine / "repositorios.json", {"tokens": [{"account": "ana", "host": "github.com", "token": ANA_TOKEN}, {"account": "bia", "host": "github.com", "token": "b"}, {"host": "gitlab.com", "token": "sem-conta"}]}, 0o600)
    _dump(machine / "oauth-clients.json", {"clients": {"github.com": "client-1"}}, 0o600)
    _dump(machine / "model.json", {"id": "composer"})
    _dump(machine / "skills.json", {"disabled": ["x"]})
    editor = machine / "editor"
    _dump(editor / "User" / "settings.json", {"workbench.colorTheme": "Dark+"})
    _dump(editor / "User" / "globalStorage" / "estado.json", {"a": 1})
    (editor / "extensions" / "ext-1").mkdir(parents=True)
    (editor / "extensions" / "ext-1" / "package.json").write_text("{}", encoding="utf-8")
    (editor / "code.lock").write_text("", encoding="utf-8")
    work = machine / "worktrees" / digest_of(dirs["loja-api"]) / "wa-1"
    work.mkdir(parents=True)
    (work / "mudanca.txt").write_text("sem commit", encoding="utf-8")
    (machine / "window-profile-1").mkdir()
    (machine / "window-profile-1" / "x").write_text("1", encoding="utf-8")
    (machine / "phone-secret.json").write_text('{"secret": "s"}', encoding="utf-8")
    (machine / "browser" / "ana").mkdir(parents=True, exist_ok=True)
    return dirs


def _snapshot(base: Path) -> dict[str, bytes]:
    """Todos os arquivos sob `base`, por caminho relativo: serve para provar que nada sumiu."""
    found: dict[str, bytes] = {}
    for current, _dirs, files in os.walk(base):
        for name in files:
            path = Path(current) / name
            found[str(path.relative_to(base))] = path.read_bytes()
    return found


def _union(machine: Path, mdir_name: str) -> dict[str, bytes]:
    """O dado antigo visto de qualquer lado: na raiz ou dentro de `migracao-<data>/`."""
    everything = _snapshot(machine)
    merged: dict[str, bytes] = {}
    for relative, raw in everything.items():
        if relative.startswith(mdir_name + "/"):
            merged[relative[len(mdir_name) + 1 :]] = raw
        else:
            merged.setdefault(relative, raw)
    return merged


def _conv_ids(path: Path) -> list[str]:
    return [item["agentId"] for item in json.loads(path.read_text(encoding="utf-8"))["conversations"]]


def _index(machine: Path) -> dict[str, object]:
    found = migration.previous_data(machine)
    assert found is not None
    return found


def _new_space(machine: Path, name: str, account: str, *folders: Folder) -> Space:
    space, error = create_space(machine, name, account, folders)
    assert error is None and space is not None
    return space


def _folder(dirs: dict[str, Path], name: str) -> Folder:
    return Folder(name, str(dirs[name]))


MOVE_POINTS = [
    "dir",
    "marker",
    "index",
    "move:folders.json",
    "move:conversations.json",
    "move:mcp.json",
    "move:model.json",
    "move:repositorios.json",
    "move:skills.json",
    "move:oauth-clients.json",
    "move:editor",
    "move:plugins",
    "move:worktrees",
    "move:window-profile-1",
    "ready",
]
ADOPT_POINTS = ["start", "pending", "conversations", "account-data", "model-skills", "editor", "worktrees", "index"]


# 4.1 — mover e indexar


def test_migracao_indice_puro_sem_segredo() -> None:
    legacy = migration.Legacy(
        folders=(("a", "/x/a"),),
        conversations=(_conv("1", "a", "ana"), _conv("2", "a", "ana"), _conv("3", "a", ""), _conv("draft-1", "a", "ana")),
        servers=({"account": "ana", "name": "j", "env": {"T": SERVER_SECRET}}, {"name": "s"}),
        plugins=({"account": "ana", "name": "p"},),
        tokens=({"account": "ana", "host": "h", "token": ANA_TOKEN},),
    )
    index = migration.build_index(legacy, DATE)
    assert index["pairs"] == [
        {"account": "", "folder": "a", "path": "/x/a", "conversations": 1},
        {"account": "ana", "folder": "a", "path": "/x/a", "conversations": 2},
    ]
    assert index["accounts"] == [{"account": "ana", "servers": 1, "plugins": 1, "tokens": 1}]
    assert index["unassigned"] == {"servers": 1, "plugins": 0, "tokens": 0}
    text = json.dumps(index)
    assert ANA_TOKEN not in text and SERVER_SECRET not in text


def test_migracao_move_sem_copiar_e_grava_o_indice(tmp_path: Path) -> None:
    machine = _machine(tmp_path)
    _legacy(machine)
    before = _snapshot(machine)
    assert migration.migrate(machine, date=DATE) == "moved"
    mdir = machine / f"migracao-{DATE}"
    for name in (*migration.MOVED_FILES, "editor", "plugins", "worktrees", "window-profile-1"):
        assert not (machine / name).exists(), name
        assert (mdir / name).exists(), name
    for name in ("accounts.json", "phone-secret.json", "browser"):
        assert (machine / name).exists()
    assert {k: v for k, v in _union(machine, mdir.name).items() if k in before} == before  # nenhum byte perdido
    assert not (machine / "espacos").exists()  # nenhum espaço nasce sozinho
    index = _index(machine)
    assert [(p["account"], p["folder"], p["conversations"]) for p in index["pairs"]] == [
        ("", "loja-api", 1),
        ("ana", "loja-api", 2),
        ("ana", "neoron-direct", 5),
        ("bia", "solo", 3),
    ]
    assert {a["account"]: (a["servers"], a["plugins"], a["tokens"]) for a in index["accounts"]} == {"ana": (3, 1, 1), "bia": (1, 0, 1)}
    assert index["unassigned"] == {"servers": 1, "plugins": 0, "tokens": 1}
    assert [w["folder"] for w in index["worktrees"]] == ["loja-api"]
    assert (mdir / "repositorios.json").stat().st_mode & 0o777 == 0o600
    assert (mdir / "mcp.json").stat().st_mode & 0o777 == 0o600


def test_migracao_idempotente_e_sem_dados(tmp_path: Path) -> None:
    empty = tmp_path / "vazia"
    assert migration.migrate(empty) == "none"
    machine = _machine(tmp_path)
    _legacy(machine)
    migration.migrate(machine, date=DATE)
    first = _snapshot(machine)
    assert migration.migrate(machine, date="2027-01-01") == "skipped"
    assert _snapshot(machine) == first
    assert not (machine / "migracao-2027-01-01").exists()


def test_migracao_segunda_subida(tmp_path: Path) -> None:
    machine = _machine(tmp_path)
    dirs = _legacy(machine)
    _new_space(machine, "Existente", "ana", _folder(dirs, "solo"))
    assert migration.migrate(machine, date=DATE) == "skipped"
    assert (machine / "folders.json").is_file()
    assert not list(machine.glob("migracao-*"))


@pytest.mark.parametrize("point", MOVE_POINTS)
def test_migracao_queda_em_cada_passo(tmp_path: Path, point: str) -> None:
    machine = _machine(tmp_path)
    _legacy(machine)
    before = _snapshot(machine)
    expected = migration.build_index(migration.read_legacy(machine), DATE)
    with pytest.raises(Crash):
        migration.migrate(machine, date=DATE, checkpoint=_crash_at(point))
    # No momento da queda todo dado está no disco, na raiz ou em migracao-<data>/.
    assert set(before) <= set(_union(machine, f"migracao-{DATE}")) | {"migracao.lock", "migracao.json"}
    assert migration.migrate(machine, date="2099-01-01") == ("skipped" if point == "ready" else "moved" if point == "dir" else "resumed")
    mdir = machine / f"migracao-{DATE}"
    assert not list(machine.glob("migracao-2099*"))
    assert not (machine / "folders.json").exists() and (mdir / "folders.json").is_file()
    assert {**_index(machine)} == {**expected, "dir": mdir.name}
    assert {k: v for k, v in _union(machine, mdir.name).items() if k in before} == before
    assert json.loads((machine / "migracao.json").read_text(encoding="utf-8"))["state"] == "ready"


def test_migracao_arquivo_duplicado_nao_sobrescreve(tmp_path: Path) -> None:
    machine = _machine(tmp_path)
    _legacy(machine)
    mdir = machine / f"migracao-{DATE}"
    with pytest.raises(Crash):
        migration.migrate(machine, date=DATE, checkpoint=_crash_at("move:conversations.json"))
    # O runtime implícito recriou o arquivo na raiz depois da queda.
    _dump(machine / "conversations.json", {"conversations": [_conv("novo", "solo", "bia")]})
    migration.migrate(machine, date=DATE)
    assert _conv_ids(machine / "conversations.json") == ["novo"]
    assert "n0" in _conv_ids(mdir / "conversations.json")
    assert _index(machine)["conflicts"] == ["conversations.json"]


def test_migracao_duas_subidas_juntas(tmp_path: Path) -> None:
    machine = _machine(tmp_path)
    _legacy(machine)
    before = _snapshot(machine)
    gate, calls, results = threading.Event(), [], []

    def slow(name: str) -> None:
        calls.append(name)
        if name == "marker":
            gate.wait(2)

    def first() -> None:
        results.append(migration.migrate(machine, date=DATE, checkpoint=slow))

    def second() -> None:
        results.append(migration.migrate(machine, date=DATE, checkpoint=slow))

    one = threading.Thread(target=first)
    one.start()
    while "marker" not in calls:
        pass
    two = threading.Thread(target=second)
    two.start()
    gate.set()
    one.join(10)
    two.join(10)
    assert sorted(results) == ["moved", "skipped"]
    assert calls.count("dir") == 1 and calls.count("ready") == 1
    assert {k: v for k, v in _union(machine, f"migracao-{DATE}").items() if k in before} == before


def test_migracao_guia_migra_na_subida(tmp_path: Path) -> None:
    from workspace_agent.guide import Guide

    machine = _machine(tmp_path)
    _legacy(machine)
    guide = Guide(machine, lan=lambda: None).start()
    try:
        assert (machine / "migracao.json").is_file()
        assert (machine / "folders.json").exists() is False
        assert list(machine.glob("migracao-*/indice.json"))
        assert not (machine / "espacos").exists()
    finally:
        guide.stop()


def test_migracao_guia_sobe_mesmo_se_a_migracao_falha(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from workspace_agent.guide import Guide

    machine = _machine(tmp_path)
    _legacy(machine)

    def broken(*_args: object, **_kwargs: object) -> str:
        raise OSError("disco cheio")

    monkeypatch.setattr("workspace_agent.migration.migrate", broken)
    guide = Guide(machine, lan=lambda: None).start()
    try:
        assert guide.control is not None
        assert (machine / "folders.json").is_file()
    finally:
        guide.stop()


# 4.3 — adoção ao criar um espaço


def _migrated(tmp_path: Path) -> tuple[Path, dict[str, Path]]:
    machine = _machine(tmp_path)
    dirs = _legacy(machine)
    migration.migrate(machine, date=DATE)
    return machine, dirs


def test_migracao_espaco_adota_o_par(tmp_path: Path) -> None:
    machine, dirs = _migrated(tmp_path)
    mdir = machine / f"migracao-{DATE}"
    space = _new_space(machine, "Neoron", "ana", _folder(dirs, "neoron-direct"))
    result = migration.adopt(machine, space)
    root = space_dir(machine, space.id)
    assert (result.conversations, result.servers, result.plugins, result.tokens, result.editor) == (5, 4, 1, 2, "full")
    stored = json.loads((root / "conversations.json").read_text(encoding="utf-8"))["conversations"]
    assert [c["agentId"] for c in stored] == [f"n{i}" for i in range(5)]
    assert all(c["folder"] == "Neoron" and c["dir"] == "neoron-direct" and c["account"] == "ana" for c in stored)
    assert stored[0]["cwd"] == str(dirs["neoron-direct"])
    mcp = json.loads((root / "mcp.json").read_text(encoding="utf-8"))
    assert {s["name"] for s in mcp["servers"]} == {"jira", "docs", "solto", "do-plugin"}
    assert all(s["account"] == "ana" for s in mcp["servers"])  # o servidor sem conta passa a ser da conta do espaço
    assert mcp["plugins"][0]["path"] == str(root / "plugins" / "foo")
    assert (root / "plugins" / "foo" / ".cursor-plugin" / "plugin.json").is_file()
    plugin_server = next(s for s in mcp["servers"] if s["name"] == "do-plugin")
    assert plugin_server["args"] == [str(root / "plugins" / "foo" / "run.js")]
    tokens = json.loads((root / "repositorios.json").read_text(encoding="utf-8"))["tokens"]
    assert {(t["account"], t["host"]) for t in tokens} == {("ana", "github.com"), ("ana", "gitlab.com")}
    assert (root / "repositorios.json").stat().st_mode & 0o777 == 0o600
    assert (root / "mcp.json").stat().st_mode & 0o777 == 0o600
    assert (root / "oauth-clients.json").stat().st_mode & 0o777 == 0o600
    assert json.loads((root / "model.json").read_text(encoding="utf-8")) == {"id": "composer"}
    assert (root / "skills.json").is_file()
    assert (root / "editor" / "User" / "settings.json").is_file()
    assert (root / "editor" / "User" / "globalStorage" / "estado.json").is_file()
    assert (root / "editor" / "extensions" / "ext-1" / "package.json").is_file()
    assert not (root / "editor" / "code.lock").exists()
    index = _index(machine)
    assert "neoron-direct" not in [p["folder"] for p in index["pairs"]]
    assert index["pending"] is None and index["editor"]["adoptedBy"] == space.id
    # Cópia, não mudança: os dados antigos continuam em migracao-<data>/ até a pessoa descartar.
    assert "n0" in _conv_ids(mdir / "conversations.json")
    assert (mdir / "editor" / "User" / "settings.json").is_file()


def test_migracao_segundo_espaco_mesma_conta(tmp_path: Path) -> None:
    machine, dirs = _migrated(tmp_path)
    first = _new_space(machine, "Neoron", "ana", _folder(dirs, "neoron-direct"))
    migration.adopt(machine, first)
    first_ids = _conv_ids(space_dir(machine, first.id) / "conversations.json")
    repaired: list[tuple[Path, Path]] = []
    second = _new_space(machine, "Loja", "ana", _folder(dirs, "loja-api"))
    result = migration.adopt(machine, second, git=lambda main, checkout: repaired.append((main, checkout)))
    root = space_dir(machine, second.id)
    assert result.conversations == 3  # as 2 da conta e a sem conta do diretório
    assert sorted(_conv_ids(root / "conversations.json")) == ["l0", "l1", "orfa"]
    assert _conv_ids(space_dir(machine, first.id) / "conversations.json") == first_ids
    assert result.editor == "settings"
    assert (root / "editor" / "User" / "settings.json").is_file()
    assert (root / "editor" / "extensions" / "ext-1" / "package.json").is_file()
    assert not (root / "editor" / "User" / "globalStorage").exists()
    digest = digest_of(dirs["loja-api"])
    assert (root / "worktrees" / digest / "wa-1" / "mudanca.txt").read_text(encoding="utf-8") == "sem commit"
    assert not (machine / f"migracao-{DATE}" / "worktrees" / digest).exists()
    assert repaired == [(dirs["loja-api"], root / "worktrees" / digest / "wa-1")]
    assert _index(machine)["worktrees"] == []
    third = _new_space(machine, "Loja 2", "ana", _folder(dirs, "loja-api"))
    assert migration.adopt(machine, third).conversations == 0  # cada conversa entra num espaço só


def test_adocao_conversa_sem_conta_vai_para_o_primeiro_com_o_diretorio(tmp_path: Path) -> None:
    machine, dirs = _migrated(tmp_path)
    space = _new_space(machine, "Outro", "bia", _folder(dirs, "loja-api"))
    migration.adopt(machine, space)
    assert _conv_ids(space_dir(machine, space.id) / "conversations.json") == ["orfa"]
    stored = json.loads((space_dir(machine, space.id) / "conversations.json").read_text(encoding="utf-8"))
    assert stored["conversations"][0]["account"] == "bia"
    assert ("ana", "loja-api") in {(p["account"], p["folder"]) for p in _index(machine)["pairs"]}


def test_adocao_sem_trazer_dados_da_conta(tmp_path: Path) -> None:
    machine, dirs = _migrated(tmp_path)
    space = _new_space(machine, "Neoron", "ana", _folder(dirs, "neoron-direct"))
    result = migration.adopt(machine, space, bring=False)
    root = space_dir(machine, space.id)
    assert (result.servers, result.plugins, result.tokens) == (0, 0, 0)
    assert not (root / "mcp.json").exists() and not (root / "repositorios.json").exists()
    assert len(_conv_ids(root / "conversations.json")) == 5
    assert migration.bring_counts(machine, "ana") == {"servers": 4, "plugins": 1, "tokens": 2}


def test_adocao_sem_migracao_nao_faz_nada(tmp_path: Path) -> None:
    machine = _machine(tmp_path)
    dirs = _legacy(machine)
    space = _new_space(machine, "Neoron", "ana", _folder(dirs, "neoron-direct"))
    assert migration.adopt(machine, space) == migration.Adoption()
    assert (machine / "folders.json").is_file()


@pytest.mark.parametrize("point", ADOPT_POINTS)
def test_adocao_queda_em_cada_passo(tmp_path: Path, point: str) -> None:
    machine, dirs = _migrated(tmp_path)
    mdir = machine / f"migracao-{DATE}"
    before = _snapshot(mdir)
    space = _new_space(machine, "Loja", "ana", _folder(dirs, "loja-api"))
    with pytest.raises(Crash):
        migration.adopt(machine, space, git=lambda *_a: None, checkpoint=_crash_at(point))
    # Antes da gravação final o par continua listado: a pessoa nunca fica sem acesso às conversas.
    pairs = {(p["account"], p["folder"]) for p in _index(machine)["pairs"]}
    if point != "index":
        assert ("ana", "loja-api") in pairs
    # O que está em migracao-<data>/ só perde o que foi movido de propósito (a worktree).
    after = _snapshot(mdir)
    assert {k for k in before if k not in after and "worktrees" not in k and k != "indice.json"} == set()
    if point in {"start"}:
        assert not (_index(machine)["pending"])
        migration.adopt(machine, space, git=lambda *_a: None)
    else:
        assert migration.migrate(machine) == ("resumed" if point != "index" else "skipped")
    root = space_dir(machine, space.id)
    assert sorted(_conv_ids(root / "conversations.json")) == ["l0", "l1", "orfa"]
    index = _index(machine)
    assert index["pending"] is None
    assert ("ana", "loja-api") not in {(p["account"], p["folder"]) for p in index["pairs"]}
    mcp = json.loads((root / "mcp.json").read_text(encoding="utf-8"))
    assert sorted(s["name"] for s in mcp["servers"]) == ["do-plugin", "docs", "jira", "solto"]
    assert len(mcp["plugins"]) == 1
    assert len(json.loads((root / "repositorios.json").read_text(encoding="utf-8"))["tokens"]) == 2
    assert (root / "model.json").is_file() and (root / "skills.json").is_file()
    assert (root / "editor" / "User" / "settings.json").is_file()
    assert index["editor"]["adoptedBy"] == space.id
    assert (root / "worktrees" / digest_of(dirs["loja-api"]) / "wa-1" / "mudanca.txt").is_file()
    assert (root / "plugins" / "foo").is_dir() and not (root / "plugins" / "foo.adotando").exists()


def test_adocao_espaco_apagado_antes_da_retomada(tmp_path: Path) -> None:
    import shutil

    machine, dirs = _migrated(tmp_path)
    space = _new_space(machine, "Loja", "ana", _folder(dirs, "loja-api"))
    with pytest.raises(Crash):
        migration.adopt(machine, space, checkpoint=_crash_at("pending"))
    shutil.rmtree(space_dir(machine, space.id))
    assert read_space(machine, space.id) is None
    migration.migrate(machine)
    index = _index(machine)
    assert index["pending"] is None
    assert ("ana", "loja-api") in {(p["account"], p["folder"]) for p in index["pairs"]}  # nada se perde
    again = _new_space(machine, "Loja", "ana", _folder(dirs, "loja-api"))
    assert migration.adopt(machine, again).conversations == 3


def test_adocao_duas_adocoes_juntas(tmp_path: Path) -> None:
    machine, dirs = _migrated(tmp_path)
    one = _new_space(machine, "Neoron", "ana", _folder(dirs, "neoron-direct"))
    two = _new_space(machine, "Loja", "ana", _folder(dirs, "loja-api"))
    results: list[migration.Adoption] = []
    threads = [threading.Thread(target=lambda s=s: results.append(migration.adopt(machine, s))) for s in (one, two)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(10)
    assert sorted(item.editor for item in results) == ["full", "settings"]  # o editor/ vai para um só, inteiro
    assert _index(machine)["pairs"] == [{"account": "bia", "folder": "solo", "path": str(dirs["solo"]), "conversations": 3}]


# descartar e listar


def test_migracao_descartar_dados_antigos(tmp_path: Path) -> None:
    machine, dirs = _migrated(tmp_path)
    migration.adopt(machine, _new_space(machine, "Neoron", "ana", _folder(dirs, "neoron-direct")))
    kinds = [row["kind"] for row in migration.leftovers(machine)]
    assert kinds.count("conversations") == 3 and "editor" in kinds and "worktrees" in kinds and "model" in kinds
    assert migration.discard(machine) is True
    assert not list(machine.glob("migracao-*")) and (machine / "accounts.json").is_file()
    assert (machine / "espacos").is_dir()
    assert migration.previous_data(machine) is None and migration.leftovers(machine) == []
    assert migration.discard(machine) is False


def test_migracao_descartar_recusa_com_adocao_pela_metade(tmp_path: Path) -> None:
    machine, dirs = _migrated(tmp_path)
    space = _new_space(machine, "Neoron", "ana", _folder(dirs, "neoron-direct"))
    with pytest.raises(Crash):
        migration.adopt(machine, space, checkpoint=_crash_at("conversations"))
    assert migration.discard(machine) is False
    assert (machine / f"migracao-{DATE}" / "conversations.json").is_file()


@pytest.mark.parametrize("point", ["renamed", "marker"])
def test_migracao_queda_ao_descartar(tmp_path: Path, point: str) -> None:
    machine, _dirs = _migrated(tmp_path)
    with pytest.raises(Crash):
        migration.discard(machine, checkpoint=_crash_at(point))
    migration.migrate(machine)
    assert not list(machine.glob("migracao-*"))
    assert migration.previous_data(machine) is None
    assert json.loads((machine / "migracao.json").read_text(encoding="utf-8"))["state"] == "discarded"
    assert migration.migrate(machine, date="2099-01-01") == "skipped"  # não migra de novo com accounts.json na raiz
    assert not list(machine.glob("migracao-*"))


# gancho do Criar espaço


def test_adocao_criar_espaco_no_inicio_adota(tmp_path: Path) -> None:
    machine, dirs = _migrated(tmp_path)
    lobby = _lobby(machine, launcher=lambda _space: None)
    document = _create(lobby, "Neoron", "ana", (_folder(dirs, "neoron-direct"),))
    created = document["created"]
    assert len(_conv_ids(space_dir(machine, str(created)) / "conversations.json")) == 5
    assert any("5 conversas" in str(item["text"]) for item in document["notices"])
    assert ("ana", "neoron-direct") not in {(p["account"], p["folder"]) for p in _index(machine)["pairs"]}


def test_adocao_criar_espaco_sem_trazer(tmp_path: Path) -> None:
    machine, dirs = _migrated(tmp_path)
    lobby = _lobby(machine, launcher=lambda _space: None)
    document = lobby.apply(
        {
            "action": "createSpace",
            "name": "Neoron",
            "account": "ana",
            "bringOld": False,
            "folders": [{"name": "neoron-direct", "path": str(dirs["neoron-direct"])}],
        }
    )
    assert not (space_dir(machine, str(document["created"])) / "mcp.json").exists()


def test_adocao_falha_nao_desfaz_o_espaco(tmp_path: Path) -> None:
    machine, dirs = _migrated(tmp_path)

    def broken(*_args: object) -> object:
        raise OSError("disco cheio")

    lobby = _lobby(machine, launcher=lambda _space: None, adopt=broken)
    document = _create(lobby, "Neoron", "ana", (_folder(dirs, "neoron-direct"),))
    assert read_space(machine, str(document["created"])) is not None
    assert any("pendentes" in str(item["text"]) for item in document["notices"])


# ---------------------------------------------------------------------------
# 4.2 — a interface do Início (Lobby) para a migração


def _inicio(machine: Path):
    return _lobby(machine, launcher=lambda _space: None)


def test_inicio_sem_dados_antigos_nao_mostra_a_secao(tmp_path: Path) -> None:
    machine = _machine(tmp_path)
    assert _inicio(machine).apply({"action": "load"})["previous"] is None


def test_inicio_lista_cada_par_com_conversas(tmp_path: Path) -> None:
    machine, _dirs = _migrated(tmp_path)
    previous = _inicio(machine).apply({"action": "load"})["previous"]
    pairs = {(p["account"], p["folder"]): p["conversations"] for p in previous["pairs"]}
    assert pairs[("ana", "neoron-direct")] == 5 and len(pairs) == 4
    assert all(p["path"] for p in previous["pairs"])
    assert previous["bring"]["ana"]["servers"] >= 1 and previous["pending"] is False


def test_inicio_criar_espaco_do_par_pre_preenche(tmp_path: Path) -> None:
    machine, dirs = _migrated(tmp_path)
    lobby = _inicio(machine)
    pair = next(p for p in lobby.apply({"action": "load"})["previous"]["pairs"] if p["folder"] == "neoron-direct")
    document = lobby.apply(
        {"action": "createSpace", "name": "Neoron", "account": pair["account"], "folders": [{"name": pair["folder"], "path": pair["path"]}]}
    )
    assert pair["path"] == str(dirs["neoron-direct"])
    assert len(_conv_ids(space_dir(machine, str(document["created"])) / "conversations.json")) == 5
    assert ("ana", "neoron-direct") not in {(p["account"], p["folder"]) for p in document["previous"]["pairs"]}


def test_inicio_trazer_so_quando_ha_o_que_trazer_e_desligado_nao_copia(tmp_path: Path) -> None:
    machine, dirs = _migrated(tmp_path)
    lobby = _inicio(machine)
    bring = lobby.apply({"action": "load"})["previous"]["bring"]
    assert sum(bring["ana"].values()) > 0
    document = lobby.apply(
        {"action": "createSpace", "name": "Neoron", "account": "ana", "bringOld": False,
         "folders": [{"name": "neoron-direct", "path": str(dirs["neoron-direct"])}]}
    )
    assert not (space_dir(machine, str(document["created"])) / "mcp.json").exists()


def test_inicio_descartar_pede_confirmacao_e_a_secao_some(tmp_path: Path) -> None:
    machine, _dirs = _migrated(tmp_path)
    lobby = _inicio(machine)
    previous = lobby.apply({"action": "load"})["previous"]
    assert {row["kind"] for row in previous["leftovers"]} >= {"conversations", "account-data", "editor"}
    assert lobby.apply({"action": "discardOld"})["previous"] is not None
    assert list(machine.glob("migracao-*"))
    document = lobby.apply({"action": "discardOld", "confirm": True})
    assert document["previous"] is None and document["discarded"] is True
    assert not list(machine.glob("migracao-*")) and (machine / "accounts.json").is_file()


def test_inicio_descartar_recusado_com_adocao_pendente(tmp_path: Path) -> None:
    machine, dirs = _migrated(tmp_path)
    space = _new_space(machine, "Neoron", "ana", _folder(dirs, "neoron-direct"))
    with pytest.raises(Crash):
        migration.adopt(machine, space, checkpoint=_crash_at("conversations"))
    lobby = _inicio(machine)
    assert lobby.apply({"action": "load"})["previous"]["pending"] is True
    document = lobby.apply({"action": "discardOld", "confirm": True})
    assert document["refused"] == "pending" and document["notice"]["kind"] == "falha"
    assert document["previous"] is not None and list(machine.glob("migracao-*"))


def test_inicio_html_tem_a_interface_da_migracao() -> None:
    html = (Path(__file__).parent.parent / "editor-extension" / "inicio.html").read_text(encoding="utf-8")
    for text in ("Dados da versão anterior", "Trazer servidores, plugins e tokens antigos desta conta", "Descartar dados antigos", "bringOld", "discardOld", "data-pair"):
        assert text in html


# --- 4.4/4.5: o guia migra uma vez; nenhum runtime de espaço escreve na raiz antiga ----------------------------


def test_migracao_inicio_vazio_com_dados_antigos(tmp_path: Path) -> None:
    from workspace_agent.guide import Guide

    machine = _machine(tmp_path)
    _legacy(machine)
    guide = Guide(machine, lan=lambda: None).start()
    try:
        document = _inicio(machine).apply({"action": "load"})
    finally:
        guide.stop()
    assert document["spaces"] == []  # nenhum espaço nasce sozinho
    pairs = {(p["account"], p["folder"]): p["conversations"] for p in document["previous"]["pairs"]}
    assert pairs == {("", "loja-api"): 1, ("ana", "loja-api"): 2, ("ana", "neoron-direct"): 5, ("bia", "solo"): 3}
    mdir = next(machine.glob("migracao-*"))
    assert (mdir / "conversations.json").is_file() and (mdir / "indice.json").is_file()
    assert not (machine / "conversations.json").exists() and not (machine / "folders.json").exists()
    assert (machine / "accounts.json").is_file()


def test_migracao_guia_segunda_subida_nao_move(tmp_path: Path) -> None:
    from workspace_agent.guide import Guide

    machine = _machine(tmp_path)
    dirs = _legacy(machine)
    Guide(machine, lan=lambda: None).start().stop()
    _new_space(machine, "Solo", "bia", _folder(dirs, "solo"))
    mdir = next(machine.glob("migracao-*"))
    kept = _snapshot(mdir)
    # Algo reaparece na raiz (como faria um processo antigo): a subida seguinte não o move nem migra de novo.
    stray = machine / "folders.json"
    stray.write_text('{"folders": []}\n', encoding="utf-8")
    Guide(machine, lan=lambda: None).start().stop()
    assert stray.read_text(encoding="utf-8") == '{"folders": []}\n'
    assert [item.name for item in machine.glob("migracao-*")] == [mdir.name]
    assert _snapshot(mdir) == kept


def test_migracao_descartar_e_a_proxima_subida_nao_migra(tmp_path: Path) -> None:
    from workspace_agent.guide import Guide

    machine, _dirs = _migrated(tmp_path)
    assert migration.discard(machine) is True  # sem nenhum espaço criado: `espacos/` nem existe
    assert not (machine / "espacos").exists()
    Guide(machine, lan=lambda: None).start().stop()
    assert not list(machine.glob("migracao-*")) and migration.previous_data(machine) is None
    assert migration.migrate(machine, date="2027-01-01") == "skipped"
    assert not list(machine.glob("migracao-*"))
    assert (machine / "accounts.json").is_file()


def test_migracao_runtime_de_espaco_nao_grava_na_raiz_antiga(tmp_path: Path) -> None:
    from test_espacos import _close, _done_port, _local, _open_space

    machine, dirs = _migrated(tmp_path)
    space = _new_space(machine, "Neoron", "ana", _folder(dirs, "neoron-direct"))
    migration.adopt(machine, space)
    before = {name for name in os.listdir(machine)}
    index = (machine / f"migracao-{DATE}" / "indice.json").read_bytes()
    app = _open_space(machine, space, _done_port())
    try:
        assert _local(app, "GET", "/editor/configuracoes")[0] == 200
        assert _local(app, "GET", "/editor/chat")[0] == 200
        item = app.running.runs.board.record("agente-novo", "run-1", "finished", "Neoron")
        item.lines.append(RunLine("user", text="depois da migração"))
    finally:
        _close(app)
    old = {*migration.MOVED_FILES, *migration.MOVED_DIRS}
    now = set(os.listdir(machine))
    assert not (old & now) and not [name for name in now if name.startswith("window-profile")]
    assert now == before  # nem arquivo novo na raiz
    assert (machine / f"migracao-{DATE}" / "indice.json").read_bytes() == index  # o índice não ganha conflito nenhum
    assert "agente-novo" in _conv_ids(space_dir(machine, space.id) / "conversations.json")
    assert "agente-novo" not in " ".join(_conv_ids(machine / f"migracao-{DATE}" / "conversations.json"))
