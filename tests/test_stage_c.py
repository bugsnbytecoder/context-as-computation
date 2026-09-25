from __future__ import annotations

import json
from pathlib import Path

import pytest

from cac.context_budget_protocol import (
    ContextBudgetAuthorizationError,
    ContextBudgetProtocolError,
    assert_stage_b_allowed,
    assert_stage_c_allowed,
    assert_tasks_2_3_blocked,
    validate_execution_file,
)
from cac.stage_b_load import DEV_PATIENTS
from cac.stage_c_load import (
    RESERVED_PATIENTS,
    load_stage_c_task1_remaining160,
    verify_frozen_stage_c_split,
)
from cac.stage_c_runner import run_stage_c
from tests.execution_fixtures import stage_b_authorized_execution, stage_c_authorized_execution
from tests.fixtures.tokenizer import WhitespaceTokenizer
from tests.test_stage_b import dummy_generate

ROOT = Path(__file__).resolve().parents[1]
SYNTH_DATA = ROOT / "tests/fixtures/synthetic_longhealth.json"
SYNTH_CSV = ROOT / "tests/fixtures/synthetic_answer_locations.csv"
SYNTH_SPLIT = ROOT / "tests/fixtures/synthetic_split.json"
PROD_SPLIT = ROOT / "data/manifests/dev_reserved_split.json"


def test_frozen_stage_c_split_is_160_from_16_non_stage_b_patients():
    split = json.loads(PROD_SPLIT.read_text())
    verify_frozen_stage_c_split(split)
    assert len(split["reserved_patients"]) == 16
    assert len(split["reserved_patients"]) * 10 == 160
    assert set(split["reserved_patients"]).isdisjoint(DEV_PATIENTS)
    assert list(split["reserved_patients"]) == list(RESERVED_PATIENTS)


def test_stage_c_closeout_consumes_authorization():
    exe = validate_execution_file()
    assert exe["stage_c_authorization_status"] == "consumed_and_closed"
    assert exe["stage_c_authorized"] is False
    assert exe["scientific_execution_authorized"] is False
    assert exe["execute_inference"] is False
    assert exe["execute_longhealth_inference"] is False
    assert exe["open_longhealth"] is False
    assert exe["authorized_by"] is None
    assert_stage_c_allowed(stage_c_authorized_execution())
    with pytest.raises(ContextBudgetAuthorizationError):
        assert_stage_c_allowed()
    with pytest.raises(ContextBudgetAuthorizationError):
        assert_stage_b_allowed()
    with pytest.raises(ContextBudgetAuthorizationError, match="Tasks 2/3"):
        assert_tasks_2_3_blocked()
    with pytest.raises(ContextBudgetAuthorizationError):
        assert_stage_c_allowed(stage_b_authorized_execution())


def test_stage_c_loader_excludes_stage_b_and_task23(tmp_path):
    raw = json.loads(SYNTH_DATA.read_text())
    raw["patient_01"]["questions"].append(
        {
            "No": 10,
            "question": "task23-must-not-load",
            "answer_a": "a",
            "answer_b": "b",
            "answer_c": "c",
            "answer_d": "d",
            "answer_e": "e",
            "correct": "a",
            "answer_location": {"text_0": "x"},
        }
    )
    data_path = tmp_path / "bench.json"
    data_path.write_text(json.dumps(raw))
    bundle, _csv_rows = load_stage_c_task1_remaining160(
        data_path,
        SYNTH_SPLIT,
        SYNTH_CSV,
        authorized_patients=["patient_01"],
        question_nos=(0,),
        execution=stage_c_authorized_execution(),
    )
    assert list(bundle.patients) == ["patient_01"]
    assert len(bundle.items) == 1
    assert bundle.items[0]["question_no"] == 0
    assert "patient_02" not in bundle.patients
    with pytest.raises(ContextBudgetProtocolError, match="Stage B"):
        load_stage_c_task1_remaining160(
            data_path,
            SYNTH_SPLIT,
            SYNTH_CSV,
            authorized_patients=["patient_02"],
            question_nos=(0,),
            execution=stage_c_authorized_execution(),
        )


def test_stage_c_dummy_matrix(tmp_path):
    tok = WhitespaceTokenizer()
    out = run_stage_c(
        run_dir=tmp_path / "run",
        generate_fn=dummy_generate,
        tokenizer=tok,
        model=None,
        load_model=False,
        dataset_path=SYNTH_DATA,
        csv_path=SYNTH_CSV,
        split_path=SYNTH_SPLIT,
        authorized_patients=["patient_01"],
        question_nos=(0,),
        do_timing=True,
        skip_preflight=True,
        execution=stage_c_authorized_execution(),
    )
    assert out["n_items"] == 1
    assert out["n_patients"] == 1
    assert out["stage"] == "C"
    assert out["stage_b_patients_excluded"] is True
    assert out["pooled_200_item_analysis"]["performed"] is False
    assert out["analysis"]["accuracy_by_requested_budget"]["0"]["n"] == 1
    blob = json.dumps(json.loads((tmp_path / "run" / "metrics.json").read_text()))
    assert "Must not be loaded" not in blob
    assert "task23-must-not-load" not in blob


def test_frozen_stage_c_aggregates_unchanged():
    raw = json.loads((ROOT / "docs/planning/stage_c_sanitized_aggregates.json").read_text())
    acc = raw["analysis"]["accuracy_by_requested_budget"]
    expected = {
        "0": 0.05,
        "512": 0.63125,
        "1024": 0.6875,
        "2048": 0.70625,
        "4096": 0.70625,
        "8192": 0.675,
        "16384": 0.70625,
    }
    for budget, value in expected.items():
        assert acc[budget]["accuracy"] == value
    assert raw["n_items"] == 160
    assert raw["n_patients"] == 16
    assert raw["stage_b_patients_excluded"] is True
    assert set(raw["patient_ids"]).isdisjoint(DEV_PATIENTS)
    assert raw["analysis"]["collapse"] == {"n_requested": 1120, "n_unique": 1120}
    assert raw["analysis"]["sixteen_k_equivalence"]["result"] == (
        "No tested budget met the frozen 16K-equivalence criterion."
    )
    assert raw["analysis"]["sixteen_k_equivalence_sensitivity_minus_10pp"]["result"] == 1024
    assert raw["analysis"]["harm_signal"]["threshold_met"] is False
    assert raw["analysis"]["plateau"]["identified"] is False
    assert raw["analysis"]["plateau"]["result"] == (
        "No plateau was identified under the frozen protocol definition."
    )
    assert raw["analysis"]["narrative"]["empirical_best_point_estimate_exploratory"] == 2048
    assert raw["analysis"]["narrative"]["requested_16384_max_effective_document_tokens"] == 12642
    assert raw["pooled_200_item_analysis"]["performed"] is False
    assert raw["no_silent_truncation_verified"] is True
    live = json.loads((ROOT / "configs/context_budget_sweep_execution.json").read_text())
    assert live["stage_c_authorized"] is False
    assert live["tasks_2_3_authorized"] is False
    assert live["performance_drop_analysis_authorized"] is False
    assert live["open_protected_stage_b_c_artifacts"] is False
    assert raw["zotero"]["live_api_synchronization"] == "pending_http_401"
