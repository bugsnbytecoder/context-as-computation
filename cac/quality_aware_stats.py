"""Patient-cluster bootstrap summaries. No item text."""

from __future__ import annotations

from collections import defaultdict
from typing import Sequence

import numpy as np


def _by_patient(rows: Sequence[dict]) -> dict[str, list[dict]]:
    grouped: dict[str, list[dict]] = defaultdict(list)
    for row in rows:
        grouped[str(row["patient_id"])].append(row)
    return dict(grouped)


def accuracy(rows: Sequence[dict]) -> float:
    if not rows:
        return 0.0
    return sum(1 for row in rows if row["correct"]) / len(rows)


def paired_difference(rows_a: Sequence[dict], rows_b: Sequence[dict]) -> list[dict]:
    """Item-aligned rows. ``diff`` is correct_b - correct_a."""
    index_b = {(r["patient_id"], r["question_no"]): r for r in rows_b}
    out = []
    for row in rows_a:
        other = index_b[(row["patient_id"], row["question_no"])]
        out.append(
            {
                "patient_id": row["patient_id"],
                "question_no": row["question_no"],
                "correct_a": bool(row["correct"]),
                "correct_b": bool(other["correct"]),
                "diff": int(bool(other["correct"])) - int(bool(row["correct"])),
            }
        )
    return out


def cluster_bootstrap_mean(
    paired: Sequence[dict],
    *,
    seed: int = 20260922,
    n_boot: int = 10000,
) -> dict[str, float]:
    grouped = _by_patient(paired)
    patients = sorted(grouped)
    if not patients:
        raise ValueError("no patients")
    observed_n = sum(len(v) for v in grouped.values())
    observed = sum(row["diff"] for rows in grouped.values() for row in rows) / observed_n
    rng = np.random.default_rng(seed)
    draws = rng.integers(0, len(patients), size=(n_boot, len(patients)))
    boots = np.empty(n_boot, dtype=float)
    for b in range(n_boot):
        total = 0.0
        count = 0
        for idx in draws[b]:
            rows = grouped[patients[int(idx)]]
            total += sum(row["diff"] for row in rows)
            count += len(rows)
        boots[b] = total / count if count else 0.0
    low, high = np.percentile(boots, [2.5, 97.5])
    left = float(np.mean(boots <= 0.0))
    right = float(np.mean(boots >= 0.0))
    p_value = min(1.0, 2.0 * min(left, right))
    return {
        "estimate": float(observed),
        "ci_low": float(low),
        "ci_high": float(high),
        "p_value": p_value,
        "n_boot": float(n_boot),
        "n_patients": float(len(patients)),
    }


def holm(p_values: Sequence[tuple[str, float]]) -> list[dict[str, float | str]]:
    ordered = sorted(p_values, key=lambda item: item[1])
    m = len(ordered)
    adjusted: list[tuple[str, float, float]] = []
    running = 0.0
    for i, (name, p) in enumerate(ordered):
        raw = min(1.0, (m - i) * float(p))
        running = max(running, raw)
        adjusted.append((name, float(p), running))
    by_name = {name: (p, adj) for name, p, adj in adjusted}
    return [
        {"name": name, "p_value": by_name[name][0], "holm_p_value": by_name[name][1]}
        for name, _p in p_values
    ]
