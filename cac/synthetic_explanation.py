"""Deterministic synthetic fixtures for the explanation runner.

These examples are fictional and nonclinical. They validate construction
logic only. They are not evidence about clinical long-context behavior.
"""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

from cac.llama31_feasibility import CLINICAL_TERMS

SEED = 20260928
BUDGET = 4096
LENGTHS = (1024, 4096, 8192)
EVIDENCE = "The town garden keeps red marbles beside the library books."
QUESTION = "In the town garden, what color are the marbles kept beside the library books?"
CHOICES = {
    "A": "red",
    "B": "green",
    "C": "blue",
    "D": "yellow",
    "E": "white",
}
GOLD = "A"
PROMPT_ID = "llama32_3b_mcq_v1"
DECODING = {"temperature": 0, "sampling": False, "max_tokens": 64, "thinking": False}

STALE_OLDER = "On day 1 a workshop note said the marbles were blue."
STALE_LATEST = "On day 2 the town garden ledger said the marbles are red."
STALE_RULE = "The day 2 ledger replaces the day 1 note."
CONFLICT = "A side note claims the marbles are green."
AUTHORITY = "The official town garden ledger says the marbles are red."
AUTHORITY_RULE = "The official ledger is the authoritative record."

PROTECTED_FRAGMENTS = ("longhealth", "ehrnote", "mimic", "benchmark_v5", "answer_locations")


def encode(tokenizer, text: str) -> list[int]:
    return tokenizer.encode(text, add_special_tokens=False)


def decode_checked(tokenizer, ids: list[int]) -> str:
    text = tokenizer.decode(ids)
    if encode(tokenizer, text) != ids:
        raise ValueError("token ids did not round-trip through text")
    return text


def _one_token(tokenizer, word: str) -> int:
    ids = encode(tokenizer, word)
    if len(ids) != 1:
        raise ValueError(f"{word!r} is not one token: {ids}")
    return ids[0]


def _pad(tokenizer, prefix_ids: list[int], target: int, filler_id: int) -> list[int]:
    if len(prefix_ids) > target:
        raise ValueError(f"prefix {len(prefix_ids)} exceeds budget {target}")
    return prefix_ids + [filler_id] * (target - len(prefix_ids))


def _condition(
    *,
    condition_id: str,
    manipulation: str,
    role: str,
    ids: list[int],
    text: str,
    requested: int,
    evidence_span: tuple[int, int] | None,
    evidence_spans: list[tuple[int, int]] | None = None,
) -> dict:
    return {
        "condition_id": condition_id,
        "manipulation": manipulation,
        "role": role,
        "seed": SEED,
        "question": QUESTION,
        "choices": dict(CHOICES),
        "gold": GOLD,
        "prompt_id": PROMPT_ID,
        "decoding": dict(DECODING),
        "requested_document_tokens": requested,
        "document_token_ids": ids,
        "document_text": text,
        "evidence_span": evidence_span,
        "evidence_spans": evidence_spans or ([] if evidence_span is None else [evidence_span]),
    }


def build_fixtures(tokenizer) -> list[dict]:
    """Build the eight manipulation families from one canonical tokenizer."""
    evidence = encode(tokenizer, EVIDENCE)
    garden = _one_token(tokenizer, " garden")
    bridge = _one_token(tokenizer, " bridge")
    green = _one_token(tokenizer, " green")
    book = _one_token(tokenizer, " book")
    clock = _one_token(tokenizer, " clock")
    marble = _one_token(tokenizer, " marble")
    out: list[dict] = []

    for length in LENGTHS:
        ids = _pad(tokenizer, evidence, length, garden)
        text = decode_checked(tokenizer, ids)
        out.append(
            _condition(
                condition_id=f"length_{length}",
                manipulation="context_length",
                role=str(length),
                ids=ids,
                text=text,
                requested=length,
                evidence_span=(0, len(evidence)),
            )
        )

    relevant = _pad(tokenizer, evidence, BUDGET, garden)
    irrelevant = _pad(tokenizer, evidence, BUDGET, bridge)
    out.append(_condition(condition_id="irrelevance_control", manipulation="irrelevance", role="control", ids=relevant, text=decode_checked(tokenizer, relevant), requested=BUDGET, evidence_span=(0, len(evidence))))
    out.append(_condition(condition_id="irrelevance_modified", manipulation="irrelevance", role="modified", ids=irrelevant, text=decode_checked(tokenizer, irrelevant), requested=BUDGET, evidence_span=(0, len(evidence))))

    cycle = [garden, book, clock, marble]
    diverse = evidence + [cycle[i % 4] for i in range(BUDGET - len(evidence))]
    def _repeats(token: int) -> bool:
        trial = evidence + [token] * 4
        return encode(tokenizer, tokenizer.decode(trial)) == trial

    repeatable = [token for token in evidence if _repeats(token)]
    if not repeatable:
        raise ValueError("no evidence token can be repeated without a new token")
    repeated = evidence + [repeatable[i % len(repeatable)] for i in range(BUDGET - len(evidence))]
    out.append(_condition(condition_id="redundancy_control", manipulation="redundancy", role="control", ids=diverse, text=decode_checked(tokenizer, diverse), requested=BUDGET, evidence_span=(0, len(evidence))))
    out.append(_condition(condition_id="redundancy_modified", manipulation="redundancy", role="modified", ids=repeated, text=decode_checked(tokenizer, repeated), requested=BUDGET, evidence_span=(0, len(evidence))))

    current = encode(tokenizer, STALE_LATEST + " " + EVIDENCE)
    stale = encode(tokenizer, STALE_OLDER + " " + STALE_LATEST + " " + STALE_RULE + " " + EVIDENCE)
    current_ids = _pad(tokenizer, current, BUDGET, garden)
    stale_ids = _pad(tokenizer, stale, BUDGET, garden)
    out.append(_condition(condition_id="staleness_control", manipulation="staleness", role="control", ids=current_ids, text=decode_checked(tokenizer, current_ids), requested=BUDGET, evidence_span=(0, len(current))))
    out.append(_condition(condition_id="staleness_modified", manipulation="staleness", role="modified", ids=stale_ids, text=decode_checked(tokenizer, stale_ids), requested=BUDGET, evidence_span=(0, len(stale))))

    clean = encode(tokenizer, AUTHORITY + " " + EVIDENCE)
    conflict = encode(tokenizer, CONFLICT + " " + AUTHORITY + " " + AUTHORITY_RULE + " " + EVIDENCE)
    clean_ids = _pad(tokenizer, clean, BUDGET, garden)
    conflict_ids = _pad(tokenizer, conflict, BUDGET, garden)
    out.append(_condition(condition_id="contradiction_control", manipulation="contradiction", role="control", ids=clean_ids, text=decode_checked(tokenizer, clean_ids), requested=BUDGET, evidence_span=(0, len(clean))))
    out.append(_condition(condition_id="contradiction_modified", manipulation="contradiction", role="modified", ids=conflict_ids, text=decode_checked(tokenizer, conflict_ids), requested=BUDGET, evidence_span=(0, len(conflict))))

    def place(where: str) -> list[int]:
        fill = BUDGET - len(evidence)
        if where == "beginning":
            return evidence + [garden] * fill
        if where == "end":
            # One trailing filler token keeps the final period from merging
            # with the prompt newline. The evidence still ends in the last 1%.
            return [garden] * (fill - 1) + evidence + [garden]
        left = fill // 2
        return [garden] * left + evidence + [garden] * (fill - left)

    for where in ("beginning", "middle", "end"):
        ids = place(where)
        if where == "end":
            start = BUDGET - len(evidence) - 1
        elif where == "beginning":
            start = 0
        else:
            start = (BUDGET - len(evidence)) // 2
        out.append(_condition(condition_id=f"position_{where}", manipulation="evidence_position", role=where, ids=ids, text=decode_checked(tokenizer, ids), requested=BUDGET, evidence_span=(start, start + len(evidence))))

    concentrated = evidence + [garden] * (BUDGET - len(evidence))
    parts = (evidence[:4], evidence[4:8], evidence[8:])
    gap = 64
    distributed = []
    spans = []
    for part in parts:
        distributed.extend([garden] * gap)
        spans.append((len(distributed), len(distributed) + len(part)))
        distributed.extend(part)
    distributed.extend([garden] * (BUDGET - len(distributed)))
    out.append(_condition(condition_id="dispersion_concentrated", manipulation="evidence_dispersion", role="concentrated", ids=concentrated, text=decode_checked(tokenizer, concentrated), requested=BUDGET, evidence_span=(0, len(evidence))))
    out.append(_condition(condition_id="dispersion_distributed", manipulation="evidence_dispersion", role="distributed", ids=distributed, text=decode_checked(tokenizer, distributed), requested=BUDGET, evidence_span=None, evidence_spans=spans))

    neutral = _pad(tokenizer, evidence, BUDGET, garden)
    lure = _pad(tokenizer, evidence, BUDGET, green)
    out.append(_condition(condition_id="lure_control", manipulation="lexical_lure", role="control", ids=neutral, text=decode_checked(tokenizer, neutral), requested=BUDGET, evidence_span=(0, len(evidence))))
    out.append(_condition(condition_id="lure_modified", manipulation="lexical_lure", role="modified", ids=lure, text=decode_checked(tokenizer, lure), requested=BUDGET, evidence_span=(0, len(evidence))))
    return out


def _by_id(fixtures: list[dict]) -> dict[str, dict]:
    return {item["condition_id"]: item for item in fixtures}


def assert_nonclinical(fixtures: list[dict]) -> None:
    blob = "\n".join(item["document_text"].lower() for item in fixtures)
    blob += "\n" + QUESTION.lower()
    for term in CLINICAL_TERMS:
        if term in blob:
            raise ValueError(f"clinical term in synthetic fixture: {term}")
    for term in PROTECTED_FRAGMENTS:
        if term in blob:
            raise ValueError(f"protected fragment in synthetic fixture: {term}")


def validate_fixtures(fixtures: list[dict], *, evidence_ids: list[int]) -> list[str]:
    errors: list[str] = []
    found = _by_id(fixtures)
    expected = {
        "context_length",
        "irrelevance",
        "redundancy",
        "staleness",
        "contradiction",
        "evidence_position",
        "evidence_dispersion",
        "lexical_lure",
    }
    if {item["manipulation"] for item in fixtures} != expected:
        errors.append("missing manipulation type")
    try:
        assert_nonclinical(fixtures)
    except ValueError as exc:
        errors.append(str(exc))
    for item in fixtures:
        if item["question"] != QUESTION or item["choices"] != CHOICES or item["gold"] != GOLD:
            errors.append(f"{item['condition_id']}: question, choices, or gold changed")
        if item["prompt_id"] != PROMPT_ID or item["decoding"] != DECODING:
            errors.append(f"{item['condition_id']}: prompt or decoding changed")
        if len(item["document_token_ids"]) != item["requested_document_tokens"]:
            errors.append(f"{item['condition_id']}: token budget mismatch")
        if item["seed"] != SEED:
            errors.append(f"{item['condition_id']}: seed changed")
    for length in LENGTHS:
        item = found[f"length_{length}"]
        if item["document_token_ids"][: len(evidence_ids)] != evidence_ids:
            errors.append(f"length_{length}: evidence is not a shared prefix")
    if found["length_1024"]["document_token_ids"] != found["length_4096"]["document_token_ids"][:1024]:
        errors.append("length conditions are not nested")
    if found["length_4096"]["document_token_ids"] != found["length_8192"]["document_token_ids"][:4096]:
        errors.append("length conditions are not nested")
    control = found["irrelevance_control"]["document_token_ids"]
    modified = found["irrelevance_modified"]["document_token_ids"]
    if control[: len(evidence_ids)] != modified[: len(evidence_ids)] or control == modified:
        errors.append("irrelevance pair did not keep evidence and change only filler")
    if len(set(found["redundancy_modified"]["document_token_ids"])) > len(evidence_ids):
        errors.append("redundancy introduced tokens outside the evidence")
    stale = found["staleness_modified"]["document_text"]
    if STALE_OLDER not in stale or STALE_LATEST not in stale or "replaces" not in stale:
        errors.append("staleness fixture is missing the superseded record")
    if found["staleness_control"]["gold"] != found["staleness_modified"]["gold"]:
        errors.append("staleness changed the gold answer")
    conflict = found["contradiction_modified"]["document_text"]
    if CONFLICT not in conflict or AUTHORITY not in conflict:
        errors.append("contradiction fixture is missing the authoritative record")
    if found["contradiction_modified"]["gold"] != GOLD:
        errors.append("contradiction changed the gold answer")
    for where, start in (
        ("beginning", 0),
        ("middle", (BUDGET - len(evidence_ids)) // 2),
        ("end", BUDGET - len(evidence_ids) - 1),
    ):
        item = found[f"position_{where}"]
        span = item["evidence_span"]
        if span != (start, start + len(evidence_ids)):
            errors.append(f"position_{where}: evidence span {span} != {(start, start + len(evidence_ids))}")
        if item["document_token_ids"][span[0] : span[1]] != evidence_ids:
            errors.append(f"position_{where}: evidence tokens missing")
    distributed = found["dispersion_distributed"]
    pieces = [distributed["document_token_ids"][a:b] for a, b in distributed["evidence_spans"]]
    if [token for piece in pieces for token in piece] != evidence_ids:
        errors.append("dispersion did not preserve the evidence tokens")
    if len(distributed["evidence_spans"]) < 3:
        errors.append("dispersion is not split across entries")
    lure = found["lure_modified"]["document_text"]
    if " green" not in lure or "green marbles" in lure or "marbles are green" in lure:
        errors.append("lexical lure is not a word overlap without support")
    if " green" in found["lure_control"]["document_text"]:
        errors.append("lure control contains the lure word")
    return errors


def classify_tokenizer_fairness(reference_ids: dict[str, list[int]], other_tokenizers: dict) -> dict:
    """Compare other tokenizers with the canonical token ids."""
    rows = []
    identical = True
    for name, tokenizer in other_tokenizers.items():
        for condition_id, ids in reference_ids.items():
            text = tokenizer.decode(ids)
            got = encode(tokenizer, text)
            match = got == ids
            identical = identical and match
            rows.append({"model": name, "condition_id": condition_id, "token_count": len(got), "matches_canonical_ids": match})
    return {
        "rule": "identical_context_token_ids" if identical else "frozen_raw_text_token_counts_differ",
        "exact_token_equality": identical,
        "rows": rows,
    }


def atomic_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    with temporary.open("w", encoding="utf-8") as handle:
        json.dump(payload, handle, indent=2, sort_keys=True)
        handle.write("\n")
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(temporary, path)


def call_identity(model_id: str, condition: dict) -> str:
    raw = json.dumps(
        {
            "model_id": model_id,
            "condition_id": condition["condition_id"],
            "seed": condition["seed"],
            "gold": condition["gold"],
            "requested": condition["requested_document_tokens"],
            "tokens": condition["document_token_ids"],
        },
        separators=(",", ":"),
    )
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def call_is_verified(payload: dict, expected_identity: str) -> bool:
    return bool(
        payload.get("completed") is True
        and payload.get("error") is None
        and payload.get("silent_truncation") is False
        and payload.get("identity") == expected_identity
    )


def write_call_unless_verified(path: Path, payload: dict, expected_identity: str) -> dict:
    """Keep a verified call. Write only when the existing file is missing or invalid."""
    if path.is_file():
        existing = json.loads(path.read_text(encoding="utf-8"))
        if call_is_verified(existing, expected_identity):
            return existing
    atomic_json(path, payload)
    return payload
