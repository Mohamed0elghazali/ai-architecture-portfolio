# Use-Case Flow View: Homepage Personalization (Returning User)

**Figures:**
- Fig. 1 – To-Be Architecture
- Fig. 2 – Real-Time Path (sequence)
- Fig. 3 – Background Path (sequence)

## 1. Use case & paths

A returning user opens the homepage and gets 20 personalized items.

- **Real-time path (Fig. 2, steps 1–15):** Channel → API Gateway → Reco Engine → Feature Store → Model Serving (user tower) → Vector DB (ANN, k=500) → Model Serving (ranking) → business rules → E-commerce Service (price/stock) → back through the Gateway.

- **Background path (Fig. 3):** *Streaming (1–8):* clickstream via Event Collector and order/cart/stock changes via CDC → Kafka → Flink (PII masking + features) → Feature Store and CDP. *Batch (9–13):* Airflow reads the CDP, retrains the two-tower model, writes item embeddings to the Vector DB, publishes the model to the registry, and writes batch features.

## 2. Options compared

| Criteria | **A: Precomputed top-K** (Airflow → CDP) | **B: Real-time vector search** |
|---|---|---|
| Latency | ~10–15 ms (key lookup) | ~60–120 ms (embedding + ANN + ranking) |
| Cost | Nightly compute for *all* users, incl. inactive | Pay per request only |
| Freshness | Up to 24 h stale, ignores current session | Session-aware (Flink features in seconds) |
| Operational DB load | None | None (reads Feature Store / Vector DB only; CDC reads the log) |

**Decision: Option B, with A as fallback.** It meets the latency budget, reflects the current session, and adds zero load on the operational DB. If the Vector DB exceeds 30 ms, the engine serves precomputed top-K / trending items.

---

![Fig. 1 – To-Be Architecture](../diagrams/02-session-2-Architecture.png)

![Fig. 2 – Real-Time Path](../diagrams/02-session-2-Sequence-Real-Time.png)

![Fig. 3 – Background Path](../diagrams/02-session-2-Sequence-Background.png)

