from __future__ import annotations

import random
from typing import Any

from bm25 import OkapiBM25
from chunking import Chunk


def pack_in_order(chunks: list[Chunk], budget: int, sep_tokens: int) -> tuple[list[Chunk], int]:
    selected: list[Chunk] = []
    used = 0
    for ch in chunks:
        extra = ch.n_tokens + (sep_tokens if selected else 0)
        if used + extra > budget:
            break
        selected.append(ch)
        used += extra
    return selected, used


def original_order(chunks: list[Chunk]) -> list[Chunk]:
    return sorted(chunks, key=lambda c: (c.repo_index, c.chunk_index, c.start_token))


def gold_stats(selected: list[Chunk], gold_ids: list[str]) -> dict[str, Any]:
    gold = set(gold_ids)
    got = {c.text_id for c in selected}
    inter = gold & got
    positions = []
    for i, c in enumerate(selected):
        if c.text_id in gold:
            positions.append(
                {
                    "text_id": c.text_id,
                    "selected_index": i,
                    "chunk_id": c.chunk_id,
                    "repo_index": c.repo_index,
                    "chunk_index": c.chunk_index,
                }
            )
    return {
        "gold_text_ids": sorted(gold, key=lambda x: int(x.split("_")[1])),
        "selected_text_ids": sorted(got, key=lambda x: int(x.split("_")[1]) if x.split("_")[1].isdigit() else x),
        "n_gold": len(gold),
        "n_gold_included": len(inter),
        "any_gold": bool(inter),
        "all_gold": bool(gold) and gold.issubset(got),
        "document_recall": (len(inter) / len(gold)) if gold else None,
        "gold_positions": positions,
    }


def select_head(chunks: list[Chunk], budget: int, sep_tokens: int) -> tuple[list[Chunk], int]:
    return pack_in_order(original_order(chunks), budget, sep_tokens)


def select_random(chunks: list[Chunk], budget: int, sep_tokens: int, seed: int) -> tuple[list[Chunk], int]:
    rng = random.Random(seed)
    order = list(chunks)
    rng.shuffle(order)
    packed, used = pack_in_order(order, budget, sep_tokens)
    return original_order(packed), used


def select_bm25(chunks: list[Chunk], budget: int, sep_tokens: int, query: str) -> tuple[list[Chunk], int, list[float]]:
    engine = OkapiBM25([c.text for c in chunks])
    scores = engine.scores(query)
    ranked = [c for _, c in sorted(zip(scores, chunks), key=lambda x: (-x[0], x[1].repo_index, x[1].chunk_index))]
    packed, used = pack_in_order(ranked, budget, sep_tokens)
    return original_order(packed), used, scores
