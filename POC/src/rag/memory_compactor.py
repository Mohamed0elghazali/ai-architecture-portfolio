"""Conversation memory compaction module when chat history exceeds token budget."""

from typing import Any
from src.llm.base import LLMResponse
from src.llm.factory import LLMFactory

_COMPACT_SYSTEM_PROMPT = (
    "Summarize the following earlier conversation turns concisely while preserving "
    "all key policy topics, refund/order details, user preferences, and unresolved questions. "
    "Keep the summary factual and compact."
)


class MemoryCompactor:
    """Compacts multi-turn chat history when estimated tokens exceed max_tokens."""

    def __init__(
        self,
        llm_factory: LLMFactory,
        max_tokens: int = 5000,
        keep_recent_turns: int = 4,
    ) -> None:
        self.llm_factory = llm_factory
        self.max_tokens = max_tokens
        self.keep_recent_turns = keep_recent_turns

    @staticmethod
    def estimate_tokens(messages: list[dict[str, Any]]) -> int:
        """Estimate token count across messages (~4 chars per token + per-message overhead)."""
        total = 0
        for msg in messages:
            content = str(msg.get("content", ""))
            total += max(1, len(content) // 4) + 4
        return total

    async def compact(
        self,
        history: list[dict[str, Any]],
        force_primary_failure: bool = False,
        usage_log: list[LLMResponse] | None = None,
    ) -> list[dict[str, str]]:
        """Return history as-is if within max_tokens, otherwise summarize older turns."""
        normalized = [
            {"role": str(t["role"]), "content": str(t["content"])}
            for t in history
        ]
        if self.estimate_tokens(normalized) <= self.max_tokens:
            return normalized

        if len(normalized) <= self.keep_recent_turns:
            return normalized

        older = normalized[: -self.keep_recent_turns]
        recent = normalized[-self.keep_recent_turns :]

        transcript = "\n".join(f"{t['role']}: {t['content']}" for t in older)
        try:
            res = await self.llm_factory.generate(
                [
                    {"role": "system", "content": _COMPACT_SYSTEM_PROMPT},
                    {"role": "user", "content": transcript},
                ],
                temperature=0.1,
                max_tokens=300,
                use_fast_model=True,
                force_primary_failure=force_primary_failure,
            )
            if usage_log is not None:
                usage_log.append(res)
            summary = res.content.strip()
        except Exception:
            summary = transcript[:1200]

        if not summary:
            return recent

        return [
            {"role": "system", "content": f"Earlier conversation summary:\n{summary}"},
            *recent,
        ]
