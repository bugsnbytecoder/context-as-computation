from __future__ import annotations

import json
from pathlib import Path

import pytest

from cac.quality_aware_load import QualityAwareProtocolError, assert_dataset_path_allowed
from cac.rq3_scale import RQ3ProtocolError, assert_exploratory, assert_tasks_closed, load_protocol

ROOT = Path(__file__).resolve().parents[1]


def test_protocol_is_exploratory_and_closed():
    protocol = load_protocol()
    assert protocol["confirmatory"] is False
    assert protocol["not_a_new_confirmation_set"] is True
    assert protocol["quality_aware_reranker_rerun"] is False
    assert protocol["readers"]["llama_3_2_3b"]["exact_revision"] == "0cb88a4f764b7a12671c53f0838cd831a0843b95"
    assert protocol["readers"]["llama_3_2_1b"]["exact_revision"] == "9213176726f574b556790deb65791e0c5aa438b6"
    assert protocol["statistics"]["bootstrap_seed"] == 20260925
    assert protocol["statistics"]["do_not_select_a_best_budget_from_the_empirical_maximum"] is True
    assert protocol["primary_population"]["budgets"] == [0, 512, 1024, 2048, 4096, 8192, 16384]
    assert protocol["secondary_population"]["question_indices"] == list(range(10, 20))
    assert_exploratory(protocol)
    exe = json.loads((ROOT / "configs/rq3_model_scale_execution.json").read_text())
    assert exe["tasks_2_3_authorized"] is False
    assert exe["open_task2"] is False and exe["open_task3"] is False
    assert exe["external_inference"] is False
    assert_tasks_closed(exe)


def test_tasks_2_and_3_paths_are_refused():
    with pytest.raises(QualityAwareProtocolError):
        assert_dataset_path_allowed(Path("/tmp/Tasks/2/benchmark_v5.json"))
    with pytest.raises(QualityAwareProtocolError):
        assert_dataset_path_allowed(Path("/tmp/not_benchmark.json"))


def test_authorization_flags_cannot_open_tasks():
    with pytest.raises(RQ3ProtocolError):
        assert_tasks_closed({"tasks_2_3_authorized": True, "open_task2": False, "open_task3": False, "external_inference": False})


def test_saved_quality_aware_contrast_is_present():
    blob = json.loads((ROOT / "docs/planning/quality_aware_bm25_sanitized_aggregates.json").read_text())
    contrast = blob["bm25_8192_minus_bm25_4096"]
    assert contrast["seed"] == 20260922
    assert contrast["n_boot"] == 10000
    assert contrast["n_patients"] == 20
    assert contrast["correct_to_incorrect"] == 15
    assert contrast["incorrect_to_correct"] == 12
    assert contrast["estimate"] == pytest.approx(-0.015)
    assert blob["primary_combined_minus_bm25_8192"]["estimate"] == pytest.approx(-0.005)
