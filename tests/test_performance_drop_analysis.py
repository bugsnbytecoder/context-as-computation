from __future__ import annotations

import json
from pathlib import Path

import pytest

from cac.performance_drop_analysis import (
    added_provenance,
    classify_pair,
    count_groups,
    deployable_features,
    token_prefix_ok,
)

ROOT = Path(__file__).resolve().parents[1]


def test_transition_classification_frozen_groups():
    drop = classify_pair({"correct": True, "valid_ae": True, "parse_status": "valid"}, {"correct": False, "valid_ae": True, "parse_status": "valid"})
    assert drop["outcome"] == "correct_to_incorrect"
    assert drop["primary_drop"] is True
    rev = classify_pair({"correct": False, "valid_ae": True, "parse_status": "valid"}, {"correct": True, "valid_ae": True, "parse_status": "valid"})
    assert rev["outcome"] == "incorrect_to_correct"
    stable = classify_pair({"correct": True, "valid_ae": True, "parse_status": "valid"}, {"correct": True, "valid_ae": True, "parse_status": "valid"})
    assert stable["outcome"] == "stable_correct"
    both = classify_pair({"correct": False, "valid_ae": False, "parse_status": "invalid"}, {"correct": False, "valid_ae": True, "parse_status": "valid"})
    assert both["outcome"] == "stable_incorrect"
    assert both["parser_change"] == "invalid_to_valid"
    inv = classify_pair({"correct": True, "valid_ae": True, "parse_status": "valid"}, {"correct": False, "valid_ae": False, "parse_status": "invalid"})
    assert inv["outcome"] == "correct_to_incorrect"
    assert inv["parser_change"] == "valid_to_invalid"


def test_prefix_difference_and_new_notes():
    assert token_prefix_ok([1, 2, 3], [1, 2, 3, 4, 5]) is True
    assert token_prefix_ok([1, 2, 9], [1, 2, 3, 4]) is False
    k = [{"text_id": "t0", "start_token": 0, "end_token": 4}]
    m = k + [{"text_id": "t1", "start_token": 0, "end_token": 3}]
    extra = added_provenance(k, m)
    assert extra == [{"text_id": "t1", "start_token": 0, "end_token": 3}]
    feats = deployable_features(
        ids_k=[1, 2, 3],
        ids_m=[1, 2, 3, 4, 5],
        prov_k=k,
        prov_m=m,
        text_k="aaa",
        text_m="aaabbb 12.5 mg 12.5",
    )
    assert feats["added_document_tokens"] == 2
    assert feats["number_of_new_source_notes"] == 1
    assert feats["no_added_interval"] is False
    assert feats["n_numbers_in_added_text"] == 2
    assert "bm25_score_and_score_drop" in feats["unavailable_deployable"]
    none = deployable_features(ids_k=[1, 2], ids_m=[1, 2], prov_k=k, prov_m=k, text_k="a", text_m="a")
    assert none["no_added_interval"] is True


def test_count_groups_and_blinding_fields_absent():
    rows = [
        {"outcome": "correct_to_incorrect", "parser_change": "unchanged", "primary_drop": True, "patient_id": "p1", "no_added_interval": False},
        {"outcome": "stable_correct", "parser_change": "unchanged", "primary_drop": False, "patient_id": "p1", "no_added_interval": False},
        {"outcome": "stable_correct", "parser_change": "unchanged", "primary_drop": False, "patient_id": "p2", "no_added_interval": True},
    ]
    g = count_groups(rows)
    assert g["n"] == 3
    assert g["outcome_counts"]["correct_to_incorrect"] == 1
    assert g["n_primary_drop"] == 1
    assert g["n_no_added_interval"] == 1
    for row in rows:
        assert "gold_letter" not in row
        assert "parsed_letter" not in row
        assert "document_text" not in row
        assert "question" not in row


def test_unauthorized_analysis_still_blocked():
    from cac.performance_drop_protocol import PerformanceDropAuthorizationError, assert_performance_drop_analysis_allowed

    try:
        assert_performance_drop_analysis_allowed()
    except PerformanceDropAuthorizationError:
        return
    raise AssertionError("expected unauthorized analysis to be blocked")


def test_closed_card_generation_and_inference_remain_blocked():
    from cac.performance_drop_packet import generate_card_packet
    from cac.performance_drop_protocol import (
        PerformanceDropAuthorizationError,
        assert_inference_blocked,
        assert_performance_drop_card_generation_allowed,
        assert_model_load_blocked,
    )

    with pytest.raises(PerformanceDropAuthorizationError):
        assert_performance_drop_card_generation_allowed()
    with pytest.raises(PerformanceDropAuthorizationError):
        generate_card_packet()
    with pytest.raises(PerformanceDropAuthorizationError):
        assert_model_load_blocked()
    with pytest.raises(PerformanceDropAuthorizationError):
        assert_inference_blocked()


def test_sanitized_aggregates_have_no_protected_payload_markers():
    raw = (ROOT / "docs/planning/performance_drop_sanitized_aggregates.json").read_text()
    for needle in ("BEGIN DOCUMENTS", "The correct answer is", "answer_a", "formatted_prompt", "document_token_ids"):
        assert needle not in raw
    data = json.loads(raw)
    assert data["n_items_total"] == 200
    assert data["human_review_cards_prepared"] is True
    assert data["primary"]["stage_b"]["groups"]["n_primary_drop"] == 3
    assert data["primary"]["stage_c"]["groups"]["n_primary_drop"] == 14
    assert data["prefix_failures_total"] == 0
