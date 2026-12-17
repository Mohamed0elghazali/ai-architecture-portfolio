"""End-to-end Multi-turn Policy & Refund RAG Pipeline orchestrator."""

import re
import time
import uuid

from src.core.timing import ExecutionTimeTracker
from src.db.postgres import PostgresClient
from src.models.reranker import MultilingualRerankerOnnx
from src.models.schemas import (
    ChatRequest,
    ChatResponse,
    Citation,
    IngestRequest,
    IngestResponse,
)
from src.rag.generator import ResponseGenerator
from src.rag.guardrails import InputGuardrail, OutputGuardrail
from src.rag.intent_router import IntentRouter, IntentType
from src.rag.memory_compactor import MemoryCompactor
from src.rag.query_processor import QuestionDecomposer, QueryRewriter
from src.rag.retriever import VectorRetriever


class RAGPipeline:
    """Orchestrates every RAG stage and records per-step execution timings."""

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

    async def run(self, request: ChatRequest, user_id: str) -> ChatResponse:
        """Execute the full multi-turn RAG pipeline with per-step timing."""
        tracker = ExecutionTimeTracker()
        total_start = time.perf_counter()

        with tracker.track("input_guardrail_ms"):
            input_check = await self.input_guardrail.check(request.query)

        if not input_check.allowed:
            tracker.record("total_ms", (time.perf_counter() - total_start) * 1000.0)
            timings = tracker.to_schema()
            return ChatResponse(
                session_id=request.session_id,
                answer=input_check.reason or "Your request could not be processed.",
                intent="blocked",
                model_used="guardrail",
                timings=timings,
            )

        sanitized_query = input_check.sanitized_text
        raw_history = await self.postgres.get_chat_history(request.session_id, limit=50)

        with tracker.track("memory_compaction_ms"):
            if self.memory_compactor is not None:
                history = await self.memory_compactor.compact(raw_history)
            else:
                history = [
                    {"role": str(t["role"]), "content": str(t["content"])}
                    for t in raw_history[-6:]
                ]

        with tracker.track("intent_routing_ms"):
            intent_res = await self.intent_router.route(sanitized_query, history)

        if intent_res.intent in {IntentType.GREETING_OR_CHITCHAT, IntentType.OUT_OF_SCOPE}:
            with tracker.track("generation_ms"):
                prompt = (
                    "You are a polite Policy & Refund Assistant. "
                    "Respond briefly to a greeting, or explain that you only answer store policy, "
                    "shipping, privacy, and refund questions."
                )
                llm_res = await self.generator.llm_factory.generate(
                    [
                        {"role": "system", "content": prompt},
                        {"role": "user", "content": sanitized_query},
                    ],
                    temperature=0.3,
                    max_tokens=150,
                )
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
                timings=timings,
            )

        with tracker.track("query_rewrite_ms"):
            rewritten_query = await self.query_rewriter.rewrite(sanitized_query, history)

        with tracker.track("query_decomposition_ms"):
            sub_queries = await self.question_decomposer.decompose(rewritten_query)

        with tracker.track("embedding_ms"):
            query_vectors = self.retriever.embed(sub_queries)

        with tracker.track("vector_search_ms"):
            candidates = await self.retriever.search(query_vectors, top_k=10)

        with tracker.track("reranking_ms"):
            reranked = self.reranker.rerank(rewritten_query, candidates, top_n=5)

        with tracker.track("generation_ms"):
            llm_res = await self.generator.generate(sanitized_query, reranked, history)

        with tracker.track("output_guardrail_ms"):
            output_check = await self.output_guardrail.check(llm_res.content, reranked)

        tracker.record("total_ms", (time.perf_counter() - total_start) * 1000.0)
        timings = tracker.to_schema()

        citations = [
            Citation(
                doc_id=str(doc.get("doc_id", "unknown")),
                title=str(doc.get("title", "Policy")),
                version=doc.get("version"),
                score=float(doc.get("rerank_score", doc.get("score", 0.0))),
                snippet=str(doc.get("text", ""))[:200],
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
            timings=timings,
        )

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
