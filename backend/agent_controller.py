from __future__ import annotations

from collections import deque
from datetime import UTC, datetime
from typing import Any, Iterable

from .config import settings
from .llm_engine import LLMEngine
from .rag_engine import RAGEngine

try:
    from langchain.memory import ConversationBufferMemory
except ImportError:  # pragma: no cover - optional dependency
    ConversationBufferMemory = None


class AgentController:
    def __init__(self, llm_engine: LLMEngine, rag_engine: RAGEngine) -> None:
        self.llm_engine = llm_engine
        self.rag_engine = rag_engine
        self.history: deque[dict[str, str]] = deque(maxlen=50)
        self.memory = ConversationBufferMemory(return_messages=True) if ConversationBufferMemory else None

    def build_prompt(self, user_message: str) -> tuple[str, str]:
        rag_result = self.rag_engine.query(user_message)
        context = rag_result.get("context", "").strip()
        history_block = "\n".join(
            f"{item['role'].upper()}: {item['content']}" for item in list(self.history)[-8:]
        ).strip()
        prompt = user_message if not history_block else f"Conversation so far:\n{history_block}\n\nUser: {user_message}"
        return prompt, context

    def chat(
        self,
        user_message: str,
        model: str | None = None,
        system_prompt: str | None = None,
    ) -> Iterable[dict[str, Any]]:
        prompt, context = self.build_prompt(user_message)
        self._append("user", user_message)
        response_parts: list[str] = []
        for event in self.llm_engine.generate(
            prompt,
            model=model,
            system_prompt=system_prompt or settings.system_prompt,
            context=context,
            stream=True,
        ):
            if event["type"] == "token":
                response_parts.append(event["content"])
            yield event

        assistant_text = "".join(response_parts).strip()
        if assistant_text:
            self._append("assistant", assistant_text)
            if self.memory is not None:
                self.memory.chat_memory.add_user_message(user_message)
                self.memory.chat_memory.add_ai_message(assistant_text)

    def _append(self, role: str, content: str) -> None:
        self.history.append(
            {
                "role": role,
                "content": content,
                "timestamp": datetime.now(UTC).isoformat(),
            }
        )

    def get_history(self) -> list[dict[str, str]]:
        return list(self.history)

    def clear_history(self) -> None:
        self.history.clear()
        if self.memory is not None:
            self.memory.clear()
