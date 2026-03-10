# Troubleshooting

## Server Issues

### `.\start.ps1` exits immediately

Use stable mode:

```powershell
.\start.ps1
```

If you used `-Reload`, retry without it. Some Windows + Python 3.14 environments have reload-process issues.

### Port 8000 already in use

Stop the other process or run with a different port by setting:

```powershell
$env:VOICE_AGENT_PORT="8010"
.\start.ps1
```

## Ollama Issues

### No model responses

Check:

```powershell
ollama list
```

If no model is present:

```powershell
ollama pull phi3:mini
```

### Ollama unreachable in `/status`

Check that Ollama is running and listening on:

```text
http://127.0.0.1:11434
```

## Speech-to-Text Issues

### `cublas64_12.dll` missing

This means GPU runtime support is incomplete. The project is written to fall back to CPU, but if that still fails:

- restart the server
- set CPU explicitly:

```powershell
$env:WHISPER_DEVICE="cpu"
.\start.ps1
```

### Microphone works but transcript is empty

Check:

- browser microphone permission
- server `/transcribe` response
- server logs
- whether the recording contains real audio input

### Browser records `webm` but Whisper fails

This usually indicates codec/container support issues in the local audio decode stack. Check Faster-Whisper dependencies and FFmpeg support.

## TTS Issues

### No audio plays

Check:

- `/speak` response
- `PIPER_MODEL_PATH`
- `.venv\Scripts\piper.exe`
- browser autoplay behavior

### Piper reports model path problems

Set the path explicitly:

```powershell
$env:PIPER_MODEL_PATH="E:\projects\VOICE AI\models\piper\en_US-lessac-medium.onnx"
.\start.ps1
```

## RAG Issues

### Uploaded files do not affect answers

Check:

- file is listed in `GET /documents`
- file is stored in `data/knowledge_base`
- `GET /status` shows RAG document count > 0

### RAG status is `degraded`

This means vector indexing is not active. The app may still use fallback text search.

## Two-Way Voice Mode Issues

### It keeps listening when it should stop

Silence detection is frontend-based and threshold-driven. Background noise can keep the mic session alive.

### It starts listening again too early

That can happen if playback ends early or the TTS response is very short. Add a longer reply or tune the frontend silence timing if needed.

### It gets stuck after one turn

Check:

- websocket connection status
- `/transcribe` response
- `/speak` response
- browser microphone permission after the first turn

## Logging and Inspection

Useful endpoints:

- `GET /status`
- `GET /memory`
- `GET /documents`

Useful startup command:

```powershell
.\start.ps1
```

Useful direct server start:

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```
