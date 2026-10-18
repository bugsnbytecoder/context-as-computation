"""Checks for the explanation and generalization draft protocol."""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "configs" / "explanation_generalization_protocol_draft_v1.json"
PROTOCOL = ROOT / "docs" / "protocols" / "EXPLANATION_AND_GENERALIZATION_PROTOCOL_DRAFT_v1.md"
ROADMAP = ROOT / "docs" / "planning" / "explanation_generalization_roadmap_matrix.json"
MODELS = ROOT / "docs" / "planning" / "larger_model_candidate_matrix.json"

FALSE_FLAGS = [
    "scientific_execution_authorized",
    "execute_inference",
    "open_longhealth",
    "download_ehrnoteqa",
    "open_ehrnoteqa_content",
    "download_model",
    "load_model",
    "annotation_authorized",
    "corruption_generation_authorized",
    "retrieval_experiment_authorized",
    "open_task2",
    "open_task3",
    "accept_dua",
    "larger_model_download_authorized",
    "external_dataset_download_authorized",
    "budget_8k_frozen_for_ehrnoteqa",
    "non_inferiority_margin_frozen",
    "gap_closed_calculated",
    "hallucination_measured_by_ae_parser",
]


def test_protocol_flags_are_closed_and_fields_exist():
    payload = json.loads(CONFIG.read_text())
    assert payload["status"] == "draft_not_authorized"
    assert payload["oracle_status"] == "blocked"
    for flag in FALSE_FLAGS:
        assert payload[flag] is False
    assert "explanation" in payload["professor_direction"].lower()
    assert "generalization" in payload["professor_direction"].lower()
    assert payload["research_questions"]["RQ1"] == "partially_completed"
    assert payload["research_questions"]["RQ2"] == "contradicted_by_results"
    assert payload["research_questions"]["RQ4"] == "not_completed"
    assert payload["decision_gates"]["gate_5_proposed_selector"] == "contradicted_by_results"
    assert "length_only" in payload["corruption_factors"]
    assert "lexical_lure" in payload["corruption_factors"]
    assert set(payload["intensity_levels"]) == {"none", "low", "medium", "high"}
    text = PROTOCOL.read_text()
    assert "draft_not_authorized" in text
    assert "Oracle status: blocked." in text
    assert "does not measure hallucination" in text


def test_roadmap_and_model_matrix_stay_closed():
    roadmap = json.loads(ROADMAP.read_text())
    assert roadmap["execution_authorized"] is False
    assert len(roadmap["stages"]) == 6
    for stage in roadmap["stages"]:
        assert stage["clinical_inference"] is False
    models = json.loads(MODELS.read_text())
    assert models["weights_downloaded"] is False
    assert models["license_accepted"] is False
    assert models["primary_candidate_id"] == "llama31_8b_instruct"
    assert models["fallback_candidate_id"] == "granite33_8b_instruct"
    by_id = {row["id"]: row for row in models["candidates"]}
    assert by_id["mistral_7b_instruct_v03"]["context_length_verified"] is False
    assert by_id["llama31_8b_instruct"]["revision"] is None
