# AI Architecture Portfolio

A structured portfolio documenting AI system architecture decisions, design patterns, and learning sessions. Each folder captures a different layer of the work — from initial framing through to a final capstone deliverable.

## Repository Structure

```
ai-architecture-portfolio/
├── README.md                      # This file — scenario, assumptions, and how to read the repo
├── docs/
│   ├── 01-session-ADD.md          # Session 01: governance pack (principles, ADRs, ARB, guardrails)
│   ├── 02-building-blocks.md      # Session 02: building blocks
│   ├── 04-rag-chatbot.md          # Session 04: RAG chatbot architecture notes
│   └── 05-deployment-architecture.md  # Session 05: service deployment architecture notes
├── diagrams/
│   ├── 01-session-1.drawio        # Draw.io source file
│   ├── 01-session-1-as-is.png     # As-Is architecture diagram
│   ├── 01-session-to-be.png       # To-Be architecture diagram
│   ├── 04-session-4.drawio        # Session 04 draw.io source (Ingestion + Online flow)
│   └── 05-session-5.drawio        # Session 05 draw.io source (Overview + Service Details)
├── ADR/
│   ├── 0001-model-hosting.md      # ADR: LLM hosting (Groq primary, Qwen failover)
│   ├── 0002-vector-database.md    # ADR: Vector DB (Qdrant)
│   ├── 0003-realtime-vs-batch.md  # ADR: Hybrid real-time and batch
│   ├── 0004-parent-child-chunking.md  # ADR: Chunking and model pinning
│   ├── 0005-bidirectional-safeguards.md  # ADR: Safeguards and tool boundaries
│   └── 0006-modular-monolith-and-deferred-gateway.md  # ADR: Monolith first, gateway deferred
└── capstone/                      # Final architecture document — PDF and/or presentation slides
```

## How to Read This Repo

1. **Start with `docs/`** — session notes are numbered and build on each other. Read them in order to follow the reasoning.
2. **Check `ADR/`** for key decisions. Each ADR explains the context, the options considered, and the rationale behind the chosen approach.
3. **Browse `diagrams/`** alongside the docs. Diagrams are referenced from session notes where relevant.
4. **The `capstone/`** folder brings everything together into a final deliverable.

