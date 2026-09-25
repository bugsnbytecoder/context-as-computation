from __future__ import annotations

from pathlib import Path

import pytest

from cac.context_budget_protocol import (
    expected_hashes as context_budget_hashes,
    load_json,
    sha256_file,
    validate_context_budget_protocol,
    validate_execution_file,
    validate_historical_v1_immutable,
)
from cac.performance_drop_protocol import (
    ANNOTATION_CATEGORIES,
    DEPLOYABLE_FEATURES,
    EXPERIMENT_LANGUAGE,
    ORACLE_FEATURES,
    PARENT_PROMPT_SHA256,
    PARENT_PROTOCOL_CONFIG_SHA256,
    PARENT_PROTOCOL_DOCUMENT_SHA256,
    PerformanceDropAuthorizationError,
    PerformanceDropProtocolError,
    SECONDARY_TRANSITIONS,
    STATUS,
    assert_claim_language,
    assert_inference_blocked,
    assert_longhealth_and_tasks_blocked,
    assert_model_load_blocked,
    assert_path_not_protected,
    assert_performance_drop_analysis_allowed,
    assert_protected_stage_b_c_blocked,
    codebook_requires_uncertainty,
    expected_hashes,
    refuse_automatic_clinical_judgment,
    validate_hash_manifest,
    validate_parent_v1_1_immutable,
    validate_performance_drop_execution,
    validate_performance_drop_protocol,
)
from cac.stage_a_runner import load_pinned_mlx
from cac.stage_c_load import load_stage_c_task1_remaining160

ROOT = Path(__file__).resolve().parents[1]


def test_parent_v1_1_hashes_unchanged():
    validate_historical_v1_immutable()
    validate_parent_v1_1_immutable()
    validate_context_budget_protocol()
    hashes = context_budget_hashes()
    assert hashes["protocol_document_sha256"] == PARENT_PROTOCOL_DOCUMENT_SHA256
    assert hashes["protocol_configuration_sha256"] == PARENT_PROTOCOL_CONFIG_SHA256
    assert hashes["prompt_sha256"] == PARENT_PROMPT_SHA256
    pinned = load_json("configs/context_budget_sweep_hash_manifest.json")
    assert pinned["protocol_document_sha256"] == PARENT_PROTOCOL_DOCUMENT_SHA256


def test_performance_drop_protocol_frozen_and_hashes_match():
    cfg = validate_performance_drop_protocol()
    exe = validate_performance_drop_execution()
    hashes = validate_hash_manifest()
    live = validate_execution_file()
    assert cfg["status"] == STATUS
    assert cfg["experiment_language"] == EXPERIMENT_LANGUAGE
    assert "complete official LongHealth Task 1" not in cfg["experiment_language"]
    assert cfg["primary_transition"] == {
        "from_requested_tokens": 4096,
        "to_requested_tokens": 8192,
        "primary_cases": "correct_at_4096_and_incorrect_or_invalid_at_8192",
    }
    assert tuple(map(tuple, cfg["secondary_adjacent_nonzero_transitions"])) == SECONDARY_TRANSITIONS
    assert cfg["p0_kept_separate"] is True
    assert tuple(cfg["annotation_categories"]) == ANNOTATION_CATEGORIES
    assert tuple(cfg["deployable_retrieval_signals"]) == DEPLOYABLE_FEATURES
    assert tuple(cfg["oracle_diagnostic_features"]) == ORACLE_FEATURES
    assert set(DEPLOYABLE_FEATURES).isdisjoint(ORACLE_FEATURES)
    assert exe["performance_drop_protocol_status"] in {
        "frozen_pending_analysis_authorization",
        "performance_drop_card_amendment_frozen_pending_bounded_card_generation_authorization",
        "performance_drop_cards_generated_pending_nirman_review",
        "performance_drop_human_annotation_authorized_pending_nirman",
        "performance_drop_human_annotation_complete_pending_ingestion",
        "performance_drop_ai_annotation_approved_exploratory_use_closed",
    }
    assert exe["performance_drop_analysis_authorized"] is False
    assert exe["open_protected_stage_b_c_artifacts"] is False
    assert exe["open_longhealth"] is False
    assert exe["execute_inference"] is False
    assert exe["execute_longhealth_inference"] is False
    assert exe["load_model"] is False
    assert exe["stage_c_authorized"] is False
    assert exe["tasks_2_3_authorized"] is False
    assert exe.get("extract_question_fields") is False
    assert exe.get("performance_drop_card_generation_authorized") is False
    assert exe.get("annotation_ingestion_authorized") is False
    assert live["performance_drop_analysis_authorized"] is False
    assert live["open_protected_stage_b_c_artifacts"] is False
    assert live["load_model"] is False
    assert live["authorized_by"] is None
    assert live["open_longhealth"] is False
    manifest = load_json("configs/performance_drop_analysis_hash_manifest_v1.json")
    assert hashes["protocol_document_sha256"] == manifest["protocol_document_sha256"]
    assert hashes["protocol_configuration_sha256"] == manifest["protocol_configuration_sha256"]
    assert hashes["codebook_sha256"] == manifest["codebook_sha256"]
    assert hashes["prompt_sha256"] == PARENT_PROMPT_SHA256
    assert codebook_requires_uncertainty()
    assert refuse_automatic_clinical_judgment()
    from cac.performance_drop_protocol import validate_amendment

    amd = validate_amendment()
    assert amd["first_packet"]["n_cards"] == 44
    assert amd["randomization_seed"] == 20260916


def test_analysis_inference_model_and_protected_paths_blocked():
    with pytest.raises(PerformanceDropAuthorizationError):
        assert_performance_drop_analysis_allowed()
    with pytest.raises(PerformanceDropAuthorizationError, match="protected Stage B/C"):
        assert_protected_stage_b_c_blocked()
    with pytest.raises(PerformanceDropAuthorizationError, match="model loading"):
        assert_model_load_blocked()
    with pytest.raises(PerformanceDropAuthorizationError, match="inference"):
        assert_inference_blocked()
    with pytest.raises(PerformanceDropAuthorizationError, match="LongHealth"):
        assert_longhealth_and_tasks_blocked()
    for path in (
        "artifacts/stage_b/context_budget_sweep_v1_1/predictions.jsonl",
        "artifacts/stage_c/context_budget_sweep_v1_1/metrics.json",
        "artifacts/performance_drop/evidence_card.txt",
        "inspection/LongHealth/data/benchmark_v5.json",
        "inspection/LongHealth/data/answer_locations.csv",
        "LongHealth/Tasks/2/foo.json",
        "task3/payload.json",
    ):
        with pytest.raises(PerformanceDropAuthorizationError):
            assert_path_not_protected(path)
    with pytest.raises(PerformanceDropProtocolError):
        assert_claim_language("This confirms causation and a confirmatory result.")


def test_does_not_load_model_or_open_longhealth():
    with pytest.raises(PerformanceDropAuthorizationError):
        assert_model_load_blocked()
        load_pinned_mlx()
    with pytest.raises(PerformanceDropAuthorizationError):
        assert_path_not_protected("inspection/LongHealth/data/benchmark_v5.json")
        load_stage_c_task1_remaining160(
            Path("inspection/LongHealth/data/benchmark_v5.json"),
            Path("inspection/LongHealth/data/answer_locations.csv"),
            ROOT / "data/manifests/dev_reserved_split.json",
        )


def test_closed_analysis_execution_preserves_history():
    exe = validate_performance_drop_execution()
    assert exe["performance_drop_protocol_status"] in {
        "performance_drop_card_amendment_frozen_pending_bounded_card_generation_authorization",
        "performance_drop_cards_generated_pending_nirman_review",
        "performance_drop_human_annotation_authorized_pending_nirman",
        "performance_drop_human_annotation_complete_pending_ingestion",
        "performance_drop_ai_annotation_approved_exploratory_use_closed",
    }
    hist = exe["authorization_history"]
    assert hist["authorized_by"] == "Nirman Khadka"
    assert hist["authorization_scope"] == "existing_stage_b_c_artifacts_only"
    assert hist["starting_commit"] == "5ce65e29391724e06c05b041306d94fbe6a00d50"
    assert hist["human_review_cards_prepared"] is False
    if exe["performance_drop_protocol_status"] == "performance_drop_human_annotation_authorized_pending_nirman":
        assert exe["performance_drop_human_review_authorized"] is True
        assert exe["authorized_by"] == "Nirman Khadka"
        assert exe["open_longhealth"] is False
        assert exe["annotation_ingestion_authorized"] is False


def test_live_analysis_fixture_keeps_inference_closed():
    live = {
        "protocol_id": "performance_drop_analysis_protocol",
        "protocol_version": "1.0",
        "performance_drop_protocol_status": "existing_run_analysis_authorized",
        "performance_drop_analysis_authorized": True,
        "open_protected_stage_b_c_artifacts": True,
        "authorized_by": "Nirman Khadka",
        "authorization_scope": "existing_stage_b_c_artifacts_only",
        "open_longhealth": False,
        "execute_inference": False,
        "execute_longhealth_inference": False,
        "load_model": False,
        "stage_c_authorized": False,
        "tasks_2_3_authorized": False,
        "extract_question_fields": False,
        "performance_drop_human_review_authorized": False,
        "performance_drop_card_generation_authorized": False,
    }
    allowed = assert_performance_drop_analysis_allowed(live)
    assert allowed["open_protected_stage_b_c_artifacts"] is True
    assert allowed["execute_inference"] is False
    live["execute_inference"] = True
    with pytest.raises(PerformanceDropProtocolError):
        assert_performance_drop_analysis_allowed(live)


def test_v1_1_historical_authorization_records_preserved():
    exe = validate_execution_file()
    hist_b = exe["stage_b_authorization_history"]
    hist_c = exe["stage_c_authorization_history"]
    assert hist_b["authorized_by"] == "Nirman Khadka"
    assert hist_b["authorization_scope"] == "stage_b_task1_development_40_only"
    assert hist_b["execution_commit"] == "9d3ba8e39d194c39155de855160f4469153dafa8"
    assert hist_c["authorized_by"] == "Nirman Khadka"
    assert hist_c["authorization_scope"] == "stage_c_task1_remaining_160_only"
    assert exe["status"] == "stage_c_completed_execution_closed"
    assert sha256_file(ROOT / "docs/protocols/CONTEXT_BUDGET_SWEEP_PROTOCOL_v1.1.md") == PARENT_PROTOCOL_DOCUMENT_SHA256


def test_live_card_generation_fixture_keeps_inference_closed():
    from cac.performance_drop_protocol import assert_performance_drop_card_generation_allowed

    live = {
        "protocol_id": "performance_drop_analysis_protocol",
        "protocol_version": "1.0",
        "performance_drop_protocol_status": "bounded_card_generation_authorized",
        "performance_drop_analysis_authorized": False,
        "performance_drop_card_generation_authorized": True,
        "open_protected_stage_b_c_artifacts": True,
        "open_longhealth": True,
        "extract_question_fields": True,
        "authorized_by": "Nirman Khadka",
        "authorization_scope": "bounded_44_card_generation_question_fields_only",
        "performance_drop_human_review_authorized": False,
        "execute_inference": False,
        "execute_longhealth_inference": False,
        "load_model": False,
        "stage_c_authorized": False,
        "tasks_2_3_authorized": False,
    }
    allowed = assert_performance_drop_card_generation_allowed(live)
    assert allowed["open_longhealth"] is True
    live["load_model"] = True
    with pytest.raises(PerformanceDropProtocolError):
        assert_performance_drop_card_generation_allowed(live)


def test_live_human_review_execution_keeps_ingestion_closed():
    from cac.performance_drop_protocol import assert_performance_drop_human_review_allowed

    live = {
        "protocol_id": "performance_drop_analysis_protocol",
        "protocol_version": "1.0",
        "performance_drop_protocol_status": "performance_drop_human_annotation_authorized_pending_nirman",
        "performance_drop_analysis_authorized": False,
        "performance_drop_card_generation_authorized": False,
        "performance_drop_human_review_authorized": True,
        "human_reviewer": "Nirman Khadka",
        "human_review_scope": "blinded_44_card_packet_only",
        "open_protected_review_packet_by_human": True,
        "annotation_ingestion_authorized": False,
        "open_card_to_item_mapping": False,
        "open_protected_stage_b_c_artifacts": False,
        "open_longhealth": False,
        "extract_question_fields": False,
        "execute_inference": False,
        "execute_longhealth_inference": False,
        "load_model": False,
        "stage_c_authorized": False,
        "tasks_2_3_authorized": False,
        "authorized_by": "Nirman Khadka",
        "authorization_scope": "blinded_44_card_packet_only",
    }
    allowed = assert_performance_drop_human_review_allowed(live)
    assert allowed["performance_drop_human_review_authorized"] is True
    assert allowed["annotation_ingestion_authorized"] is False
    assert allowed["open_longhealth"] is False
    assert allowed["load_model"] is False
    live["load_model"] = True
    with pytest.raises(PerformanceDropProtocolError):
        assert_performance_drop_human_review_allowed(live)


def test_closed_ai_annotation_is_not_human_annotation():
    from cac.performance_drop_protocol import validate_amendment_2

    exe = validate_performance_drop_execution()
    amd = validate_amendment_2()
    assert exe["performance_drop_protocol_status"] == "performance_drop_ai_annotation_approved_exploratory_use_closed"
    assert exe["performance_drop_human_review_authorized"] is False
    assert exe["authorized_by"] is None
    hist = exe["ai_annotation_history"]
    assert hist["annotation_method"] == "AI-assisted"
    assert hist["research_owner"] == "Nirman Khadka"
    assert hist["final_reviewer"] == "Nirman Khadka"
    assert hist["clinician_validated"] is False
    assert hist["human_approved_for_use"] is True
    assert hist["human_reviewed_all_cards"] is True
    assert hist["human_verified"] is True
    assert hist["tool_model"] == "Claude Fable 5.1"
    assert hist["tool_model_id"] == "claude-fable-5-1"
    assert hist["n_cards"] == 44
    assert amd["annotator"]["human_verified"] is True
    from cac.performance_drop_protocol import assert_performance_drop_human_review_allowed

    with pytest.raises(PerformanceDropAuthorizationError):
        assert_performance_drop_human_review_allowed()
