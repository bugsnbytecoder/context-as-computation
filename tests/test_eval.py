from __future__ import annotations

from cac.evaluate import aggregate_accuracy, categorize, document_inclusion, failure_table, score_prediction, wilson_interval
from cac.parse import parse_letter
from cac.prompts import build_messages, render_user_prompt

ITEM = {
    "item_id": "patient_02_q00",
    "patient_id": "patient_02",
    "question": "Which tokens?",
    "answer_a": "alpha",
    "answer_b": "beta",
    "answer_c": "gamma",
    "answer_d": "delta",
    "answer_e": "epsilon",
    "correct_text": "alpha",
}


def test_prompt_render():
    user = render_user_prompt(ITEM, "DOC")
    assert "Which tokens?" in user
    assert build_messages(ITEM, "DOC")[0]["role"] == "system"


def test_parse_valid_and_invalid():
    assert parse_letter("The correct answer is B: beta") == ("B", "valid")
    letter, status = parse_letter("The correct answer is A. The correct answer is B.")
    assert letter is None and status == "invalid"
    assert parse_letter("")[1] == "invalid"


def test_accuracy_and_wilson():
    rows = [score_prediction(ITEM, "The correct answer is A: alpha"), score_prediction(ITEM, "nope")]
    agg = aggregate_accuracy(rows)
    assert agg["n_correct"] == 1
    lo, hi = wilson_interval(1, 2)
    assert 0 <= lo <= hi <= 1


def test_failure_categories_and_evidence():
    assert document_inclusion(["text_0"], ["text_0"])["any_gold"] is True
    row = {"any_gold": True, "correct": False, "validity": "valid", "technical_error": None}
    assert categorize(row) == "gold_evidence_present_and_incorrect"
    table = failure_table([row, {**row, "correct": True}])
    assert table["gold_evidence_present_and_incorrect"] == 1
