/**
 * Multi-turn RAG chat, step execution timing, and admin policy ingestion controller.
 */

import { ApiClient } from "./api.js?v=5";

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

  const startNewChat = async () => {
    resetSessionId();
    const container = document.getElementById("chat-messages");
    container.innerHTML = `<div class="empty-state">Started a new session. Ask any policy question (English or Arabic).</div>`;
    renderTimings({});
    document.getElementById("meta-info").classList.add("hidden");
    await loadSessions();
  };

  document.getElementById("new-chat-btn").addEventListener("click", startNewChat);
  document.getElementById("sidebar-new-chat-btn")?.addEventListener("click", startNewChat);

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

  for (const chip of document.querySelectorAll(".prompt-chip")) {
    chip.addEventListener("click", () => {
      const prompt = chip.getAttribute("data-prompt") || "";
      const input = document.getElementById("query-input");
      input.value = prompt;
      document.getElementById("chat-form").requestSubmit();
    });
  }

  await Promise.all([loadSessions(), loadHistory()]);
}

async function loadSessions() {
  const listEl = document.getElementById("sessions-list");
  if (!listEl) return;

  const activeId = getOrCreateSessionId();
  try {
    const sessions = await api.getSessions();
    if (!Array.isArray(sessions) || sessions.length === 0) {
      listEl.innerHTML = `<li class="sessions-empty">No saved chats yet</li>`;
      return;
    }

    listEl.innerHTML = "";
    for (const sess of sessions) {
      const li = document.createElement("li");
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = `session-item${sess.session_id === activeId ? " active" : ""}`;
      btn.setAttribute("dir", "auto");
      const titleText = String(sess.title || "New Chat").trim();
      btn.textContent = titleText.length > 42 ? `${titleText.slice(0, 42)}...` : titleText;
      btn.title = titleText;

      btn.addEventListener("click", async () => {
        localStorage.setItem(SESSION_KEY, sess.session_id);
        await Promise.all([loadSessions(), loadHistory()]);
      });

      li.appendChild(btn);
      listEl.appendChild(li);
    }
  } catch {
    // Keep existing list on transient error
  }
}

async function loadHistory() {
  const sessionId = getOrCreateSessionId();
  const container = document.getElementById("chat-messages");
  try {
    const turns = await api.getHistory(sessionId);
    if (!Array.isArray(turns) || turns.length === 0) {
      container.innerHTML = `<div class="empty-state">Ask any question about return, refund, shipping, or privacy policies (English or Arabic).</div>`;
      return;
    }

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

  const simulateVectorDbFailure = document.getElementById("sim-vector-db-fail")?.checked || false;
  const simulateLlmFailure = document.getElementById("sim-llm-fail")?.checked || false;

  const sessionId = getOrCreateSessionId();
  renderMessage("user", query);
  input.value = "";
  sendBtn.disabled = true;

  const { msgEl, bodyEl } = createAssistantStreamBubble();
  let streamedText = "";

  try {
    await api.sendChatStream(
      sessionId,
      query,
      {
        language: "auto",
        simulateVectorDbFailure,
        simulateLlmFailure,
      },
      {
        onStatus: (step) => {
          if (!streamedText) {
            bodyEl.textContent = step;
          }
        },
        onToken: (token) => {
          streamedText += token;
          bodyEl.textContent = streamedText;
          const container = document.getElementById("chat-messages");
          container.scrollTop = container.scrollHeight;
        },
        onDone: async (data) => {
          finalizeAssistantBubble(msgEl, bodyEl, data);
          renderTimings(data.timings || {});
          const metaInfo = document.getElementById("meta-info");
          document.getElementById("meta-intent").textContent = data.intent || "-";
          document.getElementById("meta-model").textContent = data.model_used || "-";
          metaInfo.classList.remove("hidden");
          await loadSessions();
        },
      }
    );
  } catch (err) {
    bodyEl.textContent = `Error: ${err.message}`;
  } finally {
    sendBtn.disabled = false;
    input.focus();
  }
}

function createAssistantStreamBubble() {
  const container = document.getElementById("chat-messages");
  const emptyState = container.querySelector(".empty-state");
  if (emptyState) emptyState.remove();

  const msgEl = document.createElement("div");
  msgEl.className = "message assistant";
  msgEl.setAttribute("dir", "auto");

  const bodyEl = document.createElement("div");
  bodyEl.className = "message-body";
  bodyEl.textContent = "Thinking...";
  msgEl.appendChild(bodyEl);

  container.appendChild(msgEl);
  container.scrollTop = container.scrollHeight;
  return { msgEl, bodyEl };
}

function finalizeAssistantBubble(msgEl, bodyEl, data) {
  bodyEl.textContent = data.answer || bodyEl.textContent;
  appendCitationsAndStats(msgEl, data.citations || [], {
    timings: data.timings,
    tokenUsage: data.token_usage,
    modelUsed: data.model_used,
  });
  const container = document.getElementById("chat-messages");
  container.scrollTop = container.scrollHeight;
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

export function renderMessage(role, content, citations = [], meta = {}) {
  const container = document.getElementById("chat-messages");
  const emptyState = container.querySelector(".empty-state");
  if (emptyState) emptyState.remove();

  const msgEl = document.createElement("div");
  msgEl.className = `message ${role}`;
  msgEl.setAttribute("dir", "auto");

  const bodyEl = document.createElement("div");
  bodyEl.className = "message-body";
  bodyEl.textContent = content;
  msgEl.appendChild(bodyEl);

  if (role === "assistant") {
    appendCitationsAndStats(msgEl, citations, meta);
  }

  container.appendChild(msgEl);
  container.scrollTop = container.scrollHeight;
}

function appendCitationsAndStats(msgEl, citations = [], meta = {}) {
  if (Array.isArray(citations) && citations.length > 0) {
    const details = document.createElement("details");
    details.className = "chunks-drawer";

    const summary = document.createElement("summary");
    summary.textContent = `Retrieved Chunks (${citations.length})`;
    details.appendChild(summary);

    const listEl = document.createElement("div");
    listEl.className = "chunks-list";

    for (const c of citations) {
      const card = document.createElement("div");
      card.className = "chunk-card";

      const header = document.createElement("div");
      header.className = "chunk-header";
      const ver = c.version ? ` v${c.version}` : "";
      const fileLabel = c.file_name ? ` • ${c.file_name}` : "";
      const vecLabel = typeof c.vector_score === "number" ? ` | vec: ${c.vector_score.toFixed(2)}` : "";
      header.textContent = `${c.title}${ver}${fileLabel} (rerank: ${Number(c.score).toFixed(2)}${vecLabel})`;

      const textEl = document.createElement("div");
      textEl.className = "chunk-text";
      textEl.setAttribute("dir", "auto");
      textEl.textContent = c.text || c.snippet || "";

      card.appendChild(header);
      card.appendChild(textEl);
      listEl.appendChild(card);
    }

    details.appendChild(listEl);
    msgEl.appendChild(details);
  }

  if (meta.timings || meta.tokenUsage) {
    const statsEl = document.createElement("div");
    statsEl.className = "message-stats";
    const totalMs = typeof meta.timings?.total_ms === "number" ? `${meta.timings.total_ms.toFixed(1)} ms` : "-";
    const calls = meta.tokenUsage?.llm_calls ?? 0;
    const pTok = meta.tokenUsage?.prompt_tokens ?? 0;
    const cTok = meta.tokenUsage?.completion_tokens ?? 0;
    const tTok = meta.tokenUsage?.total_tokens ?? 0;
    const modelStr = meta.modelUsed ? ` • ${meta.modelUsed}` : "";
    statsEl.textContent = `Time: ${totalMs} • LLM calls: ${calls} • Tokens: ${pTok} in / ${cTok} out (${tTok} total)${modelStr}`;
    msgEl.appendChild(statsEl);
  }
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
