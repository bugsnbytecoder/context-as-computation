from __future__ import annotations

from typing import Any


SPAN_CATEGORIES = (
    "exact_evidence_present_and_correct",
    "exact_evidence_present_and_incorrect",
    "partial_evidence_present_and_correct",
    "partial_evidence_present_and_incorrect",
    "document_only_present_and_correct",
    "document_only_present_and_incorrect",
    "no_supporting_evidence_and_correct",
    "no_supporting_evidence_and_incorrect",
    "annotation_unavailable_or_unreliable",
    "technical_or_parsing_failure",
)


def assign_span_category(
    *,
    correct: bool,
    validity: str,
    technical_error: str | None,
    gold_document_included: bool,
    any_interval_overlap: bool,
    full_intervals_covered: bool,
    annotation_ok: bool,
) -> str:
    if technical_error or validity != "valid":
        return "technical_or_parsing_failure"
    if not annotation_ok:
        return "annotation_unavailable_or_unreliable"
    if full_intervals_covered:
        return "exact_evidence_present_and_correct" if correct else "exact_evidence_present_and_incorrect"
    if any_interval_overlap:
        return "partial_evidence_present_and_correct" if correct else "partial_evidence_present_and_incorrect"
    if gold_document_included:
        return "document_only_present_and_correct" if correct else "document_only_present_and_incorrect"
    return "no_supporting_evidence_and_correct" if correct else "no_supporting_evidence_and_incorrect"


def count_categories(rows: list[dict[str, Any]]) -> dict[str, int]:
    counts = {k: 0 for k in SPAN_CATEGORIES}
    for r in rows:
        cat = r.get("span_category") or assign_span_category(
            correct=bool(r.get("correct")),
            validity=str(r.get("validity") or r.get("output_validity") or "invalid"),
            technical_error=r.get("technical_error"),
            gold_document_included=bool(r.get("gold_document_included")),
            any_interval_overlap=bool(r.get("any_interval_overlap")),
            full_intervals_covered=bool(r.get("full_intervals_covered")),
            annotation_ok=bool(r.get("annotation_ok", True)),
        )
        counts[cat] = counts.get(cat, 0) + 1
    return counts


def paired_outcomes(a: dict[str, bool], b: dict[str, bool]) -> dict[str, Any]:
    ids = sorted(set(a) & set(b))
    return {
        "n": len(ids),
        "both_correct": sum(1 for i in ids if a[i] and b[i]),
        "a_correct_b_incorrect": sum(1 for i in ids if a[i] and not b[i]),
        "a_incorrect_b_correct": sum(1 for i in ids if (not a[i]) and b[i]),
        "both_incorrect": sum(1 for i in ids if (not a[i]) and (not b[i])),
        "acc_a": (sum(a[i] for i in ids) / len(ids)) if ids else None,
        "acc_b": (sum(b[i] for i in ids) / len(ids)) if ids else None,
    }


def apply_decision_rule(
    *,
    bm25_exact_coverage: float | None,
    bm25_accuracy: float | None,
    span_oracle_accuracy: float | None,
    n_exact_and_incorrect: int,
    annotations_reliable: str,
    span_oracle_run: bool,
) -> dict[str, Any]:
    if annotations_reliable == "Unreliable":
        return {
            "primary_bottleneck": "annotation_quality",
            "recommendation": "Do not make span-level claims. Use document-level evidence only, or annotate a development subset, or run the 3B model gate after approval.",
            "rule": "annotation_unreliable",
            "bm25_exact_evidence_coverage": bm25_exact_coverage,
            "span_oracle_minus_bm25_pp": None,
            "n_exact_evidence_and_incorrect": n_exact_and_incorrect,
        }
    exact = float(bm25_exact_coverage or 0.0)
    delta = None
    if span_oracle_run and span_oracle_accuracy is not None and bm25_accuracy is not None:
        delta = (span_oracle_accuracy - bm25_accuracy) * 100.0
    retrieval_trigger = exact < 0.80 or (delta is not None and delta >= 10.0)
    model_trigger = exact >= 0.80 and n_exact_and_incorrect > 0 and (delta is None or delta < 10.0)
    if retrieval_trigger:
        bottleneck, rec, rule = (
            "retrieval",
            "Improve the context-selection method before escalating model size.",
            "retrieval",
        )
    elif model_trigger:
        bottleneck, rec, rule = (
            "model_capability",
            "Run a separately approved Qwen2.5-3B oracle/BM25 comparison next.",
            "model_capability",
        )
    else:
        bottleneck, rec, rule = (
            "mixed_or_inconclusive",
            "Improve context selection if exact-evidence coverage is low; otherwise consider a 3B comparison after approval.",
            "fallback",
        )
    return {
        "primary_bottleneck": bottleneck,
        "recommendation": rec,
        "rule": rule,
        "bm25_exact_evidence_coverage": exact,
        "span_oracle_minus_bm25_pp": delta,
        "n_exact_evidence_and_incorrect": n_exact_and_incorrect,
    }
