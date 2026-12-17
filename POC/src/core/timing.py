"""Execution time tracking for every stage of the RAG pipeline."""

from contextlib import contextmanager
import time
from typing import Iterator
from pydantic import BaseModel, Field


class StepTimings(BaseModel):
    """Per-step execution durations in milliseconds."""

    input_guardrail_ms: float = 0.0
    memory_compaction_ms: float = 0.0
    intent_routing_ms: float = 0.0
    query_rewrite_ms: float = 0.0
    query_decomposition_ms: float = 0.0
    embedding_ms: float = 0.0
    vector_search_ms: float = 0.0
    reranking_ms: float = 0.0
    generation_ms: float = 0.0
    output_guardrail_ms: float = 0.0
    total_ms: float = 0.0
    extra: dict[str, float] = Field(default_factory=dict)


_KNOWN_STEP_FIELDS = set(StepTimings.model_fields.keys()) - {"total_ms", "extra"}


class ExecutionTimeTracker:
    """Tracks execution time (in ms) for each pipeline step."""

    def __init__(self) -> None:
        self._timings: dict[str, float] = {}

    @contextmanager
    def track(self, step_name: str) -> Iterator[None]:
        """Context manager to measure elapsed time for a named step."""
        start = time.perf_counter()
        try:
            yield
        finally:
            elapsed_ms = (time.perf_counter() - start) * 1000.0
            self.record(step_name, elapsed_ms)

    def record(self, step_name: str, duration_ms: float) -> None:
        """Manually record (or accumulate) a step duration in milliseconds."""
        current = self._timings.get(step_name, 0.0)
        self._timings[step_name] = round(current + duration_ms, 2)

    def to_schema(self) -> StepTimings:
        """Export recorded timings as a StepTimings schema."""
        known: dict[str, float] = {}
        extra: dict[str, float] = {}

        for key, value in self._timings.items():
            if key == "total_ms":
                continue
            if key in _KNOWN_STEP_FIELDS:
                known[key] = value
            else:
                extra[key] = value

        total = self._timings.get(
            "total_ms",
            round(sum(known.values()) + sum(extra.values()), 2),
        )
        return StepTimings(**known, total_ms=total, extra=extra)


if __name__ == "__main__":
    tracker = ExecutionTimeTracker()
    with tracker.track("embedding_ms"):
        time.sleep(0.02)
    with tracker.track("vector_search_ms"):
        time.sleep(0.03)
    tracker.record("custom_step_ms", 12.5)
    print(tracker.to_schema().model_dump_json(indent=2))
