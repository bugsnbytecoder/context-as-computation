from __future__ import annotations

from typing import Any, Protocol

from cac.intervals import CharInterval, overlap_length


class OffsetTokenizer(Protocol):
    def offset_mapping(self, text: str) -> list[tuple[int, int]]: ...


class WhitespaceOffsetTokenizer:
    """Word tokenizer with character offsets for tests."""

    def encode(self, text: str, add_special_tokens: bool = False):
        return text.split() if text else []

    def decode(self, ids) -> str:
        return " ".join(str(x) for x in ids)

    def offset_mapping(self, text: str) -> list[tuple[int, int]]:
        spans: list[tuple[int, int]] = []
        i = 0
        for word in text.split():
            j = text.find(word, i)
            if j < 0:
                j = i
            spans.append((j, j + len(word)))
            i = j + len(word)
        return spans


class HuggingFaceOffsetTokenizer:
    def __init__(self, tokenizer: Any):
        self.tokenizer = tokenizer

    def encode(self, text: str, add_special_tokens: bool = False):
        ids = self.tokenizer.encode(text, add_special_tokens=add_special_tokens)
        if hasattr(ids, "ids"):
            return list(ids.ids)
        return list(ids)

    def decode(self, ids) -> str:
        return self.tokenizer.decode(ids)

    def offset_mapping(self, text: str) -> list[tuple[int, int]]:
        tok = self.tokenizer
        if hasattr(tok, "__call__"):
            try:
                out = tok(text, add_special_tokens=False, return_offsets_mapping=True)
                mapping = out["offset_mapping"]
                return [(int(a), int(b)) for a, b in mapping]
            except Exception:
                pass
        ids = self.encode(text, add_special_tokens=False)
        spans: list[tuple[int, int]] = []
        for i in range(len(ids)):
            prefix = self.decode(ids[: i + 1])
            prev = self.decode(ids[:i]) if i else ""
            spans.append((len(prev), len(prefix)))
        return spans


def token_span_to_chars(mapping: list[tuple[int, int]], start_token: int, end_token: int) -> tuple[int, int]:
    piece = mapping[start_token:end_token]
    if not piece:
        return (0, 0)
    return piece[0][0], piece[-1][1]


def char_span_to_tokens(mapping: list[tuple[int, int]], start: int, end: int) -> tuple[int, int]:
    if not mapping:
        return (0, 0)
    t0 = next((i for i, (a, b) in enumerate(mapping) if b > start), 0)
    t1 = len(mapping)
    for i, (a, b) in enumerate(mapping):
        if a < end:
            t1 = i + 1
    return t0, t1


def pad_token_span(
    mapping: list[tuple[int, int]],
    start_char: int,
    end_char: int,
    pad_tokens: int,
) -> tuple[int, int, int, int]:
    t0, t1 = char_span_to_tokens(mapping, start_char, end_char)
    t0p = max(0, t0 - pad_tokens)
    t1p = min(len(mapping), t1 + pad_tokens)
    c0, c1 = token_span_to_chars(mapping, t0p, t1p)
    return t0p, t1p, c0, c1
