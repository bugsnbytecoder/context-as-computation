"""Confirmation guards for EHRNoteQA Stage E2. No clinical notes."""

from __future__ import annotations

import pytest

from cac.ehrnoteqa_stage_e1 import (
    AuthorizationError,
    assert_confirmation_keys,
    confirmation_decision,
    execute_matrix,
)


def test_development_items_are_rejected():
    assert_confirmation_keys(["conf"], {"conf"}, {"dev"})
    with pytest.raises(AuthorizationError):
        assert_confirmation_keys(["dev"], {"conf"}, {"dev"})


def test_confirmation_matrix_rejects_a_development_item(tmp_path):
    item = {
        "internal_key": "dev",
        "item_sha256": "sha-dev",
        "stratum": "level1|1",
        "construction_status": "ok",
        "document_ids": [1, 2, 3],
        "full_document_tokens": 3,
        "question_sha256": "q",
        "question": "Which color is named?",
        "choices": {"A": "red", "B": "blue", "C": "green", "D": "yellow", "E": "white"},
        "answer": "A",
    }
    with pytest.raises(AuthorizationError):
        execute_matrix(
            [item],
            model_id="llama32_3b",
            conditions=("P_2048", "P_full"),
            checkpoint_dir=tmp_path,
            generate_fn=lambda _ids: {},
            development_keys={"dev"},
            confirmation_keys={"conf"},
            progress_path=tmp_path / "progress.json",
            error_path=tmp_path / "errors.jsonl",
            started=0.0,
            decode_prefix=lambda ids: "",
            tokenizer=None,
            split_role="confirmation",
        )


def _rows(model_id: str, full_correct: bool) -> list[dict]:
    rows = []
    for index in range(40):
        for requested, correct, width in (("P_2048", False, 2048), ("P_full", full_correct, 3000)):
            rows.append(
                {
                    "model_id": model_id,
                    "item_sha256": f"item-{index}",
                    "requested": requested,
                    "effective_document_tokens": width,
                    "full_document_tokens": 3000,
                    "correct": correct,
                    "parser_status": "valid",
                    "technical_status": "success",
                    "stratum": "level2|2",
                }
            )
    return rows


def test_common_benefit_rule_uses_the_frozen_margin():
    rows = _rows("llama32_3b", True) + _rows("llama31_8b", True) + _rows("llama32_1b", True)
    decision = confirmation_decision(rows)
    assert decision["decision"] == "common_long_context_benefit"
    assert decision["models"]["llama32_3b"]["n"] == 40
    assert decision["models"]["llama32_3b"]["holm_corrected_interval"]["low"] > 0


def test_zero_effect_is_not_common_benefit():
    rows = []
    for model_id in ("llama32_3b", "llama31_8b", "llama32_1b"):
        for index in range(40):
            for requested, width in (("P_2048", 2048), ("P_full", 3000)):
                rows.append(
                    {
                        "model_id": model_id,
                        "item_sha256": f"{model_id}-{index}",
                        "requested": requested,
                        "effective_document_tokens": width,
                        "full_document_tokens": 3000,
                        "correct": True,
                        "parser_status": "valid",
                        "technical_status": "success",
                        "stratum": "level1|1",
                    }
                )
    decision = confirmation_decision(rows)
    assert decision["decision"] == "neutral_or_inconclusive"
