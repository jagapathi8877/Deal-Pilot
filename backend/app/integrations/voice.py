import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

import httpx

from app.config import settings


def transcript(data, language="te", client=None):
    if language not in ("en-IN", "te", "multi") or len(data) > 2 * 1024 * 1024:
        raise ValueError("Unsupported voice note")
    cfg = settings()
    with TemporaryDirectory() as tmp:
        src = Path(tmp) / "note.ogg"
        dst = Path(tmp) / "normalized.wav"
        src.write_bytes(data)
        subprocess.run(
            [
                "ffmpeg",
                "-nostdin",
                "-v",
                "error",
                "-protocol_whitelist",
                "file,pipe",
                "-i",
                str(src),
                "-t",
                "121",
                "-ac",
                "1",
                "-ar",
                "16000",
                str(dst),
            ],
            check=True,
            timeout=25,
            capture_output=True,
        )
        import wave

        with wave.open(str(dst)) as wav:
            if wav.getnframes() > 120 * 16000:
                raise ValueError("Voice note exceeds two minutes")
        result = (client or httpx).post(
            "https://api.deepgram.com/v1/listen",
            params={"model": cfg.deepgram_stt_model, "language": language, "smart_format": "true"},
            headers={"Authorization": "Token " + cfg.deepgram_api_key, "Content-Type": "audio/wav"},
            content=dst.read_bytes(),
            timeout=30,
        )
        result.raise_for_status()
        try:
            text = result.json()["results"]["channels"][0]["alternatives"][0]["transcript"].strip()
        except (AttributeError, IndexError, KeyError, TypeError) as exc:
            raise ValueError("Transcription unavailable") from exc
        if not text:
            raise ValueError("Transcription unavailable")
        return text


def synthesize(text, language, client=None):
    cfg = settings()
    te = language == "te"
    model = cfg.deepgram_tts_model if te else cfg.deepgram_tts_english_model
    result = (client or httpx).post(
        "https://api.deepgram.com/" + ("v2" if te else "v1") + "/speak",
        params={"model": model, "encoding": "linear16", "container": "wav"},
        headers={"Authorization": "Token " + cfg.deepgram_api_key},
        json={"text": text[:3000]},
        timeout=25,
    )
    result.raise_for_status()
    return result.content
