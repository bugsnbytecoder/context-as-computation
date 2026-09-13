from __future__ import annotations

from cac.chunking import chunk_document
from cac.context import get_context_method, pack_in_order
from cac.bm25 import OkapiBM25
from cac.prompts import DOC_SEPARATOR
from tests.fixtures.tokenizer import WhitespaceTokenizer


def _chunks():
    tok = WhitespaceTokenizer()
    a = chunk_document(tok, "patient_02", "text_0", 0, "alpha beta gamma delta epsilon zeta", 4, 1)
    b = chunk_document(tok, "patient_02", "text_1", 1, "zeta unique marker theta iota kappa", 4, 1)
    return a + b


def test_chunk_creation():
    chunks = _chunks()
    assert chunks and all(c.n_tokens <= 4 for c in chunks)


def test_pack_respects_budget():
    packed, used = pack_in_order(_chunks(), budget=8, sep_tokens=1)
    assert used <= 8 and packed


def test_bm25_determinism():
    docs = ["alpha beta", "zeta unique marker", "alpha beta"]
    s1 = OkapiBM25(docs).scores("unique marker")
    assert s1 == OkapiBM25(docs).scores("unique marker")
    assert s1[1] == max(s1)


def test_random_selection_determinism():
    chunks = _chunks()
    item = {"question": "unique marker", "evidence_text_ids": ["text_1"]}
    m = get_context_method("random_context")
    a = m.select(item, chunks, 8, 1, DOC_SEPARATOR, seed=20260913)
    b = m.select(item, chunks, 8, 1, DOC_SEPARATOR, seed=20260913)
    assert a.selected_chunk_ids == b.selected_chunk_ids


def test_bm25_and_gold_and_head():
    chunks = _chunks()
    item = {"question": "unique marker", "evidence_text_ids": ["text_1"]}
    bm25 = get_context_method("bm25").select(item, chunks, 12, 1, DOC_SEPARATOR)
    gold = get_context_method("gold_documents").select(item, chunks, 12, 1, DOC_SEPARATOR)
    head = get_context_method("truncation").select(item, chunks, 4, 1, DOC_SEPARATOR)
    assert bm25.evidence["any_gold"] is True
    assert gold.evidence["all_gold"] is True
    assert head.metadata["chronology_verified"] is False
