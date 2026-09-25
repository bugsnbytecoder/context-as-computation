from __future__ import annotations

from pathlib import Path

import pytest

from cac.performance_drop_packet import audit_packet_chrome, render_review_html
from cac.performance_drop_protocol import PerformanceDropAuthorizationError
from cac.performance_drop_question_extract import extract_selected_question_fields

ROOT = Path(__file__).resolve().parents[1]
SYNTH = ROOT / "tests/fixtures/synthetic_longhealth.json"


def test_streaming_extract_keeps_only_six_fields():
    out = extract_selected_question_fields(
        SYNTH,
        [("patient_02", 0)],
        extract_question_fields=True,
        open_longhealth=True,
    )
    rec = out[("patient_02", 0)]
    assert set(rec) == {"question", "answer_a", "answer_b", "answer_c", "answer_d", "answer_e"}
    assert "correct" not in rec
    assert "texts" not in rec
    assert "answer_location" not in rec
    blob = " ".join(rec.values())
    assert "reserved only" not in blob


def test_streaming_extract_rejects_unauthorized_and_q10_and_notes():
    with pytest.raises(PerformanceDropAuthorizationError):
        extract_selected_question_fields(SYNTH, [("patient_02", 0)], extract_question_fields=False, open_longhealth=True)
    with pytest.raises(PerformanceDropAuthorizationError):
        extract_selected_question_fields(SYNTH, [("patient_02", 10)], extract_question_fields=True, open_longhealth=True)
    with pytest.raises(PerformanceDropAuthorizationError):
        extract_selected_question_fields(
            SYNTH, [("patient_02", 0)], extract_question_fields=True, open_longhealth=True, tasks_2_3_authorized=True
        )


def test_review_html_chrome_has_no_hidden_metadata():
    cards = [
        {
            "card_id": "CARD-001",
            "question": "Which finding is recorded?",
            "choices": {"A": "one", "B": "two", "C": "three", "D": "four", "E": "five"},
            "block_a": "exact prefix text",
            "block_b": "exact added interval",
        }
    ]
    html_text = render_review_html(cards * 44)
    assert html_text.count("<article") == 44
    audit_packet_chrome(html_text)
    assert "patient_" not in html_text
    assert "comparison_group" not in html_text
    assert "gold" not in html_text.lower()
    assert "The correct answer is" not in html_text


def test_committed_safe_docs_omit_protected_payload_paths():
    tracked = [
        ROOT / "docs/planning/PERFORMANCE_DROP_CARD_GENERATION.md",
        ROOT / "docs/planning/performance_drop_card_generation_counts.json",
        ROOT / "docs/planning/PERFORMANCE_DROP_HUMAN_REVIEW_INSTRUCTIONS.md",
        ROOT / "docs/planning/zotero_performance_drop_card_generation_note.md",
        ROOT / "docs/RESEARCH_DECISIONS.md",
        ROOT / "configs/performance_drop_analysis_execution.json",
        ROOT / "docs/planning/PERFORMANCE_DROP_AI_ANNOTATION.md",
        ROOT / "docs/results/performance_drop_ai_annotation_sanitized_results.md",
        ROOT / "docs/protocols/PERFORMANCE_DROP_ANALYSIS_PROTOCOL_AMENDMENT_2.md",
        ROOT / "configs/performance_drop_analysis_amendment_2.json",
        ROOT / "scripts/performance_drop_ai_annotation.py",
    ]
    for path in tracked:
        raw = path.read_text()
        assert "artifacts/performance_drop/" not in raw
        assert "benchmark_v5" not in raw
        assert "BEGIN DOCUMENTS" not in raw
        assert "The correct answer is" not in raw
        assert "document_token_ids" not in raw

