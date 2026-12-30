"""Tarefa 15: Instalar, arranque sem node, aba App completa e fim da página antiga."""

import json
import re
import shutil
import socket
import stat
import subprocess
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest

from workspace_agent.__main__ import start, stop
from workspace_agent.desktop import shortcut, window
from workspace_agent.desktop.installer import DONE, STEPS, Installer
from workspace_agent.network.tunnel import Link
from workspace_agent.space.editor_settings import DESKTOP_COPY
from conftest import with_credential

ROOT = Path(__file__).resolve().parents[1]
INSTALAR = ROOT / "scripts" / "instalar"
LAUNCHER = ROOT / "scripts" / "abrir-janela"
PAGE = ROOT / "editor-extension" / "configuracoes.html"
PUBLIC = "https://casa.trycloudflare.com"
OLD_LABEL = "Criar" + " atalho"


# --- apoio -----------------------------------------------------------------


class _Later:
    """O segundo plano do teste: guarda o trabalho e só corre quando o teste manda."""

    def __init__(self) -> None:
        self.jobs: list[Callable[[], None]] = []

    def __call__(self, work: Callable[[], None]) -> None:
        self.jobs.append(work)

    def run(self) -> None:
        jobs, self.jobs = self.jobs, []
        for job in jobs:
            job()


class _Spawn:
    def __init__(self, lines: Callable[[], Iterator[str]] | list[str]) -> None:
        self.lines = lines
        self.calls: list[list[str]] = []

    def __call__(self, command: list[str]) -> Iterator[str]:
        self.calls.append(command)
        return iter(self.lines()) if callable(self.lines) else iter(self.lines)


class _Fake:
    def __init__(self, address: str | None) -> None:
        self.address = address
        self.calls: list[int] = []
        self.closed = 0
        self.on_drop: Callable[[], None] | None = None

    def open(self, port: int, on_drop: Callable[[], None]) -> Link:
        self.calls.append(port)
        self.on_drop = on_drop

        def close() -> None:
            self.closed += 1

        return Link(self.address, close, lambda: self.address is not None)


def _installer(tmp_path: Path, lines, hidden=()) -> tuple[Installer, _Spawn, _Later]:
    spawn = _Spawn(lines)
    later = _Later()
    installer = Installer(tmp_path / "instalar.log", spawn=spawn, background=later, hidden=lambda: hidden)
    return installer, spawn, later


def _bind(name: str) -> str:
    """O corpo do bind(...) de um botão em configuracoes.html."""
    text = PAGE.read_text(encoding="utf-8")
    start_at = text.index(f'bind("{name}", () => {{')
    return text[start_at : text.index("\n        });", start_at)]


def _exchange(host: str, port: int, raw: bytes) -> tuple[int, str]:
    with socket.create_connection((host, port), timeout=3) as conn:
        conn.sendall(with_credential(raw))
        data = b""
        while True:
            chunk = conn.recv(4096)
            if not chunk:
                break
            data += chunk
    head, _, body = data.partition(b"\r\n\r\n")
    return int(head.split(b" ", 2)[1]), body.decode("utf-8")


def _request(host: str, port: int, method: str, path: str, body: bytes = b"", headers: str = "") -> tuple[int, str]:
    raw = (
        f"{method} {path} HTTP/1.1\r\nHost: 127.0.0.1\r\n{headers}"
        f"Content-Length: {len(body)}\r\nConnection: close\r\n\r\n"
    ).encode() + body
    return _exchange(host, port, raw)


def _exe(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    path.chmod(path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    return path


def _code_oss(tmp_path: Path, *, built: bool = True) -> tuple[Path, dict[str, str], Path]:
    """Um ../code-oss falso, já pronto: ramo, .nvmrc, Node no nvm, node_modules, out/ e Electron."""
    root = tmp_path / "code-oss"
    root.mkdir()
    git = ["git", "-C", str(root), "-c", "user.name=t", "-c", "user.email=t@t"]
    subprocess.run(["git", "init", "-q", "-b", "workspace-agent", str(root)], check=True)
    subprocess.run([*git, "commit", "-q", "--allow-empty", "-m", "x"], check=True)
    (root / ".nvmrc").write_text("99.0.0\n", encoding="utf-8")
    (root / "package.json").write_text('{"packageManager": "pnpm@12.26.0"}\n', encoding="utf-8")
    (root / "node_modules").mkdir()
    (root / "node_modules" / ".modules.yaml").write_text("x\n", encoding="utf-8")
    if built:
        (root / "out").mkdir()
        (root / "out" / "main.js").write_text("x\n", encoding="utf-8")
    _exe(root / ".build" / "electron" / "code-oss", "#!/bin/sh\nexit 0\n")
    nvm = tmp_path / "nvm"
    bin_dir = nvm / "versions" / "node" / "v99.0.0" / "bin"
    _exe(bin_dir / "node", "#!/bin/sh\necho v99.0.0\n")
    calls = tmp_path / "corepack.log"
    _exe(
        bin_dir / "corepack",
        f'#!/bin/sh\necho "$*" >> "{calls}"\ncase "$*" in *compile*) mkdir -p out && : > out/main.js ;; esac\n',
    )
    home = tmp_path / "home"
    (home / ".cache" / "node" / "corepack" / "v1" / "pnpm" / "12.26.0").mkdir(parents=True)
    env = {
        "PATH": "/usr/bin:/bin",
        "HOME": str(home),
        "XDG_DATA_HOME": str(tmp_path / "data"),
        "NVM_DIR": str(nvm),
        "WORKSPACE_AGENT_CODE_OSS": str(root),
        "LANG": "C.UTF-8",
    }
    return root, env, calls


def _script(env: dict[str, str], *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(["bash", str(INSTALAR), *args], env=env, capture_output=True, text=True, timeout=60)


def _script_at(script: Path, env: dict[str, str], *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(["bash", str(script), *args], env=env, capture_output=True, text=True, timeout=60)


def _marks(output: str) -> dict[str, tuple[str, str]]:
    found: dict[str, tuple[str, str]] = {}
    for line in output.splitlines():
        match = re.match(r"^::passo (\S+) (\S+) ?(.*)$", line)
        if match and match.group(2) != "inicio":
            found[match.group(1)] = (match.group(2), match.group(3))
    return found


# --- 15.1 -----------------------------------------------------------------


def test_15_1_desktop_tab_explains_and_offers_install(tmp_path: Path) -> None:
    # A explicação e o botão Instalar são do Início: a janela de um espaço não tem mais a aba.
    from test_espacos import _lobby, _machine

    installer, _spawn, _later = _installer(tmp_path, [])
    desktop = _lobby(_machine(tmp_path), installer=installer).apply({"action": "load"})["desktop"]

    assert desktop["text"] == DESKTOP_COPY
    assert "verifica e instala" in desktop["text"].lower()
    assert "atalho na área de trabalho e no menu de aplicações" in desktop["text"]
    assert desktop["button"] == "Instalar"
    assert [step["id"] for step in desktop["steps"]] == [key for key, _admin, _label in STEPS]
    assert [step["id"] for step in desktop["steps"] if step["admin"]] == ["sistema", "sandbox"]
    assert desktop["install"]["state"] == "idle"


def test_15_1_no_criar_atalho_in_code_or_readme() -> None:
    places = [ROOT / "src", ROOT / "editor-extension", ROOT / "scripts", ROOT / "tests"]
    files = [path for place in places for path in place.rglob("*") if path.is_file() and "__pycache__" not in path.parts and not any(part.endswith(".egg-info") for part in path.parts)]
    files += [ROOT / "README.md", ROOT / "docs" / "02-requisitos.md", ROOT / "docs" / "03-arquitetura-e-stack.md", ROOT / "docs" / "CONVENCOES-APP.md"]
    files += sorted((ROOT / "docs" / "adr").glob("*.md"))
    hits = [str(path.relative_to(ROOT)) for path in files if OLD_LABEL in path.read_text(encoding="utf-8", errors="ignore")]
    assert hits == []


def test_15_1_install_modal_lists_steps_before_anything_runs(tmp_path: Path) -> None:
    from test_espacos import _lobby, _machine

    installer, spawn, later = _installer(tmp_path, ["::fim ok"])
    lobby = _lobby(_machine(tmp_path), installer=installer)

    for _ in range(3):
        desktop = lobby.apply({"action": "load"})["desktop"]

    assert spawn.calls == []
    assert later.jobs == []
    assert desktop["ask"] == "Instalar o que falta neste computador?"
    assert "senha de administrador" in desktop["admin"]


def test_15_1_no_closes_modal_without_posting() -> None:
    no = _bind("instalar-nao")
    opening = _bind("instalar-abrir")
    yes = _bind("instalar-sim")

    assert "open.install = false" in no
    assert "post(" not in no
    assert "post(" not in opening
    assert 'post({ action: "install" })' in yes


# --- 15.2 -----------------------------------------------------------------


def test_15_2_install_runs_in_background_and_reports_each_step(tmp_path: Path) -> None:
    from test_espacos import _lobby, _machine

    seen: list[dict] = []
    holder: dict[str, Installer] = {}

    def lines() -> Iterator[str]:
        yield "::passo python inicio Python 3.11 ou mais novo"
        seen.append(holder["installer"].view())
        yield "::passo python ok Python 3.12.3 em /usr/bin/python3"
        yield "Collecting cursor-sdk==1.5.3"
        yield "::passo pacote inicio workspace-agent e cursor-sdk no .venv"
        yield "::passo pacote feito cursor-sdk 1.5.3 e esta cópia em modo editável."
        yield "::fim ok"

    installer, spawn, later = _installer(tmp_path, lines)
    holder["installer"] = installer
    lobby = _lobby(_machine(tmp_path), installer=installer)

    running = lobby.apply({"action": "installComputer"})
    assert running["desktop"]["install"]["state"] == "running"
    later.run()
    done = lobby.apply({"action": "load"})["desktop"]["install"]

    assert spawn.calls == [[str(INSTALAR), "--app"]]
    assert seen[0]["steps"][0]["state"] == "running"
    steps = {step["id"]: step for step in done["steps"]}
    assert steps["python"]["state"] == "skipped"
    assert steps["python"]["detail"] == "Python 3.12.3 em /usr/bin/python3"
    assert steps["pacote"]["state"] == "done"
    assert steps["atalho"]["state"] == "todo"
    assert done["output"] == ["Collecting cursor-sdk==1.5.3"]
    assert done["state"] == "done"
    assert done["result"] == DONE


def test_15_2_second_yes_does_not_start_another(tmp_path: Path) -> None:
    from test_espacos import _lobby, _machine

    installer, spawn, later = _installer(tmp_path, ["::fim ok"])
    lobby = _lobby(_machine(tmp_path), installer=installer)

    lobby.apply({"action": "installComputer"})
    lobby.apply({"action": "installComputer"})
    later.run()

    assert len(spawn.calls) == 1
    assert installer.view()["state"] == "done"
    assert installer.start() is True


def test_15_2_failure_names_the_step_and_what_to_do(tmp_path: Path) -> None:
    lines = [
        "::passo python ok Python 3.12.3",
        "::passo sistema inicio Pacotes do sistema",
        "Pede a senha de administrador para instalar: libkrb5-dev",
        "::passo sistema falhou Os pacotes libkrb5-dev não foram instalados. Instale com: sudo apt install libkrb5-dev",
        "::fim falhou sistema",
    ]
    installer, _spawn, later = _installer(tmp_path, lines)
    installer.start()
    later.run()
    view = installer.view()

    steps = {step["id"]: step for step in view["steps"]}
    assert view["state"] == "failed"
    assert view["failedStep"] == "sistema"
    assert steps["sistema"]["state"] == "failed"
    assert steps["venv"]["state"] == "todo"
    assert "Pacotes do sistema" in view["result"]
    assert "Instale com: sudo apt install libkrb5-dev" in view["result"]
    assert str(tmp_path / "instalar.log") in view["result"]


def test_15_2_install_output_and_log_hide_secrets(tmp_path: Path) -> None:
    leaked = [
        "chave crsr_abcdef123456",
        "segredo wsa_Zm9vYmFyYmF6",
        "Authorization: Bearer tok-123456",
        f"túnel {PUBLIC}/runs",
        "token ghp_abcdefghijkl e glpat-abcdefgh",
        "valor-literal-escondido-9",
    ]
    installer, _spawn, later = _installer(
        tmp_path,
        [*leaked, "::passo python falhou crsr_abcdef123456 no passo", "::fim falhou python"],
        hidden=["valor-literal-escondido-9"],
    )
    installer.start()
    later.run()
    shown = json.dumps(installer.view(), ensure_ascii=False)
    logged = (tmp_path / "instalar.log").read_text(encoding="utf-8")

    for text in (shown, logged):
        for secret in ("crsr_abcdef123456", "wsa_Zm9vYmFyYmF6", "tok-123456", "casa.trycloudflare.com", "ghp_abcdefghijkl", "glpat-abcdefgh", "valor-literal-escondido-9"):
            assert secret not in text
        assert "***" in text


# --- 15.3 -----------------------------------------------------------------


def test_15_3_script_and_runtime_list_the_same_steps() -> None:
    listed = subprocess.run(["bash", str(INSTALAR), "--lista"], capture_output=True, text=True, check=True).stdout

    rows = [line.split("\t") for line in listed.strip().splitlines()]
    assert [(key, admin == "1", label) for key, admin, label in rows] == list(STEPS)


def _package_root(tmp_path: Path, *, cursor: str = "1.5.3") -> tuple[Path, Path, Path]:
    """Uma cópia falsa: scripts/instalar, pyproject.toml e um .venv/bin/python que só finge o pip e as distribuições."""
    import sys

    root = tmp_path / "copy"
    (root / "scripts").mkdir(parents=True)
    shutil.copy(INSTALAR, root / "scripts" / "instalar")
    (root / "pyproject.toml").write_text(
        'dependencies = ["cursor-sdk==1.5.3"]\n', encoding="utf-8"
    )
    (root / "src" / "workspace_agent").mkdir(parents=True)
    (root / "src" / "workspace_agent" / "__init__.py").write_text("", encoding="utf-8")
    site = tmp_path / "site"
    info = site / f"cursor_sdk-{cursor}.dist-info"
    info.mkdir(parents=True)
    (info / "METADATA").write_text(f"Metadata-Version: 2.1\nName: cursor-sdk\nVersion: {cursor}\n", encoding="utf-8")
    pip_log = tmp_path / "pip.log"
    _exe(
        root / ".venv" / "bin" / "python",
        f"#!{sys.executable}\n"
        "import sys\n"
        # Isola do site-packages real: o teste não pode depender do que está instalado nesta máquina.
        "sys.path[:] = [p for p in sys.path if 'site-packages' not in p and 'dist-packages' not in p]\n"
        f"sys.path[:0] = [{str(site)!r}, {str(root / 'src')!r}]\n"
        "a = sys.argv[1:]\n"
        "if a[:1] == ['-I']:\n"
        "    a = a[1:]\n"
        "if a[:1] == ['-c']:\n"
        "    sys.argv = ['-c'] + a[2:]\n"
        "    exec(compile(a[1], '<check>', 'exec'))\n"
        "elif a[:2] == ['-m', 'pip']:\n"
        f"    open({str(pip_log)!r}, 'a').write(' '.join(a) + '\\n')\n",
    )
    return root, root / "scripts" / "instalar", pip_log


def _package_env(tmp_path: Path) -> dict[str, str]:
    import os

    return {"PATH": os.environ["PATH"], "HOME": str(tmp_path / "home"), "XDG_DATA_HOME": str(tmp_path / "data")}


def test_instalar_confere_so_o_cursor_sdk(tmp_path: Path) -> None:
    _root, script, _pip = _package_root(tmp_path)
    ok = _script_at(script, _package_env(tmp_path), "--verificar", "--passos", "pacote")
    state, text = _marks(ok.stdout)["pacote"]
    assert state == "ok", ok.stdout
    assert "cursor-sdk 1.5.3" in text and "claude" not in text.lower()


def test_instalar_atualiza_maquina_ja_instalada(tmp_path: Path) -> None:
    _root, script, pip = _package_root(tmp_path, cursor="1.5.2")

    result = _script_at(script, _package_env(tmp_path), "--app", "--passos", "pacote")

    assert _marks(result.stdout)["pacote"][0] == "falhou"
    assert result.returncode != 0
    assert "install -e" in pip.read_text(encoding="utf-8")


def test_15_3_script_skips_what_is_done(tmp_path: Path) -> None:
    _root, env, calls = _code_oss(tmp_path)

    done = _script(env, "--verificar", "--passos", "code-oss,node,pnpm,dependencias,compilar,electron")
    marks = _marks(done.stdout)

    assert done.returncode == 0, done.stdout + done.stderr
    assert {key: word for key, (word, _text) in marks.items()} == {
        "code-oss": "ok",
        "node": "ok",
        "pnpm": "ok",
        "dependencias": "ok",
        "compilar": "ok",
        "electron": "ok",
    }
    assert "::fim ok" in done.stdout
    assert not calls.exists()
    assert not (tmp_path / "data" / "workspace-agent").exists()


def test_15_3_app_mode_does_not_compile_under_the_window(tmp_path: Path) -> None:
    root, env, calls = _code_oss(tmp_path, built=False)

    app = _script(env, "--app", "--passos", "compilar")

    assert app.returncode == 1
    assert _marks(app.stdout)["compilar"] == ("falhou", "Feche o workspace-agent e corra scripts/instalar no terminal.")
    assert "::fim falhou compilar" in app.stdout
    assert not calls.exists()
    assert not (root / "out" / "main.js").exists()

    terminal = _script(env, "--passos", "compilar")

    assert terminal.returncode == 0, terminal.stdout + terminal.stderr
    assert _marks(terminal.stdout)["compilar"][0] == "feito"
    assert calls.read_text(encoding="utf-8").splitlines() == ["pnpm run compile"]


def test_15_3_script_finds_node_in_nvm_dir_without_path(tmp_path: Path) -> None:
    _root, env, _calls = _code_oss(tmp_path)
    assert shutil.which("node", path=env["PATH"]) is None

    found = _script(env, "--verificar", "--passos", "node")

    word, text = _marks(found.stdout)["node"]
    assert word == "ok"
    assert text == f"Node v99.0.0 em {tmp_path / 'nvm' / 'versions' / 'node' / 'v99.0.0' / 'bin'}."


# --- 15.4 -----------------------------------------------------------------


def test_15_4_window_launches_built_electron_without_node(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    root = tmp_path / "code-oss"
    electron = _exe(root / ".build" / "electron" / "code-oss", "#!/bin/sh\nexit 0\n")
    monkeypatch.setenv("ELECTRON_RUN_AS_NODE", "1")
    monkeypatch.setenv("WORKSPACE_AGENT_CODE_OSS", str(root))
    calls: list[tuple[list[str], dict]] = []

    def launch(args: list[str], **kwargs: object) -> str:
        calls.append((list(args), kwargs))
        return "janela"

    opened, editor = window.open_window(
        launch=launch,
        which=lambda _name: "/usr/bin/code-oss",
        profile_dir=tmp_path / "perfil",
        folder=str(tmp_path),
        sandbox=lambda _electron: True,
    )

    args, kwargs = calls[0]
    assert (opened, editor) == (True, "janela")
    assert args[:4] == [str(electron), ".", "--disable-extension=vscode.vscode-api-tests", "--force-user-env"]
    assert "--no-sandbox" not in args
    assert "--wait" in args
    assert f"--user-data-dir={tmp_path / 'perfil'}" in args
    assert any(arg.startswith("--extensionDevelopmentPath=") for arg in args)
    assert args[-1] == str(tmp_path)
    assert kwargs["cwd"] == str(root)
    env = kwargs["env"]
    for key, value in window.DEV_ENV.items():
        assert env[key] == value
    assert env["WORKSPACE_AGENT_ICON"] == str(shortcut.repo_icon())
    assert "ELECTRON_RUN_AS_NODE" not in env


def _official(tmp_path: Path) -> tuple[Path, Path, dict[str, str]]:
    """Um VS Code oficial falso e uma cópia do projeto com uma mudança e um arquivo novo sobre ele."""
    source = tmp_path / "oficial"
    git = ["git", "-C", str(source), "-c", "user.name=t", "-c", "user.email=t@t"]
    subprocess.run(["git", "init", "-q", str(source)], check=True)
    (source / "product.json").write_text("nome\n", encoding="utf-8")
    subprocess.run([*git, "add", "product.json"], check=True)
    subprocess.run([*git, "commit", "-q", "-m", "x"], check=True)
    subprocess.run([*git, "tag", "1.0.0"], check=True)
    commit = subprocess.run([*git, "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
    root = tmp_path / "copia"
    (root / "scripts").mkdir(parents=True)
    for name in ("instalar", "editor"):
        shutil.copy2(ROOT / "scripts" / name, root / "scripts" / name)
    (root / "editor" / "mudancas").mkdir(parents=True)
    (root / "editor" / "novos").mkdir()
    (root / "editor" / "VERSAO").write_text(f"1.0.0 {commit}\n", encoding="utf-8")
    (root / "editor" / "mudancas" / "1.patch").write_text(
        "--- a/product.json\n+++ b/product.json\n@@ -1 +1 @@\n-nome\n+workspace-agent\n", encoding="utf-8"
    )
    (root / "editor" / "novos" / "casca.ts").write_text("um\n", encoding="utf-8")
    env = {
        "PATH": "/usr/bin:/bin",
        "HOME": str(tmp_path / "home"),
        "LANG": "C.UTF-8",
        "WORKSPACE_AGENT_CODE_OSS": str(tmp_path / "code-oss"),
        "WORKSPACE_AGENT_VSCODE_URL": source.as_uri(),
    }
    return root, tmp_path / "code-oss", env


def test_editor_comes_from_the_official_version_with_our_changes(tmp_path: Path) -> None:
    root, editor, env = _official(tmp_path)
    script = root / "scripts" / "instalar"

    done = _script_at(script, env, "--passos", "code-oss")

    assert _marks(done.stdout)["code-oss"][0] == "feito", done.stderr
    assert (editor / "product.json").read_text(encoding="utf-8") == "workspace-agent\n"
    assert (editor / "casca.ts").read_text(encoding="utf-8") == "um\n"
    assert not (tmp_path / "code-oss.parcial").exists()
    assert _marks(_script_at(script, env, "--passos", "code-oss").stdout)["code-oss"][0] == "ok"


def test_editor_is_rebuilt_when_our_changes_change(tmp_path: Path) -> None:
    root, editor, env = _official(tmp_path)
    script = root / "scripts" / "instalar"
    _script_at(script, env, "--passos", "code-oss")
    mark = subprocess.run([root / "scripts" / "editor", "marca"], capture_output=True, text=True, check=True).stdout
    (editor / "out").mkdir()
    (editor / "out" / "main.js").write_text("x\n", encoding="utf-8")
    (editor / ".build" / "workspace-agent").mkdir(parents=True)
    (editor / ".build" / "workspace-agent" / "compilar").write_text(mark, encoding="utf-8")
    (editor / ".git" / "info" / "exclude").write_text("out\n.build\n", encoding="utf-8")
    assert _marks(_script_at(script, env, "--verificar", "--passos", "compilar").stdout)["compilar"][0] == "ok"
    (root / "editor" / "novos" / "casca.ts").write_text("dois\n", encoding="utf-8")

    assert _marks(_script_at(script, env, "--app", "--passos", "code-oss").stdout)["code-oss"][0] == "falhou"
    assert (editor / "casca.ts").read_text(encoding="utf-8") == "um\n"
    assert _marks(_script_at(script, env, "--passos", "code-oss").stdout)["code-oss"][0] == "feito"

    assert (editor / "casca.ts").read_text(encoding="utf-8") == "dois\n"
    assert _marks(_script_at(script, env, "--verificar", "--passos", "compilar").stdout)["compilar"][0] == "falta"


def test_old_editor_is_used_until_the_new_one_is_ready(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    root = tmp_path / "projeto"
    monkeypatch.delenv("WORKSPACE_AGENT_CODE_OSS", raising=False)
    monkeypatch.setattr(window, "__file__", str(root / "src" / "workspace_agent" / "desktop" / "window.py"))
    assert window.default_code_oss() == root / ".editor"

    _exe(tmp_path / "code-oss" / ".build" / "electron" / "code-oss", "#!/bin/sh\n")
    (root / ".editor" / "out").mkdir(parents=True)
    assert window.default_code_oss() == tmp_path / "code-oss"

    _exe(root / ".editor" / ".build" / "electron" / "code-oss", "#!/bin/sh\n")
    assert window.default_code_oss() == root / ".editor"


def test_editor_with_unsaved_work_is_not_touched(tmp_path: Path) -> None:
    root, editor, env = _official(tmp_path)
    script = root / "scripts" / "instalar"
    _script_at(script, env, "--passos", "code-oss")
    (editor / "casca.ts").write_text("trabalho\n", encoding="utf-8")
    (root / "editor" / "novos" / "casca.ts").write_text("dois\n", encoding="utf-8")

    done = _script_at(script, env, "--passos", "code-oss")

    assert _marks(done.stdout)["code-oss"][0] == "falhou"
    assert (editor / "casca.ts").read_text(encoding="utf-8") == "trabalho\n"


@pytest.mark.parametrize("status, expected", [(0, False), (1, True)])
def test_sandbox_only_turned_off_when_electron_cannot_use_it(tmp_path: Path, status: int, expected: bool) -> None:
    root = tmp_path / "code-oss"
    _exe(root / ".build" / "electron" / "code-oss", f"#!/bin/sh\nexit {status}\n")
    calls: list[list[str]] = []

    window.open_window(
        launch=lambda args, **_kwargs: calls.append(list(args)),
        which=lambda _name: None,
        profile_dir=tmp_path / "perfil",
        code_oss=root,
    )

    assert ("--no-sandbox" in calls[0]) is expected


def test_sandbox_step_asks_only_when_the_system_restricts(tmp_path: Path) -> None:
    root, env, _calls = _code_oss(tmp_path)
    lock, profile = tmp_path / "trava", tmp_path / "perfil-apparmor"
    env |= {"WORKSPACE_AGENT_USERNS_LOCK": str(lock), "WORKSPACE_AGENT_APPARMOR": str(profile)}
    _exe(tmp_path / "admin" / "apparmor_parser", "#!/bin/sh\nexit 0\n")
    _exe(tmp_path / "admin" / "pkexec", '#!/bin/sh\nexec "$@"\n')
    env["PATH"] = f"{tmp_path / 'admin'}:{env['PATH']}"

    assert _marks(_script(env, "--verificar", "--passos", "sandbox").stdout)["sandbox"][0] == "ok"
    lock.write_text("1\n", encoding="utf-8")
    assert _marks(_script(env, "--verificar", "--passos", "sandbox").stdout)["sandbox"][0] == "falta"
    assert not profile.exists()
    assert _marks(_script(env, "--passos", "sandbox").stdout)["sandbox"][0] == "feito"
    text = profile.read_text(encoding="utf-8")
    assert f'"{root / ".build" / "electron" / "code-oss"}"' in text and "userns," in text
    assert _marks(_script(env, "--verificar", "--passos", "sandbox").stdout)["sandbox"][0] == "ok"


def test_15_4_window_falls_back_to_code_oss_on_path(tmp_path: Path) -> None:
    calls: list[tuple[list[str], dict]] = []

    def launch(args: list[str], **kwargs: object) -> None:
        calls.append((list(args), kwargs))

    opened, _editor = window.open_window(
        launch=launch,
        which=lambda name: "/usr/bin/code-oss" if name == "code-oss" else None,
        profile_dir=tmp_path / "perfil",
        code_oss=tmp_path / "sem-build",
    )

    assert opened is True
    assert calls[0][0][0] == "/usr/bin/code-oss"
    assert calls[0][0][1] == "--wait"
    assert calls[0][1] == {}
    assert window.open_window(launch=launch, which=lambda _name: None, profile_dir=tmp_path / "p", code_oss=tmp_path / "x") == (False, None)


def test_15_4_main_exits_with_error_without_window(monkeypatch: pytest.MonkeyPatch) -> None:
    from workspace_agent import __main__ as entry
    from workspace_agent import application
    from workspace_agent.core.journal import Journal

    class _Running:
        window_open = False
        window_refusal = ""
        editor = None

        def __init__(self) -> None:
            self.listener = type("L", (), {"journal": Journal(), "on_close": None})()

    app = type("A", (), {"running": _Running(), "minimized": False})()
    closed: list[object] = []
    monkeypatch.delenv("WORKSPACE_AGENT_JOINED", raising=False)
    monkeypatch.setattr(application, "open_application", lambda **_kwargs: app)
    monkeypatch.setattr(application, "close_application", closed.append)

    with pytest.raises(SystemExit) as ended:
        entry.main(["--espaco", "workspace-acme"])

    assert ended.value.code == 1
    assert closed == [app]
    assert "A janela não abriu" in app.running.listener.journal.entries()[0].text

    class _Editor:
        def __init__(self, code: int | None) -> None:
            self.code = code

        def poll(self) -> int | None:
            return self.code

    assert entry.window_failed(_Editor(1)) is True
    assert entry.window_failed(_Editor(0)) is False
    assert entry.window_failed(_Editor(-15)) is False
    assert entry.window_failed(_Editor(None)) is False
    assert entry.window_failed(None) is False


def _launcher_copy(tmp_path: Path, python: str | None) -> tuple[Path, dict[str, str], Path]:
    repo = tmp_path / "repo"
    (repo / "scripts").mkdir(parents=True)
    shutil.copy2(LAUNCHER, repo / "scripts" / "abrir-janela")
    if python is not None:
        _exe(repo / ".venv" / "bin" / "python", python)
    fake = tmp_path / "bin"
    notes = tmp_path / "notify.log"
    _exe(fake / "notify-send", f'#!/bin/sh\necho "$*" >> "{notes}"\n')
    _exe(fake / "ss", "#!/bin/sh\nexit 0\n")
    env = {"PATH": f"{fake}:/usr/bin:/bin", "HOME": str(tmp_path / "home"), "XDG_DATA_HOME": str(tmp_path / "data"), "LANG": "C.UTF-8"}
    return repo, env, notes


def test_15_4_launcher_logs_without_secrets_and_notifies(tmp_path: Path) -> None:
    leaking = (
        "#!/bin/sh\n"
        "echo 'chave crsr_abcdef123456 segredo wsa_Zm9vYmFy credencial wsi_abcdef123456'\n"
        f"echo 'Authorization: Bearer tok-123456 {PUBLIC}/x'\n"
        "echo 'erro: node: command not found' >&2\n"
        "exit 1\n"
    )
    repo, env, notes = _launcher_copy(tmp_path, leaking)
    log = tmp_path / "data" / "workspace-agent" / "abrir-inicio.log"

    failed = subprocess.run([str(repo / "scripts" / "abrir-janela")], env=env, capture_output=True, text=True, timeout=30)

    text = log.read_text(encoding="utf-8")
    assert failed.returncode == 1
    for secret in ("crsr_abcdef123456", "wsa_Zm9vYmFy", "wsi_abcdef123456", "tok-123456", "casa.trycloudflare.com"):
        assert secret not in text
    assert "crsr_***" in text and "Bearer ***" in text
    assert "node: command not found" in text
    assert "A janela do Início do workspace-agent não abriu" in text
    assert str(log) in notes.read_text(encoding="utf-8")
    assert stat.S_IMODE(log.stat().st_mode) == 0o600

    ok_repo, ok_env, ok_notes = _launcher_copy(tmp_path / "ok", "#!/bin/sh\necho janela\nexit 0\n")
    closed = subprocess.run([str(ok_repo / "scripts" / "abrir-janela")], env=ok_env, capture_output=True, text=True, timeout=30)
    assert closed.returncode == 0
    assert not ok_notes.exists()

    bare_repo, bare_env, bare_notes = _launcher_copy(tmp_path / "sem-venv", None)
    missing = subprocess.run([str(bare_repo / "scripts" / "abrir-janela")], env=bare_env, capture_output=True, text=True, timeout=30)
    assert missing.returncode == 1
    assert "Corra scripts/instalar" in bare_notes.read_text(encoding="utf-8")


# --- 15.5 -----------------------------------------------------------------


def test_15_5_shortcut_writes_desktop_and_menu_trusted(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    trusted: set[str] = set()

    def run(command: list[str], **_kwargs: object) -> subprocess.CompletedProcess[str]:
        if command[:2] == ["gio", "set"]:
            trusted.add(command[4])
            return subprocess.CompletedProcess(command, 0, "", "")
        if command[:2] == ["gio", "info"]:
            value = "true" if command[-1] in trusted else "false"
            return subprocess.CompletedProcess(command, 0, f"atributos:\n  metadata::trusted: {value}\n", "")
        raise AssertionError(command)

    desktop = tmp_path / "Mesa"
    monkeypatch.setattr(shortcut.subprocess, "run", run)
    monkeypatch.setenv("WORKSPACE_AGENT_DESKTOP", str(desktop))
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "share"))
    menu = tmp_path / "share" / "applications"

    assert shortcut.main(["--verificar"]) == 1
    assert shortcut.main([]) == 0
    assert shortcut.main(["--verificar"]) == 0

    for folder in (desktop, menu):
        entry = folder / "workspace-agent.desktop"
        text = entry.read_text(encoding="utf-8")
        assert f"Exec={shortcut.repo_script()}" in text
        assert "Terminal=false" in text
        assert str(entry) in trusted
    (menu / "workspace-agent.desktop").write_text("[Desktop Entry]\n", encoding="utf-8")
    assert shortcut.main(["--verificar"]) == 1


# --- 15.6 -----------------------------------------------------------------


def test_15_6_app_tab_turns_tunnel_off_and_keeps_home(tmp_path: Path) -> None:
    from test_guia import _guide
    from workspace_agent.machine.guide import GuideLink

    # O túnel e a escuta da casa são do guia: o Início pede, pela porta de controle dele.
    fake = _Fake(PUBLIC)
    guide = _guide(tmp_path, opener=fake.open, lan=lambda: "10.1.2.3")
    link = GuideLink(guide.root)
    try:
        on = link.act({"action": "tunnelOn"})
        off = link.act({"action": "tunnelOff"})
        again = link.act({"action": "tunnelOff"})
        secret = guide.phone.secret or ""
        home_status, _ = _request(guide.home.host, guide.home.port, "GET", "/casa", headers=f"Authorization: Bearer {secret}\r\n")
    finally:
        guide.stop()

    assert on["tunnel"] == "on"
    assert off["tunnel"] == "off"
    assert off["tunnelDown"] is False
    assert off["toast"] == {"text": "Túnel desligado. A escuta da casa continua.", "error": False}
    assert again["toast"] is None
    assert fake.closed == 1
    assert home_status == 404


# --- 15.7 -----------------------------------------------------------------


def test_15_7_install_without_check_downloads_nothing(tmp_path: Path) -> None:
    from test_guia import _guide
    from workspace_agent.machine.guide import GuideLink

    calls: list[str] = []
    guide = _guide(tmp_path, opener=_Fake(None).open, lan=lambda: "10.1.2.3", locate=lambda: "/opt/cloudflared", install=lambda: calls.append("baixou"))
    link = GuideLink(guide.root)
    try:
        link.act({"action": "tunnelInstall"})
        unknown = link.document()["cloudflared"]
        link.act({"action": "tunnelCheck"})
        link.act({"action": "tunnelInstall"})
        present = link.document()["cloudflared"]
    finally:
        guide.stop()

    assert unknown == "unknown"
    assert calls == []
    assert present == "present"


# --- 15.8 -----------------------------------------------------------------

OLD_GET = ("/retirar?nome=x", "/logs", "/logs/novos?depois=0", "/chave", "/celular", "/tunel", "/base.css", "/pulso")
OLD_POST = (
    "/pastas/escolher",
    "/pastas",
    "/pastas/retirar",
    "/chave",
    "/chave/apagar",
    "/celular/gerar",
    "/tunel/ligar",
    "/tunel/desligar",
    "/chave/modelo",
    "/chave/modelos",
    "/atalho",
    "/tunel/instalar",
    "/pulso",
)


def _up(tmp_path: Path):
    from conftest import space_args

    return start(
        launch=lambda _args: None,
        which=lambda _name: None,
        profile_dir=tmp_path / "profile",
        pick=lambda: None,
        key_path=tmp_path / "platform-key.json",
        phone_path=tmp_path / "phone-secret.json",
        **space_args(tmp_path),
    )


def test_15_8_old_page_routes_answer_404(tmp_path: Path) -> None:
    fake = _Fake(PUBLIC)
    running = _up(tmp_path)
    try:
        host, port = running.listener.host, running.listener.port
        got = {path: _request(host, port, "GET", path)[0] for path in OLD_GET}
        posted = {path: _request(host, port, "POST", path, b"nome=x")[0] for path in OLD_POST}
        secret_before = running.listener.phone.secret
    finally:
        stop(running)

    assert set(got.values()) == {404}
    assert set(posted.values()) == {404}
    assert fake.calls == []
    assert running.listener.phone.secret == secret_before
    assert not (tmp_path / "folders.json").exists()


def test_15_8_window_routes_still_answer(tmp_path: Path) -> None:
    from workspace_agent.space import http

    running = _up(tmp_path)
    closed: list[bool] = []
    running.listener.on_close = lambda: closed.append(True)
    try:
        host, port = running.listener.host, running.listener.port
        settings = _request(host, port, "GET", "/editor/configuracoes")
        logs = _request(host, port, "GET", "/editor/logs")
        back = _request(host, port, "GET", "/mcp/retorno?state=x&code=y")
        root = _request(host, port, "GET", "/")
        close = _request(host, port, "POST", "/aplicativo/fechar")
    finally:
        stop(running)

    assert settings[0] == 200 and "desktop" in json.loads(settings[1])
    assert logs[0] == 200 and json.loads(logs[1])["title"] == "Logs"
    assert back[0] == 200 and "O login não terminou." in back[1]
    assert root[0] == 200 and "A janela é o editor." in root[1]
    assert close[0] == 204 and closed == [True]
    for name in ("render_page", "render_key_page", "render_phone_page", "render_tunnel_page", "render_shortcut", "render_settings", "render_logs", "logs_after", "design_stylesheet"):
        assert not hasattr(http, name)
    for name in ("_view", "window_left", "note_pulse", "shortcut_notice"):
        assert not hasattr(running.listener, name)


# --- 15.9 -----------------------------------------------------------------


