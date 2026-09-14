from __future__ import annotations

import random
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any

from cac.bm25 import OkapiBM25
from cac.chunking import Chunk
from cac.dense import rank_indices


@dataclass
class ContextResult:
    selected_text: str
    selected_document_ids: list[str]
    selected_chunk_ids: list[str]
    context_tokens: int
    evidence: dict[str, Any]
    metadata: dict[str, Any] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)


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

    def _sid(x: str) -> tuple[int, str]:
        parts = x.split("_")
        if len(parts) == 2 and parts[1].isdigit():
            return (int(parts[1]), x)
        return (10**9, x)

    return {
        "gold_text_ids": sorted(gold, key=_sid),
        "selected_text_ids": sorted(got, key=_sid),
        "n_gold": len(gold),
        "n_gold_included": len(inter),
        "any_gold": bool(inter),
        "all_gold": bool(gold) and gold.issubset(got),
        "document_recall": (len(inter) / len(gold)) if gold else None,
        "gold_positions": positions,
    }


def join_chunks(chunks: list[Chunk], separator: str) -> str:
    return separator.join(c.text for c in chunks)


def to_result(chunks, used, gold_ids, separator, metadata=None) -> ContextResult:
    evidence = gold_stats(chunks, gold_ids)
    return ContextResult(
        selected_text=join_chunks(chunks, separator),
        selected_document_ids=evidence["selected_text_ids"],
        selected_chunk_ids=[c.chunk_id for c in chunks],
        context_tokens=used,
        evidence=evidence,
        metadata=metadata or {},
    )


class ContextMethod(ABC):
    name: str

    @abstractmethod
    def select(self, item, chunks, budget, sep_tokens, separator, seed=None) -> ContextResult:
        raise NotImplementedError


class TruncationContext(ContextMethod):
    name = "truncation"

    def select(self, item, chunks, budget, sep_tokens, separator, seed=None) -> ContextResult:
        packed, used = pack_in_order(original_order(chunks), budget, sep_tokens)
        return to_result(
            packed, used, item.get("evidence_text_ids") or [], separator,
            {"order": "repository_head", "chronology_verified": False},
        )


class LongContext(TruncationContext):
    name = "long_context"

    def select(self, item, chunks, budget, sep_tokens, separator, seed=None) -> ContextResult:
        result = super().select(item, chunks, budget, sep_tokens, separator, seed)
        result.metadata["budget_label"] = "long_same_patient"
        return result


class RandomContext(ContextMethod):
    name = "random_context"

    def select(self, item, chunks, budget, sep_tokens, separator, seed=None) -> ContextResult:
        if seed is None:
            raise ValueError("random_context requires a seed")
        rng = random.Random(seed)
        order = list(chunks)
        rng.shuffle(order)
        packed, used = pack_in_order(order, budget, sep_tokens)
        return to_result(
            original_order(packed), used, item.get("evidence_text_ids") or [], separator,
            {"seed": seed, "reordered_to_repository_order": True},
        )


class GoldDocumentsContext(ContextMethod):
    name = "gold_documents"

    def select(self, item, chunks, budget, sep_tokens, separator, seed=None) -> ContextResult:
        gold = set(item.get("evidence_text_ids") or [])
        filtered = [c for c in original_order(chunks) if c.text_id in gold]
        packed, used = pack_in_order(filtered, budget, sep_tokens)
        result = to_result(packed, used, list(gold), separator, {"source": "gold_document_ids"})
        if gold and not result.evidence["all_gold"]:
            result.warnings.append("budget truncated gold documents")
        return result


class BM25Context(ContextMethod):
    name = "bm25"

    def select(self, item, chunks, budget, sep_tokens, separator, seed=None) -> ContextResult:
        engine = OkapiBM25([c.text for c in chunks])
        scores = engine.scores(item["question"])
        ranked = [c for _, c in sorted(zip(scores, chunks), key=lambda x: (-x[0], x[1].repo_index, x[1].chunk_index))]
        packed, used = pack_in_order(ranked, budget, sep_tokens)
        return to_result(
            original_order(packed), used, item.get("evidence_text_ids") or [], separator,
            {"query": "question_text_only", "reordered_to_repository_order": True},
        )


class BM25NeighborContext(ContextMethod):
    name = "bm25_neighbor"

    def select(self, item, chunks, budget, sep_tokens, separator, seed=None) -> ContextResult:
        from cac.neighborhood import select_bm25_neighbor_1

        return select_bm25_neighbor_1(item, chunks, budget, sep_tokens, separator)


class BM25AnchorPreservingContext(ContextMethod):
    name = "bm25_anchor_preserving_neighbor"

    def select(self, item, chunks, budget, sep_tokens, separator, seed=None) -> ContextResult:
        from cac.anchor_preserving import select_bm25_anchor_preserving_neighbor

        return select_bm25_anchor_preserving_neighbor(item, chunks, budget, sep_tokens, separator)


class BM25CappedNeighborContext(ContextMethod):
    name = "bm25_capped_neighbor"

    def select(self, item, chunks, budget, sep_tokens, separator, seed=None) -> ContextResult:
        from cac.capped_neighbor import select_bm25_capped_neighbor

        return select_bm25_capped_neighbor(item, chunks, budget, sep_tokens, separator)


def select_dense(
    item,
    chunks,
    doc_vectors,
    query_vector,
    budget,
    sep_tokens,
    separator,
) -> ContextResult:
    order = rank_indices(query_vector, doc_vectors)
    ranked = [chunks[i] for i in order]
    rank_of = {chunks[i].chunk_id: r for r, i in enumerate(order)}
    packed, used = pack_in_order(ranked, budget, sep_tokens)
    ordered = original_order(packed)
    result = to_result(
        ordered,
        used,
        item.get("evidence_text_ids") or [],
        separator,
        {
            "query": "question_text_only_plus_bge_instruction",
            "similarity": "cosine",
            "reordered_to_repository_order": True,
            "retrieval_ranks": [rank_of[c.chunk_id] for c in ordered],
            "n_ranked": len(ranked),
        },
    )
    return result


class DenseContext(ContextMethod):
    name = "dense"

    def select(self, item, chunks, budget, sep_tokens, separator, seed=None) -> ContextResult:
        raise RuntimeError("dense select requires precomputed embeddings; use select_dense()")


class SpanOraclePaddedContext(ContextMethod):
    name = "span_oracle_padded"

    def select(self, item, chunks, budget, sep_tokens, separator, seed=None) -> ContextResult:
        raise RuntimeError("span_oracle_padded requires CSV exclusive-offset construction via construct_padded_context()")


METHODS = {
    "gold_documents": GoldDocumentsContext,
    "long_context": LongContext,
    "truncation": TruncationContext,
    "random_context": RandomContext,
    "bm25": BM25Context,
    "bm25_neighbor": BM25NeighborContext,
    "bm25_anchor_preserving_neighbor": BM25AnchorPreservingContext,
    "bm25_capped_neighbor": BM25CappedNeighborContext,
    "dense": DenseContext,
    "span_oracle_padded": SpanOraclePaddedContext,
}


def get_context_method(name: str) -> ContextMethod:
    if name not in METHODS:
        raise ValueError(f"Unknown context method: {name}")
    return METHODS[name]()
