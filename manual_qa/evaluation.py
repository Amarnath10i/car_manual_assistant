"""Page-level retrieval metrics, bootstrap intervals and abstention scoring."""
from __future__ import annotations

import json

import numpy as np


def load_questions(path: str) -> list[dict]:
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def first_hit_rank(ranked_pages: list[int], gold: list[int]) -> int | None:
    """1-based rank of the first gold page, or None if absent."""
    for r, p in enumerate(ranked_pages, 1):
        if p in gold:
            return r
    return None


def retrieval_metrics(ranks: list[int | None], ks=(1, 5)) -> dict[str, float]:
    r = np.array([np.inf if x is None else x for x in ranks], dtype=float)
    out = {f"hit@{k}": float(np.mean(r <= k)) for k in ks}
    out["mrr@10"] = float(np.mean(np.where(r <= 10, 1.0 / r, 0.0)))
    return out


def bootstrap_ci(values: np.ndarray, n_boot: int = 2000, seed: int = 0, level: float = 0.95) -> tuple[float, float]:
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(values), (n_boot, len(values)))
    means = values[idx].mean(axis=1)
    a = (1 - level) / 2
    return float(np.quantile(means, a)), float(np.quantile(means, 1 - a))


def auroc(pos: np.ndarray, neg: np.ndarray) -> float:
    """P(score of a random answerable question > score of a random unanswerable one), ties count half."""
    pos, neg = np.asarray(pos, float), np.asarray(neg, float)
    gt = (pos[:, None] > neg[None, :]).mean()
    eq = (pos[:, None] == neg[None, :]).mean()
    return float(gt + 0.5 * eq)


def best_threshold(pos: np.ndarray, neg: np.ndarray) -> float:
    """Threshold maximising balanced accuracy (answer if confidence >= t)."""
    cands = np.unique(np.concatenate([pos, neg]))
    best_t, best = float(cands[0]), -1.0
    for t in cands:
        bal = 0.5 * (np.mean(pos >= t) + np.mean(neg < t))
        if bal > best:
            best_t, best = float(t), bal
    return best_t
