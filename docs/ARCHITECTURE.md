# Architecture

## Overview

The project is split into a Python backend and a static frontend.

High-level flow:

```text
Browser microphone/text
-> FastAPI
-> Faster-Whisper transcription (if audio)
-> RAG lookup
-> Ollama generation
-> Piper synthesis (optional)
-> Browser playback/rendering
```

## Backend Modules

### `backend/main.py`

Application entrypoint.

Responsibilities:

- creates the FastAPI app
- initializes engines
- exposes REST and websocket routes
- serves frontend assets

### `backend/config.py`

Central runtime configuration.

Responsibilities:

- defines directories
- loads environment configuration
- ensures data directories exist

### `backend/stt_engine.py`

Speech-to-text wrapper around Faster-Whisper.

Responsibilities:

- loads Whisper model
- prefers GPU when available
- falls back to CPU if needed
- transcribes uploaded audio files

### `backend/llm_engine.py`

Local LLM wrapper around Ollama.

Responsibilities:

- lists local models
- calls Ollama generate API
- emits token-style events for streaming

### `backend/rag_engine.py`

Knowledge retrieval layer.

Responsibilities:

- ingests uploaded documents
- rebuilds vector index when possible
- falls back to plain text search when indexing is unavailable

### `backend/agent_controller.py`

Thin orchestration layer.

Responsibilities:

- manages conversation history
- queries RAG before generation
- builds the final prompt
- records assistant replies into memory

### `backend/tts_engine.py`

Text-to-speech wrapper around Piper.

Responsibilities:

- runs Piper CLI
- stores generated wav files
- returns browser-playable audio paths

## Frontend Modules

### `frontend/index.html`

Static UI structure:

- sidebar
- chat panel
- voice controls
- dashboard
- knowledge base manager
- settings panel

### `frontend/styles.css`

Responsible for:

- layout
- glassmorphism styling
- microphone states
- waveform animation
- responsive behavior

### `frontend/app.js`

Responsible for:

- websocket connection
- typed chat
- microphone recording
- two-way verbal loop
- TTS playback
- document uploads
- memory actions
- runtime status refresh

## State Boundaries

### Process-local state

- conversation history
- loaded engine instances
- current FastAPI process runtime status

### Filesystem state

- uploaded documents
- generated audio files
- downloaded Piper voice models

### Browser-local state

- current mic session
- websocket connection
- two-way voice loop state
- active displayed messages

## Data Directories

### `data/uploads`

Temporary user uploads, including microphone recordings.

### `data/knowledge_base`

Persistent RAG documents used during retrieval.

### `data/audio`

Generated Piper wav files.

### `models`

Local model assets such as Piper voice files.

## Request Flow Details

### Typed chat

1. Browser sends message
2. Backend builds prompt from recent history
3. RAG returns optional context
4. Ollama generates tokens
5. Browser renders tokens as they arrive

### Voice chat

1. Browser records audio
2. Audio is uploaded to `/transcribe`
3. Transcript is sent into the same chat flow
4. TTS may be requested after the response

### Two-way verbal mode

The browser manages the loop, not the backend.

1. Start listening
2. Silence detector stops recording
3. Transcript is sent to backend
4. Assistant response arrives
5. TTS audio plays
6. Browser starts listening again

## Failure Handling

### STT

- if Whisper is missing, returns a structured error payload
- if GPU runtime is incomplete, can fall back to CPU

### LLM

- if Ollama is not reachable, returns an error event instead of crashing

### TTS

- if Piper or the model path is invalid, returns a degraded/error response instead of breaking the server

### RAG

- if vector indexing fails, plain-text fallback search is still available
