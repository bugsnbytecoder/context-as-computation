from __future__ import annotations

from typing import Any

from cac.analysis import (
    answer_without_gold_document_rate,
    complete_case_accuracy,
    compression_metrics,
    conservative_accuracy,
    holm_adjust,
    patient_clustered_bootstrap_accuracy,
    patient_clustered_bootstrap_diff,
)
from cac.evaluate import wilson_interval
from cac.paired import BOOTSTRAP_REPLICATES, BOOTSTRAP_SEED, compare_binary
from cac.protocol import ALLOWED_CONDITION_IDS

PRIMARY_A = "qwen25_3b_bm25_neighbor_1_2048"
PRIMARY_B = "qwen25_3b_long_same_patient_16k"
SECONDARY = [
    ("3b_neighbor_vs_3b_bm25", "qwen25_3b_bm25_neighbor_1_2048", "qwen25_3b_bm25_2048"),
    ("1p5b_neighbor_vs_1p5b_bm25", "qwen25_1p5b_bm25_neighbor_1_2048", "qwen25_1p5b_bm25_2048"),
    ("1p5b_neighbor_vs_3b_long", "qwen25_1p5b_bm25_neighbor_1_2048", "qwen25_3b_long_same_patient_16k"),
    ("1p5b_vs_3b_bm25", "qwen25_1p5b_bm25_2048", "qwen25_3b_bm25_2048"),
    ("1p5b_vs_3b_neighbor", "qwen25_1p5b_bm25_neighbor_1_2048", "qwen25_3b_bm25_neighbor_1_2048"),
    ("3b_neighbor_vs_3b_span_oracle_diagnostic", "qwen25_3b_bm25_neighbor_1_2048", "qwen25_3b_span_oracle_padded"),
    ("1p5b_neighbor_vs_1p5b_span_oracle_diagnostic", "qwen25_1p5b_bm25_neighbor_1_2048", "qwen25_1p5b_span_oracle_padded"),
]


def progress_event(*, condition: str, completed: int, total: int, technical_errors: int, elapsed_s: float, remaining_s: float | None) -> dict[str, Any]:
    return {
        "condition": condition,
        "completed": completed,
        "total": total,
        "technical_error_count": technical_errors,
        "elapsed_s": elapsed_s,
        "estimated_remaining_s": remaining_s,
    }


def _rows_complete_or_hardware(rows: list[dict[str, Any]] | None) -> bool:
    if not rows:
        return False
    return True


def conditions_ready_for_analysis(by_condition: dict[str, list[dict[str, Any]]]) -> bool:
    if set(by_condition) != ALLOWED_CONDITION_IDS:
        return False
    for cid, rows in by_condition.items():
        if not rows:
            return False
        acc = conservative_accuracy(rows)
        if acc["accuracy"] is None and not acc.get("hardware_feasibility_failure"):
            return False
    return True


def _correct_map(rows: list[dict[str, Any]]) -> dict[str, bool]:
    out = {}
    for r in rows:
        s = r.get("correct")
        if r.get("oom") or r.get("technical_error"):
            s = False
        if r.get("condition_load_failed"):
            continue
        out[r["item_id"]] = bool(s)
    return out


def summarize_condition(rows: list[dict[str, Any]], *, long_tokens_by_item: dict[str, float] | None = None) -> dict[str, Any]:
    primary = conservative_accuracy(rows)
    n_valid = sum(1 for r in rows if r.get("validity") == "valid")
    n_invalid = sum(1 for r in rows if r.get("validity") == "invalid")
    n_ambiguous = sum(1 for r in rows if r.get("validity") == "ambiguous")
    wilson = None
    if primary["n"] and primary["accuracy"] is not None:
        lo, hi = wilson_interval(primary["n_success"], primary["n"])
        wilson = {"low": lo, "high": hi}
    per_patient: dict[str, dict[str, Any]] = {}
    for r in rows:
        b = per_patient.setdefault(r["patient_id"], {"n": 0, "n_success": 0})
        b["n"] += 1
        s = True
        if r.get("oom") or r.get("technical_error") or r.get("condition_load_failed"):
            s = False
        elif not r.get("correct"):
            s = False
        if s:
            b["n_success"] += 1
    for pid, b in per_patient.items():
        b["accuracy"] = b["n_success"] / b["n"] if b["n"] else None
    proxy = answer_without_gold_document_rate(rows)
    comps = []
    if long_tokens_by_item:
        for r in rows:
            sel = float(r.get("document_tokens") or 0)
            actual = float(long_tokens_by_item.get(r["item_id"]) or 0)
            comps.append(compression_metrics(selected_document_tokens=sel, actual_long_document_tokens=actual))
    return {
        "eligible": primary["n"],
        "correct_total": f"{primary['n_success']}/{primary['n']}",
        "conservative_accuracy": primary,
        "wilson_95_descriptive": wilson,
        "per_patient": per_patient,
        "n_valid": n_valid,
        "n_invalid": n_invalid,
        "n_ambiguous": n_ambiguous,
        "complete_case": complete_case_accuracy(rows),
        "coverage_proxy": proxy,
        "supporting_document_inclusion": sum(1 for r in rows if r.get("gold_document_included")) / len(rows) if rows else None,
        "csv_exact_span_coverage": sum(1 for r in rows if r.get("csv_exact")) / len(rows) if rows else None,
        "json_exact_span_coverage": sum(1 for r in rows if r.get("json_exact")) / len(rows) if rows else None,
        "agreement_subset_coverage": (
            sum(1 for r in rows if r.get("csv_json_agree") and r.get("csv_exact"))
            / max(1, sum(1 for r in rows if r.get("csv_json_agree")))
        ),
        "bootstrap": patient_clustered_bootstrap_accuracy(rows, seed=BOOTSTRAP_SEED, replicates=BOOTSTRAP_REPLICATES),
        "compression_examples": comps[:3],
        "span_oracle_diagnostic_only": True,
    }


def analyze_reserved(
    by_condition: dict[str, list[dict[str, Any]]],
    *,
    long_tokens_by_item: dict[str, float] | None = None,
) -> dict[str, Any]:
    if not conditions_ready_for_analysis(by_condition):
        raise RuntimeError("Analysis is blocked until all seven conditions complete or are hardware failures")
    summaries = {cid: summarize_condition(rows, long_tokens_by_item=long_tokens_by_item) for cid, rows in by_condition.items()}
    a = by_condition[PRIMARY_A]
    b = by_condition[PRIMARY_B]
    primary_diff = patient_clustered_bootstrap_diff(a, b, seed=BOOTSTRAP_SEED, replicates=BOOTSTRAP_REPLICATES)
    paired = compare_binary(PRIMARY_A, _correct_map(a), PRIMARY_B, _correct_map(b))
    lo_pp = None if not primary_diff["ci95"] else primary_diff["ci95"]["low_pp"]
    strict = lo_pp is not None and lo_pp > -5.0
    sensitivity = lo_pp is not None and lo_pp > -10.0
    secondary_rows = []
    holm_input = []
    for sid, ca, cb in SECONDARY:
        pa = compare_binary(ca, _correct_map(by_condition[ca]), cb, _correct_map(by_condition[cb]))
        clustered = patient_clustered_bootstrap_diff(by_condition[ca], by_condition[cb])
        p_raw = pa["mcnemar_exact"]["p_two_sided"]
        holm_input.append((sid, p_raw))
        secondary_rows.append(
            {
                "id": sid,
                "raw_pp": pa["accuracy_diff_pp"],
                "clustered_bootstrap": clustered,
                "paired": pa["paired"],
                "mcnemar": pa["mcnemar_exact"],
                "p_raw": p_raw,
                "diagnostic": sid.endswith("diagnostic"),
            }
        )
    holm = holm_adjust(holm_input)
    holm_by = {h["id"]: h["p_holm"] for h in holm}
    for row in secondary_rows:
        row["p_holm"] = holm_by[row["id"]]
    agreement = {}
    for span_cid, other_cid in (
        ("qwen25_3b_span_oracle_padded", "qwen25_3b_bm25_neighbor_1_2048"),
        ("qwen25_1p5b_span_oracle_padded", "qwen25_1p5b_bm25_neighbor_1_2048"),
    ):
        agree_ids = {r["item_id"] for r in by_condition[span_cid] if r.get("csv_json_agree")}
        filtered = [r for r in by_condition[other_cid] if r["item_id"] in agree_ids]
        agreement[f"{other_cid}__csv_json_agree"] = {
            "n": len(filtered),
            "filters_existing_predictions": True,
            "reconstructs_contexts": False,
            "item_ids": sorted(agree_ids),
        }
    return {
        "conditions": summaries,
        "agreement_subset": agreement,
        "primary": {
            "a": PRIMARY_A,
            "b": PRIMARY_B,
            "accuracy_difference": primary_diff["observed"],
            "accuracy_difference_pp": primary_diff.get("observed_pp"),
            "clustered_bootstrap_95": primary_diff["ci95"],
            "paired": paired["paired"],
            "strict_minus_5pp": strict,
            "sensitivity_minus_10pp": sensitivity,
            "engineering_threshold_not_clinical": True,
            "seed": BOOTSTRAP_SEED,
            "replicates": BOOTSTRAP_REPLICATES,
        },
        "secondary": secondary_rows,
        "agreement_subset_filters_predictions_not_contexts": True,
    }
