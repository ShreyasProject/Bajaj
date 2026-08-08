"""Faster-Whisper local speech-to-text integration.

The model is downloaded once and cached locally (offline-capable). No paid
speech API is used. The model is loaded lazily on first use to keep startup
fast, and gracefully degrades if the dependency is not installed.
"""
from __future__ import annotations

from tempfile import NamedTemporaryFile

import structlog

from app.config import get_settings

logger = structlog.get_logger(__name__)


class Transcriber:
    def __init__(self, model_size: str = "base", device: str = "cpu", compute_type: str = "int8") -> None:
        self.model_size = model_size
        self.device = device
        self.compute_type = compute_type
        self._model = None

    def _load(self):
        if self._model is not None:
            return
        try:
            from faster_whisper import WhisperModel  # type: ignore

            logger.info("loading_whisper_model", size=self.model_size)
            # Avoid logging full model artifact sizes. int8 keeps CPU memory low.
            self._model = WhisperModel(
                self.model_size,
                device=self.device,
                compute_type=self.compute_type,
            )
        except Exception as exc:  # pragma: no cover
            logger.warning("whisper_unavailable", reason=str(exc))
            self._model = None

    @property
    def available(self) -> bool:
        try:
            self._load()
        except Exception:
            return False
        return self._model is not None

    def transcribe(self, audio_bytes: bytes) -> str:
        """Transcribe raw audio bytes to text."""
        self._load()
        if self._model is None:
            raise RuntimeError("Speech transcription is not available.")
        with NamedTemporaryFile(suffix=".wav", delete=True) as tmp:
            tmp.write(audio_bytes)
            tmp.flush()
            segments, _info = self._model.transcribe(tmp.name)
            text = " ".join(seg.text.strip() for seg in segments).strip()
        logger.info("transcribed", chars=len(text))
        return text


def get_transcriber() -> Transcriber:
    settings = get_settings()
    return Transcriber(
        model_size=settings.whisper_model_size,
        device=settings.whisper_device,
        compute_type=settings.whisper_compute_type,
    )
