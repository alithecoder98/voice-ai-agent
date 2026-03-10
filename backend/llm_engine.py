from __future__ import annotations

import json
from typing import Any, Iterable

import requests

from .config import settings


class LLMEngine:
    def __init__(self) -> None:
        self.base_url = settings.ollama_base_url.rstrip("/")
        self.default_model = settings.default_model

    def list_models(self) -> list[str]:
        try:
            response = requests.get(f"{self.base_url}/api/tags", timeout=5)
            response.raise_for_status()
            payload = response.json()
            return [item["name"] for item in payload.get("models", [])]
        except Exception:
            return []

    def generate(
        self,
        prompt: str,
        model: str | None = None,
        system_prompt: str | None = None,
        context: str | None = None,
        stream: bool = True,
    ) -> Iterable[dict[str, Any]]:
        selected_model = model or self.default_model
        merged_prompt = prompt if not context else f"Context:\n{context}\n\nUser request:\n{prompt}"
        payload = {
            "model": selected_model,
            "prompt": merged_prompt,
            "system": system_prompt or settings.system_prompt,
            "stream": stream,
        }

        try:
            response = requests.post(f"{self.base_url}/api/generate", json=payload, stream=stream, timeout=120)
            response.raise_for_status()
        except Exception as exc:
            yield {
                "type": "error",
                "message": (
                    "Ollama request failed. Make sure Ollama is running locally and the selected model is pulled. "
                    f"Details: {exc}"
                ),
            }
            return

        if not stream:
            data = response.json()
            yield {"type": "token", "content": data.get("response", "")}
            yield {"type": "done", "content": data.get("response", "")}
            return

        full_text = []
        for line in response.iter_lines(decode_unicode=True):
            if not line:
                continue
            chunk = json.loads(line)
            token = chunk.get("response", "")
            if token:
                full_text.append(token)
                yield {"type": "token", "content": token}
            if chunk.get("done"):
                yield {"type": "done", "content": "".join(full_text)}
                break

    def health(self) -> dict[str, Any]:
        models = self.list_models()
        return {
            "engine": "ollama",
            "base_url": self.base_url,
            "default_model": self.default_model,
            "available_models": models,
            "status": "ready" if models else "unreachable",
        }
