from __future__ import annotations

import pytest

from cac.chunking import chunk_document
from cac.data import assert_no_reserved
from cac.execute_reader_comparison import apply_decision_rules, output_class
from cac.frozen import chunk_ids_sha256, documents_sha256, reconstruct_documents, verify_chunk_ids
from cac.paired import BOOTSTRAP_SEED, compare_binary, mcnemar_exact_p, paired_bootstrap_acc_diff
from cac.prompts import DOC_SEPARATOR
from tests.fixtures.tokenizer import WhitespaceTokenizer


def test_frozen_reconstruction_hash_and_order():
    tok = WhitespaceTokenizer()
    chunks = chunk_document(tok, "patient_02", "text_0", 0, "alpha beta gamma delta epsilon zeta", 2, 0)
    ids = [chunks[1].chunk_id, chunks[0].chunk_id]
    docs = reconstruct_documents(chunks, ids, DOC_SEPARATOR)
    again = reconstruct_documents(chunks, ids, DOC_SEPARATOR)
    assert docs == again
    assert documents_sha256(docs) == documents_sha256(again)
    assert verify_chunk_ids(ids, ids)
    assert not verify_chunk_ids(ids, list(reversed(ids)))
    assert chunk_ids_sha256(ids) != chunk_ids_sha256(list(reversed(ids)))


def test_frozen_missing_chunk_raises():
    tok = WhitespaceTokenizer()
    chunks = chunk_document(tok, "patient_02", "text_0", 0, "alpha beta gamma delta", 2, 0)
    with pytest.raises(RuntimeError, match="Frozen chunk"):
        reconstruct_documents(chunks, ["patient_02:text_0:99"])


def test_mcnemar_and_bootstrap_seed():
    a = {f"q{i:02d}": True for i in range(40)}
    b = dict(a)
    for i in range(4):
        a[f"q{i:02d}"] = True
        b[f"q{i:02d}"] = False
    for i in range(4, 6):
        a[f"q{i:02d}"] = False
        b[f"q{i:02d}"] = True
    exact = mcnemar_exact_p(4, 2)
    assert exact["n_discordant"] == 6
    assert 0 < exact["p_two_sided"] <= 1
    boot = paired_bootstrap_acc_diff(a, b, seed=BOOTSTRAP_SEED, replicates=200)
    boot2 = paired_bootstrap_acc_diff(a, b, seed=BOOTSTRAP_SEED, replicates=200)
    assert boot == boot2
    assert boot["seed"] == 20260912
    cmp = compare_binary("3b", a, "1p5", b)
    assert cmp["a_only_correct"] == 4
    assert cmp["b_only_correct"] == 2
    assert "mcnemar_exact" in cmp


def test_output_class_ambiguous():
    assert output_class("The correct answer is A: foo") == "valid"
    assert output_class("The correct answer is A: foo The correct answer is B: bar") == "ambiguous"
    assert output_class("") == "invalid"


def test_decision_rules_thresholds():
    pass_a = apply_decision_rules(neigh_gain_pp=10.0, oracle_gain_pp=0.0, valid_ok=True, neigh_vs_bm25_pp=0.0)
    assert pass_a["stronger_reader_benefit"] == "Pass"
    fail_a = apply_decision_rules(neigh_gain_pp=9.9, oracle_gain_pp=9.9, valid_ok=True, neigh_vs_bm25_pp=10.0)
    assert fail_a["stronger_reader_benefit"] == "Fail"
    assert fail_a["neighborhood_benefit_with_3b"] == "Pass"


def test_reserved_guard():
    with pytest.raises(RuntimeError, match="Reserved"):
        assert_no_reserved(["patient_01"], ["patient_01"], context="3b test")
