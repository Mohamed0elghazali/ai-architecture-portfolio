# Capstone: AI Architecture Design (E-Commerce & Marketing Automation)

**Course:** AI Architecture Design, MLOps MENA Academy <br>
**Domain:** E-Commerce & Marketing Automation, combining real-time personalization/recommendations with a multi-turn Policy & Refund RAG assistant. <br>


> **Status legend:** DONE = content exists in the repo. DRAFT = written but needs review. TODO = missing, to be added here.

## 1. Deliverables Tracker

| Deliverable | Location | Status |
|---|---|---|
| Architecture document (6-8 pages, Sections A-E) | [`capstone/architecture-document.pdf`](architecture-document.pdf) | DONE (8 pages, built from this README) |
| Walkthrough slides (8-10 slides) | `capstone/walkthrough-slides.pdf` | TODO (built last) |
| Editable diagrams (.drawio + PNG/SVG) | [`diagrams/06-capstone-project.drawio`](../diagrams/06-capstone-project.drawio), see B.1 | DONE (C1, C2, C3) |
| ADR files (3+) | [`ADR/`](../ADR/) | DONE (6 ADRs, see A.5) |
| Runnable PoC + eval cases | `capstone/src/` | Deferred |
| 3-5 min demo video (link) | this README, Section 7 | Deferred |

## 2. Section A: Framing, Governance & ADRs

### A.1 Business goals (DONE, from Session 1)
- Raise CSAT to 85%.
- Raise conversion rate to 2.5%.
- Cut campaign preparation time by 80%.
- Grow active customers by 15%.
- **Non-goals:** reduce returns, increase annual profit, increase new customers.

### A.2 Assumptions (DONE, from Session 1)
- About 50 concurrent users, up to about 100 at peak (Ramadan, holidays).
- Personalization needs at least 10 transactions per user and existing user metadata.
- No AI/ML pipeline exists today. Campaigns and recommendations are manual.

### A.3 Ranked non-functional requirements (DONE, confirmed)
Session 1 had no ranked NFRs. This ranking is confirmed. When two NFRs conflict, the higher rank wins:

| Rank | NFR | Target | Source |
|---|---|---|---|
| 1 | Privacy and compliance (PDPL) | PII never reaches the LLM or logs unmasked; in-country hosting | Principle P3 |
| 2 | Answer correctness (policy RAG) | Grounded answers only, "I don't know" fallback | Session 4 |
| 3 | Latency | Recommendations < 200 ms; chat p95 full answer <= 5 s (answers capped at 350 tokens) | Sessions 1 and 5 |
| 4 | Availability | Fallback when Vector DB or LLM is down; replicas for production | Session 5 |
| 5 | Cost | Alert at 80% of monthly LLM cap | Session 1 ARB |

### A.4 Architecture principles (DONE, from Session 1)
Principles are rules that every design choice must respect. They settle disagreements, justify ADRs, and become checks in the ARB review.

| # | Principle | Business goal | Where it is applied |
|---|---|---|---|
| P1 | Personalization over Generalization | Conversion 2.5% | Recommendation Engine uses per-user features, not group averages ([ADR-0003](../ADR/0003-realtime-vs-batch.md)) |
| P2 | Human Oversight by Default | Campaign prep time -80% | Marketing approval before campaigns go live; Section E approval hooks |
| P3 | Privacy First (PDPL) | Active customers +15% | Input Safeguard masking, hash-on-write, in-country stores, masked prompts to the LLM ([ADR-0001](../ADR/0001-model-hosting.md), [ADR-0005](../ADR/0005-bidirectional-safeguards.md)) |
| P4 | Explainability over Black-Box | CSAT 85% | Answers cite the policy title and version; recommendations carry a reason |
| P5 | Security and Guardrails as a Component | Active customers +15% | Intent Gate, Input and Output Safeguards, Safeguard Config ([ADR-0005](../ADR/0005-bidirectional-safeguards.md)) |

### A.5 ADRs (DONE)
Each ADR is its own file in [`ADR/`](../ADR/). ADR-0001 and ADR-0002 supersede the Session 1 choices (Azure OpenAI, pgvector).

| ADR | Decision | Status |
|---|---|---|
| [0001](../ADR/0001-model-hosting.md) | Groq primary with in-country Qwen failover (SLA and quota checked) | Accepted |
| [0002](../ADR/0002-vector-database.md) | Qdrant, self-hosted, with a replica | Accepted |
| [0003](../ADR/0003-realtime-vs-batch.md) | Hybrid real-time and batch recommendations | Accepted |
| [0004](../ADR/0004-parent-child-chunking.md) | Parent-child chunking and embedding model pinning | Accepted |
| [0005](../ADR/0005-bidirectional-safeguards.md) | Intent Gate, bidirectional safeguards, tool boundaries | Accepted |
| [0006](../ADR/0006-modular-monolith-and-deferred-gateway.md) | Modular monolith, LLM Gateway deferred | Accepted |

### A.6 ARB and PDPL compliance checklist (DONE)
The ARB uses this list as the sign-off gate before go-live. The first 16 rows are the Session 1 checklist, and the last 4 are added by this design. [x] means the design covers it, and [ ] means it is a go-live step.

| Area | Status | Item | Enforced by |
|---|---|---|---|
| Security and privacy | [x] | PII encrypted at rest and in transit | TLS on all calls, encrypted storage, keys in [D.5](#d5-privacy-controls-consent-retention-and-keys) |
| | [x] | User consent before personalization | Consent flag checked by the Recommendation Engine and Campaign Service ([D.5](#d5-privacy-controls-consent-retention-and-keys)) |
| | [x] | Raw interaction logs kept 12 months at most | Nightly retention job ([D.5](#d5-privacy-controls-consent-retention-and-keys)) |
| | [x] | PII masked before the AI pipeline | Input and Output Safeguards ([ADR-0005](../ADR/0005-bidirectional-safeguards.md)), Flink masking, hash-on-write |
| | [x] | RBAC on all components | Role matrix in [E.1](#e1-read-only-tool-contracts-rbac) |
| AI evaluation | [x] | Recommendations tested offline (precision@k) | [D.3](#d3-offline-evaluation-and-release-gates) |
| | [x] | Hallucination and brand-voice tests | Golden set and tone cases ([D.3](#d3-offline-evaluation-and-release-gates)) |
| | [x] | Rule-based fallback when confidence is low | [C.4](#c4-outage-fallbacks-done), [ADR-0003](../ADR/0003-realtime-vs-batch.md) |
| Cost and performance | [x] | LLM cost alert at 80% of the cap | [ADR-0001](../ADR/0001-model-hosting.md), [D.4](#d4-online-monitoring-and-feedback-loop) |
| | [x] | Recommendations under 200 ms | 190 ms budget in [C.3](#c3-hop-by-hop-p95-latency-budget-done) |
| Human oversight | [x] | Campaign drafts need marketing approval | Approval gate in [E.3](#e3-state-and-hitl-approval-hooks) (text only, not drawn) |
| | [x] | Next-best actions are suggestions only | Action class `suggest` in [E.3](#e3-state-and-hitl-approval-hooks) |
| | [x] | Override for any AI decision | Cancel and kill switch in [E.3](#e3-state-and-hitl-approval-hooks) |
| Review outcome | [ ] | All HIGH-risk items resolved | Go-live step |
| | [ ] | Sign-off by Architecture Lead, Security Officer, Marketing Owner, DPO | Go-live step |
| | [ ] | Next ARB review 3 months after launch | Schedule at go-live |
| Added by this design | [x] | Only masked text goes to the external LLM | [ADR-0001](../ADR/0001-model-hosting.md), [ADR-0005](../ADR/0005-bidirectional-safeguards.md) |
| | [x] | Groq regional processing and data terms confirmed in writing | Confirmed by the project owner; see [ADR-0001](../ADR/0001-model-hosting.md), condition 2 |
| | [x] | No write or refund tools for the assistant | [ADR-0005](../ADR/0005-bidirectional-safeguards.md) |
| | [x] | Vector DB and Postgres replicas before go-live | [ADR-0002](../ADR/0002-vector-database.md), [ADR-0006](../ADR/0006-modular-monolith-and-deferred-gateway.md) |

**Summary:** 17 of 20 items are covered. The 3 open items are go-live steps: the HIGH-risk review, the sign-off, and the 3-month review.

## 3. Section B: End-to-End Architecture and C4 Diagrams

### B.1 Diagram inventory

**Editable source:** [`diagrams/06-capstone-project.drawio`](../diagrams/06-capstone-project.drawio). One draw.io file with the three views below, using one set of component names.

| View | PNG export | Built from | Status |
|---|---|---|---|
| C1 Context | [C1 Context.png](<../diagrams/06-capstone-project-C1. Context.png>) | New: users, e-commerce app, AI Platform, catalog/orders/CRM, Groq, local LLM | DONE |
| C2 Containers (service deployment) | [C2 Containers.png](<../diagrams/06-capstone-project-C2. Containers.png>) | Session 5 overview plus the Session 1 and Session 2 services | DONE |
| C3 Components (dual-path: Ingestion vs. Inference) | [C3 Components.png](<../diagrams/06-capstone-project-C3. Components.png>) | Session 5 details sheet (supersedes Session 4) | DONE |

#### C1 Context
Who uses the system and what it talks to: End User, E-commerce App, AI Platform, Catalog/Orders/CRM (read-only for the AI Platform), Groq (masked prompts only) and a local LLM as failover, all inside the in-country PDPL boundary except Groq.

![C1 Context](<../diagrams/06-capstone-project-C1. Context.png>)

#### C2 Containers
The services and data stores behind the AI Platform: personalization (Recommendation Engine, Feature Store, Kafka, Flink, Airflow), campaigns, the Ingestion Service and RAG Service as single blocks, an Embed Adapter and an LLM Adapter, and Primary + Replica pairs for the Vector DB, Chatbot DB and Doc Registry DB. The two RAG blocks are expanded in C3.

![C2 Containers](<../diagrams/06-capstone-project-C2. Containers.png>)

#### C3 Components
Detail of the Ingestion Service (Path A, offline) and the RAG Service (Path B, online), with numbered steps N1-N12 and R1-R23.

![C3 Components](<../diagrams/06-capstone-project-C3. Components.png>)

### B.2 Day-1 over-engineering check (DONE)
- Start as a **modular monolith**. Extract the ingestion and embedding worker first.
- **Defer** the full LLM Gateway (use a thin adapter with one primary and one failover) and the private Qwen GPU cluster.
- Replicas for the Vector DB and Postgres are required before go-live. A pilot can run on one instance with daily backups.

## 4. Section C: Data, Context Engineering and Capacity Sizing

### C.1 Chunking, metadata sync, model pinning (DONE, Session 4)
- Parent-child chunking. Children are embedded, parents go to the LLM.
- Chunk metadata: `doc_id, version, chunk_id, parent_id, section, locale, effective_date, status`.
- The Doc Registry maps `doc_id` to hash to `chunk_ids`. Deletes remove chunks by `doc_id`. Old versions are marked `inactive`.
- `embedding_model_version` is stored with every vector. A model upgrade builds a new collection and switches an alias.
- Hard formats: OCR first, a VLM when OCR confidence is low or the layout is complex, and manual review for low confidence.

### C.2 Multi-turn history (DONE, Session 5)
- Chatbot DB (Postgres) stores turns by `conversation_id`.
- Hybrid strategy: last 6 turns verbatim, and a running summary of older turns once history passes 3,000 tokens.
- The Query Rewriter builds a standalone query and splits compound questions. Conflicts trigger a clarification question, then Cross-Encoder reranking.
- **Chatbot DB schema (Postgres, primary + replica):**

| Table | Columns | Notes |
|---|---|---|
| `conversations` | `conversation_id` (PK), `user_id_hash`, `channel`, `started_at`, `last_active_at`, `summary`, `summary_upto_seq` | The running summary of older turns lives here |
| `turns` | `turn_id` (PK), `conversation_id` (FK), `seq`, `role`, `content_masked`, `tokens`, `created_at`, `trace_id` | Index on (`conversation_id`, `seq`). Only masked text is stored. |

- **Compaction rule:** read the last 6 turns by `seq`. When the stored history passes 3,000 tokens, summarize the turns before them into `summary` and move `summary_upto_seq` forward. Older turns stay in `turns` for audit, subject to the retention limit (open ARB item).

### C.3 Hop-by-hop p95 latency budget (DONE)
**Basis (from [ADR-0001](../ADR/0001-model-hosting.md)):** one RAG turn makes two LLM calls: the Query Rewriter (800 input / 100 output tokens) and the answer (2,000 input / 350 output tokens: the answer is capped at 350 tokens). That is 2,800 in / 450 out, about 3,250 tokens per turn. Peak load is 100 users with one turn each every 20 s, which is 300 turns/min and 600 LLM requests/min. Each row is a p95 allocation for that hop, so the sum is conservative. These are design targets to validate in the PoC.

**RAG chat path (Groq primary), target: p95 full answer at or under 5 s**

| # | Hop | Budget (ms) | Note |
|---|---|---|---|
| 1 | Backend Service: auth, session, history read from Chatbot DB | 150 | |
| 2 | Intent Gate (rules + small classifier) | 80 | Small talk and off-topic stop here |
| 3 | Input Safeguard (injection, PII masking) | 80 | |
| 4 | Query Rewriter (LLM call, 800 in / 100 out, p95 incl. network) | 900 | Skipped on the first turn of a conversation (no history), so 0 |
| 5 | Query Embedding (Embedding Service, CPU, incl. call overhead) | 150 | |
| 6 | Vector DB top-K (K=20) | 100 | |
| 7 | Parent section fetch | 30 | |
| 8 | Cross-Encoder rerank (20 pairs, CPU) | 300 | |
| 9 | Build Context | 30 | |
| 10 | LLM first token (answer call, 2,000-token prompt, p95 incl. network and queueing) | 1,500 | Single largest hop |
| 11 | Output Safeguard on the first streamed chunk | 150 | Answer is released in checked sentence chunks |
| 12 | Network to client | 100 | |
| | **Total to first token** | **3,570** | Pre-LLM hops 1,820 + LLM first token 1,500 + output check and network 250 |

- **Full answer:** the answer is capped at 350 output tokens (`max_tokens`, [ADR-0001](../ADR/0001-model-hosting.md)). After the first chunk, 350 tokens at about 300 tokens/s (assumption for Groq) adds about 1.2 s, so the full answer lands near **4.7 s**, under the 5 s p95 target with about 0.3 s (5%) headroom. On the first turn of a conversation the Rewriter is skipped, so first token is about 2.7 s and the full answer about 3.9 s. Headroom is thin, so measure first token and generation speed first in the PoC.
- **Short-circuit path (canned reply):** hops 1, 2 and 12 only, about **330 ms**, with no Vector DB or LLM call ([ADR-0005](../ADR/0005-bidirectional-safeguards.md)).
- **Failover to Qwen:** Rewriter about 1,200 ms and first token about 2,000 ms, so first token is about **4.4 s**. A self-hosted node serving 64 streams gives roughly 40 tokens/s per stream (2,660 tokens/s total, see C.5), so 350 tokens take about 9 s and the 5 s target is **not met** on a fully loaded node. In failover, skip the Query Rewriter (use the last message plus the summary), which brings first token to about 3.2 s, stream the answer, and treat the failover target as degraded (full answer under about 10 s) with an alert.
- **Timeouts:** Vector DB 150 ms, then the rule-based fallback (C.4). LLM first token 2 s, then retry once and fail over ([ADR-0001](../ADR/0001-model-hosting.md)).

**Recommendation path (real time), target: 200 ms ([ADR-0003](../ADR/0003-realtime-vs-batch.md))**

| # | Hop | Budget (ms) |
|---|---|---|
| 1 | API Gateway in | 15 |
| 2 | Recommendation Engine + Feature Store lookup | 15 |
| 3 | Model Serving: user tower | 25 |
| 4 | Vector DB ANN search (k=500) | 30 |
| 5 | Model Serving: ranking | 40 |
| 6 | Business rules | 10 |
| 7 | E-commerce App: price and stock | 40 |
| 8 | API Gateway out | 15 |
| | **Total** | **190** |

If the Vector DB search passes 30 ms, the Recommendation Engine serves precomputed top-K or trending items (C.4). Headroom is only 10 ms, so this path is the one to measure first.

### C.4 Outage fallbacks (DONE)
- Vector DB fully down: rule-based, token-free fallback for RAG queries. Non-RAG queries keep working.
- LLM provider down: health check marks it unhealthy and traffic moves to the failover.
- Recommendations: fall back to precomputed top-K or trending items if the Vector DB exceeds 30 ms (Session 2).

### C.5 GPU, KV-cache and cost sizing (DONE, draft numbers to validate in the PoC)
Sizes the **Qwen failover** (and the primary, if [ADR-0001](../ADR/0001-model-hosting.md) later switches to Qwen) with **Qwen4-35B-A3B** ([Contabo](https://contabo.com/blog/what-is-qwen4/), [Spheron](https://www.spheron.network/blog/deploy-qwen4-35b-a3b-on-gpu-cloud-native-multimodal-moe-setu/)). Groq is hosted and needs no GPU from us.

**Model:** mixture of experts, 3-3.8B active per token but about **56B parameters resident**, so memory follows the total. Of 40 layers, only 10 grow a KV cache (2 KV heads x 256 dim). Checkpoints: BF16 114 GB, **official FP8 60.2 GB (chosen)**, Q4 about 35 GB. Check FP8 quality on our golden set (Section D).

**Memory:** VRAM = weights + KV cache + reserve, with 90% of the card usable.
- KV cache is about **20 KB per token** (my arithmetic), so 64 requests at 8K tokens need about **10.7 GB**. With a 5 GB reserve (assumption), that is **15.7 GB beyond the weights**.
- Concurrency: about 35 requests in flight at the worst-case peak by Little's law, so plan for **64**.

| Option | VRAM | Bandwidth | Free after FP8 weights | Fits 64 x 8K? | Decode (tokens/s, planning) | Verdict |
|---|---|---|---|---|---|---|
| 1 x RTX PRO 6000 | 96 GB | 1.79 TB/s | 26.2 GB | Yes | about 950 | Pilot only |
| 1 x H100 | 80 GB | 3.35 TB/s | 11.8 GB | No | about 1,780 | Test only |
| 2 x H100 | 160 GB | 3.35 TB/s each | 83.8 GB | Yes | about 3,000 | Alternative |
| **1 x H200** | 141 GB | 4.8 TB/s | 66.7 GB | Yes | about 2,550 | **Recommended** |

Decode speed is capped by memory bandwidth (planning figure = 50% of the ceiling; bandwidths are vendor specs, to confirm). Demand is about **750 tokens/s** at the realistic peak and **2,250 tokens/s** in the worst case (450 output tokens per turn, ADR-0001). Prefill is not the limit.

**Decision:** **1 x H200 with FP8** as the failover node. If Qwen becomes primary, run 2 nodes. Day 1 buys no GPU ([ADR-0006](../ADR/0006-modular-monolith-and-deferred-gateway.md)), and a hosted failover must come from a provider other than Groq.

**Cost, Groq vs. buying for on-premise.** Groq costs **$0.00124 per turn** ($124/month at 100k turns). Purchase prices are December 2026 US street prices before duty, VAT and shipping, so get an in-country quote: H200 NVL about $32K ([Thunder Compute](https://www.thundercompute.com/blog/nvidia-h200-pricing)), H100 about $25K-$40K, RTX PRO 6000 about $16K ([NVIDIA](https://marketplace.nvidia.com/en-us/enterprise/laptops-workstations/nvidia-rtx-pro-6000-blackwell-workstation-edition/)).

`Monthly = one-off / 36 + support + power`, with `support = one-off x 10% / 12` (spares, repairs, upkeep, admin time) and power about $90 per node. These rates are my assumptions. `Break-even = monthly / $0.00124`.

| Option | One-off | Monthly | Break-even vs. Groq |
|---|---|---|---|
| 1 x RTX PRO 6000 workstation (pilot) | about $23K | about $0.9K | about 0.74M turns/month |
| **1 x H200 node ($32K card + $15K host)** | about $47K | about $1.8K | about 1.4M turns/month |
| 2 x H200 nodes | about $94K | about $3.6K | about 2.9M turns/month |

Buying GPUs does not pay off on cost until volume passes about 1.4M turns/month for one node. The reason to buy is compliance and independence: an in-country rule or PDPL review that blocks the external provider ([ADR-0006](../ADR/0006-modular-monolith-and-deferred-gateway.md)). Budget about **$47K** for one failover node.

**CPU:** Embedding Service and reranker run on CPU, about 0.2 core-seconds per turn, so **2 replicas x 4 vCPU** gives high availability and about 8x headroom. A full re-index of 10,000 chunks takes about 2-8 minutes. Vector DB and Postgres nodes: **2 vCPU / 8 GB** each, primary + replica.

## 5. Section D: Security, Evaluations and Feedback Loop

### D.1 Threat model (DONE)
| Threat | Entry point | Control |
|---|---|---|
| Prompt injection | User input, retrieved documents | Input Safeguard, grounded prompt, Output Safeguard |
| PII leak (PDPL) | Input, logs, output, knowledge base | Hash-on-write upstream, runtime masking, log retention limit |
| Data poisoning | Upload Document Portal | RBAC, file validation, virus scan, version approval |
| Tool or data breach | Future tools (Round 2) | Read-only tools, RBAC, scoped credentials |
| Outbound data to an external LLM | LLM provider call | Masked prompts only, see [ADR-0001](../ADR/0001-model-hosting.md) and [ADR-0005](../ADR/0005-bidirectional-safeguards.md) |

### D.2 Bidirectional safeguards (DONE)
Input check: injection patterns, PII masking, length limits. Output check: grounding, PII scrub, tone. The Safeguard Config holds the guardrail rules and company tone.

### D.3 Offline evaluation and release gates (DONE)
- **Golden set: 80 questions.** 40 answerable policy questions, 10 multi-turn follow-ups, 10 unanswerable (expected "I don't know"), 10 injection or PII attempts, 10 small-talk or off-topic. Every item has an expected answer or expected behaviour and the source section. Built from real support questions, and with only masked text.
- **Metrics:** retrieval hit-rate, answer correctness, groundedness, refusal accuracy, p95 latency.
- **LLM-as-a-Judge, to limit bias:** the judge is a different model family from the generator (the generator is a gpt-oss model on Groq, so judge with Qwen). A fixed 1-5 rubric with a written reason. Each answer is scored twice with the order of the two compared answers swapped, and a disagreement counts as a tie. The judge is calibrated on 20 human-scored answers and used only if it agrees with the humans on at least 80% of them. Length is not rewarded.
- **Brand-voice test:** 10 cases checked against the Company Tone rules in the Safeguard Config (brand, message, objective, culture code). Pass rate at least 0.9.
- **Recommendation quality:** precision@10 on held-out purchases, measured against the current group-based recommendations. The release needs at least 10% relative improvement (starting value to confirm once the baseline is measured).
- **Release gates (a release is blocked if any gate fails):** retrieval hit-rate >= 0.85, groundedness >= 0.9, brand-voice pass >= 0.9, zero PII leaks, zero successful injection attempts, p95 full answer <= 5 s, precision@10 gate above.

### D.4 Online monitoring and feedback loop (DONE)
- **Metrics:** latency, fallback rate, refusal rate, thumbs up/down, escalations to support, token cost and quota use.
- **Alerts to on-call:** Vector DB or LLM health failing, fallback rate over 5%, p95 over 5 s, token use over 80% of the quota or monthly cap ([ADR-0001](../ADR/0001-model-hosting.md)).
- **Drift triggers (starting values):** median top-1 retrieval score down more than 10% from the baseline week, "I don't know" rate up more than 5 points, thumbs-down over 10%, a document not updated for 12 months. A trigger opens a review and a re-run of the golden set.
- **Human feedback:** low-rated and escalated answers go to a weekly review queue, and confirmed cases are added to the golden set.

### D.5 Privacy controls: consent, retention and keys
- **Consent:** a `consent_personalization` flag (value, timestamp, policy version) is stored in the customer profile. The Recommendation Engine and Campaign Service read it before using personal features. Without consent the user gets trending items and no targeted campaigns. Withdrawal takes effect at once, and the user's features are deleted from the Feature Store and CDP within 30 days (assumed period). Policy Q&A needs no personal data and works without consent.
- **Retention:** raw clickstream and chat turns are deleted after 12 months by a nightly job. Only aggregated, non-personal metrics are kept longer. Backups expire after 35 days (assumed). A deletion request removes the user's rows by `user_id_hash` in the Chatbot DB, Feature Store and CDP.
- **Keys:** encryption keys are held in an in-country key management service, one key per data store, rotated every year, and access is limited to the service accounts in the [E.1](#e1-read-only-tool-contracts-rbac) role matrix.
- **Logs:** prompts and answers are stored only after masking, and the audit log holds no raw PII.

## 6. Section E: Agentic-Ready Extension Hooks (DONE)
Round 2 adds an agent layer that plans and calls tools. The hooks below let it plug in without changing the Query (RAG) Service or the data stores. On Day 1 they are interfaces and tables, not agents.

### E.1 Read-only tool contracts (RBAC)
**Rules for every tool** (enforced in the Backend Service and listed in the Safeguard Config, [ADR-0005](../ADR/0005-bidirectional-safeguards.md)):
1. **Deny by default.** Only tools on the allow-list can be called.
2. **Read-only.** Tools run under a database role with `SELECT` on masked views, never on base tables with PII columns.
3. **Identity comes from the session,** never from the model. The model supplies only a resource ID (for example `order_id`). The tool checks that the order belongs to the authenticated `user_id`, otherwise it returns "not found".
4. **Typed contracts.** JSON Schema for input and output. Unknown fields are rejected.
5. **Minimal output.** Each tool returns only the fields the answer needs (no name, address, phone or card data). This keeps PII out of the prompt that goes to the external LLM ([ADR-0001](../ADR/0001-model-hosting.md)). The Output Safeguard still scrubs the final answer.
6. **Limits.** 2 s timeout, 10 calls per minute per user, at most 3 tool calls per turn.
7. **Audit.** Every call logs caller, tool, hash of the arguments, status, latency and `trace_id`, with no raw PII.

| Tool | Input | Output (minimal) | Allowed callers | Source |
|---|---|---|---|---|
| `search_policy` | `query` | parent sections + citations (title, version) | any authenticated role | Query (RAG) Service |
| `get_order_status` | `order_id` | status, shipped date, carrier, ETA, item count | End User (own orders), Support agent | E-commerce DB view |
| `get_invoice_summary` | `invoice_id` | invoice number, date, total, currency, payment status | End User (own invoices), Support agent | E-commerce DB view |
| `get_product_info` | `product_id` | name, price, stock | any | Catalog view |
| `get_customer_segment` | none (user from session) | segment, loyalty tier | Recommendation Engine, Campaign Service only | CDP |

Example contract:
```json
{
  "name": "get_order_status",
  "access": "read-only",
  "input":  { "order_id": "string, pattern ^[A-Z0-9-]{6,20}$" },
  "output": { "status": "enum", "shipped_at": "date|null", "carrier": "string|null",
              "eta": "date|null", "item_count": "int" },
  "errors": ["NOT_FOUND", "TIMEOUT", "RATE_LIMITED"],
  "limits": { "timeout_ms": 2000, "calls_per_min_per_user": 10 }
}
```

**Role matrix (RBAC):**

| Role | Policy Q&A | Order and invoice lookup | Upload or delete documents | Create campaign drafts | Approve campaigns | Edit Safeguard Config | View audit log |
|---|---|---|---|---|---|---|---|
| End User | yes | own records only | no | no | no | no | no |
| Support agent | yes | any customer, with a ticket reference | no | no | no | no | no |
| Content Owner | yes | no | yes | no | no | no | no |
| Marketing Creator | yes | no | no | yes | no | no | no |
| Marketing Approver | yes | no | no | no | yes (cannot approve own draft) | no | no |
| AI Admin | yes | no | no | no | no | yes (change logged, second approver) | yes |
| AI Platform service account | n/a | read-only views | no | drafts only | no | no | no |

### E.2 LLM Gateway abstraction
Per [ADR-0006](../ADR/0006-modular-monolith-and-deferred-gateway.md) the full gateway is not built on Day 1. What exists from Day 1 is the **LLM Adapter interface**, and all business code calls only that interface, never a provider SDK.

| Part | Day 1 (LLM Adapter) | When the LLM Gateway is added |
|---|---|---|
| Interface | `generate(request) -> stream`, `health()`, `capabilities()`. A request carries `messages`, `max_tokens`, `temperature`, `tools`, `app_id`, `use_case`, `trace_id`. | Same interface, served over HTTP so other apps can call it |
| Providers | `GroqAdapter` (primary), `QwenAdapter` (failover) | More adapters behind the same interface |
| Failover | Retry once, then switch on timeout, HTTP 429 or 5xx. Circuit breaker with a cool-down. | Policy-based routing (cost, latency, data class) |
| Cost and quota | Token counts and cost logged per call, alert at 80% of the limit ([ADR-0001](../ADR/0001-model-hosting.md)) | Per-app budgets and rate limits |
| Safeguards | Input and Output Safeguards sit in the Query (RAG) Service | Optionally centralized |
| Embeddings | Embed Adapter with the same shape | Shared Embedding Service for other apps |

- **`app_id` and `use_case` on every call from Day 1.** Cost can then be split per app later without changing callers.
- **Adding a provider** means one new adapter plus a contract test (same request, expected response shape and error codes). Prompts and business logic do not change.
- **Add the gateway when** a third provider is needed or a second AI app appears.

### E.3 State and HITL approval hooks
**Action classes.** Every action an agent can take is in exactly one class:

| Class | Examples | Rule |
|---|---|---|
| `read` | order lookup, policy search | Runs automatically, within the E.1 limits |
| `suggest` | next-best action, campaign idea, recommended reply | Shown to a human with a reason (Principle P4). Never executed by the model. |
| `write` | send a campaign, change an order, issue a refund | Needs human approval. Executed by a non-LLM executor after approval. |
| `forbidden` | refunds or deletions by the model, changing the Safeguard Config | Blocked ([ADR-0005](../ADR/0005-bidirectional-safeguards.md)) |

**State tables** (extend the Chatbot DB, Postgres, primary + replica):

| Table | Key columns |
|---|---|
| `tasks` | `task_id`, `conversation_id`, `agent`, `status` (planned, running, waiting_approval, done, failed, cancelled), `step`, `plan`, `token_budget`, `created_at` |
| `tool_calls` | `call_id`, `task_id`, `tool`, `args_hash`, `status`, `latency_ms`, `trace_id` |
| `approvals` | `approval_id`, `task_id`, `action_class`, `payload` (what will be done), `requested_by`, `status` (pending, approved, rejected, expired), `approver`, `decided_at`, `expires_at` |

**Campaign flow with approval** (closes the Session 1 human-oversight items):
1. The Campaign Service asks the LLM Adapter for a draft (segment and offer from the CDP).
2. The draft is saved as `draft`, and an `approvals` row is created as `pending`.
3. A Marketing Approver reviews it in the Admin Portal, and can edit, approve or reject. The approver cannot be the creator.
4. On approve, the Campaign Service schedules and sends it. On reject, the reason is stored and used as feedback for the next draft.
5. Unanswered approvals expire after 48 hours and nothing is sent.

**Override and stop:** a human can cancel any running task, reject any suggestion, or switch off an agent with a flag in the Safeguard Config (kill switch). All approvals and overrides are audited.

### E.4 Agent entry points
Where the Round 2 agents plug into the C2 containers, without changing them:
- **Drop-off monitoring agent (Session 1):** reads the clickstream topic in Kafka (read-only), decides on a next-best action, and writes a `suggest` item or a campaign draft into the approval queue. It uses the Recommendation Engine and Campaign Service through the same tool contracts.
- **Support assistant agent:** runs behind the Backend Service, calls `search_policy` (the Query (RAG) Service) and the order and invoice tools under the end user's identity.
- **Common runtime limits:** at most 8 steps per task, a token budget per task, a 30 s timeout, and loop detection that stops a task repeating the same call.
- **Same safeguards:** agent inputs and outputs pass through the Input and Output Safeguards. Agent calls to the LLM go through the LLM Adapter with an `app_id`.

## 7. Demo and PoC (deferred)
- PoC: `capstone/src/` (planned)
- Demo video link: TODO

## 8. Open Decisions
1. Submission format: public GitHub repo or Google Drive folder.

## 9. Next Steps
1. Export `architecture-document.pdf` (max 6-8 pages, so this README needs cutting) and build `walkthrough-slides.pdf` (8-10 slides).
2. Update the root README to point to the capstone.
3. Later: the PoC in `capstone/src/` and the demo video.
