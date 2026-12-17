"""Local multilingual-e5-small embedding model using ONNX Runtime CPU (INT8)."""

from pathlib import Path
import numpy as np
import onnxruntime as ort
from transformers import AutoTokenizer

from src.core.config import Settings

print("start the script...")

class MultilingualE5OnnxEmbedder:
    """Generates 384-dim dense embeddings locally using multilingual-e5-small ONNX (INT8, CPU)."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.model_id = settings.EMBEDDING_MODEL_ID
        self.onnx_path = Path(settings.EMBEDDING_ONNX_PATH)
        self.onnx_file = settings.EMBEDDING_ONNX_FILE
        self.embedding_dim = settings.EMBEDDING_DIM
        self._tokenizer = None
        self._session: ort.InferenceSession | None = None
        self._input_names: set[str] = set()

    def load(self) -> None:
        """Load tokenizer and ONNX Runtime InferenceSession (CPUExecutionProvider)."""
        model_file = self.onnx_path / self.onnx_file
        if not model_file.exists():
            raise FileNotFoundError(f"ONNX embedding model not found at: {model_file}")

        self._tokenizer = AutoTokenizer.from_pretrained(str(self.onnx_path))
        self._session = ort.InferenceSession(
            str(model_file),
            providers=["CPUExecutionProvider"],
        )
        self._input_names = {inp.name for inp in self._session.get_inputs()}

    def _encode(self, texts: list[str]) -> list[list[float]]:
        """Tokenize, run ONNX inference, mean-pool with attention mask, and L2-normalize."""
        if self._session is None or self._tokenizer is None:
            raise RuntimeError("Embedder is not loaded. Call load() first.")

        encoded = self._tokenizer(
            texts,
            padding=True,
            truncation=True,
            max_length=512,
            return_tensors="np",
        )
        ort_inputs = {
            name: encoded[name].astype(np.int64)
            for name in self._input_names
            if name in encoded
        }
        if "token_type_ids" in self._input_names and "token_type_ids" not in ort_inputs:
            ort_inputs["token_type_ids"] = np.zeros_like(ort_inputs["input_ids"], dtype=np.int64)

        last_hidden_state = self._session.run(None, ort_inputs)[0]
        attention_mask = encoded["attention_mask"].astype(np.float32)
        mask_expanded = np.expand_dims(attention_mask, axis=-1)

        sum_embeddings = np.sum(last_hidden_state * mask_expanded, axis=1)
        sum_mask = np.clip(np.sum(mask_expanded, axis=1), a_min=1e-9, a_max=None)
        pooled = sum_embeddings / sum_mask

        norms = np.clip(np.linalg.norm(pooled, axis=1, keepdims=True), a_min=1e-9, a_max=None)
        normalized = pooled / norms
        return normalized.tolist()

    def embed_query(self, text: str) -> list[float]:
        """Encode a single query (prefixed with 'query: ') into a 384-dim normalized vector."""
        return self._encode([f"query: {text}"])[0]

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        """Encode document chunks (prefixed with 'passage: ') into 384-dim normalized vectors."""
        if not texts:
            return []
        prefixed = [f"passage: {t}" for t in texts]
        return self._encode(prefixed)


if __name__ == "__main__":
    import time
    from src.core.config import get_settings

    settings = get_settings()
    embedder = MultilingualE5OnnxEmbedder(settings)

    t0 = time.perf_counter()
    embedder.load()
    print(f"Loaded embedder in {(time.perf_counter() - t0) * 1000:.1f} ms")

    t1 = time.perf_counter()
    q_vec = embedder.embed_query("ما هي سياسة الاسترجاع؟ / What is the refund policy?")
    print(f"Query embedded in {(time.perf_counter() - t1) * 1000:.1f} ms | dim={len(q_vec)}")

    t2 = time.perf_counter()
    doc_vecs = embedder.embed_documents([
        "يمكنك استرجاع المنتج خلال 14 يوماً من تاريخ الاستلام.",
        "Items can be returned within 14 days of delivery.",
    ])
    print(f"Embedded {len(doc_vecs)} docs in {(time.perf_counter() - t2) * 1000:.1f} ms")
    sims = [float(np.dot(q_vec, d)) for d in doc_vecs]
    print(f"Cosine similarities: {sims}")
