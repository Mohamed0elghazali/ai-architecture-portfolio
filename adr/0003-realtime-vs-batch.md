# ADR-0003: Real-Time vs. Batch Recommendations (Hybrid)

- **Status:** Accepted (from Session 1 ADR-003, refined in Session 2)
- **Date:** 2026-12-16
- **Drivers:** latency, freshness, cost

## Context
Homepage recommendations can be computed per request, precomputed nightly, or combined. The UX target is under 200 ms.

## Options
| Option | Latency | Freshness | Cost |
|---|---|---|---|
| A. Precomputed top-K (nightly) | ~10-15 ms | Up to 24 h stale, ignores session | Nightly compute for all users, including inactive |
| B. Real-time vector search | ~60-120 ms | Session-aware | Pay per request |
| C. Hybrid | Within budget | Session-aware | Moderate |

## Decision
**Hybrid:** a nightly batch (Airflow) retrains the model and writes item embeddings, and real-time re-ranking uses current session features (Flink to Feature Store). **Precomputed top-K or trending items are the fallback** if the Vector DB exceeds 30 ms.

## Consequences
- Meets the 200 ms target and reflects the current session.
- Adds zero load on the operational DB (CDC reads the log).
- Needs both a batch pipeline and a serving path.

## Review trigger
Revisit if p95 recommendation latency exceeds 200 ms or the fallback rate passes 5%.
