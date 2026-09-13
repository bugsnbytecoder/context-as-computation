from __future__ import annotations

import math
import re
from typing import Iterable

from cac.parse import gold_letter, parse_letter

ABSTAIN_RE = re.compile(r"\b(cannot answer|not enough information|abstain|unable to determine)\b", re.I)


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
    return {"n": len(vals), "min": min(vals) if vals else None, "median": median(vals), "mean": mean(vals), "max": max(vals) if vals else None}


def score_prediction(item: dict, raw_text: str | None, technical_error: str | None = None) -> dict:
    gold = gold_letter(item)
    if technical_error:
        return {
            "item_id": item["item_id"],
            "patient_id": item["patient_id"],
            "gold": gold,
            "pred": None,
            "validity": "invalid",
            "correct": False,
            "technical_error": technical_error,
        }
    pred, validity = parse_letter(raw_text)
    return {
        "item_id": item["item_id"],
        "patient_id": item["patient_id"],
        "gold": gold,
        "pred": pred,
        "validity": validity,
        "correct": bool(pred and validity == "valid" and pred == gold),
        "technical_error": None,
    }


def aggregate_accuracy(rows: list[dict]) -> dict:
    n = len(rows)
    n_correct = sum(1 for r in rows if r.get("correct"))
    n_valid = sum(1 for r in rows if r.get("validity") == "valid")
    n_tech = sum(1 for r in rows if r.get("technical_error"))
    lo, hi = wilson_interval(n_correct, n) if n else (None, None)
    per_patient: dict[str, dict] = {}
    for r in rows:
        bucket = per_patient.setdefault(r["patient_id"], {"correct": 0, "n": 0})
        bucket["n"] += 1
        if r.get("correct"):
            bucket["correct"] += 1
    for b in per_patient.values():
        b["accuracy"] = b["correct"] / b["n"] if b["n"] else None
    return {
        "n": n,
        "n_correct": n_correct,
        "accuracy": (n_correct / n) if n else None,
        "n_valid": n_valid,
        "n_invalid": n - n_valid,
        "valid_output_rate": (n_valid / n) if n else None,
        "n_technical_errors": n_tech,
        "wilson_95_ci": {"low": lo, "high": hi},
        "per_patient": per_patient,
    }


def document_inclusion(selected_ids: list[str], gold_ids: list[str]) -> dict:
    gold = set(gold_ids)
    got = set(selected_ids)
    inter = gold & got
    return {
        "any_gold": bool(inter),
        "all_gold": bool(gold) and gold.issubset(got),
        "document_recall": (len(inter) / len(gold)) if gold else None,
        "n_gold": len(gold),
        "n_gold_included": len(inter),
    }


def is_abstention(text: str | None) -> bool:
    return bool(text and ABSTAIN_RE.search(text))


def categorize(row: dict) -> str:
    if row.get("technical_error"):
        return "technical_error"
    if row.get("validity") != "valid":
        return "invalid_model_output"
    present = bool(row.get("any_gold"))
    correct = bool(row.get("correct"))
    if present and correct:
        return "gold_evidence_present_and_correct"
    if present and not correct:
        return "gold_evidence_present_and_incorrect"
    if (not present) and correct:
        return "gold_evidence_absent_and_correct"
    return "gold_evidence_absent_and_incorrect"


def failure_table(rows: list[dict]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for r in rows:
        cat = categorize(r)
        counts[cat] = counts.get(cat, 0) + 1
    return counts
