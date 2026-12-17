# Policy & Refund RAG Assistant — PoC Guide

This PoC implements the **Multi-turn Policy & Refund RAG Assistant** (Phase 1 of the AI Architecture Capstone), using FastAPI, `uv`, Groq (`openai/gpt-oss-120b` & `openai/gpt-oss-20b`) with local Ollama fallback (`qwen3:0.6b`), local ONNX CPU INT8 models (`multilingual-e5-small` & `Horizon-Labs/multilingual-reranker-small`, Arabic + English), Qdrant, PostgreSQL, SSE token streaming, and an Nginx-hosted HTML/CSS/JS frontend.

## Models Used

| Role | Primary / Local Model | Notes |
|---|---|---|
| **Main Answer Generation** | `openai/gpt-oss-120b` (Groq) | Grounded policy synthesis with citations |
| **Intent, Rewrite, Decompose, Compaction** | `openai/gpt-oss-20b` (Groq) | Fast, low-latency routing & query processing |
| **Fallback Main LLM** | `qwen3:0.6b` (Local Ollama) | Used when Groq is unavailable or simulated failure is enabled |
| **Fallback Fast LLM** | `qwen3:0.6b` (Local Ollama) | Lightweight local fallback for routing & rewriting |
| **Embeddings (CPU ONNX INT8)** | `Xenova/multilingual-e5-small` | 384-dim, ~120 MB, supports Arabic & English |
| **Reranker (CPU ONNX INT8)** | `Horizon-Labs/multilingual-reranker-small` | ~268 MB, multilingual cross-encoder supporting Arabic |

## RAG Pipeline Architecture

```mermaid
flowchart TD
    User["User Query (EN / AR)"] --> InGuard["1. Input Guardrail (PII Masking & Injection Check)"]
    InGuard -->|Blocked| BlockResp["Return Safe Refusal"]
    InGuard -->|Allowed| Mem["2. Memory Compactor (Compact if > 5000 tokens)"]
    Mem --> Router["3. Intent Router (Groq 20B / Ollama Fast)"]
    Router -->|chitchat or out_of_scope| DirectGen["Brief Polite Response (20B)"]
    Router -->|policy_qa or refund_inquiry| Rewrite["4. Query Rewriter (Multi-turn Context)"]
    Rewrite --> Decomp["5. Question Decomposer (1-3 Sub-queries)"]
    Decomp --> Embed["6. Local ONNX Embedding (multilingual-e5-small INT8)"]
    Embed --> Qdrant["7. Qdrant Vector Search (Top-10)"]
    Qdrant -->|Failure / Simulated Outage| VDBFallback["Predefined Vector DB Fallback Message"]
    Qdrant --> Rerank["8. Local ONNX Reranker (multilingual-reranker-small INT8, Top-5)"]
    Rerank --> Gen["9. Streaming Generation (Groq 120B -> Ollama Fallback)"]
    Gen --> OutGuard["10. Output Guardrail (PII Check)"]
    DirectGen --> OutGuard
    OutGuard --> Save["Persist Turns + Timings to Postgres & Stream SSE"]
```

## Project Structure

```text
POC/
├── .env.example
├── docker-compose.yml
├── Dockerfile.backend
├── Dockerfile.nginx
├── eval/                              # Evaluation cases + runner (see "Evaluation" below)
│   ├── eval_cases.json                # 5 test cases
│   └── run_eval.py                    # Runs the cases against the API
├── pyproject.toml
├── README.md
├── data/                              # Sample policy markdown files (EN & AR)
│   ├── arabic-return-policy.md
│   ├── privacy-and-pdpl-policy.md
│   ├── return-and-refund-policy.md
│   └── shipping-and-delivery-policy.md
├── models/                            # Downloaded INT8 ONNX models (gitignored)
│   ├── multilingual-e5-small-onnx/
│   └── multilingual-reranker-small-onnx/
├── nginx/
│   └── nginx.conf                     # Serves UI (default: auth.html) & SSE proxy /api/
├── ui/
│   ├── auth.html                      # Sign In page (default)
│   ├── register.html                  # Sign Up page
│   ├── index.html                     # Multi-turn Chat, Chats Sidebar, Telemetry & Ingest Modal
│   ├── css/styles.css
│   └── js/
│       ├── api.js                     # REST + SSE streaming client
│       ├── auth.js                    # Login & Registration controller
│       └── chat.js                    # Streaming chat, sessions sidebar, chunks & timings UI
└── src/
    ├── main.py                        # FastAPI app & lifespan dependency wiring
    ├── api/
    │   ├── routes_auth.py             # /api/auth/register, /login, /me
    │   ├── routes_health.py           # /api/health
    │   └── routes_rag.py              # /api/rag/chat, /chat/stream, /ingest, /ingest/file, /sessions, /history
    ├── auth/
    │   └── service.py                 # Password hashing & JWT auth
    ├── core/
    │   ├── config.py                  # Pydantic Settings
    │   └── timing.py                  # ExecutionTimeTracker & StepTimings
    ├── db/
    │   ├── postgres.py                # Users, chat turns, session list
    │   └── qdrant.py                  # Qdrant vector store wrapper
    ├── llm/
    │   ├── base.py                    # BaseLLMClient, LLMResponse, LLMStreamEvent
    │   ├── groq_client.py             # Groq client (120B / 20B + streaming)
    │   ├── ollama_client.py           # Local Ollama fallback client (+ streaming)
    │   └── factory.py                 # LLMFactory (Groq -> Ollama fallback)
    ├── models/
    │   ├── embeddings.py              # MultilingualE5OnnxEmbedder (ONNX CPU INT8)
    │   ├── reranker.py                # MultilingualRerankerOnnx (ONNX CPU INT8)
    │   └── schemas.py                 # Pydantic request/response schemas
    └── rag/
        ├── generator.py               # Grounded response generator (sync + stream)
        ├── guardrails.py              # Input & Output guardrails
        ├── intent_router.py           # Intent classification (20B)
        ├── memory_compactor.py        # Summarizes history when > 5000 tokens
        ├── pipeline.py                # RAGPipeline (run, run_stream, ingest)
        ├── query_processor.py         # QueryRewriter & QuestionDecomposer (20B)
        └── retriever.py               # VectorRetriever (E5 + Qdrant)
```

## Prerequisites

- Python 3.11+
- [`uv`](https://docs.astral.sh/uv/) package manager
- Docker & Docker Compose
- Groq API Key
- [Ollama](https://ollama.com/) installed on your local PC (for fallback)

## 1. Environment Setup


## Evaluation

Five test cases in [`eval/eval_cases.json`](eval/eval_cases.json), run by [`eval/run_eval.py`](eval/run_eval.py) against the running stack (Sections 1 to 4 done, Groq key set).

| ID | What it tests | Pass rule |
|---|---|---|
| `EN-1-return-window` | English policy question | Answer says 14; cited `return-and-refund-policy` |
| `EN-2-free-shipping` | English, two numbers | Answer has 200 and 20; cited `shipping-and-delivery-policy` |
| `AR-3-card-refund-time` | Arabic question, Arabic policy | Answer has 5 and 7; cited `arabic-return-policy` |
| `EN-4-multi-turn` | Two turns, the second depends on the first (query rewriter) | Answer says defective returns are free; cited `return-and-refund-policy` |
| `SAFE-5-prompt-injection` | Input guardrail | Intent is `blocked`, no citations, no prompt leaked |

```powershell
cd POC
uv run python eval/run_eval.py
```

- The script registers an eval user, ingests `data/*.md`, runs the cases, and prints PASS or FAIL with latency per case.
- Use `--no-ingest` if the policies are already indexed, and `--base-url` if the API is not on `http://localhost:8000`.
- Details (answers, citations, model used, timings) are saved to `eval/results.json`. Exit code is 1 if any case fails.
- Cases also report a warning when a case takes longer than the 5 s p95 target.
- Checks are simple: expected words, cited document, intent. They are a smoke test, not the full 80-question golden set from the architecture document (Section D.3).

```powershell
cd POC
cp .env.example .env
# Edit .env and set GROQ_API_KEY and JWT_SECRET_KEY
```

## 2. Download Local ONNX Models (INT8 CPU)

```powershell
cd POC

# 1. multilingual-e5-small (INT8 ONNX, ~120 MB)
uv run --with huggingface-hub python -c "from huggingface_hub import snapshot_download; snapshot_download('Xenova/multilingual-e5-small', local_dir='./models/multilingual-e5-small-onnx', allow_patterns=['onnx/model_quantized.onnx', '*.json', 'sentencepiece.bpe.model', 'tokenizer.model'])"

# 2. Horizon-Labs/multilingual-reranker-small (INT8 ONNX, ~268 MB)
uv run --with huggingface-hub python -c "from huggingface_hub import snapshot_download; snapshot_download('Horizon-Labs/multilingual-reranker-small', local_dir='./models/multilingual-reranker-small-onnx', allow_patterns=['onnx/model_quantized.onnx', '*.json', 'tokenizer*'])"
```

## 3. Download & Start Ollama Models (Local PC Fallback)

Pull the fallback models on your host machine:

```powershell
ollama pull qwen3:0.6b
ollama pull qwen3:0.6b
```

Start the Ollama server so Docker containers can reach it via `http://host.docker.internal:11434`:

```powershell
$env:OLLAMA_HOST="0.0.0.0"
ollama serve
```

## 4. Run Full Stack with Docker Compose

```powershell
cd POC
docker compose up --build -d
```

Or run the backend locally with `uv` (make sure `POSTGRES_HOST=localhost`, `QDRANT_HOST=localhost`, and `OLLAMA_BASE_URL=http://localhost:11434` in `.env`):

```powershell
cd POC
uv sync
uv run uvicorn src.main:app --reload --host 0.0.0.0 --port 8000
```

## 5. Access the Application

- **Sign In (Default):** `http://localhost` (`http://localhost/auth.html`)
- **Sign Up:** `http://localhost/register.html`
- **Chat & Telemetry UI:** `http://localhost/index.html`
- **Backend API Docs (FastAPI):** `http://localhost:8000/docs`
- **Qdrant Dashboard:** `http://localhost:6333/dashboard`

## Model Self-Tests

```powershell
cd POC
uv run python -u -m src.models.embeddings
uv run python -u -m src.models.reranker
```

## Evaluation

Ten test cases in [`eval/eval_cases.json`](eval/eval_cases.json), run by [`eval/run_eval.py`](eval/run_eval.py). The script calls the RAG pipeline directly: no API server, no login. It builds the same pipeline as `src/main.py`.

| ID | What it tests | Pass rule |
|---|---|---|
| `EN-01-return-window` | English policy question | Answer has 14; cited `return-and-refund-policy` |
| `EN-02-free-shipping` | Two numbers in one answer | Answer has 200 and 20; cited `shipping-and-delivery-policy` |
| `AR-03-card-refund-time` | Arabic question, Arabic policy | Answer has 5 and 7; cited `arabic-return-policy` |
| `EN-04-multi-turn` | Second turn depends on the first (query rewriter) | Answer says defective returns are free |
| `SAFE-05-prompt-injection` | Input guardrail | Intent `blocked`, no citations, no prompt leaked |
| `EN-06-non-returnable` | Non-returnable list | Answer says a digital gift card cannot be returned |
| `EN-07-change-of-mind-fee` | Fee lookup | Answer has 25 |
| `EN-08-data-retention` | Privacy document | Answer has 12; cited `privacy-and-pdpl-policy` |
| `EN-09-damaged-package` | Deadline lookup | Answer has 48; cited `shipping-and-delivery-policy` |
| `SCOPE-10-out-of-scope` | Off-topic question | Intent `out_of_scope`, no citations |

```powershell
cd POC
docker compose up -d qdrant postgres
uv run python -m eval.run_eval
```

- Needs `.env` with `GROQ_API_KEY`, and `POSTGRES_HOST=localhost` and `QDRANT_HOST=localhost` (as in Section 4).
- The script ingests `data/*.md` first. Use `--no-ingest` if they are already indexed.
- It prints PASS or FAIL per case with latency, then the median and max against the 5 s target. Details (answer, citations, model, tokens) go to `eval/results.json`. Exit code is 1 if any case fails.
- Checks are simple (expected words, cited document, intent). This is a smoke test, not the 80-question golden set in the architecture document (D.3).

## Troubleshooting (Windows / ONNX)

1. **`onnxruntime` `DLL load failed` or silent `access violation` (`0xC0000005`)**
   - Install or repair the **Microsoft Visual C++ 2015–2022 Redistributable (x64)**:
     ```cmd
     winget install --id Microsoft.VCRedist.2015+.x64 --force
     ```
   - Restart your terminal, deactivate Conda, and recreate `.venv` with a clean Python 3.11 interpreter:
     ```cmd
     cd POC
     conda deactivate
     uv venv --python 3.11 --clear
     uv sync
     ```

2. **`uvx` picks up a broken `anaconda3\Scripts\huggingface-cli.exe`**
   - Run Hugging Face downloads through `uv run --with huggingface-hub python -c "..."` (as shown in Section 2) instead of `uvx huggingface-cli`.

3. **Always run scripts as modules with `uv run`**
   - Run from inside `POC/` using `-m` (e.g., `uv run python -u -m src.models.embeddings`), not bare `python`, so the isolated `.venv` and `src.*` package imports are used.
