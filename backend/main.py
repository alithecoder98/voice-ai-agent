from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from fastapi import FastAPI, File, Form, HTTPException, UploadFile, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .agent_controller import AgentController
from .config import AUDIO_DIR, FRONTEND_DIR, KNOWLEDGE_DIR, UPLOADS_DIR, settings
from .llm_engine import LLMEngine
from .rag_engine import RAGEngine
from .stt_engine import STTEngine
from .tts_engine import TTSEngine


class ChatRequest(BaseModel):
    message: str = Field(min_length=1)
    model: str | None = None
    system_prompt: str | None = None
    stream: bool = True


class SpeakRequest(BaseModel):
    text: str = Field(min_length=1)
    voice: str | None = None


class MemoryWriteRequest(BaseModel):
    role: str
    content: str


app = FastAPI(title=settings.app_name)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

stt_engine = STTEngine()
llm_engine = LLMEngine()
tts_engine = TTSEngine()
rag_engine = RAGEngine()
agent = AgentController(llm_engine, rag_engine)
try:
    stt_engine.load()
except Exception:
    pass
rag_engine.rebuild_index()

assets_dir = FRONTEND_DIR / "assets"
if assets_dir.exists():
    app.mount("/assets", StaticFiles(directory=assets_dir), name="assets")


@app.get("/", response_class=HTMLResponse)
async def index() -> HTMLResponse:
    return HTMLResponse((FRONTEND_DIR / "index.html").read_text(encoding="utf-8"))


@app.get("/styles.css")
async def styles() -> FileResponse:
    return FileResponse(FRONTEND_DIR / "styles.css", media_type="text/css")


@app.get("/app.js")
async def script() -> FileResponse:
    return FileResponse(FRONTEND_DIR / "app.js", media_type="application/javascript")


@app.get("/audio/{filename}")
async def audio(filename: str) -> FileResponse:
    path = AUDIO_DIR / filename
    if not path.exists():
        raise HTTPException(status_code=404, detail="Audio file not found")
    return FileResponse(path, media_type="audio/wav")


@app.get("/status")
async def status() -> JSONResponse:
    return JSONResponse(
        {
            "stt": stt_engine.get_status(),
            "llm": llm_engine.health(),
            "tts": tts_engine.get_status(),
            "rag": rag_engine.stats(),
            "memory": {"messages": len(agent.get_history())},
            "settings": {
                "default_model": settings.default_model,
                "voice": settings.default_voice,
                "wake_word": settings.wake_word,
                "system_prompt": settings.system_prompt,
            },
        }
    )


@app.post("/transcribe")
async def transcribe(file: UploadFile = File(...), language: str | None = Form(default=None)) -> JSONResponse:
    destination = UPLOADS_DIR / file.filename
    destination.write_bytes(await file.read())
    try:
        transcript = stt_engine.transcribe_file(destination, language=language)
    except Exception as exc:
        transcript = {
            "text": "",
            "segments": [],
            "language": language or "unknown",
            "duration": None,
            "error": f"Transcription failed: {exc}",
        }
    return JSONResponse(transcript)


@app.post("/chat", response_model=None)
async def chat(request: ChatRequest) -> StreamingResponse | JSONResponse:
    if not request.stream:
        content = "".join(
            event["content"]
            for event in agent.chat(
                request.message,
                model=request.model,
                system_prompt=request.system_prompt,
            )
            if event["type"] == "token"
        )
        return JSONResponse({"response": content, "history": agent.get_history()})

    def event_stream() -> Any:
        for event in agent.chat(
            request.message,
            model=request.model,
            system_prompt=request.system_prompt,
        ):
            yield f"data: {json.dumps(event)}\n\n"

    return StreamingResponse(event_stream(), media_type="text/event-stream")


@app.websocket("/ws/chat")
async def chat_socket(websocket: WebSocket) -> None:
    await websocket.accept()
    try:
        while True:
            payload = await websocket.receive_json()
            message = payload.get("message", "").strip()
            model = payload.get("model")
            system_prompt = payload.get("system_prompt")
            if not message:
                await websocket.send_json({"type": "error", "message": "Message is required"})
                continue
            for event in agent.chat(message, model=model, system_prompt=system_prompt):
                await websocket.send_json(event)
    except WebSocketDisconnect:
        return


@app.post("/speak")
async def speak(request: SpeakRequest) -> JSONResponse:
    result = tts_engine.synthesize(request.text, voice=request.voice)
    return JSONResponse(result)


@app.get("/memory")
async def memory() -> JSONResponse:
    return JSONResponse({"history": agent.get_history()})


@app.post("/memory")
async def write_memory(request: MemoryWriteRequest) -> JSONResponse:
    agent._append(request.role, request.content)
    return JSONResponse({"status": "ok", "history": agent.get_history()})


@app.delete("/memory")
async def clear_memory() -> JSONResponse:
    agent.clear_history()
    return JSONResponse({"status": "cleared"})


@app.post("/documents")
async def upload_document(file: UploadFile = File(...)) -> JSONResponse:
    suffix = Path(file.filename).suffix.lower()
    if suffix not in settings.allowed_upload_extensions:
        raise HTTPException(status_code=400, detail="Unsupported file type")

    destination = UPLOADS_DIR / file.filename
    destination.write_bytes(await file.read())
    result = rag_engine.ingest(destination)
    return JSONResponse({"filename": file.filename, **result})


@app.get("/documents")
async def documents() -> JSONResponse:
    items = [{"name": path.name, "size": path.stat().st_size} for path in sorted(KNOWLEDGE_DIR.glob("*")) if path.is_file()]
    return JSONResponse({"documents": items, "rag": rag_engine.stats()})


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("backend.main:app", host=settings.host, port=settings.port, reload=settings.debug)
