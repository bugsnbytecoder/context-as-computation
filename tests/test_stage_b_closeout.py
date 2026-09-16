from __future__ import annotations

import json
from pathlib import Path

import pytest

from cac.context_budget_analysis import (
    NO_PLATEAU_IDENTIFIED,
    adjacent_step_is_plateau,
    plateau_designation,
)
from cac.context_budget_protocol import (
    ContextBudgetAuthorizationError,
    assert_context_budget_execution_allowed,
    assert_stage_a_synthetic_allowed,
    assert_stage_b_allowed,
    assert_tasks_2_3_blocked,
    load_json,
    validate_execution_file,
)
from cac.stage_b_analysis import STAGE_B_INTERPRETATION
from tests.execution_fixtures import stage_b_authorized_execution

ROOT = Path(__file__).resolve().parents[1]
SANITIZED = ROOT / "docs/planning/stage_b_sanitized_aggregates.json"


def test_negative_five_point_change_is_not_a_plateau():
    assert adjacent_step_is_plateau(-5.0) is False
    out = plateau_designation(
        qualified_16k_equivalent=[2048],
        adjacent_gains=[
            {
                "from_budget": 4096,
                "to_budget": 8192,
                "gain_pp": -5.0,
                "below_meaningful_gain": True,
            }
        ],
    )
    assert out["identified"] is False
    assert out["adjacent_descriptive_changes"][0]["is_plateau"] is False
    assert out["adjacent_descriptive_changes"][0]["label"] == "descriptive_adjacent_decline"


def test_no_plateau_without_16k_equivalence():
    out = plateau_designation(
        qualified_16k_equivalent=[],
        adjacent_gains=[
            {"from_budget": 2048, "to_budget": 4096, "gain_pp": 0.5, "below_meaningful_gain": True},
            {"from_budget": 4096, "to_budget": 8192, "gain_pp": -5.0, "below_meaningful_gain": True},
        ],
    )
    assert out["identified"] is False
    assert out["result"] == NO_PLATEAU_IDENTIFIED
    assert out["sixteen_k_equivalence_met"] is False
    assert all(not row["is_plateau"] for row in out["adjacent_descriptive_changes"])


def test_stage_b_closeout_consumes_authorization():
    exe = validate_execution_file()
    assert exe["stage_b_authorization_status"] == "consumed_and_closed"
    assert exe["stage_b_longhealth_authorized"] is False
    assert exe["stage_a_synthetic_authorized"] is False
    with pytest.raises(ContextBudgetAuthorizationError):
        assert_context_budget_execution_allowed()
    with pytest.raises(ContextBudgetAuthorizationError):
        assert_stage_b_allowed()
    with pytest.raises(ContextBudgetAuthorizationError):
        assert_stage_a_synthetic_allowed()
    with pytest.raises(ContextBudgetAuthorizationError, match="Tasks 2/3"):
        assert_tasks_2_3_blocked()
    assert_stage_b_allowed(stage_b_authorized_execution())


def test_frozen_stage_b_aggregates_unchanged():
    raw = json.loads(SANITIZED.read_text())
    acc = raw["analysis"]["accuracy_by_requested_budget"]
    expected = {
        "0": 0.025,
        "512": 0.725,
        "1024": 0.75,
        "2048": 0.8,
        "4096": 0.825,
        "8192": 0.775,
        "16384": 0.8,
    }
    for budget, value in expected.items():
        assert acc[budget]["accuracy"] == value
    assert acc["16384"]["mean_effective_document_tokens"] == 11381.45
    assert raw["analysis"]["sixteen_k_equivalence"]["result"] == (
        "No tested budget met the frozen 16K-equivalence criterion."
    )
    assert raw["analysis"]["sixteen_k_equivalence"]["qualified_requested_budgets"] == []
    assert raw["analysis"]["sixteen_k_equivalence_sensitivity_minus_10pp"]["result"] == 2048
    assert raw["analysis"]["harm_signal"]["threshold_met"] is False
    assert raw["analysis"]["narrative"]["empirical_best_point_estimate_exploratory"] == 4096
    plateau = raw["analysis"]["plateau"]
    assert plateau["identified"] is False
    assert plateau["result"] == NO_PLATEAU_IDENTIFIED
    decline = next(
        row
        for row in plateau["adjacent_descriptive_changes"]
        if row["from_budget"] == 4096 and row["to_budget"] == 8192
    )
    assert decline["is_plateau"] is False
    assert abs(decline["gain_pp"] - (-5.0)) < 1e-9
    blob = json.dumps(raw)
    assert "16384 actual document tokens" not in blob
    wording = raw["analysis"]["narrative"]["requested_16384_wording"]
    assert wording == (
        "the requested 16K condition, representing the maximum available nested context for these records"
    )
    assert raw["analysis"]["narrative"]["requested_16384_max_effective_document_tokens"] == 12379
    assert raw["analysis"]["interpretation"] == STAGE_B_INTERPRETATION
    timing = raw["analysis"]["timing_by_budget"]
    assert timing["2048"]["mean_end_to_end_s"] == 10.540689323004335
    assert timing["16384"]["mean_end_to_end_s"] == 108.78443042305298
    assert timing["16384"]["mean_peak_metal_gb"] == 3.424169410392642
    live = load_json("configs/context_budget_sweep_execution.json")
    assert live["tasks_2_3_authorized"] is False
    assert raw["zotero"]["local_note_content_updated"] is True
    assert raw["zotero"]["live_api_synchronization"] == "pending_http_401"
    assert raw["zotero"]["scientific_results_affected"] is False
