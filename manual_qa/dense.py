"""Multilingual dense retrieval with sentence-transformers, with an on-disk embedding cache."""
from __future__ import annotations

import hashlib
import os

import numpy as np

MODELS = {
    # name: (Hugging Face id, query prefix, passage prefix)
    "e5-small": ("intfloat/multilingual-e5-small", "query: ", "passage: "),
    "e5-base": ("intfloat/multilingual-e5-base", "query: ", "passage: "),
    "minilm": ("sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2", "", ""),
}
DEFAULT = "e5-small"


class DenseIndex:
    def __init__(self, texts: list[str], model: str = DEFAULT, cache_dir: str = "cache"):
        from sentence_transformers import SentenceTransformer

        self.name = model
        hf_id, self.q_prefix, self.p_prefix = MODELS[model]
        self.model = SentenceTransformer(hf_id, device="cpu")
        key = hashlib.sha256((hf_id + "\x00" + "\x00".join(texts)).encode()).hexdigest()[:16]
        path = os.path.join(cache_dir, f"emb_{model}_{key}.npy")
        if os.path.exists(path):
            self.emb = np.load(path)
        else:
            self.emb = self.encode_passages(texts)
            os.makedirs(cache_dir, exist_ok=True)
            np.save(path, self.emb)

    def encode_queries(self, queries: list[str]) -> np.ndarray:
        return self.model.encode([self.q_prefix + q for q in queries], batch_size=32,
                                 normalize_embeddings=True, show_progress_bar=False).astype(np.float32)

    def encode_passages(self, texts: list[str]) -> np.ndarray:
        return self.model.encode([self.p_prefix + t for t in texts], batch_size=32,
                                 normalize_embeddings=True, show_progress_bar=False).astype(np.float32)

    def scores(self, query: str) -> np.ndarray:
        return self.emb @ self.encode_queries([query])[0]
