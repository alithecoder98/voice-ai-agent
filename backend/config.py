from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"
FRONTEND_DIR = ROOT_DIR / "frontend"
KNOWLEDGE_DIR = DATA_DIR / "knowledge_base"
UPLOADS_DIR = DATA_DIR / "uploads"
AUDIO_DIR = DATA_DIR / "audio"
MODELS_DIR = ROOT_DIR / "models"


@dataclass(slots=True)
class Settings:
    app_name: str = "Local Voice AI Agent"
    host: str = os.getenv("VOICE_AGENT_HOST", "127.0.0.1")
    port: int = int(os.getenv("VOICE_AGENT_PORT", "8000"))
    debug: bool = os.getenv("VOICE_AGENT_DEBUG", "false").lower() == "true"
    ollama_base_url: str = os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434")
    default_model: str = os.getenv("OLLAMA_MODEL", "phi3:mini")
    whisper_model: str = os.getenv("WHISPER_MODEL", "base")
    whisper_device: str = os.getenv("WHISPER_DEVICE", "auto")
    whisper_compute_type: str = os.getenv("WHISPER_COMPUTE_TYPE", "auto")
    piper_executable: str = os.getenv(
        "PIPER_EXECUTABLE",
        str(ROOT_DIR / ".venv" / "Scripts" / "piper.exe") if (ROOT_DIR / ".venv" / "Scripts" / "piper.exe").exists() else "piper",
    )
    piper_model_path: str = os.getenv(
        "PIPER_MODEL_PATH",
        str(MODELS_DIR / "piper" / "en_US-lessac-medium.onnx")
        if (MODELS_DIR / "piper" / "en_US-lessac-medium.onnx").exists()
        else "",
    )
    wake_word: str = os.getenv("WAKE_WORD", "Hey Assistant")
    rag_provider: str = os.getenv("RAG_PROVIDER", "llamaindex")
    chroma_path: str = os.getenv("CHROMA_PATH", str(DATA_DIR / "chroma"))
    allowed_upload_extensions: tuple[str, ...] = (".pdf", ".txt", ".md")
    default_voice: str = os.getenv("VOICE_MODEL", "en_US-lessac-medium")
    system_prompt: str = os.getenv(
        "VOICE_AGENT_SYSTEM_PROMPT",
        (
            "You are a concise local voice assistant. Be accurate, helpful, and explicit "
            "about uncertainty. Prefer short spoken-friendly responses unless the user asks "
            "for detail."
        ),
    )
    cors_origins: list[str] = field(
        default_factory=lambda: [origin.strip() for origin in os.getenv("CORS_ORIGINS", "*").split(",")]
    )

    def ensure_directories(self) -> None:
        for path in (DATA_DIR, KNOWLEDGE_DIR, UPLOADS_DIR, AUDIO_DIR, MODELS_DIR):
            path.mkdir(parents=True, exist_ok=True)


settings = Settings()
settings.ensure_directories()
