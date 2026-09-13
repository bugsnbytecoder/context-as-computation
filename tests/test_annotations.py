from __future__ import annotations

from pathlib import Path

import pytest

from cac.annotations import (
    csv_document_relative,
    load_dev_annotations,
    parse_fractional_span,
    validate_interval,
)
from cac.data import LongHealthAdapter, load_split
from cac.intervals import CharInterval, merge_intervals

FIXTURES = Path(__file__).resolve().parent / "fixtures"


def test_fractional_span_parsing():
    iv = parse_fractional_span(0.0, 0.3333333333333333, 30)
    assert iv is not None
    assert iv.start == 0
    assert iv.end == 10


def test_offset_validation():
    assert "offset_out_of_bounds" in validate_interval(CharInterval("t", 0, 99, "x"), 10)
    assert "reversed_offsets" in validate_interval(CharInterval("t", 5, 2, "x"), 10)
    assert "empty_interval" in validate_interval(CharInterval("t", 3, 3, "x"), 10)
    assert validate_interval(CharInterval("t", 0, 10, "x"), 10) == []


def test_csv_document_relative_and_exclusive_end():
    rel = csv_document_relative(100, 110, 100)
    assert rel == (0, 10)


def test_duplicate_and_contiguous_merge():
    ivs = [
        CharInterval("text_0", 0, 10, "csv"),
        CharInterval("text_0", 0, 10, "csv"),
        CharInterval("text_0", 10, 15, "csv"),
        CharInterval("text_1", 2, 4, "csv"),
    ]
    merged = merge_intervals(ivs)
    assert [(m.text_id, m.start, m.end) for m in merged] == [("text_0", 0, 15), ("text_1", 2, 4)]


def test_load_dev_annotations_skips_reserved_and_merges():
    split = load_split(FIXTURES / "synthetic_split.json")
    bundle = LongHealthAdapter().load(FIXTURES / "synthetic_annotated_longhealth.json", split)
    rows = load_dev_annotations(
        dataset_path=FIXTURES / "synthetic_annotated_longhealth.json",
        csv_path=FIXTURES / "synthetic_answer_locations.csv",
        items=bundle.items,
        patients=bundle.patients,
        reserved=split["reserved_patients"],
        question_numbers=split["question_numbers"],
    )
    assert len(rows) == 1
    rec = rows[0]
    assert rec.csv_raw_row_count == 3
    assert rec.item_id == "patient_02_q00"
    assert rec.patient_id != "patient_01"
    assert len(rec.merged_intervals) == 1
    assert rec.merged_intervals[0].start == 0
    assert rec.merged_intervals[0].end == 11


def test_reserved_patient_cannot_be_audited():
    split = load_split(FIXTURES / "synthetic_split.json")
    with pytest.raises(RuntimeError, match="Reserved"):
        LongHealthAdapter().load(
            FIXTURES / "synthetic_annotated_longhealth.json",
            {"dev_patients": ["patient_01"], "reserved_patients": ["patient_01"], "question_numbers": [0]},
        )
    split_ok = split
    bundle = LongHealthAdapter().load(FIXTURES / "synthetic_annotated_longhealth.json", split_ok)
    assert "patient_01" not in bundle.patients
