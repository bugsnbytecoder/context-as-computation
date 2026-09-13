from __future__ import annotations

from typing import Any

from cac.chunking import Chunk
from cac.neighborhood import assert_question_query_clean, neighbor_map, rank_bm25

ANCHOR_BUDGET_TOKENS = 1024
METHOD_NAME = "bm25_anchor_preserving_neighbor_2048"


def select_bm25_anchor_preserving_neighbor(
    item: dict[str, Any],
    chunks: list[Chunk],
    budget: int,
    sep_tokens: int,
    separator: str,
    *,
    ranked: list[tuple[float, int, Chunk]] | None = None,
    anchor_budget: int = ANCHOR_BUDGET_TOKENS,
):
    from cac.context import original_order, to_result

    question = item["question"]
    assert_question_query_clean(question, item)
    ranking_provided = ranked is not None
    if ranked is None:
        ranked = rank_bm25(chunks, question)
    by_key = neighbor_map(chunks)
    rank_of = {c.chunk_id: r for r, (_s, _i, c) in enumerate(ranked)}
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
                "text_id": ch.text_id,
                "chunk_index": ch.chunk_index,
            }
        )
        return True

    anchors: list[tuple[float, Chunk]] = []
    for rank, (score, _i, ch) in enumerate(ranked):
        extra = ch.n_tokens + (sep_tokens if selected else 0)
        if used + extra > anchor_budget:
            break
        try_add(ch, "anchor", cap=anchor_budget, anchor=ch, score=score)
        anchors.append((score, ch))

    for score, anchor in anchors:
        prev = by_key.get((anchor.text_id, anchor.chunk_index - 1))
        try_add(prev, "prev", cap=budget, anchor=anchor, score=score)

    for score, anchor in anchors:
        nxt = by_key.get((anchor.text_id, anchor.chunk_index + 1))
        try_add(nxt, "next", cap=budget, anchor=anchor, score=score)

    for rank, (score, _i, ch) in enumerate(ranked):
        try_add(ch, "fill", cap=budget, anchor=ch, score=score)

    ordered = original_order(selected)
    prov_by_id = {p["chunk_id"]: p for p in provenance}
    n_anchor = sum(1 for p in provenance if p["role"] == "anchor")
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
            "anchor_budget_tokens": anchor_budget,
            "total_budget_tokens": budget,
            "reordered_to_repository_order": True,
            "gold_used_during_selection": False,
            "n_anchor": n_anchor,
            "n_prev": n_prev,
            "n_next": n_next,
            "n_fill": n_fill,
            "provenance": [prov_by_id[c.chunk_id] for c in ordered],
            "selection_order_chunk_ids": [p["chunk_id"] for p in provenance],
            "bm25_ranks": [rank_of[c.chunk_id] for c in ordered],
            "question_only_bm25_ranking": True,
            "ranking_supplied_by_caller": ranking_provided,
        },
    )
    return result
