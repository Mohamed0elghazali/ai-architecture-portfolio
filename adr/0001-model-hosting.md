# ADR-0001: LLM Hosting and Provider Strategy

- **Status:** Accepted (supersedes Session 1 ADR-001, Azure OpenAI)
- **Date:** 2026-12-16
- **Drivers:** PDPL compliance, cost at 50-100 concurrent users, latency, availability, low ops overhead

## Context
Session 1 chose a single managed API (Azure OpenAI). Session 5 moved to Groq as the primary provider with a private Qwen cluster as failover. This ADR settles the conflict. The provider must fit PDPL, meet the p95 response-time target (full answer <= 5 s), and survive a provider outage.

## Options
| Option | Cost | Latency | Compliance | Availability |
|---|---|---|---|---|
| A. Azure OpenAI (Session 1) | Pay per token, no ops | Good | Needs a residency region and a DPA | Single provider |
| **B. Groq primary + in-country Qwen failover** | Low token cost, GPU only for failover | Best first token | Groq has a data center in the region; masked text only | Two providers, SLA on the enterprise tier |
| C. Private in-country Qwen only | Reserved GPU cost, high ops | Moderate | Strongest | Single cluster unless replicated |

## Decision
**Option B: Groq as primary provider**, replacing Azure OpenAI. The private Qwen cluster stays the failover behind the same LLM adapter ([ADR-0006](0006-modular-monolith-and-deferred-gateway.md)).

### Checks performed
| Check | Finding | Source |
|---|---|---|
| Region | Groq runs a GroqCloud data center in **Dammam, Saudi Arabia** (announced Feb 2025). This is in-region for MENA. | [Groq announcement, Dammam data center](https://groq.com/newsroom/aramco-digital-and-groq-announce-progress-in-building-the-worlds-largest-inferencing-data-center-in-saudi-arabia-following-leap-mou-signing) |
| SLA | The **Performance tier** carries a **99.9% availability** SLA and a **99% low-latency guarantee**, under an enterprise agreement. The Developer plan has no such SLA. | [Groq Performance Tier docs](https://console.groq.com/docs/performance-tier) |
| Quota (**Developer plan**, "Developer Plan Limits" tab, checked 2026-12-16) | Per model, for `openai/gpt-oss-120b`, `openai/gpt-oss-20b` and `qwen/qwen3.8-27b`: **1K requests/min, 500K requests/day, 250K tokens/min**, with no daily token cap. `gpt-oss-safeguard-20b` has 150K tokens/min. Limits apply per organization, and higher limits are available for select workloads and enterprise use. | [Groq Rate Limits docs](https://console.groq.com/docs/rate-limits) |
| Load estimate | 100 peak users, one RAG turn per user every ~20 s. Each turn makes 2 LLM calls (Query Rewriter, then answer) and uses ~3,250 tokens (see the cost estimate below): about **300 turns/min, 600 requests/min and ~1M tokens/min** (975K). This is a planning estimate, not a measurement. | Our sizing |

**Conclusion on quota:** the Developer plan covers the PoC, the eval runs and the request rate (600 requests/min against a 1K limit). **Tokens per minute is the binding limit:** the worst-case estimate of ~1M is about 4x above the 250K limit.
- At a more realistic rate of one turn per user every ~60 s, the load is about 100 turns/min and ~325K tokens/min, still about 1.3x over the limit.
- The Intent Gate (small talk and off-topic queries never reach the LLM), the semantic cache and short prompts (top 3-5 parent sections) reduce the real token rate.
- Before go-live, request a higher tokens-per-minute limit or move to the Performance tier, and size it at least 2x the measured peak. Measure the real tokens per request in the PoC first.

### Cost estimate per usage
Groq pricing, from the model page screenshot (2026-12-16): **input $0.33 per 1M tokens, cached input $0.17 per 1M, output $0.71 per 1M**. Context window 131,072 and max output 65,536 tokens. The model `openai/gpt-oss-120b`, so confirm the pricing matches the model we pick.

Token assumptions per RAG turn (planning estimates, to be replaced by PoC measurements):

| LLM call | Input tokens | Output tokens | Cost |
|---|---|---|---|
| Query Rewriter (last 6 turns + summary, standalone query) | 800 | 100 | $0.000335 |
| Answer (system prompt + guardrails, 3-5 parent sections, history summary, question), **capped at 350 output tokens** | 2,000 | 350 | $0.000909 |
| **Total per turn** | **2,800** | **450** | **about $0.00124** |

- **Per 1,000 turns:** about **$1.24**.
- **Prompt caching:** if ~500 tokens of the system prompt are billed as cached input, the cost per turn drops by about $0.00008 (about 6%). I did not include this in the table.
- **Intent Gate saving:** turns answered by the canned reply cost $0 in LLM tokens. If 30% of traffic is small talk or off-topic, the effective cost per incoming message is about $0.00087.
- **Embeddings and reranking:** the Embedding Service and Cross-Encoder run on our own CPU workers, so they add no per-token cost here.

| Volume (turns per month) | Monthly LLM cost |
|---|---|
| 10,000 (pilot) | about $12 |
| 50,000 | about $62 |
| 100,000 | about $124 |
| 500,000 | about $622 |
| 1,000,000 | about $1,244 |

The 1,000 USD review trigger below is reached at about **800,000 turns per month**. The monthly figures cover LLM tokens only, not the Qdrant, Postgres or Qwen failover infrastructure.

### Conditions
1. **Masked text only.** Prompts to Groq contain masked, retrieved policy text and no customer PII, enforced by the Input and Output Safeguards ([ADR-0005](0005-bidirectional-safeguards.md)).
2. **Residency in the contract.** Dammam is in the region, not necessarily in the customer's country. **Confirmed in writing (reported by the project owner, 2026-12-17):** regional processing and the data terms (no training on our data, retention). Keep the confirmation on file for the ARB.
3. **Production plan.** Raise the Developer plan limits, or move to the Performance tier to get the SLA. The SLA applies only on the enterprise tier.
4. **Failover.** The adapter retries once, then fails over to Qwen on timeouts, HTTP 429 (quota) or 5xx errors.
5. **Answer length cap.** The answer call sets `max_tokens` to 350 so the p95 full answer stays under 5 s (about 4.7 s in the budget in the capstone README, section C.3). Longer policy answers end with a link to the full policy text. Raising the cap costs about 1.2 s per 350 extra tokens.
6. **Quota alert.** Read the rate-limit response headers and alert at 80% of the tokens-per-minute and requests-per-day limits.

## Consequences
- Lowest first-token latency and token cost, and the Developer plan is enough for the PoC.
- The SLA applies only on the enterprise tier, so the 99.9% figure must not be assumed on the Developer plan.
- Needs a health check, an adapter per provider, and the quota alert above.
- Answers are short (350 tokens at most). This is what keeps the p95 full answer under 5 s and also lowers the cost per turn.

## Review trigger
Revisit if monthly token cost exceeds 1,000 USD, usage reaches 80% of the quota, the user base grows 5x, the residency or data terms are not confirmed, or a PDPL review rejects the external provider (then make Qwen primary).
