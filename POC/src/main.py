"""FastAPI application entrypoint and dependency wiring."""

from contextlib import asynccontextmanager
from typing import AsyncIterator
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from src.api import auth_router, health_router, rag_router
from src.auth.service import AuthService
from src.core.config import get_settings
from src.db.postgres import PostgresClient
from src.db.qdrant import QdrantVectorStore
from src.llm.factory import LLMFactory
from src.models.embeddings import MultilingualE5OnnxEmbedder
from src.models.reranker import MultilingualRerankerOnnx
from src.rag.generator import ResponseGenerator
from src.rag.guardrails import InputGuardrail, OutputGuardrail
from src.rag.intent_router import IntentRouter
from src.rag.memory_compactor import MemoryCompactor
from src.rag.pipeline import RAGPipeline
from src.rag.query_processor import QuestionDecomposer, QueryRewriter
from src.rag.retriever import VectorRetriever


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Initialize DB pools, ONNX embedder, reranker, LLM factory, and RAG pipeline."""
    settings = get_settings()

    postgres = PostgresClient(settings)
    await postgres.connect()

    qdrant = QdrantVectorStore(settings)
    await qdrant.connect()

    embedder = MultilingualE5OnnxEmbedder(settings)
    embedder.load()

    reranker = MultilingualRerankerOnnx(settings)
    reranker.load()

    llm_factory = LLMFactory(settings)
    auth_service = AuthService(settings, postgres)

    rag_pipeline = RAGPipeline(
        postgres=postgres,
        input_guardrail=InputGuardrail(),
        intent_router=IntentRouter(llm_factory),
        query_rewriter=QueryRewriter(llm_factory),
        question_decomposer=QuestionDecomposer(llm_factory),
        retriever=VectorRetriever(embedder, qdrant),
        reranker=reranker,
        generator=ResponseGenerator(llm_factory),
        output_guardrail=OutputGuardrail(),
        memory_compactor=MemoryCompactor(
            llm_factory,
            max_tokens=settings.MEMORY_MAX_TOKENS,
            keep_recent_turns=settings.MEMORY_KEEP_RECENT_TURNS,
        ),
    )

    app.state.postgres = postgres
    app.state.qdrant = qdrant
    app.state.llm_factory = llm_factory
    app.state.auth_service = auth_service
    app.state.rag_pipeline = rag_pipeline

    try:
        yield
    finally:
        await qdrant.disconnect()
        await postgres.disconnect()


def create_app() -> FastAPI:
    """Construct and configure the FastAPI application."""
    settings = get_settings()
    app = FastAPI(
        title=settings.APP_NAME,
        version="0.1.0",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(health_router)
    app.include_router(auth_router)
    app.include_router(rag_router)

    return app


app = create_app()
