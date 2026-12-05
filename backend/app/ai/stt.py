"""Speech-to-text with Whisper.

Backends:
  * faster-whisper (local, CPU/GPU): `pip install -r requirements-ml.txt`
  * openai : any OpenAI-compatible /audio/transcriptions endpoint (e.g. a local
             whisper server, Groq, OpenAI) configured with STT_BASE_URL / STT_API_KEY.
Tunisian dialect is transcribed with language="ar" hint left to auto-detection, then the
text goes through the same NLU normalisation as typed messages.
"""

import tempfile
from functools import lru_cache

import httpx

from app.core.config import settings


class STTUnavailable(RuntimeError):
    pass


class AudioUnreadable(ValueError):
    pass


@lru_cache(maxsize=1)
def _local_model():
    try:
        from faster_whisper import WhisperModel
    except ImportError as exc:  # pragma: no cover - optional dependency
        raise STTUnavailable(
            "Transcription audio indisponible : installez `pip install -r requirements-ml.txt` "
            "ou configurez STT_BACKEND=openai et STT_BASE_URL."
        ) from exc
    try:
        return WhisperModel(settings.whisper_model, device=settings.whisper_device, compute_type="int8")
    except Exception as exc:  # noqa: BLE001 - download failure (offline server), disk full, bad model name...
        raise STTUnavailable(
            f"Modèle Whisper « {settings.whisper_model} » indisponible ({type(exc).__name__}). "
            "Le serveur doit pouvoir le télécharger une première fois depuis huggingface.co."
        ) from exc


def transcribe(audio: bytes, filename: str = "audio.webm") -> dict:
    if settings.stt_backend == "openai":
        if not settings.stt_base_url:
            raise STTUnavailable("STT_BASE_URL n'est pas configuré.")
        res = httpx.post(
            f"{settings.stt_base_url.rstrip('/')}/audio/transcriptions",
            headers={"Authorization": f"Bearer {settings.stt_api_key}"},
            files={"file": (filename, audio)},
            data={"model": settings.whisper_model, "response_format": "verbose_json"},
            timeout=120,
        )
        res.raise_for_status()
        body = res.json()
        return {"text": body.get("text", "").strip(), "language": body.get("language")}

    model = _local_model()
    suffix = "." + filename.rsplit(".", 1)[-1] if "." in filename else ".webm"
    with tempfile.NamedTemporaryFile(suffix=suffix) as tmp:
        tmp.write(audio)
        tmp.flush()
        try:
            segments, info = model.transcribe(tmp.name, beam_size=5, vad_filter=True)
            text = " ".join(seg.text.strip() for seg in segments).strip()
        except Exception as exc:  # noqa: BLE001 - corrupted / unsupported audio
            raise AudioUnreadable("Message vocal illisible, pouvez-vous réessayer ?") from exc
    return {"text": text, "language": info.language}
