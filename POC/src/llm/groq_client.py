"""Groq LLM client supporting GPT-OSS-120B (generation) and GPT-OSS-20B (routing/rewriting)."""

from typing import AsyncIterator
from groq import AsyncGroq
from src.core.config import Settings
from src.llm.base import BaseLLMClient, LLMResponse, LLMStreamEvent


class GroqClient(BaseLLMClient):
    """Primary LLM client using Groq API."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.model = settings.GROQ_MODEL
        self.fast_model = settings.GROQ_FAST_MODEL
        self.api_key = settings.GROQ_API_KEY
        self._client = AsyncGroq(api_key=self.api_key) if self.api_key else None

    async def generate(
        self,
        messages: list[dict[str, str]],
        temperature: float = 0.2,
        max_tokens: int = 350,
        model: str | None = None,
    ) -> LLMResponse:
        """Call Groq chat completions API."""
        if not self._client:
            raise ValueError("GROQ_API_KEY is not configured.")

        target_model = model or self.model
        completion = await self._client.chat.completions.create(
            model=target_model,
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
        )
        content = completion.choices[0].message.content or ""
        usage = getattr(completion, "usage", None)
        prompt_tokens = int(getattr(usage, "prompt_tokens", 0) or 0)
        completion_tokens = int(getattr(usage, "completion_tokens", 0) or 0)
        total_tokens = int(getattr(usage, "total_tokens", 0) or (prompt_tokens + completion_tokens))

        return LLMResponse(
            content=content,
            model=target_model,
            provider="groq",
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            total_tokens=total_tokens,
        )

    async def generate_stream(
        self,
        messages: list[dict[str, str]],
        temperature: float = 0.2,
        max_tokens: int = 350,
        model: str | None = None,
    ) -> AsyncIterator[LLMStreamEvent]:
        """Stream tokens from Groq chat completions API."""
        if not self._client:
            raise ValueError("GROQ_API_KEY is not configured.")

        target_model = model or self.model
        stream = await self._client.chat.completions.create(
            model=target_model,
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
            stream=True,
        )

        chunks: list[str] = []
        prompt_tokens = 0
        completion_tokens = 0
        total_tokens = 0

        async for chunk in stream:
            delta = chunk.choices[0].delta.content if chunk.choices else None
            if delta:
                chunks.append(delta)
                yield LLMStreamEvent(type="token", token=delta)

            x_groq = getattr(chunk, "x_groq", None)
            usage = getattr(chunk, "usage", None) or (getattr(x_groq, "usage", None) if x_groq else None)
            if usage:
                prompt_tokens = int(getattr(usage, "prompt_tokens", 0) or 0)
                completion_tokens = int(getattr(usage, "completion_tokens", 0) or 0)
                total_tokens = int(getattr(usage, "total_tokens", 0) or (prompt_tokens + completion_tokens))

        yield LLMStreamEvent(
            type="done",
            response=LLMResponse(
                content="".join(chunks),
                model=target_model,
                provider="groq",
                prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens,
                total_tokens=total_tokens,
            ),
        )

    async def health_check(self) -> bool:
        """Check Groq API availability."""
        if not self._client:
            return False
        try:
            await self._client.models.list()
            return True
        except Exception:
            return False
