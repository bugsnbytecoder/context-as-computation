from __future__ import annotations

import csv
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable

from cac.data import assert_no_reserved
from cac.intervals import CharInterval, merge_intervals


@dataclass
class ItemAnnotation:
    item_id: str
    patient_id: str
    question_no: int
    gold_text_ids: list[str]
    json_raw_span_count: int
    csv_raw_row_count: int
    json_intervals: list[CharInterval]
    csv_intervals: list[CharInterval]
    canonical_intervals: list[CharInterval]
    merged_intervals: list[CharInterval]
    n_json_csv_agree: int
    n_json_csv_disagree: int
    issues: list[str] = field(default_factory=list)


def parse_fractional_span(start: float, end: float, doc_len: int) -> CharInterval | None:
    if doc_len <= 0:
        return None
    a = int(round(float(start) * doc_len))
    b = int(round(float(end) * doc_len))
    return CharInterval("", a, b, source="json_fractional")


def csv_document_relative(answer_start: int, answer_end: int, text_start: int) -> tuple[int, int]:
    return int(answer_start) - int(text_start), int(answer_end) - int(text_start)


def validate_interval(iv: CharInterval, doc_len: int) -> list[str]:
    issues: list[str] = []
    if iv.start < 0 or iv.end < 0:
        issues.append("negative_offset")
    if iv.start > doc_len or iv.end > doc_len:
        issues.append("offset_out_of_bounds")
    if iv.is_reversed():
        issues.append("reversed_offsets")
    if iv.is_empty():
        issues.append("empty_interval")
    return issues


def _load_json_locations(
    data: dict[str, Any],
    items: list[dict[str, Any]],
    reserved: list[str],
) -> dict[str, list[CharInterval]]:
    assert_no_reserved(list(data.keys()), reserved, context="annotation json patients")
    out: dict[str, list[CharInterval]] = {}
    for item in items:
        pid = item["patient_id"]
        assert_no_reserved([pid], reserved, context="annotation json item")
        qn = int(item["question_no"])
        patient = data[pid]
        texts = patient["texts"]
        questions = {int(q["No"]): q for q in patient["questions"]}
        loc = questions[qn].get("answer_location") or {}
        spans: list[CharInterval] = []
        for tid, spec in loc.items():
            starts = spec["start"] if isinstance(spec, dict) else []
            ends = spec["end"] if isinstance(spec, dict) else []
            L = len(texts[tid])
            for s, e in zip(starts, ends):
                iv = parse_fractional_span(s, e, L)
                if iv is None:
                    continue
                spans.append(CharInterval(tid, iv.start, iv.end, source="json_fractional"))
        out[item["item_id"]] = spans
    return out


def _load_csv_rows(
    csv_path: Path,
    items: list[dict[str, Any]],
    patients: dict[str, Any],
    reserved: list[str],
    allowed: set[str],
    question_numbers: set[int],
) -> dict[str, list[dict[str, Any]]]:
    wanted = {(it["patient_id"], int(it["question_no"])) for it in items}
    by_item: dict[str, list[dict[str, Any]]] = {it["item_id"]: [] for it in items}
    with Path(csv_path).open(newline="") as f:
        for rec in csv.DictReader(f):
            pid = rec["patient_id"]
            if pid in reserved:
                continue
            if pid not in allowed:
                continue
            qid = int(rec["question_id"])
            if qid not in question_numbers:
                continue
            if (pid, qid) not in wanted:
                continue
            item_id = f"{pid}_q{qid:02d}"
            tid = rec["text_id"]
            ts, te = int(rec["text_start"]), int(rec["text_end"])
            a0, a1 = int(rec["answer_start"]), int(rec["answer_end"])
            rel_s, rel_e = csv_document_relative(a0, a1, ts)
            doc_len = len(patients[pid]["texts"][tid])
            by_item[item_id].append(
                {
                    "text_id": tid,
                    "text_start": ts,
                    "text_end": te,
                    "answer_start": a0,
                    "answer_end": a1,
                    "rel_start": rel_s,
                    "rel_end": rel_e,
                    "doc_len": doc_len,
                    "concat_span_matches_doc_len": (te - ts) == doc_len,
                }
            )
    return by_item


def audit_item_annotations(
    item: dict[str, Any],
    json_spans: list[CharInterval],
    csv_rows: list[dict[str, Any]],
    patients: dict[str, Any],
) -> ItemAnnotation:
    pid = item["patient_id"]
    texts = patients[pid]["texts"]
    issues: list[str] = []
    gold = list(item["evidence_text_ids"])
    csv_tids = sorted({r["text_id"] for r in csv_rows})
    json_tids = sorted({iv.text_id for iv in json_spans})
    if csv_tids != sorted(gold):
        issues.append("csv_tids_ne_gold")
    if json_tids != sorted(gold):
        issues.append("json_tids_ne_gold")
    csv_intervals: list[CharInterval] = []
    seen_rows: set[tuple] = set()
    for row in csv_rows:
        key = (row["text_id"], row["rel_start"], row["rel_end"], row["text_start"], row["text_end"])
        if key in seen_rows:
            issues.append("duplicate_csv_row")
        seen_rows.add(key)
        iv = CharInterval(row["text_id"], row["rel_start"], row["rel_end"], source="csv")
        if not row["concat_span_matches_doc_len"]:
            issues.append("csv_text_range_ne_doc_len")
        issues.extend(f"csv:{x}" for x in validate_interval(iv, row["doc_len"]))
        csv_intervals.append(iv)
    json_intervals: list[CharInterval] = []
    for iv in json_spans:
        L = len(texts[iv.text_id])
        issues.extend(f"json:{x}" for x in validate_interval(iv, L))
        json_intervals.append(iv)

    n_agree = n_disagree = 0
    unused = list(csv_intervals)
    for jiv in json_intervals:
        best_i = None
        best_d = 10**18
        for i, civ in enumerate(unused):
            if civ.text_id != jiv.text_id:
                continue
            d = abs(civ.start - jiv.start) + abs(civ.end - jiv.end)
            if d < best_d:
                best_d = d
                best_i = i
        if best_i is None:
            n_disagree += 1
            issues.append("json_span_unmatched_csv")
            continue
        civ = unused.pop(best_i)
        if civ.start == jiv.start and civ.end == jiv.end:
            n_agree += 1
        else:
            n_disagree += 1
            issues.append("json_csv_span_mismatch")
    if unused:
        issues.append("csv_span_unmatched_json")
        n_disagree += len(unused)

    canonical = list(csv_intervals)
    merged = merge_intervals(canonical)
    return ItemAnnotation(
        item_id=item["item_id"],
        patient_id=pid,
        question_no=int(item["question_no"]),
        gold_text_ids=gold,
        json_raw_span_count=len(json_intervals),
        csv_raw_row_count=len(csv_rows),
        json_intervals=json_intervals,
        csv_intervals=csv_intervals,
        canonical_intervals=canonical,
        merged_intervals=merged,
        n_json_csv_agree=n_agree,
        n_json_csv_disagree=n_disagree,
        issues=issues,
    )


def load_dev_annotations(
    *,
    dataset_path: Path,
    csv_path: Path,
    items: list[dict[str, Any]],
    patients: dict[str, Any],
    reserved: list[str],
    question_numbers: Iterable[int],
) -> list[ItemAnnotation]:
    allowed = {it["patient_id"] for it in items}
    assert_no_reserved(sorted(allowed), reserved, context="annotation load")
    raw = json.loads(Path(dataset_path).read_text())
    # Never retain reserved patient records.
    raw = {pid: raw[pid] for pid in allowed}
    json_map = _load_json_locations(raw, items, reserved)
    csv_map = _load_csv_rows(
        csv_path,
        items,
        patients,
        reserved,
        allowed,
        set(int(x) for x in question_numbers),
    )
    return [
        audit_item_annotations(it, json_map.get(it["item_id"], []), csv_map.get(it["item_id"], []), patients)
        for it in items
    ]


def summarize_audit(rows: list[ItemAnnotation], *, corpus_csv_stats: dict[str, Any] | None = None) -> dict[str, Any]:
    issues: dict[str, int] = {}
    for r in rows:
        for i in r.issues:
            key = i.split(":")[0] if i.startswith(("csv:", "json:")) else i
            issues[key] = issues.get(key, 0) + 1
    n_mismatch_items = sum(1 for r in rows if r.n_json_csv_disagree)
    n_agree_items = sum(1 for r in rows if r.n_json_csv_disagree == 0)
    orig = sum(r.csv_raw_row_count for r in rows)
    merged = sum(len(r.merged_intervals) for r in rows)
    invalid = sum(1 for r in rows for iv in r.csv_intervals if iv.is_empty() or iv.is_reversed())
    reliability = "Partial"
    if orig == 0:
        reliability = "Unreliable"
    elif n_mismatch_items == 0 and invalid == 0:
        reliability = "Reliable"
    elif n_agree_items == 0:
        reliability = "Unreliable"
    return {
        "n_items": len(rows),
        "json_format": "answer_location[text_id].start/end lists of unit-interval fractions of Python str length",
        "csv_row_meaning": (
            "One CSV row is one annotated character interval, not one independent semantic span "
            "and not one character. text_start/text_end locate the source document inside the "
            "concatenated patient string. answer_start/answer_end are concatenated-patient offsets; "
            "document-relative offsets are answer_* minus text_start. Ends are exclusive Python slices."
        ),
        "original_csv_rows_dev": orig,
        "original_json_spans_dev": sum(r.json_raw_span_count for r in rows),
        "duplicate_csv_rows_dev": issues.get("duplicate_csv_row", 0),
        "merged_intervals_dev": merged,
        "invalid_offsets_dev": invalid,
        "missing_mappings": issues.get("json_span_unmatched_csv", 0) + issues.get("csv_span_unmatched_json", 0),
        "json_csv_agree_spans": sum(r.n_json_csv_agree for r in rows),
        "json_csv_disagree_spans": sum(r.n_json_csv_disagree for r in rows),
        "items_with_json_csv_disagreement": n_mismatch_items,
        "items_fully_agreeing": n_agree_items,
        "issue_counts": issues,
        "annotation_reliability": reliability,
        "canonical_source": "csv_document_relative_exclusive_end",
        "span_oracle_permitted": reliability in {"Reliable", "Partial"} and orig > 0,
        "corpus_csv_stats": corpus_csv_stats or {},
    }


def corpus_csv_structure_stats(csv_path: Path, reserved: list[str], allowed: set[str]) -> dict[str, Any]:
    """Numeric structure of the full CSV without reading reserved documents or questions."""
    n = 0
    n_empty = 0
    n_dev = 0
    per_q: dict[tuple[str, str], int] = {}
    with Path(csv_path).open(newline="") as f:
        for rec in csv.DictReader(f):
            n += 1
            if int(rec["answer_end"]) == int(rec["answer_start"]):
                n_empty += 1
            key = (rec["patient_id"], rec["question_id"])
            per_q[key] = per_q.get(key, 0) + 1
            if rec["patient_id"] in allowed:
                n_dev += 1
    max_n = max(per_q.values()) if per_q else 0
    max_keys = [k for k, v in per_q.items() if v == max_n]
    max_is_reserved = all(k[0] in reserved for k in max_keys) if max_keys else False
    return {
        "csv_total_rows": n,
        "csv_empty_intervals_start_eq_end": n_empty,
        "csv_question_keys": len(per_q),
        "max_rows_for_one_question": max_n,
        "max_row_question_is_reserved": max_is_reserved,
        "max_row_question_id_only": max_keys[0][1] if max_keys else None,
        "dev_patient_csv_rows_all_questions": n_dev,
        "note": (
            "The 43,204-row question is reserved (outside the development audit). "
            "Those rows are not independent semantic evidence spans; the full file is dominated "
            "by empty intervals (answer_start == answer_end)."
        ),
    }
