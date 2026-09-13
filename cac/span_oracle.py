from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from cac.intervals import CharInterval, merge_intervals
from cac.offsets import char_span_to_tokens, pad_token_span, token_span_to_chars
from cac.prompts import DOC_SEPARATOR, PROMPT_ID, build_messages


@dataclass
class SpanOracleConstruction:
    item_id: str
    documents: str
    n_source_docs: int
    merged_before_pad: int
    merged_after_pad: int
    pad_tokens: int
    context_char_count: int
    interval_token_counts: list[int] = field(default_factory=list)
    prompt_tokens: int | None = None
    over_context_limit: bool = False
    warnings: list[str] = field(default_factory=list)


def construct_padded_context(
    *,
    item: dict[str, Any],
    texts: dict[str, str],
    text_ids_ordered: list[str],
    merged: list[CharInterval],
    offset_maps: dict[str, list[tuple[int, int]]],
    pad_tokens: int = 64,
) -> tuple[str, SpanOracleConstruction]:
    padded: list[CharInterval] = []
    token_counts: list[int] = []
    for iv in merged:
        mapping = offset_maps[iv.text_id]
        t0, t1, c0, c1 = pad_token_span(mapping, iv.start, iv.end, pad_tokens)
        token_counts.append(max(0, t1 - t0))
        padded.append(CharInterval(iv.text_id, c0, c1, source="padded"))
    padded = merge_intervals(padded)
    pieces: list[str] = []
    for tid in text_ids_ordered:
        segs = [p for p in padded if p.text_id == tid]
        if not segs:
            continue
        text = texts[tid]
        parts = [text[p.start : p.end] for p in segs]
        pieces.append("".join(parts) if _contiguous(segs) else DOC_SEPARATOR.join(parts))
    documents = DOC_SEPARATOR.join(pieces)
    rec = SpanOracleConstruction(
        item_id=item["item_id"],
        documents=documents,
        n_source_docs=len(pieces),
        merged_before_pad=len(merged),
        merged_after_pad=len(padded),
        pad_tokens=pad_tokens,
        context_char_count=len(documents),
        interval_token_counts=token_counts,
    )
    return documents, rec


def _contiguous(segs: list[CharInterval]) -> bool:
    xs = sorted(segs, key=lambda s: s.start)
    return all(xs[i].start <= xs[i - 1].end for i in range(1, len(xs)))


def count_prompt_tokens(tokenizer: Any, item: dict[str, Any], documents: str) -> int:
    messages = build_messages(item, documents, PROMPT_ID)
    if hasattr(tokenizer, "apply_chat_template"):
        prompt = tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
        ids = tokenizer.encode(prompt, add_special_tokens=False)
        if hasattr(ids, "ids"):
            ids = list(ids.ids)
        return len(list(ids))
    text = "\n".join(m["content"] for m in messages)
    ids = tokenizer.encode(text, add_special_tokens=False)
    return len(list(ids))


def validate_prompt_length(n_tokens: int, limit: int) -> bool:
    return n_tokens <= limit
