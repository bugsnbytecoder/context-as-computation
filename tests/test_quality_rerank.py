from __future__ import annotations

from cac.chunking import Chunk, chunk_document
from cac.quality_aware_load import QualityAwareProtocolError, assert_dataset_path_allowed
from cac.quality_aware_stats import cluster_bootstrap_mean, holm, paired_difference
from cac.quality_rerank import (
    LAMBDAS,
    pack_ranked,
    quality_features,
    rerank,
    retrieval_change,
    select_lambda,
)


class WordTokenizer:
    def encode(self, text: str, add_special_tokens: bool = False):
        return (text or "").split()

    def decode(self, ids):
        return " ".join(ids)


def _chunk(text: str, text_id: str, repo: int, index: int = 0) -> Chunk:
    return Chunk(
        chunk_id=f"p:{text_id}:{index}",
        patient_id="p",
        text_id=text_id,
        repo_index=repo,
        chunk_index=index,
        start_token=0,
        end_token=len(text.split()),
        n_tokens=len(text.split()),
        text=text,
    )


OPTIONS = (
    "red wagon",
    "blue wagon",
    "green crate",
    "yellow crate",
    "purple crate",
)


def test_lexical_lure_requires_weak_stem_and_context():
    lure_chunk = _chunk("red wagon parked alone", "note-a", 0)
    supported = _chunk("how many red wagons remain in the yard", "note-a", 0, 1)
    question = "how many wagons remain in the yard"
    rows = {c.chunk_id: row for c, row in zip((lure_chunk, supported), quality_features([lure_chunk, supported], question, OPTIONS))}
    assert rows[lure_chunk.chunk_id]["lexical_lure_penalty"] > 0
    assert rows[supported.chunk_id]["lexical_lure_penalty"] == 0


def test_competing_values_and_comparison_gate():
    first = _chunk("The crate holds 5 kg of bolts today", "note-a", 0)
    second = _chunk("The crate holds 9 kg of bolts today", "note-b", 1)
    question = "how many kilograms of bolts are in the crate"
    rows = quality_features([first, second], question, OPTIONS)
    assert rows[1]["competing_value_penalty"] > 0
    compare = quality_features(
        [first, second],
        "how did the bolt count change over the history of the crate",
        OPTIONS,
    )
    assert compare[1]["competing_value_penalty"] == 0


def test_dispersion_does_not_punish_useful_new_coverage():
    weak = _chunk("unrelated purple sticker on a shelf", "note-b", 1)
    useful = _chunk("wagons remain in the yard beside the door", "note-b", 1)
    anchor = _chunk("old inventory page", "note-a", 0)
    question = "how many wagons remain in the yard"
    weak_rows = quality_features([anchor, weak], question, OPTIONS)
    useful_rows = quality_features([anchor, useful], question, OPTIONS)
    assert weak_rows[1]["dispersion_penalty"] > useful_rows[1]["dispersion_penalty"]
    assert useful_rows[1]["coverage_reward"] > weak_rows[1]["coverage_reward"]


def test_gold_fields_do_not_change_order_and_rerank_is_deterministic():
    chunks = [
        _chunk("red wagon parked alone", "note-z", 2),
        _chunk("how many wagons remain in the yard", "note-a", 0),
    ]
    question = "how many wagons remain in the yard"
    first = rerank(chunks, question, OPTIONS, mode="combined", lam=0.5)
    second = rerank(chunks, question, OPTIONS, mode="combined", lam=0.5)
    assert [c.chunk_id for _s, _i, c in first] == [c.chunk_id for _s, _i, c in second]
    poisoned_options = OPTIONS
    again = rerank(chunks, question, poisoned_options, mode="combined", lam=0.5)
    assert [c.chunk_id for _s, _i, c in first] == [c.chunk_id for _s, _i, c in again]


def test_lambda_rule_picks_smallest_in_range_or_stops():
    chosen = select_lambda({0.10: 0.04, 0.20: 0.11, 0.30: 0.22, 0.40: 0.40, 0.50: 0.55})
    assert chosen == 0.20
    assert select_lambda({lam: 0.01 for lam in LAMBDAS}) is None
    assert select_lambda({lam: 0.9 for lam in LAMBDAS}) is None


def test_pack_never_pads_and_never_exceeds_budget():
    tok = WordTokenizer()
    text = " ".join(f"w{i}" for i in range(30))
    chunks = chunk_document(tok, "p", "note", 0, text, size=8, overlap=2)
    ranked = rerank(chunks, "w1 w2", OPTIONS, mode="bm25", lam=0.0)
    packed = pack_ranked(ranked, tok, 10)
    assert packed["effective_tokens"] <= 10
    assert packed["padded"] is False
    assert packed["effective_tokens"] == 10
    short = pack_ranked(ranked, tok, 1000)
    assert short["truncated_to_budget"] is False
    assert short["effective_tokens"] < 1000
    assert short["effective_tokens"] == len(short["document_token_ids"])


def test_retrieval_change_detects_membership():
    assert retrieval_change(["a", "b"], ["a", "b"]) == 0
    assert retrieval_change(["a", "b"], ["a", "c"]) > 0


def test_tasks_paths_are_refused():
    from pathlib import Path

    try:
        assert_dataset_path_allowed(Path("inspection/LongHealth/eval/task2/x.json"))
    except QualityAwareProtocolError:
        return
    raise AssertionError("task2 path was accepted")


def test_bootstrap_and_holm_are_finite():
    paired = []
    for patient in ("p1", "p2", "p3"):
        for q in range(4):
            paired.append({"patient_id": patient, "question_no": q, "diff": 1 if q == 0 else 0})
    summary = cluster_bootstrap_mean(paired, seed=20260922, n_boot=200)
    assert summary["ci_low"] <= summary["estimate"] <= summary["ci_high"]
    adjusted = holm([("lure", 0.04), ("competing", 0.01), ("dispersion", 0.20)])
    by = {row["name"]: row["holm_p_value"] for row in adjusted}
    assert by["competing"] <= by["lure"] <= by["dispersion"]
    rows_a = [{"patient_id": "p", "question_no": 1, "correct": False}]
    rows_b = [{"patient_id": "p", "question_no": 1, "correct": True}]
    assert paired_difference(rows_a, rows_b)[0]["diff"] == 1
