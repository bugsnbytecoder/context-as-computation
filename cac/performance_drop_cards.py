from __future__ import annotations

import random
from typing import Any, Iterable, Mapping

from cac.performance_drop_protocol import PerformanceDropAuthorizationError, PerformanceDropProtocolError

CARD_SEED = 20260916
N_PRIMARY = 17
N_REVERSE = 10
N_STABLE_CORRECT = 17
N_CARDS = 44
ALLOWED_QUESTION_FIELDS = (
    "question",
    "answer_a",
    "answer_b",
    "answer_c",
    "answer_d",
    "answer_e",
)
PROHIBITED_FIELD_NEEDLES = (
    "gold",
    "gold_letter",
    "correct_text",
    "explanation",
    "answer_location",
    "answer_locations",
    "texts",
    "notes",
    "evidence_text_ids",
    "correct",
)
DO_NOT_MATCH_ON = (
    "number_of_new_source_notes",
    "redundancy",
    "date_counts",
    "added_interval_features",
    "outcome_at_8192",
)


def canonical_item_key(row: Mapping[str, Any]) -> str:
    q = int(row["question_no"])
    return f"{row['stage']}|{row['patient_id']}|{q:02d}|{row['item_id']}"


def _rng() -> random.Random:
    return random.Random(CARD_SEED)


def _stratum_mismatch(case: Mapping[str, Any], cand: Mapping[str, Any]) -> int:
    rec = case.get("record_length_tertile")
    mass = case.get("evidence_mass_tertile")
    same_rec = rec is not None and rec == cand.get("record_length_tertile")
    same_mass = mass is not None and mass == cand.get("evidence_mass_tertile")
    if rec is None and mass is None:
        return 0
    return 0 if (same_rec or same_mass) else 1


def _rel_mismatch(case: Mapping[str, Any], cand: Mapping[str, Any]) -> int:
    cat = case.get("relative_evidence_position_tertile")
    if cat is None:
        return 0
    return 0 if cand.get("relative_evidence_position_tertile") == cat else 1


def match_stable_correct(
    primaries: Iterable[Mapping[str, Any]],
    stable_correct: Iterable[Mapping[str, Any]],
) -> list[dict[str, Any]]:
    drops = sorted(primaries, key=canonical_item_key)
    unused = {canonical_item_key(r): dict(r) for r in stable_correct}
    if len(drops) != N_PRIMARY:
        raise PerformanceDropProtocolError(f"primary census must be {N_PRIMARY}")
    pairs = []
    rng = _rng()
    for case in drops:
        cands = [r for r in unused.values() if r["stage"] == case["stage"]]
        if not cands:
            raise PerformanceDropProtocolError(f"no same-stage stable-correct control for {canonical_item_key(case)}")
        same_patient = [r for r in cands if r["patient_id"] == case["patient_id"]]
        pool = same_patient if same_patient else cands
        fallback = not bool(same_patient)

        def score(cand: Mapping[str, Any]) -> tuple:
            n_case = int(case["n_supporting_documents"])
            n_cand = int(cand["n_supporting_documents"])
            return (
                abs(n_case - n_cand),
                _rel_mismatch(case, cand),
                _stratum_mismatch(case, cand),
                canonical_item_key(cand),
            )

        ranked = sorted(pool, key=score)
        best = score(ranked[0])[:3]
        tied = [c for c in ranked if score(c)[:3] == best]
        tied = sorted(tied, key=canonical_item_key)
        chosen = rng.choice(tied)
        key = canonical_item_key(chosen)
        unused.pop(key)
        pairs.append(
            {
                "primary_key": canonical_item_key(case),
                "control_key": key,
                "same_stage": True,
                "same_patient": chosen["patient_id"] == case["patient_id"],
                "same_patient_fallback": fallback,
            }
        )
    if len(pairs) != N_STABLE_CORRECT:
        raise PerformanceDropProtocolError("stable-correct match count mismatch")
    reused = [p["control_key"] for p in pairs]
    if len(reused) != len(set(reused)):
        raise PerformanceDropProtocolError("control reused")
    return pairs


def assign_neutral_card_ids(selected: Iterable[Mapping[str, Any]]) -> list[dict[str, str]]:
    rows = sorted(selected, key=canonical_item_key)
    if len(rows) != N_CARDS:
        raise PerformanceDropProtocolError(f"first packet must have {N_CARDS} cards")
    keys = [canonical_item_key(r) for r in rows]
    order = list(keys)
    _rng().shuffle(order)
    out = []
    for i, key in enumerate(order, start=1):
        card_id = f"CARD-{i:03d}"
        if "patient" in card_id.lower() or card_id.startswith(("SB", "SC")):
            raise PerformanceDropProtocolError("card ID leaked identity")
        out.append({"card_id": card_id, "item_key": key, "review_order": i})
    ids = [r["card_id"] for r in out]
    if ids != [f"CARD-{i:03d}" for i in range(1, N_CARDS + 1)]:
        raise PerformanceDropProtocolError("card IDs must be CARD-001..CARD-044 in review order")
    return out


def first_packet_membership(
    *,
    primaries: list[Mapping[str, Any]],
    reverses: list[Mapping[str, Any]],
    matches: list[dict[str, Any]],
    stable_correct: list[Mapping[str, Any]],
) -> list[dict[str, Any]]:
    if len(primaries) != N_PRIMARY or len(reverses) != N_REVERSE or len(matches) != N_STABLE_CORRECT:
        raise PerformanceDropProtocolError("packet membership counts mismatch")
    by_key = {canonical_item_key(r): dict(r) for r in list(primaries) + list(reverses) + list(stable_correct)}
    selected = []
    for row in primaries:
        rec = dict(row)
        rec["comparison_group"] = "primary_correct_to_incorrect"
        selected.append(rec)
    for row in reverses:
        rec = dict(row)
        rec["comparison_group"] = "reverse_incorrect_to_correct"
        selected.append(rec)
    for pair in matches:
        rec = dict(by_key[pair["control_key"]])
        rec["comparison_group"] = "matched_stable_correct"
        selected.append(rec)
    if len(selected) != N_CARDS:
        raise PerformanceDropProtocolError("selected packet is not 44")
    return selected


def extract_whitelisted_question_fields(
    raw: Mapping[str, Any],
    *,
    selected_keys: set[str],
    item_key: str,
    question_no: int,
    extract_question_fields: bool = False,
    open_longhealth: bool = False,
    tasks_2_3_authorized: bool = False,
) -> dict[str, str]:
    if extract_question_fields is not True:
        raise PerformanceDropAuthorizationError("question-field extraction is not authorized")
    if open_longhealth is not True:
        raise PerformanceDropAuthorizationError("LongHealth is not authorized")
    if tasks_2_3_authorized:
        raise PerformanceDropAuthorizationError("Tasks 2/3 are not authorized")
    if item_key not in selected_keys:
        raise PerformanceDropAuthorizationError("item is not in the frozen 44-card set")
    if int(question_no) < 0 or int(question_no) > 9:
        raise PerformanceDropAuthorizationError("question indices 10–19 and other indices are blocked")
    for needle in PROHIBITED_FIELD_NEEDLES:
        if needle in raw and needle not in ALLOWED_QUESTION_FIELDS:
            raise PerformanceDropAuthorizationError(f"prohibited field present: {needle}")
    missing = [k for k in ALLOWED_QUESTION_FIELDS if k not in raw]
    extra = [k for k in raw if k not in ALLOWED_QUESTION_FIELDS]
    if extra:
        raise PerformanceDropAuthorizationError(f"non-whitelisted fields: {extra}")
    if missing:
        raise PerformanceDropAuthorizationError(f"allowed fields missing: {missing}")
    return {k: str(raw[k]) for k in ALLOWED_QUESTION_FIELDS}


def assert_no_protected_card_files(paths: Iterable[str]) -> None:
    for path in paths:
        name = str(path).lower()
        if "context block" in name or name.endswith("card.json"):
            raise PerformanceDropAuthorizationError("protected card content must not be created in this planning task")
