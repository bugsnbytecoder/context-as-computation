from __future__ import annotations

import random
from typing import Any

from cac.paired import BOOTSTRAP_REPLICATES, BOOTSTRAP_SEED


def conservative_item_success(row: dict[str, Any]) -> bool | None:
    """Primary success. OOM/technical failure is unsuccessful. Condition load failure yields no estimate."""
    if row.get("condition_load_failed"):
        return None
    if row.get("oom") or row.get("technical_error"):
        return False
    return bool(row.get("correct"))


def conservative_accuracy(rows: list[dict[str, Any]]) -> dict[str, Any]:
    if any(r.get("condition_load_failed") for r in rows) and all(r.get("condition_load_failed") for r in rows):
        return {
            "accuracy": None,
            "n": len(rows),
            "n_success": 0,
            "n_oom": sum(1 for r in rows if r.get("oom")),
            "n_technical": sum(1 for r in rows if r.get("technical_error")),
            "hardware_feasibility_failure": True,
        }
    successes = []
    for r in rows:
        s = conservative_item_success(r)
        if s is None:
            continue
        successes.append(s)
    n = len(rows)
    n_success = sum(1 for s in successes if s)
    return {
        "accuracy": (n_success / n) if n else None,
        "n": n,
        "n_success": n_success,
        "n_oom": sum(1 for r in rows if r.get("oom")),
        "n_technical": sum(1 for r in rows if r.get("technical_error")),
        "hardware_feasibility_failure": False,
        "denominator": "all_eligible_items",
    }


def complete_case_accuracy(rows: list[dict[str, Any]]) -> dict[str, Any]:
    kept = [r for r in rows if not r.get("oom") and not r.get("technical_error") and not r.get("condition_load_failed")]
    n = len(kept)
    n_success = sum(1 for r in kept if r.get("correct"))
    return {
        "accuracy": (n_success / n) if n else None,
        "n": n,
        "secondary_sensitivity_only": True,
    }


def answer_without_gold_document_rate(rows: list[dict[str, Any]]) -> dict[str, Any]:
    n = len(rows)
    without = [r for r in rows if not r.get("gold_document_included")]
    n_correct = sum(1 for r in without if r.get("correct"))
    n_incorrect = len(without) - n_correct
    return {
        "name": "answer_without_gold_document_rate",
        "rate": (len(without) / n) if n else None,
        "n_without_gold_document": len(without),
        "n_correct_without_gold_document": n_correct,
        "n_incorrect_without_gold_document": n_incorrect,
        "n_eligible": n,
        "document_coverage_proxy": True,
        "not_hallucination_metric": True,
    }


def compression_metrics(*, selected_document_tokens: float, actual_long_document_tokens: float) -> dict[str, Any]:
    ratio = None
    if actual_long_document_tokens:
        ratio = selected_document_tokens / actual_long_document_tokens
    return {
        "budget_utilization_2048": selected_document_tokens / 2048.0,
        "budget_utilization_16384": actual_long_document_tokens / 16384.0,
        "compression_ratio_vs_actual_long": ratio,
        "token_reduction_vs_actual_long": None if ratio is None else (1.0 - ratio),
    }


def holm_adjust(named_pvalues: list[tuple[str, float]]) -> list[dict[str, Any]]:
    m = len(named_pvalues)
    ordered = sorted(named_pvalues, key=lambda x: x[1])
    adjusted: list[dict[str, Any]] = []
    running = 0.0
    for i, (name, p) in enumerate(ordered, start=1):
        adj = min(1.0, (m - i + 1) * p)
        running = max(running, adj)
        adjusted.append({"id": name, "p_raw": p, "p_holm": running, "rank": i})
    by_id = {row["id"]: row for row in adjusted}
    return [by_id[name] for name, _ in named_pvalues]


def patient_clustered_bootstrap_accuracy(
    rows: list[dict[str, Any]],
    *,
    seed: int = BOOTSTRAP_SEED,
    replicates: int = BOOTSTRAP_REPLICATES,
) -> dict[str, Any]:
    by_patient: dict[str, list[bool]] = {}
    for r in rows:
        s = conservative_item_success(r)
        if s is None:
            continue
        by_patient.setdefault(str(r["patient_id"]), []).append(bool(s))
    patients = sorted(by_patient)
    if not patients:
        return {"n_clusters": 0, "observed": None, "ci95": None, "seed": seed, "replicates": replicates}

    def acc(keys: list[str]) -> float:
        vals = [v for k in keys for v in by_patient[k]]
        return sum(vals) / len(vals)

    observed = acc(patients)
    rng = random.Random(seed)
    n = len(patients)
    diffs = []
    for _ in range(replicates):
        draw = [patients[rng.randrange(n)] for _ in range(n)]
        diffs.append(acc(draw))
    diffs.sort()
    lo = diffs[int(0.025 * replicates)]
    hi = diffs[min(len(diffs) - 1, int(0.975 * replicates))]
    return {
        "n_clusters": n,
        "observed": observed,
        "ci95": {"low": lo, "high": hi, "low_pp": lo * 100.0, "high_pp": hi * 100.0},
        "seed": seed,
        "replicates": replicates,
        "method": "patient_clustered_percentile_bootstrap",
    }


def patient_clustered_bootstrap_diff(
    rows_a: list[dict[str, Any]],
    rows_b: list[dict[str, Any]],
    *,
    seed: int = BOOTSTRAP_SEED,
    replicates: int = BOOTSTRAP_REPLICATES,
) -> dict[str, Any]:
    def by_patient(rows: list[dict[str, Any]]) -> dict[str, list[bool]]:
        out: dict[str, list[bool]] = {}
        for r in rows:
            s = conservative_item_success(r)
            if s is None:
                continue
            out.setdefault(str(r["patient_id"]), []).append(bool(s))
        return out

    a = by_patient(rows_a)
    b = by_patient(rows_b)
    patients = sorted(set(a) & set(b))
    if not patients:
        return {"n_clusters": 0, "observed": None, "ci95": None, "seed": seed, "replicates": replicates}

    def acc(mapping: dict[str, list[bool]], keys: list[str]) -> float:
        vals = [v for k in keys for v in mapping[k]]
        return sum(vals) / len(vals)

    observed = acc(a, patients) - acc(b, patients)
    rng = random.Random(seed)
    n = len(patients)
    diffs = []
    for _ in range(replicates):
        draw = [patients[rng.randrange(n)] for _ in range(n)]
        diffs.append(acc(a, draw) - acc(b, draw))
    diffs.sort()
    lo = diffs[int(0.025 * replicates)]
    hi = diffs[min(len(diffs) - 1, int(0.975 * replicates))]
    return {
        "n_clusters": n,
        "observed": observed,
        "observed_pp": observed * 100.0,
        "ci95": {"low": lo, "high": hi, "low_pp": lo * 100.0, "high_pp": hi * 100.0},
        "seed": seed,
        "replicates": replicates,
        "method": "patient_clustered_percentile_bootstrap_difference",
    }
