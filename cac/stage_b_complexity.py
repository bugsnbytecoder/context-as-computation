from __future__ import annotations

from statistics import quantiles
from typing import Any, Sequence

from cac.csv_span_oracle import _csv_intervals_from_rows, csv_rows_for_item
from cac.intervals import merge_intervals


def _tertile_cuts(values: list[float]) -> tuple[float, float]:
    if len(values) < 3:
        x = values[0] if values else 0.0
        return x, x
    q = quantiles(values, n=3, method="inclusive")
    return float(q[0]), float(q[1])


def _assign_tertile(value: float, cuts: tuple[float, float]) -> str:
    if value <= cuts[0]:
        return "T1"
    if value <= cuts[1]:
        return "T2"
    return "T3"


def annotate_item_structure(
    item: dict[str, Any],
    texts: dict[str, str],
    csv_rows: list[dict[str, str]],
) -> dict[str, Any]:
    rows = csv_rows_for_item(csv_rows, item["patient_id"], int(item["question_no"]))
    intervals, issues = _csv_intervals_from_rows(rows, texts)
    merged = merge_intervals(intervals)
    mass = int(sum(iv.length() for iv in merged))
    n_interval_docs = len({iv.text_id for iv in merged})
    n_supporting_docs = n_interval_docs or len(item.get("evidence_text_ids") or [])
    concentrated = n_supporting_docs == 1 and len(merged) == 1
    rel = None
    if rows:
        rec = rows[0]
        ts, te = int(rec["text_start"]), int(rec["text_end"])
        start = int(rec["answer_start"])
        if te > ts:
            rel = (start - ts) / (te - ts)
    record_length = int(sum(len(t) for t in texts.values()))
    return {
        "item_id": item["item_id"],
        "patient_id": item["patient_id"],
        "question_no": int(item["question_no"]),
        "n_supporting_documents": int(n_supporting_docs),
        "supporting_document_bin": "one" if n_supporting_docs == 1 else "two_or_more",
        "n_supporting_source_intervals": len(merged),
        "supporting_interval_bin": "one" if len(merged) == 1 else "two_or_more",
        "evidence_mass_chars": mass,
        "concentrated_vs_distributed": "concentrated" if concentrated else "distributed",
        "relative_evidence_position": rel,
        "record_length_chars": record_length,
        "annotation_issues": list(issues),
        "source": "csv_intervals_model_independent",
    }


def freeze_complexity_labels(
    items: Sequence[dict[str, Any]],
    patients: dict[str, Any],
    csv_rows: list[dict[str, str]],
) -> dict[str, Any]:
    rows = [
        annotate_item_structure(item, patients[item["patient_id"]]["texts"], csv_rows) for item in items
    ]
    mass_cuts = _tertile_cuts([float(r["evidence_mass_chars"]) for r in rows])
    rec_cuts = _tertile_cuts([float(r["record_length_chars"]) for r in rows])
    rel_vals = [float(r["relative_evidence_position"]) for r in rows if r["relative_evidence_position"] is not None]
    rel_cuts = _tertile_cuts(rel_vals) if rel_vals else (0.0, 0.0)
    for r in rows:
        r["evidence_mass_tertile"] = _assign_tertile(float(r["evidence_mass_chars"]), mass_cuts)
        r["record_length_tertile"] = _assign_tertile(float(r["record_length_chars"]), rec_cuts)
        if r["relative_evidence_position"] is None:
            r["relative_evidence_position_tertile"] = None
        else:
            r["relative_evidence_position_tertile"] = _assign_tertile(float(r["relative_evidence_position"]), rel_cuts)
    return {
        "n_items": len(rows),
        "frozen_on": "stage_b_task1_development_items",
        "blind_to_model_outputs": True,
        "cuts": {
            "evidence_mass_chars": {"p33": mass_cuts[0], "p66": mass_cuts[1]},
            "record_length_chars": {"p33": rec_cuts[0], "p66": rec_cuts[1]},
            "relative_evidence_position": {"p33": rel_cuts[0], "p66": rel_cuts[1]},
        },
        "items": rows,
    }
