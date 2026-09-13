from __future__ import annotations

from cac.attribution import apply_decision_rule, assign_span_category, count_categories, paired_outcomes
from cac.coverage import gold_document_char_selection, item_coverage
from cac.intervals import CharInterval
from cac.offsets import WhitespaceOffsetTokenizer, pad_token_span, token_span_to_chars
from cac.secrets import redact
from cac.span_oracle import construct_padded_context, validate_prompt_length


def test_overlap_full_partial_and_document_only():
    gold = [CharInterval("text_0", 10, 20, "csv")]
    full = item_coverage(gold, [CharInterval("text_0", 0, 30, "sel")], ["text_0"], ["text_0"])
    assert full["full_intervals_covered"] is True
    assert full["any_interval_overlap"] is True
    assert full["character_coverage"] == 1.0

    partial = item_coverage(gold, [CharInterval("text_0", 15, 18, "sel")], ["text_0"], ["text_0"])
    assert partial["full_intervals_covered"] is False
    assert partial["any_interval_overlap"] is True
    assert 0 < partial["character_coverage"] < 1
    assert partial["evidence_truncated_by_budget"] is True

    doc_only = item_coverage(gold, [CharInterval("text_0", 0, 5, "sel")], ["text_0"], ["text_0"])
    assert doc_only["gold_document_included"] is True
    assert doc_only["any_interval_overlap"] is False
    assert doc_only["full_intervals_covered"] is False

    absent = item_coverage(gold, [CharInterval("text_1", 0, 20, "sel")], ["text_0"], ["text_1"])
    assert absent["gold_document_included"] is False
    assert absent["evidence_absent"] is True


def test_gold_document_selection_covers_full_span():
    texts = {"text_0": "abcdefghij"}
    sel = gold_document_char_selection(["text_0"], texts)
    cov = item_coverage([CharInterval("text_0", 2, 5, "csv")], sel, ["text_0"], ["text_0"])
    assert cov["full_intervals_covered"] is True


def test_failure_category_assignment():
    base = dict(
        validity="valid",
        technical_error=None,
        gold_document_included=True,
        any_interval_overlap=True,
        full_intervals_covered=True,
        annotation_ok=True,
    )
    assert assign_span_category(correct=True, **base) == "exact_evidence_present_and_correct"
    assert assign_span_category(correct=False, **base) == "exact_evidence_present_and_incorrect"
    p = dict(base, full_intervals_covered=False)
    assert assign_span_category(correct=False, **p) == "partial_evidence_present_and_incorrect"
    d = dict(base, any_interval_overlap=False, full_intervals_covered=False)
    assert assign_span_category(correct=False, **d) == "document_only_present_and_incorrect"
    n = dict(base, gold_document_included=False, any_interval_overlap=False, full_intervals_covered=False)
    assert assign_span_category(correct=True, **n) == "no_supporting_evidence_and_correct"
    assert assign_span_category(correct=False, validity="invalid", technical_error=None, gold_document_included=False, any_interval_overlap=False, full_intervals_covered=False, annotation_ok=True) == "technical_or_parsing_failure"
    assert assign_span_category(correct=False, validity="valid", technical_error=None, gold_document_included=True, any_interval_overlap=True, full_intervals_covered=True, annotation_ok=False) == "annotation_unavailable_or_unreliable"
    table = count_categories([{"span_category": "exact_evidence_present_and_correct"}])
    assert table["exact_evidence_present_and_correct"] == 1


def test_paired_outcomes():
    a = {"q1": True, "q2": True, "q3": False}
    b = {"q1": True, "q2": False, "q3": True}
    p = paired_outcomes(a, b)
    assert p["both_correct"] == 1
    assert p["a_correct_b_incorrect"] == 1
    assert p["a_incorrect_b_correct"] == 1


def test_span_oracle_padding_and_prompt_limit():
    tok = WhitespaceOffsetTokenizer()
    text = "one two three four five six seven eight"
    mapping = tok.offset_mapping(text)
    t0, t1, c0, c1 = pad_token_span(mapping, 0, 3, pad_tokens=1)
    assert t0 == 0
    assert t1 >= 1
    item = {
        "item_id": "patient_02_q00",
        "question": "Which tokens?",
        "answer_a": "alpha",
        "answer_b": "beta",
        "answer_c": "gamma",
        "answer_d": "delta",
        "answer_e": "epsilon",
    }
    docs, rec = construct_padded_context(
        item=item,
        texts={"text_0": text},
        text_ids_ordered=["text_0"],
        merged=[CharInterval("text_0", 0, 3, "csv")],
        offset_maps={"text_0": mapping},
        pad_tokens=1,
    )
    assert rec.merged_after_pad >= 1
    assert "one" in docs
    assert validate_prompt_length(10, 128) is True
    assert validate_prompt_length(200, 128) is False
    a, b = token_span_to_chars(mapping, 0, 2)
    assert a == 0


def test_decision_rules():
    retrieval = apply_decision_rule(
        bm25_exact_coverage=0.5,
        bm25_accuracy=0.625,
        span_oracle_accuracy=0.80,
        n_exact_and_incorrect=5,
        annotations_reliable="Partial",
        span_oracle_run=True,
    )
    assert retrieval["primary_bottleneck"] == "retrieval"
    model = apply_decision_rule(
        bm25_exact_coverage=0.9,
        bm25_accuracy=0.625,
        span_oracle_accuracy=0.65,
        n_exact_and_incorrect=10,
        annotations_reliable="Partial",
        span_oracle_run=True,
    )
    assert model["primary_bottleneck"] == "model_capability"
    ann = apply_decision_rule(
        bm25_exact_coverage=0.9,
        bm25_accuracy=0.625,
        span_oracle_accuracy=None,
        n_exact_and_incorrect=0,
        annotations_reliable="Unreliable",
        span_oracle_run=False,
    )
    assert ann["primary_bottleneck"] == "annotation_quality"


def test_secret_redaction_does_not_keep_key_material():
    dumped = redact({"GROQ_API_KEY": "gsk_not_a_real_secret_value", "note": "ok"})
    assert dumped["GROQ_API_KEY"] == "<redacted>"
    assert "gsk_" not in str(dumped)
