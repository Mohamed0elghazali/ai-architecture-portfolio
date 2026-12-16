# ADR-0001: LLM Hosting and Provider Strategy

- **Status:** Proposed (supersedes Session 1 ADR-001, Azure OpenAI)
- **Date:** 2026-12-16
- **Drivers:** PDPL compliance, cost at 50-100 concurrent users, availability, low ops overhead

## Context
Session 1 chose a single managed API (Azure OpenAI). Session 5 moved to Groq as the primary provider with a private Qwen cluster as failover. The two decisions conflict, and the provider must satisfy PDPL (in-country hosting) and survive a provider outage.

## Options
| Option | Cost | Latency | Compliance | Availability |
|---|---|---|---|---|
| A. Single managed API (Azure OpenAI) | Pay per token, no ops | Good | Needs a data-residency region and a DPA | Single provider, single point of failure |
| B. External fast provider (Groq) primary + in-country Qwen failover | Low tokens, GPU only for failover | Best first token | Only masked policy text leaves the country; **Groq hosting location is unverified** | Two providers |
| C. Private in-country Qwen only | Reserved GPU cost, high ops | Moderate | Strongest | Single cluster unless replicated |

## Decision
**Option B**, with a hard condition: the prompt sent to an external provider contains only masked, retrieved policy text and no customer PII (enforced by the Input and Output Safeguards, ADR-0005).
- If Groq's data processing cannot be confirmed as acceptable under PDPL, **fall back to Option C**: Qwen becomes primary and Groq is removed. No other component changes, because the provider sits behind the LLM adapter (ADR-0006).

## Consequences
- Lowest cost and latency on Day 1, with a failover path.
- Needs a health check and an adapter per provider.
- **Action:** verify Groq's data residency and terms before go-live, and record the result here.

## Review trigger
Revisit if monthly token cost exceeds 1,000 USD, if the user base grows 5x, or if any PDPL review rejects the external provider.
