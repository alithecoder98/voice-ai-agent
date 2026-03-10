from __future__ import annotations

import tempfile
from pathlib import Path
from typing import Any

from .config import UPLOADS_DIR, settings

try:
    from faster_whisper import WhisperModel
except ImportError:  # pragma: no cover - optional dependency
    WhisperModel = None


class STTEngine:
    def __init__(self) -> None:
        self.model_name = settings.whisper_model
        self.device = settings.whisper_device
        self.compute_type = settings.whisper_compute_type
        self._model: Any | None = None
        self._status = "idle"
        self._active_device = self.device
        self._active_compute_type = self.compute_type

    def load(self) -> None:
        if self._model is not None or WhisperModel is None:
            return

        candidates: list[tuple[str, str]]
        if self.device == "auto":
            candidates = [("cuda", "float16"), ("cpu", "int8")]
        else:
            candidates = [
                (
                    self.device,
                    "float16" if self.compute_type == "auto" and self.device == "cuda" else
                    "int8" if self.compute_type == "auto" and self.device == "cpu" else
                    self.compute_type,
                )
            ]

        self._status = "loading"
        last_error: Exception | None = None
        for device, compute_type in candidates:
            try:
                self._model = WhisperModel(self.model_name, device=device, compute_type=compute_type)
                self._active_device = device
                self._active_compute_type = compute_type
                self._status = "ready"
                return
            except Exception as exc:
                last_error = exc
                self._model = None

        self._status = "degraded"
        if last_error:
            raise last_error

    def transcribe_file(self, audio_path: str | Path, language: str | None = None) -> dict[str, Any]:
        path = Path(audio_path)
        if not path.exists():
            raise FileNotFoundError(f"Audio file not found: {path}")

        try:
            self.load()
        except Exception as exc:
            self._status = "degraded"
            return {
                "text": "",
                "segments": [],
                "language": language or "unknown",
                "duration": None,
                "error": (
                    "Speech model failed to initialize. The server fell back from GPU but could not load Whisper. "
                    f"Details: {exc}"
                ),
            }

        if self._model is None:
            return {
                "text": "",
                "segments": [],
                "language": language or "unknown",
                "duration": None,
                "error": "Speech model unavailable. Install faster-whisper and model assets to enable local transcription.",
            }

        try:
            segments, info = self._model.transcribe(
                str(path),
                language=language,
                vad_filter=True,
                word_timestamps=False,
            )
        except RuntimeError as exc:
            if "cublas64_12.dll" in str(exc).lower() and self._active_device != "cpu":
                self._model = None
                self.device = "cpu"
                self.compute_type = "int8"
                self.load()
                segments, info = self._model.transcribe(
                    str(path),
                    language=language,
                    vad_filter=True,
                    word_timestamps=False,
                )
            else:
                return {
                    "text": "",
                    "segments": [],
                    "language": language or "unknown",
                    "duration": None,
                    "error": f"Transcription failed: {exc}",
                }

        materialized = [
            {"start": segment.start, "end": segment.end, "text": segment.text.strip()}
            for segment in segments
        ]
        transcript = " ".join(segment["text"] for segment in materialized).strip()
        self._status = "ready"
        return {
            "text": transcript,
            "segments": materialized,
            "language": getattr(info, "language", language),
            "duration": getattr(info, "duration", None),
        }

    def transcribe_bytes(self, audio_bytes: bytes, suffix: str = ".wav", language: str | None = None) -> dict[str, Any]:
        with tempfile.NamedTemporaryFile(dir=UPLOADS_DIR, suffix=suffix, delete=False) as handle:
            handle.write(audio_bytes)
            temp_path = Path(handle.name)
        return self.transcribe_file(temp_path, language=language)

    def get_status(self) -> dict[str, str]:
        dependency = "installed" if WhisperModel is not None else "missing"
        return {
            "engine": "faster-whisper",
            "model": self.model_name,
            "device": self._active_device,
            "status": self._status if dependency == "installed" else "missing_dependency",
        }
