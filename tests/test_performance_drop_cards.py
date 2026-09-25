from __future__ import annotations

import pytest

from cac.performance_drop_cards import (
    ALLOWED_QUESTION_FIELDS,
    CARD_SEED,
    N_CARDS,
    assign_neutral_card_ids,
    canonical_item_key,
    extract_whitelisted_question_fields,
    first_packet_membership,
    match_stable_correct,
)
from cac.performance_drop_protocol import PerformanceDropAuthorizationError


def _row(stage, patient, q, n_supp, rel="T2", rec="T2", mass="T2", extra=None):
    item = {
        "stage": stage,
        "patient_id": patient,
        "question_no": q,
        "item_id": f"{patient}_q{q:02d}",
        "n_supporting_documents": n_supp,
        "relative_evidence_position_tertile": rel,
        "record_length_tertile": rec,
        "evidence_mass_tertile": mass,
        "number_of_new_source_notes": 99,
        "outcome_at_8192": "correct",
    }
    if extra:
        item.update(extra)
    return item


def _primaries():
    rows = []
    for i in range(3):
        rows.append(_row("B", f"pB{i}", i, n_supp=2, extra={"number_of_new_source_notes": 5}))
    for i in range(14):
        rows.append(_row("C", f"pC{i}", i, n_supp=1 + (i % 3)))
    return rows


def _reverses():
    return [_row("C", f"pR{i}", i, n_supp=1) for i in range(10)]


def _stables():
    rows = []
    for i in range(3):
        rows.append(_row("B", f"pB{i}", 8, n_supp=2))
    for i in range(12):
        rows.append(_row("B", f"pBX{i}", 9, n_supp=4))
    for i in range(14):
        rows.append(_row("C", f"pC{i}", 8, n_supp=1 + (i % 3)))
    for i in range(20):
        rows.append(_row("C", f"pCY{i}", 9, n_supp=3))
    return rows


def test_44_card_population_and_no_replacement():
    primaries = _primaries()
    reverses = _reverses()
    stables = _stables()
    matches = match_stable_correct(primaries, stables)
    assert len(matches) == 17
    assert len({m["control_key"] for m in matches}) == 17
    selected = first_packet_membership(
        primaries=primaries, reverses=reverses, matches=matches, stable_correct=stables
    )
    assert len(selected) == N_CARDS
    groups = [r["comparison_group"] for r in selected]
    assert groups.count("primary_correct_to_incorrect") == 17
    assert groups.count("reverse_incorrect_to_correct") == 10
    assert groups.count("matched_stable_correct") == 17


def test_same_stage_and_same_patient_priority_with_fallback():
    primaries = _primaries()
    stables = _stables()
    matches = match_stable_correct(primaries, stables)
    by_p = {canonical_item_key(p): p for p in primaries}
    for m in matches:
        case = by_p[m["primary_key"]]
        assert m["same_stage"] is True
        if case["patient_id"].startswith("pB") or case["patient_id"].startswith("pC"):
            if not m["same_patient"]:
                assert m["same_patient_fallback"] is True
            else:
                assert m["same_patient_fallback"] is False
                assert m["control_key"].startswith(f"{case['stage']}|{case['patient_id']}|")


def test_matching_ignores_added_interval_features():
    primaries = [_row("B", "p0", 0, n_supp=1, extra={"number_of_new_source_notes": 0})]
    while len(primaries) < 17:
        primaries.append(_row("C", f"p{len(primaries)}", 0, n_supp=1))
    stables = [_row("B", "p0", 1, n_supp=1, extra={"number_of_new_source_notes": 50})]
    stables.append(_row("B", "pZ", 1, n_supp=9, extra={"number_of_new_source_notes": 0}))
    for i in range(30):
        stables.append(_row("C", f"s{i}", 1, n_supp=1))
    matches = match_stable_correct(primaries, stables)
    first = matches[0]
    assert first["control_key"].startswith("B|p0|")


def test_seeded_tie_break_is_deterministic():
    primaries = _primaries()
    stables = _stables()
    a = match_stable_correct(primaries, stables)
    b = match_stable_correct(primaries, stables)
    assert a == b
    selected = first_packet_membership(
        primaries=primaries, reverses=_reverses(), matches=a, stable_correct=stables
    )
    ids_a = assign_neutral_card_ids(selected)
    ids_b = assign_neutral_card_ids(selected)
    assert ids_a == ids_b
    assert ids_a[0]["card_id"] == "CARD-001"
    assert ids_a[-1]["card_id"] == "CARD-044"
    assert CARD_SEED == 20260916
    leaked = " ".join(r["card_id"] for r in ids_a)
    assert "patient" not in leaked.lower()
    assert not any(r["card_id"].startswith("p") for r in ids_a)


def test_field_whitelist_rejection():
    key = "C|p0|00|p0_q00"
    selected = {key}
    raw = {k: "x" for k in ALLOWED_QUESTION_FIELDS}
    with pytest.raises(PerformanceDropAuthorizationError):
        extract_whitelisted_question_fields(
            raw, selected_keys=selected, item_key=key, question_no=0, extract_question_fields=False
        )
    blocked = dict(raw)
    blocked["gold"] = "A"
    with pytest.raises(PerformanceDropAuthorizationError):
        extract_whitelisted_question_fields(
            blocked,
            selected_keys=selected,
            item_key=key,
            question_no=0,
            extract_question_fields=True,
            open_longhealth=True,
        )
    with pytest.raises(PerformanceDropAuthorizationError):
        extract_whitelisted_question_fields(
            raw, selected_keys=selected, item_key="other", question_no=0, extract_question_fields=True, open_longhealth=True
        )
    with pytest.raises(PerformanceDropAuthorizationError):
        extract_whitelisted_question_fields(
            raw, selected_keys=selected, item_key=key, question_no=10, extract_question_fields=True, open_longhealth=True
        )
    with pytest.raises(PerformanceDropAuthorizationError):
        extract_whitelisted_question_fields(
            raw,
            selected_keys=selected,
            item_key=key,
            question_no=0,
            extract_question_fields=True,
            open_longhealth=True,
            tasks_2_3_authorized=True,
        )


def test_codebook_allows_multi_label_without_second_amendment():
    from pathlib import Path

    text = (Path(__file__).resolve().parents[1] / "docs/protocols/PERFORMANCE_DROP_ANNOTATION_CODEBOOK_v1.md").read_text()
    assert "Multiple `present` categories may co-occur" in text
    assert "primary" in text.lower() and "secondary" in text.lower()
