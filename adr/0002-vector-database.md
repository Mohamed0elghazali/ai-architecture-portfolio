# ADR-0002: Vector Database

- **Status:** Accepted (supersedes Session 1 ADR-002, pgvector)
- **Date:** 2026-12-16
- **Drivers:** retrieval quality with metadata filters, availability, ops effort, PDPL hosting

## Context
Session 1 chose pgvector for a small catalog. Sessions 2, 4 and 5 then added a policy RAG assistant that needs payload filters (locale, active version), parent-child retrieval, and replicated high availability, and the recommendation path needs fast ANN search.

## Options
| Option | Pros | Cons |
|---|---|---|
| pgvector | Reuses Postgres, no new vendor | Filtered ANN and replication tuning are weaker, shares load with the operational DB |
| **Qdrant (self-hosted, in-country)** | Strong payload filtering, replication and aliases for model upgrades, lightweight | One more service to run |
| Pinecone (managed) | Zero ops | Data leaves the country, vendor lock-in, extra cost |
| Milvus | Scales very high | Heavier ops than needed |

## Decision
**Qdrant**, self-hosted in-country, with a replica for high availability.
- One collection per embedding model version, switched by alias (see ADR-0004).
- Chunk payload: `doc_id, version, chunk_id, parent_id, section, locale, effective_date, status`.

## Consequences
- Filtered search and zero-downtime model upgrades.
- Postgres stays for the Doc Registry and Chatbot DB only.
- One more service to monitor and back up.

## Review trigger
Revisit if vector count passes 5M or p95 search latency exceeds 30 ms (recommendation path) or 200 ms (RAG path).
