from __future__ import annotations

import subprocess
import uuid
from pathlib import Path
from typing import Any

from .config import AUDIO_DIR, settings


class TTSEngine:
    def __init__(self) -> None:
        self.voice_model = settings.piper_model_path or settings.default_voice
        self.executable = settings.piper_executable

    def synthesize(self, text: str, voice: str | None = None) -> dict[str, Any]:
        AUDIO_DIR.mkdir(parents=True, exist_ok=True)
        output_path = AUDIO_DIR / f"{uuid.uuid4().hex}.wav"
        selected_voice = voice or self.voice_model
        model_path = Path(selected_voice)

        command = [self.executable]
        if model_path.exists():
            command.extend(["--model", str(model_path)])
        elif settings.piper_model_path:
            command.extend(["--model", settings.piper_model_path])
        else:
            return {
                "status": "degraded",
                "message": "Piper model path is not configured. Set PIPER_MODEL_PATH to enable local speech synthesis.",
                "audio_url": None,
            }

        command.extend(["--output_file", str(output_path)])
        try:
            subprocess.run(command, input=text.encode("utf-8"), check=True, capture_output=True)
        except Exception as exc:
            return {
                "status": "error",
                "message": f"Piper synthesis failed: {exc}",
                "audio_url": None,
            }

        return {
            "status": "ready",
            "message": "Speech synthesized",
            "audio_url": f"/audio/{output_path.name}",
        }

    def get_status(self) -> dict[str, str]:
        configured = bool(settings.piper_model_path)
        return {
            "engine": "piper",
            "voice": self.voice_model,
            "status": "ready" if configured else "needs_configuration",
        }
