from __future__ import annotations

import math
from typing import Iterable


def mean(xs: list[float]) -> float | None:
    return sum(xs) / len(xs) if xs else None


def median(xs: list[float]) -> float | None:
    if not xs:
        return None
    s = sorted(xs)
    n = len(s)
    mid = n // 2
    if n % 2:
        return float(s[mid])
    return (s[mid - 1] + s[mid]) / 2


def wilson_interval(successes: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n <= 0:
        raise ValueError("n must be positive")
    p = successes / n
    z2 = z * z
    denom = 1 + z2 / n
    center = p + z2 / (2 * n)
    adj = z * math.sqrt((p * (1 - p) + z2 / (4 * n)) / n)
    lo = (center - adj) / denom
    hi = (center + adj) / denom
    return max(0.0, lo), min(1.0, hi)


def summarize_numeric(xs: Iterable[float]) -> dict:
    vals = [float(x) for x in xs]
    return {
        "n": len(vals),
        "min": min(vals) if vals else None,
        "median": median(vals),
        "mean": mean(vals),
        "max": max(vals) if vals else None,
    }
