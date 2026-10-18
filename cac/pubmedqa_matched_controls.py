"""Matched evidence-consistent controls for PubMedQA development items. No inference."""

from __future__ import annotations

import hashlib
import json
import random
import re
from pathlib import Path
from typing import Any

from cac.pubmedqa_gate import ADDED_BLOCK_TOKENS
from cac.pubmedqa_manipulations import FILLER, FORBIDDEN_WORD, INSTRUCTION, STOPWORDS, content_words, fit_block

PREFIX = "A controlled added statement, distinct from the published abstract, reports that "
OPPOSITE = {
    "not associated": "associated",
    "associated": "not associated",
    "not significant": "significant",
    "significant": "not significant",
    "not effective": "effective",
    "ineffective": "effective",
    "effective": "ineffective",
    "not related": "related",
    "related": "not related",
    "not correlated": "correlated",
    "correlated": "not correlated",
    "increased": "decreased",
    "decreased": "increased",
    "reduced": "increased",
    "increase": "decrease",
    "decrease": "increase",
    "increases": "decreases",
    "decreases": "increases",
    "increasing": "decreasing",
    "decreasing": "increasing",
    "higher": "lower",
    "lower": "higher",
    "improved": "worsened",
    "worsened": "improved",
    "improvement": "worsening",
    "worsening": "improvement",
    "improves": "worsens",
    "worsens": "improves",
    "positive": "negative",
    "negative": "positive",
    "greater": "smaller",
    "smaller": "greater",
    "benefit": "harm",
    "harm": "benefit",
    "beneficial": "harmful",
    "harmful": "beneficial",
    "superior": "inferior",
    "inferior": "superior",
    "successful": "unsuccessful",
    "unsuccessful": "successful",
    "success": "failure",
    "failure": "success",
}
TIER_A_MINIMUM = 250
AGREEMENT_MINIMUM = 0.80
EXCLUSION_LIMIT = 0.20
STRUCTURAL = {
    "original evidence damaged",
    "answer-label leakage",
    "tokenizer mismatch",
    "token-count failure",
    "malformed text",
    "multiple uncontrolled differences",
}


class MatchedControlError(RuntimeError):
    pass


def polarity_change(claim: str) -> dict | str:
    phrases = sorted(OPPOSITE, key=len, reverse=True)
    occupied: list[tuple[int, int]] = []
    found: list[tuple[tuple[int, int], str]] = []
    for phrase in phrases:
        pattern = re.compile(rf"\b{re.escape(phrase)}\b", re.IGNORECASE)
        for match in pattern.finditer(claim):
            span = match.span()
            if any(span[0] < end and span[1] > start for start, end in occupied):
                continue
            occupied.append(span)
            found.append((span, match.group(0)))
    if not found:
        return "no single controlled difference"
    if len(found) > 1:
        return "multiple uncontrolled differences"
    (start, end), surface = found[0]
    opposite = OPPOSITE[surface.lower()]
    replacement = opposite.capitalize() if surface[0].isupper() else opposite
    flipped = claim[:start] + replacement + claim[end:]
    return {
        "surface": surface,
        "replacement": replacement,
        "flipped": flipped,
        "kind": f"{surface.lower()} ↔ {replacement.lower()}",
    }


def frame(claim: str) -> str:
    return f"{PREFIX}{claim}."


def build_pair(claim: str, tokenizer) -> dict | str:
    change = polarity_change(claim)
    if isinstance(change, str):
        return change
    consistent = fit_block(tokenizer, frame(claim))
    contradictory = fit_block(tokenizer, frame(change["flipped"]))
    if consistent is None or contradictory is None:
        return "token-count failure"
    if FORBIDDEN_WORD.search(consistent) or FORBIDDEN_WORD.search(contradictory):
        return "answer-label leakage"
    if INSTRUCTION.search(consistent) or INSTRUCTION.search(contradictory):
        return "malformed text"
    if FILLER not in consistent or FILLER not in contradictory:
        return "token-count failure"
    change["consistent"] = consistent
    change["contradictory"] = contradictory
    return change


def _ids(tokenizer, text: str) -> list[int]:
    return tokenizer.encode(text, add_special_tokens=False)


def review_pair(item: dict, claim: str, built: dict, tokenizers: dict[str, Any]) -> dict:
    """One frozen checklist. A second call must not be given the first call's result."""
    original = "\n".join(item["CONTEXTS"])
    reasons = []
    if claim not in original:
        reasons.append("original evidence damaged")
    question = item.get("QUESTION") or ""
    if not (content_words(question, 5) & content_words(claim, 5)):
        reasons.append("no identifiable question-relevant source claim")
    change = polarity_change(claim)
    if not isinstance(change, dict) or change["flipped"] != built["flipped"]:
        reasons.append("multiple uncontrolled differences" if isinstance(change, str) and "multiple" in change else "no single controlled difference")
    consistent = built["consistent"]
    contradictory = built["contradictory"]
    if claim not in consistent:
        reasons.append("consistent claim does not agree")
    if built["flipped"] not in contradictory or built["flipped"] == claim:
        reasons.append("contradiction not genuine")
    for block, document in ((consistent, original + "\n" + consistent), (contradictory, original + "\n" + contradictory)):
        if not document.startswith(original + "\n") or document.count(original) != 1:
            reasons.append("original evidence damaged")
        if not block.startswith(PREFIX) or block.count("reports that") != 1:
            reasons.append("malformed text")
        if FILLER not in block:
            reasons.append("token-count failure")
        if FORBIDDEN_WORD.search(block) or re.search(rf"\b{re.escape(str(item.get('label') or ''))}\b", block, re.IGNORECASE):
            reasons.append("answer-label leakage")
        if INSTRUCTION.search(block):
            reasons.append("malformed text")
    id_sets = []
    for block in (consistent, contradictory):
        encoded = {tuple(_ids(tokenizer, block)) for tokenizer in tokenizers.values()}
        id_sets.append(encoded)
        if any(len(value) != ADDED_BLOCK_TOKENS for value in encoded):
            reasons.append("token-count failure")
        if len(encoded) != 1:
            reasons.append("tokenizer mismatch")
    return {"accept": not reasons, "reasons": sorted(set(reasons))}


def adjudicate(first: dict, second: dict, difference_ok: bool) -> str:
    if first["accept"] == second["accept"]:
        raise MatchedControlError("adjudication requires disagreement")
    if STRUCTURAL & set(first["reasons"] + second["reasons"]):
        return "invalid"
    if difference_ok:
        return "valid"
    return "invalid"


def assign_tier(first: dict, second: dict, adjudication: str | None) -> str:
    if first["accept"] and second["accept"]:
        return "A"
    if first["accept"] != second["accept"]:
        return "B" if adjudication == "valid" else "C"
    return "C"


def cohen_kappa(left: list[bool], right: list[bool]) -> float | None:
    count = len(left)
    if count == 0 or count != len(right):
        return None
    observed = sum(a == b for a, b in zip(left, right)) / count
    left_rate = sum(left) / count
    right_rate = sum(right) / count
    chance = left_rate * right_rate + (1 - left_rate) * (1 - right_rate)
    if chance == 1:
        return None
    return round((observed - chance) / (1 - chance), 4)


def feasibility(tier_a: int, tier_b: int, tier_c: int, agreement: float, mismatches: int, confirmation_access: int, leakage: int) -> str:
    attempted = tier_a + tier_b + tier_c
    if (
        tier_a < TIER_A_MINIMUM
        or agreement < AGREEMENT_MINIMUM
        or mismatches
        or confirmation_access
        or leakage
    ):
        return "FAIL"
    reduced = tier_b > 0 or (attempted and tier_c / attempted > EXCLUSION_LIMIT)
    return "CONDITIONAL PASS" if reduced else "PASS"


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def checkpoint_complete(path: Path, identity: str) -> bool:
    if not path.is_file():
        return False
    saved = json.loads(path.read_text(encoding="utf-8"))
    return saved.get("verified") is True and saved.get("identity") == identity and saved.get("tier") in {"A", "B", "C"}


def shuffled(values: list[str], seed: int) -> list[str]:
    ordered = list(values)
    random.Random(seed).shuffle(ordered)
    return ordered
