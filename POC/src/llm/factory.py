"""LLM Factory managing primary Groq client and local Ollama fallback."""

import logging
from src.core.config import Settings
from src.llm.base import LLMResponse
from src.llm.groq_client import GroqClient
from src.llm.ollama_client import OllamaClient

logger = logging.getLogger(__name__)


class LLMFactory:
    """Routes generation to Groq (GPT-OSS-120B) and falls back to Ollama on failure."""

    def __init__(self, settings: Settings) -> None:
        self.primary = GroqClient(settings)
        self.fallback = OllamaClient(settings)

    async def generate(
        self,
        messages: list[dict[str, str]],
        temperature: float = 0.2,
        max_tokens: int = 350,
    ) -> LLMResponse:
        """Try primary Groq LLM and automatically fall back to local Ollama if it fails."""
        try:
            return await self.primary.generate(
                messages=messages,
                temperature=temperature,
                max_tokens=max_tokens,
            )
        except Exception as exc:
            logger.warning("Primary Groq LLM failed (%s). Falling back to Ollama.", exc)
            return await self.fallback.generate(
                messages=messages,
                temperature=temperature,
                max_tokens=max_tokens,
            )


if __name__ == "__main__":
    import asyncio
    import time
    from src.core.config import get_settings

    async def _test() -> None:
        factory = LLMFactory(get_settings())
        t0 = time.perf_counter()
        res = await factory.generate(
            [{"role": "user", "content": "ما هي سياسة الاسترجاع؟ أجب بجملة واحدة."}]
        )
        print(
            f"LLMFactory -> provider={res.provider} model={res.model} "
            f"in {(time.perf_counter() - t0) * 1000:.1f} ms:"
        )
        print(res.content)

    asyncio.run(_test())
