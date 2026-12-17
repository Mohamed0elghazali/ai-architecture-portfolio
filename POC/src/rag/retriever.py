"""Vector retrieval combining local multilingual-e5-small ONNX embeddings and Qdrant search."""

from typing import Any
from src.db.qdrant import QdrantVectorStore
from src.models.embeddings import MultilingualE5OnnxEmbedder


class VectorRetriever:
    """Embeds queries locally and retrieves candidate chunks from Qdrant."""

    def __init__(
        self,
        embedder: MultilingualE5OnnxEmbedder,
        vector_store: QdrantVectorStore,
    ) -> None:
        self.embedder = embedder
        self.vector_store = vector_store

    def embed(self, queries: list[str]) -> list[list[float]]:
        """Generate local multilingual-e5-small ONNX embeddings for one or more queries."""
        return [self.embedder.embed_query(q) for q in queries if q.strip()]

    async def search(
        self,
        query_vectors: list[list[float]],
        top_k: int = 10,
    ) -> list[dict[str, Any]]:
        """Search Qdrant for each query vector and deduplicate candidate chunks."""
        by_id: dict[str, dict[str, Any]] = {}
        for vector in query_vectors:
            hits = await self.vector_store.search(vector, top_k=top_k)
            for hit in hits:
                hit_id = str(hit["id"])
                existing = by_id.get(hit_id)
                if existing is None or hit["score"] > existing["score"]:
                    by_id[hit_id] = hit

        candidates = list(by_id.values())
        candidates.sort(key=lambda item: item.get("score", 0.0), reverse=True)
        return candidates[:top_k]
