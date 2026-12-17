"""Healthcheck endpoints."""

from typing import Any
from fastapi import APIRouter, Request

router = APIRouter(prefix="/api", tags=["health"])


@router.get("/health")
async def health_check(request: Request) -> dict[str, Any]:
    """Return service and dependency health status."""
    llm_factory = getattr(request.app.state, "llm_factory", None)
    groq_ok = await llm_factory.primary.health_check() if llm_factory else False
    ollama_ok = await llm_factory.fallback.health_check() if llm_factory else False

    return {
        "status": "ok",
        "postgres": getattr(request.app.state, "postgres", None) is not None,
        "qdrant": getattr(request.app.state, "qdrant", None) is not None,
        "groq_available": groq_ok,
        "ollama_available": ollama_ok,
    }
