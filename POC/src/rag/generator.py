"""Grounded response generator using LLMFactory (Groq + Ollama fallback)."""

from typing import Any, AsyncIterator
from src.llm.base import LLMResponse, LLMStreamEvent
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

    @staticmethod
    def _build_messages(
        query: str,
        context_chunks: list[dict[str, Any]],
        history: list[dict[str, str]],
    ) -> list[dict[str, str]]:
        formatted_context = "\n\n".join(
            f"[Policy: {c.get('title', 'Policy')} v{c.get('version', '1.0')}]\n{c.get('text', '')}"
            for c in context_chunks
        )
        recent = [{"role": t["role"], "content": t["content"]} for t in history[-6:]]
        return [
            {"role": "system", "content": _GENERATOR_SYSTEM_PROMPT},
            *recent,
            {
                "role": "user",
                "content": f"Policy Context:\n{formatted_context}\n\nQuestion: {query}",
            },
        ]

    async def generate(
        self,
        query: str,
        context_chunks: list[dict[str, Any]],
        history: list[dict[str, str]],
        force_primary_failure: bool = False,
        usage_log: list[LLMResponse] | None = None,
    ) -> LLMResponse:
        """Synthesize a grounded response from reranked policy chunks using the 120B model."""
        if not context_chunks:
            return LLMResponse(
                content="I couldn't find relevant information in the available policy documents.",
                model="none",
                provider="fallback-no-context",
            )

        messages = self._build_messages(query, context_chunks, history)
        res = await self.llm_factory.generate(
            messages,
            temperature=0.2,
            max_tokens=350,
            use_fast_model=False,
            force_primary_failure=force_primary_failure,
        )
        if usage_log is not None:
            usage_log.append(res)
        return res

    async def generate_stream(
        self,
        query: str,
        context_chunks: list[dict[str, Any]],
        history: list[dict[str, str]],
        force_primary_failure: bool = False,
    ) -> AsyncIterator[LLMStreamEvent]:
        """Stream grounded answer tokens using the 120B model (with Ollama fallback)."""
        if not context_chunks:
            msg = "I couldn't find relevant information in the available policy documents."
            yield LLMStreamEvent(type="token", token=msg)
            yield LLMStreamEvent(
                type="done",
                response=LLMResponse(content=msg, model="none", provider="fallback-no-context"),
            )
            return

        messages = self._build_messages(query, context_chunks, history)
        async for event in self.llm_factory.generate_stream(
            messages,
            temperature=0.2,
            max_tokens=350,
            use_fast_model=False,
            force_primary_failure=force_primary_failure,
        ):
            yield event
