"""PubMedQA gate tests. Raw abstracts are not written into assertions."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from cac.pubmedqa_gate import (
    ADDED_BLOCK_TOKENS,
    PubMedQAGateError,
    assert_inference_disabled,
    identity_hash,
    load_pqa_l,
    load_test_ids,
    official_split,
    repeat_to_tokens,
    sha256_file,
    validate_manipulation,
    validate_population,
)

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "configs" / "pubmedqa_mechanism_v1.json"
REPORT = ROOT / "docs" / "planning" / "pubmedqa_compatibility_gate.json"
DATA = ROOT / "data" / "external" / "pubmedqa" / "ori_pqal.json"
TEST_IDS = ROOT / "data" / "external" / "pubmedqa" / "test_ground_truth.json"
EXPECTED_PQA_SHA = "8b3276be8942ebbd77f3ddcda12c1749bf0e490045a736fd8438ee40cf37a41d"
SOURCE = (ROOT / "cac" / "pubmedqa_gate.py").read_text(encoding="utf-8")


def test_authorization_stays_closed():
    config = json.loads(CONFIG.read_text(encoding="utf-8"))
    assert config["stage_authorized"] == "P0"
    assert config["inference_authorized"] is False
    assert config["development_inference_authorized"] is False
    assert config["confirmation_inference_authorized"] is False
    assert config["model_weight_loading_authorized"] is False
    assert config["ehrnoteqa_access_authorized"] is False
    assert config["staleness_included"] is False
    assert_inference_disabled(config)
    config["confirmation_inference_authorized"] = True
    with pytest.raises(PubMedQAGateError):
        assert_inference_disabled(config)


def test_population_rules_reject_bad_fixtures():
    records = {
        "a": {"QUESTION": "One?", "CONTEXTS": ["North."], "LONG_ANSWER": "Done.", "final_decision": "yes"},
    }
    assert "population is not the 1000 expert items" in validate_population(records)
    broken = {"QUESTION": "", "CONTEXTS": ["East."], "LONG_ANSWER": "Done.", "final_decision": "yes"}
    full = {
        str(i): {"QUESTION": f"Q{i}?", "CONTEXTS": [f"C{i}."], "LONG_ANSWER": "x", "final_decision": "yes"}
        for i in range(999)
    }
    full["missing"] = broken
    assert any(error.startswith("missing_") for error in validate_population(full))
    duplicated = {
        str(i): {"QUESTION": "Same?", "CONTEXTS": [f"C{i}."], "LONG_ANSWER": "x", "final_decision": "yes"}
        for i in range(1000)
    }
    assert "duplicate questions" in validate_population(duplicated)
    with pytest.raises(PubMedQAGateError):
        official_split(records, {"a"})
    assert identity_hash(["b", "a"]) == identity_hash(["b", "a"])
    assert identity_hash(["a", "b"]) != identity_hash(["b", "a"])


def test_split_sizes_when_official_file_is_present():
    if not DATA.is_file():
        pytest.skip("official PQA-L file is not in the local gitignored directory")
    assert sha256_file(DATA) == EXPECTED_PQA_SHA
    records = load_pqa_l(DATA)
    assert validate_population(records) == []
    development, confirmation = official_split(records, load_test_ids(TEST_IDS))
    assert len(development) == len(confirmation) == 500
    assert set(development).isdisjoint(confirmation)
    report = json.loads(REPORT.read_text(encoding="utf-8"))
    assert report["split"]["development_identity_sha256"] == identity_hash(development)
    assert report["split"]["confirmation_identity_sha256"] == identity_hash(confirmation)
    blob = json.dumps(report)
    assert not any(identifier in blob for identifier in list(records)[:5])


def test_report_is_conditional_and_public():
    report = json.loads(REPORT.read_text(encoding="utf-8"))
    assert report["decision"] == "CONDITIONAL_PASS"
    assert report["population"]["n_items"] == 1000
    assert report["population"]["label_counts"] == {"yes": 552, "no": 338, "maybe": 110}
    assert report["tokenization"]["long_context_budget_supported"] is False
    assert report["tokenization"]["models"]["llama32_3b"]["document_tokens"]["share_reaching"]["8192"] == 0.0
    assert report["inference_performed"] is False
    assert report["weights_loaded"] is False
    assert "QUESTION" not in report
    assert "pmid" not in json.dumps(report).lower()


def test_manipulation_validator_and_no_model_runtime():
    folder = ROOT / "artifacts" / "models" / "meta-llama-Llama-3.2-3B-Instruct-mlx-4bit"
    if not (folder / "tokenizer.json").is_file():
        pytest.skip("local tokenizer is not present")
    from transformers import AutoTokenizer

    tokenizer = AutoTokenizer.from_pretrained(folder, local_files_only=True)
    original = "The orchard count is four."
    neutral = original + repeat_to_tokens(tokenizer, "The marble clock sits in the orchard.", ADDED_BLOCK_TOKENS)
    irrelevant = original + repeat_to_tokens(tokenizer, "The garden book rests beside the copper lamp.", ADDED_BLOCK_TOKENS)
    contradiction = original + repeat_to_tokens(tokenizer, "The registry states the opposite count.", ADDED_BLOCK_TOKENS)
    late = repeat_to_tokens(tokenizer, "The marble clock sits in the orchard.", ADDED_BLOCK_TOKENS) + original
    errors = validate_manipulation(
        original,
        "How many clocks?",
        "yes",
        {"neutral": neutral, "contradiction": contradiction, "irrelevant": irrelevant, "evidence_late": late},
        tokenizer,
    )
    assert errors == []
    leaked = dict(contradiction=original + " yes " + repeat_to_tokens(tokenizer, "The marble clock sits in the orchard.", 64))
    assert validate_manipulation(original, "How many clocks?", "yes", {"contradiction": leaked["contradiction"]}, tokenizer)
    assert "mlx_lm" not in SOURCE
    assert "physionet.org" not in SOURCE
    assert "safetensors" not in SOURCE
    text = (ROOT / "docs" / "planning" / "pubmedqa_compatibility_gate.json").read_text(encoding="utf-8")
    assert "The orchard count" not in text
