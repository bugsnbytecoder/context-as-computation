from __future__ import annotations

from pathlib import Path

import pytest

from cac.checkpoints import CheckpointError, CheckpointStore, checkpoint_identity, context_checksum
from cac.chunking import chunk_document
from cac.context_budget_analysis import (
    NO_QUALIFIED_16K_EQUIVALENCE,
    STAGE_B_HARM_SIGNAL,
    ContextBudgetAnalysisError,
    adjacent_information_changes,
    assert_not_empirical_max_as_reference,
    assert_stage_b_claim_language,
    collapse_identical_effective_conditions,
    independent_accuracy_units,
    smallest_16k_equivalent_budget,
)
from cac.context_budget_protocol import (
    FORBIDDEN_PAYLOAD_SUBSTR,
    HISTORICAL_V1_CONFIGURATION_SHA256,
    HISTORICAL_V1_DOCUMENT_SHA256,
    ContextBudgetAuthorizationError,
    ContextBudgetProtocolError,
    assert_aggregates_hidden_until_complete,
    assert_context_budget_execution_allowed,
    assert_path_not_restricted,
    assert_stage_a_synthetic_allowed,
    assert_tasks_2_3_blocked,
    expected_hashes,
    load_json,
    sha256_file,
    validate_context_budget_protocol,
    validate_execution_file,
    validate_historical_v1_immutable,
)
from cac.nested_bm25 import (
    GOLD_QUERY_KEYS,
    assert_exact_nesting,
    assert_no_duplicate_source_intervals,
    bm25_query_text,
    build_max_stream,
    pack_nested_budgets,
)
from cac.parse import parse_letter
from cac.prompts import DOC_SEPARATOR, LLAMA_PROMPT_ID, LLAMA_SYSTEM_PROMPT, LLAMA_USER_TEMPLATE, TEMPLATES, render_user_prompt
from tests.execution_fixtures import stage_a_execution, stage_b_authorized_execution
from tests.fixtures.tokenizer import WhitespaceTokenizer

ROOT = Path(__file__).resolve().parents[1]


class GoldTrap(dict):
    def __getitem__(self, key):
        if key in GOLD_QUERY_KEYS or key in {
            "answer_a",
            "answer_b",
            "answer_c",
            "answer_d",
            "answer_e",
            "explanation",
            "label",
        }:
            if key != "question":
                raise AssertionError(f"disallowed field {key} used during packing")
        return super().__getitem__(key)

    def get(self, key, default=None):
        if key in GOLD_QUERY_KEYS:
            raise AssertionError(f"gold field {key} used during packing")
        return super().get(key, default)


def _synthetic_chunks():
    tok = WhitespaceTokenizer()
    a = chunk_document(
        tok,
        "synth_patient",
        "text_0",
        0,
        "alpha beta gamma unique marker delta epsilon zeta eta theta",
        4,
        1,
    )
    b = chunk_document(
        tok,
        "synth_patient",
        "text_1",
        1,
        "iota kappa unique marker lambda mu nu xi omicron pi",
        4,
        1,
    )
    return tok, a + b


def _item():
    return GoldTrap({"question": "unique marker", "correct_text": "SHOULD_NOT_BE_READ", "evidence_text_ids": ["text_99"]})


def test_protocol_files_validate_and_hashes_match():
    cfg = validate_context_budget_protocol()
    exe = validate_execution_file()
    hashes = expected_hashes()
    manifest = load_json("configs/context_budget_sweep_hash_manifest.json")
    assert hashes["protocol_document_sha256"] == manifest["protocol_document_sha256"]
    assert hashes["protocol_configuration_sha256"] == manifest["protocol_configuration_sha256"]
    assert hashes["prompt_sha256"] == manifest["prompt_sha256"]
    assert exe["protocol_document_sha256"] == hashes["protocol_document_sha256"]
    assert exe["scientific_execution_authorized"] is False
    assert exe["execute_inference"] is False
    assert exe["execute_longhealth_inference"] is False
    assert exe["stage_b_longhealth_authorized"] is False
    assert exe["stage_b_authorization_status"] == "consumed_and_closed"
    assert exe["stage_c_authorized"] is False
    assert exe["stage_c_authorization_status"] == "consumed_and_closed"
    assert exe["stage_c_status"] == "completed_pending_human_review"
    assert exe["status"] == "stage_c_completed_execution_closed"
    assert exe["authorized_by"] is None
    assert exe["open_longhealth"] is False
    assert exe["stage_a_synthetic_authorized"] is False
    assert exe["stage_a_status"] == "validated"
    assert exe["tasks_2_3_authorized"] is False
    assert exe["load_model"] is False
    assert exe["performance_drop_analysis_authorized"] is False
    assert exe["open_protected_stage_b_c_artifacts"] is False
    assert exe["performance_drop_protocol_status"] in {
        "frozen_pending_analysis_authorization",
        "performance_drop_card_amendment_frozen_pending_bounded_card_generation_authorization",
        "performance_drop_cards_generated_pending_nirman_review",
        "performance_drop_human_annotation_authorized_pending_nirman",
        "performance_drop_human_annotation_complete_pending_ingestion",
        "performance_drop_ai_annotation_approved_exploratory_use_closed",
    }
    hist = exe["stage_c_authorization_history"]
    assert hist["authorized_by"] == "Nirman Khadka"
    assert hist["authorization_scope"] == "stage_c_task1_remaining_160_only"
    hist = exe["stage_b_authorization_history"]
    assert hist["authorized_by"] == "Nirman Khadka"
    assert hist["authorization_scope"] == "stage_b_task1_development_40_only"
    assert hist["execution_commit"] == "9d3ba8e39d194c39155de855160f4469153dafa8"
    assert cfg["status"] == "protocol_frozen_pending_execution_approval"
    assert cfg["protocol_version"] == "1.1"
    assert cfg["document_context_budgets_tokens"] == [0, 512, 1024, 2048, 4096, 8192, 16384]
    assert cfg["reader"]["exact_revision"] == "0cb88a4f764b7a12671c53f0838cd831a0843b95"


def test_historical_v1_hashes_unchanged():
    validate_historical_v1_immutable()
    assert sha256_file(ROOT / "docs/protocols/CONTEXT_BUDGET_SWEEP_PROTOCOL_v1.md") == HISTORICAL_V1_DOCUMENT_SHA256
    assert sha256_file(ROOT / "configs/context_budget_sweep_protocol_v1.json") == HISTORICAL_V1_CONFIGURATION_SHA256


def test_prompt_json_matches_code_templates():
    raw = load_json("configs/prompts/llama32_3b_mcq_v1.json")
    spec = TEMPLATES[LLAMA_PROMPT_ID]
    assert raw["system"] == spec["system"] == LLAMA_SYSTEM_PROMPT
    assert raw["user_template"] == spec["user"] == LLAMA_USER_TEMPLATE
    assert raw["document_separator"] == DOC_SEPARATOR
    assert raw["thinking_enabled"] is False


def test_execution_refused_without_authorization():
    with pytest.raises(ContextBudgetAuthorizationError):
        assert_context_budget_execution_allowed()
    with pytest.raises(ContextBudgetAuthorizationError):
        assert_stage_a_synthetic_allowed()
    validate_execution_file(stage_a_execution())
    validate_execution_file(stage_b_authorized_execution())
    with pytest.raises(ContextBudgetAuthorizationError, match="Tasks 2/3"):
        assert_tasks_2_3_blocked()
    blocked = load_json("configs/context_budget_sweep_execution.json")
    blocked["tasks_2_3_authorized"] = True
    with pytest.raises(ContextBudgetProtocolError, match="tasks_2_3"):
        validate_execution_file(blocked)
    blocked = load_json("configs/context_budget_sweep_execution.json")
    blocked["open_task2"] = True
    with pytest.raises(ContextBudgetProtocolError):
        validate_execution_file(blocked)
    for needle in FORBIDDEN_PAYLOAD_SUBSTR[:3]:
        with pytest.raises(ContextBudgetAuthorizationError):
            assert_path_not_restricted(f"inspection/LongHealth/data/{needle}")


def test_zero_context_and_nesting():
    tok, chunks = _synthetic_chunks()
    item = _item()
    packs = pack_nested_budgets(item, chunks, tok, [0, 4, 8, 16, 64])
    assert packs[0].actual_document_tokens == 0
    assert packs[0].document_text == ""
    assert packs[0].empty_document_context is True
    assert_exact_nesting(packs)
    prompt_item = {
        "question": "unique marker",
        "answer_a": "one",
        "answer_b": "two",
        "answer_c": "three",
        "answer_d": "four",
        "answer_e": "five",
    }
    p0 = render_user_prompt(prompt_item, packs[0].document_text, LLAMA_PROMPT_ID)
    p4 = render_user_prompt(prompt_item, packs[4].document_text, LLAMA_PROMPT_ID)
    assert "--------------BEGIN DOCUMENTS--------------" in p0
    assert "--------------END DOCUMENTS--------------" in p0
    assert p0.split("--------------BEGIN DOCUMENTS--------------")[0] == p4.split("--------------BEGIN DOCUMENTS--------------")[0]
    assert p0.split("--------------END DOCUMENTS--------------")[1] == p4.split("--------------END DOCUMENTS--------------")[1]
    assert bm25_query_text(item) == "unique marker"


def test_separators_count_in_document_stream():
    tok, chunks = _synthetic_chunks()
    stream = build_max_stream(_item(), chunks, tok)
    sep_n = len(tok.encode(DOC_SEPARATOR, add_special_tokens=False))
    content_n = sum(len(tok.encode(u["text"], add_special_tokens=False)) for u in stream["units"])
    n_seps = 0
    prev = None
    for unit in stream["units"]:
        if prev is not None:
            same_cont = prev["text_id"] == unit["text_id"] and prev["end_token"] == unit["start_token"]
            if not same_cont:
                n_seps += 1
        prev = unit
    assert len(stream["max_ids"]) == content_n + n_seps * sep_n
    assert n_seps >= 1


def test_identical_effective_conditions_not_independent():
    tok, chunks = _synthetic_chunks()
    packs = pack_nested_budgets(_item(), chunks, tok, [0, 512, 1024, 2048])
    groups = collapse_identical_effective_conditions(packs)
    independent = independent_accuracy_units(packs)
    assert packs[0].effective_stream_sha256 != packs[512].effective_stream_sha256 or packs[512].actual_document_tokens == 0
    assert len(independent) <= len(packs)
    assert sum(len(v) for v in groups.values()) == len(packs)
    # short synthetic stream: 512, 1024, 2048 collapse if max tokens < 512
    max_n = max(p.actual_document_tokens for p in packs.values())
    if max_n < 512:
        assert packs[512].effective_stream_sha256 == packs[1024].effective_stream_sha256 == packs[2048].effective_stream_sha256
        assert len(independent) == 2  # P_0 and full stream
        changes = adjacent_information_changes(packs)
        assert changes[0][2] is True
        assert changes[1][2] is False
        assert changes[2][2] is False


def test_sixteen_k_equivalence_rule_and_no_qualified_outcome():
    assert smallest_16k_equivalent_budget([]) == NO_QUALIFIED_16K_EQUIVALENCE
    assert smallest_16k_equivalent_budget([1024, 2048, 4096]) == 1024
    with pytest.raises(ContextBudgetAnalysisError):
        assert_not_empirical_max_as_reference(2048, 2048)


def test_stage_b_claim_language_guard():
    assert_stage_b_claim_language(STAGE_B_HARM_SIGNAL)
    with pytest.raises(ContextBudgetAnalysisError):
        assert_stage_b_claim_language("confirmed harm at 8K")
    with pytest.raises(ContextBudgetAnalysisError):
        assert_stage_b_claim_language("Stage B showed statistical significance")


def test_nested_bm25_properties():
    tok, chunks = _synthetic_chunks()
    item = _item()
    budgets = [0, 4, 8, 16, 64]
    packs = pack_nested_budgets(item, chunks, tok, budgets)
    assert_exact_nesting(packs)
    stream = build_max_stream(item, chunks, tok)
    assert_no_duplicate_source_intervals(stream["units"])
    for b, pack in packs.items():
        assert pack.actual_document_tokens <= b or b == 0
        if b == 0:
            assert pack.actual_document_tokens == 0
        assert pack.ranking_sha256 == stream["ranking_sha256"]
    again = pack_nested_budgets(item, chunks, tok, budgets)
    for b in budgets:
        assert packs[b].context_sha256 == again[b].context_sha256
        assert packs[b].effective_stream_sha256 == again[b].effective_stream_sha256


def test_empty_record_not_padded():
    tok = WhitespaceTokenizer()
    item = {"question": "anything"}
    packs = pack_nested_budgets(item, [], tok, [0, 512])
    assert packs[0].empty_document_context is True
    assert packs[512].empty_document_context is True
    assert packs[0].effective_stream_sha256 == packs[512].effective_stream_sha256
    assert packs[0].document_text == packs[512].document_text == ""


def test_parser_strips_reasoning_tags():
    letter, status = parse_letter("<think>ignore B</think>\nThe correct answer is A: sky")
    assert (letter, status) == ("A", "valid")


def test_resume_contract_skips_completed_and_refuses_overwrite(tmp_path):
    store = CheckpointStore(tmp_path)
    ident = checkpoint_identity(
        protocol_version="1.1",
        document_sha256="a",
        configuration_sha256="b",
        execution_commit=None,
        dataset_revision="synth",
        condition_id="llama32_3b_nested_bm25_0",
        model_repository="meta-llama/Llama-3.2-3B-Instruct",
        model_revision="0cb88a4f764b7a12671c53f0838cd831a0843b95",
        patient_id="synth_p",
        question_index=0,
        prompt_version="llama32_3b_mcq_v1",
        selector_version="nested_bm25_v1",
        context_checksum=context_checksum("synthetic"),
        attempt_number=1,
    )
    record = {"parsed_letter": "A", "valid": True}
    store.write_attempt(ident, record)
    store.finalize_completed(ident, record)
    assert store.should_skip(ident) is True
    with pytest.raises(CheckpointError):
        store.finalize_completed(ident, {"parsed_letter": "B", "valid": True})
    store.write_attempt({**ident, "attempt_number": 2}, record)


def test_interim_metrics_hidden(tmp_path):
    (tmp_path / "metrics.json").write_text("{}", encoding="utf-8")
    with pytest.raises(ContextBudgetProtocolError, match="hidden"):
        assert_aggregates_hidden_until_complete(tmp_path, status={"status": "running"})
    assert_aggregates_hidden_until_complete(tmp_path, status={"status": "completed"})
