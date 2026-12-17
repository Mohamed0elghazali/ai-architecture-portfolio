# Capstone Installation & Setup Guide

This project implements the **Multi-turn Policy & Refund RAG Assistant** (first phase of the AI Architecture Capstone), using FastAPI, `uv`, Groq (`openai/gpt-oss-120b`) with Ollama fallback, local `bge-m3` (ONNX) embeddings, `bge-reranker-v2-m3` (Arabic-capable) reranking, Qdrant, PostgreSQL, and an Nginx-hosted HTML/CSS/JS frontend.

## Prerequisites

- Python 3.11+
- [`uv`](https://docs.astral.sh/uv/) package manager
- Docker & Docker Compose
- Groq API Key (and optional local Ollama for fallback)

## 1. Environment Setup

```bash
cd POC
cp .env.example .env
# Edit .env and set GROQ_API_KEY and JWT_SECRET_KEY
```

## 2. Local Python Setup with `uv`

```bash
# Install dependencies into .venv
uv sync

# Run FastAPI backend locally
uv run uvicorn src.main:app --reload --host 0.0.0.0 --port 8000
```

## 3. Run Full Stack with Docker Compose

```bash
# Build and start Postgres, Qdrant, Ollama, FastAPI Backend, and Nginx UI
docker compose up --build -d

# Pull fallback model into Ollama container
docker exec -it capstone-ollama ollama pull qwen2.5:7b
```

## 4. Access the Application

- **UI (Nginx):** `http://localhost`
- **Auth Page:** `http://localhost/auth.html`
- **Backend API Docs (FastAPI):** `http://localhost:8000/docs`
- **Qdrant Dashboard:** `http://localhost:6333/dashboard`


## Reference Commands
```bash
cd POC

# 1. multilingual-e5-small (INT8 ONNX, ~120 MB)
uv run --with huggingface-hub python -c "from huggingface_hub import snapshot_download; snapshot_download('Xenova/multilingual-e5-small', local_dir='./models/multilingual-e5-small-onnx', allow_patterns=['onnx/model_quantized.onnx', '*.json', 'sentencepiece.bpe.model', 'tokenizer.model'])"

# 2. Horizon-Labs/multilingual-reranker-small (INT8 ONNX, ~268 MB)
uv run --with huggingface-hub python -c "from huggingface_hub import snapshot_download; snapshot_download('Horizon-Labs/multilingual-reranker-small', local_dir='./models/multilingual-reranker-small-onnx', allow_patterns=['onnx/model_quantized.onnx', '*.json', 'tokenizer*'])"
```

## Troubleshooting (Windows / ONNX)

1. **`onnxruntime` `DLL load failed` or silent `access violation` (0xC0000005)**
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
   - Run Hugging Face downloads through `uv run --with huggingface-hub python -c "..."` (as shown in **Reference Commands** above) instead of `uvx huggingface-cli`.

3. **Always run scripts as modules with `uv run`**
   - Run from inside `POC/` using `-m` (e.g., `uv run python -u -m src.models.embeddings`), not bare `python`, so the isolated `.venv` and `src.*` package imports are used.
