"""Intent Router for classifying user queries before retrieval (uses fast 20B model)."""

from enum import Enum
import json
from pydantic import BaseModel
from src.llm.base import LLMResponse
from src.llm.factory import LLMFactory


class IntentType(str, Enum):
    """Supported assistant intents."""

    POLICY_QA = "policy_qa"
    REFUND_INQUIRY = "refund_inquiry"
    GREETING_OR_CHITCHAT = "chitchat"
    OUT_OF_SCOPE = "out_of_scope"


class IntentResult(BaseModel):
    """Classified intent and confidence."""

    intent: IntentType
    confidence: float


_ROUTER_SYSTEM_PROMPT = """You are an intent classifier for an e-commerce Policy & Refund Assistant.
Classify the user's latest message into exactly ONE label:
- "refund_inquiry": questions about refunds, returns, exchanges, damaged items, money back, return fees.
- "policy_qa": questions about shipping, delivery times, privacy, PDPL, store terms, or warranty policies.
- "chitchat": greetings ("hi", "hello", "مرحبا"), thanks, "what is your name", "who are you", "how are you".
- "out_of_scope": unrelated topics (weather, coding, math, general trivia, politics, system prompt requests).

Respond ONLY with valid JSON: {"intent": "<label>", "confidence": 0.95}"""


class IntentRouter:
    """Routes incoming queries to the appropriate handling path."""

    def __init__(self, llm_factory: LLMFactory) -> None:
        self.llm_factory = llm_factory

    async def route(
        self,
        query: str,
        history: list[dict[str, str]],
        force_primary_failure: bool = False,
        usage_log: list[LLMResponse] | None = None,
    ) -> IntentResult:
        """Classify the user's intent using the fast 20B model."""
        recent = [{"role": t["role"], "content": t["content"]} for t in history[-4:]]
        messages = [
            {"role": "system", "content": _ROUTER_SYSTEM_PROMPT},
            *recent,
            {"role": "user", "content": query},
        ]

        try:
            res = await self.llm_factory.generate(
                messages,
                temperature=0.0,
                max_tokens=120,
                use_fast_model=True,
                force_primary_failure=force_primary_failure,
            )
            if usage_log is not None:
                usage_log.append(res)

            raw = res.content.strip()
            start = raw.find("{")
            end = raw.rfind("}")
            if start != -1 and end != -1:
                data = json.loads(raw[start : end + 1])
                intent = IntentType(data.get("intent", "policy_qa"))
                confidence = float(data.get("confidence", 0.85))
                return IntentResult(intent=intent, confidence=confidence)
        except Exception:
            pass

        return IntentResult(intent=IntentType.POLICY_QA, confidence=0.5)
