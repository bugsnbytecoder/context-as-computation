from __future__ import annotations

import json
from pathlib import Path

import pytest

from cac.authorization import AuthorizationError, unlock_reserved_execution
from cac.preflight import run_synthetic_preflight
from cac.analysis import (
    answer_without_gold_document_rate,
    complete_case_accuracy,
    compression_metrics,
    conservative_accuracy,
    holm_adjust,
    patient_clustered_bootstrap_accuracy,
)
from tests.fixtures.tokenizer import WhitespaceTokenizer

ROOT = Path(__file__).resolve().parents[1]


def test_unauthorized_execution_does_not_open_payloads(tmp_path):
    opened: list[str] = []
    exe = json.loads((ROOT / "configs/stage1_task1_reserved_execution.json").read_text())
    exe["reserved_evaluation_authorized"] = False
    exe["execute_inference"] = False
    exe["authorized_by"] = None
    exe["authorization_date"] = None
    p = tmp_path / "unauth.json"
    p.write_text(json.dumps(exe))

    def opener(path: Path) -> bytes:
        opened.append(path.name)
        return b"should-not-be-read"

    with pytest.raises(AuthorizationError):
        unlock_reserved_execution(p, require_power=False, min_free_bytes=0)
    assert opened == []


def test_oom_coverage_compression_and_holm():
    rows = [
        {"patient_id": "a", "correct": True, "gold_document_included": True},
        {"patient_id": "a", "correct": False, "oom": True, "gold_document_included": False},
        {"patient_id": "b", "correct": True, "gold_document_included": False},
        {"patient_id": "b", "correct": False, "gold_document_included": True},
    ]
    primary = conservative_accuracy(rows)
    assert primary["n"] == 4
    assert primary["n_success"] == 2
    assert primary["n_oom"] == 1
    assert complete_case_accuracy(rows)["n"] == 3
    proxy = answer_without_gold_document_rate(rows)
    assert proxy["n_without_gold_document"] == 2
    assert proxy["n_correct_without_gold_document"] == 1
    assert proxy["not_hallucination_metric"] is True
    boot = patient_clustered_bootstrap_accuracy(rows, replicates=50)
    assert boot["n_clusters"] == 2
    holm = holm_adjust([("x", 0.04), ("y", 0.01), ("z", 0.20)])
    by = {h["id"]: h["p_holm"] for h in holm}
    assert by["y"] == pytest.approx(0.03)
    assert by["x"] == pytest.approx(0.08)
    assert by["z"] == pytest.approx(0.20)
    comp = compression_metrics(selected_document_tokens=1000, actual_long_document_tokens=8000)
    assert comp["compression_ratio_vs_actual_long"] == 0.125
    assert comp["token_reduction_vs_actual_long"] == 0.875
    assert comp["budget_utilization_2048"] == 1000 / 2048
    assert comp["budget_utilization_16384"] == 8000 / 16384


def test_synthetic_preflight(tmp_path):
    report = run_synthetic_preflight(tmp_path, tokenizer=WhitespaceTokenizer())
    assert report["seven_conditions_resolved"]
    assert report["model_adapters_resolved"]
    assert report["dummy_smoke_ok"]
    assert report["groq_blocked"]
    assert report["overwrite_blocked"]
    assert report["authorization_blocked_before_open"]
    assert report["payloads_opened"] == []
    assert report["predictions_gitignored"]
    assert report["estimates"]["expected_inference_calls"] == 1120 + 320 + 6
    for leftover in (ROOT / "artifacts/runs").glob("preflight_synth_*"):
        if leftover.is_dir():
            import shutil

            shutil.rmtree(leftover)
