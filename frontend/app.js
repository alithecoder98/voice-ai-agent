const state = {
  socket: null,
  mediaRecorder: null,
  mediaStream: null,
  audioContext: null,
  analyser: null,
  silenceTimer: null,
  silenceStartedAt: null,
  recordedChunks: [],
  lastAssistantMessage: "",
  currentAssistantNode: null,
  reconnectTimer: null,
  conversationMode: false,
  isAssistantSpeaking: false,
};

const elements = {
  chatLog: document.getElementById("chat-log"),
  chatForm: document.getElementById("chat-form"),
  chatInput: document.getElementById("chat-input"),
  micButton: document.getElementById("mic-button"),
  waveform: document.getElementById("waveform"),
  voiceStateLabel: document.getElementById("voice-state-label"),
  conversationToggle: document.getElementById("conversation-toggle"),
  modelSelect: document.getElementById("model-select"),
  voiceModelInput: document.getElementById("voice-model-input"),
  wakeWordInput: document.getElementById("wake-word-input"),
  systemPromptInput: document.getElementById("system-prompt-input"),
  activeModelLabel: document.getElementById("active-model-label"),
  wakeWordLabel: document.getElementById("wake-word-label"),
  sttStatus: document.getElementById("stt-status"),
  llmStatus: document.getElementById("llm-status"),
  ragStatus: document.getElementById("rag-status"),
  ttsStatus: document.getElementById("tts-status"),
  modelCount: document.getElementById("model-count"),
  knowledgeCount: document.getElementById("knowledge-count"),
  messageCount: document.getElementById("message-count"),
  overallStatus: document.getElementById("overall-status"),
  speakLast: document.getElementById("speak-last"),
  audioPlayer: document.getElementById("audio-player"),
  dropzone: document.getElementById("dropzone"),
  documentInput: document.getElementById("document-input"),
  uploadStatus: document.getElementById("upload-status"),
  documentList: document.getElementById("document-list"),
  clearHistory: document.getElementById("clear-history"),
  downloadHistory: document.getElementById("download-history"),
};

function setVoiceState(nextState) {
  elements.voiceStateLabel.textContent = nextState;
  elements.micButton.classList.toggle("is-listening", nextState === "Listening");
  elements.micButton.classList.toggle("is-speaking", nextState === "Speaking");
  elements.waveform.classList.toggle("is-active", nextState === "Listening" || nextState === "Speaking");
}

function addMessage(role, content) {
  const wrapper = document.createElement("article");
  wrapper.className = `message ${role}`;
  wrapper.innerHTML = `<span class="label">${role}</span><div class="message-body"></div>`;
  wrapper.querySelector(".message-body").textContent = content;
  elements.chatLog.appendChild(wrapper);
  elements.chatLog.scrollTop = elements.chatLog.scrollHeight;
  elements.messageCount.textContent = elements.chatLog.querySelectorAll(".message").length;
  return wrapper;
}

function renderAssistantPlaceholder() {
  state.currentAssistantNode = addMessage("assistant", "");
}

async function refreshStatus() {
  const response = await fetch("/status");
  const data = await response.json();
  elements.sttStatus.textContent = data.stt.status;
  elements.llmStatus.textContent = data.llm.status;
  elements.ragStatus.textContent = data.rag.status;
  elements.ttsStatus.textContent = data.tts.status;
  elements.modelCount.textContent = data.llm.available_models.length;
  elements.knowledgeCount.textContent = data.rag.documents;
  elements.overallStatus.textContent = data.llm.status === "ready" ? "Operational" : "Needs local runtimes";
  elements.activeModelLabel.textContent = data.settings.default_model;
  elements.wakeWordLabel.textContent = data.settings.wake_word;
  elements.wakeWordInput.value = data.settings.wake_word;
  elements.systemPromptInput.value = data.settings.system_prompt;

  elements.modelSelect.innerHTML = "";
  const models = data.llm.available_models.length ? data.llm.available_models : [data.settings.default_model];
  for (const model of models) {
    const option = document.createElement("option");
    option.value = model;
    option.textContent = model;
    if (model === data.settings.default_model) {
      option.selected = true;
    }
    elements.modelSelect.appendChild(option);
  }

  await refreshDocuments();
}

async function refreshDocuments() {
  const response = await fetch("/documents");
  const data = await response.json();
  elements.documentList.innerHTML = "";
  for (const documentInfo of data.documents) {
    const card = document.createElement("article");
    card.className = "document-item";
    card.innerHTML = `<strong>${documentInfo.name}</strong><p>${Math.ceil(documentInfo.size / 1024)} KB</p>`;
    elements.documentList.appendChild(card);
  }
  elements.knowledgeCount.textContent = data.rag.documents;
}

function connectSocket() {
  const protocol = window.location.protocol === "https:" ? "wss" : "ws";
  state.socket = new WebSocket(`${protocol}://${window.location.host}/ws/chat`);
  state.socket.addEventListener("open", () => {
    if (state.reconnectTimer) {
      clearTimeout(state.reconnectTimer);
      state.reconnectTimer = null;
    }
  });
  state.socket.addEventListener("message", (event) => {
    const data = JSON.parse(event.data);
    if (data.type === "token") {
      const body = state.currentAssistantNode?.querySelector(".message-body");
      if (body) {
        body.textContent += data.content;
        state.lastAssistantMessage = body.textContent;
        elements.chatLog.scrollTop = elements.chatLog.scrollHeight;
      }
      return;
    }
    if (data.type === "done") {
      state.lastAssistantMessage = data.content || state.lastAssistantMessage;
      if (state.conversationMode) {
        void speakAssistantAndResume();
      } else {
        setVoiceState("Idle");
      }
      return;
    }
    if (data.type === "error") {
      addMessage("system", data.message);
      setVoiceState("Idle");
    }
  });
  state.socket.addEventListener("close", () => {
    state.reconnectTimer = window.setTimeout(connectSocket, 1500);
  });
  state.socket.addEventListener("error", () => {
    addMessage("system", "Live socket disconnected. Falling back to HTTP until it reconnects.");
  });
}

async function sendChatFallback(message) {
  const response = await fetch("/chat", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      message,
      model: elements.modelSelect.value,
      system_prompt: elements.systemPromptInput.value.trim() || undefined,
      stream: false,
    }),
  });
  const data = await response.json();
  const body = state.currentAssistantNode?.querySelector(".message-body");
  if (body) {
    body.textContent = data.response || "No response returned.";
    state.lastAssistantMessage = body.textContent;
  }
  if (state.conversationMode) {
    await speakAssistantAndResume();
  } else {
    setVoiceState("Idle");
  }
}

async function sendChat(message) {
  if (!message.trim()) {
    return;
  }
  addMessage("user", message);
  renderAssistantPlaceholder();
  setVoiceState("Processing");
  if (!state.socket || state.socket.readyState !== WebSocket.OPEN) {
    await sendChatFallback(message);
    elements.chatInput.value = "";
    return;
  }
  state.socket.send(JSON.stringify({
    message,
    model: elements.modelSelect.value,
    system_prompt: elements.systemPromptInput.value.trim() || undefined,
  }));
  elements.activeModelLabel.textContent = elements.modelSelect.value;
  elements.chatInput.value = "";
}

async function ensureMediaStream() {
  if (state.mediaStream) {
    return state.mediaStream;
  }
  state.mediaStream = await navigator.mediaDevices.getUserMedia({ audio: true });
  state.audioContext = new AudioContext();
  const source = state.audioContext.createMediaStreamSource(state.mediaStream);
  state.analyser = state.audioContext.createAnalyser();
  state.analyser.fftSize = 2048;
  source.connect(state.analyser);
  return state.mediaStream;
}

function stopSilenceMonitor() {
  if (state.silenceTimer) {
    clearTimeout(state.silenceTimer);
    state.silenceTimer = null;
  }
  state.silenceStartedAt = null;
}

function monitorSilence() {
  if (!state.analyser || !state.mediaRecorder || state.mediaRecorder.state !== "recording") {
    return;
  }

  const buffer = new Uint8Array(state.analyser.fftSize);
  state.analyser.getByteTimeDomainData(buffer);
  let sum = 0;
  for (let index = 0; index < buffer.length; index += 1) {
    const centered = (buffer[index] - 128) / 128;
    sum += centered * centered;
  }
  const rms = Math.sqrt(sum / buffer.length);
  const silent = rms < 0.02;

  if (silent) {
    if (!state.silenceStartedAt) {
      state.silenceStartedAt = Date.now();
    }
    if (Date.now() - state.silenceStartedAt > 1400) {
      state.mediaRecorder.stop();
      return;
    }
  } else {
    state.silenceStartedAt = null;
  }

  state.silenceTimer = window.setTimeout(monitorSilence, 150);
}

async function startRecording() {
  const stream = await ensureMediaStream();
  state.recordedChunks = [];
  state.mediaRecorder = new MediaRecorder(stream);
  state.mediaRecorder.ondataavailable = (event) => {
    if (event.data.size > 0) {
      state.recordedChunks.push(event.data);
    }
  };
  state.mediaRecorder.onstop = async () => {
    stopSilenceMonitor();
    setVoiceState("Processing");
    const blob = new Blob(state.recordedChunks, { type: "audio/webm" });
    const formData = new FormData();
    formData.append("file", blob, "recording.webm");
    try {
      const response = await fetch("/transcribe", { method: "POST", body: formData });
      const data = await response.json();
      if (data.error) {
        addMessage("system", data.error);
        setVoiceState("Idle");
      } else if (data.text) {
        await sendChat(data.text);
      } else {
        addMessage("system", "Transcription completed but returned no text.");
        setVoiceState("Idle");
      }
    } catch (error) {
      addMessage("system", `Transcription failed: ${error.message}`);
      setVoiceState("Idle");
    }
  };
  state.mediaRecorder.start();
  setVoiceState("Listening");
  monitorSilence();
}

async function toggleRecording() {
  if (state.mediaRecorder && state.mediaRecorder.state === "recording") {
    state.mediaRecorder.stop();
    return;
  }
  await startRecording();
}

async function speakLastMessage() {
  if (!state.lastAssistantMessage) {
    return;
  }
  setVoiceState("Speaking");
  state.isAssistantSpeaking = true;
  const response = await fetch("/speak", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      text: state.lastAssistantMessage,
      voice: elements.voiceModelInput.value.trim() || undefined,
    }),
  });
  const data = await response.json();
  if (data.audio_url) {
    elements.audioPlayer.src = data.audio_url;
    await elements.audioPlayer.play();
    elements.audioPlayer.onended = async () => {
      state.isAssistantSpeaking = false;
      if (state.conversationMode) {
        await startRecording();
      } else {
        setVoiceState("Idle");
      }
    };
  } else {
    addMessage("system", data.message || "Speech synthesis unavailable.");
    state.isAssistantSpeaking = false;
    setVoiceState("Idle");
  }
}

async function speakAssistantAndResume() {
  if (!state.lastAssistantMessage) {
    setVoiceState("Idle");
    return;
  }
  await speakLastMessage();
}

async function uploadFiles(fileList) {
  for (const file of fileList) {
    elements.uploadStatus.textContent = `Indexing ${file.name}...`;
    const formData = new FormData();
    formData.append("file", file);
    const response = await fetch("/documents", { method: "POST", body: formData });
    const data = await response.json();
    elements.uploadStatus.textContent = `${data.filename} indexed.`;
  }
  await refreshDocuments();
}

async function clearHistory() {
  await fetch("/memory", { method: "DELETE" });
  elements.chatLog.innerHTML = "";
  state.lastAssistantMessage = "";
  elements.messageCount.textContent = "0";
  addMessage("system", "Conversation memory cleared.");
}

async function downloadHistory() {
  const response = await fetch("/memory");
  const data = await response.json();
  const blob = new Blob([JSON.stringify(data.history, null, 2)], { type: "application/json" });
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = "voice-agent-history.json";
  anchor.click();
  URL.revokeObjectURL(url);
}

function setupPanels() {
  document.querySelectorAll(".nav-item").forEach((button) => {
    button.addEventListener("click", () => {
      document.querySelectorAll(".nav-item").forEach((item) => item.classList.remove("is-active"));
      document.querySelectorAll("#chat-panel, #knowledge-panel, #settings-panel").forEach((panel) => {
        panel.classList.add("hidden-panel");
        panel.classList.remove("panel-active");
      });
      button.classList.add("is-active");
      const target = document.getElementById(button.dataset.panel);
      target.classList.remove("hidden-panel");
      target.classList.add("panel-active");
    });
  });
}

function bindEvents() {
  elements.chatForm.addEventListener("submit", (event) => {
    event.preventDefault();
    void sendChat(elements.chatInput.value);
  });
  elements.micButton.addEventListener("click", () => {
    void toggleRecording();
  });
  elements.speakLast.addEventListener("click", () => {
    void speakLastMessage();
  });
  elements.conversationToggle.addEventListener("click", () => {
    state.conversationMode = !state.conversationMode;
    elements.conversationToggle.textContent = state.conversationMode ? "Two-Way Mode On" : "Two-Way Mode Off";
    elements.conversationToggle.classList.toggle("is-active", state.conversationMode);
    if (state.conversationMode && (!state.mediaRecorder || state.mediaRecorder.state !== "recording") && !state.isAssistantSpeaking) {
      void startRecording();
    }
  });
  elements.documentInput.addEventListener("change", (event) => uploadFiles(event.target.files));
  elements.dropzone.addEventListener("dragover", (event) => {
    event.preventDefault();
    elements.dropzone.classList.add("is-dragging");
  });
  elements.dropzone.addEventListener("dragleave", () => elements.dropzone.classList.remove("is-dragging"));
  elements.dropzone.addEventListener("drop", (event) => {
    event.preventDefault();
    elements.dropzone.classList.remove("is-dragging");
    uploadFiles(event.dataTransfer.files);
  });
  elements.clearHistory.addEventListener("click", clearHistory);
  elements.downloadHistory.addEventListener("click", downloadHistory);
}

async function init() {
  setupPanels();
  bindEvents();
  connectSocket();
  addMessage("assistant", "Local Voice AI ready. Connect your local runtimes to enable full voice, LLM, and RAG execution.");
  await refreshStatus();
  elements.activeModelLabel.textContent = elements.modelSelect.value || elements.activeModelLabel.textContent;
}

init();
