# ADR-0004: Parent-Child Chunking and Embedding Model Pinning

- **Status:** Accepted (from Session 4)
- **Date:** 2026-12-16
- **Drivers:** answer accuracy for policy text, cost, safe updates

## Context
Policy answers depend on rules and their exceptions ("returns within 14 days except sale items"). Fixed windows split these apart.

## Options
| Option | Accuracy | Cost | Latency |
|---|---|---|---|
| Fixed window (500 tokens) | Splits rules from exceptions | Cheapest | Lowest |
| Semantic (heading/paragraph) | Keeps a rule with its exception | Slightly more parsing | Low |
| **Parent-child** | Precise match on children, full section as context | Same embedding cost, a little more storage | Low (one parent lookup) |

## Decision
**Parent-child chunking.** Small child chunks are embedded and searched. The matching parent section goes to the LLM, deduplicated. Long paragraphs use 15% overlap.

**Model pinning:** documents and queries use the same embedding model. `embedding_model_version` is stored on every vector. An upgrade builds a new collection in parallel and switches an alias, so vectors from different models are never mixed.

## Consequences
- Complete answers with their exceptions, at the cost of some extra storage and tokens.
- The Doc Registry maps `doc_id` to hash to `chunk_ids`, so updates and deletes are exact. A document becomes `active` only after the Vector DB upsert succeeds.
- Scanned files use OCR first, with a VLM fallback and manual review for low confidence.

## Review trigger
Revisit if golden-set hit-rate falls below the release gate or the corpus grows past 1M chunks.
