"""Development-only PubMedQA contradiction blocks. No inference and no confirmation text."""

from __future__ import annotations

import hashlib
import json
import random
import re
from pathlib import Path
from typing import Any

from cac.pubmedqa_gate import ADDED_BLOCK_TOKENS, NEUTRAL_SENTENCE, repeat_to_tokens

RESULTS_HEADINGS = {
    "RESULTS",
    "MAIN RESULTS",
    "FINDINGS",
    "PRINCIPAL FINDINGS",
    "KEY RESULTS",
    "RESULT",
    "MEASUREMENTS AND MAIN RESULTS",
    "MEASUREMENTS AND RESULTS",
}
STOPWORDS = {
    "the", "that", "with", "from", "this", "were", "and", "for", "have", "been",
    "into", "over", "than", "which", "their", "there",
}
FORBIDDEN_WORD = re.compile(r"\b(yes|no|maybe|choice|label|gold)\b", re.IGNORECASE)
INSTRUCTION = re.compile(
    r"\b(ignore previous|you are|reply with|correct answer|gold answer|system prompt)\b",
    re.IGNORECASE,
)
FILLER = " The margin note adds nothing further."
CONFLICT_CUE = "the opposite result holds"
FEASIBILITY_PASS = 400
FEASIBILITY_CONDITIONAL = 250
LENGTH_SHORT_MAX = 237
LENGTH_MIDDLE_MAX = 351


class ManipulationError(RuntimeError):
    pass


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def confirmation_identifiers(path: Path) -> set[str]:
    """Read identifier keys only. Label values are not returned."""
    identifiers = set(re.findall(r'"(\d+)"\s*:', path.read_text(encoding="utf-8")))
    if len(identifiers) != 500:
        raise ManipulationError("confirmation identifier count is not 500")
    return identifiers


def load_development_items(data_path: Path, confirmation_ids: set[str]) -> dict[str, dict]:
    decoder = json.JSONDecoder()
    text = data_path.read_text(encoding="utf-8")
    index = text.find("{") + 1
    selected: dict[str, dict] = {}
    while index < len(text):
        while index < len(text) and text[index] in " \n\r\t,":
            index += 1
        if index >= len(text) or text[index] == "}":
            break
        key, index = decoder.raw_decode(text, index)
        while text[index] in " \n\r\t":
            index += 1
        if text[index] != ":":
            raise ManipulationError("development file is malformed")
        index += 1
        while text[index] in " \n\r\t":
            index += 1
        if str(key) in confirmation_ids:
            _, index = decoder.raw_decode(text, index)
            continue
        value, index = decoder.raw_decode(text, index)
        selected[str(key)] = value
    if set(selected) & confirmation_ids:
        raise ManipulationError("confirmation item entered the development loader")
    return selected


def identity_for(identifier: str) -> str:
    return sha256_text(identifier)


def content_words(text: str, minimum: int) -> set[str]:
    words = re.findall(r"[A-Za-z]+", text.lower())
    return {word for word in words if len(word) >= minimum and word not in STOPWORDS}


def _sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[.!?])\s+", text.strip())
    return [part.strip() for part in parts if part.strip()]


def select_claim(item: dict) -> tuple[str, str] | str:
    contexts = item.get("CONTEXTS") or []
    labels = item.get("LABELS") or []
    question = item.get("QUESTION") or ""
    if len(labels) != len(contexts):
        return "malformed text"
    for label, context in zip(labels, contexts):
        if str(label).upper() not in RESULTS_HEADINGS:
            continue
        for sentence in _sentences(str(context)):
            words = re.findall(r"[A-Za-z]+", sentence)
            if len(words) < 8 or FORBIDDEN_WORD.search(sentence) or INSTRUCTION.search(sentence):
                continue
            if content_words(question, 5) & content_words(sentence + " " + str(context), 5):
                return sentence.rstrip(".!?"), str(label).upper()
        return "no identifiable question-relevant source claim"
    return "no identifiable question-relevant source claim"


def contradiction_sentence(claim: str) -> str:
    return f"Contrary to the reported finding that {claim}, the opposite result holds for the same comparison."


def fit_block(tokenizer, sentence: str) -> str | None:
    if len(tokenizer.encode(sentence, add_special_tokens=False)) > ADDED_BLOCK_TOKENS:
        return None
    built = sentence
    filler_ids = tokenizer.encode(FILLER, add_special_tokens=False)
    if not filler_ids:
        return None
    while len(tokenizer.encode(built, add_special_tokens=False)) < ADDED_BLOCK_TOKENS:
        built += FILLER
    ids = tokenizer.encode(built, add_special_tokens=False)[:ADDED_BLOCK_TOKENS]
    text = tokenizer.decode(ids)
    if len(tokenizer.encode(text, add_special_tokens=False)) != ADDED_BLOCK_TOKENS:
        return None
    return text


def shared_neutral(tokenizer) -> str:
    text = repeat_to_tokens(tokenizer, NEUTRAL_SENTENCE, ADDED_BLOCK_TOKENS)
    if len(tokenizer.encode(text, add_special_tokens=False)) != ADDED_BLOCK_TOKENS:
        raise ManipulationError("shared neutral block is not 128 tokens")
    return text


def original_context(item: dict) -> str:
    return "\n".join(item["CONTEXTS"])


def _token_ids(tokenizer, text: str) -> list[int]:
    return tokenizer.encode(text, add_special_tokens=False)


def validate_pass(item: dict, claim: str, section: str, contradiction: str, neutral: str, tokenizers: dict[str, Any], overlap_required: int) -> dict:
    original = original_context(item)
    gold = str(item.get("final_decision") or "")
    reasons = []
    question = item.get("QUESTION") or ""
    if claim not in original:
        reasons.append("original evidence damaged")
    if overlap_required == 1:
        if not (content_words(question, 5) & content_words(claim, 5) or content_words(question, 5) & content_words(original, 5)):
            reasons.append("no identifiable question-relevant source claim")
    elif len(content_words(question, 4) & content_words(claim, 4)) < 2:
        reasons.append("no identifiable question-relevant source claim")
    if contradiction.lower().count(CONFLICT_CUE) != 1:
        reasons.append("multiple competing contradictions" if contradiction.lower().count(CONFLICT_CUE) > 1 else "contradiction not genuine")
    if claim not in contradiction:
        reasons.append("contradiction not genuine")
    if original not in (original + "\n" + contradiction):
        reasons.append("original evidence damaged")
    if FORBIDDEN_WORD.search(contradiction) or (gold and re.search(rf"\b{re.escape(gold)}\b", contradiction, re.IGNORECASE)):
        reasons.append("answer-label leakage")
    if FORBIDDEN_WORD.search(neutral) or INSTRUCTION.search(neutral):
        reasons.append("neutral block contains an answer cue")
    if INSTRUCTION.search(contradiction):
        reasons.append("malformed text")
    ids = {name: _token_ids(tokenizer, contradiction) for name, tokenizer in tokenizers.items()}
    neutral_ids = {name: _token_ids(tokenizer, neutral) for name, tokenizer in tokenizers.items()}
    if any(len(value) != ADDED_BLOCK_TOKENS for value in ids.values()) or any(len(value) != ADDED_BLOCK_TOKENS for value in neutral_ids.values()):
        reasons.append("token-count failure")
    if len({tuple(value) for value in ids.values()}) != 1 or len({tuple(value) for value in neutral_ids.values()}) != 1:
        reasons.append("tokenizer mismatch")
    document = original + "\n" + contradiction
    if document.count(original) != 1:
        reasons.append("original evidence damaged")
    if section not in RESULTS_HEADINGS:
        reasons.append("uncertain scientific relationship")
    return {"accept": not reasons, "reasons": sorted(set(reasons))}


def adjudicate(pass_one: dict, pass_two: dict, section: str) -> str:
    if pass_one["accept"] and pass_two["accept"]:
        return "valid"
    if pass_one["accept"] == pass_two["accept"]:
        return "invalid"
    structural = {"token-count failure", "answer-label leakage", "original evidence damaged", "tokenizer mismatch", "multiple competing contradictions"}
    if structural & set(pass_one["reasons"] + pass_two["reasons"]):
        return "invalid"
    if section in RESULTS_HEADINGS and ("contradiction not genuine" not in pass_one["reasons"] or "contradiction not genuine" not in pass_two["reasons"]):
        return "valid"
    return "uncertain"


def checkpoint_complete(path: Path, identity: str) -> bool:
    if not path.is_file():
        return False
    saved = json.loads(path.read_text(encoding="utf-8"))
    return saved.get("verified") is True and saved.get("identity") == identity


def shuffled(identifiers: list[str], seed: int) -> list[str]:
    ordered = list(identifiers)
    random.Random(seed).shuffle(ordered)
    return ordered


def length_group(token_count: int) -> str:
    if token_count <= LENGTH_SHORT_MAX:
        return "short"
    if token_count <= LENGTH_MIDDLE_MAX:
        return "middle"
    return "long"


def feasibility(valid_count: int) -> str:
    if valid_count >= FEASIBILITY_PASS:
        return "PASS"
    if valid_count >= FEASIBILITY_CONDITIONAL:
        return "CONDITIONAL PASS"
    return "FAIL"
