"""Abstract base interface for LLM providers."""

from abc import ABC, abstractmethod
from pydantic import BaseModel


class LLMResponse(BaseModel):
    """Standardized LLM completion output."""

    content: str
    model: str
    provider: str


class BaseLLMClient(ABC):
    """Abstract base class for LLM backends (Groq, Ollama, etc.)."""

    @abstractmethod
    async def generate(
        self,
        messages: list[dict[str, str]],
        temperature: float = 0.2,
        max_tokens: int = 350,
    ) -> LLMResponse:
        """Generate a completion from chat messages."""

    @abstractmethod
    async def health_check(self) -> bool:
        """Return True if the LLM provider is reachable."""
