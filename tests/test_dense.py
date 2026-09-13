from __future__ import annotations

from pathlib import Path

import pytest

from cac.chunking import chunk_document
from cac.context import original_order, pack_in_order, select_dense
from cac.coverage import item_coverage
from cac.data import LongHealthAdapter, load_split
from cac.dense import cosine_similarity, l2_normalize, rank_indices
from cac.embeddings import (
    EmbeddingCache,
    HashEmbeddingBackend,
    assert_query_has_no_answers,
    cache_key,
    index_chunks,
    query_text,
)
from cac.intervals import CharInterval, merge_intervals
from cac.prompts import DOC_SEPARATOR
from cac.secrets import redact
from cac.sensitivity import aggregate_sensitivity, coverage_views
from tests.fixtures.tokenizer import WhitespaceTokenizer

FIXTURES = Path(__file__).resolve().parent / "fixtures"


def test_cosine_and_deterministic_ranking():
    q = l2_normalize([1.0, 0.0, 0.0])
    docs = [l2_normalize([0.0, 1.0, 0.0]), l2_normalize([1.0, 0.1, 0.0]), l2_normalize([1.0, 0.1, 0.0])]
    order = rank_indices(q, docs)
    assert order[0] in (1, 2)
    assert order[1] != order[0]
    assert cosine_similarity(q, docs[1]) > cosine_similarity(q, docs[0])
    assert rank_indices(q, docs) == rank_indices(q, docs)


def test_embedding_cache_identity(tmp_path: Path):
    backend = HashEmbeddingBackend(dim=8)
    texts = ["alpha unique marker", "beta other"]
    a = backend.embed(texts, is_query=False)
    b = backend.embed(texts, is_query=False)
    assert a == b
    cache = EmbeddingCache(tmp_path / "cache.json")
    key = cache_key(backend.model_id, backend.revision, "c0", texts[0])
    cache.put(key, a[0])
    cache.save()
    cache2 = EmbeddingCache(tmp_path / "cache.json")
    assert cache2.get(key) == a[0]


def test_token_budget_and_original_order():
    tok = WhitespaceTokenizer()
    a = chunk_document(tok, "patient_02", "text_0", 0, "alpha beta gamma delta", 2, 0)
    b = chunk_document(tok, "patient_02", "text_1", 1, "unique marker theta iota", 2, 0)
    chunks = a + b
    backend = HashEmbeddingBackend(dim=16)
    vecs = backend.embed([c.text for c in chunks], is_query=False)
    q = backend.embed(["unique marker"], is_query=True)[0]
    item = {"question": "unique marker", "evidence_text_ids": ["text_1"]}
    packed, used = pack_in_order(chunks, budget=3, sep_tokens=1)
    assert used <= 3
    result = select_dense(item, chunks, vecs, q, budget=6, sep_tokens=1, separator=DOC_SEPARATOR)
    assert result.context_tokens <= 6
    ordered = original_order([c for c in chunks if c.chunk_id in result.selected_chunk_ids])
    assert [c.chunk_id for c in ordered] == result.selected_chunk_ids
    assert result.metadata["reordered_to_repository_order"] is True
    assert len(result.metadata["retrieval_ranks"]) == len(result.selected_chunk_ids)


def test_reserved_patient_not_indexed():
    tok = WhitespaceTokenizer()
    reserved_chunk = chunk_document(tok, "patient_01", "text_0", 0, "reserved only lambda mu", 3, 0)
    backend = HashEmbeddingBackend()
    with pytest.raises(RuntimeError, match="Reserved"):
        index_chunks(backend, reserved_chunk, reserved=["patient_01"])


def test_no_answer_leakage_into_query():
    item = {
        "question": "Which tokens?",
        "answer_a": "SECRETOPTION",
        "answer_b": "beta",
        "answer_c": "gamma",
        "answer_d": "delta",
        "answer_e": "epsilon",
        "correct_text": "SECRETOPTION",
        "evidence_text_ids": ["text_99"],
    }
    q = query_text(item["question"])
    assert "SECRETOPTION" not in q
    assert "text_99" not in q
    assert_query_has_no_answers(q, item)
    with pytest.raises(RuntimeError, match="leak"):
        assert_query_has_no_answers(query_text(item["question"]) + " SECRETOPTION", item)


def test_annotation_sensitivity_and_categories():
    from cac.annotations import ItemAnnotation
    from cac.attribution import assign_span_category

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
    selected = [CharInterval("text_0", 0, 10, "chunk")]
    views = coverage_views(ann, selected, ["text_0"], ["text_0"])
    assert views["csv"]["full_intervals_covered"] is True
    assert views["json"]["full_intervals_covered"] is False
    assert views["annotation_agree"] is False
    table = aggregate_sensitivity([views, {**views, "annotation_agree": True}])
    assert table["n"] == 2
    assert table["csv"]["exact_evidence_coverage"] == 1.0
    cat = assign_span_category(
        correct=True,
        validity="valid",
        technical_error=None,
        gold_document_included=True,
        any_interval_overlap=True,
        full_intervals_covered=True,
        annotation_ok=True,
    )
    assert cat == "exact_evidence_present_and_correct"


def test_secret_redaction():
    dumped = redact({"GROQ_API_KEY": "gsk_not_a_real_secret_value"})
    assert dumped["GROQ_API_KEY"] == "<redacted>"


def test_dense_split_skips_reserved():
    split = load_split(FIXTURES / "synthetic_split.json")
    bundle = LongHealthAdapter().load(FIXTURES / "synthetic_annotated_longhealth.json", split)
    assert "patient_01" not in bundle.patients
