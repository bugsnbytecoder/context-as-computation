from __future__ import annotations

import pytest

from cac.anchor_preserving import ANCHOR_BUDGET_TOKENS, select_bm25_anchor_preserving_neighbor
from cac.chunking import chunk_document
from cac.context import original_order
from cac.execute_anchor_preserving import apply_decision, precondition_ok
from cac.neighborhood import assert_question_query_clean, rank_bm25
from cac.prompts import DOC_SEPARATOR
from tests.fixtures.tokenizer import WhitespaceTokenizer


def _chunks():
    tok = WhitespaceTokenizer()
    a = chunk_document(tok, "patient_02", "text_0", 0, "unique marker alpha beta gamma delta epsilon zeta eta theta", 2, 0)
    b = chunk_document(tok, "patient_02", "text_1", 1, "other document words here without the query token sequence", 2, 0)
    return a + b


def _item(**kwargs):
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
    base.update(kwargs)
    return base


def test_anchor_budget_stops_near_1024():
    chunks = _chunks()
    for c in chunks:
        c.n_tokens = 300
    item = _item()
    result = select_bm25_anchor_preserving_neighbor(item, chunks, budget=2048, sep_tokens=1, separator=DOC_SEPARATOR, anchor_budget=1024)
    anchors = [p for p in result.metadata["provenance"] if p["role"] == "anchor"]
    assert anchors
    assert result.metadata["n_anchor"] >= 1
    assert ANCHOR_BUDGET_TOKENS == 1024
    assert result.context_tokens <= 2048


def test_round_robin_prev_then_next():
    chunks = _chunks()
    item = _item()
    ranked = rank_bm25(chunks, item["question"])
    result = select_bm25_anchor_preserving_neighbor(
        item, chunks, budget=40, sep_tokens=1, separator=DOC_SEPARATOR, ranked=ranked, anchor_budget=8
    )
    roles = [p["role"] for p in result.metadata["provenance"]]
    if "prev" in roles and "next" in roles:
        assert roles.index("prev") < roles.index("next")
    assert "anchor" in roles


def test_duplicate_prevention_and_fill():
    chunks = _chunks()
    item = _item()
    result = select_bm25_anchor_preserving_neighbor(item, chunks, budget=80, sep_tokens=1, separator=DOC_SEPARATOR, anchor_budget=6)
    ids = result.selected_chunk_ids
    assert len(ids) == len(set(ids))
    roles = {p["chunk_id"]: p["role"] for p in result.metadata["provenance"]}
    assert set(roles) == set(ids)


def test_deterministic_and_original_order():
    chunks = _chunks()
    item = _item()
    ranked = rank_bm25(chunks, item["question"])
    a = select_bm25_anchor_preserving_neighbor(item, chunks, 30, 1, DOC_SEPARATOR, ranked=ranked)
    b = select_bm25_anchor_preserving_neighbor(item, chunks, 30, 1, DOC_SEPARATOR, ranked=ranked)
    assert a.selected_chunk_ids == b.selected_chunk_ids
    ordered = original_order([c for c in chunks if c.chunk_id in a.selected_chunk_ids])
    assert [c.chunk_id for c in ordered] == a.selected_chunk_ids


def test_budget_enforcement():
    chunks = _chunks()
    item = _item()
    result = select_bm25_anchor_preserving_neighbor(item, chunks, budget=7, sep_tokens=1, separator=DOC_SEPARATOR, anchor_budget=4)
    assert result.context_tokens <= 7


def test_no_gold_and_frozen_ranking():
    chunks = _chunks()
    a = select_bm25_anchor_preserving_neighbor(_item(evidence_text_ids=["text_0"]), chunks, 20, 1, DOC_SEPARATOR)
    b = select_bm25_anchor_preserving_neighbor(_item(evidence_text_ids=["text_1"], correct_text="zzzz", answer_a="zzzz"), chunks, 20, 1, DOC_SEPARATOR)
    assert a.selected_chunk_ids == b.selected_chunk_ids
    assert a.metadata["gold_used_during_selection"] is False
    ranked = rank_bm25(chunks, "unique marker")
    c = select_bm25_anchor_preserving_neighbor(_item(), chunks, 20, 1, DOC_SEPARATOR, ranked=ranked)
    assert c.metadata["ranking_supplied_by_caller"] is True
    assert c.selected_chunk_ids == a.selected_chunk_ids
    with pytest.raises(RuntimeError, match="leak"):
        assert_question_query_clean("unique marker SECRETOPTION", _item())


def test_precondition_and_decision_helpers():
    summary = {
        "context_tokens": {"max": 2048},
        "coverage": {
            "csv": {"gold_document_included_rate": 0.925, "exact_evidence_coverage": 0.675},
            "agreement_subset_csv": {"exact_evidence_coverage": 0.692},
        },
        "gold_used_during_selection": False,
    }
    ok, fails = precondition_ok(summary)
    assert ok and not fails
    summary["coverage"]["csv"]["gold_document_included_rate"] = 0.90
    ok, fails = precondition_ok(summary)
    assert not ok and "supporting_document_inclusion" in fails
    d = apply_decision(acc=0.675, doc_incl=0.925, csv_exact=0.675, valid=1.0, budget_ok=True, vs_neigh=0.0)
    assert d["practical_pass"] is True
    assert d["strong_pass"] is False
    d2 = apply_decision(acc=0.65, doc_incl=0.925, csv_exact=0.675, valid=1.0, budget_ok=True, vs_neigh=0.0)
    assert d2["overall"] == "Fail"


def test_paired_reporting_import():
    from cac.paired import BOOTSTRAP_SEED, compare_binary

    a = {f"q{i}": True for i in range(4)}
    b = {f"q{i}": i < 2 for i in range(4)}
    cmp = compare_binary("new", a, "old", b)
    assert BOOTSTRAP_SEED == 20260912
    assert "mcnemar_exact" in cmp
    assert cmp["bootstrap_acc_diff_a_minus_b"]["replicates"] == 10000
    assert cmp["bootstrap_acc_diff_a_minus_b"]["seed"] == 20260912


def _mk(text_id: str, idx: int, n_tokens: int, repo: int = 0) -> Chunk:
    from cac.chunking import Chunk

    return Chunk(
        chunk_id=f"patient_02:{text_id}:{idx}",
        patient_id="patient_02",
        text_id=text_id,
        repo_index=repo,
        chunk_index=idx,
        start_token=idx * 10,
        end_token=idx * 10 + n_tokens,
        n_tokens=n_tokens,
        text=f"{text_id}-{idx}",
    )


def test_synthetic_round_robin_prev_next_fill_and_dedup():
    a0 = _mk("text_0", 0, 4, 0)
    a1 = _mk("text_0", 1, 4, 0)
    a2 = _mk("text_0", 2, 4, 0)
    b0 = _mk("text_1", 0, 4, 1)
    b1 = _mk("text_1", 1, 4, 1)
    later = _mk("text_2", 0, 4, 2)
    chunks = [a0, a1, a2, b0, b1, later]
    ranked = [
        (10.0, 1, a1),
        (9.0, 3, b0),
        (8.0, 0, a0),
        (7.0, 2, a2),
        (6.0, 4, b1),
        (1.0, 5, later),
    ]
    result = select_bm25_anchor_preserving_neighbor(
        _item(),
        chunks,
        budget=28,
        sep_tokens=0,
        separator=DOC_SEPARATOR,
        ranked=ranked,
        anchor_budget=8,
    )
    order = result.metadata["selection_order_chunk_ids"]
    roles = {p["chunk_id"]: p["role"] for p in result.metadata["provenance"]}
    assert order[:2] == [a1.chunk_id, b0.chunk_id]
    assert roles[a1.chunk_id] == "anchor"
    assert roles[b0.chunk_id] == "anchor"
    assert roles[a0.chunk_id] == "prev"
    assert order[2] == a0.chunk_id
    assert roles[a2.chunk_id] == "next"
    assert roles[b1.chunk_id] == "next"
    prev_idx = order.index(a0.chunk_id)
    next_idxs = [order.index(a2.chunk_id), order.index(b1.chunk_id)]
    assert prev_idx < min(next_idxs)
    assert roles[later.chunk_id] == "fill"
    assert order.index(later.chunk_id) > max(next_idxs)
    assert len(order) == len(set(order))
    assert result.context_tokens <= 28
    assert result.metadata["ranking_supplied_by_caller"] is True


def test_anchor_budget_breaks_without_skipping_to_smaller_later_chunk():
    big = _mk("text_0", 0, 6, 0)
    small = _mk("text_0", 1, 2, 0)
    chunks = [big, small]
    ranked = [(5.0, 0, big), (4.0, 1, small)]
    result = select_bm25_anchor_preserving_neighbor(
        _item(),
        chunks,
        budget=20,
        sep_tokens=0,
        separator=DOC_SEPARATOR,
        ranked=ranked,
        anchor_budget=5,
    )
    roles = {p["chunk_id"]: p["role"] for p in result.metadata["provenance"]}
    assert big.chunk_id not in {p["chunk_id"] for p in result.metadata["provenance"] if p["role"] == "anchor"}
    assert roles.get(small.chunk_id) == "fill"
