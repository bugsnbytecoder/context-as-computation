from __future__ import annotations

from pathlib import Path

from cac.data import LongHealthAdapter, assert_no_reserved, gold_documents_for_item, load_split, make_patient_grouped_split
import pytest

FIXTURES = Path(__file__).resolve().parent / "fixtures"


def test_longhealth_load_dev_only():
    split = load_split(FIXTURES / "synthetic_split.json")
    bundle = LongHealthAdapter().load(FIXTURES / "synthetic_longhealth.json", split)
    assert list(bundle.patients) == ["patient_02"]
    assert bundle.items[0]["item_id"] == "patient_02_q00"
    gold = gold_documents_for_item(bundle.patients, bundle.items[0])
    assert gold[0]["text_id"] == "text_0"


def test_reserved_patient_guard():
    split = {"dev_patients": ["patient_01"], "reserved_patients": ["patient_01"], "question_numbers": [0]}
    with pytest.raises(RuntimeError, match="Reserved"):
        LongHealthAdapter().load(FIXTURES / "synthetic_longhealth.json", split)


def test_patient_grouped_split_deterministic():
    ids = [f"patient_{i:02d}" for i in range(1, 21)]
    a = make_patient_grouped_split(ids, seed=20260912, n_dev=4)
    assert a["dev_patients"] == ["patient_02", "patient_04", "patient_07", "patient_14"]
    assert_no_reserved(a["dev_patients"], a["reserved_patients"], context="split")
