"""Local Horizon-Labs/multilingual-reranker-small using ONNX Runtime CPU (INT8, supports Arabic)."""

from pathlib import Path
from typing import Any
import numpy as np
import onnxruntime as ort
from transformers import AutoTokenizer

from src.core.config import Settings


class MultilingualRerankerOnnx:
    """Cross-encoder reranker using Horizon-Labs/multilingual-reranker-small ONNX (INT8, CPU)."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.model_id = settings.RERANKER_MODEL_ID
        self.onnx_path = Path(settings.RERANKER_ONNX_PATH)
        self.onnx_file = settings.RERANKER_ONNX_FILE
        self._tokenizer = None
        self._session: ort.InferenceSession | None = None
        self._input_names: set[str] = set()

    def load(self) -> None:
        """Load multilingual-reranker-small ONNX InferenceSession (CPUExecutionProvider) and tokenizer."""
        model_file = self.onnx_path / self.onnx_file
        if not model_file.exists():
            raise FileNotFoundError(f"ONNX reranker model not found at: {model_file}")

        self._tokenizer = AutoTokenizer.from_pretrained(str(self.onnx_path))
        self._session = ort.InferenceSession(
            str(model_file),
            providers=["CPUExecutionProvider"],
        )
        self._input_names = {inp.name for inp in self._session.get_inputs()}

    def rerank(
        self,
        query: str,
        documents: list[dict[str, Any]],
        top_n: int = 5,
    ) -> list[dict[str, Any]]:
        """Score (query, passage) pairs, apply sigmoid, and return top_n sorted documents."""
        if not documents:
            return []
        if self._session is None or self._tokenizer is None:
            raise RuntimeError("Reranker is not loaded. Call load() first.")

        passages = [
            str(doc.get("text") or doc.get("content") or doc.get("snippet") or "")
            for doc in documents
        ]
        encoded = self._tokenizer(
            [query] * len(passages),
            passages,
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

        logits = np.asarray(self._session.run(None, ort_inputs)[0]).reshape(-1)
        scores = 1.0 / (1.0 + np.exp(-logits))

        scored_docs = []
        for doc, score in zip(documents, scores):
            item = dict(doc)
            item["rerank_score"] = float(score)
            scored_docs.append(item)

        scored_docs.sort(key=lambda d: d["rerank_score"], reverse=True)
        return scored_docs[:top_n]


if __name__ == "__main__":
    import time
    from src.core.config import get_settings

    settings = get_settings()
    reranker = MultilingualRerankerOnnx(settings)

    t0 = time.perf_counter()
    reranker.load()
    print(f"Loaded reranker in {(time.perf_counter() - t0) * 1000:.1f} ms")

    test_query = "كم مدة استرجاع المنتجات؟"
    test_docs = [
        {"doc_id": "1", "text": "توصيل الطلبات يستغرق من 3 إلى 5 أيام عمل."},
        {"doc_id": "2", "text": "يمكنك إرجاع المنتج واسترداد المبلغ خلال 14 يوماً من الاستلام."},
        {"doc_id": "3", "text": "نحن نقدم خدمة العملاء على مدار 24 ساعة."},
    ]

    t1 = time.perf_counter()
    ranked = reranker.rerank(test_query, test_docs, top_n=3)
    print(f"Reranked {len(test_docs)} docs in {(time.perf_counter() - t1) * 1000:.1f} ms")
    for item in ranked:
        print(f"  doc_id={item['doc_id']} score={item['rerank_score']:.4f} | {item['text']}")
