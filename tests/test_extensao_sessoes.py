"""Cenários de `claude-extensao`, tasks 4.1 e 4.2: o celular lê as sessões da extensão do Claude, só leitura.

Só amostras sintéticas no formato descrito em `alteracoes.md` (spike 1.1), com valores falsos: nenhuma conversa
real, nenhuma chave real. Tudo em `tmp_path`, sem rede, sem SDK, sem socket. Os cenários de `GET /conversas` e
`GET /runs/<ext-id>/<id>` pelo guia e pelo runtime (HTTP, Logs, `journal`) ficam com a task 5.2: aqui se prova o
leitor (`list_sessions`, `read_thread`, `session_lines`, `scrub`), que é o que essas rotas vão chamar.
"""

from __future__ import annotations

import builtins
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from workspace_agent.claude import extension_sessions
from workspace_agent.claude.extension_account import config_dir_of, create_account_dir
from workspace_agent.claude.extension_sessions import (
    MAX_SESSIONS,
    REDACTED,
    UNRECOGNIZED,
    encode_project_dir,
    list_sessions,
    read_thread,
    scrub,
    session_lines,
)

ROOT = "/espaco/plano"
OTHER_ROOT = "/espaco/outro-projeto"
FAKE_ANTHROPIC = "sk-ant-api03-chave-de-mentira-123456"
FAKE_BEARER = "Bearer tokenfalso1234567890"


@pytest.fixture(autouse=True)
def _no_network(monkeypatch: pytest.MonkeyPatch) -> None:
    def refused(*_args: object, **_kwargs: object) -> object:
        raise AssertionError("o leitor de sessões não usa a rede")

    monkeypatch.setattr("urllib.request.urlopen", refused)


# --- amostras sintéticas (formato do spike 1.1) -------------------------------------------------------------


def _user(text: object, **extra: object) -> dict[str, object]:
    return {"type": "user", "uuid": "u", "sessionId": "s", "isSidechain": False, "message": {"role": "user", "content": text}, **extra}


def _assistant(block: dict[str, object], **extra: object) -> dict[str, object]:
    return {"type": "assistant", "uuid": "a", "sessionId": "s", "message": {"role": "assistant", "content": [block]}, **extra}


def _say(text: str) -> dict[str, object]:
    return _assistant({"type": "text", "text": text})


def _use(use_id: str, name: str, tool_input: dict[str, object] | None = None) -> dict[str, object]:
    return _assistant({"type": "tool_use", "id": use_id, "name": name, "input": tool_input or {}, "caller": {"type": "direct"}})


def _result(use_id: str, content: object, error: bool | None = None) -> dict[str, object]:
    block: dict[str, object] = {"type": "tool_result", "tool_use_id": use_id, "content": content}
    if error is not None:
        block["is_error"] = error
    return _user([block])


def _write(folder: Path, session_id: str, records: list[object], raw_lines: list[str] | None = None) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{session_id}.jsonl"
    lines = raw_lines if raw_lines is not None else [json.dumps(record) for record in records]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def _project(config: Path, root: str = ROOT) -> Path:
    return config / "projects" / encode_project_dir(root)


def _config(tmp_path: Path, name: str = "conta") -> Path:
    config = tmp_path / name
    config.mkdir(parents=True, exist_ok=True)
    return config


def _kinds(lines: list) -> list[tuple[str, str]]:
    return [(line.kind, line.text) for line in lines]


# --- encode_project_dir --------------------------------------------------------------------------------------


def test_extensao_codifica_a_pasta_do_projeto() -> None:
    # Regra do spike 1.1: todo caractere fora de [A-Za-z0-9] vira «-», sem colapsar (confirmada para «/» e «-»).
    assert encode_project_dir("/home/ana/proj-um") == "-home-ana-proj-um"
    assert encode_project_dir("/a//b") == "-a--b"
    # `.` e `_` seguem a regra por padrão (não apareceram no spike): a incerteza está anotada no módulo.
    assert encode_project_dir("/a/b.c_d") == "-a-b-c-d"
    assert "incerto" in (extension_sessions.encode_project_dir.__doc__ or "").lower()


# --- 4.1: o fio -----------------------------------------------------------------------------------------------


def test_extensao_le_o_fio_da_sessao(tmp_path: Path) -> None:
    records = [
        {"type": "queue-operation", "operation": "enqueue", "content": "texto de prompt fora do fio"},
        _user("Qual é o plano de hoje?"),
        _assistant({"type": "thinking", "thinking": "Pensando no plano.", "signature": "assinatura-falsa"}),
        _say("Vou ler o arquivo."),
        _use("t1", "Read", {"file_path": "/segredo/caminho/entrada.txt"}),
        _result("t1", "CONTEUDO-DA-SAIDA-DA-FERRAMENTA", error=False),
        _say("Pronto."),
        _user([{"type": "text", "text": "Veja a imagem"}, {"type": "image", "source": {"type": "base64", "data": "AAAA"}}]),
        {"type": "attachment", "attachment": {"text": "ANEXO-FORA-DO-FIO"}},
        {"type": "ai-title", "aiTitle": "Titulo"},
    ]
    lines = session_lines(records)
    assert [(line.kind, line.text, line.name, line.state) for line in lines] == [
        ("user", "Qual é o plano de hoje?", "", ""),
        ("thinking", "Pensando no plano.", "", ""),
        ("assistant", "Vou ler o arquivo.", "", ""),
        ("tool", "", "Read", "completed"),
        ("assistant", "Pronto.", "", ""),
        ("user", "Veja a imagem", "", ""),
    ]
    # Entrada e saída de ferramenta, anexo, imagem e fila de prompt nunca entram no fio.
    everything = json.dumps([(line.kind, line.text, line.name, line.state, line.extra) for line in lines])
    for banned in ("CONTEUDO-DA-SAIDA", "entrada.txt", "ANEXO-FORA", "AAAA", "fora do fio", "assinatura-falsa"):
        assert banned not in everything

    config = _config(tmp_path)
    _write(_project(config), "sessao-1", records)
    thread = read_thread(config, [ROOT], "sessao-1", ())
    assert thread is not None
    assert _kinds(thread) == _kinds(lines)


def test_extensao_le_ferramenta_com_erro() -> None:
    lines = session_lines(
        [
            _use("e1", "Bash", {"command": "falha"}),
            _result("e1", "SAIDA-COM-ERRO-QUE-NAO-ENTRA", error=True),
            _use("e2", "Edit"),
            _result("e2", "ok"),  # `is_error` ausente conta como sucesso
            _use("e3", "Grep"),  # sem resultado ainda: em andamento
        ]
    )
    assert [(line.name, line.state) for line in lines] == [("Bash", "error"), ("Edit", "completed"), ("Grep", "running")]
    assert "SAIDA-COM-ERRO" not in json.dumps([(line.text, line.extra) for line in lines])


def test_extensao_run_parada_nao_vira_mensagem() -> None:
    stopped = [_user([{"type": "text", "text": f"[Request interrupted by user{end}]"}]) for end in ("", " for tool use")]
    assert [line.text for line in session_lines([_user("conte até mil"), *stopped])] == ["conte até mil"]


def test_extensao_le_sessao_grande(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    config = _config(tmp_path)
    limit = 20 * 1024 * 1024
    assert extension_sessions.MAX_BYTES == limit
    filler = json.dumps({"type": "attachment", "attachment": {"text": "x" * 8000}})
    head = [json.dumps(_user("PERGUNTA-ANTIGA-FORA-DA-JANELA"))]
    count = limit // len(filler) + 20
    tail = [json.dumps(_say("RESPOSTA-FINAL-NA-JANELA"))]
    path = _write(_project(config), "grande", [], raw_lines=head + [filler] * count + tail)
    assert path.stat().st_size > limit

    reads: list[int] = []
    real_read = os.read

    def watching(descriptor: int, count: int) -> bytes:
        reads.append(count)
        return real_read(descriptor, count)

    monkeypatch.setattr(extension_sessions.os, "read", watching)
    thread = read_thread(config, [ROOT], "grande", ())
    assert thread is not None
    assert _kinds(thread) == [("assistant", "RESPOSTA-FINAL-NA-JANELA")]
    # Memória limitada: lê em pedaços, nunca o arquivo inteiro de uma vez, e no total só a janela.
    assert max(reads) <= 1024 * 1024


def test_extensao_le_sessao_grande_corta_numa_linha_inteira(tmp_path: Path) -> None:
    config = _config(tmp_path)
    lines = [json.dumps(_say(f"mensagem {index:03d}")) for index in range(50)]
    path = _write(_project(config), "corte", [], raw_lines=lines)
    size = len(lines[-1]) + 1
    # Janela que começa no meio da penúltima linha: só a última, inteira.
    thread = read_thread(config, [ROOT], "corte", (), max_bytes=size + 10)
    assert thread is not None and _kinds(thread) == [("assistant", "mensagem 049")]
    # Janela que começa exatamente numa quebra de linha: a última linha inteira, sem perder nada.
    exact = read_thread(config, [ROOT], "corte", (), max_bytes=size)
    assert exact is not None and _kinds(exact) == [("assistant", "mensagem 049")]
    # Janela maior que o arquivo: tudo.
    everything = read_thread(config, [ROOT], "corte", (), max_bytes=path.stat().st_size)
    assert everything is not None and len(everything) == 50


def test_extensao_tolera_linha_quebrada_no_meio(tmp_path: Path) -> None:
    config = _config(tmp_path)
    good_a = json.dumps(_user("primeira"))
    broken = json.dumps(_say("truncada"))[:25]
    good_b = json.dumps(_say("segunda"))
    _write(_project(config), "quebrada", [], raw_lines=[good_a, broken, good_b])
    thread = read_thread(config, [ROOT], "quebrada", ())
    assert thread is not None
    assert _kinds(thread) == [("user", "primeira"), ("assistant", "segunda")]


def test_extensao_tolera_tipo_e_campo_desconhecidos() -> None:
    lines = session_lines(
        [
            {"type": "tipo-inventado-pela-atualizacao", "payload": {"text": "NAO-APARECE"}},
            _user("mensagem válida", novoCampo={"a": 1}, outroCampoNovo=[1, 2]),
            _say("resposta com campo novo"),
            _assistant({"type": "bloco-novo", "text": "NAO-APARECE-BLOCO"}),
            _assistant({"type": "text", "text": "subagente fora do fio"}, isSidechain=True),
            _user("fala de subagente", isSidechain=True),
            _user("resumo interno", isMeta=True),
            _user("compactado", isCompactSummary=True),
            _user("só na transcrição", isVisibleInTranscriptOnly=True),
            "texto solto",
            42,
            None,
        ]
    )
    assert _kinds(lines) == [("user", "mensagem válida"), ("assistant", "resposta com campo novo")]


def test_extensao_tolera_atualizacao_que_muda_o_formato(tmp_path: Path) -> None:
    config = _config(tmp_path)
    folder = _project(config)
    known = [_user("pergunta"), _say("resposta")]
    _write(folder, "conhecida-1", known)
    _write(folder, "conhecida-2", known)
    # Formato «futuro» inventado: nenhum tipo, campo ou estrutura é o do spike.
    future = [
        {"kind": "turn", "speaker": "human", "body": "SEGREDO-DO-FORMATO-FUTURO"},
        {"kind": "turn", "speaker": "model", "body": {"parts": [{"txt": "NAO-APARECE"}]}},
        {"schema": 9, "events": [{"op": "say", "who": "ia", "what": "NAO-APARECE-TAMBEM"}]},
        {"type": "conversation_turn", "payload": {"role": "user", "content": "NAO-APARECE-3"}},
    ]
    _write(folder, "futura", future)

    listed = list_sessions(config, [ROOT])
    assert sorted(item.session_id for item in listed) == ["conhecida-1", "conhecida-2", "futura"]
    thread = read_thread(config, [ROOT], "futura", ())
    assert thread is not None
    assert [(line.kind, line.text) for line in thread] == [("assistant", UNRECOGNIZED)]
    assert UNRECOGNIZED == "Formato de sessão não reconhecido. Abra a conversa na extensão do Claude, no computador."
    for name in ("conhecida-1", "conhecida-2"):
        normal = read_thread(config, [ROOT], name, ())
        assert normal is not None and _kinds(normal) == [("user", "pergunta"), ("assistant", "resposta")]


def test_extensao_sessao_sem_registro_reconhecido(tmp_path: Path) -> None:
    config = _config(tmp_path)
    folder = _project(config)
    # Só linhas que não são JSON: nada reconhecido, mas há conteúdo.
    _write(folder, "lixo", [], raw_lines=["{nao e json", "[1, 2", "tambem nao"])
    thread = read_thread(config, [ROOT], "lixo", ())
    assert thread is not None and [(line.kind, line.text) for line in thread] == [("assistant", UNRECOGNIZED)]
    # Arquivo vazio: sessão sem nada ainda, não é «formato desconhecido».
    (folder / "vazia.jsonl").write_text("", encoding="utf-8")
    empty = read_thread(config, [ROOT], "vazia", ())
    assert empty == []
    # `user` sem `message` utilizável: o tipo é do formato, a estrutura não é.
    assert [(line.kind, line.text) for line in session_lines([{"type": "user", "mensagem": "x"}])] == [("assistant", UNRECOGNIZED)]
    # Só metadado conhecido: reconhecido, fio vazio.
    assert session_lines([{"type": "ai-title", "aiTitle": "T"}, {"type": "mode"}]) == []


def test_extensao_tolera_arquivo_ilegivel(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    config = _config(tmp_path)
    folder = _project(config)
    _write(folder, "boa", [_user("oi")])
    blocked = _write(folder, "ilegivel", [_user("CONTEUDO-DA-SESSAO-ILEGIVEL")])
    notes: list[str] = []
    blocked.chmod(0)
    try:
        if os.access(blocked, os.R_OK):  # executando como root: `chmod 000` não impede; força o erro
            real_open = os.open

            def refuse(path: object, *args: object, **kwargs: object) -> int:
                if str(path).endswith("ilegivel.jsonl"):
                    raise PermissionError(13, "negado")
                return real_open(path, *args, **kwargs)  # type: ignore[arg-type]

            monkeypatch.setattr(extension_sessions.os, "open", refuse)
        listed = list_sessions(config, [ROOT], note=notes.append)
        assert [item.session_id for item in listed] == ["boa"]
        assert read_thread(config, [ROOT], "ilegivel", (), note=notes.append) is None
    finally:
        blocked.chmod(0o600)
    assert notes
    joined = "\n".join(notes)
    assert str(tmp_path) not in joined and str(folder) not in joined
    assert "CONTEUDO-DA-SESSAO" not in joined
    assert "ilegivel" in joined  # só o id da sessão e o código do erro


def test_extensao_tolera_pasta_que_some_no_meio(tmp_path: Path) -> None:
    # Nada levanta: pasta ausente, conta ausente, id estranho.
    assert list_sessions(tmp_path / "nao-existe", [ROOT]) == []
    assert read_thread(tmp_path / "nao-existe", [ROOT], "x", ()) is None
    config = _config(tmp_path)
    assert list_sessions(config, []) == []
    assert read_thread(config, [ROOT], "../fora", ()) is None
    assert read_thread(config, [ROOT], "a/b", ()) is None
    assert read_thread(config, [ROOT], "", ()) is None


# --- 4.1: segredo ---------------------------------------------------------------------------------------------


PEM = "-----BEGIN PRIVATE KEY-----\nMIIFAKEFAKEFAKE\nOUTRALINHAFALSA\n-----END PRIVATE KEY-----"


def test_extensao_segredo_chave_colada_na_mensagem() -> None:
    known = ("crsr_ana_chave_123456", "wsa_segredo-do-celular-falso", "credencial-interna-falsa-99")
    text = (
        f"minha chave {FAKE_ANTHROPIC} e o cabeçalho {FAKE_BEARER}; ghp_abcdefghijklmnop123456 "
        f"e github_pat_11AAAAAAA0_fakefakefake e xoxb-123-456-fakefake; {PEM}; "
        f"cursor {known[0]}, celular {known[1]}, credencial {known[2]}."
    )
    lines = session_lines([_user(text), _say(text), _assistant({"type": "thinking", "thinking": text})], known)
    assert len(lines) == 3
    for line in lines:
        assert REDACTED in line.text
        for leak in (
            "sk-ant-",
            "tokenfalso",
            "ghp_abc",
            "github_pat_",
            "xoxb-",
            "MIIFAKE",
            "OUTRALINHAFALSA",
            "BEGIN PRIVATE",
            *known,
        ):
            assert leak not in line.text, leak
        # O resto do texto continua legível.
        assert "minha chave" in line.text and "credencial" in line.text


def test_extensao_scrub_puro() -> None:
    assert scrub("nada a esconder aqui") == "nada a esconder aqui"
    assert scrub("o Bearer of the news") == "o Bearer of the news"  # prosa não é credencial
    assert scrub("bearer abcdefgh12345") == REDACTED
    assert scrub("antes\n-----BEGIN RSA PRIVATE KEY-----\nXXXX sem fim") == f"antes\n{REDACTED}"
    # Segredo curto demais não vira regra (esconderia texto comum); o conhecido longo sim.
    assert scrub("abc def", ["abc"]) == "abc def"
    assert scrub("uso wsa_longo-falso-123 hoje", ["wsa_longo-falso-123", "", "wsa_longo"]) == f"uso {REDACTED} hoje"
    assert scrub(f"{FAKE_ANTHROPIC}{FAKE_ANTHROPIC}") == REDACTED


def test_extensao_segredo_token_na_saida_de_ferramenta(tmp_path: Path) -> None:
    token = "ghp_tokenfalsodasaida1234567890"
    records = [
        _use("b1", "Bash", {"command": f"echo {token}"}),
        _result("b1", f"saida com {token} e {FAKE_ANTHROPIC}"),
        _say("rodei"),
    ]
    lines = session_lines(records)
    dump = json.dumps([(line.kind, line.text, line.name, line.state, line.extra) for line in lines])
    assert token not in dump and "sk-ant-" not in dump and "saida com" not in dump and "echo" not in dump
    assert [(line.kind, line.name, line.state) for line in lines] == [("tool", "Bash", "completed"), ("assistant", "", "")]
    # O nome da ferramenta também passa pela limpeza.
    leaking = session_lines([_use("n1", f"ferramenta-{FAKE_ANTHROPIC}")])
    assert "sk-ant-" not in leaking[0].name

    config = _config(tmp_path)
    _write(_project(config), "tok", records)
    thread = read_thread(config, [ROOT], "tok", (token,))
    assert thread is not None
    assert token not in json.dumps([(line.text, line.name, line.extra) for line in thread])


# --- 4.2: o leitor de disco -----------------------------------------------------------------------------------


def test_extensao_celular_lista(tmp_path: Path) -> None:
    config = _config(tmp_path)
    folder = _project(config)
    _write(folder, "um", [_user("a")])
    _write(folder, "dois", [_user("b")])
    # `<id>/subagents/` e `<id>/tool-results/` do spike não são sessões.
    (folder / "um" / "subagents").mkdir(parents=True)
    (folder / "um" / "subagents" / "agente-1.jsonl").write_text(json.dumps(_user("subagente")) + "\n", encoding="utf-8")
    (folder / "um" / "tool-results").mkdir()
    (folder / "nota.txt").write_text("não é sessão", encoding="utf-8")
    listed = list_sessions(config, [ROOT])
    assert sorted(item.session_id for item in listed) == ["dois", "um"]


def test_extensao_celular_lista_mais_recentes_primeiro_e_no_maximo_200(tmp_path: Path) -> None:
    config = _config(tmp_path)
    folder = _project(config)
    for index in range(MAX_SESSIONS + 5):
        path = _write(folder, f"s{index:03d}", [_user("x")])
        os.utime(path, (1_000_000 + index, 1_000_000 + index))
    listed = list_sessions(config, [ROOT])
    assert len(listed) == MAX_SESSIONS == 200
    assert listed[0].session_id == f"s{MAX_SESSIONS + 4:03d}"
    assert "s000" not in {item.session_id for item in listed}
    assert len(list_sessions(config, [ROOT], limit=3)) == 3


def test_extensao_celular_junta_as_raizes_do_espaco(tmp_path: Path) -> None:
    config = _config(tmp_path)
    _write(_project(config, ROOT), "da-raiz-um", [_user("a")])
    _write(_project(config, OTHER_ROOT), "da-raiz-dois", [_user("b")])
    both = list_sessions(config, [ROOT, OTHER_ROOT, ROOT + "/"])
    assert sorted(item.session_id for item in both) == ["da-raiz-dois", "da-raiz-um"]
    thread = read_thread(config, [ROOT, OTHER_ROOT], "da-raiz-dois", ())
    assert thread is not None and _kinds(thread) == [("user", "b")]


def test_extensao_celular_pasta_de_outro_projeto(tmp_path: Path) -> None:
    config = _config(tmp_path)
    _write(_project(config, ROOT), "do-espaco", [_user("meu")])
    _write(_project(config, "/outro/diretorio"), "de-outro", [_user("NAO-E-DO-ESPACO")])
    # Prefixo parecido não é a mesma pasta: «-espaco-plano-extra» não é «-espaco-plano».
    _write(_project(config, ROOT + "-extra"), "parecida", [_user("NAO-E-DO-ESPACO")])
    assert [item.session_id for item in list_sessions(config, [ROOT])] == ["do-espaco"]
    assert read_thread(config, [ROOT], "de-outro", ()) is None
    assert read_thread(config, [ROOT], "parecida", ()) is None


def test_extensao_celular_leitor_usa_a_pasta_certa(tmp_path: Path) -> None:
    machine = tmp_path / "maquina"
    home = tmp_path / "home"
    machine.mkdir()
    own = create_account_dir(machine, "empresa-id")
    record = {"id": "empresa-id", "provider": "claude-extension", "configDir": "contas-claude/empresa-id"}
    default = {"id": "padrao", "provider": "claude-extension", "configDir": "default"}
    _write(_project(own), "da-empresa", [_user("empresa")])
    _write(_project(home / ".claude"), "do-padrao", [_user("padrao")])

    config = config_dir_of(machine, record, home)
    assert config == own
    assert [item.session_id for item in list_sessions(config, [ROOT])] == ["da-empresa"]
    assert read_thread(config, [ROOT], "do-padrao", ()) is None
    padrao = config_dir_of(machine, default, home)
    assert padrao == home / ".claude"
    assert [item.session_id for item in list_sessions(padrao, [ROOT])] == ["do-padrao"]
    assert read_thread(padrao, [ROOT], "da-empresa", ()) is None


def test_extensao_celular_link_simbolico(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    config = _config(tmp_path)
    folder = _project(config)
    _write(folder, "real", [_user("ok")])
    outside = tmp_path / "fora"
    outside.mkdir()
    target = outside / "alvo.jsonl"
    target.write_text(json.dumps(_user("CONTEUDO-DO-ALVO")) + "\n", encoding="utf-8")
    (folder / "atalho.jsonl").symlink_to(target)
    # Pasta do projeto que é link: o conteúdo do alvo não é lido.
    elsewhere = tmp_path / "outra-pasta"
    _write(elsewhere, "dentro-do-link", [_user("CONTEUDO-DA-PASTA-LINK")])
    (config / "projects" / encode_project_dir(OTHER_ROOT)).symlink_to(elsewhere, target_is_directory=True)

    opened: list[str] = []
    real_open = os.open

    def watching(path: object, *args: object, **kwargs: object) -> int:
        opened.append(str(path))
        return real_open(path, *args, **kwargs)  # type: ignore[arg-type]

    monkeypatch.setattr(extension_sessions.os, "open", watching)
    assert [item.session_id for item in list_sessions(config, [ROOT, OTHER_ROOT])] == ["real"]
    assert read_thread(config, [ROOT], "atalho", ()) is None
    assert read_thread(config, [OTHER_ROOT], "dentro-do-link", ()) is None
    assert not any(path.endswith(("atalho.jsonl", "alvo.jsonl", "dentro-do-link.jsonl")) for path in opened)


def test_extensao_celular_pasta_projects_que_e_link(tmp_path: Path) -> None:
    config = _config(tmp_path)
    other_account = _config(tmp_path, "outra-conta")
    _write(_project(other_account), "de-outra-conta", [_user("OUTRA-CONTA")])
    (config / "projects").symlink_to(other_account / "projects", target_is_directory=True)
    assert list_sessions(config, [ROOT]) == []
    assert read_thread(config, [ROOT], "de-outra-conta", ()) is None


def test_extensao_credencial_nada_escrito_nas_pastas_das_contas(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    machine = tmp_path / "maquina"
    home = tmp_path / "home"
    machine.mkdir()
    default = home / ".claude"
    own = create_account_dir(machine, "empresa-id")
    for config, name in ((default, "padrao"), (own, "empresa")):
        _write(_project(config), name, [_user("oi"), _use("t", "Read"), _result("t", "x"), _say("ok")])
        _write(_project(config), name + "-quebrada", [], raw_lines=["{", json.dumps(_say("fim"))])
        (_project(config) / name / "subagents").mkdir(parents=True)

    def tree(base: Path) -> dict[str, tuple[int, int, int]]:
        found: dict[str, tuple[int, int, int]] = {}
        for item in [base, *base.rglob("*")]:
            info = item.lstat()
            found[str(item)] = (info.st_mtime_ns, info.st_size, info.st_mode)
        return found

    before = {str(config): tree(config) for config in (default, own)}
    protected = (str(default), str(own))
    writes: list[str] = []
    real_builtin_open = builtins.open
    real_os_open = os.open

    def checked_open(file: object, mode: str = "r", *args: object, **kwargs: object) -> object:
        if str(file).startswith(protected) and set(mode) & set("wax+"):
            writes.append(str(file))
        return real_builtin_open(file, mode, *args, **kwargs)  # type: ignore[call-overload]

    def checked_os_open(path: object, flags: int, *args: object, **kwargs: object) -> int:
        write_flags = os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND
        if str(path).startswith(protected) and flags & write_flags:
            writes.append(str(path))
        return real_os_open(path, flags, *args, **kwargs)  # type: ignore[arg-type]

    monkeypatch.setattr(builtins, "open", checked_open)
    monkeypatch.setattr(os, "open", checked_os_open)
    for config in (default, own):
        listed = list_sessions(config, [ROOT])
        assert len(listed) == 2
        for item in listed:
            assert read_thread(config, [ROOT], item.session_id, ("segredo-conhecido-falso",)) is not None
    monkeypatch.undo()

    assert writes == []
    assert {str(config): tree(config) for config in (default, own)} == before
    assert not list(own.glob("*.lock")) and not list(default.glob("*.lock"))


def test_extensao_dominio_sem_sdk_nem_socket() -> None:
    # O módulo de leitura não importa SDK, socket nem http: confere num processo limpo.
    code = (
        "import sys; sys.path.insert(0, 'src');"
        "import workspace_agent.claude.extension_sessions;"
        "banned = ('claude_agent_sdk', 'cursor_sdk', 'socket', 'http.client', 'urllib.request');"
        "bad = [name for name in banned if name in sys.modules];"
        "print(','.join(bad)); sys.exit(1 if bad else 0)"
    )
    root = Path(__file__).resolve().parents[1]
    done = subprocess.run([sys.executable, "-c", code], cwd=root, capture_output=True, text=True, check=False)
    assert done.returncode == 0, done.stdout + done.stderr
