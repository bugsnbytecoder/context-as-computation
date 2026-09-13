from __future__ import annotations

from typing import Any

from cac.annotations import ItemAnnotation
from cac.coverage import aggregate_coverage, item_coverage
from cac.intervals import CharInterval, merge_intervals


def coverage_views(
    ann: ItemAnnotation,
    selected: list[CharInterval],
    gold_ids: list[str],
    selected_ids: list[str],
) -> dict[str, Any]:
    json_merged = merge_intervals(ann.json_intervals)
    csv_merged = ann.merged_intervals
    csv = item_coverage(csv_merged, selected, gold_ids, selected_ids)
    js = item_coverage(json_merged, selected, gold_ids, selected_ids)
    agree = ann.n_json_csv_disagree == 0
    return {
        "csv": csv,
        "json": js,
        "annotation_agree": agree,
        "n_json_csv_disagree": ann.n_json_csv_disagree,
    }

def aggregate_sensitivity(rows: list[dict[str, Any]]) -> dict[str, Any]:
    csv_rows = [r["csv"] for r in rows]
    json_rows = [r["json"] for r in rows]
    agree_rows = [r["csv"] for r in rows if r.get("annotation_agree")]
    return {
        "n": len(rows),
        "n_agreement_subset": len(agree_rows),
        "csv": aggregate_coverage(csv_rows),
        "json": aggregate_coverage(json_rows),
        "agreement_subset_csv": aggregate_coverage(agree_rows),
    }
