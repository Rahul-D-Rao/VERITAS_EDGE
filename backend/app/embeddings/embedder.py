from __future__ import annotations

import threading
from typing import Sequence

import numpy as np
from fastembed import TextEmbedding

from app.core.config import DEFAULT_EMBEDDING_MODEL, EMBEDDING_CACHE_DIR, ensure_dirs
from app.core.database import log_event


class LocalEmbedder:
    """Thread-safe lazy wrapper around local ONNX fastembed model (no network calls at query time)."""

    def __init__(self, model_name: str = DEFAULT_EMBEDDING_MODEL) -> None:
        self.model_name = model_name
        self._model: TextEmbedding | None = None
        self._lock = threading.Lock()
        self.dimensions = 384

    def is_loaded(self) -> bool:
        return self._model is not None

    def load(self) -> TextEmbedding:
        with self._lock:
            if self._model is None:
                ensure_dirs()
                self._model = TextEmbedding(
                    model_name=self.model_name,
                    cache_dir=str(EMBEDDING_CACHE_DIR),
                )
                log_event("INFO", "embeddings", f"Loaded local embedding model {self.model_name}")
            return self._model

    def embed_texts(self, texts: Sequence[str], batch_size: int = 32) -> np.ndarray:
        if not texts:
            return np.zeros((0, self.dimensions), dtype=np.float32)
        model = self.load()
        vecs = list(model.embed(list(texts), batch_size=batch_size))
        arr = np.asarray(vecs, dtype=np.float32)
        # L2-normalize for cosine similarity via inner product
        norms = np.linalg.norm(arr, axis=1, keepdims=True)
        norms = np.where(norms == 0, 1.0, norms)
        return arr / norms

    def embed_query(self, query: str) -> np.ndarray:
        return self.embed_texts([query], batch_size=1)[0]


embedder = LocalEmbedder()
