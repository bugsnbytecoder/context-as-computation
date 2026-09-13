from __future__ import annotations

from typing import Any, Literal

from cac.chunking import Chunk
from cac.neighborhood import assert_question_query_clean, neighbor_map, rank_bm25

BM25_RESERVE_TOKENS = 1536
MAX_NEIGHBORS_TOTAL = 2
MAX_NEIGHBORS_PER_ANCHOR = 1
METHOD_NAME = "bm25_capped_neighbor_2048"


def _neighbor_sort_key(
    *,
    parent_score: float,
    neighbor_score: float,
    side: Literal["prev", "next"],
    neighbor_rank: int,
    chunk_id: str,
) -> tuple:
    return (-parent_score, -neighbor_score, 0 if side == "prev" else 1, neighbor_rank, chunk_id)


def select_bm25_capped_neighbor(
    item: dict[str, Any],
    chunks: list[Chunk],
    budget: int,
    sep_tokens: int,
    separator: str,
    *,
    ranked: list[tuple[float, int, Chunk]] | None = None,
    bm25_reserve: int = BM25_RESERVE_TOKENS,
    max_neighbors: int = MAX_NEIGHBORS_TOTAL,
    max_per_anchor: int = MAX_NEIGHBORS_PER_ANCHOR,
):
    from cac.context import original_order, to_result

    question = item["question"]
    assert_question_query_clean(question, item)
    ranking_provided = ranked is not None
    if ranked is None:
        ranked = rank_bm25(chunks, question)
    by_key = neighbor_map(chunks)
    rank_of = {c.chunk_id: r for r, (_s, _i, c) in enumerate(ranked)}
    score_of = {c.chunk_id: s for s, _i, c in ranked}
    selected: list[Chunk] = []
    selected_ids: set[str] = set()
    used = 0
    provenance: list[dict[str, Any]] = []

    def try_add(ch: Chunk | None, role: str, *, cap: int, anchor: Chunk | None, score: float) -> bool:
        nonlocal used
        if ch is None or ch.chunk_id in selected_ids:
            return False
        extra = ch.n_tokens + (sep_tokens if selected else 0)
        if used + extra > cap:
            return False
        selected.append(ch)
        selected_ids.add(ch.chunk_id)
        used += extra
        ar = rank_of[anchor.chunk_id] if anchor is not None else rank_of[ch.chunk_id]
        provenance.append(
            {
                "chunk_id": ch.chunk_id,
                "role": role,
                "anchor_chunk_id": (anchor.chunk_id if anchor is not None else ch.chunk_id),
                "bm25_rank": rank_of[ch.chunk_id],
                "anchor_bm25_rank": ar,
                "bm25_score": score,
                "parent_bm25_score": score_of[anchor.chunk_id] if anchor is not None else score,
                "text_id": ch.text_id,
                "chunk_index": ch.chunk_index,
            }
        )
        return True

    anchors: list[tuple[float, Chunk]] = []
    for score, _i, ch in ranked:
        extra = ch.n_tokens + (sep_tokens if selected else 0)
        if used + extra > bm25_reserve:
            break
        try_add(ch, "bm25", cap=bm25_reserve, anchor=ch, score=score)
        anchors.append((score, ch))

    candidates: list[tuple[tuple, Chunk, Chunk, Literal["prev", "next"], float, float]] = []
    for parent_score, anchor in anchors:
        for side, delta in (("prev", -1), ("next", 1)):
            cand = by_key.get((anchor.text_id, anchor.chunk_index + delta))
            if cand is None or cand.chunk_id in selected_ids:
                continue
            nscore = score_of[cand.chunk_id]
            key = _neighbor_sort_key(
                parent_score=parent_score,
                neighbor_score=nscore,
                side=side,
                neighbor_rank=rank_of[cand.chunk_id],
                chunk_id=cand.chunk_id,
            )
            candidates.append((key, cand, anchor, side, parent_score, nscore))
    candidates.sort(key=lambda t: t[0])

    neighbors_added = 0
    per_anchor: dict[str, int] = {}
    for _key, cand, anchor, side, _ps, nscore in candidates:
        if neighbors_added >= max_neighbors:
            break
        if per_anchor.get(anchor.chunk_id, 0) >= max_per_anchor:
            continue
        if try_add(cand, side, cap=budget, anchor=anchor, score=nscore):
            neighbors_added += 1
            per_anchor[anchor.chunk_id] = per_anchor.get(anchor.chunk_id, 0) + 1

    for score, _i, ch in ranked:
        extra = ch.n_tokens + (sep_tokens if selected else 0)
        if used + extra > budget:
            break
        try_add(ch, "fill", cap=budget, anchor=ch, score=score)

    ordered = original_order(selected)
    prov_by_id = {p["chunk_id"]: p for p in provenance}
    n_bm25 = sum(1 for p in provenance if p["role"] == "bm25")
    n_prev = sum(1 for p in provenance if p["role"] == "prev")
    n_next = sum(1 for p in provenance if p["role"] == "next")
    n_fill = sum(1 for p in provenance if p["role"] == "fill")
    result = to_result(
        ordered,
        used,
        item.get("evidence_text_ids") or [],
        separator,
        {
            "query": "question_text_only",
            "method": METHOD_NAME,
            "k1": 1.5,
            "b": 0.75,
            "bm25_reserve_tokens": bm25_reserve,
            "max_neighbors_total": max_neighbors,
            "max_neighbors_per_anchor": max_per_anchor,
            "total_budget_tokens": budget,
            "reordered_to_repository_order": True,
            "gold_used_during_selection": False,
            "n_bm25": n_bm25,
            "n_prev": n_prev,
            "n_next": n_next,
            "n_fill": n_fill,
            "n_neighbor": n_prev + n_next,
            "provenance": [prov_by_id[c.chunk_id] for c in ordered],
            "selection_order_chunk_ids": [p["chunk_id"] for p in provenance],
            "bm25_ranks": [rank_of[c.chunk_id] for c in ordered],
            "question_only_bm25_ranking": True,
            "ranking_supplied_by_caller": ranking_provided,
            "valid_construction": True,
        },
    )
    return result
