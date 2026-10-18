import json
from pathlib import Path

import pytest

from cac.synthetic_explanation import call_identity, call_is_verified, write_call_unless_verified
from cac.verified_evidence_pilot import (
    FROZEN_CARD_IDS,
    assert_frozen_identity,
    assert_public_pilot,
    build_control,
    build_dispersion,
    build_irrelevance,
    build_lure,
    build_position_late,
    build_redundancy,
    explanation_signal,
    holm,
    identity_sha256,
    paired_flips,
    same_patient,
    select_usable,
    validate_item,
)


class CharTokenizer:
    def encode(self, text, add_special_tokens=False):
        return [ord(char) for char in text]

    def decode(self, ids):
        return "".join(chr(token) for token in ids)


def _window(text, start, **flags):
    return {
        "token_ids": [ord(char) for char in text],
        "start": start,
        "text": text,
        "question_overlap": flags.get("question_overlap", 0),
        "wrong_choice_overlap": flags.get("wrong_choice_overlap", 0),
        "contains_wrong_choice": flags.get("contains_wrong_choice", False),
        "patient_id": flags.get("patient_id", "p1"),
    }


def test_frozen_identity_rejects_a_different_card():
    rows = {
        card_id: {
            "candidate_evidence_sufficient": "yes",
            "evidence_complete": "complete",
            "span_boundary_quality": "good",
        }
        for card_id in FROZEN_CARD_IDS
    }
    assert select_usable(rows) == list(FROZEN_CARD_IDS)
    assert assert_frozen_identity(rows) == identity_sha256(FROZEN_CARD_IDS)
    rows["C02"]["span_boundary_quality"] = "poor"
    with pytest.raises(RuntimeError):
        assert_frozen_identity(rows)


def test_conditions_keep_evidence_length_and_isolation():
    tokenizer = CharTokenizer()
    evidence = [ord(char) for char in "RED."]
    windows = [
        _window("alpha brick " * 3, 0),
        _window("quiet stone " * 3, 20),
        _window("stoneway", 80),
        _window("green lure word " * 2, 40, contains_wrong_choice=True, wrong_choice_overlap=2),
    ]
    budget = 40
    control = build_control(tokenizer, evidence, windows, budget=budget)
    assert control is not None and control[:4] == evidence and len(control) == budget
    irrelevance = build_irrelevance(tokenizer, evidence, windows, control, budget=budget)
    redundancy = build_redundancy(tokenizer, evidence, windows, control, budget=budget)
    late = build_position_late(tokenizer, control, evidence)
    dispersed = build_dispersion(tokenizer, control, evidence)
    lure = build_lure(tokenizer, evidence, windows, control, budget=budget)
    assert late is not None and dispersed is not None and irrelevance is not None and redundancy is not None and lure is not None
    conditions = {
        "evidence_focused_control": control,
        "irrelevance": irrelevance,
        "redundancy": redundancy,
        "position_late": late[0],
        "dispersion": dispersed,
        "lexical_lure": lure,
    }
    reasons = validate_item(conditions, evidence, exact_strings=["RED."], decode=tokenizer.decode, budget=budget)
    assert reasons == {}
    assert "green" in tokenizer.decode(lure)
    assert "green" not in tokenizer.decode(control)
    assert same_patient(windows, "p1")
    assert same_patient(windows + [_window("other", 0, patient_id="p2")], "p1") is False


def test_resume_does_not_overwrite_a_verified_call(tmp_path: Path):
    condition = {"condition_id": "evidence_focused_control", "seed": 1, "gold": "A", "requested_document_tokens": 4, "document_token_ids": [1, 2, 3, 4]}
    identity = call_identity("llama32_1b", condition)
    path = tmp_path / "call.json"
    original = {"completed": True, "error": None, "silent_truncation": False, "identity": identity, "parsed_answer": "A"}
    write_call_unless_verified(path, original, identity)
    write_call_unless_verified(path, {**original, "parsed_answer": "B"}, identity)
    assert json.loads(path.read_text())["parsed_answer"] == "A"
    assert call_is_verified(original, identity)


def test_holm_and_signal_rules_are_deterministic():
    adjusted = holm([("lure", 0.04), ("position", 0.01), ("noise", 0.20)])
    assert adjusted[0]["comparison"] == "position"
    assert adjusted[0]["p_holm"] <= adjusted[1]["p_holm"]
    flips = paired_flips([True, True, False], [False, True, True], [True, True, True], [True, True, True])
    assert flips["correct_to_incorrect"] == 1
    assert flips["incorrect_to_correct"] == 1
    assert explanation_signal({"1b": -0.1, "3b": -0.05, "8b": 0.0}, True, True, True) == "exploratory_signal"
    assert explanation_signal({"1b": -0.1, "3b": 0.05, "8b": 0.0}, True, True, True) == "no_signal"
    assert explanation_signal({"1b": -0.1, "3b": -0.1, "8b": -0.1}, False, True, True) == "unsupported_invalid_parsing"


def test_committed_pilot_records_stay_public():
    validation = json.loads(Path("docs/planning/verified_evidence_pilot_validation.json").read_text(encoding="utf-8"))
    results = json.loads(Path("docs/planning/verified_evidence_pilot_results.json").read_text(encoding="utf-8"))
    assert_public_pilot(validation)
    assert_public_pilot(results)
    assert validation["n_items"] == 20
    assert validation["document_token_ids_equal"] is True
    assert results["n_calls"] == 276


def test_public_pilot_record_rejects_protected_fields():
    assert_public_pilot({"n_items": 20, "oracle_scope": "usable subset only"})
    with pytest.raises(ValueError):
        assert_public_pilot({"question": "hidden"})
