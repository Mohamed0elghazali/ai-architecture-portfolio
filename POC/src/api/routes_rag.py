"""Multi-turn Policy & Refund RAG API endpoints."""

from pathlib import Path
from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile, status
from src.auth.service import get_current_user
from src.db.postgres import PostgresClient
from src.models.schemas import (
    ChatRequest,
    ChatResponse,
    IngestRequest,
    IngestResponse,
    UserProfile,
)
from src.rag.pipeline import RAGPipeline

router = APIRouter(prefix="/api/rag", tags=["rag"])


@router.post("/chat", response_model=ChatResponse)
async def chat(
    payload: ChatRequest,
    request: Request,
    current_user: UserProfile = Depends(get_current_user),
) -> ChatResponse:
    """Run multi-turn RAG pipeline and return answer, citations, and step timings."""
    pipeline: RAGPipeline = request.app.state.rag_pipeline
    return await pipeline.run(payload, user_id=current_user.user_id)


@router.post("/ingest", response_model=IngestResponse)
async def ingest_document(
    payload: IngestRequest,
    request: Request,
    current_user: UserProfile = Depends(get_current_user),
) -> IngestResponse:
    """Ingest a policy document into Qdrant using multilingual-e5-small ONNX embeddings."""
    pipeline: RAGPipeline = request.app.state.rag_pipeline
    return await pipeline.ingest(payload)


@router.post("/ingest/file", response_model=IngestResponse)
async def ingest_file(
    request: Request,
    file: UploadFile = File(...),
    doc_id: str | None = Form(default=None),
    title: str | None = Form(default=None),
    version: str = Form(default="1.0"),
    current_user: UserProfile = Depends(get_current_user),
) -> IngestResponse:
    """Upload and ingest a Markdown (.md) or text (.txt) policy file into Qdrant."""
    filename = file.filename or "policy.md"
    suffix = Path(filename).suffix.lower()
    if suffix not in {".md", ".txt", ".markdown"}:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only .md, .markdown, and .txt files are supported.",
        )

    raw_bytes = await file.read()
    try:
        content = raw_bytes.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File must be UTF-8 encoded text.",
        ) from exc

    stem = Path(filename).stem
    ingest_req = IngestRequest(
        doc_id=doc_id or stem,
        title=title or stem.replace("-", " ").replace("_", " ").title(),
        version=version,
        content=content,
    )
    pipeline: RAGPipeline = request.app.state.rag_pipeline
    return await pipeline.ingest(ingest_req)


@router.get("/history/{session_id}")
async def get_session_history(
    session_id: str,
    request: Request,
    current_user: UserProfile = Depends(get_current_user),
) -> list[dict]:
    """Fetch conversation history for a session."""
    postgres: PostgresClient = request.app.state.postgres
    return await postgres.get_chat_history(session_id)
