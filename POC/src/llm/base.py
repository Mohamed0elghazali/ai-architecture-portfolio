"""Abstract base interface for LLM providers."""

from abc import ABC, abstractmethod
from typing import AsyncIterator
from pydantic import BaseModel


class LLMResponse(BaseModel):
    """Standardized LLM completion output with token usage."""

    content: str
    model: str
    provider: str
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0


class LLMStreamEvent(BaseModel):
    """Single event emitted during streaming generation."""

    type: str  # "token" or "done"
    token: str = ""
    response: LLMResponse | None = None


class BaseLLMClient(ABC):
    """Abstract base class for LLM backends (Groq, Ollama, etc.)."""

    @abstractmethod
    async def generate(
        self,
        messages: list[dict[str, str]],
        temperature: float = 0.2,
        max_tokens: int = 350,
        model: str | None = None,
    ) -> LLMResponse:
        """Generate a completion from chat messages."""

    @abstractmethod
    async def generate_stream(
        self,
        messages: list[dict[str, str]],
        temperature: float = 0.2,
        max_tokens: int = 350,
        model: str | None = None,
    ) -> AsyncIterator[LLMStreamEvent]:
        """Stream completion tokens and yield a final LLMResponse event."""
        yield  # pragma: no cover

    @abstractmethod
    async def health_check(self) -> bool:
        """Return True if the LLM provider is reachable."""
