import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_pubmedqa_closeout_is_final_and_closed():
    closeout = json.loads((ROOT / "docs" / "planning" / "pubmedqa_closeout.json").read_text())
    flags = json.loads((ROOT / "configs" / "pubmedqa_manipulation_authorization.json").read_text())
    assert closeout["status"] == "pubmedqa_matched_control_feasibility_failed_execution_closed"
    assert flags["status"] == closeout["status"]
    assert closeout["tier_a_minimum"] == 250
    assert closeout["tier_a_count"] == 66
    assert closeout["inference_performed"] is False
    assert closeout["confirmation_opened_for_closeout"] is False
    assert closeout["counts_as_completed_model_evaluation"] is False
    for name in (
        "inference_authorized",
        "scientific_execution_authorized",
        "development_inference_authorized",
        "confirmation_inference_authorized",
        "model_weight_loading_authorized",
        "confirmation_access_authorized",
        "ehrnoteqa_access_authorized",
        "mimic_access_authorized",
        "longhealth_reopen_authorized",
        "tier_a_inference_authorized",
        "development_construction_authorized",
        "matched_control_repair_authorized",
    ):
        assert flags[name] is False
    protocol = (ROOT / "docs" / "protocols" / "PUBMEDQA_MECHANISM_PROTOCOL_v1.md").read_bytes()
    config = (ROOT / "configs" / "pubmedqa_mechanism_v1.json").read_bytes()
    import hashlib
    assert hashlib.sha256(protocol).hexdigest() == closeout["protocol_sha256"]
    assert hashlib.sha256(config).hexdigest() == closeout["frozen_config_sha256"]
    report = (ROOT / "docs" / "planning" / "PUBMEDQA_CLOSEOUT.md").read_text(encoding="utf-8")
    assert "feasibility" in report
    assert "no effect" in report
    for banned in ("HF_TOKEN", "BEGIN DOCUMENTS", "safetensors", "test_ground_truth"):
        assert banned not in report
