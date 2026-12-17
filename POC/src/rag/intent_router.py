"""Intent Router for classifying user queries before retrieval."""

from enum import Enum
import json
from pydantic import BaseModel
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


_ROUTER_SYSTEM_PROMPT = (
    "You are an intent classifier for an e-commerce Policy & Refund assistant. "
    "Classify the user's message into exactly one of: "
    "policy_qa, refund_inquiry, chitchat, out_of_scope. "
    'Respond ONLY with JSON: {"intent": "<label>", "confidence": 0.95}.'
)


class IntentRouter:
    """Routes incoming queries to the appropriate handling path."""

    def __init__(self, llm_factory: LLMFactory) -> None:
        self.llm_factory = llm_factory

    async def route(self, query: str, history: list[dict[str, str]]) -> IntentResult:
        """Classify the user's intent given the current query and chat history."""
        recent = [{"role": t["role"], "content": t["content"]} for t in history[-4:]]
        messages = [
            {"role": "system", "content": _ROUTER_SYSTEM_PROMPT},
            *recent,
            {"role": "user", "content": query},
        ]

        try:
            res = await self.llm_factory.generate(messages, temperature=0.0, max_tokens=60)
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
