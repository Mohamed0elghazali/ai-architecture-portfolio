# ADR-0005: Bidirectional Safeguards and Intent Short-Circuit

- **Status:** Accepted (from Session 4)
- **Date:** 2026-12-16
- **Drivers:** PDPL, prompt-injection risk, cost control

## Context
The assistant faces prompt injection, PII exposure and off-topic traffic, and each LLM call costs money.

## Options
| Option | Result |
|---|---|
| Prompt-only rules | Cheap, but bypassable by injection, and the output is never checked |
| **Bidirectional Safeguard (input and output) plus prompt rules** | About 20-50 ms extra and a small cost, but auditable and PDPL-compliant |

## Decision
**Bidirectional Safeguards**, with an **Intent Gate** in front.
- **Intent Gate:** rules plus a small classifier answer greetings, thanks and off-topic questions with a canned reply, with no retrieval and no LLM call.
- **Input Safeguard:** injection patterns, PII masking (phone, email, card, national ID) and length limits. Only masked text is stored or sent onward.
- **Output Safeguard:** grounding check against retrieved chunks, PII scrub and tone check. A failed check returns the canned reply.
- **Safeguard Config:** guardrail rules and company tone, editable by an admin without a code change.
- **Tool access boundaries:**
  - **Day 1:** the assistant has **no tools**. It answers only from retrieved documents.
  - **Round 2 (agentic):** tools are allowed only through a **read-only allow-list** (order, invoice and CRM lookup). Each tool call needs RBAC, is scoped to the authenticated user's own records, validates typed inputs, and is logged.
  - **Never allowed:** write, refund, cancel or any state-changing action. These stay with a human, or with a human-approved (HITL) workflow that is out of scope here.
  - Tool results pass through the Output Safeguard (PII scrub) before reaching the user.

## Consequences
- Lower cost (cheap queries skip the Vector DB and LLM) and a clear PDPL audit trail.
- A small latency cost on every RAG request, counted in the latency budget.
- False positives need monitoring through the feedback loop.

## Review trigger
Revisit if a PII leak or injection bypass is found, or the false-block rate exceeds 2%.
