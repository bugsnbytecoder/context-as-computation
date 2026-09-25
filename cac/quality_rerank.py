"""Quality-aware reranking on top of frozen question-stem Okapi BM25.

Features use only the question stem, visible A–E choices, and chunk text.
Gold answers, correctness, model output, and supporting-document labels are ignored.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Iterable, Sequence

from cac.bm25 import tokenize
from cac.chunking import Chunk
from cac.neighborhood import rank_bm25
from cac.nested_bm25 import Encoder, ranking_sha256, token_stream_from_units, unique_units_from_ranking
from cac.prompts import DOC_SEPARATOR

LAMBDAS: tuple[float, ...] = (0.10, 0.20, 0.30, 0.40, 0.50)
CHANGE_LOW = 0.10
CHANGE_HIGH = 0.25
HIGH_OPTION = 0.50
WEAK_STEM = 0.25
WEAK_CONTEXT = 0.25
CONTEXT_TOP_M = 5
CONCEPT_MIN_LEN = 4
VALUE_WINDOW_TOKENS = 8
SPREAD_CAP = 5
MODES = ("bm25", "lure", "competing", "dispersion", "combined")

STOPWORDS = frozenset(
    {
        "a", "an", "the", "of", "to", "and", "or", "in", "on", "for", "with", "from",
        "by", "at", "as", "is", "was", "were", "be", "been", "being", "this", "that",
        "these", "those", "it", "its", "their", "his", "her", "they", "them", "which",
        "what", "when", "where", "who", "how", "are", "do", "does", "did", "has", "have",
    }
)
COMPARISON_CUES = frozenset(
    {
        "change", "changes", "changed", "changing", "history", "historical", "compared",
        "comparison", "versus", "vs", "trend", "trends", "increase", "decrease",
        "increased", "decreased", "progression", "overtime",
    }
)
NEGATION = frozenset(
    {"no", "not", "without", "denies", "denied", "negative", "absent", "discontinued", "stopped", "none"}
)
STATUS = frozenset(
    {"stable", "improved", "worsened", "worse", "better", "acute", "chronic", "positive", "resolved", "ongoing"}
)
OPTION_KEYS = ("answer_a", "answer_b", "answer_c", "answer_d", "answer_e")
DATE_RE = re.compile(
    r"\b(?:\d{4}-\d{2}-\d{2}|\d{1,2}[/-]\d{1,2}[/-]\d{2,4}|"
    r"(?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\s+\d{1,2},?\s+\d{4})\b",
    re.IGNORECASE,
)
YEAR_RE = re.compile(r"\b(?:19|20)\d{2}\b")
NUM_RE = re.compile(
    r"\b\d+(?:\.\d+)?(?:\s*(?:mg|ml|mm|cm|kg|g|mcg|mmol|%|units?|days?|weeks?|months?|years?|hours?|hrs?))?\b",
    re.IGNORECASE,
)
TOKEN_RE = re.compile(r"[A-Za-z0-9]+")


@dataclass(frozen=True)
class ScoredChunk:
    quality: float
    bm25: float
    bm25_norm: float
    bm25_rank: int
    orig_i: int
    chunk: Chunk
    lexical_lure_penalty: float
    competing_value_penalty: float
    dispersion_penalty: float
    coverage_reward: float


def _clamp01(value: float) -> float:
    if value < 0.0:
        return 0.0
    if value > 1.0:
        return 1.0
    return value


def _round(value: float) -> float:
    return round(float(value), 12)


def _norm_bm25(scores: Sequence[float]) -> list[float]:
    if not scores:
        return []
    lo = min(scores)
    hi = max(scores)
    if hi == lo:
        fill = 1.0 if hi > 0 else 0.0
        return [fill for _ in scores]
    span = hi - lo
    return [_clamp01((s - lo) / span) for s in scores]


def _coverage(numerator: Iterable[str], denominator: Iterable[str]) -> float:
    den = set(denominator)
    if not den:
        return 0.0
    return _clamp01(len(set(numerator) & den) / len(den))


def _option_unique(stem: set[str], options: Sequence[str]) -> list[set[str]]:
    sets = [set(tokenize(opt)) for opt in options]
    counts: dict[str, int] = {}
    for toks in sets:
        for tok in toks:
            counts[tok] = counts.get(tok, 0) + 1
    out: list[set[str]] = []
    for toks in sets:
        out.append({tok for tok in toks if counts.get(tok, 0) == 1 and tok not in stem})
    return out


def _option_coverage(chunk_tokens: set[str], unique_by_option: Sequence[set[str]]) -> float:
    best = 0.0
    for uniq in unique_by_option:
        if not uniq:
            continue
        best = max(best, len(chunk_tokens & uniq) / len(uniq))
    return _clamp01(best)


def _values_near_concepts(text: str, concepts: set[str]) -> dict[str, set[str]]:
    tokens = [m.group(0).lower() for m in TOKEN_RE.finditer(text or "")]
    found: dict[str, set[str]] = {c: set() for c in concepts}
    if not tokens or not concepts:
        return {}
    raw_values: list[tuple[int, str]] = []
    for i, tok in enumerate(tokens):
        if tok in NEGATION or tok in STATUS:
            raw_values.append((i, f"status:{tok}"))
    for match in DATE_RE.finditer(text or ""):
        raw_values.append((_token_index_at(text, tokens, match.start()), f"date:{match.group(0).lower()}"))
    for match in NUM_RE.finditer(text or ""):
        raw_values.append((_token_index_at(text, tokens, match.start()), f"num:{match.group(0).lower()}"))
    concept_pos = [i for i, tok in enumerate(tokens) if tok in concepts]
    if not concept_pos:
        return {}
    out: dict[str, set[str]] = {}
    for vi, label in raw_values:
        if vi < 0:
            continue
        for ci in concept_pos:
            if abs(ci - vi) <= VALUE_WINDOW_TOKENS:
                concept = tokens[ci]
                out.setdefault(concept, set()).add(label)
    return out


def _token_index_at(text: str, tokens: list[str], char_pos: int) -> int:
    seen = 0
    for i, match in enumerate(TOKEN_RE.finditer(text or "")):
        if match.start() >= char_pos:
            return i
        seen = i
    return seen if tokens else -1


def _years(text: str) -> set[str]:
    return set(YEAR_RE.findall(text or ""))


def _is_comparison(stem_tokens: set[str]) -> bool:
    return bool(stem_tokens & COMPARISON_CUES)


def _concepts(stem_tokens: set[str]) -> set[str]:
    return {tok for tok in stem_tokens if len(tok) >= CONCEPT_MIN_LEN and tok not in STOPWORDS}


def quality_features(
    chunks: Sequence[Chunk],
    question: str,
    options: Sequence[str],
) -> list[dict[str, float]]:
    """Per-chunk features in [0, 1], indexed like ``chunks``. Gold is not an argument."""
    if len(options) != 5:
        raise ValueError("exactly five visible choices are required")
    bm25_ranked = rank_bm25(list(chunks), question)
    score_by_i = {orig_i: float(score) for score, orig_i, _chunk in bm25_ranked}
    order = [orig_i for _score, orig_i, _chunk in bm25_ranked]
    rank_of = {orig_i: rank for rank, orig_i in enumerate(order)}
    norms = _norm_bm25([score_by_i[i] for i in range(len(chunks))])
    stem = set(tokenize(question))
    unique_opts = _option_unique(stem, options)
    token_sets = [set(tokenize(chunk.text)) for chunk in chunks]
    concepts = _concepts(stem)
    comparison = _is_comparison(stem)
    stem_years = _years(question)
    time_ref = bool(stem_years or DATE_RE.search(question or ""))
    value_maps = [_values_near_concepts(chunk.text, concepts) for chunk in chunks]

    rows: list[dict[str, float]] = []
    for i, chunk in enumerate(chunks):
        better = [j for j in order if rank_of[j] < rank_of[i]]
        others = [j for j in order if j != i][:CONTEXT_TOP_M]
        context_tokens: set[str] = set()
        for j in others:
            context_tokens |= token_sets[j]
        option_cov = _option_coverage(token_sets[i], unique_opts)
        stem_cov = _coverage(token_sets[i], stem)
        if token_sets[i]:
            context_cov = _clamp01(len(token_sets[i] & context_tokens) / len(token_sets[i]))
        else:
            context_cov = 0.0
        if option_cov >= HIGH_OPTION and stem_cov <= WEAK_STEM and context_cov <= WEAK_CONTEXT:
            lure = _clamp01(option_cov * (1.0 - stem_cov) * (1.0 - context_cov))
        else:
            lure = 0.0

        if comparison:
            competing = 0.0
        else:
            established: dict[str, set[str]] = {}
            for j in better:
                for concept, vals in value_maps[j].items():
                    established.setdefault(concept, set()).update(vals)
            mine = value_maps[i]
            conflict_n = 0
            present_n = 0
            for concept, vals in mine.items():
                if not vals:
                    continue
                present_n += 1
                prior = established.get(concept) or set()
                if prior and vals.isdisjoint(prior):
                    conflict_n += 1
            value_frac = (conflict_n / present_n) if present_n else 0.0
            time_mismatch = 0.0
            if time_ref and stem_years:
                chunk_years = _years(chunk.text)
                if chunk_years and stem_years.isdisjoint(chunk_years):
                    time_mismatch = 1.0
            competing = _clamp01(max(value_frac, time_mismatch))

        prior_notes = {chunks[j].text_id for j in better}
        new_note = 0.0 if chunk.text_id in prior_notes else 1.0
        covered: set[str] = set()
        prior_tokens: set[str] = set()
        for j in better:
            covered |= token_sets[j] & stem
            prior_tokens |= token_sets[j]
        new_stem = (token_sets[i] & stem) - covered
        new_coverage = _clamp01(len(new_stem) / len(stem)) if stem else 0.0
        novel = token_sets[i] - prior_tokens
        unique_yield = _clamp01(len(novel) / len(token_sets[i])) if token_sets[i] else 0.0
        spread = _clamp01(len(prior_notes) / SPREAD_CAP)
        norm = norms[i]
        dispersion = _clamp01(
            new_note
            * (1.0 - norm)
            * (1.0 - new_coverage)
            * (1.0 - 0.5 * unique_yield)
            * (0.5 + 0.5 * spread)
        )
        rows.append(
            {
                "bm25": score_by_i[i],
                "bm25_norm": norm,
                "bm25_rank": float(rank_of[i]),
                "lexical_lure_penalty": lure,
                "competing_value_penalty": competing,
                "dispersion_penalty": dispersion,
                "coverage_reward": new_coverage,
            }
        )
    return rows


def _penalty(row: dict[str, float], mode: str) -> float:
    if mode == "bm25":
        return 0.0
    if mode == "lure":
        return row["lexical_lure_penalty"]
    if mode == "competing":
        return row["competing_value_penalty"]
    if mode == "dispersion":
        return row["dispersion_penalty"]
    if mode == "combined":
        return row["lexical_lure_penalty"] + row["competing_value_penalty"] + row["dispersion_penalty"]
    raise ValueError(f"unknown mode {mode}")


def quality_score(row: dict[str, float], *, mode: str, lam: float) -> float:
    if mode == "bm25":
        return _round(row["bm25_norm"])
    return _round(row["bm25_norm"] + row["coverage_reward"] - float(lam) * _penalty(row, mode))


def rerank(
    chunks: Sequence[Chunk],
    question: str,
    options: Sequence[str],
    *,
    mode: str = "combined",
    lam: float = 0.0,
) -> list[tuple[float, int, Chunk]]:
    """Return ``(quality_score, original_index, chunk)`` in frozen tie-break order."""
    if mode not in MODES:
        raise ValueError(f"unknown mode {mode}")
    feats = quality_features(chunks, question, options)
    scored: list[ScoredChunk] = []
    for i, chunk in enumerate(chunks):
        row = feats[i]
        scored.append(
            ScoredChunk(
                quality=quality_score(row, mode=mode, lam=lam),
                bm25=row["bm25"],
                bm25_norm=row["bm25_norm"],
                bm25_rank=int(row["bm25_rank"]),
                orig_i=i,
                chunk=chunk,
                lexical_lure_penalty=row["lexical_lure_penalty"],
                competing_value_penalty=row["competing_value_penalty"],
                dispersion_penalty=row["dispersion_penalty"],
                coverage_reward=row["coverage_reward"],
            )
        )
    scored.sort(key=lambda r: (-r.quality, r.bm25_rank, r.chunk.repo_index, r.chunk.chunk_index, r.orig_i))
    return [(r.quality, r.orig_i, r.chunk) for r in scored]


def select_lambda(median_change_by_lambda: dict[float, float]) -> float | None:
    """Smallest grid value whose median retrieval change is inside [0.10, 0.25]."""
    for lam in LAMBDAS:
        if lam not in median_change_by_lambda:
            raise ValueError(f"missing lambda {lam}")
        change = float(median_change_by_lambda[lam])
        if CHANGE_LOW <= change <= CHANGE_HIGH:
            return lam
    return None


def retrieval_change(baseline_ids: Sequence[str], reranked_ids: Sequence[str]) -> float:
    """Max of Jaccard membership distance and pairwise order distance on the intersection."""
    left = list(baseline_ids)
    right = list(reranked_ids)
    a, b = set(left), set(right)
    if not a and not b:
        membership = 0.0
    else:
        membership = 1.0 - (len(a & b) / len(a | b))
    inter = [cid for cid in left if cid in b]
    if len(inter) < 2:
        order = 0.0
    else:
        pos = {cid: i for i, cid in enumerate(right)}
        seq = [pos[cid] for cid in inter]
        inversions = 0
        pairs = 0
        for i in range(len(seq)):
            for j in range(i + 1, len(seq)):
                pairs += 1
                if seq[i] > seq[j]:
                    inversions += 1
        order = inversions / pairs if pairs else 0.0
    return _round(max(membership, order))


def pack_ranked(
    ranked: list[tuple[float, int, Chunk]],
    tokenizer: Encoder,
    budget: int,
    *,
    separator: str = DOC_SEPARATOR,
) -> dict[str, Any]:
    """Pack a frozen ranking to ``budget`` document tokens. Never pads."""
    if budget < 0:
        raise ValueError("budget must be non-negative")
    units = unique_units_from_ranking(ranked, tokenizer)
    full_ids = token_stream_from_units(units, tokenizer, separator)
    if len(full_ids) > budget:
        ids = list(full_ids[:budget])
        truncated = True
    else:
        ids = list(full_ids)
        truncated = False
    if len(ids) > budget:
        raise RuntimeError("token accounting exceeded the requested budget")
    if len(ids) < budget and truncated:
        raise RuntimeError("truncated pack is shorter than the requested budget")
    text = tokenizer.decode(ids) if ids else ""
    if budget == 0:
        text, ids, truncated = "", [], False
    chunk_ids = _chunk_ids_within_budget(units, tokenizer, budget, separator)
    return {
        "budget": budget,
        "document_text": text,
        "document_token_ids": ids,
        "requested_tokens": budget,
        "effective_tokens": len(ids),
        "truncated_to_budget": truncated,
        "padded": False,
        "ranking_sha256": ranking_sha256(ranked) if ranked else ranking_sha256([]),
        "contributing_chunk_ids": chunk_ids,
        "n_source_notes": len({u["text_id"] for u in units if u["chunk_id"] in set(chunk_ids)}),
    }


def _chunk_ids_within_budget(units: list[dict[str, Any]], tokenizer: Encoder, budget: int, separator: str) -> list[str]:
    if budget <= 0 or not units:
        return []
    from cac.nested_bm25 import encode_document

    used = 0
    prev: dict[str, Any] | None = None
    sep_ids = encode_document(tokenizer, separator)
    out: list[str] = []
    seen: set[str] = set()
    for unit in units:
        piece = encode_document(tokenizer, unit["text"])
        extra = 0
        if prev is not None:
            same = prev["text_id"] == unit["text_id"] and prev["end_token"] == unit["start_token"]
            if not same:
                extra = len(sep_ids)
        room = budget - used
        if room <= 0:
            break
        if extra >= room:
            break
        take = min(len(piece), room - extra)
        if take <= 0:
            break
        if unit["chunk_id"] not in seen:
            out.append(unit["chunk_id"])
            seen.add(unit["chunk_id"])
        used += extra + take
        prev = unit
    return out


def median(values: Sequence[float]) -> float:
    if not values:
        raise ValueError("median of empty sequence")
    ordered = sorted(float(v) for v in values)
    n = len(ordered)
    mid = n // 2
    if n % 2:
        return ordered[mid]
    return (ordered[mid - 1] + ordered[mid]) / 2.0


def assert_rerank_ignores_gold(item: dict[str, Any], chunks: Sequence[Chunk], *, lam: float) -> None:
    options = [item[k] for k in OPTION_KEYS]
    base = rerank(chunks, item["question"], options, mode="combined", lam=lam)
    poisoned = dict(item)
    poisoned["correct_text"] = "SHOULD_NOT_AFFECT_RANKING"
    poisoned["evidence_text_ids"] = ["gold-doc"]
    poisoned["explanation"] = "hidden gold explanation"
    again = rerank(chunks, poisoned["question"], options, mode="combined", lam=lam)
    if [c.chunk_id for _s, _i, c in base] != [c.chunk_id for _s, _i, c in again]:
        raise RuntimeError("reranking changed when gold fields changed")
