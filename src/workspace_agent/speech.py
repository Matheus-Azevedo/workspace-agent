"""Transcrição de voz para o composer. O Electron não traz o motor do Chrome."""

from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request

# Chave pública do Chromium usada pelo Web Speech API.
_GOOGLE_KEY = "AIzaSyBOti4mM-6x9WDnZIjIeyEU21OpBXqWBgw"
_GOOGLE_URL = "https://www.google.com/speech-api/v2/recognize"


class SpeechError(Exception):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


def transcribe_pcm16(pcm: bytes, sample_rate: int = 16000, lang: str = "pt-BR") -> str:
    if not pcm:
        raise SpeechError("empty", "Nenhuma fala foi captada.")
    if sample_rate < 8000 or sample_rate > 48000:
        raise SpeechError("rate", "Taxa de áudio inválida.")
    query = urllib.parse.urlencode(
        {
            "client": "chromium",
            "lang": lang,
            "key": _GOOGLE_KEY,
        }
    )
    request = urllib.request.Request(
        f"{_GOOGLE_URL}?{query}",
        data=pcm,
        headers={"Content-Type": f"audio/l16; rate={int(sample_rate)}"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=45) as response:
            body = response.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as exc:
        raise SpeechError("http", "O serviço de fala recusou o áudio.") from exc
    except urllib.error.URLError as exc:
        raise SpeechError("network", "Sem rede para transcrever a voz.") from exc
    parts: list[str] = []
    for line in body.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            payload = json.loads(line)
        except json.JSONDecodeError:
            continue
        if not isinstance(payload, dict):
            continue
        for result in payload.get("result") or []:
            if not isinstance(result, dict):
                continue
            alternatives = result.get("alternative") or []
            if not alternatives:
                continue
            first = alternatives[0]
            if not isinstance(first, dict):
                continue
            text = first.get("transcript")
            if isinstance(text, str) and text.strip():
                parts.append(text.strip())
    text = " ".join(parts).strip()
    if not text:
        raise SpeechError("no-speech", "Nenhuma fala foi detectada. Tente de novo.")
    return text


def transcribe_request(body: dict[str, object]) -> dict[str, object]:
    audio = body.get("audio")
    if not isinstance(audio, str) or not audio.strip():
        return {"ok": False, "error": "empty", "text": "Nenhuma fala foi captada."}
    try:
        import base64

        pcm = base64.b64decode(audio, validate=False)
    except (ValueError, TypeError):
        return {"ok": False, "error": "audio", "text": "O áudio chegou corrompido."}
    rate = body.get("rate")
    try:
        sample_rate = int(rate)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        sample_rate = 16000
    lang = body.get("lang")
    language = lang.strip() if isinstance(lang, str) and lang.strip() else "pt-BR"
    try:
        text = transcribe_pcm16(pcm, sample_rate=sample_rate, lang=language)
    except SpeechError as exc:
        return {"ok": False, "error": exc.code, "text": exc.message}
    return {"ok": True, "text": text}
