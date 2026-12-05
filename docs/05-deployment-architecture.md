# Session 5 Mini Project: Service Deployment Architecture (E-Commerce Policy & Refund Assistant)

Builds on Session 4 and keeps the same component names. 2 pages: Deployment Overview, and Service Details with Path A Ingestion on top and Path B Query/RAG below.

![Fig. 1 - Deployment Overview](../diagrams/05-session-5-1%20-%20Deployment%20Overview.png)

![Fig. 2 - Service Details (Ingestion + Query)](../diagrams/05-session-5-2%20-%20Service%20Details%20%28Ingestion%20%2B%20Query%29.png)

## 1. Deployment View

- **Services:** the **Ingestion Service** (parse, chunk, tag) and the **Query (RAG) Service** are separate. Both call one shared **Embedding Service**.
- **Data stores:** Object Storage (versioned raw documents), Vector DB (Qdrant), Doc Registry (Postgres), and a **Chatbot DB** (Postgres) that stores each turn by `conversation_id`. For high availability, the Vector DB and both Postgres databases each run with a **replica** (primary + standby, or a 3-node Qdrant cluster with replication factor 2). Object Storage is already redundant.
- **LLM layer (target state):** an internal **LLM Gateway** with provider adapters (Groq primary, private Qwen cluster as failover). **It is not built on Day 1.** Day 1 uses a thin wrapper in the RAG Service with one primary and one failover adapter (see Section 4).
- **Outage fallback:** if the Vector DB is down, a rule-based fallback answers from FAQ or canned replies and shows a support link.

## 2. Four-Perspective Review

1. **Security**
   - The Safeguard still masks PII at runtime in user input, logs, and output, as a second layer.
   - All stores, the Embedding Service, and the Qwen cluster are hosted in-country (PDPL). Groq receives only masked, retrieved policy text. If policy forbids that, route everything to Qwen.
2. **Performance**
   - Ingestion is bursty and CPU-heavy (OCR/VLM, embedding), and queries are latency-bound (p95 first token <= 1.5 s). Splitting them lets each scale on its own.
   - The Embedding Service is shared so query and document vectors use the same model and one warm instance serves both.
   - **GPU VRAM budget for Qwen:** total = weights + KV-cache + overhead. For example, a 7B model in FP16 needs about 14 GB for weights. The KV-cache grows with `tokens x concurrent requests`, so reserve about 30% of VRAM for it. Cap context length and concurrency, and quantize (INT8/4-bit) if the cache does not fit.
3. **Availability**
   - **Replicas:** the Vector DB and Postgres replicas take over automatically if the primary fails (Postgres standby is promoted, Qdrant serves from the replica shard). Replicas sit in the same country, in a different availability zone, and are also covered by PDPL hosting rules.
   - **Vector DB down (all replicas):** a health check flips a flag. RAG queries go to the rule-based fallback (no tokens spent), while non-RAG queries such as small talk keep working. An alert is sent to on-call.
   - **LLM provider down:** the health check (timeouts and error rate) marks Groq unhealthy, sends traffic to Qwen, raises an alert, and retries Groq after a cool-down. On Day 1 the thin wrapper does this. The full LLM Gateway takes over later.
4. **Evolution**
   - The Embedding Service and the LLM adapter interface (later the LLM Gateway) are behind stable APIs, so a future app (HR bot, product search) reuses them with no change to the RAG Service.
   - Swapping an LLM provider means adding one adapter, with no change to the prompts or business logic.
   - An embedding model upgrade builds a new collection and switches an alias.

## 3. Multi-Turn Context Engineering

- **Chat history strategy: hybrid (sliding window + compaction).**
  - Keep the last **6 turns verbatim**. When history passes **3,000 tokens**, summarize turns older than that window into a running summary (stored in the Chatbot DB).
  - A pure window loses early facts such as an order number. Pure summarization distorts short chats and costs an extra LLM call. The hybrid does neither on short chats and avoids overflow on long ones.
- **Query rewriting:**
  - The Query Rewriter turns the latest message plus the window and summary into one **standalone query**. For example, "and for sale items?" becomes "return policy for sale items". Only this query is embedded, never the raw transcript.
  - Compound questions ("return and warranty?") are split into 2 sub-queries, retrieved separately, and merged.
- **Conflicting turns:**
  - If a user contradicts an earlier turn (e.g. two different order dates), the bot asks a short clarification question.
  - A **Cross-Encoder reranker** then scores the K=20 candidates against the standalone query, and only the top 3-5 go to the LLM.

## 4. Bonus: Day-1 vs. Scale-Up

- **Defer the LLM Gateway (not implemented on Day 1):** use a thin wrapper with one primary and one failover adapter, with a simple health check. Build the full gateway (routing, cost tracking, rate limits) when a third provider or a second AI app appears.
- **Defer a dedicated Qwen GPU cluster:** start with a hosted failover. Add private GPUs when in-country policy blocks external providers, or monthly token spend exceeds the cost of reserved GPUs.
- **Replicas:** needed for production availability. On a pilot, a single instance with daily backups is acceptable. Add the Vector DB and Postgres replicas before go-live, or when the agreed uptime SLO is above 99.5%.
