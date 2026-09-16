from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from typing import Any, Protocol

from cac.chunking import Chunk
from cac.neighborhood import rank_bm25
from cac.prompts import DOC_SEPARATOR

GOLD_QUERY_KEYS = frozenset(
    {
        "correct_text",
        "evidence_text_ids",
        "gold_text_ids",
        "answer_locations",
        "spans",
    }
)


class Encoder(Protocol):
    def encode(self, text: str, add_special_tokens: bool = False) -> Any: ...
    def decode(self, ids: Any) -> str: ...


def _as_id_list(ids: Any) -> list[Any]:
    if hasattr(ids, "ids"):
        return list(ids.ids)
    return list(ids)


def ranking_payload(ranked: list[tuple[float, int, Chunk]]) -> list[dict[str, Any]]:
    return [
        {
            "rank": i,
            "score": float(score),
            "chunk_id": chunk.chunk_id,
            "text_id": chunk.text_id,
            "repo_index": chunk.repo_index,
            "chunk_index": chunk.chunk_index,
            "start_token": chunk.start_token,
            "end_token": chunk.end_token,
            "original_index": orig_i,
        }
        for i, (score, orig_i, chunk) in enumerate(ranked)
    ]


def ranking_sha256(ranked: list[tuple[float, int, Chunk]]) -> str:
    blob = json.dumps(ranking_payload(ranked), sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(blob).hexdigest()


def _covered_mask(n: int, intervals: list[tuple[int, int]]) -> list[bool]:
    mask = [False] * n
    for start, end in intervals:
        for i in range(max(0, start), min(n, end)):
            mask[i] = True
    return mask


def _unique_piece_text(chunk: Chunk, rel_s: int, rel_e: int, tokenizer: Encoder) -> str:
    ids = _as_id_list(tokenizer.encode(chunk.text, add_special_tokens=False))
    piece = ids[rel_s:rel_e]
    if not piece:
        return ""
    return tokenizer.decode(piece)


def unique_units_from_ranking(
    ranked: list[tuple[float, int, Chunk]],
    tokenizer: Encoder,
) -> list[dict[str, Any]]:
    """Walk one BM25 ranking and keep only uncovered source-token intervals.

    Overlapping chunk windows are not packed twice. Encounter order is rank order.
    """
    covered: dict[str, list[tuple[int, int]]] = {}
    units: list[dict[str, Any]] = []
    for rank, (score, orig_i, chunk) in enumerate(ranked):
        n = max(0, chunk.end_token - chunk.start_token)
        if n <= 0:
            continue
        local = [(s - chunk.start_token, e - chunk.start_token) for s, e in covered.get(chunk.text_id, [])]
        mask = _covered_mask(n, local)
        i = 0
        while i < n:
            if mask[i]:
                i += 1
                continue
            j = i
            while j < n and not mask[j]:
                j += 1
            piece = _unique_piece_text(chunk, i, j, tokenizer)
            if piece:
                units.append(
                    {
                        "rank": rank,
                        "score": float(score),
                        "original_index": orig_i,
                        "chunk_id": chunk.chunk_id,
                        "text_id": chunk.text_id,
                        "repo_index": chunk.repo_index,
                        "chunk_index": chunk.chunk_index,
                        "start_token": chunk.start_token + i,
                        "end_token": chunk.start_token + j,
                        "text": piece,
                    }
                )
            i = j
        covered.setdefault(chunk.text_id, []).append((chunk.start_token, chunk.end_token))
    return units


def join_unique_units(units: list[dict[str, Any]], separator: str) -> str:
    if not units:
        return ""
    out = units[0]["text"]
    prev = units[0]
    for unit in units[1:]:
        same_cont = prev["text_id"] == unit["text_id"] and prev["end_token"] == unit["start_token"]
        if same_cont:
            out = out + unit["text"]
        else:
            out = out + separator + unit["text"]
        prev = unit
    return out


def encode_document(tokenizer: Encoder, text: str) -> list[Any]:
    if not text:
        return []
    return _as_id_list(tokenizer.encode(text, add_special_tokens=False))


def token_stream_from_units(units: list[dict[str, Any]], tokenizer: Encoder, separator: str) -> list[Any]:
    if not units:
        return []
    ids: list[Any] = []
    prev: dict[str, Any] | None = None
    sep_ids = encode_document(tokenizer, separator)
    for unit in units:
        piece = encode_document(tokenizer, unit["text"])
        if prev is not None:
            same_cont = prev["text_id"] == unit["text_id"] and prev["end_token"] == unit["start_token"]
            if not same_cont:
                ids.extend(sep_ids)
        ids.extend(piece)
        prev = unit
    return ids


BM25_QUERY_EXCLUDED_FIELDS = (
    "answer_a",
    "answer_b",
    "answer_c",
    "answer_d",
    "answer_e",
    "correct_text",
    "explanation",
    "label",
    "gold_letter",
)


def bm25_query_text(item: dict[str, Any]) -> str:
    """Question stem only. Options, gold answers, explanations, and labels are excluded."""
    return item["question"]


def effective_stream_hash(*, ranking_hash: str, token_ids: list[Any]) -> str:
    payload = {"ranking_sha256": ranking_hash, "token_ids": [str(x) for x in token_ids]}
    blob = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(blob).hexdigest()


def document_field_hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def context_hash(*, ranking_hash: str, budget: int, token_ids: list[Any]) -> str:
    payload = {
        "ranking_sha256": ranking_hash,
        "document_budget": budget,
        "token_ids": [str(x) for x in token_ids],
    }
    blob = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(blob).hexdigest()


@dataclass
class NestedBudgetPack:
    budget: int
    document_text: str
    document_token_ids: list[Any]
    actual_document_tokens: int
    truncated_to_budget: bool
    empty_document_context: bool
    context_sha256: str
    ranking_sha256: str
    effective_stream_sha256: str
    document_field_sha256: str
    n_unique_units_in_stream: int
    metadata: dict[str, Any] = field(default_factory=dict)


def build_max_stream(
    item: dict[str, Any],
    chunks: list[Chunk],
    tokenizer: Encoder,
    *,
    separator: str = DOC_SEPARATOR,
) -> dict[str, Any]:
    """One question-stem ranking and one maximum unique evidence stream. Gold unused."""
    question = bm25_query_text(item)
    if not chunks:
        ranked: list[tuple[float, int, Chunk]] = []
        units = []
        max_ids: list[Any] = []
        rhash = hashlib.sha256(b"[]").hexdigest()
    else:
        ranked = rank_bm25(chunks, question)
        units = unique_units_from_ranking(ranked, tokenizer)
        max_ids = token_stream_from_units(units, tokenizer, separator)
        rhash = ranking_sha256(ranked)
    max_text = join_unique_units(units, separator)
    return {
        "ranked": ranked,
        "units": units,
        "max_text": max_text,
        "max_ids": max_ids,
        "ranking_sha256": rhash,
        "separator": separator,
    }


def pack_nested_budgets(
    item: dict[str, Any],
    chunks: list[Chunk],
    tokenizer: Encoder,
    budgets: list[int],
    *,
    separator: str = DOC_SEPARATOR,
) -> dict[int, NestedBudgetPack]:
    stream = build_max_stream(item, chunks, tokenizer, separator=separator)
    max_ids: list[Any] = stream["max_ids"]
    max_text: str = stream["max_text"]
    rhash: str = stream["ranking_sha256"]
    out: dict[int, NestedBudgetPack] = {}
    for budget in budgets:
        if budget < 0:
            raise ValueError("document budgets must be non-negative")
        if budget == 0:
            text, ids, truncated = "", [], False
        elif len(max_ids) <= budget:
            text, ids, truncated = max_text, max_ids, False
        else:
            ids = max_ids[:budget]
            text = tokenizer.decode(ids)
            truncated = True
        chash = context_hash(ranking_hash=rhash, budget=budget, token_ids=ids)
        ehash = effective_stream_hash(ranking_hash=rhash, token_ids=ids)
        out[budget] = NestedBudgetPack(
            budget=budget,
            document_text=text,
            document_token_ids=list(ids),
            actual_document_tokens=len(ids),
            truncated_to_budget=truncated,
            empty_document_context=len(ids) == 0,
            context_sha256=chash,
            ranking_sha256=rhash,
            effective_stream_sha256=ehash,
            document_field_sha256=document_field_hash(text),
            n_unique_units_in_stream=len(stream["units"]),
            metadata={
                "nested_prefix": True,
                "gold_unused": True,
                "query": "question_stem_only",
                "query_excludes": list(BM25_QUERY_EXCLUDED_FIELDS),
                "all_available_tokens": len(max_ids),
                "capped_at_budget": truncated,
                "requested_budget": budget,
                "effective_document_tokens": len(ids),
                "document_field_includes_separators_and_in_stream_metadata": True,
            },
        )
    return out


def assert_exact_nesting(packs: dict[int, NestedBudgetPack]) -> None:
    ordered = [packs[k] for k in sorted(packs)]
    for smaller, larger in zip(ordered, ordered[1:]):
        a = smaller.document_token_ids
        b = larger.document_token_ids
        if a != b[: len(a)]:
            raise AssertionError(
                f"document token sequence at budget {smaller.budget} is not a prefix of {larger.budget}"
            )
        if smaller.actual_document_tokens > larger.actual_document_tokens:
            raise AssertionError("larger budget removed tokens")


def assert_no_duplicate_source_intervals(units: list[dict[str, Any]]) -> None:
    seen: dict[str, list[tuple[int, int]]] = {}
    for unit in units:
        tid = unit["text_id"]
        start, end = unit["start_token"], unit["end_token"]
        for s, e in seen.get(tid, []):
            if max(start, s) < min(end, e):
                raise AssertionError(
                    f"duplicate source interval on {tid}: {(start, end)} overlaps {(s, e)}"
                )
        seen.setdefault(tid, []).append((start, end))
