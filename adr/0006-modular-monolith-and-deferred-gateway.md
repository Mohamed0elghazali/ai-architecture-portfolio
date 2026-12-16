# ADR-0006: Modular Monolith First, LLM Gateway Deferred

- **Status:** Accepted (from Sessions 4 and 5)
- **Date:** 2026-12-16
- **Drivers:** team size, traffic, cost, time to market, extension hooks for Round 2

## Context
One team serves about 50-100 concurrent users. Splitting every component into its own service adds deployment and monitoring work with no scale benefit yet. The design still needs clean boundaries so providers can be swapped and an agent layer added later.

## Options
| Option | Pros | Cons |
|---|---|---|
| Microservices from Day 1 | Independent scaling | High ops cost, slower delivery |
| **Modular monolith, extract by resource profile** | Simple to run, clear module boundaries | Needs discipline to keep boundaries |

## Decision
- **Day 1:** Query (RAG) Service runs as one deployable (Backend, RAG Service, Safeguards, Query Rewriter). Ingestion Service and the shared Embedding Service run separately, because their load is bursty and CPU-heavy while the online path is latency-bound. Vector DB, Postgres databases and Object Storage are separate managed stores, each with a replica for production.
- **LLM Gateway is not built on Day 1.** A thin **LLM Adapter** interface sits in the RAG Service with one primary and one failover adapter and a simple health check.
- **Build the full LLM Gateway** (routing, cost tracking, rate limits) when a third provider or a second AI app appears.
- **Defer the private Qwen GPU cluster:** start with a hosted failover, and add private GPUs when in-country rules block external providers or token spend exceeds reserved GPU cost.

## Consequences
- Lower Day-1 cost and effort.
- The adapter interface is the extension hook for provider swaps and for the agentic layer (Section E of the capstone).

## Review trigger
Extract the Safeguards first if their load grows. Add the full gateway on the triggers above.
