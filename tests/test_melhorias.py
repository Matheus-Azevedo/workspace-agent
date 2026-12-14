"""Tarefas 11 a 14 de revisao-e-melhorias. Sem rede."""

from __future__ import annotations

import json
from pathlib import Path

from workspace_agent import repos
from workspace_agent.chat import render_markdown, thread_view
from workspace_agent.copy_store import put_account, servers_for_run
from workspace_agent.domain import Catalog, Folder, KeyGate, KeyRecord, LocalRun, RunLine
from workspace_agent.editor_settings import EditorSettings
from workspace_agent.folders import Folders
from workspace_agent.mcp_servers import Logins, run_servers
from workspace_agent.phone import Phone
from workspace_agent.plugins import catalog, search
from workspace_agent.questions import Questions
from workspace_agent.runs import BUILD_PROMPT, Runs, absorb, coalesce
from workspace_agent.sdk_run import SdkPort, lines_from_delta, lines_from_message
from workspace_agent.tunnel import Tunnel

ROOT = Path(__file__).resolve().parents[1]
PAGE = (ROOT / "editor-extension" / "configuracoes.html").read_text(encoding="utf-8")
CHAT = (ROOT / "editor-extension" / "chat.html").read_text(encoding="utf-8")
EXTENSION = (ROOT / "editor-extension" / "extension.js").read_text(encoding="utf-8")


def _tunnel() -> Tunnel:
    return Tunnel(lambda _port, _drop: None)  # type: ignore[arg-type, return-value]


def _settings(tmp_path: Path, **kwargs: object) -> tuple[EditorSettings, Folders, Phone]:
    board = EditorSettings(tmp_path, **kwargs)  # type: ignore[arg-type]
    folders = Folders(Catalog((), None), tmp_path / "folders.json")
    phone = Phone(tmp_path / "phone-secret.json", "wsa_segredo")
    return board, folders, phone


def _kwargs(board: EditorSettings, folders: Folders, phone: Phone, tmp_path: Path) -> dict[str, object]:
    return {
        "folders": folders,
        "phone": phone,
        "tunnel": _tunnel(),
        "pick": lambda: None,
    }


def _doc(board: EditorSettings, folders: Folders, phone: Phone) -> dict[str, object]:
    return board.document(folders, phone, "192.168.0.20", _tunnel())


def test_11_1_two_github_accounts_on_the_same_cursor_account(tmp_path: Path) -> None:
    put_account(tmp_path / "accounts.json", "pessoal", "Ana", "ana@example.com", "crsr_pessoal")
    board, folders, phone = _settings(tmp_path)
    users = {"gh-pessoal": "ana", "gh-empresa": "ana-empresa"}
    board.whoami = lambda _host, token: users[token]
    kwargs = _kwargs(board, folders, phone, tmp_path)
    board.apply({"action": "connect", "host": "github", "token": "gh-pessoal"}, **kwargs)
    board.apply({"action": "connect", "host": "github", "token": "gh-empresa"}, **kwargs)
    view = _doc(board, folders, phone)
    connected = [item for item in view["repositories"] if item.get("connected")]  # type: ignore[union-attr]
    assert [(item["user"], item["action"]) for item in connected] == [
        ("ana", "Desconectar"),
        ("ana-empresa", "Desconectar"),
    ]
    assert all(item["host"] == "github" for item in connected)
    assert "gh-pessoal" not in json.dumps(view)
    assert "gh-empresa" not in json.dumps(view)
    assert (tmp_path / "repositorios.json").stat().st_mode & 0o777 == 0o600
    board.apply({"action": "disconnect", "id": "github:ana", "host": "github"}, **kwargs)
    left = [item for item in _doc(board, folders, phone)["repositories"] if item.get("connected")]  # type: ignore[union-attr]
    assert [item["user"] for item in left] == ["ana-empresa"]


def test_11_1_refused_token_is_not_stored(tmp_path: Path) -> None:
    put_account(tmp_path / "accounts.json", "pessoal", "Ana", None, "crsr")
    board, folders, phone = _settings(tmp_path)

    def refuse(_host: str, _token: str) -> str:
        raise repos.TokenRefused

    board.whoami = refuse
    board.apply({"action": "connect", "host": "github", "token": "ruim"}, **_kwargs(board, folders, phone, tmp_path))
    assert _doc(board, folders, phone)["repoNotice"] == repos.REFUSED
    assert not (tmp_path / "repositorios.json").is_file() or not json.loads(
        (tmp_path / "repositorios.json").read_text(encoding="utf-8")
    ).get("tokens")


def test_11_1_sign_out_hides_and_erase_removes(tmp_path: Path) -> None:
    put_account(tmp_path / "accounts.json", "pessoal", "Ana", None, "crsr_p")
    put_account(tmp_path / "accounts.json", "empresa", "Bia", None, "crsr_e", active=False)
    repos.connect(tmp_path / "repositorios.json", "pessoal", "github", "tok-p", "ana")
    repos.connect(tmp_path / "repositorios.json", "empresa", "github", "tok-e", "bia")
    board, folders, phone = _settings(tmp_path)
    kwargs = _kwargs(board, folders, phone, tmp_path)
    assert any(item.get("user") == "ana" for item in _doc(board, folders, phone)["repositories"])  # type: ignore[union-attr]
    board.apply({"action": "signOut", "id": "pessoal"}, **kwargs)
    stored = json.loads((tmp_path / "repositorios.json").read_text(encoding="utf-8"))["tokens"]
    assert any(item["account"] == "pessoal" for item in stored)
    view = _doc(board, folders, phone)
    assert not any(item.get("user") == "ana" for item in view["repositories"])  # type: ignore[union-attr]
    put_account(tmp_path / "accounts.json", "pessoal", "Ana", None, "crsr_p", active=False)
    board.apply({"action": "erase", "id": "pessoal"}, **kwargs)
    left = json.loads((tmp_path / "repositorios.json").read_text(encoding="utf-8"))["tokens"]
    assert [item["account"] for item in left] == ["empresa"]


def test_11_2_lists_repositories_of_the_connection(tmp_path: Path) -> None:
    put_account(tmp_path / "accounts.json", "pessoal", "Ana", None, "crsr")
    repos.connect(tmp_path / "repositorios.json", "pessoal", "github", "tok", "ana")
    board, folders, phone = _settings(tmp_path)
    board.list_repos = lambda host, token: (
        [{"name": "ana/loja-api", "private": False, "url": "https://github.com/ana/loja-api"}]
        if host == "github" and token == "tok"
        else []
    )
    board.apply({"action": "repos", "id": "github:ana"}, **_kwargs(board, folders, phone, tmp_path))
    row = next(item for item in _doc(board, folders, phone)["repositories"] if item.get("id") == "github:ana")  # type: ignore[union-attr]
    assert row["repos"]["items"][0]["name"] == "ana/loja-api"


def test_repo_enter_needs_client_id(tmp_path: Path) -> None:
    put_account(tmp_path / "accounts.json", "pessoal", "Ana", None, "crsr")
    board, folders, phone = _settings(tmp_path)
    board.repo_logins = repos.DeviceLogins(post=lambda *_a, **_k: {}, sleep=lambda _s: None)
    board.open_url = lambda *_a, **_k: True
    assert board.apply({"action": "enterRepo", "host": "github"}, **_kwargs(board, folders, phone, tmp_path)) == "need_client"
    assert _doc(board, folders, phone)["repoNotice"] == repos.NEED_CLIENT


def test_repo_save_client_and_enter_device_flow(tmp_path: Path) -> None:
    put_account(tmp_path / "accounts.json", "pessoal", "Ana", None, "crsr")
    board, folders, phone = _settings(tmp_path)
    calls: list[str] = []
    opened: list[str] = []

    def post(url: str, payload: dict[str, str], _headers: dict[str, str]) -> object:
        calls.append(url)
        if "device/code" in url:
            return {
                "device_code": "dev-1",
                "user_code": "ABCD-1234",
                "verification_uri": "https://github.com/login/device",
                "interval": 1,
                "expires_in": 900,
            }
        return {"access_token": "gho_from_device"}

    board.repo_logins = repos.DeviceLogins(post=post, sleep=lambda _s: None)
    board.open_url = lambda _root, _account, url: opened.append(url) or True
    board.whoami = lambda host, token: "ana" if host == "github" and token == "gho_from_device" else ""
    board.background = lambda work: work()
    kwargs = _kwargs(board, folders, phone, tmp_path)
    board.apply({"action": "saveRepoClient", "host": "github", "clientId": "client-xyz"}, **kwargs)
    assert repos.client_id_of(tmp_path, "github") == "client-xyz"
    view = _doc(board, folders, phone)
    free = next(item for item in view["repositories"] if item.get("host") == "github" and not item.get("connected"))  # type: ignore[union-attr]
    assert free["canEnter"] is True
    assert free["action"] == "Entrar"
    assert free["tokenAction"] == "Usar token"
    assert board.apply({"action": "enterRepo", "host": "github"}, **kwargs) is None
    assert any("user_code=ABCD-1234" in url for url in opened)
    connected = [item for item in _doc(board, folders, phone)["repositories"] if item.get("connected")]  # type: ignore[union-attr]
    assert [(item["user"], item["host"]) for item in connected] == [("ana", "github")]
    assert "gho_from_device" not in json.dumps(_doc(board, folders, phone))
    assert "client-xyz" not in json.dumps(_doc(board, folders, phone))


def test_repo_settings_page_has_enter_and_token() -> None:
    assert 'data-repo="enter"' in PAGE
    assert "Usar token" in PAGE
    assert "Client ID" in PAGE
    assert "enterRepo" in PAGE
    assert "saveRepoClient" in PAGE


def test_12_1_settings_page_has_search_fields() -> None:
    assert 'search("busca-mcp"' in PAGE or "busca-mcp" in PAGE
    assert "busca-plugin" in PAGE
    assert "busca-marketplace" in PAGE
    assert "Pesquisar servidores" in PAGE
    assert "Pesquisar plugins" in PAGE


def test_12_2_remove_server_and_plugin(tmp_path: Path) -> None:
    put_account(tmp_path / "accounts.json", "pessoal", "Ana", None, "crsr")
    plugin = tmp_path / "plugins" / "quadros"
    plugin.mkdir(parents=True)
    (plugin / ".cursor-plugin").mkdir()
    (plugin / ".cursor-plugin" / "plugin.json").write_text(
        json.dumps({"name": "Quadros", "mcpServers": {"Notas": {"command": "echo"}}}),
        encoding="utf-8",
    )
    (tmp_path / "mcp.json").write_text(
        json.dumps(
            {
                "servers": [
                    {
                        "account": "pessoal",
                        "name": "Navegador",
                        "scope": "computer",
                        "enabled": True,
                        "secret": "segredo",
                        "command": "npx",
                        "args": ["-y", "x"],
                        "state": "connected",
                        "tools": 2,
                    },
                    {
                        "account": "pessoal",
                        "name": "Notas",
                        "scope": "plugin",
                        "plugin": "Quadros",
                        "enabled": True,
                        "secret": "",
                        "command": "echo",
                        "args": [],
                        "state": "connected",
                        "tools": 1,
                    },
                ],
                "plugins": [
                    {
                        "account": "pessoal",
                        "name": "Quadros",
                        "origin": "marketplace",
                        "enabled": True,
                        "path": str(plugin),
                        "state": "ready",
                    },
                    {
                        "account": "pessoal",
                        "name": "Rascunho",
                        "origin": "machine",
                        "enabled": True,
                        "path": str(tmp_path / "rascunho"),
                        "state": "ready",
                    },
                ],
            }
        ),
        encoding="utf-8",
    )
    (tmp_path / "rascunho").mkdir()
    board, folders, phone = _settings(tmp_path)
    kwargs = _kwargs(board, folders, phone, tmp_path)
    board.apply({"action": "removeServer", "name": "Navegador"}, **kwargs)
    doc = json.loads((tmp_path / "mcp.json").read_text(encoding="utf-8"))
    assert [item["name"] for item in doc["servers"]] == ["Notas"]
    assert "segredo" not in json.dumps(doc["servers"])
    board.apply({"action": "removePlugin", "name": "Quadros"}, **kwargs)
    doc = json.loads((tmp_path / "mcp.json").read_text(encoding="utf-8"))
    assert doc["servers"] == []
    assert [item["name"] for item in doc["plugins"]] == ["Rascunho"]
    assert not plugin.exists()
    assert (tmp_path / "rascunho").is_dir()


def test_12_3_add_server_reads_state_and_tools(tmp_path: Path) -> None:
    put_account(tmp_path / "accounts.json", "pessoal", "Ana", None, "crsr")
    board, folders, phone = _settings(tmp_path)
    seen: list[dict[str, object]] = []

    def probe(item: dict[str, object]) -> tuple[str, int]:
        seen.append(item)
        return ("login", 0) if item.get("url") else ("connected", 3)

    board.probe = probe
    board.background = lambda work: work()
    kwargs = _kwargs(board, folders, phone, tmp_path)
    board.apply(
        {"action": "addServer", "name": "Local", "form": "computer", "command": "npx -y pacote", "env": "A=1"},
        **kwargs,
    )
    board.apply(
        {"action": "addServer", "name": "Remoto", "form": "address", "url": "https://mcp.example/sse"},
        **kwargs,
    )
    rows = {item["name"]: item for item in _doc(board, folders, phone)["mcp"]}  # type: ignore[union-attr]
    assert rows["Local"]["state"] == "connected" and rows["Local"]["tools"] == 3
    assert rows["Remoto"]["state"] == "login"
    dumped = json.dumps(_doc(board, folders, phone))
    assert "npx" not in dumped
    assert "https://mcp.example/sse" not in dumped
    assert "A=1" not in dumped


def test_12_3_enter_stores_access_private(tmp_path: Path) -> None:
    put_account(tmp_path / "accounts.json", "pessoal", "Ana", None, "crsr")
    (tmp_path / "mcp.json").write_text(
        json.dumps(
            {
                "servers": [
                    {
                        "account": "pessoal",
                        "name": "Remoto",
                        "url": "https://mcp.example/sse",
                        "headers": {},
                        "state": "login",
                        "enabled": True,
                        "tools": 0,
                        "secret": "",
                    }
                ],
                "plugins": [],
            }
        ),
        encoding="utf-8",
    )
    board, folders, phone = _settings(tmp_path)
    logins = Logins(
        get=lambda url: {
            "authorization_endpoint": "https://auth.example/authorize",
            "token_endpoint": "https://auth.example/token",
            "registration_endpoint": "https://auth.example/register",
        },
        post=lambda url, body, headers: (
            (
                200,
                {},
                json.dumps({"client_id": "cli"}),
            )
            if url.endswith("/register")
            else (
                200,
                {},
                json.dumps({"access_token": "acesso", "refresh_token": "refresh"}),
            )
        ),
    )
    board.logins = logins
    board.redirect = "http://127.0.0.1/mcp/retorno"
    board.open_url = lambda *_args: True
    board.probe_http = lambda *_args: ("login", 0, 'Bearer realm="x", resource_metadata="https://mcp.example/.well-known/oauth-protected-resource"')
    board.probe = lambda item: ("connected", 2)
    board.background = lambda work: work()
    board.apply({"action": "enterServer", "name": "Remoto"}, **_kwargs(board, folders, phone, tmp_path))
    state = next(iter(logins._pending))
    assert board.finish_login(state, "codigo")
    stored = json.loads((tmp_path / "mcp.json").read_text(encoding="utf-8"))
    assert stored["servers"][0]["secret"] == "acesso"
    assert (tmp_path / "mcp.json").stat().st_mode & 0o777 == 0o600


def test_12_4_marketplace_and_machine_plugin(tmp_path: Path) -> None:
    put_account(tmp_path / "accounts.json", "pessoal", "Ana", None, "crsr")
    machine = tmp_path / "rascunho"
    machine.mkdir()
    (machine / ".cursor-plugin").mkdir()
    (machine / ".cursor-plugin" / "plugin.json").write_text(
        json.dumps({"name": "Rascunho", "skills": "./skills", "mcpServers": {"Notas": {"command": "echo", "args": []}}}),
        encoding="utf-8",
    )
    (machine / "skills" / "ajuda").mkdir(parents=True)
    (machine / "skills" / "ajuda" / "SKILL.md").write_text("---\ndescription: Ajuda.\n---\n# Ajuda\n", encoding="utf-8")
    board, folders, phone = _settings(tmp_path)
    board.fetch_index = lambda: {"plugins": [{"name": "Quadros", "source": "quadros", "description": "Kanban"}]}
    board.background = lambda work: work()
    board.probe = lambda _item: ("connected", 1)
    kwargs = _kwargs(board, folders, phone, tmp_path)
    board.apply({"action": "searchMarket", "text": "qua"}, **kwargs)
    assert search(catalog(board.fetch_index()), "qua")[0]["name"] == "Quadros"
    assert _doc(board, folders, phone)["market"]["hits"][0]["name"] == "Quadros"  # type: ignore[index]
    kwargs["pick"] = lambda: str(machine)
    board.apply({"action": "addPlugin", "origin": "machine"}, **kwargs)
    view = _doc(board, folders, phone)
    plugin = next(item for item in view["plugins"] if item["name"] == "Rascunho")  # type: ignore[union-attr]
    assert plugin["origin"] == "machine" and plugin["skills"] == 1
    assert any(item["name"] == "Notas" for item in view["mcp"])  # type: ignore[union-attr]
    skills = view["skills"]["groups"]  # type: ignore[index]
    plugin_groups = [group for group in skills if group["id"] == "plugin"]
    assert any(item["name"] == "ajuda" for group in plugin_groups for item in group["items"])


def test_12_5_run_gets_only_enabled_servers_of_active_account(tmp_path: Path) -> None:
    put_account(tmp_path / "accounts.json", "pessoal", "Ana", None, "crsr")
    document = {
        "servers": [
            {"account": "pessoal", "name": "Ligado", "enabled": True, "command": "echo", "args": [], "secret": "x"},
            {"account": "pessoal", "name": "Desligado", "enabled": False, "command": "echo", "args": []},
            {"account": "empresa", "name": "Outro", "enabled": True, "url": "https://mcp.example", "secret": "y"},
        ],
        "plugins": [],
    }
    (tmp_path / "mcp.json").write_text(json.dumps(document), encoding="utf-8")
    board, _folders, _phone = _settings(tmp_path)
    assert set(board.servers_for_run("pessoal")) == {"Ligado"}
    assert "echo" not in json.dumps(board.servers_for_run("pessoal"))
    assert "x" not in json.dumps(board.servers_for_run("pessoal"))
    assert servers_for_run(document, "empresa")[0]["name"] == "Outro"
    assert run_servers(document, "empresa") == {
        "Outro": {"type": "http", "url": "https://mcp.example", "headers": {"Authorization": "Bearer y"}}
    }


def test_13_1_run_skills_respect_disabled_and_personal(tmp_path: Path) -> None:
    put_account(tmp_path / "accounts.json", "pessoal", "Ana", None, "crsr")
    editor = tmp_path / "editor-skill"
    editor.mkdir()
    (editor / "SKILL.md").write_text("---\ndescription: Editor.\n---\n# Editor\n", encoding="utf-8")
    off = tmp_path / "off-skill"
    off.mkdir()
    (off / "SKILL.md").write_text("---\ndescription: Off.\n---\n# Off\n", encoding="utf-8")
    personal = tmp_path / "pessoal" / "minha"
    personal.mkdir(parents=True)
    (personal / "SKILL.md").write_text("---\ndescription: Pessoal.\n---\n# Pessoal\n", encoding="utf-8")
    (tmp_path / "skills.json").write_text(json.dumps({"disabled": ["off-skill"]}), encoding="utf-8")
    board, _folders, _phone = _settings(
        tmp_path,
        installed=(
            {"group": "editor", "name": "editor-skill", "summary": "Editor", "path": str(editor / "SKILL.md")},
            {"group": "editor", "name": "off-skill", "summary": "Off", "path": str(off / "SKILL.md")},
        ),
    )
    names = [item["name"] for item in board.run_skills()]
    assert names == ["editor-skill", "minha"]
    assert "off-skill" not in names
    assert board.read_skill("off-skill") is None
    assert "Pessoal" in (board.read_skill("minha") or "")
    port = SdkPort()
    port.skills_for = board.run_skills
    port.read_skill = board.read_skill
    tools = port._tools({"agent": "a1"})
    assert "read_skill" in tools
    execute = tools["read_skill"].execute
    listed = execute({}, None)
    assert "editor-skill" in listed and "minha" in listed and "off-skill" not in listed
    assert "SKILL.md" not in listed


def test_14_1_markdown_covers_the_missing_cases() -> None:
    text = """# Título
## Sub

1. Um
2. Dois
   - aninhado

- [ ] tarefa
- [x] feita

*itálico* e ~~tachado~~ e [link](https://example.com)

> citação

---
"""
    html = render_markdown(text)
    assert "<h1>" in html and "<h2>" in html
    assert "<ol>" in html and "<ul>" in html
    assert 'class="task"' in html and "checked" in html
    assert "<em>" in html and "<del>" in html
    assert 'href="https://example.com"' in html
    assert "<blockquote>" in html and "<hr />" in html


def test_14_2_image_becomes_img(tmp_path: Path) -> None:
    shot = tmp_path / "shot.png"
    shot.write_bytes(b"\x89PNG\r\n\x1a\n")
    line = RunLine("image", text="capa", name="generateImage", extra={"path": str(shot)})
    html = thread_view([line], "finished", image_url=lambda path: f"/editor/imagem/0")["html"]
    assert "<img" in str(html) and "/editor/imagem/0" in str(html)
    message = type("M", (), {"type": "tool_call", "name": "generateImage", "status": "completed", "args": {"description": "capa"}, "result": {"status": "success", "value": {"filePath": str(shot)}}, "call_id": "1"})()
    assert lines_from_message(message)[0].kind == "image"


def test_14_3_question_holds_and_answers() -> None:
    questions = Questions()
    pending = questions.ask("agent-1", "Escolha", [{"prompt": "Onde?", "options": ["A", "B"]}])
    catalog = Catalog((Folder("repo", "/tmp/repo"),), "repo")
    runs = Runs(catalog, KeyGate(KeyRecord("Ana", None)), lambda: "chave", lambda _path: True, _FakePort(), lambda: "auto")
    runs.read_account = lambda: "pessoal"
    runs.questions = questions
    item = LocalRun("agent-1", "run-1", "running", "repo", "pessoal")
    runs.board.hold(item)
    runs._focus[("repo", "pessoal")] = "agent-1"
    doc = runs.editor_document()
    assert doc["asking"] is True
    assert "Continuar" in str(doc["threadHtml"]) and "Pular" in str(doc["threadHtml"])
    answered = runs.editor_act({"action": "answer", "answers": ["A"]})
    assert pending.done
    assert "A" in str(answered["threadHtml"])
    assert answered["asking"] is False


def test_14_4_plan_counts_by_state_and_build_switches_mode() -> None:
    plan = RunLine(
        "plan",
        name="createPlan",
        text="---\nname: Health\noverview: ok\ntodos:\n  - id: a\n    content: Rota\n    status: completed\n  - id: b\n    content: Teste\n    status: pending\n  - id: c\n    content: Docs\n    status: pending\n---\n# Health\n",
    )
    todos = RunLine(
        "todos",
        name="updateTodos",
        extra={
            "todos": [
                {"text": "Rota", "state": "completed"},
                {"text": "Teste", "state": "pending"},
                {"text": "Docs", "state": "pending"},
            ]
        },
    )
    html = str(thread_view([plan, todos], "finished")["html"])
    assert "1 de 3 tarefas" in html
    catalog = Catalog((Folder("repo", "/tmp/repo"),), "repo")
    port = _FakePort()
    runs = Runs(catalog, KeyGate(KeyRecord("Ana", None)), lambda: "chave", lambda _path: True, port, lambda: "auto")
    runs.read_account = lambda: "pessoal"
    item = LocalRun("agent-1", "run-1", "finished", "repo", "pessoal")
    item.mode = "Plan"
    item.lines = [plan, todos]
    runs.board.hold(item)
    runs._focus[("repo", "pessoal")] = "agent-1"
    runs.editor_act({"action": "build"})
    assert item.mode == "Agente"
    assert plan.state == "built"
    assert port.sent and port.sent[0][1] == BUILD_PROMPT


def test_14_5_thinking_toggle_survives_redraw() -> None:
    assert 'data-think="' in CHAT
    assert 'aria-expanded="true"' in CHAT
    assert "abertos" in CHAT
    html = str(thread_view([RunLine("thinking", text="raciocínio", extra={"ms": 1200})], "finished")["html"])
    assert 'data-think="0"' in html and "Pensou por 1s" in html


def test_14_6_tool_line_has_verb_diff_and_error() -> None:
    ok = RunLine("tool", text="a.ts", name="edit", state="completed", extra={"added": 3, "removed": 1})
    fail = RunLine("tool", text="ls", name="shell", state="error")
    html = str(thread_view([ok, fail], "finished")["html"])
    assert "Editou" in html and "+3" in html and "−1" in html
    assert "fail" in html
    assert html.count('class="atividade"') == 1
    assert "Alterou 1 arquivo · Rodou 1 comando" in html
    message = type(
        "M",
        (),
        {
            "type": "tool_call",
            "name": "edit",
            "status": "completed",
            "args": {"path": "a.ts"},
            "result": {"status": "success", "value": {"linesAdded": 3, "linesRemoved": 1}},
            "call_id": "1",
        },
    )()
    line = lines_from_message(message)[0]
    assert line.extra["added"] == 3 and line.extra["removed"] == 1


def test_activity_boxes_group_tools_and_shorten_paths() -> None:
    from workspace_agent.chat import short_target

    assert short_target("/home/user/proj/src/workspace_agent/runs.py") == "workspace_agent/runs.py"
    lines = [
        RunLine("tool", text="/home/user/proj/src/a.ts", name="read", state="completed"),
        RunLine("tool", text="/home/user/proj/src/b.ts", name="grep", state="completed"),
        RunLine("tool", text="pytest -q", name="shell", state="completed"),
        RunLine("tool", text="/home/user/proj/src/c.ts", name="read", state="completed"),
    ]
    html = str(thread_view(lines, "finished")["html"])
    assert html.count('class="atividade"') == 1
    assert "Explorou 3 arquivos · Rodou 1 comando" in html
    assert "src/a.ts" in html
    assert "/home/user/proj/src/a.ts" not in html
    assert "mostraEnvioOtimista" in CHAT
    assert "atividade-top" in CHAT


def test_activity_and_thinking_collapse_like_cursor() -> None:
    """Thinking entre ferramentas não abre outra caixa nem vários «Pensou»."""
    lines = [
        RunLine("tool", text="a.py", name="edit", state="completed"),
        RunLine("thinking", text="", extra={"ms": 3000}),
        RunLine("tool", text="b.py", name="edit", state="completed"),
        RunLine("thinking", text=""),
        RunLine("tool", text="c.py", name="read", state="completed"),
        RunLine("thinking", text="plano", extra={"ms": 2000}),
        RunLine("assistant", text="Pronto."),
        RunLine("tool", text="d.py", name="edit", state="completed"),
        RunLine("thinking", text="", extra={"ms": 1000}),
    ]
    html = str(thread_view(lines, "finished")["html"])
    assert html.count('class="atividade"') == 2
    assert "Alterou 2 arquivos · Explorou 1 arquivo" in html
    assert "Alterou 1 arquivo" in html
    assert html.count("Pensou") == 2
    assert "Pensou por 5s" in html
    assert "Pensou por 1s" in html
    assert "Pronto." in html


def test_14_7_editor_document_pulls_while_running() -> None:
    catalog = Catalog((Folder("repo", "/tmp/repo"),), "repo")
    port = _FakePort()
    port.inbox = [RunLine("assistant", text="chegando")]
    runs = Runs(catalog, KeyGate(KeyRecord("Ana", None)), lambda: "chave", lambda _path: True, port, lambda: "auto")
    runs.read_account = lambda: "pessoal"
    item = LocalRun("agent-1", "run-1", "running", "repo", "pessoal")
    item.lines = [RunLine("user", text="oi")]
    runs.board.hold(item)
    runs._focus[("repo", "pessoal")] = "agent-1"
    doc = runs.editor_document()
    assert doc["working"] is True
    assert "Trabalhando" in str(doc["threadHtml"])
    assert "chegando" in str(doc["threadHtml"])
    assert "wait=1" in EXTENSION
    assert "Parar" in CHAT
    assert "on_delta" in (ROOT / "src" / "workspace_agent" / "sdk_run.py").read_text(encoding="utf-8")
    assert "0.016" not in (ROOT / "src" / "workspace_agent" / "http.py").read_text(encoding="utf-8")
    assert "_streamed" in (ROOT / "src" / "workspace_agent" / "sdk_run.py").read_text(encoding="utf-8")


def test_stream_deltas_merge_like_cursor() -> None:
    class _Text:
        type = "text-delta"
        text = "Olá"

    class _More:
        type = "text-delta"
        text = " mundo"

    class _Think:
        type = "thinking-delta"
        text = "hmm"

    class _Done:
        type = "thinking-completed"
        thinking_duration_ms = 1200

    assert coalesce(lines_from_delta(_Text()) + lines_from_delta(_More()))[0].text == "Olá mundo"
    think = coalesce(lines_from_delta(_Think()) + lines_from_delta(_Done()))
    assert think[0].text == "hmm"
    assert think[0].extra.get("ms") == 1200
    # Mensagem completa do messages() após os deltas: absorb não duplica.
    merged: list[RunLine] = []
    for line in [
        RunLine("assistant", text="Olá"),
        RunLine("assistant", text=" mundo"),
        RunLine("assistant", text="Olá mundo"),
    ]:
        absorb(merged, line)
    assert len(merged) == 1 and merged[0].text == "Olá mundo"
    # Pensamento fechado + eco da mesma mensagem não cria segundo "Pensou".
    thought: list[RunLine] = [
        RunLine("thinking", text="hmm", extra={"ms": 1200}),
    ]
    absorb(thought, RunLine("thinking", text="hmm", extra={"ms": 1200}))
    absorb(thought, RunLine("thinking", text="", extra={"ms": 1200}))
    assert len(thought) == 1
    # Prefixo repetido (delta cumulativo) não concatena.
    assert coalesce([RunLine("assistant", text="12"), RunLine("assistant", text="12")])[0].text == "12"


def test_14_8_copy_and_citation_wiring() -> None:
    assert 'data-copy' in CHAT
    assert 'action: "copy"' in CHAT
    assert 'action: "openFile"' in CHAT
    assert "clipboard.writeText" in EXTENSION
    assert "citedUri" in EXTENSION
    html = render_markdown("Veja `src/a.ts:12`.\n\n```12:12:src/a.ts\nx\n```\n")
    assert 'data-path="src/a.ts"' in html and 'data-line="12"' in html


class _FakePort:
    def __init__(self) -> None:
        self.sent: list[tuple[str, str]] = []
        self.inbox: list[RunLine] = []
        self.cancelled: list[tuple[str, str]] = []

    def open(self, request: object) -> object:
        from workspace_agent.runs import Opened

        return Opened("agent-new", "run-new")

    def send(self, agent_id: str, prompt: str, mode: str = "") -> str:
        self.sent.append((agent_id, prompt))
        return "run-sent"

    def pull(self, agent_id: str, run_id: str) -> list[RunLine]:
        del agent_id, run_id
        lines = list(self.inbox)
        self.inbox.clear()
        return lines

    def cancel(self, agent_id: str, run_id: str) -> None:
        self.cancelled.append((agent_id, run_id))

    def live(self, agent_id: str) -> bool:
        return True


def _streaming_runs() -> tuple[Runs, "_FakePort"]:
    catalog = Catalog((Folder("repo", "/tmp/repo"),), "repo")
    port = _FakePort()
    port.on_change = lambda: None  # type: ignore[attr-defined]
    runs = Runs(catalog, KeyGate(KeyRecord("Ana", None)), lambda: "chave", lambda _path: True, port, lambda: "auto")
    runs.read_account = lambda: "pessoal"
    item = LocalRun("agent-1", "run-1", "running", "repo", "pessoal")
    item.lines = [RunLine("user", text="oi")]
    runs.board.hold(item)
    runs._focus[("repo", "pessoal")] = "agent-1"
    return runs, port


def test_stream_keeps_repeated_tokens() -> None:
    """Token que já apareceu no texto não some: o delta concatena tal como veio."""

    class _Delta:
        type = "text-delta"

        def __init__(self, text: str) -> None:
            self.text = text

    tokens = ["O ", "gato ", "e ", "o ", "cão ", "e ", "o ", "rato", ".", "\n\n", "1", "2", "1", "2"]
    lines: list[RunLine] = []
    for token in tokens:
        for line in lines_from_delta(_Delta(token)):
            absorb(lines, line)
    assert lines[0].text == "".join(tokens)
    runs, port = _streaming_runs()
    port.inbox = [line for token in tokens for line in lines_from_delta(_Delta(token))]
    runs.editor_document()
    port.inbox = [line for line in lines_from_delta(_Delta(" e o fim"))]
    runs.editor_document()
    answers = [line for line in runs.board.thread("agent-1") if line.kind == "assistant"]
    assert len(answers) == 1 and answers[0].text == "".join(tokens) + " e o fim"


def test_thread_snapshots_send_only_changed_suffix() -> None:
    from workspace_agent.chat import ThreadSnapshots

    snaps = ThreadSnapshots()
    doc = {"working": True}
    first = snaps.update("a", ["<p>1</p>", "<p>2</p>"], doc)
    assert snaps.update("a", ["<p>1</p>", "<p>2</p>"], doc) == first
    second = snaps.update("a", ["<p>1</p>", "<p>2 mais</p>", "<p>3</p>"], doc)
    assert second != first
    assert snaps.patch("a", first) == {"base": first, "from": 1, "blocks": ["<p>2 mais</p>", "<p>3</p>"]}
    assert snaps.patch("a", second) == {"base": second, "from": 3, "blocks": []}
    third = snaps.update("a", ["<p>1</p>"], doc)
    assert snaps.patch("a", second) == {"base": second, "from": 1, "blocks": []}
    assert snaps.patch("b", third) is None
    assert snaps.patch("a", "outro.1") is None
    snaps.update("b", ["<p>x</p>"], doc)
    assert snaps.patch("b", third) is None


def test_editor_document_carries_blocks_and_revision() -> None:
    runs, port = _streaming_runs()
    port.inbox = [RunLine("assistant", text="chegando", delta=True)]
    doc = runs.editor_document()
    assert "".join(doc["blocks"]) == doc["threadHtml"]  # type: ignore[arg-type]
    rev = str(doc["rev"])
    port.inbox = [RunLine("assistant", text=" mais", delta=True)]
    again = runs.editor_document()
    patch = runs.snapshots.patch("agent-1", rev)
    assert patch is not None and patch["from"] == 1
    assert "chegando mais" in "".join(patch["blocks"])  # type: ignore[arg-type]
    assert again["rev"] != rev


def _waiter(runs: Runs) -> object:
    import threading
    from types import SimpleNamespace

    from workspace_agent.http import Listener

    holder = SimpleNamespace(_lock=threading.Lock(), chat_runs=runs, CHAT_WAIT=5.0)
    holder.chat_document = runs.editor_document
    holder.chat_payload = lambda document, since, agent: Listener.chat_payload(holder, document, since, agent)  # type: ignore[arg-type]
    return lambda since, agent, wait: Listener.chat_wait(holder, since, agent, wait)  # type: ignore[arg-type]


def test_long_poll_wakes_on_change_not_on_clock() -> None:
    import threading
    import time

    runs, port = _streaming_runs()
    wait = _waiter(runs)
    first = wait("", "", True)
    assert "blocks" in first and "threadHtml" not in first
    rev = str(first["rev"])

    def later() -> None:
        time.sleep(0.05)
        port.inbox.append(RunLine("assistant", text="novo", delta=True))
        runs.changes.bump()

    threading.Thread(target=later).start()
    started = time.monotonic()
    answer = wait(rev, "agent-1", True)
    elapsed = time.monotonic() - started
    assert 0.04 <= elapsed < 1.0
    assert answer["patch"]["base"] == rev  # type: ignore[index]
    assert "novo" in "".join(answer["patch"]["blocks"])  # type: ignore[index]
    assert "blocks" not in answer
    # Cliente atrasado recebe na hora, sem esperar a próxima mudança.
    started = time.monotonic()
    behind = wait(rev, "agent-1", True)
    assert time.monotonic() - started < 0.5
    assert "novo" in "".join(behind["patch"]["blocks"])  # type: ignore[index]


def test_long_poll_wakes_on_account_switch() -> None:
    import threading
    import time

    runs, _port = _streaming_runs()
    item = LocalRun("agent-emp", "run-emp", "finished", "repo", "empresa")
    item.tab_open = True
    item.lines = [RunLine("user", text="da empresa")]
    runs.board.hold(item)
    runs._focus[("repo", "empresa")] = "agent-emp"
    holder = {"account": "pessoal"}
    runs.read_account = lambda: holder["account"]
    wait = _waiter(runs)
    first = wait("", "", False)
    rev = str(first["rev"])
    assert first["account"] == "pessoal"

    def later() -> None:
        time.sleep(0.05)
        holder["account"] = "empresa"
        runs.changes.bump()

    threading.Thread(target=later).start()
    started = time.monotonic()
    answer = wait(rev, "agent-1", True)
    elapsed = time.monotonic() - started
    assert 0.04 <= elapsed < 1.0
    assert answer["account"] == "empresa"
    assert [item["id"] for item in answer["tabs"]] == ["agent-emp"]  # type: ignore[index]


def test_sdk_port_signals_each_delta() -> None:
    port = SdkPort()
    calls: list[int] = []
    port.on_change = lambda: calls.append(1)

    class _Delta:
        type = "text-delta"
        text = "oi"

    on_delta, bind = port._delta_pair()
    on_delta(_Delta())
    assert calls == []
    bind("run-1")
    assert calls == [1]
    on_delta(_Delta())
    assert calls == [1, 1]
    assert [line.text for line in port._inbox["run-1"]] == ["oi", "oi"]
    runs, _port = _streaming_runs()
    wired = Runs(runs.catalog, runs.gate, runs.read_key, runs.is_dir, port, runs.read_model)
    assert port.on_change == wired.changes.bump


def test_webview_patches_only_changed_blocks() -> None:
    assert "rev=" in EXTENSION and "data.patch.base" in EXTENSION
    assert "keepAlive" in EXTENSION
    assert "aplicaFio" in CHAT and "requestAnimationFrame(sincronizaFio)" in CHAT
    assert "fio.innerHTML" not in CHAT
