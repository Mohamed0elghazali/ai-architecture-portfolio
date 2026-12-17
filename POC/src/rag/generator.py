"""Grounded response generator using LLMFactory (Groq + Ollama fallback)."""

from typing import Any
from src.llm.base import LLMResponse
from src.llm.factory import LLMFactory

_GENERATOR_SYSTEM_PROMPT = (
    "You are a helpful e-commerce Policy & Refund Assistant. "
    "Answer the user's question using ONLY the provided policy context. "
    "Cite the policy title and version in your answer. "
    "If the context does not contain the answer, clearly say you don't know based on the available policies. "
    "Respond in the same language as the user (English or Arabic) and keep answers concise."
)


class ResponseGenerator:
    """Generates policy-grounded answers with citations."""

    def __init__(self, llm_factory: LLMFactory) -> None:
        self.llm_factory = llm_factory

    async def generate(
        self,
        query: str,
        context_chunks: list[dict[str, Any]],
        history: list[dict[str, str]],
    ) -> LLMResponse:
        """Synthesize a grounded response from reranked policy chunks and history."""
        if not context_chunks:
            return LLMResponse(
                content="I couldn't find relevant information in the available policy documents.",
                model="none",
                provider="fallback-no-context",
            )

        formatted_context = "\n\n".join(
            f"[Policy: {c.get('title', 'Policy')} v{c.get('version', '1.0')}]\n{c.get('text', '')}"
            for c in context_chunks
        )
        recent = [{"role": t["role"], "content": t["content"]} for t in history[-6:]]

        messages = [
            {"role": "system", "content": _GENERATOR_SYSTEM_PROMPT},
            *recent,
            {
                "role": "user",
                "content": f"Policy Context:\n{formatted_context}\n\nQuestion: {query}",
            },
        ]
        return await self.llm_factory.generate(messages, temperature=0.2, max_tokens=350)
