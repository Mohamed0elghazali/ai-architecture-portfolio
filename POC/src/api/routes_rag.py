"""Multi-turn Policy & Refund RAG API endpoints."""

from fastapi import APIRouter, Depends, Request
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


@router.get("/history/{session_id}")
async def get_session_history(
    session_id: str,
    request: Request,
    current_user: UserProfile = Depends(get_current_user),
) -> list[dict]:
    """Fetch conversation history for a session."""
    postgres: PostgresClient = request.app.state.postgres
    return await postgres.get_chat_history(session_id)
