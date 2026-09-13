from __future__ import annotations

from typing import Any

from cac.intervals import CharInterval, merge_intervals, overlap_length


COVERAGE_KEYS = (
    "gold_document_included",
    "any_interval_overlap",
    "full_intervals_covered",
    "character_coverage",
    "evidence_truncated_by_budget",
    "evidence_absent",
)


def selected_covers_interval(selected: list[CharInterval], gold: CharInterval) -> tuple[int, int]:
    covered = 0
    for s in selected:
        covered += overlap_length(s, gold)
    return covered, gold.length()


def item_coverage(
    merged_evidence: list[CharInterval],
    selected: list[CharInterval],
    gold_doc_ids: list[str],
    selected_doc_ids: list[str],
) -> dict[str, Any]:
    gold_docs = set(gold_doc_ids)
    sel_docs = set(selected_doc_ids)
    gold_document_included = bool(gold_docs & sel_docs)
    total = 0
    covered = 0
    any_overlap = False
    all_full = True if merged_evidence else False
    n_full = 0
    n_partial = 0
    n_miss = 0
    per = []
    for g in merged_evidence:
        c, L = selected_covers_interval(selected, g)
        total += L
        covered += min(c, L)
        frac = (c / L) if L else 1.0
        hit = c > 0
        full = L > 0 and c >= L
        any_overlap = any_overlap or hit
        if full:
            n_full += 1
        elif hit:
            n_partial += 1
            all_full = False
        else:
            n_miss += 1
            all_full = False
        per.append(
            {
                "text_id": g.text_id,
                "start": g.start,
                "end": g.end,
                "length": L,
                "covered": min(c, L),
                "fraction": frac,
                "full": full,
                "overlap": hit,
            }
        )
    if not merged_evidence:
        all_full = False
        char_cov = None
    else:
        char_cov = (covered / total) if total else 1.0
    truncated = bool(gold_document_included and merged_evidence and not all_full)
    absent = (not any_overlap) and (not gold_document_included)
    return {
        "gold_document_included": gold_document_included,
        "any_interval_overlap": any_overlap,
        "full_intervals_covered": bool(merged_evidence) and all_full,
        "character_coverage": char_cov,
        "n_merged_intervals": len(merged_evidence),
        "n_intervals_full": n_full,
        "n_intervals_partial": n_partial,
        "n_intervals_miss": n_miss,
        "evidence_truncated_by_budget": truncated,
        "evidence_absent": absent,
        "n_gold_docs": len(gold_docs),
        "n_gold_docs_included": len(gold_docs & sel_docs),
        "intervals": per,
    }


def aggregate_coverage(rows: list[dict[str, Any]]) -> dict[str, Any]:
    n = len(rows)
    def rate(key: str) -> float | None:
        return (sum(1 for r in rows if r.get(key)) / n) if n else None

    chars = [r["character_coverage"] for r in rows if r.get("character_coverage") is not None]
    return {
        "n": n,
        "gold_document_included_rate": rate("gold_document_included"),
        "any_interval_overlap_rate": rate("any_interval_overlap"),
        "full_intervals_covered_rate": rate("full_intervals_covered"),
        "mean_character_coverage": (sum(chars) / len(chars)) if chars else None,
        "evidence_truncated_rate": rate("evidence_truncated_by_budget"),
        "evidence_absent_rate": rate("evidence_absent"),
        "exact_evidence_coverage": rate("full_intervals_covered"),
    }


def gold_document_char_selection(gold_ids: list[str], texts: dict[str, str]) -> list[CharInterval]:
    return [CharInterval(tid, 0, len(texts[tid]), source="gold_document") for tid in gold_ids]


def merge_selected(intervals: list[CharInterval]) -> list[CharInterval]:
    return merge_intervals(intervals)
