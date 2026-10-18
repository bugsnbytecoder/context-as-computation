import json

import pytest

from cac.synthetic_explanation import (
    BUDGET,
    EVIDENCE,
    GOLD,
    SEED,
    build_fixtures,
    call_identity,
    call_is_verified,
    classify_tokenizer_fairness,
    validate_fixtures,
    write_call_unless_verified,
)


def _tokenizer():
    transformers = pytest.importorskip("transformers")
    from pathlib import Path

    path = Path("artifacts/models/meta-llama-Llama-3.2-3B-Instruct-mlx-4bit")
    if not path.exists():
        pytest.skip("local Llama tokenizer is absent")
    return transformers.AutoTokenizer.from_pretrained(path, local_files_only=True)


def _fixtures():
    tokenizer = _tokenizer()
    fixtures = build_fixtures(tokenizer)
    evidence = tokenizer.encode(EVIDENCE, add_special_tokens=False)
    errors = validate_fixtures(fixtures, evidence_ids=evidence)
    assert errors == []
    return fixtures, evidence


def test_eight_manipulations_and_fixed_budgets():
    fixtures, _ = _fixtures()
    names = {item["manipulation"] for item in fixtures}
    assert names == {
        "context_length",
        "irrelevance",
        "redundancy",
        "staleness",
        "contradiction",
        "evidence_position",
        "evidence_dispersion",
        "lexical_lure",
    }
    fixed = [item for item in fixtures if item["manipulation"] != "context_length"]
    assert {item["requested_document_tokens"] for item in fixed} == {BUDGET}
    assert {len(item["document_token_ids"]) for item in fixed} == {BUDGET}


def test_nested_lengths_keep_evidence_and_gold():
    fixtures, evidence = _fixtures()
    by_id = {item["condition_id"]: item for item in fixtures}
    assert by_id["length_1024"]["document_token_ids"] == by_id["length_4096"]["document_token_ids"][:1024]
    assert by_id["length_4096"]["document_token_ids"] == by_id["length_8192"]["document_token_ids"][:4096]
    for item in fixtures:
        assert item["gold"] == GOLD
        assert EVIDENCE in item["document_text"] or item["manipulation"] == "evidence_dispersion"


def test_position_dispersion_and_lure():
    fixtures, evidence = _fixtures()
    by_id = {item["condition_id"]: item for item in fixtures}
    assert by_id["position_beginning"]["evidence_span"][0] == 0
    assert by_id["position_end"]["evidence_span"][0] == BUDGET - len(evidence) - 1
    assert by_id["position_end"]["evidence_span"][1] >= int(BUDGET * 0.99)
    pieces = [
        by_id["dispersion_distributed"]["document_token_ids"][a:b]
        for a, b in by_id["dispersion_distributed"]["evidence_spans"]
    ]
    assert [token for piece in pieces for token in piece] == evidence
    assert " green" in by_id["lure_modified"]["document_text"]
    assert "green marbles" not in by_id["lure_modified"]["document_text"]


def test_rebuild_is_deterministic_and_nonclinical():
    tokenizer = _tokenizer()
    first = build_fixtures(tokenizer)
    second = build_fixtures(tokenizer)
    assert [item["document_token_ids"] for item in first] == [item["document_token_ids"] for item in second]
    assert {item["seed"] for item in first} == {SEED}
    blob = "\n".join(item["document_text"] for item in first).lower()
    for term in ("patient", "disease", "hospital", "longhealth", "mimic", "ehrnote"):
        assert term not in blob


def test_tokenizer_fairness_classification():
    tokenizer = _tokenizer()
    fixtures = build_fixtures(tokenizer)
    same = classify_tokenizer_fairness(
        {item["condition_id"]: item["document_token_ids"] for item in fixtures},
        {"same": tokenizer},
    )
    assert same["exact_token_equality"] is True
    assert same["rule"] == "identical_context_token_ids"


def test_checkpoint_skips_verified_and_does_not_overwrite(tmp_path):
    condition = {
        "condition_id": "length_1024",
        "seed": SEED,
        "gold": GOLD,
        "requested_document_tokens": 4,
        "document_token_ids": [1, 2, 3, 4],
    }
    identity = call_identity("llama32_1b", condition)
    payload = {"completed": True, "error": None, "silent_truncation": False, "identity": identity, "parsed_answer": "A"}
    path = tmp_path / "call.json"
    kept = write_call_unless_verified(path, payload, identity)
    assert call_is_verified(kept, identity)
    again = write_call_unless_verified(
        path,
        {"completed": False, "error": "should-not-replace", "silent_truncation": True, "identity": "nope"},
        identity,
    )
    assert again["parsed_answer"] == "A"
    assert json.loads(path.read_text())["identity"] == identity
    assert not call_is_verified({"completed": True, "error": None, "silent_truncation": True, "identity": identity}, identity)


def test_clinical_flags_remain_closed():
    payload = json.loads(open("configs/synthetic_explanation_validation.json").read())
    for key in (
        "scientific_execution_authorized",
        "clinical_access_authorized",
        "longhealth_authorized",
        "ehrnoteqa_authorized",
        "mimic_authorized",
    ):
        assert payload[key] is False
