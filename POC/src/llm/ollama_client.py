"""Local Ollama LLM client used as automatic fallback."""

import json
from typing import AsyncIterator
import httpx
from src.core.config import Settings
from src.llm.base import BaseLLMClient, LLMResponse, LLMStreamEvent


class OllamaClient(BaseLLMClient):
    """Fallback LLM client running locally via Ollama."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.base_url = settings.OLLAMA_BASE_URL.rstrip("/")
        self.model = settings.OLLAMA_MODEL
        self.fast_model = settings.OLLAMA_FAST_MODEL

    async def generate(
        self,
        messages: list[dict[str, str]],
        temperature: float = 0.2,
        max_tokens: int = 350,
        model: str | None = None,
    ) -> LLMResponse:
        """Call local Ollama chat API."""
        target_model = model or self.model
        payload = {
            "model": target_model,
            "messages": messages,
            "stream": False,
            "options": {
                "temperature": temperature,
                "num_predict": max_tokens,
            },
        }
        async with httpx.AsyncClient(base_url=self.base_url, timeout=60.0) as client:
            resp = await client.post("/api/chat", json=payload)
            resp.raise_for_status()
            data = resp.json()

        content = data.get("message", {}).get("content", "")
        prompt_tokens = int(data.get("prompt_eval_count", 0) or 0)
        completion_tokens = int(data.get("eval_count", 0) or 0)
        return LLMResponse(
            content=content,
            model=target_model,
            provider="ollama",
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            total_tokens=prompt_tokens + completion_tokens,
        )

    async def generate_stream(
        self,
        messages: list[dict[str, str]],
        temperature: float = 0.2,
        max_tokens: int = 350,
        model: str | None = None,
    ) -> AsyncIterator[LLMStreamEvent]:
        """Stream tokens from local Ollama chat API."""
        target_model = model or self.model
        payload = {
            "model": target_model,
            "messages": messages,
            "stream": True,
            "options": {
                "temperature": temperature,
                "num_predict": max_tokens,
            },
        }
        chunks: list[str] = []
        prompt_tokens = 0
        completion_tokens = 0

        async with httpx.AsyncClient(base_url=self.base_url, timeout=120.0) as client:
            async with client.stream("POST", "/api/chat", json=payload) as resp:
                resp.raise_for_status()
                async for line in resp.aiter_lines():
                    if not line.strip():
                        continue
                    data = json.loads(line)
                    token = data.get("message", {}).get("content", "")
                    if token:
                        chunks.append(token)
                        yield LLMStreamEvent(type="token", token=token)
                    if data.get("done"):
                        prompt_tokens = int(data.get("prompt_eval_count", 0) or 0)
                        completion_tokens = int(data.get("eval_count", 0) or 0)

        yield LLMStreamEvent(
            type="done",
            response=LLMResponse(
                content="".join(chunks),
                model=target_model,
                provider="ollama",
                prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens,
                total_tokens=prompt_tokens + completion_tokens,
            ),
        )

    async def health_check(self) -> bool:
        """Check local Ollama server availability."""
        try:
            async with httpx.AsyncClient(base_url=self.base_url, timeout=5.0) as client:
                resp = await client.get("/api/tags")
                return resp.status_code == 200
        except Exception:
            return False
