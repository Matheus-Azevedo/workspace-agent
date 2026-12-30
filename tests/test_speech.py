"""Transcrição local usada pelos botões de voz do composer."""

from __future__ import annotations

import base64
from pathlib import Path

from workspace_agent.space.speech import SpeechError, transcribe_pcm16, transcribe_request

ROOT = Path(__file__).resolve().parents[1]
CHAT = (ROOT / "editor-extension" / "chat.html").read_text(encoding="utf-8")
EXTENSION = (ROOT / "editor-extension" / "extension.js").read_text(encoding="utf-8")


def test_composer_uses_local_capture_not_webspeech() -> None:
    assert "getUserMedia" in CHAT
    assert 'action: "transcribe"' in CHAT
    assert 'data.action === "transcript"' in CHAT
    assert "SpeechRecognition" not in CHAT
    assert "editor/transcribe" in EXTENSION
    assert "Start voice chat" not in CHAT
    assert "iniciaVozChat" not in CHAT
    assert 'id="dictacao"' in CHAT
    assert 'id="btn-voz"' not in CHAT
    assert 'id="btn-mic"' in CHAT
    assert "Voice Input" in CHAT
    assert "iniciaDictacao" in CHAT
    assert "confirmaDictacao" in CHAT
    assert "Confirm dictation" in CHAT
    assert "Ctrl+Shift+Space" in CHAT or "event.code !== \"Space\"" in CHAT


def test_transcribe_rejects_empty_audio() -> None:
    result = transcribe_request({})
    assert result["ok"] is False
    assert result["error"] == "empty"


def test_transcribe_pcm16_empty_raises() -> None:
    try:
        transcribe_pcm16(b"")
    except SpeechError as exc:
        assert exc.code == "empty"
    else:
        raise AssertionError("expected SpeechError")


def test_transcribe_request_decodes_base64(monkeypatch) -> None:
    captured: dict[str, object] = {}

    def fake(pcm: bytes, sample_rate: int = 16000, lang: str = "pt-BR") -> str:
        captured["pcm"] = pcm
        captured["rate"] = sample_rate
        captured["lang"] = lang
        return "olá mundo"

    monkeypatch.setattr("workspace_agent.space.speech.transcribe_pcm16", fake)
    audio = base64.b64encode(b"\x00\x01" * 8).decode("ascii")
    result = transcribe_request({"audio": audio, "rate": 16000, "lang": "pt-BR"})
    assert result == {"ok": True, "text": "olá mundo"}
    assert captured["pcm"] == b"\x00\x01" * 8
    assert captured["rate"] == 16000


def test_transcribe_pcm16_parses_google_lines(monkeypatch) -> None:
    class _Resp:
        def read(self) -> bytes:
            return b'\n{"result":[{"alternative":[{"transcript":"teste de voz"}],"final":true}]}\n'

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

    monkeypatch.setattr(
        "workspace_agent.space.speech.urllib.request.urlopen",
        lambda *args, **kwargs: _Resp(),
    )
    text = transcribe_pcm16(b"\x00\x00" * 100, sample_rate=16000)
    assert text == "teste de voz"
