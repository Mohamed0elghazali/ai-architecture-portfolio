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
│   ├── 05-session-5.drawio        # Session 05 draw.io source (Overview + Service Details)
│   └── 06-capstone-project.drawio # Capstone draw.io source (C1, C2, C3)
├── ADR/
│   ├── 0001-model-hosting.md      # ADR: LLM hosting (Groq primary, Qwen failover)
│   ├── 0002-vector-database.md    # ADR: Vector DB (Qdrant)
│   ├── 0003-realtime-vs-batch.md  # ADR: Hybrid real-time and batch
│   ├── 0004-parent-child-chunking.md  # ADR: Chunking and model pinning
│   ├── 0005-bidirectional-safeguards.md  # ADR: Safeguards and tool boundaries
│   └── 0006-modular-monolith-and-deferred-gateway.md  # ADR: Monolith first, gateway deferred
├── POC/                           # Runnable PoC: Policy & Refund RAG assistant (see POC/README.md)
│   ├── src/                       # FastAPI backend, RAG pipeline, LLM clients, ONNX models
│   ├── ui/                        # Chat UI (HTML/CSS/JS)
│   ├── data/                      # Sample policy documents (EN and AR)
│   └── docker-compose.yml         # Full stack: backend, Qdrant, Postgres, Nginx
└── capstone/                      # Capstone deliverables
    ├── README.md                  # Capstone working document (Sections A-E, all decisions and sizing)
    ├── Architecture Document.pdf  # Architecture document (8 pages)
    ├── Walkthrough Slides.pdf     # Walkthrough slides (8 slides)
    └── Walkthrough Slides.pptx    # Editable slides
```

## How to Read This Repo

1. **Start with `docs/`** — session notes are numbered and build on each other. Read them in order to follow the reasoning.
2. **Check `ADR/`** for key decisions. Each ADR explains the context, the options considered, and the rationale behind the chosen approach.
3. **Browse `diagrams/`** alongside the docs. Diagrams are referenced from session notes where relevant.
4. **The `capstone/`** folder brings everything together into a final deliverable.

## Capstone: E-Commerce & Marketing Automation

An AI platform combining real-time personalization with a multi-turn Policy & Refund RAG assistant, inside an in-country PDPL boundary (Groq primary LLM with masked prompts, Qwen failover).

- **Start here:** [Architecture Document](<capstone/Architecture Document.pdf>) (8 pages, Sections A-E), the [Walkthrough Slides](<capstone/Walkthrough Slides.pdf>) and the working notes in [capstone/README.md](capstone/README.md).
- **Diagrams:** [C1 Context](<diagrams/06-capstone-project-C1. Context.png>), [C2 Containers](<diagrams/06-capstone-project-C2. Containers.png>), [C3 Components](<diagrams/06-capstone-project-C3. Components.png>); source in [diagrams/06-capstone-project.drawio](diagrams/06-capstone-project.drawio).
- **Decisions:** six ADRs in [ADR/](ADR/), starting with [0001 LLM hosting](ADR/0001-model-hosting.md).
- **PoC:** [POC/](POC/) is the runnable Policy & Refund RAG assistant (FastAPI, Groq with Ollama fallback, Qdrant, Postgres). Setup and run steps are in [POC/README.md](POC/README.md). 10 eval cases and the runner are in [POC/eval/](POC/eval/).
- **Demo video:** [Watch on Google Drive](https://drive.google.com/file/d/13ofU3uhU71mghROa29a_s2G6VCOyoGvE/view?usp=sharing)

