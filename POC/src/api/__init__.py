"""FastAPI API route modules."""

from src.api.routes_auth import router as auth_router
from src.api.routes_health import router as health_router
from src.api.routes_rag import router as rag_router

__all__ = ["auth_router", "health_router", "rag_router"]
