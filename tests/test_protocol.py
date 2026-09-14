from __future__ import annotations

import copy
from pathlib import Path

import pytest

from cac.protocol import (
    ORIGINAL_V1_0_CONFIGURATION_SHA256,
    ORIGINAL_V1_0_DOCUMENT_SHA256,
    PROTOCOL_CONFIG_PATH,
    PROTOCOL_PATH,
    ProtocolError,
    load_protocol_config,
    resolve_frozen_condition,
    sha256_file,
    validate_stage1_protocol,
)
from cac.reserved_auth import load_execution_config

ROOT = Path(__file__).resolve().parents[1]


def test_frozen_protocol_validates():
    raw = load_protocol_config()
    validate_stage1_protocol(raw)
    assert raw["protocol_version"] == "1.1"
    assert raw["execute_inference"] is False
    assert raw["reserved_evaluation_authorized"] is False
    assert raw["groq_approved"] is False
    assert len(raw["efficiency"]["timed_conditions"]) == 4
    assert (ROOT / PROTOCOL_PATH).is_file()
    assert (ROOT / PROTOCOL_CONFIG_PATH).is_file()
    text = (ROOT / PROTOCOL_PATH).read_text()
    assert "The correct answer is" not in text
    assert "BEGIN DOCUMENTS" not in text
    assert "increasåing" not in text
    assert "unsupported-answer" not in text
    assert raw["original_v1_0_hashes"]["document_sha256"] == ORIGINAL_V1_0_DOCUMENT_SHA256
    assert raw["original_v1_0_hashes"]["configuration_sha256"] == ORIGINAL_V1_0_CONFIGURATION_SHA256


def test_amended_hashes_match_execution_pin():
    exe = load_execution_config()
    assert sha256_file(ROOT / PROTOCOL_PATH) == exe["amended_protocol_document_sha256"]
    assert sha256_file(ROOT / PROTOCOL_CONFIG_PATH) == exe["amended_protocol_configuration_sha256"]
    assert exe["original_v1_0_document_sha256"] == ORIGINAL_V1_0_DOCUMENT_SHA256
    assert exe["original_v1_0_configuration_sha256"] == ORIGINAL_V1_0_CONFIGURATION_SHA256


def test_seven_conditions_resolve():
    raw = load_protocol_config()
    rows = [resolve_frozen_condition(c, raw) for c in raw["conditions"]]
    assert len(rows) == 7
    assert {r["method_name"] for r in rows} == {
        "bm25_neighbor",
        "bm25",
        "long_context",
        "span_oracle_padded",
    }


def test_protocol_rejects_prohibited_conditions():
    raw = load_protocol_config()
    bad = copy.deepcopy(raw)
    bad["conditions"].append(
        {
            "id": "qwen25_3b_dense_bge_2048",
            "role": "primary",
            "reader": "qwen25_3b",
            "selector": "dense",
            "budget_tokens": 2048,
            "deployable": True,
        }
    )
    with pytest.raises(ProtocolError, match="Unpermitted"):
        validate_stage1_protocol(bad)
    random_ctx = copy.deepcopy(raw)
    random_ctx["conditions"][0]["id"] = "qwen25_3b_random_context_2048"
    with pytest.raises(ProtocolError):
        validate_stage1_protocol(random_ctx)
    groq = copy.deepcopy(raw)
    groq["groq_approved"] = True
    with pytest.raises(ProtocolError, match="Groq"):
        validate_stage1_protocol(groq)
    live = copy.deepcopy(raw)
    live["execute_inference"] = True
    with pytest.raises(ProtocolError, match="inference"):
        validate_stage1_protocol(live)
    oracle = copy.deepcopy(raw)
    for c in oracle["conditions"]:
        if c["id"] == "qwen25_3b_span_oracle_padded":
            c["deployable"] = True
    with pytest.raises(ProtocolError, match="deployable"):
        validate_stage1_protocol(oracle)
