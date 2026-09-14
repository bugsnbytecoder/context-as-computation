from __future__ import annotations

import csv
import io
from dataclasses import dataclass, field
from typing import Any

from cac.annotations import csv_document_relative, parse_fractional_span, validate_interval
from cac.intervals import CharInterval, merge_intervals
from cac.span_oracle import construct_padded_context, count_prompt_tokens

ANNOTATION_VALID = "valid"
ANNOTATION_INVALID = "invalid"
ANNOTATION_UNAVAILABLE = "unavailable"


@dataclass
class SpanOracleItemResult:
    item_id: str
    status: str
    documents: str
    selected_document_ids: list[str]
    document_tokens: int
    csv_intervals: list[CharInterval]
    json_intervals: list[CharInterval]
    padded_intervals: list[CharInterval]
    csv_exact: bool
    json_exact: bool
    csv_json_agree: bool
    issues: list[str] = field(default_factory=list)
    construction: dict[str, Any] | None = None


def parse_csv_bytes(raw: bytes) -> list[dict[str, str]]:
    text = raw.decode("utf-8")
    return list(csv.DictReader(io.StringIO(text)))


def csv_rows_for_item(rows: list[dict[str, str]], patient_id: str, question_no: int) -> list[dict[str, str]]:
    out = []
    for rec in rows:
        if rec.get("patient_id") != patient_id:
            continue
        if int(rec["question_id"]) != int(question_no):
            continue
        out.append(rec)
    return out


def _csv_intervals_from_rows(
    rows: list[dict[str, str]],
    texts: dict[str, str],
) -> tuple[list[CharInterval], list[str]]:
    intervals: list[CharInterval] = []
    issues: list[str] = []
    if not rows:
        return [], [ANNOTATION_UNAVAILABLE]
    for rec in rows:
        tid = rec["text_id"]
        if tid not in texts:
            issues.append("missing_document_mapping")
            continue
        rel_s, rel_e = csv_document_relative(int(rec["answer_start"]), int(rec["answer_end"]), int(rec["text_start"]))
        iv = CharInterval(tid, rel_s, rel_e, source="csv_exclusive")
        issues.extend(validate_interval(iv, len(texts[tid])))
        if "offset_out_of_bounds" in validate_interval(iv, len(texts[tid])):
            pass
        intervals.append(iv)
    return intervals, issues


def _json_intervals_from_location(loc: Any, texts: dict[str, str]) -> tuple[list[CharInterval], list[str]]:
    if loc is None:
        return [], [ANNOTATION_UNAVAILABLE]
    if not isinstance(loc, dict) or not loc:
        return [], [ANNOTATION_UNAVAILABLE]
    spans: list[CharInterval] = []
    issues: list[str] = []
    structured = False
    for tid, spec in loc.items():
        if not isinstance(spec, dict) or "start" not in spec or "end" not in spec:
            continue
        structured = True
        if tid not in texts:
            issues.append("missing_document_mapping")
            continue
        starts = spec["start"]
        ends = spec["end"]
        L = len(texts[tid])
        for s, e in zip(starts, ends):
            parsed = parse_fractional_span(s, e, L)
            if parsed is None:
                issues.append("json_span_unparseable")
                continue
            iv = CharInterval(tid, parsed.start, parsed.end, source="json_fractional")
            issues.extend(validate_interval(iv, L))
            spans.append(iv)
    if not structured:
        return [], [ANNOTATION_UNAVAILABLE]
    return spans, issues


def _interval_keyset(intervals: list[CharInterval]) -> set[tuple[str, int, int]]:
    return {(iv.text_id, iv.start, iv.end) for iv in intervals}


def _covers(padded: list[CharInterval], needles: list[CharInterval]) -> bool:
    if not needles:
        return False
    for n in needles:
        if n.is_empty():
            return False
        ok = False
        for p in padded:
            if p.text_id != n.text_id:
                continue
            if p.start <= n.start and p.end >= n.end:
                ok = True
                break
        if not ok:
            return False
    return True


def construct_span_oracle_padded(
    *,
    item: dict[str, Any],
    texts: dict[str, str],
    text_ids_ordered: list[str],
    csv_rows: list[dict[str, str]],
    tokenizer,
    pad_tokens: int = 64,
) -> SpanOracleItemResult:
    """Canonical CSV exclusive-offset padded span oracle. JSON is labels only."""
    csv_ivs, csv_issues = _csv_intervals_from_rows(csv_rows, texts)
    json_ivs, json_issues = _json_intervals_from_location(item.get("json_answer_location"), texts)
    blocking = [x for x in csv_issues if x not in {ANNOTATION_UNAVAILABLE}]
    blocking += [x for x in csv_issues if x == ANNOTATION_UNAVAILABLE]
    hard = [x for x in csv_issues if x != ANNOTATION_UNAVAILABLE]
    if ANNOTATION_UNAVAILABLE in csv_issues and not csv_ivs:
        return SpanOracleItemResult(
            item_id=item["item_id"],
            status=ANNOTATION_UNAVAILABLE,
            documents="",
            selected_document_ids=[],
            document_tokens=0,
            csv_intervals=[],
            json_intervals=json_ivs,
            padded_intervals=[],
            csv_exact=False,
            json_exact=False,
            csv_json_agree=False,
            issues=csv_issues + json_issues,
        )
    if hard or any(iv.start < 0 or iv.end < 0 or iv.end > len(texts[iv.text_id]) or iv.is_empty() or iv.is_reversed() for iv in csv_ivs):
        return SpanOracleItemResult(
            item_id=item["item_id"],
            status=ANNOTATION_INVALID,
            documents="",
            selected_document_ids=[],
            document_tokens=0,
            csv_intervals=csv_ivs,
            json_intervals=json_ivs,
            padded_intervals=[],
            csv_exact=False,
            json_exact=False,
            csv_json_agree=False,
            issues=sorted(set(csv_issues + json_issues + blocking)),
        )
    valid_csv = [iv for iv in csv_ivs if not validate_interval(iv, len(texts[iv.text_id]))]
    if not valid_csv:
        return SpanOracleItemResult(
            item_id=item["item_id"],
            status=ANNOTATION_INVALID,
            documents="",
            selected_document_ids=[],
            document_tokens=0,
            csv_intervals=csv_ivs,
            json_intervals=json_ivs,
            padded_intervals=[],
            csv_exact=False,
            json_exact=False,
            csv_json_agree=False,
            issues=csv_issues or ["no_valid_csv_interval"],
        )
    merged = merge_intervals(valid_csv)
    offset_maps = {tid: tokenizer.offset_mapping(texts[tid]) for tid in texts}
    documents, rec = construct_padded_context(
        item=item,
        texts=texts,
        text_ids_ordered=text_ids_ordered,
        merged=merged,
        offset_maps=offset_maps,
        pad_tokens=pad_tokens,
    )
    padded: list[CharInterval] = []
    for iv in merged:
        mapping = offset_maps[iv.text_id]
        from cac.offsets import pad_token_span

        _t0, _t1, c0, c1 = pad_token_span(mapping, iv.start, iv.end, pad_tokens)
        padded.append(CharInterval(iv.text_id, c0, c1, source="padded"))
    padded = merge_intervals(padded)
    ids = tokenizer.encode(documents, add_special_tokens=False)
    if hasattr(ids, "ids"):
        ids = list(ids.ids)
    n_tok = len(list(ids))
    rec.prompt_tokens = count_prompt_tokens(tokenizer, item, documents)
    valid_json = [iv for iv in json_ivs if not validate_interval(iv, len(texts[iv.text_id]))]
    csv_keys = _interval_keyset(valid_csv)
    json_keys = _interval_keyset(valid_json)
    agree = bool(csv_keys) and csv_keys == json_keys
    selected_ids = []
    for tid in text_ids_ordered:
        if any(p.text_id == tid for p in padded):
            selected_ids.append(tid)
    return SpanOracleItemResult(
        item_id=item["item_id"],
        status=ANNOTATION_VALID,
        documents=documents,
        selected_document_ids=selected_ids,
        document_tokens=n_tok,
        csv_intervals=valid_csv,
        json_intervals=json_ivs,
        padded_intervals=padded,
        csv_exact=_covers(padded, valid_csv),
        json_exact=_covers(padded, valid_json) if valid_json else False,
        csv_json_agree=agree,
        issues=json_issues,
        construction={
            "merged_before_pad": rec.merged_before_pad,
            "merged_after_pad": rec.merged_after_pad,
            "pad_tokens": rec.pad_tokens,
            "prompt_tokens": rec.prompt_tokens,
            "canonical": "csv_document_relative_exclusive_offsets",
            "json_used_for_construction": False,
        },
    )


def canonical_span_oracle_available() -> bool:
    return construct_span_oracle_padded.__name__ == "construct_span_oracle_padded"
