from __future__ import annotations

import shutil
from pathlib import Path
from typing import Any

from .config import KNOWLEDGE_DIR, settings

try:
    from llama_index.core import SimpleDirectoryReader, VectorStoreIndex
except ImportError:  # pragma: no cover - optional dependency
    SimpleDirectoryReader = None
    VectorStoreIndex = None


class RAGEngine:
    def __init__(self) -> None:
        self.index: Any | None = None
        self.document_count = 0
        self.last_error: str | None = None

    def _allowed(self, path: Path) -> bool:
        return path.suffix.lower() in settings.allowed_upload_extensions

    def ingest(self, file_path: str | Path) -> dict[str, Any]:
        source = Path(file_path)
        if not self._allowed(source):
            raise ValueError(f"Unsupported file type: {source.suffix}")

        destination = KNOWLEDGE_DIR / source.name
        shutil.copy2(source, destination)
        return self.rebuild_index()

    def rebuild_index(self) -> dict[str, Any]:
        docs = [path for path in KNOWLEDGE_DIR.iterdir() if path.is_file() and self._allowed(path)]
        self.document_count = len(docs)
        self.last_error = None

        if not docs:
            self.index = None
            return {"status": "empty", "documents": 0}

        if SimpleDirectoryReader is None or VectorStoreIndex is None:
            self.index = None
            self.last_error = "llama-index not installed"
            return {"status": "degraded", "documents": self.document_count, "detail": self.last_error}

        try:
            reader = SimpleDirectoryReader(input_dir=str(KNOWLEDGE_DIR), recursive=False)
            nodes = reader.load_data()
            self.index = VectorStoreIndex.from_documents(nodes)
            return {"status": "ready", "documents": self.document_count}
        except Exception as exc:
            self.index = None
            self.last_error = str(exc)
            return {"status": "error", "documents": self.document_count, "detail": self.last_error}

    def query(self, question: str) -> dict[str, Any]:
        if self.index is None:
            return {"context": self._fallback_search(question), "sources": [], "mode": "fallback"}

        try:
            query_engine = self.index.as_query_engine(similarity_top_k=3)
            result = query_engine.query(question)
            source_nodes = getattr(result, "source_nodes", []) or []
            sources = [getattr(node.node, "metadata", {}) for node in source_nodes]
            return {"context": str(result), "sources": sources, "mode": "vector"}
        except Exception as exc:
            self.last_error = str(exc)
            return {"context": self._fallback_search(question), "sources": [], "mode": "fallback"}

    def _fallback_search(self, question: str) -> str:
        terms = {term.lower() for term in question.split() if len(term) > 2}
        if not terms:
            return ""

        snippets: list[str] = []
        for path in KNOWLEDGE_DIR.iterdir():
            if not path.is_file() or path.suffix.lower() not in {".txt", ".md"}:
                continue
            content = path.read_text(encoding="utf-8", errors="ignore")
            lines = [line.strip() for line in content.splitlines() if line.strip()]
            for line in lines:
                lower = line.lower()
                if any(term in lower for term in terms):
                    snippets.append(f"{path.name}: {line}")
                    if len(snippets) >= 5:
                        return "\n".join(snippets)
        return "\n".join(snippets)

    def stats(self) -> dict[str, Any]:
        return {
            "engine": settings.rag_provider,
            "documents": self.document_count,
            "status": "ready" if self.index is not None else ("degraded" if self.document_count else "empty"),
            "detail": self.last_error,
        }
