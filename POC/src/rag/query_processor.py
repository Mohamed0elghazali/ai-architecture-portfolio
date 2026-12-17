"""Multi-turn query rewriting and complex question decomposition."""

import json
from src.llm.factory import LLMFactory

_REWRITE_SYSTEM_PROMPT = (
    "Rewrite the user's latest message into a standalone search query using the conversation "
    "history. Keep the original language (English or Arabic). Return ONLY the rewritten query."
)

_DECOMPOSE_SYSTEM_PROMPT = (
    "Split the user's question into 1 to 3 short, atomic search queries in the same language. "
    'Respond ONLY with a JSON array of strings, e.g. ["query 1", "query 2"].'
)


class QueryRewriter:
    """Rewrites follow-up queries into standalone queries using conversation history."""

    def __init__(self, llm_factory: LLMFactory) -> None:
        self.llm_factory = llm_factory

    async def rewrite(self, query: str, history: list[dict[str, str]]) -> str:
        """Rewrite a multi-turn query into a self-contained search query."""
        if not history:
            return query

        recent = [{"role": t["role"], "content": t["content"]} for t in history[-6:]]
        messages = [
            {"role": "system", "content": _REWRITE_SYSTEM_PROMPT},
            *recent,
            {"role": "user", "content": query},
        ]
        try:
            res = await self.llm_factory.generate(messages, temperature=0.0, max_tokens=120)
            rewritten = res.content.strip().strip('"')
            return rewritten or query
        except Exception:
            return query


class QuestionDecomposer:
    """Decomposes complex multi-part questions into simpler sub-questions."""

    def __init__(self, llm_factory: LLMFactory) -> None:
        self.llm_factory = llm_factory

    async def decompose(self, query: str) -> list[str]:
        """Split a complex query into one or more atomic sub-queries."""
        messages = [
            {"role": "system", "content": _DECOMPOSE_SYSTEM_PROMPT},
            {"role": "user", "content": query},
        ]
        try:
            res = await self.llm_factory.generate(messages, temperature=0.0, max_tokens=150)
            raw = res.content.strip()
            start = raw.find("[")
            end = raw.rfind("]")
            if start != -1 and end != -1:
                items = json.loads(raw[start : end + 1])
                cleaned = [str(item).strip() for item in items if str(item).strip()]
                if cleaned:
                    return cleaned[:3]
        except Exception:
            pass

        return [query]
