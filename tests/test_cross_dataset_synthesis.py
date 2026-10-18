"""Locks the existing-results synthesis. It does not read checkpoints or call a model."""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PLANNING = ROOT / "docs" / "planning"


def test_synthesis_uses_saved_confirmation_and_stays_exploratory():
    payload = json.loads((PLANNING / "cross_dataset_synthesis_v1.json").read_text(encoding="utf-8"))
    e2 = json.loads((PLANNING / "ehrnoteqa_stage_e2_aggregates.json").read_text(encoding="utf-8"))
    assert payload["new_inference"] is False
    assert payload["new_dataset"] is False
    assert payload["observations_pooled_across_datasets"] is False
    assert payload["central_hypothesis_status"] == "not_supported"
    assert payload["future_experiment_authorized"] is False
    assert payload["ehrnoteqa_confirmation"]["patients"] == 770
    assert payload["ehrnoteqa_confirmation"]["primary_n"] == 547
    assert payload["ehrnoteqa_confirmation"]["decision"] == "common_long_context_benefit"
    assert payload["longhealth_stage_c_3b"]["max_minus_2048_point_difference"] == 0
    assert payload["source_sha256"]["docs/protocols/EHRNOTEQA_CONTEXT_AMOUNT_PROTOCOL_v1.md"].startswith("afddefb8")
    for model_id in ("llama32_1b", "llama32_3b", "llama31_8b"):
        assert payload["ehrnoteqa_confirmation"]["effects"][model_id]["difference"] == e2["decision"]["models"][model_id]["difference"]
    policy = payload["adaptive_policy"]
    assert policy["label"] == "post_hoc_exploratory"
    assert policy["not_confirmation"] is True
    assert policy["not_an_optimized_selector"] is True
    assert policy["not_a_validated_deployment_policy"] is True
    assert policy["frozen_before_stage_e2"] is False
    assert policy["models"]["llama32_3b"]["level_policy"]["correct"] == 589
    assert policy["models"]["llama31_8b"]["level_policy"]["correct"] == 627
    text = json.dumps(payload)
    for forbidden in ("raw_output", "patient_id", "BEGIN DOCUMENTS", "/Users/", "choice_A"):
        assert forbidden not in text
