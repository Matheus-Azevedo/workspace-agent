"""O que a lista de conversas do celular diz de cada sessão da extensão: o título e se ela está aberta agora."""

from __future__ import annotations

import json
from pathlib import Path

from workspace_agent.claude import extension_sessions as sessions

ROOT = "/casa/projeto"
SECRET = "segredo-conhecido"


def _session(config: Path, name: str, *records: object) -> sessions.SessionRef:
    folder = config / "projects" / sessions.encode_project_dir(ROOT)
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{name}.jsonl"
    path.write_text("".join(json.dumps(item, separators=(",", ":")) + "\n" for item in records), encoding="utf-8")
    return sessions.SessionRef(name, path.stat().st_mtime, path.stat().st_size)


def _title(config: Path, *records: object) -> str:
    return sessions.session_title(config, [ROOT], _session(config, "s", *records), [SECRET])


def _ai(text: str) -> dict[str, object]:
    return {"type": "ai-title", "aiTitle": text}


def test_titulo_e_o_ultimo_e_o_da_pessoa_vence(tmp_path: Path) -> None:
    talk = {"type": "user", "message": {"content": 'falou de {"type":"ai-title","aiTitle":"mentira"}'}}
    assert _title(tmp_path, _ai("Antigo"), _ai("Novo\n título"), talk) == "Novo título"
    assert _title(tmp_path, {"type": "custom-title", "customTitle": "Meu nome"}, _ai("Gerado")) == "Meu nome"
    assert _title(tmp_path, talk) == ""
    assert SECRET not in _title(tmp_path, _ai(f"usa {SECRET}"))
    assert len(_title(tmp_path, _ai("x" * 500))) == sessions.MAX_TITLE


def test_titulo_atras_de_um_registro_grande(tmp_path: Path) -> None:
    image = {"type": "user", "data": "x" * (sessions.TITLE_WINDOWS[0] + 1000)}
    assert _title(tmp_path, _ai("Lá atrás"), image) == "Lá atrás"


def test_aberta_e_so_a_do_processo_vivo_que_a_anotou(tmp_path: Path) -> None:
    proc, folder = tmp_path / "proc", tmp_path / "sessions"
    folder.mkdir()

    def alive(pid: int, started: str) -> None:
        (proc / str(pid)).mkdir(parents=True)
        fields = " ".join(["S", *["0"] * 18, started, "0"])
        (proc / str(pid) / "stat").write_text(f"{pid} (claude (x)) {fields}\n", encoding="utf-8")

    def noted(pid: int, session: str, started: str) -> None:
        (folder / f"{pid}.json").write_text(json.dumps({"sessionId": session, "procStart": started}), encoding="utf-8")

    alive(10, "500")
    noted(10, "aberta", "500")
    noted(11, "caiu", "400")
    # O número do processo foi reaproveitado por outro programa.
    alive(12, "900")
    noted(12, "outro", "100")
    (folder / "13.json").write_text("{quebrado", encoding="utf-8")
    assert sessions.open_sessions(tmp_path, proc) == {"aberta"}
    assert sessions.open_sessions(tmp_path / "nada", proc) == set()
