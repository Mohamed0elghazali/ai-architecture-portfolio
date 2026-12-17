"""Qdrant vector database client wrapper."""

from typing import Any
from qdrant_client import AsyncQdrantClient
from qdrant_client.models import Distance, FieldCondition, Filter, MatchValue, PointStruct, VectorParams

from src.core.config import Settings


class QdrantVectorStore:
    """Manages Qdrant collections, upserts, and vector similarity search."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.collection_name = settings.QDRANT_COLLECTION
        self.embedding_dim = settings.EMBEDDING_DIM
        self._client: AsyncQdrantClient | None = None

    async def connect(self) -> None:
        """Initialize Qdrant client and verify/create target collection."""
        self._client = AsyncQdrantClient(
            host=self.settings.QDRANT_HOST,
            port=self.settings.QDRANT_PORT,
        )
        exists = await self._client.collection_exists(self.collection_name)
        if not exists:
            await self._client.create_collection(
                collection_name=self.collection_name,
                vectors_config=VectorParams(
                    size=self.embedding_dim,
                    distance=Distance.COSINE,
                ),
            )

    async def disconnect(self) -> None:
        """Close Qdrant client connection."""
        if self._client is not None:
            await self._client.close()
            self._client = None

    async def upsert_chunks(
        self,
        ids: list[str],
        vectors: list[list[float]],
        payloads: list[dict[str, Any]],
    ) -> None:
        """Upsert document chunks and embeddings into Qdrant."""
        if self._client is None:
            raise RuntimeError("Qdrant client is not connected.")
        if not ids:
            return

        points = [
            PointStruct(id=chunk_id, vector=vec, payload=payload)
            for chunk_id, vec, payload in zip(ids, vectors, payloads)
        ]
        await self._client.upsert(
            collection_name=self.collection_name,
            points=points,
        )

    async def search(
        self,
        query_vector: list[float],
        top_k: int = 10,
        filters: dict[str, Any] | None = None,
    ) -> list[dict[str, Any]]:
        """Search Qdrant for the top-k matching chunks."""
        if self._client is None:
            raise RuntimeError("Qdrant client is not connected.")

        qdrant_filter = None
        if filters:
            qdrant_filter = Filter(
                must=[
                    FieldCondition(key=key, match=MatchValue(value=value))
                    for key, value in filters.items()
                ]
            )

        response = await self._client.query_points(
            collection_name=self.collection_name,
            query=query_vector,
            query_filter=qdrant_filter,
            limit=top_k,
            with_payload=True,
        )
        return [
            {
                "id": str(point.id),
                "score": float(point.score),
                **(point.payload or {}),
            }
            for point in response.points
        ]


if __name__ == "__main__":
    import asyncio
    import uuid
    from src.core.config import get_settings

    async def _test() -> None:
        settings = get_settings()
        # Override QDRANT_HOST=localhost in .env if running outside Docker
        store = QdrantVectorStore(settings)
        await store.connect()
        print(f"Qdrant connected. Collection '{store.collection_name}' ready.")

        sample_id = str(uuid.uuid4())
        sample_vec = [0.01] * settings.EMBEDDING_DIM
        await store.upsert_chunks(
            ids=[sample_id],
            vectors=[sample_vec],
            payloads=[{"doc_id": "test-doc", "title": "Test Policy", "text": "14-day return policy."}],
        )
        hits = await store.search(sample_vec, top_k=1)
        print("Search hits:", hits)
        await store.disconnect()

    asyncio.run(_test())
