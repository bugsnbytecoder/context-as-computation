from __future__ import annotations

from typing import Any, Literal

from cac.bm25 import OkapiBM25
from cac.chunking import Chunk
from cac.coverage import item_coverage
from cac.intervals import CharInterval, merge_intervals, overlap_length
from cac.sensitivity import coverage_views

PRECONDITION_MIN_DISTANCE1_GAINS = 4
NEIGHBOR_WIDTH = 1
CANDIDATE_PRIORITY = ("anchor", "prev", "next")
DISTANCE_BUCKETS = ("distance_0", "distance_1", "distance_2", "distance_3_plus", "no_same_document_anchor")


def assert_question_query_clean(question: str, item: dict[str, Any]) -> None:
    for key in ("answer_a", "answer_b", "answer_c", "answer_d", "answer_e", "correct_text"):
        val = item.get(key)
        if val and val in question and val not in (item.get("question") or ""):
            raise RuntimeError(f"Answer leakage into BM25 neighborhood query via {key}")
    for tid in item.get("evidence_text_ids") or []:
        if tid and tid in question and tid not in (item.get("question") or ""):
            raise RuntimeError("Gold document id leaked into BM25 neighborhood query")


def chunk_index_distance(a: Chunk, b: Chunk) -> int | None:
    if a.text_id != b.text_id:
        return None
    return abs(a.chunk_index - b.chunk_index)


def same_document_neighbor(chunk: Chunk, chunks: list[Chunk], *, delta: int) -> Chunk | None:
    if delta == 0:
        return chunk
    want = chunk.chunk_index + delta
    for c in chunks:
        if c.text_id == chunk.text_id and c.chunk_index == want:
            return c
    return None


def neighbor_map(chunks: list[Chunk]) -> dict[tuple[str, int], Chunk]:
    return {(c.text_id, c.chunk_index): c for c in chunks}


def candidates_for_anchor(anchor: Chunk, by_key: dict[tuple[str, int], Chunk]) -> list[tuple[str, Chunk]]:
    out: list[tuple[str, Chunk]] = [("anchor", anchor)]
    prev = by_key.get((anchor.text_id, anchor.chunk_index - 1))
    nxt = by_key.get((anchor.text_id, anchor.chunk_index + 1))
    if prev is not None:
        out.append(("prev", prev))
    if nxt is not None:
        out.append(("next", nxt))
    return out


def rank_bm25(chunks: list[Chunk], question: str) -> list[tuple[float, int, Chunk]]:
    engine = OkapiBM25([c.text for c in chunks])
    scores = engine.scores(question)
    ranked = sorted(
        [(s, i, c) for i, (s, c) in enumerate(zip(scores, chunks))],
        key=lambda t: (-t[0], t[2].repo_index, t[2].chunk_index, t[1]),
    )
    return ranked


def select_bm25_neighbor_1(
    item: dict[str, Any],
    chunks: list[Chunk],
    budget: int,
    sep_tokens: int,
    separator: str,
):
    from cac.context import original_order, to_result

    question = item["question"]
    assert_question_query_clean(question, item)
    ranked = rank_bm25(chunks, question)
    by_key = neighbor_map(chunks)
    selected: list[Chunk] = []
    selected_ids: set[str] = set()
    used = 0
    provenance: list[dict[str, Any]] = []
    rank_of = {c.chunk_id: r for r, (_s, _i, c) in enumerate(ranked)}

    def try_add(ch: Chunk, role: str, anchor: Chunk, anchor_rank: int, score: float) -> bool:
        nonlocal used
        if ch.chunk_id in selected_ids:
            return False
        extra = ch.n_tokens + (sep_tokens if selected else 0)
        if used + extra > budget:
            return False
        selected.append(ch)
        selected_ids.add(ch.chunk_id)
        used += extra
        provenance.append(
            {
                "chunk_id": ch.chunk_id,
                "role": role,
                "anchor_chunk_id": anchor.chunk_id,
                "bm25_rank": anchor_rank if role == "anchor" else rank_of[ch.chunk_id],
                "anchor_bm25_rank": anchor_rank,
                "bm25_score": score,
                "text_id": ch.text_id,
                "chunk_index": ch.chunk_index,
            }
        )
        return True

    for rank, (score, _i, anchor) in enumerate(ranked):
        for role, cand in candidates_for_anchor(anchor, by_key):
            try_add(cand, role, anchor, rank, score)

    ordered = original_order(selected)
    prov_by_id = {p["chunk_id"]: p for p in provenance}
    result = to_result(
        ordered,
        used,
        item.get("evidence_text_ids") or [],
        separator,
        {
            "query": "question_text_only",
            "method": "bm25_neighbor_1_2048",
            "k1": 1.5,
            "b": 0.75,
            "neighbor_width": NEIGHBOR_WIDTH,
            "candidate_priority": list(CANDIDATE_PRIORITY),
            "reordered_to_repository_order": True,
            "gold_used_during_selection": False,
            "provenance": [prov_by_id[c.chunk_id] for c in ordered],
            "selection_order_chunk_ids": [p["chunk_id"] for p in provenance],
            "bm25_ranks": [rank_of[c.chunk_id] for c in ordered],
        },
    )
    return result


def remaining_uncovered(gold: CharInterval, selected: list[CharInterval]) -> list[CharInterval]:
    pieces = [gold]
    for s in selected:
        if s.text_id != gold.text_id:
            continue
        nxt: list[CharInterval] = []
        for p in pieces:
            if overlap_length(p, s) == 0:
                nxt.append(p)
                continue
            if p.start < s.start:
                left = CharInterval(p.text_id, p.start, min(p.end, s.start), p.source)
                if left.length() > 0:
                    nxt.append(left)
            if p.end > s.end:
                right = CharInterval(p.text_id, max(p.start, s.end), p.end, p.source)
                if right.length() > 0:
                    nxt.append(right)
        pieces = nxt
    return pieces


def chunks_overlapping(
    intervals: list[CharInterval],
    chunks: list[Chunk],
    chunk_chars: dict[str, CharInterval],
) -> list[Chunk]:
    out = []
    seen = set()
    for ch in chunks:
        span = chunk_chars.get(ch.chunk_id)
        if span is None:
            continue
        if any(overlap_length(span, iv) > 0 for iv in intervals):
            if ch.chunk_id not in seen:
                seen.add(ch.chunk_id)
                out.append(ch)
    return out


def min_distance_to_selected(
    target: Chunk,
    selected: list[Chunk],
) -> tuple[int | None, Literal["ok", "no_same_document_anchor"]]:
    same = [s for s in selected if s.text_id == target.text_id]
    if not same:
        return None, "no_same_document_anchor"
    return min(abs(target.chunk_index - s.chunk_index) for s in same), "ok"


def bucket_distance(d: int | None, status: str) -> str:
    if status == "no_same_document_anchor" or d is None:
        return "no_same_document_anchor"
    if d == 0:
        return "distance_0"
    if d == 1:
        return "distance_1"
    if d == 2:
        return "distance_2"
    return "distance_3_plus"


def expand_with_distance1_neighbors(selected: list[Chunk], chunks: list[Chunk]) -> list[Chunk]:
    by_key = neighbor_map(chunks)
    extra = list(selected)
    ids = {c.chunk_id for c in selected}
    for ch in selected:
        for delta in (-1, 1):
            n = by_key.get((ch.text_id, ch.chunk_index + delta))
            if n is not None and n.chunk_id not in ids:
                extra.append(n)
                ids.add(n.chunk_id)
    return extra


def item_proximity(
    *,
    item: dict[str, Any],
    chunks: list[Chunk],
    selected_ids: list[str],
    chunk_chars: dict[str, CharInterval],
    evidence: list[CharInterval],
    gold_ids: list[str],
) -> dict[str, Any]:
    by_id = {c.chunk_id: c for c in chunks}
    selected = [by_id[i] for i in selected_ids if i in by_id]
    selected_spans = [chunk_chars[i] for i in selected_ids if i in chunk_chars]
    selected_docs = [c.text_id for c in selected]
    cov = item_coverage(evidence, selected_spans, gold_ids, selected_docs)
    remaining: list[CharInterval] = []
    for g in evidence:
        remaining.extend(remaining_uncovered(g, selected_spans))
    remaining = merge_intervals(remaining)
    leftover_chunks = chunks_overlapping(remaining, chunks, chunk_chars)
    distances = []
    buckets = []
    for ch in leftover_chunks:
        d, st = min_distance_to_selected(ch, selected)
        distances.append({"chunk_id": ch.chunk_id, "text_id": ch.text_id, "distance": d, "status": st})
        buckets.append(bucket_distance(d, st))
    if leftover_chunks:
        numeric = [d["distance"] for d in distances if d["distance"] is not None]
        min_d = min(numeric) if numeric else None
        any_no_anchor = any(d["status"] == "no_same_document_anchor" for d in distances)
        if min_d is None and any_no_anchor:
            q_bucket = "no_same_document_anchor"
        elif any_no_anchor and (min_d is None or min_d > 1):
            q_bucket = "no_same_document_anchor"
        else:
            q_bucket = bucket_distance(min_d, "ok")
    else:
        min_d = 0 if cov["full_intervals_covered"] else None
        q_bucket = "distance_0" if cov["full_intervals_covered"] else "distance_0"
        any_no_anchor = False

    expanded = expand_with_distance1_neighbors(selected, chunks)
    exp_spans = [chunk_chars[c.chunk_id] for c in expanded if c.chunk_id in chunk_chars]
    exp_docs = [c.text_id for c in expanded]
    exp_cov = item_coverage(evidence, exp_spans, gold_ids, exp_docs)
    would_gain = (not cov["full_intervals_covered"]) and bool(exp_cov["full_intervals_covered"])
    return {
        "item_id": item["item_id"],
        "patient_id": item["patient_id"],
        "full_intervals_covered": cov["full_intervals_covered"],
        "any_interval_overlap": cov["any_interval_overlap"],
        "gold_document_included": cov["gold_document_included"],
        "is_miss": not cov["full_intervals_covered"],
        "min_distance_uncovered": min_d,
        "question_bucket": q_bucket if cov["full_intervals_covered"] is False else "already_full",
        "any_no_same_document_anchor": any_no_anchor if leftover_chunks else False,
        "n_uncovered_evidence_chunks": len(leftover_chunks),
        "uncovered_chunk_distances": distances,
        "would_gain_full_coverage_with_distance_1": would_gain,
        "expanded_full_intervals_covered": exp_cov["full_intervals_covered"],
        "coverage": cov,
    }


def summarize_proximity(rows: list[dict[str, Any]]) -> dict[str, Any]:
    misses = [r for r in rows if r["is_miss"]]
    buckets = {k: 0 for k in DISTANCE_BUCKETS}
    for r in misses:
        b = r["question_bucket"]
        if b in buckets:
            buckets[b] += 1
        elif b == "already_full":
            continue
        else:
            buckets["distance_3_plus"] += 1
    gains = [r for r in rows if r["would_gain_full_coverage_with_distance_1"]]
    return {
        "n": len(rows),
        "n_misses": len(misses),
        "n_already_full": sum(1 for r in rows if not r["is_miss"]),
        "miss_buckets": buckets,
        "n_distance1_full_coverage_gains": len(gains),
        "gain_item_ids": [r["item_id"] for r in gains],
        "precondition_min_gains": PRECONDITION_MIN_DISTANCE1_GAINS,
        "precondition_passed": len(gains) >= PRECONDITION_MIN_DISTANCE1_GAINS,
        "items": rows,
    }


def proximity_for_views(
    item: dict[str, Any],
    chunks: list[Chunk],
    selected_ids: list[str],
    chunk_chars: dict[str, CharInterval],
    ann,
) -> dict[str, Any]:
    gold_ids = item.get("evidence_text_ids") or []
    csv_ev = ann.merged_intervals
    json_ev = merge_intervals(ann.json_intervals)
    csv_p = item_proximity(
        item=item, chunks=chunks, selected_ids=selected_ids, chunk_chars=chunk_chars, evidence=csv_ev, gold_ids=gold_ids
    )
    json_p = item_proximity(
        item=item, chunks=chunks, selected_ids=selected_ids, chunk_chars=chunk_chars, evidence=json_ev, gold_ids=gold_ids
    )
    selected_spans = [chunk_chars[i] for i in selected_ids if i in chunk_chars]
    selected_docs = list({chunk_chars[i].text_id for i in selected_ids if i in chunk_chars})
    views = coverage_views(ann, selected_spans, gold_ids, selected_docs)
    return {
        "item_id": item["item_id"],
        "patient_id": item["patient_id"],
        "annotation_agree": views["annotation_agree"],
        "csv": csv_p,
        "json": json_p,
    }


def aggregate_annotation_proximity(rows: list[dict[str, Any]]) -> dict[str, Any]:
    csv = summarize_proximity([r["csv"] for r in rows])
    js = summarize_proximity([r["json"] for r in rows])
    agree_rows = [r for r in rows if r.get("annotation_agree")]
    agree = summarize_proximity([r["csv"] for r in agree_rows])
    csv_out = {k: v for k, v in csv.items() if k != "items"}
    csv_out["items"] = [{k: v for k, v in r.items() if k != "coverage"} | {"item_id": r["item_id"]} for r in csv["items"]]
    return {
        "csv": csv_out,
        "json": {k: v for k, v in js.items() if k != "items"},
        "agreement_subset_csv": {k: v for k, v in agree.items() if k != "items"},
        "n_agreement_subset": len(agree_rows),
        "precondition_passed": csv["precondition_passed"],
        "precondition_source": "csv_distance_1_full_coverage_gains",
        "n_distance1_full_coverage_gains_csv": csv["n_distance1_full_coverage_gains"],
    }
