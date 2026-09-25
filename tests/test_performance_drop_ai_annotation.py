from __future__ import annotations

import json
from pathlib import Path

import pytest

from cac.performance_drop_ai_annotation import (
    aggregate,
    assert_cautious_language,
    join_with_mapping,
    render_prompt,
    validate_first_pass,
    validate_second_pass,
)
from cac.performance_drop_protocol import (
    ANNOTATION_CATEGORIES,
    STAGED_FIRST_PASS_PROMPT_SHA256,
    STAGED_SECOND_PASS_PROMPT_SHA256,
    validate_amendment_2,
)
from cac.performance_drop_review import EXPECTED_CARD_IDS

ROOT = Path(__file__).resolve().parents[1]
CODEBOOK_HASH = "8957f98eb6f9028237e995a8cc72f6d3676a8ca352a2b0c6ee8a74a3c132f00d"


def _status(primary: str) -> dict[str, str]:
    return {c: ("present" if c == primary else "absent") for c in ANNOTATION_CATEGORIES}


def synthetic_first(card_id: str, primary: str = "irrelevant") -> dict:
    return {
        "card_id": card_id,
        "pass": "first",
        "annotation_source": "frontier_model",
        "model_id": "test-model",
        "prompt_hash": STAGED_FIRST_PASS_PROMPT_SHA256,
        "codebook_hash": CODEBOOK_HASH,
        "annotation_timestamp": "2026-09-21T00:00:00Z",
        "category_status": _status(primary),
        "primary_label": primary,
        "secondary_labels": [],
        "uncertain": False,
        "confidence": "medium",
        "short_explanation": "Synthetic added block is off topic relative to the question.",
        "human_approved": False,
    }


def synthetic_second(card_id: str, first: dict, *, agree: bool = True) -> dict:
    primary = first["primary_label"] if agree else "redundant"
    return {
        "card_id": card_id,
        "pass": "second",
        "annotation_source": "frontier_model",
        "review_kind": "same_model_consistency_review",
        "model_id": "test-model",
        "prompt_hash": STAGED_SECOND_PASS_PROMPT_SHA256,
        "codebook_hash": CODEBOOK_HASH,
        "annotation_timestamp": "2026-09-21T00:01:00Z",
        "agrees_with_first": agree,
        "final_category_status": _status(primary),
        "final_primary_label": primary,
        "final_secondary_labels": [],
        "final_uncertain": False,
        "final_confidence": "medium",
        "change_reason": "" if agree else "Added block is repeated rather than off topic.",
        "flag_for_nirman": not agree,
        "human_approved": False,
    }


def test_amendment_2_and_prompts_are_frozen():
    amd = validate_amendment_2()
    assert amd["annotator"]["annotation_method"] == "AI-assisted"
    assert amd["annotator"]["research_owner"] == "Nirman Khadka"
    assert amd["annotator"]["final_reviewer"] == "Nirman Khadka"
    assert amd["annotator"]["clinician_validated"] is False
    assert amd["annotator"]["human_approved_for_use"] is True
    assert amd["annotator"]["human_reviewed_all_cards"] is True
    assert amd["annotator"]["human_verified"] is True
    assert amd["annotator"]["tool_model"] == "Claude Fable 5.1"
    assert amd["annotator"]["tool_model_id"] == "claude-fable-5-1"
    first = (ROOT / "docs/protocols/performance_drop_ai_annotation_prompts/first_pass_prompt_template.txt").read_text()
    second = (ROOT / "docs/protocols/performance_drop_ai_annotation_prompts/second_pass_prompt_template.txt").read_text()
    assert "{CARD_FILE}" in first and "{CODEBOOK_FILE}" in first
    assert "{FIRST_PASS_FILE}" in second
    filled = render_prompt(
        first,
        CARD_FILE="x",
        CODEBOOK_FILE="y",
        OUTPUT_FILE="z",
        CARD_ID="CARD-001",
        MODEL_ID="m",
        PROMPT_HASH="h",
        CODEBOOK_HASH="c",
    )
    assert "{CARD_FILE}" not in filled


def test_first_and_second_pass_rules_on_synthetic_records():
    first = synthetic_first("CARD-001")
    assert validate_first_pass(first, card_id="CARD-001", prompt_hash=STAGED_FIRST_PASS_PROMPT_SHA256, codebook_hash=CODEBOOK_HASH) == []
    bad = dict(first, category_status=_status("redundant"))
    assert validate_first_pass(bad, card_id="CARD-001", prompt_hash=STAGED_FIRST_PASS_PROMPT_SHA256, codebook_hash=CODEBOOK_HASH)
    second = synthetic_second("CARD-001", first, agree=True)
    assert validate_second_pass(second, first, card_id="CARD-001", prompt_hash=STAGED_SECOND_PASS_PROMPT_SHA256, codebook_hash=CODEBOOK_HASH) == []
    changed = synthetic_second("CARD-001", first, agree=False)
    assert validate_second_pass(changed, first, card_id="CARD-001", prompt_hash=STAGED_SECOND_PASS_PROMPT_SHA256, codebook_hash=CODEBOOK_HASH) == []
    lying = dict(changed, agrees_with_first=True)
    assert validate_second_pass(lying, first, card_id="CARD-001", prompt_hash=STAGED_SECOND_PASS_PROMPT_SHA256, codebook_hash=CODEBOOK_HASH)


def test_synthetic_join_and_aggregates():
    first = {}
    for i, cid in enumerate(EXPECTED_CARD_IDS, start=1):
        primary = "added_answer_relevant" if 18 <= i <= 27 else "irrelevant"
        first[cid] = synthetic_first(cid, primary)
    second = {cid: synthetic_second(cid, first[cid], agree=True) for cid in EXPECTED_CARD_IDS}
    mapping = {
        "cards": [
            {
                "card_id": cid,
                "comparison_group": (
                    "primary_correct_to_incorrect"
                    if i <= 17
                    else "reverse_incorrect_to_correct"
                    if i <= 27
                    else "matched_stable_correct"
                ),
            }
            for i, cid in enumerate(EXPECTED_CARD_IDS, start=1)
        ]
    }
    rows = join_with_mapping(first, second, mapping)
    agg = aggregate(rows)
    assert agg["n_cards"] == 44
    assert agg["groups"]["primary_correct_to_incorrect"]["n"] == 17
    assert agg["consistency_review"]["n_changed"] == 0


def test_cautious_language_and_sanitized_results_file():
    with pytest.raises(Exception):
        assert_cautious_language("This proved a clinically validated cause.")
    text = (ROOT / "docs/results/performance_drop_ai_annotation_sanitized_results.md").read_text()
    assert "final reviewed labels" in text.lower() or "qualitative coding" in text.lower()
    assert "Claude Fable" not in text
    assert "claude-fable-5-1" not in text
    blob = json.loads((ROOT / "docs/planning/performance_drop_ai_annotation_sanitized_aggregates.json").read_text())
    assert blob["n_cards"] == 44
    assert blob["annotation_method"] == "AI-assisted"
    assert blob["research_owner"] == "Nirman Khadka"
    assert blob["final_reviewer"] == "Nirman Khadka"
    assert blob["human_verified"] is True
    assert blob["human_reviewed_all_cards"] is True
    assert blob["clinician_validated"] is False
    assert blob["human_approved_for_use"] is True
    assert "Claude Fable" not in json.dumps(blob)
    assert "claude-fable-5-1" not in json.dumps(blob)
    assert "frontier_model" not in json.dumps(blob)
    dumped = json.dumps(blob)
    assert "BEGIN DOCUMENTS" not in dumped
    assert "patient_" not in dumped


def test_committed_ai_annotation_files_omit_card_payloads():
    files = [
        ROOT / "docs/protocols/PERFORMANCE_DROP_ANALYSIS_PROTOCOL_AMENDMENT_2.md",
        ROOT / "docs/protocols/PERFORMANCE_DROP_AI_ANNOTATION_MODEL_GOVERNANCE.md",
        ROOT / "docs/planning/PERFORMANCE_DROP_AI_ANNOTATION.md",
        ROOT / "docs/results/performance_drop_ai_annotation_sanitized_results.md",
        ROOT / "cac/performance_drop_ai_annotation.py",
        ROOT / "scripts/performance_drop_ai_annotation.py",
        ROOT / "configs/performance_drop_analysis_amendment_2.json",
    ]
    for path in files:
        raw = path.read_text(encoding="utf-8")
        assert "The correct answer is" not in raw
        assert "card_to_item.json" not in raw
        assert "review_mapping_v1" not in raw
        assert "artifacts/performance_drop/" not in raw
        assert "benchmark_v5" not in raw
        if path.name != "performance_drop_ai_annotation.py":
            assert "BEGIN DOCUMENTS" not in raw
