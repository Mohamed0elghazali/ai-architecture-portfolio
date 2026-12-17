"""Local Ollama LLM client used as automatic fallback."""

import httpx
from src.core.config import Settings
from src.llm.base import BaseLLMClient, LLMResponse


class OllamaClient(BaseLLMClient):
    """Fallback LLM client running locally via Ollama."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.base_url = settings.OLLAMA_BASE_URL.rstrip("/")
        self.model = settings.OLLAMA_MODEL

    async def generate(
        self,
        messages: list[dict[str, str]],
        temperature: float = 0.2,
        max_tokens: int = 350,
    ) -> LLMResponse:
        """Call local Ollama chat API."""
        payload = {
            "model": self.model,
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
        return LLMResponse(content=content, model=self.model, provider="ollama")

    async def health_check(self) -> bool:
        """Check local Ollama server availability."""
        try:
            async with httpx.AsyncClient(base_url=self.base_url, timeout=5.0) as client:
                resp = await client.get("/api/tags")
                return resp.status_code == 200
        except Exception:
            return False


if __name__ == "__main__":
    import asyncio
    import time
    from src.core.config import get_settings

    async def _test() -> None:
        settings = get_settings()
        # Note: when testing outside Docker on your PC, set OLLAMA_BASE_URL=http://localhost:11434
        client = OllamaClient(settings)
        t0 = time.perf_counter()
        res = await client.generate(
            [{"role": "user", "content": "Say hello in one short sentence."}]
        )
        print(f"Ollama ({res.model}) responded in {(time.perf_counter() - t0) * 1000:.1f} ms:")
        print(res.content)

    asyncio.run(_test())
