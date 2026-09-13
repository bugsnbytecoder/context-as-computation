from __future__ import annotations

import json
from pathlib import Path

import pytest

from cac.annotations import ItemAnnotation
from cac.chunking import chunk_document, chunk_patients
from cac.context import original_order
from cac.data import LongHealthAdapter, assert_no_reserved, load_split
from cac.intervals import CharInterval, merge_intervals
from cac.neighborhood import (
    PRECONDITION_MIN_DISTANCE1_GAINS,
    aggregate_annotation_proximity,
    assert_question_query_clean,
    candidates_for_anchor,
    chunk_index_distance,
    expand_with_distance1_neighbors,
    item_proximity,
    neighbor_map,
    proximity_for_views,
    select_bm25_neighbor_1,
    summarize_proximity,
)
from cac.offsets import WhitespaceOffsetTokenizer, token_span_to_chars
from cac.prompts import DOC_SEPARATOR
from cac.sensitivity import coverage_views
from tests.fixtures.tokenizer import WhitespaceTokenizer

FIXTURES = Path(__file__).resolve().parent / "fixtures"
ROOT = Path(__file__).resolve().parents[1]


def _chunk_chars(tok, patients, size, overlap):
    wrapped = tok
    chunks_by = chunk_patients(wrapped, patients, size, overlap)
    lookup = {}
    for pid, chs in chunks_by.items():
        texts = patients[pid]["texts"]
        maps = {}
        for ch in chs:
            key = ch.text_id
            if key not in maps:
                maps[key] = wrapped.offset_mapping(texts[ch.text_id])
            a, b = token_span_to_chars(maps[key], ch.start_token, ch.end_token)
            lookup[ch.chunk_id] = CharInterval(ch.text_id, a, b, source="chunk")
    return chunks_by, lookup


def _three_doc_chunks():
    tok = WhitespaceTokenizer()
    doc0 = "alpha unique marker beta gamma delta epsilon zeta eta theta"
    doc1 = "other document words here without the marker token"
    a = chunk_document(tok, "patient_02", "text_0", 0, doc0, 2, 0)
    b = chunk_document(tok, "patient_02", "text_1", 1, doc1, 2, 0)
    return a + b, tok


def test_chunk_distance_same_and_cross_document():
    chunks, _ = _three_doc_chunks()
    same = [c for c in chunks if c.text_id == "text_0"]
    assert chunk_index_distance(same[0], same[1]) == 1
    assert chunk_index_distance(same[0], same[2]) == 2
    other = [c for c in chunks if c.text_id == "text_1"][0]
    assert chunk_index_distance(same[0], other) is None


def test_same_document_neighbor_and_boundary():
    chunks, _ = _three_doc_chunks()
    by_key = neighbor_map(chunks)
    last0 = [c for c in chunks if c.text_id == "text_0"][-1]
    first1 = [c for c in chunks if c.text_id == "text_1"][0]
    cand = candidates_for_anchor(last0, by_key)
    roles = [r for r, _ in cand]
    ids = [c.chunk_id for _, c in cand]
    assert "next" not in roles or first1.chunk_id not in ids
    assert first1.chunk_id not in ids
    assert all(c.text_id == "text_0" for _, c in cand)


def test_fixed_candidate_priority_and_dedup():
    chunks, _ = _three_doc_chunks()
    mid = [c for c in chunks if c.text_id == "text_0"][1]
    cand = candidates_for_anchor(mid, neighbor_map(chunks))
    assert [r for r, _ in cand][:3] == ["anchor", "prev", "next"] or [r for r, _ in cand] == ["anchor", "prev", "next"]
    item = {
        "question": "unique marker",
        "answer_a": "SECRETOPTION",
        "answer_b": "x",
        "answer_c": "y",
        "answer_d": "z",
        "answer_e": "w",
        "correct_text": "SECRETOPTION",
        "evidence_text_ids": ["text_99"],
    }
    r1 = select_bm25_neighbor_1(item, chunks, budget=6, sep_tokens=1, separator=DOC_SEPARATOR)
    r2 = select_bm25_neighbor_1(item, chunks, budget=6, sep_tokens=1, separator=DOC_SEPARATOR)
    assert r1.selected_chunk_ids == r2.selected_chunk_ids
    assert len(r1.selected_chunk_ids) == len(set(r1.selected_chunk_ids))


def test_budget_enforcement_prefers_anchor_then_prev():
    tok = WhitespaceTokenizer()
    text = "unique marker alpha beta gamma delta"
    chunks = chunk_document(tok, "patient_02", "text_0", 0, text, 2, 0)
    item = {"question": "unique marker", "evidence_text_ids": ["text_0"]}
    # first chunk is the BM25 hit; budget fits anchor + one neighbor
    result = select_bm25_neighbor_1(item, chunks, budget=chunks[0].n_tokens + 1 + chunks[1].n_tokens, sep_tokens=1, separator=DOC_SEPARATOR)
    assert result.context_tokens <= chunks[0].n_tokens + 1 + chunks[1].n_tokens
    roles = [p["role"] for p in result.metadata["provenance"]]
    assert roles[0] == "anchor"
    assert "next" in roles or "prev" in roles or len(roles) == 1


def test_original_order_reconstruction():
    chunks, _ = _three_doc_chunks()
    item = {"question": "unique marker", "evidence_text_ids": []}
    result = select_bm25_neighbor_1(item, chunks, budget=20, sep_tokens=1, separator=DOC_SEPARATOR)
    ordered = original_order([c for c in chunks if c.chunk_id in result.selected_chunk_ids])
    assert [c.chunk_id for c in ordered] == result.selected_chunk_ids
    assert result.metadata["reordered_to_repository_order"] is True


def test_no_answer_or_gold_leakage_in_selection():
    chunks, _ = _three_doc_chunks()
    base = {
        "question": "unique marker",
        "answer_a": "SECRETOPTION",
        "answer_b": "zzzz",
        "answer_c": "yyyy",
        "answer_d": "xxxx",
        "answer_e": "wwww",
        "correct_text": "SECRETOPTION",
        "evidence_text_ids": ["text_0"],
    }
    other = dict(base, evidence_text_ids=["text_1"], correct_text="zzzz", answer_a="zzzz")
    a = select_bm25_neighbor_1(base, chunks, 12, 1, DOC_SEPARATOR)
    b = select_bm25_neighbor_1(other, chunks, 12, 1, DOC_SEPARATOR)
    assert a.selected_chunk_ids == b.selected_chunk_ids
    assert a.metadata["gold_used_during_selection"] is False
    assert_question_query_clean(base["question"], base)
    with pytest.raises(RuntimeError, match="leak"):
        assert_question_query_clean(base["question"] + " SECRETOPTION", base)


def test_reserved_patient_protection():
    split = load_split(FIXTURES / "synthetic_split.json")
    bundle = LongHealthAdapter().load(FIXTURES / "synthetic_annotated_longhealth.json", split)
    assert "patient_01" not in bundle.patients
    with pytest.raises(RuntimeError, match="Reserved"):
        assert_no_reserved(["patient_01"], split["reserved_patients"], context="neighborhood test")


def test_distance1_gain_and_annotation_sensitivity():
    tok = WhitespaceOffsetTokenizer()
    patients = {
        "patient_02": {
            "patient_id": "patient_02",
            "text_ids": ["text_0"],
            "texts": {"text_0": "alpha beta gamma delta epsilon zeta"},
        }
    }
    chunks_by, chars = _chunk_chars(tok, patients, size=2, overlap=0)
    chunks = chunks_by["patient_02"]
    # evidence in first two words; select second chunk only
    evidence = [CharInterval("text_0", 0, 10, "csv")]
    selected_ids = [chunks[1].chunk_id]
    item = {"item_id": "patient_02_q00", "patient_id": "patient_02", "evidence_text_ids": ["text_0"]}
    prox = item_proximity(
        item=item,
        chunks=chunks,
        selected_ids=selected_ids,
        chunk_chars=chars,
        evidence=evidence,
        gold_ids=["text_0"],
    )
    assert prox["is_miss"] is True
    expanded = expand_with_distance1_neighbors([chunks[1]], chunks)
    assert any(c.chunk_index == 0 for c in expanded)
    csv_iv = [CharInterval("text_0", 0, 10, "csv")]
    json_iv = [CharInterval("text_0", 0, 12, "json")]
    ann = ItemAnnotation(
        item_id="patient_02_q00",
        patient_id="patient_02",
        question_no=0,
        gold_text_ids=["text_0"],
        json_raw_span_count=1,
        csv_raw_row_count=1,
        json_intervals=json_iv,
        csv_intervals=csv_iv,
        canonical_intervals=csv_iv,
        merged_intervals=merge_intervals(csv_iv),
        n_json_csv_agree=0,
        n_json_csv_disagree=1,
        issues=["json_csv_span_mismatch"],
    )
    selected_spans = [chars[chunks[0].chunk_id]]
    views = coverage_views(ann, selected_spans, ["text_0"], ["text_0"])
    assert views["csv"]["full_intervals_covered"] is True
    assert views["annotation_agree"] is False
    row = proximity_for_views(item, chunks, [chunks[1].chunk_id], chars, ann)
    table = aggregate_annotation_proximity([row])
    assert "csv" in table and "json" in table


def test_precondition_requires_four_distance1_gains():
    def miss(gain: bool, i: int) -> dict:
        return {
            "item_id": f"q{i:02d}",
            "patient_id": "patient_02",
            "is_miss": True,
            "question_bucket": "distance_1" if gain else "distance_3_plus",
            "would_gain_full_coverage_with_distance_1": gain,
            "any_no_same_document_anchor": False,
        }

    three = summarize_proximity([miss(True, i) for i in range(3)] + [miss(False, i) for i in range(3, 40)])
    assert three["n_distance1_full_coverage_gains"] == 3
    assert three["precondition_passed"] is False
    assert PRECONDITION_MIN_DISTANCE1_GAINS == 4
    four = summarize_proximity([miss(True, i) for i in range(4)] + [miss(False, i) for i in range(4, 40)])
    assert four["precondition_passed"] is True


def test_run_stopped_by_failed_precondition(tmp_path, monkeypatch):
    cfg_path = ROOT / "configs/experiments/bm25_neighborhood_synthetic.json"
    tok = WhitespaceOffsetTokenizer()
    split = load_split(ROOT / "tests/fixtures/synthetic_split.json")
    bundle = LongHealthAdapter().load(ROOT / "tests/fixtures/synthetic_annotated_longhealth.json", split)
    chunks_by, chars = _chunk_chars(tok, bundle.patients, 2, 0)
    chunks = chunks_by["patient_02"]
    last = chunks[-1]
    sels = [
        {
            "condition": "bm25_2048",
            "item_id": bundle.items[0]["item_id"],
            "patient_id": "patient_02",
            "chunk_ids": [last.chunk_id],
            "selected_text_ids": [last.text_id],
        }
    ]

    def fake_run_dir(run_id: str) -> Path:
        dest = tmp_path / run_id
        return dest

    monkeypatch.setattr("cac.run.run_dir", fake_run_dir)
    monkeypatch.setattr("cac.execute_neighborhood.upsert_run", lambda row: None)
    from cac.execute_neighborhood import execute_neighborhood_pilot

    dest = execute_neighborhood_pilot(
        cfg_path,
        tokenizer=tok,
        model=None,
        bm25_selections=sels,
        run_inference=False,
    )
    status = json.loads((dest / "status.json").read_text())
    assert status["status"] == "stopped_precondition"
    assert status["inference_performed"] is False
    metrics = json.loads((dest / "metrics.json").read_text())
    assert metrics["precondition"]["passed"] is False
    assert metrics["n_distance1_full_coverage_gains_csv"] if False else metrics["precondition"]["n_distance1_full_coverage_gains_csv"] < 4
    assert not (dest / "predictions.jsonl").exists()
