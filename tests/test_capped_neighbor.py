from __future__ import annotations

import pytest

from cac.capped_neighbor import BM25_RESERVE_TOKENS, MAX_NEIGHBORS_TOTAL, select_bm25_capped_neighbor
from cac.chunking import Chunk
from cac.context import original_order
from cac.execute_capped_neighbor import apply_decision, precondition_ok
from cac.neighborhood import rank_bm25
from cac.prompts import DOC_SEPARATOR


def _mk(text_id: str, idx: int, n_tokens: int, repo: int = 0) -> Chunk:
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


def test_bm25_reserve_and_neighbor_caps():
    assert BM25_RESERVE_TOKENS == 1536
    assert MAX_NEIGHBORS_TOTAL == 2
    a0 = _mk("text_0", 0, 4, 0)
    a1 = _mk("text_0", 1, 4, 0)
    a2 = _mk("text_0", 2, 4, 0)
    b0 = _mk("text_1", 0, 4, 1)
    b1 = _mk("text_1", 1, 4, 1)
    c0 = _mk("text_2", 0, 4, 2)
    chunks = [a0, a1, a2, b0, b1, c0]
    ranked = [
        (10.0, 1, a1),
        (9.0, 3, b0),
        (8.0, 0, a0),
        (7.0, 2, a2),
        (6.0, 4, b1),
        (1.0, 5, c0),
    ]
    result = select_bm25_capped_neighbor(
        _item(), chunks, budget=40, sep_tokens=0, separator=DOC_SEPARATOR, ranked=ranked, bm25_reserve=8
    )
    roles = {p["chunk_id"]: p["role"] for p in result.metadata["provenance"]}
    neighbors = [p for p in result.metadata["provenance"] if p["role"] in {"prev", "next"}]
    assert result.metadata["n_bm25"] >= 1
    assert len(neighbors) <= 2
    per_anchor = {}
    for p in neighbors:
        per_anchor[p["anchor_chunk_id"]] = per_anchor.get(p["anchor_chunk_id"], 0) + 1
    assert all(v <= 1 for v in per_anchor.values())
    assert roles[c0.chunk_id] == "fill"
    assert len(result.selected_chunk_ids) == len(set(result.selected_chunk_ids))
    assert result.context_tokens <= 40
    assert original_order([c for c in chunks if c.chunk_id in result.selected_chunk_ids])
    assert [c.chunk_id for c in original_order([c for c in chunks if c.chunk_id in result.selected_chunk_ids])] == result.selected_chunk_ids


def test_neighbor_ranking_prev_before_next_and_one_per_anchor():
    a0 = _mk("text_0", 0, 3, 0)
    a1 = _mk("text_0", 1, 3, 0)
    a2 = _mk("text_0", 2, 3, 0)
    chunks = [a0, a1, a2]
    ranked = [(10.0, 1, a1), (5.0, 0, a0), (5.0, 2, a2)]
    result = select_bm25_capped_neighbor(
        _item(), chunks, budget=20, sep_tokens=0, separator=DOC_SEPARATOR, ranked=ranked, bm25_reserve=3, max_neighbors=2
    )
    neighbors = [p for p in result.metadata["provenance"] if p["role"] in {"prev", "next"}]
    assert len(neighbors) == 1
    assert neighbors[0]["role"] == "prev"
    assert neighbors[0]["chunk_id"] == a0.chunk_id


def test_no_gold_frozen_ranking_budget():
    a0 = _mk("text_0", 0, 4, 0)
    a1 = _mk("text_0", 1, 4, 0)
    chunks = [a0, a1]
    ranked = rank_bm25(chunks, "unique marker")
    a = select_bm25_capped_neighbor(_item(evidence_text_ids=["text_0"]), chunks, 10, 0, DOC_SEPARATOR, ranked=ranked)
    b = select_bm25_capped_neighbor(_item(evidence_text_ids=["text_1"]), chunks, 10, 0, DOC_SEPARATOR, ranked=ranked)
    assert a.selected_chunk_ids == b.selected_chunk_ids
    assert a.metadata["gold_used_during_selection"] is False
    assert a.metadata["ranking_supplied_by_caller"] is True
    tight = select_bm25_capped_neighbor(_item(), chunks, 5, 0, DOC_SEPARATOR, ranked=ranked, bm25_reserve=4)
    assert tight.context_tokens <= 5


def test_precondition_and_decision():
    summary = {
        "n_valid_construction": 40,
        "context_tokens": {"max": 2048},
        "coverage": {"csv": {"gold_document_included_rate": 0.925, "exact_evidence_coverage": 0.60}},
        "gold_used_during_selection": False,
    }
    ok, fails = precondition_ok(summary)
    assert ok and not fails
    d = apply_decision(doc_incl=0.925, csv_exact=0.60, budget_ok=True, accs=[0.675], valids=[1.0])
    assert d["practical_pass"] is True
    assert d["strong_practical_pass"] is False
    d2 = apply_decision(doc_incl=0.90, csv_exact=0.60, budget_ok=True, accs=[0.80], valids=[1.0])
    assert d2["overall"] == "Fail"


def test_paired_reporting():
    from cac.paired import BOOTSTRAP_SEED, compare_binary

    a = {f"q{i}": True for i in range(4)}
    b = {f"q{i}": i < 2 for i in range(4)}
    cmp = compare_binary("new", a, "old", b)
    assert BOOTSTRAP_SEED == 20260912
    assert cmp["bootstrap_acc_diff_a_minus_b"]["replicates"] == 10000
