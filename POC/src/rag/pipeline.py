"""End-to-end Multi-turn Policy & Refund RAG Pipeline orchestrator."""

import json
import re
import time
from typing import AsyncIterator
import uuid

from src.core.timing import ExecutionTimeTracker
from src.db.postgres import PostgresClient
from src.llm.base import LLMResponse
from src.models.reranker import MultilingualRerankerOnnx
from src.models.schemas import (
    ChatRequest,
    ChatResponse,
    Citation,
    IngestRequest,
    IngestResponse,
    TokenUsage,
)
from src.rag.generator import ResponseGenerator
from src.rag.guardrails import InputGuardrail, OutputGuardrail
from src.rag.intent_router import IntentRouter, IntentType
from src.rag.memory_compactor import MemoryCompactor
from src.rag.query_processor import QuestionDecomposer, QueryRewriter
from src.rag.retriever import VectorRetriever

VECTOR_DB_FALLBACK_MESSAGE = (
    "The policy knowledge base is temporarily unavailable. "
    "Please try again shortly or contact customer support for immediate assistance."
)


class RAGPipeline:
    """Orchestrates every RAG stage and records per-step execution timings & token usage."""

    def __init__(
        self,
        postgres: PostgresClient,
        input_guardrail: InputGuardrail,
        intent_router: IntentRouter,
        query_rewriter: QueryRewriter,
        question_decomposer: QuestionDecomposer,
        retriever: VectorRetriever,
        reranker: MultilingualRerankerOnnx,
        generator: ResponseGenerator,
        output_guardrail: OutputGuardrail,
        memory_compactor: MemoryCompactor | None = None,
    ) -> None:
        self.postgres = postgres
        self.input_guardrail = input_guardrail
        self.intent_router = intent_router
        self.query_rewriter = query_rewriter
        self.question_decomposer = question_decomposer
        self.retriever = retriever
        self.reranker = reranker
        self.generator = generator
        self.output_guardrail = output_guardrail
        self.memory_compactor = memory_compactor

    @staticmethod
    def _aggregate_usage(usage_log: list[LLMResponse]) -> TokenUsage:
        return TokenUsage(
            prompt_tokens=sum(u.prompt_tokens for u in usage_log),
            completion_tokens=sum(u.completion_tokens for u in usage_log),
            total_tokens=sum(u.total_tokens for u in usage_log),
            llm_calls=len(usage_log),
        )

    async def run(self, request: ChatRequest, user_id: str) -> ChatResponse:
        """Execute the full multi-turn RAG pipeline with per-step timing and token tracking."""
        tracker = ExecutionTimeTracker()
        total_start = time.perf_counter()
        usage_log: list[LLMResponse] = []
        fail_llm = request.simulate_llm_failure

        with tracker.track("input_guardrail_ms"):
            input_check = await self.input_guardrail.check(request.query)

        if not input_check.allowed:
            tracker.record("total_ms", (time.perf_counter() - total_start) * 1000.0)
            return ChatResponse(
                session_id=request.session_id,
                answer=input_check.reason or "Your request could not be processed.",
                intent="blocked",
                model_used="guardrail",
                token_usage=self._aggregate_usage(usage_log),
                timings=tracker.to_schema(),
            )

        sanitized_query = input_check.sanitized_text
        raw_history = await self.postgres.get_chat_history(request.session_id, limit=50)

        with tracker.track("memory_compaction_ms"):
            if self.memory_compactor is not None:
                history = await self.memory_compactor.compact(
                    raw_history,
                    force_primary_failure=fail_llm,
                    usage_log=usage_log,
                )
            else:
                history = [
                    {"role": str(t["role"]), "content": str(t["content"])}
                    for t in raw_history[-6:]
                ]

        with tracker.track("intent_routing_ms"):
            intent_res = await self.intent_router.route(
                sanitized_query,
                history,
                force_primary_failure=fail_llm,
                usage_log=usage_log,
            )

        if intent_res.intent in {IntentType.GREETING_OR_CHITCHAT, IntentType.OUT_OF_SCOPE}:
            with tracker.track("generation_ms"):
                prompt = (
                    "You are a polite e-commerce Policy & Refund Assistant. "
                    "If the user greets you or asks who you are, introduce yourself briefly. "
                    "If the question is out of scope, politely explain that you only answer "
                    "store policy, shipping, privacy, and refund questions."
                )
                llm_res = await self.generator.llm_factory.generate(
                    [
                        {"role": "system", "content": prompt},
                        {"role": "user", "content": sanitized_query},
                    ],
                    temperature=0.3,
                    max_tokens=150,
                    use_fast_model=True,
                    force_primary_failure=fail_llm,
                )
                usage_log.append(llm_res)
            with tracker.track("output_guardrail_ms"):
                output_check = await self.output_guardrail.check(llm_res.content, [])

            tracker.record("total_ms", (time.perf_counter() - total_start) * 1000.0)
            timings = tracker.to_schema()
            await self.postgres.save_chat_turn(request.session_id, user_id, "user", sanitized_query)
            await self.postgres.save_chat_turn(
                request.session_id, user_id, "assistant", output_check.sanitized_text, timings
            )
            return ChatResponse(
                session_id=request.session_id,
                answer=output_check.sanitized_text,
                intent=intent_res.intent.value,
                model_used=f"{llm_res.provider}:{llm_res.model}",
                token_usage=self._aggregate_usage(usage_log),
                timings=timings,
            )

        with tracker.track("query_rewrite_ms"):
            rewritten_query = await self.query_rewriter.rewrite(
                sanitized_query,
                history,
                force_primary_failure=fail_llm,
                usage_log=usage_log,
            )

        with tracker.track("query_decomposition_ms"):
            sub_queries = await self.question_decomposer.decompose(
                rewritten_query,
                force_primary_failure=fail_llm,
                usage_log=usage_log,
            )

        with tracker.track("embedding_ms"):
            query_vectors = self.retriever.embed(sub_queries)

        try:
            with tracker.track("vector_search_ms"):
                if request.simulate_vector_db_failure:
                    raise ConnectionError("Simulated Vector DB (Qdrant) failure.")
                candidates = await self.retriever.search(query_vectors, top_k=10)
        except Exception:
            tracker.record("total_ms", (time.perf_counter() - total_start) * 1000.0)
            timings = tracker.to_schema()
            return ChatResponse(
                session_id=request.session_id,
                answer=VECTOR_DB_FALLBACK_MESSAGE,
                intent=f"{intent_res.intent.value} (vector_db_fallback)",
                rewritten_query=rewritten_query,
                decomposed_queries=sub_queries,
                model_used="fallback:predefined",
                token_usage=self._aggregate_usage(usage_log),
                timings=timings,
            )

        with tracker.track("reranking_ms"):
            reranked = self.reranker.rerank(rewritten_query, candidates, top_n=5)

        with tracker.track("generation_ms"):
            llm_res = await self.generator.generate(
                sanitized_query,
                reranked,
                history,
                force_primary_failure=fail_llm,
                usage_log=usage_log,
            )

        with tracker.track("output_guardrail_ms"):
            output_check = await self.output_guardrail.check(llm_res.content, reranked)

        tracker.record("total_ms", (time.perf_counter() - total_start) * 1000.0)
        timings = tracker.to_schema()

        citations = [
            Citation(
                doc_id=str(doc.get("doc_id", "unknown")),
                title=str(doc.get("title", "Policy")),
                file_name=doc.get("file_name") or f"{doc.get('doc_id', 'policy')}.md",
                version=doc.get("version"),
                score=float(doc.get("rerank_score", doc.get("score", 0.0))),
                vector_score=float(doc.get("score", 0.0)),
                snippet=str(doc.get("text", ""))[:200],
                text=str(doc.get("text", "")),
            )
            for doc in reranked
        ]

        await self.postgres.save_chat_turn(request.session_id, user_id, "user", sanitized_query)
        await self.postgres.save_chat_turn(
            request.session_id, user_id, "assistant", output_check.sanitized_text, timings
        )

        return ChatResponse(
            session_id=request.session_id,
            answer=output_check.sanitized_text,
            intent=intent_res.intent.value,
            rewritten_query=rewritten_query,
            decomposed_queries=sub_queries,
            citations=citations,
            model_used=f"{llm_res.provider}:{llm_res.model}",
            token_usage=self._aggregate_usage(usage_log),
            timings=timings,
        )

    async def run_stream(self, request: ChatRequest, user_id: str) -> AsyncIterator[str]:
        """Execute the RAG pipeline and yield SSE-formatted JSON events."""
        def _sse(event_type: str, **payload) -> str:
            return f"data: {json.dumps({'type': event_type, **payload})}\n\n"

        tracker = ExecutionTimeTracker()
        total_start = time.perf_counter()
        usage_log: list[LLMResponse] = []
        fail_llm = request.simulate_llm_failure

        yield _sse("status", step="Checking input guardrails...")
        with tracker.track("input_guardrail_ms"):
            input_check = await self.input_guardrail.check(request.query)

        if not input_check.allowed:
            tracker.record("total_ms", (time.perf_counter() - total_start) * 1000.0)
            msg = input_check.reason or "Your request could not be processed."
            yield _sse("token", content=msg)
            resp = ChatResponse(
                session_id=request.session_id,
                answer=msg,
                intent="blocked",
                model_used="guardrail",
                token_usage=self._aggregate_usage(usage_log),
                timings=tracker.to_schema(),
            )
            yield _sse("done", payload=resp.model_dump())
            return

        sanitized_query = input_check.sanitized_text
        raw_history = await self.postgres.get_chat_history(request.session_id, limit=50)

        with tracker.track("memory_compaction_ms"):
            if self.memory_compactor is not None:
                history = await self.memory_compactor.compact(
                    raw_history,
                    force_primary_failure=fail_llm,
                    usage_log=usage_log,
                )
            else:
                history = [
                    {"role": str(t["role"]), "content": str(t["content"])}
                    for t in raw_history[-6:]
                ]

        yield _sse("status", step="Routing intent...")
        with tracker.track("intent_routing_ms"):
            intent_res = await self.intent_router.route(
                sanitized_query,
                history,
                force_primary_failure=fail_llm,
                usage_log=usage_log,
            )

        if intent_res.intent in {IntentType.GREETING_OR_CHITCHAT, IntentType.OUT_OF_SCOPE}:
            yield _sse("status", step="Generating response...")
            prompt = (
                "You are a polite e-commerce Policy & Refund Assistant. "
                "If the user greets you or asks who you are, introduce yourself briefly. "
                "If the question is out of scope, politely explain that you only answer "
                "store policy, shipping, privacy, and refund questions."
            )
            llm_res: LLMResponse | None = None
            gen_start = time.perf_counter()
            async for ev in self.generator.llm_factory.generate_stream(
                [
                    {"role": "system", "content": prompt},
                    {"role": "user", "content": sanitized_query},
                ],
                temperature=0.3,
                max_tokens=150,
                use_fast_model=True,
                force_primary_failure=fail_llm,
            ):
                if ev.type == "token":
                    yield _sse("token", content=ev.token)
                elif ev.type == "done" and ev.response is not None:
                    llm_res = ev.response
            tracker.record("generation_ms", (time.perf_counter() - gen_start) * 1000.0)
            assert llm_res is not None
            usage_log.append(llm_res)

            with tracker.track("output_guardrail_ms"):
                output_check = await self.output_guardrail.check(llm_res.content, [])

            tracker.record("total_ms", (time.perf_counter() - total_start) * 1000.0)
            timings = tracker.to_schema()
            await self.postgres.save_chat_turn(request.session_id, user_id, "user", sanitized_query)
            await self.postgres.save_chat_turn(
                request.session_id, user_id, "assistant", output_check.sanitized_text, timings
            )
            resp = ChatResponse(
                session_id=request.session_id,
                answer=output_check.sanitized_text,
                intent=intent_res.intent.value,
                model_used=f"{llm_res.provider}:{llm_res.model}",
                token_usage=self._aggregate_usage(usage_log),
                timings=timings,
            )
            yield _sse("done", payload=resp.model_dump())
            return

        yield _sse("status", step="Rewriting & decomposing query...")
        with tracker.track("query_rewrite_ms"):
            rewritten_query = await self.query_rewriter.rewrite(
                sanitized_query,
                history,
                force_primary_failure=fail_llm,
                usage_log=usage_log,
            )

        with tracker.track("query_decomposition_ms"):
            sub_queries = await self.question_decomposer.decompose(
                rewritten_query,
                force_primary_failure=fail_llm,
                usage_log=usage_log,
            )

        yield _sse("status", step="Embedding & searching Vector DB...")
        with tracker.track("embedding_ms"):
            query_vectors = self.retriever.embed(sub_queries)

        try:
            with tracker.track("vector_search_ms"):
                if request.simulate_vector_db_failure:
                    raise ConnectionError("Simulated Vector DB (Qdrant) failure.")
                candidates = await self.retriever.search(query_vectors, top_k=10)
        except Exception:
            tracker.record("total_ms", (time.perf_counter() - total_start) * 1000.0)
            yield _sse("token", content=VECTOR_DB_FALLBACK_MESSAGE)
            resp = ChatResponse(
                session_id=request.session_id,
                answer=VECTOR_DB_FALLBACK_MESSAGE,
                intent=f"{intent_res.intent.value} (vector_db_fallback)",
                rewritten_query=rewritten_query,
                decomposed_queries=sub_queries,
                model_used="fallback:predefined",
                token_usage=self._aggregate_usage(usage_log),
                timings=tracker.to_schema(),
            )
            yield _sse("done", payload=resp.model_dump())
            return

        yield _sse("status", step="Reranking results...")
        with tracker.track("reranking_ms"):
            reranked = self.reranker.rerank(rewritten_query, candidates, top_n=5)

        yield _sse("status", step="Generating answer...")
        llm_res = None
        gen_start = time.perf_counter()
        async for ev in self.generator.generate_stream(
            sanitized_query,
            reranked,
            history,
            force_primary_failure=fail_llm,
        ):
            if ev.type == "token":
                yield _sse("token", content=ev.token)
            elif ev.type == "done" and ev.response is not None:
                llm_res = ev.response
        tracker.record("generation_ms", (time.perf_counter() - gen_start) * 1000.0)
        assert llm_res is not None
        usage_log.append(llm_res)

        with tracker.track("output_guardrail_ms"):
            output_check = await self.output_guardrail.check(llm_res.content, reranked)

        tracker.record("total_ms", (time.perf_counter() - total_start) * 1000.0)
        timings = tracker.to_schema()

        citations = [
            Citation(
                doc_id=str(doc.get("doc_id", "unknown")),
                title=str(doc.get("title", "Policy")),
                file_name=doc.get("file_name") or f"{doc.get('doc_id', 'policy')}.md",
                version=doc.get("version"),
                score=float(doc.get("rerank_score", doc.get("score", 0.0))),
                vector_score=float(doc.get("score", 0.0)),
                snippet=str(doc.get("text", ""))[:200],
                text=str(doc.get("text", "")),
            )
            for doc in reranked
        ]

        await self.postgres.save_chat_turn(request.session_id, user_id, "user", sanitized_query)
        await self.postgres.save_chat_turn(
            request.session_id, user_id, "assistant", output_check.sanitized_text, timings
        )

        resp = ChatResponse(
            session_id=request.session_id,
            answer=output_check.sanitized_text,
            intent=intent_res.intent.value,
            rewritten_query=rewritten_query,
            decomposed_queries=sub_queries,
            citations=citations,
            model_used=f"{llm_res.provider}:{llm_res.model}",
            token_usage=self._aggregate_usage(usage_log),
            timings=timings,
        )
        yield _sse("done", payload=resp.model_dump())

    @staticmethod
    def _chunk_text(content: str, max_chars: int = 800, overlap: int = 120) -> list[str]:
        """Split markdown/text into overlapping chunks, respecting section headings."""
        text = content.strip()
        if not text:
            return []

        sections = re.split(r"(?m)^(?=#{1,3}\s+)", text)
        chunks: list[str] = []

        for section in sections:
            section = section.strip()
            if not section:
                continue
            if len(section) <= max_chars:
                chunks.append(section)
                continue

            start = 0
            while start < len(section):
                end = min(start + max_chars, len(section))
                chunks.append(section[start:end].strip())
                if end >= len(section):
                    break
                start = max(end - overlap, start + 1)

        return chunks

    async def ingest(self, request: IngestRequest) -> IngestResponse:
        """Chunk, embed with multilingual-e5-small ONNX, and index a policy document into Qdrant."""
        chunks = self._chunk_text(request.content)
        if not chunks:
            return IngestResponse(doc_id=request.doc_id, chunks_indexed=0, embedding_ms=0.0)

        tracker = ExecutionTimeTracker()
        with tracker.track("embedding_ms"):
            vectors = self.retriever.embedder.embed_documents(chunks)

        ids = [
            str(uuid.uuid5(uuid.NAMESPACE_URL, f"{request.doc_id}:{request.version}:{idx}"))
            for idx in range(len(chunks))
        ]
        payloads = [
            {
                "doc_id": request.doc_id,
                "title": request.title,
                "file_name": request.file_name or f"{request.doc_id}.md",
                "version": request.version,
                "chunk_index": idx,
                "text": chunk,
            }
            for idx, chunk in enumerate(chunks)
        ]

        await self.retriever.vector_store.upsert_chunks(
            ids=ids,
            vectors=vectors,
            payloads=payloads,
        )

        timings = tracker.to_schema()
        return IngestResponse(
            doc_id=request.doc_id,
            chunks_indexed=len(chunks),
            embedding_ms=timings.embedding_ms,
        )
