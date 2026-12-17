/**
 * Multi-turn RAG chat, step execution timing, and admin policy ingestion controller.
 */

import { ApiClient } from "./api.js?v=2";

const api = new ApiClient();
const SESSION_KEY = "rag_session_id";

function getOrCreateSessionId() {
  let id = localStorage.getItem(SESSION_KEY);
  if (!id) {
    id = crypto.randomUUID ? crypto.randomUUID() : `sess-${Date.now()}`;
    localStorage.setItem(SESSION_KEY, id);
  }
  return id;
}

function resetSessionId() {
  const id = crypto.randomUUID ? crypto.randomUUID() : `sess-${Date.now()}`;
  localStorage.setItem(SESSION_KEY, id);
  return id;
}

export async function initChatPage() {
  if (!api.getToken()) {
    window.location.href = "auth.html";
    return;
  }

  try {
    const user = await api.getMe();
    document.getElementById("user-badge").textContent = `${user.full_name} (${user.email})`;
  } catch {
    api.clearToken();
    window.location.href = "auth.html";
    return;
  }

  document.getElementById("chat-form").addEventListener("submit", handleChatSubmit);
  document.getElementById("logout-btn").addEventListener("click", () => {
    api.clearToken();
    window.location.href = "auth.html";
  });

  document.getElementById("new-chat-btn").addEventListener("click", () => {
    resetSessionId();
    const container = document.getElementById("chat-messages");
    container.innerHTML = `<div class="empty-state">Started a new session. Ask any policy question (English or Arabic).</div>`;
    renderTimings({});
    document.getElementById("meta-info").classList.add("hidden");
  });

  // Admin policy ingestion modal controls
  const modal = document.getElementById("ingest-modal");
  document.getElementById("open-ingest-btn").addEventListener("click", () => {
    document.getElementById("ingest-status").className = "status-message hidden";
    modal.classList.remove("hidden");
  });
  document.getElementById("close-ingest-btn").addEventListener("click", () => {
    modal.classList.add("hidden");
  });
  document.getElementById("ingest-form").addEventListener("submit", handleIngestSubmit);

  await loadHistory();
}

async function loadHistory() {
  const sessionId = getOrCreateSessionId();
  try {
    const turns = await api.getHistory(sessionId);
    if (!Array.isArray(turns) || turns.length === 0) return;

    const container = document.getElementById("chat-messages");
    container.innerHTML = "";
    for (const turn of turns) {
      renderMessage(turn.role, turn.content);
      if (turn.timings) {
        renderTimings(turn.timings);
      }
    }
  } catch {
    // Ignore history load errors if backend RAG/history is not populated yet
  }
}

export async function handleChatSubmit(event) {
  event.preventDefault();
  const input = document.getElementById("query-input");
  const sendBtn = document.getElementById("send-btn");
  const query = input.value.trim();
  if (!query) return;

  const sessionId = getOrCreateSessionId();
  renderMessage("user", query);
  input.value = "";
  sendBtn.disabled = true;

  try {
    const data = await api.sendChat(sessionId, query, "auto");
    renderMessage("assistant", data.answer, data.citations || []);
    renderTimings(data.timings || {});

    const metaInfo = document.getElementById("meta-info");
    document.getElementById("meta-intent").textContent = data.intent || "-";
    document.getElementById("meta-model").textContent = data.model_used || "-";
    metaInfo.classList.remove("hidden");
  } catch (err) {
    renderMessage("assistant", `Error: ${err.message}`);
  } finally {
    sendBtn.disabled = false;
    input.focus();
  }
}

async function handleIngestSubmit(event) {
  event.preventDefault();
  const fileInput = document.getElementById("ingest-file");
  const docId = document.getElementById("ingest-doc-id").value.trim();
  const title = document.getElementById("ingest-title-input").value.trim();
  const version = document.getElementById("ingest-version").value.trim();
  const statusEl = document.getElementById("ingest-status");
  const submitBtn = document.getElementById("ingest-submit-btn");

  const file = fileInput.files?.[0];
  if (!file) return;

  submitBtn.disabled = true;
  statusEl.className = "status-message hidden";

  try {
    const res = await api.ingestFile(file, docId, title, version);
    statusEl.textContent = `Indexed "${res.doc_id}" (${res.chunks_indexed} chunks in ${res.embedding_ms.toFixed(1)} ms).`;
    statusEl.className = "status-message success";
    event.target.reset();
  } catch (err) {
    statusEl.textContent = err.message || "Ingestion failed.";
    statusEl.className = "status-message error";
  } finally {
    submitBtn.disabled = false;
  }
}

export function renderMessage(role, content, citations = []) {
  const container = document.getElementById("chat-messages");
  const emptyState = container.querySelector(".empty-state");
  if (emptyState) emptyState.remove();

  const msgEl = document.createElement("div");
  msgEl.className = `message ${role}`;
  msgEl.setAttribute("dir", "auto");
  msgEl.textContent = content;

  if (Array.isArray(citations) && citations.length > 0) {
    const citBox = document.createElement("div");
    citBox.className = "citations";
    for (const c of citations) {
      const chip = document.createElement("span");
      chip.className = "citation-chip";
      const ver = c.version ? ` v${c.version}` : "";
      chip.textContent = `${c.title}${ver} (${Number(c.score).toFixed(2)})`;
      citBox.appendChild(chip);
    }
    msgEl.appendChild(citBox);
  }

  container.appendChild(msgEl);
  container.scrollTop = container.scrollHeight;
}

export function renderTimings(timings) {
  const list = document.getElementById("timings-list");
  const spans = list.querySelectorAll("span[data-step]");
  for (const span of spans) {
    const key = span.getAttribute("data-step");
    const val = timings?.[key];
    span.textContent = typeof val === "number" ? `${val.toFixed(1)} ms` : "-";
  }
}

if (document.readyState === "loading") {
  document.addEventListener("DOMContentLoaded", initChatPage);
} else {
  initChatPage();
}
