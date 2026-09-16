from __future__ import annotations

import json
from pathlib import Path

import pytest

from cac.config import ConfigError, load_config, validate_config
from cac.models import GroqBackend, GroqNotApprovedError, MLXBackend
from cac.registry import get_run, list_runs
from cac.run import ImmutableRunError, assert_run_immutable, prepare_run
from cac.schemas import config_from_dict
from cac.secrets import env_availability, redact

ROOT = Path(__file__).resolve().parents[1]
CFG = ROOT / "configs" / "dummy_validate.json"


def test_config_validation_ok():
    cfg = load_config(CFG)
    assert cfg.model_backend == "dummy"


def test_failure_attribution_synthetic_config():
    cfg = load_config(ROOT / "configs/experiments/failure_attribution_synthetic.json")
    assert cfg.context_method == "span_oracle_padded"
    assert cfg.reserved_patients_allowed is False
    assert cfg.execute_inference is False


def test_neighborhood_synthetic_config():
    cfg = load_config(ROOT / "configs/experiments/bm25_neighborhood_synthetic.json")
    assert cfg.context_method == "bm25_neighbor"
    assert cfg.reserved_patients_allowed is False


def test_3b_reader_config():
    cfg = load_config(ROOT / "configs/experiments/qwen25_3b_reader_comparison_pilot_1.json")
    assert cfg.context_method == "frozen_reader_comparison"
    assert cfg.model_repo == "mlx-community/Qwen2.5-3B-Instruct-4bit"
    assert cfg.groq_approved is False
    assert cfg.reserved_patients_allowed is False


def test_anchor_preserving_config():
    cfg = load_config(ROOT / "configs/experiments/bm25_anchor_preserving_neighbor_pilot_1_qwen25_3b.json")
    assert cfg.context_method == "bm25_anchor_preserving_neighbor"
    assert cfg.reserved_patients_allowed is False
    assert cfg.groq_approved is False


def test_capped_neighbor_config():
    cfg = load_config(ROOT / "configs/experiments/capped_neighbor_bm25_pilot_1.json")
    assert cfg.context_method == "bm25_capped_neighbor"
    assert cfg.reserved_patients_allowed is False
    assert cfg.groq_approved is False
    assert cfg.fixed_run_id == "capped_neighbor_bm25_pilot_1"


def test_config_rejects_groq_without_approval():
    raw = json.loads(CFG.read_text())
    raw["model_backend"] = "groq"
    with pytest.raises(ConfigError):
        validate_config(config_from_dict(raw))


def test_run_dir_immutability():
    dest = prepare_run(load_config(CFG), dry_run=True)
    env = json.loads((dest / "environment.json").read_text())
    assert env["secret_availability"]["GROQ_API_KEY"] in {True, False}
    with pytest.raises(ImmutableRunError):
        assert_run_immutable(dest)


def test_secret_redaction(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "gsk_this_is_not_a_real_key_value")
    dumped = redact({"GROQ_API_KEY": "gsk_this_is_not_a_real_key_value", "ok": "plain"})
    assert dumped["GROQ_API_KEY"] == "<redacted>"
    assert "gsk_" not in json.dumps(dumped)
    assert env_availability()["GROQ_API_KEY"] is True
    hf = redact({"HF_TOKEN": "hf_not_a_real_token_value"})
    assert hf["HF_TOKEN"] == "<redacted>"


def test_backends_do_not_infer():
    with pytest.raises(RuntimeError):
        MLXBackend("mlx-community/Qwen2.5-1.5B-Instruct-4bit", "rev", "4bit").load()
    with pytest.raises(GroqNotApprovedError):
        GroqBackend("unspecified").load()


def test_completed_run_registry():
    ids = {r["run_id"] for r in list_runs()}
    assert "oracle_gate_1_qwen25_1p5b" in ids
    assert "context_baseline_pilot_1" in ids
    assert "stage1_task1_reserved_evaluation_v1_1" in ids
    assert "legacy:oracle_gate_1_qwen25_1p5b" not in ids
    reserved = get_run("stage1_task1_reserved_evaluation_v1_1")
    assert reserved["status"] == "completed"
    assert reserved["overwrite_protected"] is True
    assert reserved["workbook_sheet"] == "Stage 1 Reserved Evaluation"
    assert reserved["zotero_note_key"] == "K9QKURDX"
    assert reserved["audit_zotero_note_key"] == "IGPXZGVW"
    assert reserved["synthesis_zotero_note_key"] == "JW68IUUH"
    assert reserved["synthesis_workbook_sheet"] == "Stage 1 Synthesis"
    assert reserved["policy_status"] == "policy_excluded_preliminary_historical"
    assert reserved["future_execution_blocked"] is True
    assert reserved["synthetic"] is False
    gov = json.loads((ROOT / "artifacts/registry.json").read_text())["model_governance"]
    assert gov["zotero_note_key"] == "PEJZDB5A"
    oracle = get_run("oracle_gate_1_qwen25_1p5b")
    assert oracle["zotero_note_key"] == "XBEBC7TS"
    assert oracle["status"] == "completed"
    assert (ROOT / oracle["artifact_path"] / "metrics.json").is_file()
