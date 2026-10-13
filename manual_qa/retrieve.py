"""Retrieval over manual chunks: BM25, dense, and their reciprocal-rank fusion."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .bm25 import BM25
from .chunking import Chunk


def rrf(score_lists: list[np.ndarray], k: int = 60) -> np.ndarray:
    """Reciprocal rank fusion (Cormack et al., 2009): sum over systems of 1 / (k + rank)."""
    fused = np.zeros_like(score_lists[0], dtype=float)
    for s in score_lists:
        ranks = np.empty(len(s), dtype=float)
        ranks[np.argsort(-s, kind="stable")] = np.arange(1, len(s) + 1)
        fused += 1.0 / (k + ranks)
    return fused


def pages_in_order(chunks: list[Chunk], scores: np.ndarray, k: int = 10) -> list[int]:
    """Distinct pages of the highest-scoring chunks, best first."""
    out: list[int] = []
    for i in np.argsort(-scores, kind="stable"):
        p = chunks[i].page
        if p not in out:
            out.append(p)
            if len(out) == k:
                break
    return out


@dataclass
class Hit:
    chunk: Chunk
    score: float


class Retriever:
    """BM25 and (optionally) a dense index over the same chunks."""

    def __init__(self, chunks: list[Chunk], dense=None):
        self.chunks = chunks
        self.bm25 = BM25([c.with_context() for c in chunks])
        self.dense = dense

    def score(self, query: str, method: str = "hybrid") -> tuple[np.ndarray, float]:
        """Chunk scores and a confidence for abstention (top dense cosine, or top BM25 for BM25 alone)."""
        if method == "bm25":
            s = self.bm25.scores(query)
            return s, float(s.max())
        d = self.dense.scores(query)
        if method == "dense":
            return d, float(d.max())
        if method == "hybrid":
            return rrf([self.bm25.scores(query), d]), float(d.max())
        raise ValueError(method)

    def search(self, query: str, method: str = "hybrid", k: int = 5) -> tuple[list[Hit], float]:
        s, conf = self.score(query, method)
        top = np.argsort(-s, kind="stable")[:k]
        return [Hit(self.chunks[i], float(s[i])) for i in top], conf
