from __future__ import annotations

import json
from pathlib import Path

import pytest
from transformers import AutoTokenizer

from cac.llama31_feasibility import (
    OFFICIAL_REPOSITORY,
    SYNTHETIC_ITEM,
    FeasibilityError,
    assert_no_clinical_content,
    assert_official_repository,
    assert_revision_pinned,
    build_nested_document_streams,
    classify_tokenizers,
    memory_decision,
    on_ac_power,
)

ROOT = Path(__file__).resolve().parents[1]
TOK_1B = ROOT / "artifacts" / "models" / "meta-llama-Llama-3.2-1B-Instruct-mlx-4bit"


def test_official_repository_rejects_community_and_fallbacks():
    assert_official_repository(OFFICIAL_REPOSITORY)
    with pytest.raises(FeasibilityError):
        assert_official_repository("mlx-community/Llama-3.1-8B-Instruct-4bit")
    with pytest.raises(FeasibilityError):
        assert_official_repository("ibm-granite/granite-3.3-8b-instruct")
    with pytest.raises(FeasibilityError):
        assert_official_repository("meta-llama/Llama-3.2-3B-Instruct")


def test_revision_must_be_pinned():
    with pytest.raises(FeasibilityError):
        assert_revision_pinned(None)
    with pytest.raises(FeasibilityError):
        assert_revision_pinned("main")
    assert assert_revision_pinned("a" * 40) == "a" * 40


def test_clinical_terms_are_refused():
    assert_no_clinical_content(SYNTHETIC_ITEM["planted_fact"])
    with pytest.raises(FeasibilityError):
        assert_no_clinical_content("a patient note about medication")


def test_memory_thresholds():
    base = dict(
        access_ok=True,
        conversion_ok=True,
        prompts_completed=True,
        truncation_ruled_out=True,
        oom=False,
        critical_pressure=False,
        peak_8k_gb=8.0,
        material_pressure=False,
        tokenizer_class="tokenizer_identical",
        runtime_very_slow=False,
    )
    assert memory_decision(**base) == "PASS"
    assert memory_decision(**{**base, "peak_8k_gb": 11.0}) == "CONDITIONAL_PASS"
    assert memory_decision(**{**base, "peak_8k_gb": 12.1}) == "FAIL"
    assert memory_decision(**{**base, "tokenizer_class": "token_ids_compatible_but_files_differ"}) == "CONDITIONAL_PASS"
    assert memory_decision(**{**base, "oom": True}) == "FAIL"


def test_battery_does_not_authorize_or_block():
    from cac.llama31_feasibility import power_status

    status = power_status("Now drawing from 'Battery Power'\n 20%; discharging")
    assert status["blocks_authorization"] is False
    assert status["on_ac_power"] is False
    assert status["battery_percent"] == 20


def test_verified_calls_are_not_repeated():
    from cac.llama31_feasibility import call_is_verified

    assert call_is_verified({"completed": True, "error": None, "silent_truncation_suspected": False}) is True
    assert call_is_verified({"completed": False, "error": "RuntimeError", "silent_truncation_suspected": False}) is False
    assert call_is_verified(None) is False
    assert on_ac_power("Now drawing from 'AC Power'\n") is True
    assert on_ac_power("Now drawing from 'Battery Power'\n discharging") is False


def test_nested_streams_and_tokenizer_class():
    tokenizer = AutoTokenizer.from_pretrained(TOK_1B, local_files_only=True)
    streams = build_nested_document_streams(tokenizer)
    assert list(streams) == [1024, 4096, 8192]
    ids_1k = streams[1024]["document_token_ids"]
    ids_4k = streams[4096]["document_token_ids"]
    ids_8k = streams[8192]["document_token_ids"]
    assert ids_4k[:1024] == ids_1k
    assert ids_8k[:4096] == ids_4k
    assert streams[1024]["document_tokens"] == 1024
    assert "red marbles" in streams[8192]["document"]
    assert classify_tokenizers(tokenizer, tokenizer, ["town garden clock"]) == "tokenizer_identical"


def test_committed_config_flags_stay_closed_when_present():
    path = ROOT / "configs" / "llama31_8b_synthetic_feasibility.json"
    if not path.is_file():
        pytest.skip("config is written by the preflight phase")
    raw = json.loads(path.read_text())
    assert raw["scientific_execution_authorized"] is False
    assert raw["clinical_access_authorized"] is False
    assert raw["community_conversion_allowed"] is False
    assert raw["official_repository"] == OFFICIAL_REPOSITORY
