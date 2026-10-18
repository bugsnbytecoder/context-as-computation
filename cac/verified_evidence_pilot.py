"""Controlled explanation pilot on the frozen usable-evidence subset.

The builder keeps verified evidence tokens intact and fills a fixed budget
with caller-supplied same-record windows. It does not read a dataset.
"""

from __future__ import annotations

import hashlib
import json
from collections import Counter
from math import comb

BUDGET = 4096
PILOT_SEED = 20260929
PROTOCOL_ID = "verified_evidence_explanation_pilot_v1"
FROZEN_CARD_IDS = (
    "C02",
    "C03",
    "C04",
    "C13",
    "C16",
    "C19",
    "C25",
    "C28",
    "C29",
    "C32",
    "C33",
    "C35",
    "C37",
    "C39",
    "C40",
    "C41",
    "C42",
    "C45",
    "C47",
    "C49",
)
CONDITIONS = (
    "evidence_focused_control",
    "irrelevance",
    "redundancy",
    "position_late",
    "dispersion",
    "lexical_lure",
)
BLOCKED_FAMILIES = ("staleness", "contradiction")
TIMING_MANIPULATION = "position_late"
TIMING_WARMUPS = 1
TIMING_REPEATS = 2


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def identity_sha256(card_ids: list[str] | tuple[str, ...]) -> str:
    return _sha("\n".join(sorted(card_ids)))


def select_usable(annotations: dict) -> list[str]:
    chosen = []
    for card_id, row in annotations.items():
        if (
            row.get("candidate_evidence_sufficient") == "yes"
            and row.get("evidence_complete") == "complete"
            and row.get("span_boundary_quality") == "good"
        ):
            chosen.append(card_id)
    return sorted(chosen)


def assert_frozen_identity(annotations: dict) -> str:
    chosen = tuple(select_usable(annotations))
    if chosen != FROZEN_CARD_IDS:
        raise RuntimeError("frozen 20-card identity cannot be reconstructed")
    if len(chosen) != 20 or len(set(chosen)) != 20:
        raise RuntimeError("frozen subset is not 20 unique cards")
    return identity_sha256(chosen)


def roundtrip(tokenizer, ids: list[int]) -> bool:
    if not ids:
        return False
    return tokenizer.encode(tokenizer.decode(ids), add_special_tokens=False) == ids


def _append(tokenizer, ids: list[int], piece: list[int]) -> list[int] | None:
    trial = ids + piece
    if roundtrip(tokenizer, trial):
        return trial
    return None


def content_words(text: str) -> set[str]:
    words = []
    current = []
    for char in text.lower():
        if char.isalnum():
            current.append(char)
        else:
            if len(current) >= 4:
                words.append("".join(current))
            current = []
    if len(current) >= 4:
        words.append("".join(current))
    return set(words)


def overlap_count(text: str, vocab: set[str]) -> int:
    return len(content_words(text) & vocab)


def windows_from_record(tokenizer, token_ids: list[int], evidence_indexes: set[int], *, window_size: int = 48) -> list[dict]:
    """Contiguous non-evidence slices that encode back to the same ids."""
    windows = []
    index = 0
    total = len(token_ids)
    while index < total:
        if index in evidence_indexes:
            index += 1
            continue
        end = index
        while end < total and end not in evidence_indexes and end - index < window_size:
            end += 1
        piece = token_ids[index:end]
        if roundtrip(tokenizer, piece):
            windows.append({"token_ids": piece, "start": index, "text": tokenizer.decode(piece)})
        else:
            for token_index in range(index, end):
                single = token_ids[token_index : token_index + 1]
                if roundtrip(tokenizer, single):
                    windows.append({"token_ids": single, "start": token_index, "text": tokenizer.decode(single)})
        index = end
    return windows


def _fill(tokenizer, evidence: list[int], windows: list[dict], *, budget: int, order) -> list[int] | None:
    ids = list(evidence)
    if not roundtrip(tokenizer, ids):
        return None
    for window in sorted(windows, key=order):
        if len(ids) >= budget:
            break
        piece = list(window["token_ids"][: budget - len(ids)])
        while piece:
            trial = _append(tokenizer, ids, piece)
            if trial is not None:
                ids = trial
                break
            piece = piece[:-1]
    if len(ids) != budget or not roundtrip(tokenizer, ids):
        return None
    return ids


def evidence_prefix_ok(ids: list[int], evidence: list[int]) -> bool:
    return ids[: len(evidence)] == evidence


def _control_windows(windows: list[dict]) -> list[dict]:
    return [window for window in windows if not window.get("contains_wrong_choice")]


def build_control(tokenizer, evidence: list[int], windows: list[dict], *, budget: int = BUDGET) -> list[int] | None:
    usable = _control_windows(windows)
    if sum(len(window["token_ids"]) for window in usable) < budget - len(evidence):
        usable = list(windows)
    return _fill(
        tokenizer,
        evidence,
        usable,
        budget=budget,
        order=lambda window: (window.get("wrong_choice_overlap", 0), window.get("question_overlap", 0), window["start"]),
    )


def build_irrelevance(tokenizer, evidence: list[int], windows: list[dict], control: list[int], *, budget: int = BUDGET) -> list[int] | None:
    usable = [window for window in windows if window.get("question_overlap", 0) == 0 and not window.get("contains_wrong_choice")]
    built = _fill(tokenizer, evidence, usable, budget=budget, order=lambda window: (-window["start"], window.get("wrong_choice_overlap", 0)))
    if built is None or built == control or Counter(built) == Counter(control):
        return None
    if not evidence_prefix_ok(built, evidence):
        return None
    return built


def build_redundancy(tokenizer, evidence: list[int], windows: list[dict], control: list[int], *, budget: int = BUDGET) -> list[int] | None:
    units = [
        window
        for window in windows
        if len(window["token_ids"]) >= 8 and window.get("question_overlap", 0) == 0 and not window.get("contains_wrong_choice")
    ]
    units.sort(key=lambda window: (-len(window["token_ids"]), window["start"]))
    for window in units:
        unit = window["token_ids"]
        if len(evidence) + 2 * len(unit) > budget:
            continue
        ids = list(evidence)
        copies = 0
        while len(ids) + len(unit) <= budget:
            trial = _append(tokenizer, ids, unit)
            if trial is None:
                break
            ids = trial
            copies += 1
        if copies < 2:
            continue
        piece = list(unit[: budget - len(ids)])
        while piece and len(ids) < budget:
            trial = _append(tokenizer, ids, piece)
            if trial is not None:
                ids = trial
                break
            piece = piece[:-1]
        if len(ids) == budget and copies >= 2 and ids != control and evidence_prefix_ok(ids, evidence):
            return ids
    return None


def build_position_late(tokenizer, control: list[int], evidence: list[int]) -> tuple[list[int], tuple[int, int]] | None:
    filler = control[len(evidence) :]
    for keep in range(1, min(33, len(filler))):
        late = filler[:-keep] + evidence + filler[-keep:]
        if late == control or Counter(late) != Counter(control):
            continue
        start = len(filler) - keep
        if late[start : start + len(evidence)] != evidence:
            continue
        if roundtrip(tokenizer, late):
            return late, (start, start + len(evidence))
    return None


def split_evidence(evidence: list[int]) -> list[list[int]] | None:
    count = len(evidence)
    parts = 3 if count >= 3 else 2
    if count < 2:
        return None
    sizes = [count // parts] * parts
    for index in range(count % parts):
        sizes[index] += 1
    if any(size == 0 for size in sizes):
        return None
    cursor = 0
    pieces = []
    for size in sizes:
        pieces.append(evidence[cursor : cursor + size])
        cursor += size
    return pieces


def build_dispersion(tokenizer, control: list[int], evidence: list[int]) -> list[int] | None:
    pieces = split_evidence(evidence)
    if pieces is None:
        return None
    filler = control[len(evidence) :]
    gaps = len(pieces) - 1
    for gap in range(1, 33):
        if gap * gaps > len(filler):
            break
        ids: list[int] = []
        cursor = 0
        for index, piece in enumerate(pieces):
            ids.extend(piece)
            if index < gaps:
                ids.extend(filler[cursor : cursor + gap])
                cursor += gap
        ids.extend(filler[cursor:])
        if Counter(ids) != Counter(control) or ids == control:
            continue
        if _contains_contiguous(ids, evidence):
            continue
        if _ordered_parts(ids, pieces) is None:
            continue
        if roundtrip(tokenizer, ids):
            return ids
    return None


def build_lure(tokenizer, evidence: list[int], windows: list[dict], control: list[int], *, budget: int = BUDGET) -> list[int] | None:
    lure_windows = [window for window in windows if window.get("contains_wrong_choice") and window.get("question_overlap", 0) == 0]
    neutral = [window for window in windows if window.get("question_overlap", 0) == 0 and not window.get("contains_wrong_choice")]
    if not lure_windows:
        return None
    ordered = sorted(lure_windows, key=lambda window: (-window.get("wrong_choice_overlap", 0), window["start"])) + sorted(
        neutral, key=lambda window: (window["start"],)
    )
    built = _fill(tokenizer, evidence, ordered, budget=budget, order=lambda window: ordered.index(window))
    if built is None or built == control or not evidence_prefix_ok(built, evidence):
        return None
    return built


def _contains_contiguous(ids: list[int], evidence: list[int]) -> bool:
    width = len(evidence)
    return any(ids[index : index + width] == evidence for index in range(len(ids) - width + 1))


def _ordered_parts(ids: list[int], pieces: list[list[int]]) -> list[tuple[int, int]] | None:
    cursor = 0
    spans = []
    for piece in pieces:
        found = None
        width = len(piece)
        for index in range(cursor, len(ids) - width + 1):
            if ids[index : index + width] == piece:
                found = index
                break
        if found is None:
            return None
        spans.append((found, found + width))
        cursor = found + width
    return spans


def same_patient(windows: list[dict], patient_id: str) -> bool:
    return all(window.get("patient_id", patient_id) == patient_id for window in windows)


def validate_item(conditions: dict[str, list[int]], evidence: list[int], *, exact_strings: list[str], decode, budget: int = BUDGET) -> dict[str, str]:
    """Return exclusion reasons. A missing reason means the condition is valid."""
    reasons: dict[str, str] = {}
    control = conditions.get("evidence_focused_control")
    if control is None or len(control) != budget or not evidence_prefix_ok(control, evidence):
        reasons["evidence_focused_control"] = "budget_or_evidence_failed"
        return {name: reasons.get(name, "control_failed") for name in CONDITIONS}

    def texts_ok(ids: list[int]) -> bool:
        text = decode(ids)
        return all(snippet and snippet in text for snippet in exact_strings)

    if not texts_ok(control):
        reasons["evidence_focused_control"] = "evidence_text_missing"
        return {name: reasons.get(name, "control_failed") for name in CONDITIONS}

    irrelevance = conditions.get("irrelevance")
    if irrelevance is None or len(irrelevance) != budget or not evidence_prefix_ok(irrelevance, evidence) or Counter(irrelevance) == Counter(control):
        reasons["irrelevance"] = "not_isolated"
    elif not texts_ok(irrelevance):
        reasons["irrelevance"] = "evidence_text_missing"

    redundancy = conditions.get("redundancy")
    if redundancy is None or len(redundancy) != budget or not evidence_prefix_ok(redundancy, evidence) or redundancy == control:
        reasons["redundancy"] = "not_isolated"
    elif not texts_ok(redundancy):
        reasons["redundancy"] = "evidence_text_missing"

    late = conditions.get("position_late")
    if late is None or len(late) != budget or Counter(late) != Counter(control) or _contains_contiguous(late, evidence) is False:
        reasons["position_late"] = "order_not_isolated"
    elif not texts_ok(late):
        reasons["position_late"] = "evidence_text_missing"

    dispersed = conditions.get("dispersion")
    pieces = split_evidence(evidence)
    if (
        dispersed is None
        or pieces is None
        or len(dispersed) != budget
        or Counter(dispersed) != Counter(control)
        or _contains_contiguous(dispersed, evidence)
        or _ordered_parts(dispersed, pieces) is None
    ):
        reasons["dispersion"] = "distribution_not_isolated"
    elif "".join(decode(piece) for piece in pieces) != decode(evidence):
        reasons["dispersion"] = "evidence_tokens_changed"

    lure = conditions.get("lexical_lure")
    if lure is None or len(lure) != budget or not evidence_prefix_ok(lure, evidence) or lure == control:
        reasons["lexical_lure"] = "lure_not_isolated"
    elif not texts_ok(lure):
        reasons["lexical_lure"] = "evidence_text_missing"
    return reasons


def holm(p_values: list[tuple[str, float]]) -> list[dict]:
    ordered = sorted(p_values, key=lambda item: (item[1], item[0]))
    count = len(ordered)
    running = 0.0
    rows = []
    for index, (name, value) in enumerate(ordered):
        adjusted = min(1.0, (count - index) * value)
        running = max(running, adjusted)
        rows.append({"comparison": name, "p_unadjusted": value, "p_holm": round(running, 6)})
    return rows


def exact_binom_twosided(successes: int, trials: int) -> float | None:
    if trials <= 0:
        return None
    def probability(count: int) -> float:
        return comb(trials, count) / (2**trials)

    observed = probability(successes)
    total = sum(probability(count) for count in range(trials + 1) if probability(count) <= observed + 1e-15)
    return min(1.0, total)


def paired_flips(control_correct: list[bool], other_correct: list[bool], control_valid: list[bool], other_valid: list[bool]) -> dict:
    if not (len(control_correct) == len(other_correct) == len(control_valid) == len(other_valid)):
        raise ValueError("paired lists differ in length")
    correct_to_incorrect = 0
    incorrect_to_correct = 0
    invalid_changes = 0
    for left, right, left_valid, right_valid in zip(control_correct, other_correct, control_valid, other_valid):
        if left and not right:
            correct_to_incorrect += 1
        elif right and not left:
            incorrect_to_correct += 1
        if left_valid != right_valid:
            invalid_changes += 1
    discordant = correct_to_incorrect + incorrect_to_correct
    return {
        "n": len(control_correct),
        "control_correct": sum(control_correct),
        "condition_correct": sum(other_correct),
        "accuracy_difference": round(sum(other_correct) / len(other_correct) - sum(control_correct) / len(control_correct), 4) if control_correct else None,
        "correct_to_incorrect": correct_to_incorrect,
        "incorrect_to_correct": incorrect_to_correct,
        "invalid_answer_changes": invalid_changes,
        "p_unadjusted": exact_binom_twosided(correct_to_incorrect, discordant),
    }


def explanation_signal(model_differences: dict[str, float], valid_flip_present: bool, evidence_preserved: bool, validation_passed: bool) -> str:
    """Frozen before outcomes. A signal needs one shared direction in two models."""
    if not evidence_preserved or not validation_passed:
        return "unsupported"
    signs = []
    for value in model_differences.values():
        if value > 0:
            signs.append(1)
        elif value < 0:
            signs.append(-1)
    if len(signs) < 2 or len(set(signs)) != 1:
        return "no_signal"
    if not valid_flip_present:
        return "unsupported_invalid_parsing"
    return "exploratory_signal"


def assert_public_pilot(payload: dict) -> None:
    forbidden = {
        "question",
        "choices",
        "correct",
        "gold_text",
        "patient_id",
        "question_no",
        "document_text",
        "evidence",
        "prompt",
        "completion",
        "rationale",
    }
    def walk(obj: object) -> None:
        if isinstance(obj, dict):
            found = forbidden.intersection(obj)
            if found:
                raise ValueError(f"public record contains protected field: {sorted(found)[0]}")
            for value in obj.values():
                walk(value)
        elif isinstance(obj, list):
            for value in obj:
                walk(value)

    walk(payload)
    blob = json.dumps(payload).lower()
    for term in ("longhealth", "ehrnoteqa", "mimic"):
        if term in blob:
            raise ValueError("public record names a protected source")
