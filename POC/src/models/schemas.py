"""Pydantic schemas for Auth, RAG Chat, Citations, and Ingestion."""

from pydantic import BaseModel, Field
from src.core.timing import StepTimings


class RegisterRequest(BaseModel):
    """User registration payload."""

    email: str
    password: str
    full_name: str


class LoginRequest(BaseModel):
    """User login payload."""

    email: str
    password: str


class TokenResponse(BaseModel):
    """JWT access token response."""

    access_token: str
    token_type: str = "bearer"


class UserProfile(BaseModel):
    """Authenticated user profile."""

    user_id: str
    email: str
    full_name: str


class Citation(BaseModel):
    """Source policy citation returned with an answer."""

    doc_id: str
    title: str
    version: str | None = None
    score: float
    snippet: str


class ChatRequest(BaseModel):
    """Multi-turn RAG chat request."""

    session_id: str
    query: str
    language: str = "auto"


class ChatResponse(BaseModel):
    """Multi-turn RAG chat response with citations and step timings."""

    session_id: str
    answer: str
    intent: str
    rewritten_query: str | None = None
    decomposed_queries: list[str] = Field(default_factory=list)
    citations: list[Citation] = Field(default_factory=list)
    model_used: str
    timings: StepTimings


class IngestRequest(BaseModel):
    """Policy document ingestion request."""

    doc_id: str
    title: str
    version: str = "1.0"
    content: str


class IngestResponse(BaseModel):
    """Policy document ingestion result."""

    doc_id: str
    chunks_indexed: int
    embedding_ms: float
