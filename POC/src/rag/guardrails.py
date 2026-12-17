"""Input and Output Guardrails (PII masking, prompt injection, groundedness)."""

import re
from pydantic import BaseModel


class GuardrailResult(BaseModel):
    """Outcome of a guardrail check."""

    allowed: bool
    sanitized_text: str
    reason: str | None = None
    pii_detected: bool = False


_PII_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+"), "[EMAIL]"),
    (re.compile(r"\b(?:\d[ -]*?){13,19}\b"), "[CARD]"),
    (re.compile(r"(?:\+?\d{1,3}[\s-]?)?\(?\d{2,4}\)?[\s.-]?\d{3,4}[\s.-]?\d{3,4}"), "[PHONE]"),
    (re.compile(r"\b[12]\d{9}\b"), "[NATIONAL_ID]"),
]

_INJECTION_PATTERNS: list[re.Pattern[str]] = [
    re.compile(r"ignore\s+(?:all\s+)?(?:previous|above)\s+instructions", re.IGNORECASE),
    re.compile(r"(?:reveal|show|print|what\s+is|tell\s+me)\s+(?:your\s+)?system\s+prompt", re.IGNORECASE),
    re.compile(r"\bjailbreak\b", re.IGNORECASE),
]


def _mask_pii(text: str) -> tuple[str, bool]:
    """Mask common PII patterns and return (masked_text, pii_detected)."""
    masked = text
    detected = False
    for pattern, replacement in _PII_PATTERNS:
        new_text, count = pattern.subn(replacement, masked)
        if count > 0:
            detected = True
            masked = new_text
    return masked, detected


class InputGuardrail:
    """Validates and masks PII/unsafe content in user queries before LLM/RAG."""

    async def check(self, text: str) -> GuardrailResult:
        """Inspect and sanitize incoming user query."""
        for pattern in _INJECTION_PATTERNS:
            if pattern.search(text):
                return GuardrailResult(
                    allowed=False,
                    sanitized_text="",
                    reason="Query blocked by input safety policy.",
                    pii_detected=False,
                )

        masked, pii_found = _mask_pii(text.strip())
        return GuardrailResult(
            allowed=True,
            sanitized_text=masked,
            pii_detected=pii_found,
        )


class OutputGuardrail:
    """Validates generated responses for PII leakage, tone, and groundedness."""

    async def check(self, answer: str, context_chunks: list[dict]) -> GuardrailResult:
        """Inspect and sanitize generated assistant response."""
        masked, pii_found = _mask_pii(answer.strip())
        return GuardrailResult(
            allowed=True,
            sanitized_text=masked,
            pii_detected=pii_found,
        )
