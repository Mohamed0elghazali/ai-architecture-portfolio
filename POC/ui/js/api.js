/**
 * API client for FastAPI backend (/api/auth/* and /api/rag/*).
 */

const TOKEN_KEY = "rag_access_token";

export class ApiClient {
  constructor(baseUrl = "/api") {
    this.baseUrl = baseUrl;
  }

  getToken() {
    return localStorage.getItem(TOKEN_KEY);
  }

  setToken(token) {
    localStorage.setItem(TOKEN_KEY, token);
  }

  clearToken() {
    localStorage.removeItem(TOKEN_KEY);
  }

  async _request(path, options = {}) {
    const headers = new Headers(options.headers || {});
    const token = this.getToken();

    if (token) {
      headers.set("Authorization", `Bearer ${token}`);
    }
    if (options.body && !(options.body instanceof FormData) && !headers.has("Content-Type")) {
      headers.set("Content-Type", "application/json");
    }

    let response;
    try {
      response = await fetch(`${this.baseUrl}${path}`, {
        ...options,
        headers,
      });
    } catch {
      throw new Error("Cannot reach backend API (/api). Make sure Docker backend & nginx are running.");
    }

    const isJson = response.headers.get("content-type")?.includes("application/json");
    const data = isJson ? await response.json() : await response.text();

    if (!response.ok) {
      const p = window.location.pathname;
      const onAuthPage = p === "/" || p.endsWith("auth.html") || p.endsWith("register.html");
      if (response.status === 401 && !onAuthPage) {
        this.clearToken();
        window.location.href = "auth.html";
      }
      const message = typeof data === "object" && data?.detail ? data.detail : `Request failed (${response.status})`;
      throw new Error(message);
    }

    return data;
  }

  async register(fullName, email, password) {
    return this._request("/auth/register", {
      method: "POST",
      body: JSON.stringify({ full_name: fullName, email, password }),
    });
  }

  async login(email, password) {
    const data = await this._request("/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    });
    if (data?.access_token) {
      this.setToken(data.access_token);
    }
    return data;
  }

  async getMe() {
    return this._request("/auth/me", { method: "GET" });
  }

  async sendChat(sessionId, query, options = {}) {
    return this._request("/rag/chat", {
      method: "POST",
      body: JSON.stringify({
        session_id: sessionId,
        query,
        language: options.language || "auto",
        simulate_vector_db_failure: Boolean(options.simulateVectorDbFailure),
        simulate_llm_failure: Boolean(options.simulateLlmFailure),
      }),
    });
  }

  async sendChatStream(sessionId, query, options = {}, handlers = {}) {
    const headers = new Headers({ "Content-Type": "application/json" });
    const token = this.getToken();
    if (token) {
      headers.set("Authorization", `Bearer ${token}`);
    }

    const response = await fetch(`${this.baseUrl}/rag/chat/stream`, {
      method: "POST",
      headers,
      body: JSON.stringify({
        session_id: sessionId,
        query,
        language: options.language || "auto",
        simulate_vector_db_failure: Boolean(options.simulateVectorDbFailure),
        simulate_llm_failure: Boolean(options.simulateLlmFailure),
      }),
    });

    if (!response.ok) {
      if (response.status === 401) {
        this.clearToken();
        window.location.href = "auth.html";
      }
      throw new Error(`Stream request failed (${response.status})`);
    }

    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";

    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });

      const events = buffer.split("\n\n");
      buffer = events.pop() || "";

      for (const rawEvent of events) {
        const line = rawEvent
          .split("\n")
          .find((l) => l.startsWith("data: "));
        if (!line) continue;

        const evt = JSON.parse(line.slice(6));
        if (evt.type === "status" && handlers.onStatus) {
          handlers.onStatus(evt.step);
        } else if (evt.type === "token" && handlers.onToken) {
          handlers.onToken(evt.content);
        } else if (evt.type === "done" && handlers.onDone) {
          handlers.onDone(evt.payload);
        }
      }
    }
  }

  async ingestFile(file, docId = "", title = "", version = "1.0") {
    const formData = new FormData();
    formData.append("file", file);
    if (docId) formData.append("doc_id", docId);
    if (title) formData.append("title", title);
    formData.append("version", version || "1.0");

    return this._request("/rag/ingest/file", {
      method: "POST",
      body: formData,
    });
  }

  async getSessions() {
    return this._request("/rag/sessions", {
      method: "GET",
    });
  }

  async getHistory(sessionId) {
    return this._request(`/rag/history/${encodeURIComponent(sessionId)}`, {
      method: "GET",
    });
  }
}
