"""Groq LLM client targeting the GPT-OSS-120B model."""

from groq import AsyncGroq
from src.core.config import Settings
from src.llm.base import BaseLLMClient, LLMResponse


class GroqClient(BaseLLMClient):
    """Primary LLM client using Groq API (openai/gpt-oss-120b)."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.model = settings.GROQ_MODEL
        self.api_key = settings.GROQ_API_KEY
        self._client = AsyncGroq(api_key=self.api_key) if self.api_key else None

    async def generate(
        self,
        messages: list[dict[str, str]],
        temperature: float = 0.2,
        max_tokens: int = 350,
    ) -> LLMResponse:
        """Call Groq chat completions API."""
        if not self._client:
            raise ValueError("GROQ_API_KEY is not configured.")

        completion = await self._client.chat.completions.create(
            model=self.model,
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
        )
        content = completion.choices[0].message.content or ""
        return LLMResponse(content=content, model=self.model, provider="groq")

    async def health_check(self) -> bool:
        """Check Groq API availability."""
        if not self._client:
            return False
        try:
            await self._client.models.list()
            return True
        except Exception as e:
            return False


if __name__ == "__main__":
    import asyncio
    import time
    from src.core.config import get_settings

    async def _test() -> None:
        client = GroqClient(get_settings())
        t0 = time.perf_counter()
        res = await client.generate(
            [{"role": "user", "content": "Say hello in one short sentence."}]
        )
        print(f"Groq ({res.model}) responded in {(time.perf_counter() - t0) * 1000:.1f} ms:")
        print(res.content)

    asyncio.run(_test())
