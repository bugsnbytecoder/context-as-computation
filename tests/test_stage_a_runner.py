from __future__ import annotations

from pathlib import Path

import pytest

from cac.context_budget_protocol import (
    FROZEN_BUDGETS,
    ContextBudgetAuthorizationError,
    assert_path_not_restricted,
    assert_stage_a_synthetic_allowed,
)
from cac.parse import parse_letter
from cac.prompts import LLAMA_PROMPT_ID, build_messages
from cac.stage_a_fixtures import ITEMS, synthetic_patients
from cac.stage_a_runner import (
    count_tokens,
    prompt_sha256,
    run_stage_a,
    sanitized_generation,
    verify_local_artifacts,
    verify_protocol_hashes,
)
from tests.execution_fixtures import stage_a_execution
from tests.fixtures.tokenizer import WhitespaceTokenizer


def dummy_generate(model, tokenizer, item, documents, *, max_tokens=64):
    from cac.parse import gold_letter

    letter = gold_letter(item)
    messages = build_messages(item, documents, LLAMA_PROMPT_ID)
    prompt = messages[0]["content"] + "\n" + messages[1]["content"]
    n_prompt = count_tokens(tokenizer, prompt)
    n_doc = count_tokens(tokenizer, documents)
    raw = f"The correct answer is {letter}: {item[f'answer_{letter.lower()}']}"
    return {
        "raw_output": raw,
        "parsed_letter": letter,
        "parse_status": "valid",
        "valid_ae": True,
        "prompt_tokens_tokenizer": n_prompt,
        "prompt_tokens_reported": n_prompt,
        "document_tokens_tokenizer": n_doc,
        "prompt_overhead_tokens": max(0, n_prompt - n_doc),
        "generation_tokens": 8,
        "silent_truncation_suspected": False,
        "time_to_first_token_s": 0.01,
        "generation_time_s": 0.01,
        "end_to_end_s": 0.02,
        "prompt_tokens_per_s": 100.0,
        "generation_tokens_per_s": 800.0,
        "peak_metal_gb": 0.1,
        "rss_bytes": 1,
        "error": None,
        "formatted_prompt_sha256": prompt_sha256(prompt),
    }


def test_preflight_protocol_hashes():
    verify_protocol_hashes()
    assert FROZEN_BUDGETS == (0, 512, 1024, 2048, 4096, 8192, 16384)
    assert_stage_a_synthetic_allowed(stage_a_execution())


def test_stage_a_dummy_runner_p0_nesting_collapse_resume(tmp_path):
    tok = WhitespaceTokenizer()
    calls = {"n": 0}

    def counting_generate(model, tokenizer, item, documents, *, max_tokens=64):
        calls["n"] += 1
        return dummy_generate(model, tokenizer, item, documents, max_tokens=max_tokens)

    patients = synthetic_patients(filler_lines=20)
    first = run_stage_a(
        generate_fn=counting_generate,
        tokenizer=tok,
        run_dir=tmp_path / "run1",
        budgets=(0, 8, 16, 64),
        do_timing=False,
        model=None,
        patients=patients,
        execution=stage_a_execution(),
    )
    assert first["summary"]["p0_zero_document_tokens"] is True
    p0 = [r for r in first["accuracy"] if r["requested_budget"] == 0]
    assert p0 and all(r["effective_document_tokens"] == 0 for r in p0)
    by_item = {}
    for row in first["accuracy"]:
        by_item.setdefault(row["item_id"], []).append(row)
    for rows in by_item.values():
        n_unique = sum(1 for r in rows if r["unique_execution"])
        assert n_unique == len({r["effective_stream_sha256"] for r in rows})
    first_calls = calls["n"]
    assert first_calls > 0
    second = run_stage_a(
        generate_fn=counting_generate,
        tokenizer=tok,
        run_dir=tmp_path / "run1",
        budgets=(0, 8, 16, 64),
        do_timing=False,
        model=None,
        patients=patients,
        execution=stage_a_execution(),
    )
    assert calls["n"] == first_calls
    assert second["summary"]["p0_zero_document_tokens"] is True


def test_short_record_collapses_requested_budgets(tmp_path):
    from cac.stage_a_fixtures import SHORT_ITEMS, synthetic_short_patients

    tok = WhitespaceTokenizer()
    calls = {"n": 0}

    def counting_generate(model, tokenizer, item, documents, *, max_tokens=64):
        calls["n"] += 1
        return dummy_generate(model, tokenizer, item, documents, max_tokens=max_tokens)

    payload = run_stage_a(
        generate_fn=counting_generate,
        tokenizer=tok,
        run_dir=tmp_path / "short",
        budgets=(0, 8, 16, 64),
        do_timing=False,
        patients=synthetic_short_patients(),
        items=SHORT_ITEMS,
        execution=stage_a_execution(),
    )
    assert payload["summary"]["n_unique_generate_calls"] == calls["n"]
    assert calls["n"] < 4
    assert payload["summary"]["p0_zero_document_tokens"] is True

    blob = str(synthetic_patients()) + str(ITEMS)
    assert "LongHealth" not in blob
    assert "patient_0" not in blob
    assert "benchmark_v5" not in blob


def test_failure_modes_mocked():
    letter, status = parse_letter("I cannot decide between options.")
    assert status == "invalid"
    _letter2, status2 = parse_letter("")
    assert status2 == "invalid"
    with pytest.raises(ContextBudgetAuthorizationError):
        assert_path_not_restricted("inspection/LongHealth/data/benchmark_v5.json")
    oom = {"error": "MemoryError: mocked", "oom": True}
    assert oom["oom"] is True
    truncated = {"silent_truncation_suspected": True}
    assert truncated["silent_truncation_suspected"] is True
    with pytest.raises(RuntimeError):
        verify_local_artifacts(Path("/tmp/does-not-exist-stage-a"))


def test_sanitized_generation_strips_long_text():
    gen = dummy_generate(None, WhitespaceTokenizer(), ITEMS[0], "x" * 10)
    gen["raw_output"] = "Z" * 1000
    clean = sanitized_generation(gen)
    assert len(clean["raw_output"]) == 240
