from __future__ import annotations

import math
from typing import Sequence


def l2_normalize(vec: Sequence[float]) -> list[float]:
    n = math.sqrt(sum(x * x for x in vec))
    if n == 0.0:
        return [0.0 for _ in vec]
    return [x / n for x in vec]


def cosine_similarity(a: Sequence[float], b: Sequence[float]) -> float:
    if len(a) != len(b):
        raise ValueError("embedding dimensions must match")
    return sum(x * y for x, y in zip(a, b))


def rank_indices(query: Sequence[float], docs: list[Sequence[float]]) -> list[int]:
    """Descending cosine similarity; ties broken by original index."""
    scored = [(cosine_similarity(query, d), i) for i, d in enumerate(docs)]
    scored.sort(key=lambda t: (-t[0], t[1]))
    return [i for _, i in scored]
