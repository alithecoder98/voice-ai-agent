# Local Voice AI Agent

Local-first voice assistant built with `FastAPI`, `Ollama`, `Faster-Whisper`, optional local RAG, `Piper TTS`, and a browser UI. The project runs on a local machine and supports typed chat, single-turn voice chat, and optional two-way verbal mode in the frontend.

## What This Project Does

- Records microphone audio in the browser
- Transcribes speech with Faster-Whisper
- Sends the transcript to a local Ollama model
- Optionally injects knowledge-base context before LLM generation
- Speaks the reply through Piper
- Exposes REST and websocket endpoints for the UI

## Current Feature Set

- Local Ollama chat
- Streaming chat over websocket
- Single-turn voice input
- Two-way verbal mode in the browser
- Local text-to-speech playback
- Conversation memory
- Knowledge-base file ingestion for `PDF`, `TXT`, and `MD`
- Runtime dashboard for STT, LLM, RAG, and TTS status

## Current Constraints

- LLM provider is local `Ollama` only
- Wake word is not implemented
- Browser recording uses `MediaRecorder` with `webm`; this depends on Faster-Whisper/FFmpeg support
- LangChain is only used for optional memory wiring, not for advanced tool orchestration
- Two-way verbal mode is frontend-driven, not a background desktop assistant

## Stack

- Backend: `Python`, `FastAPI`
- Frontend: `HTML`, `CSS`, `Vanilla JavaScript`
- STT: `faster-whisper`
- LLM runtime: `Ollama`
- TTS: `Piper`
- RAG: `llama-index` with a plain-text fallback

## Project Layout

```text
VOICE AI/
├── backend/
│   ├── __init__.py
│   ├── agent_controller.py
│   ├── config.py
│   ├── llm_engine.py
│   ├── main.py
│   ├── rag_engine.py
│   ├── stt_engine.py
│   └── tts_engine.py
├── data/
│   ├── audio/
│   ├── knowledge_base/
│   └── uploads/
├── frontend/
│   ├── app.js
│   ├── index.html
│   └── styles.css
├── models/
│   └── piper/
├── start.ps1
├── requirements.txt
└── README.md
```

## Runtime Flow

Standard chat:

1. User types or speaks
2. Browser sends text or audio to backend
3. Backend transcribes audio if needed
4. RAG engine queries local knowledge base
5. Agent builds prompt from history + optional retrieved context
6. Ollama generates a reply
7. Frontend renders the streamed response
8. Piper can synthesize the last reply on demand

Two-way verbal mode:

1. Browser starts microphone capture
2. Silence detection stops the recording automatically
3. Audio is posted to `/transcribe`
4. Transcript is sent to `/ws/chat` or `/chat`
5. Assistant response is spoken through `/speak`
6. After playback finishes, the browser resumes listening

## Installation

### 1. Create the virtual environment

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

### 2. Install Python packages

```powershell
pip install -r requirements.txt
```

### 3. Install local runtimes

#### Ollama

Install Ollama and pull at least one model:

```powershell
ollama pull phi3:mini
```

Recommended starting model:

- `phi3:mini`

#### Piper

This project is already wired to use:

- executable: `.venv\Scripts\piper.exe` when present
- voice model: `models/piper/en_US-lessac-medium.onnx`

If your local path differs, set `PIPER_EXECUTABLE` and `PIPER_MODEL_PATH`.

#### Faster-Whisper

Installed through `pip`. The first model load may download model assets automatically.

## Configuration

All configuration is environment-variable driven.

### Main environment variables

```powershell
$env:VOICE_AGENT_HOST="127.0.0.1"
$env:VOICE_AGENT_PORT="8000"
$env:VOICE_AGENT_DEBUG="false"
$env:OLLAMA_BASE_URL="http://127.0.0.1:11434"
$env:OLLAMA_MODEL="phi3:mini"
$env:WHISPER_MODEL="base"
$env:WHISPER_DEVICE="auto"
$env:WHISPER_COMPUTE_TYPE="auto"
$env:PIPER_EXECUTABLE="E:\projects\VOICE AI\.venv\Scripts\piper.exe"
$env:PIPER_MODEL_PATH="E:\projects\VOICE AI\models\piper\en_US-lessac-medium.onnx"
```

### Important defaults

- Default LLM model: `phi3:mini`
- Default Whisper model: `base`
- Whisper device policy: `auto` with GPU-first fallback
- Default Piper voice: `en_US-lessac-medium`

## Starting the App

### Stable mode

```powershell
.\start.ps1
```

### Reload mode

```powershell
.\start.ps1 -Reload
```

Use stable mode unless you explicitly need reload.

Open:

```text
http://127.0.0.1:8000
```

## Frontend Usage

### Typed chat

- Open the app
- Type a message in the chat box
- Press `Send`

### Single-turn voice

- Click the microphone button
- Speak
- Click again to stop, or let the current recording flow finish depending on mode

### Two-way verbal mode

- Click `Two-Way Mode Off`
- It changes to `Two-Way Mode On`
- Speak naturally
- Pause after each utterance
- The app transcribes, responds, speaks, and resumes listening

### Knowledge base

- Open `Knowledge Base`
- Upload `PDF`, `TXT`, or `MD` files
- Files are stored under `data/knowledge_base`
- Future prompts may use that context through the RAG engine

## API Reference

### `GET /`

Serves the frontend HTML page.

### `GET /status`

Returns runtime health and current settings.

Example response shape:

```json
{
  "stt": {"engine": "faster-whisper", "model": "base", "device": "cuda", "status": "ready"},
  "llm": {"engine": "ollama", "base_url": "http://127.0.0.1:11434", "default_model": "phi3:mini", "available_models": ["phi3:mini"], "status": "ready"},
  "tts": {"engine": "piper", "voice": "E:\\projects\\VOICE AI\\models\\piper\\en_US-lessac-medium.onnx", "status": "ready"},
  "rag": {"engine": "llamaindex", "documents": 0, "status": "empty", "detail": null},
  "memory": {"messages": 0},
  "settings": {"default_model": "phi3:mini", "voice": "en_US-lessac-medium", "wake_word": "Hey Assistant", "system_prompt": "..."}
}
```

### `POST /transcribe`

Multipart audio upload.

Form fields:

- `file`: audio file
- `language`: optional language hint

Returns:

- `text`
- `segments`
- `language`
- `duration`
- optional `error`

### `POST /chat`

Chat endpoint.

Request body:

```json
{
  "message": "Hello",
  "model": "phi3:mini",
  "system_prompt": "Optional override",
  "stream": false
}
```

Behavior:

- `stream: false` returns JSON
- `stream: true` returns server-sent events

### `WS /ws/chat`

Websocket endpoint for streaming chat tokens.

Client message:

```json
{
  "message": "What is in my knowledge base?",
  "model": "phi3:mini",
  "system_prompt": "Optional override"
}
```

Server messages:

- `{"type":"token","content":"..."}`
- `{"type":"done","content":"full response"}`
- `{"type":"error","message":"..."}`

### `POST /speak`

Synthesizes assistant text into a wav file.

Request:

```json
{
  "text": "Hello from Piper",
  "voice": "optional custom model path"
}
```

Response:

```json
{
  "status": "ready",
  "message": "Speech synthesized",
  "audio_url": "/audio/<file>.wav"
}
```

### `GET /memory`

Returns in-memory conversation history.

### `POST /memory`

Appends a message to memory manually.

### `DELETE /memory`

Clears conversation history.

### `POST /documents`

Uploads a knowledge-base document.

Allowed extensions:

- `.pdf`
- `.txt`
- `.md`

### `GET /documents`

Lists stored knowledge-base documents and RAG stats.

## Knowledge Base Behavior

The RAG engine works in two modes:

- Vector mode when `llama-index` is available and indexing succeeds
- Fallback text search when vector indexing is unavailable

Knowledge files are copied into:

- `data/knowledge_base`

Uploaded files first land in:

- `data/uploads`

## Architecture Notes

See:

- [`docs/ARCHITECTURE.md`](/e:/projects/VOICE%20AI/docs/ARCHITECTURE.md)
- [`docs/TROUBLESHOOTING.md`](/e:/projects/VOICE%20AI/docs/TROUBLESHOOTING.md)

## Operational Notes

- The server loads Whisper at startup when possible
- Whisper is configured GPU-first and falls back to CPU when CUDA runtime support is incomplete
- Piper output files are written to `data/audio`
- Conversation memory is process-local and resets when the server restarts
- The UI reconnects the websocket automatically if it drops

## Troubleshooting Summary

### Server starts and exits immediately

Use:

```powershell
.\start.ps1
```

Avoid reload mode if your Windows/Python setup has multiprocessing issues.

### STT fails with CUDA DLL errors

The engine is already written to fall back from GPU to CPU. If it still fails, inspect `/status` and server logs.

### Mic records but no transcript appears

- Check browser microphone permissions
- Check `/transcribe` response for `error`
- Verify Faster-Whisper model assets are available

### TTS does not play

- Check `PIPER_MODEL_PATH`
- Verify `.venv\Scripts\piper.exe` exists
- Call `POST /speak` manually or inspect server logs

### LLM does not respond

- Verify Ollama is running
- Verify the selected model exists: `ollama list`

## Recommended Next Improvements

- Render markdown in assistant replies
- Add code highlighting
- Add persistent memory storage
- Add document deletion and re-indexing controls
- Add explicit cancel/interruption controls for two-way voice mode
- Add automated tests for API surface and engine fallbacks
