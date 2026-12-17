"""LLM Factory managing primary Groq client (20B/120B) and local Ollama fallback."""

import logging
from typing import AsyncIterator
from src.core.config import Settings
from src.llm.base import LLMResponse, LLMStreamEvent
from src.llm.groq_client import GroqClient
from src.llm.ollama_client import OllamaClient

logger = logging.getLogger(__name__)


class LLMFactory:
    """Routes generation to Groq (20B fast / 120B main) and falls back to Ollama on failure."""

    def __init__(self, settings: Settings) -> None:
        self.primary = GroqClient(settings)
        self.fallback = OllamaClient(settings)

    async def generate(
        self,
        messages: list[dict[str, str]],
        temperature: float = 0.2,
        max_tokens: int = 350,
        use_fast_model: bool = False,
        force_primary_failure: bool = False,
    ) -> LLMResponse:
        """Try primary Groq LLM and automatically fall back to local Ollama if it fails."""
        groq_model = self.primary.fast_model if use_fast_model else self.primary.model
        try:
            if force_primary_failure:
                raise RuntimeError("Simulated primary LLM failure.")
            return await self.primary.generate(
                messages=messages,
                temperature=temperature,
                max_tokens=max_tokens,
                model=groq_model,
            )
        except Exception as exc:
            ollama_model = self.fallback.fast_model if use_fast_model else self.fallback.model
            logger.warning(
                "Primary Groq LLM (%s) failed (%s). Falling back to Ollama (%s).",
                groq_model,
                exc,
                ollama_model,
            )
            return await self.fallback.generate(
                messages=messages,
                temperature=temperature,
                max_tokens=max_tokens,
                model=ollama_model,
            )

    async def generate_stream(
        self,
        messages: list[dict[str, str]],
        temperature: float = 0.2,
        max_tokens: int = 350,
        use_fast_model: bool = False,
        force_primary_failure: bool = False,
    ) -> AsyncIterator[LLMStreamEvent]:
        """Stream tokens from Groq and fall back to Ollama if primary fails before emitting tokens."""
        groq_model = self.primary.fast_model if use_fast_model else self.primary.model
        emitted_any = False
        try:
            if force_primary_failure:
                raise RuntimeError("Simulated primary LLM failure.")
            async for event in self.primary.generate_stream(
                messages=messages,
                temperature=temperature,
                max_tokens=max_tokens,
                model=groq_model,
            ):
                if event.type == "token":
                    emitted_any = True
                yield event
        except Exception as exc:
            if emitted_any:
                raise
            ollama_model = self.fallback.fast_model if use_fast_model else self.fallback.model
            logger.warning(
                "Primary Groq stream (%s) failed (%s). Falling back to Ollama (%s).",
                groq_model,
                exc,
                ollama_model,
            )
            async for event in self.fallback.generate_stream(
                messages=messages,
                temperature=temperature,
                max_tokens=max_tokens,
                model=ollama_model,
            ):
                yield event
