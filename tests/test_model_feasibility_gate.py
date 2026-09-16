from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

from cac.model_policy import assert_weight_load_allowed

ROOT = Path(__file__).resolve().parents[1]


def _load_script():
    path = ROOT / "scripts" / "compliant_model_feasibility_gate.py"
    spec = importlib.util.spec_from_file_location("feasibility_gate_script", path)
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    return mod


def test_feasibility_script_refuses_longhealth_paths():
    mod = _load_script()
    with pytest.raises(RuntimeError, match="restricted"):
        mod._assert_synthetic_only("inspection/LongHealth/data/benchmark_v5.json")
    assert "benchmark_v5.json" in mod.FORBIDDEN_SUBSTR


def test_granite_identifier_allowed_for_load_policy():
    assert_weight_load_allowed("ibm-granite/granite-3.3-2b-instruct", "707f574c62054322f6b5b04b6d075f0a8f05e0f0")


def test_llama_identifier_allowed_for_load_policy():
    assert_weight_load_allowed("meta-llama/Llama-3.2-3B-Instruct", "0cb88a4f764b7a12671c53f0838cd831a0843b95")


def test_selected_primary_is_not_scientific_approval():
    raw = json.loads((ROOT / "configs/model_governance/selected_primary.json").read_text())
    assert raw["approval_status"] == "feasibility_gate_selected"
    assert raw["scientific_execution_approved"] is False
    assert raw["selected_primary"]["official_model_repository"] == "meta-llama/Llama-3.2-3B-Instruct"
    assert raw["selected_primary"]["exact_revision"] == "0cb88a4f764b7a12671c53f0838cd831a0843b95"
    assert raw["llama_3_2_3b_status"] == "feasibility_passed_preferred_primary"
    assert "stage b unauthorized" in raw["note"].lower()
    assert "scientific execution unauthorized" in raw["note"].lower()
    assert "qwen" not in raw["selected_primary"]["official_model_repository"].lower()
