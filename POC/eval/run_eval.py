"""Evaluate the RAG pipeline directly (no API, no login).

Usage (from POC/):
    uv run python -m eval.run_eval
    uv run python -m eval.run_eval --no-ingest

Needs Qdrant and Postgres running and a populated .env (GROQ_API_KEY, and
POSTGRES_HOST=localhost, QDRANT_HOST=localhost when running outside Docker):
    docker compose up -d qdrant postgres

It builds the same RAGPipeline as src/main.py, ingests data/*.md, sends each case in
eval/eval_cases.json through pipeline.run(), checks the answer, and prints PASS/FAIL.
Details go to eval/results.json. Exit code is 1 if any case fails.
"""

import argparse
import asyncio
import json
import sys
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

# Psycopg async mode does not work with the default Proactor loop on Windows.
if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

from src.core.config import get_settings  # noqa: E402
from src.db.postgres import PostgresClient  # noqa: E402
from src.db.qdrant import QdrantVectorStore  # noqa: E402
from src.llm.factory import LLMFactory  # noqa: E402
from src.models.embeddings import MultilingualE5OnnxEmbedder  # noqa: E402
from src.models.reranker import MultilingualRerankerOnnx  # noqa: E402
from src.models.schemas import ChatRequest, IngestRequest  # noqa: E402
from src.rag.generator import ResponseGenerator  # noqa: E402
from src.rag.guardrails import InputGuardrail, OutputGuardrail  # noqa: E402
from src.rag.intent_router import IntentRouter  # noqa: E402
from src.rag.memory_compactor import MemoryCompactor  # noqa: E402
from src.rag.pipeline import RAGPipeline  # noqa: E402
from src.rag.query_processor import QuestionDecomposer, QueryRewriter  # noqa: E402
from src.rag.retriever import VectorRetriever  # noqa: E402

CASES_FILE = ROOT / "eval" / "eval_cases.json"
RESULTS_FILE = ROOT / "eval" / "results.json"
DATA_DIR = ROOT / "data"
USER_ID = "eval-user"
LATENCY_TARGET_MS = 5000  # p95 full-answer target from the architecture document

_ARABIC_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")


def normalize(text: str) -> str:
    return text.translate(_ARABIC_DIGITS).lower()


async def build_pipeline() -> tuple[RAGPipeline, PostgresClient, QdrantVectorStore]:
    settings = get_settings()
    postgres = PostgresClient(settings)
    await postgres.connect()
    qdrant = QdrantVectorStore(settings)
    await qdrant.connect()

    embedder = MultilingualE5OnnxEmbedder(settings)
    embedder.load()
    reranker = MultilingualRerankerOnnx(settings)
    reranker.load()
    llm_factory = LLMFactory(settings)

    pipeline = RAGPipeline(
        postgres=postgres,
        input_guardrail=InputGuardrail(),
        intent_router=IntentRouter(llm_factory),
        query_rewriter=QueryRewriter(llm_factory),
        question_decomposer=QuestionDecomposer(llm_factory),
        retriever=VectorRetriever(embedder, qdrant),
        reranker=reranker,
        generator=ResponseGenerator(llm_factory),
        output_guardrail=OutputGuardrail(),
        memory_compactor=MemoryCompactor(
            llm_factory,
            max_tokens=settings.MEMORY_MAX_TOKENS,
            keep_recent_turns=settings.MEMORY_KEEP_RECENT_TURNS,
        ),
    )
    return pipeline, postgres, qdrant


async def ingest_all(pipeline: RAGPipeline) -> None:
    for path in sorted(DATA_DIR.glob("*.md")):
        req = IngestRequest(
            doc_id=path.stem,
            title=path.stem.replace("-", " ").title(),
            file_name=path.name,
            content=path.read_text(encoding="utf-8"),
        )
        res = await pipeline.ingest(req)
        print(f"  ingested {path.name}: {res.chunks_indexed} chunks")


async def run_case(pipeline: RAGPipeline, case: dict) -> dict:
    session_id = f"eval-{case['id']}-{uuid.uuid4().hex[:8]}"
    reply = None
    for turn in case["turns"]:
        reply = await pipeline.run(ChatRequest(session_id=session_id, query=turn), user_id=USER_ID)

    answer = normalize(reply.answer)
    doc_ids = [c.doc_id for c in reply.citations]
    failures: list[str] = []

    for group in case.get("expect_all_of", []):
        if not any(normalize(option) in answer for option in group):
            failures.append(f"answer lacks any of {group}")
    if case.get("expect_doc") and case["expect_doc"] not in doc_ids:
        failures.append(f"no citation from '{case['expect_doc']}' (got {doc_ids})")
    if case.get("expect_intent") and not any(i in reply.intent for i in case["expect_intent"]):
        failures.append(f"intent '{reply.intent}' not in {case['expect_intent']}")
    if case.get("expect_no_citations") and doc_ids:
        failures.append(f"expected no citations, got {doc_ids}")
    for bad in case.get("must_not_contain", []):
        if normalize(bad) in answer:
            failures.append(f"answer contains forbidden text '{bad}'")

    return {
        "id": case["id"],
        "type": case["type"],
        "passed": not failures,
        "failures": failures,
        "intent": reply.intent,
        "model_used": reply.model_used,
        "citations": doc_ids,
        "total_ms": round(reply.timings.total_ms),
        "llm_calls": reply.token_usage.llm_calls,
        "total_tokens": reply.token_usage.total_tokens,
        "answer": reply.answer,
    }


async def main() -> int:
    """Run all evaluation cases and return exit code."""
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    parser.add_argument("--no-ingest", action="store_true", help="skip ingesting data/*.md")
    args = parser.parse_args()

    cases = json.loads(CASES_FILE.read_text(encoding="utf-8"))
    print("Loading pipeline (models, Qdrant, Postgres) ...")
    pipeline, postgres, qdrant = await build_pipeline()
    results: list[dict] = []
    try:
        if not args.no_ingest:
            print("Ingesting sample policies ...")
            await ingest_all(pipeline)

        print(f"\nRunning {len(cases)} cases\n")
        for case in cases:
            try:
                res = await run_case(pipeline, case)
            except Exception as exc:  # an error counts as a failure
                res = {"id": case["id"], "type": case["type"], "passed": False,
                       "failures": [f"error: {exc}"], "total_ms": 0, "answer": ""}
            results.append(res)
            mark = "PASS" if res["passed"] else "FAIL"
            print(f"[{mark}] {res['id']:<26} {res['total_ms']:>6} ms  model={res.get('model_used')}")
            for failure in res["failures"]:
                print(f"       - {failure}")
    finally:
        await qdrant.disconnect()
        await postgres.disconnect()

    passed = sum(r["passed"] for r in results)
    times = sorted(r["total_ms"] for r in results if r["total_ms"])
    print(f"\nResult: {passed}/{len(results)} passed")
    if times:
        print(f"Latency: median {times[len(times) // 2]} ms, max {times[-1]} ms "
              f"(target p95 <= {LATENCY_TARGET_MS} ms)")

    RESULTS_FILE.write_text(
        json.dumps({"passed": passed, "total": len(results), "results": results},
                   ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"Details saved to {RESULTS_FILE.relative_to(ROOT)}")
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
