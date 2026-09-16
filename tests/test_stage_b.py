from __future__ import annotations

import json
from pathlib import Path

import pytest

from cac.context_budget_protocol import ContextBudgetAuthorizationError, assert_tasks_2_3_blocked
from cac.parse import gold_letter
from cac.prompts import LLAMA_PROMPT_ID, build_messages
from cac.stage_a_runner import count_tokens, prompt_sha256
from cac.stage_b_complexity import freeze_complexity_labels
from cac.stage_b_load import load_stage_b_task1_dev40
from cac.stage_b_runner import run_stage_b
from tests.execution_fixtures import stage_b_authorized_execution
from tests.fixtures.tokenizer import WhitespaceTokenizer

ROOT = Path(__file__).resolve().parents[1]
SYNTH_DATA = ROOT / "tests/fixtures/synthetic_longhealth.json"
SYNTH_CSV = ROOT / "tests/fixtures/synthetic_answer_locations.csv"
SYNTH_SPLIT = ROOT / "tests/fixtures/synthetic_split.json"


def dummy_generate(model, tokenizer, item, documents, *, max_tokens=64, **_kwargs):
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
        "no_silent_truncation_verified": True,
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


def test_stage_b_loader_skips_reserved_and_task23(tmp_path):
    raw = json.loads(SYNTH_DATA.read_text())
    raw["patient_02"]["questions"].append(
        {
            "No": 10,
            "question": "must-not-load",
            "answer_a": "a",
            "answer_b": "b",
            "answer_c": "c",
            "answer_d": "d",
            "answer_e": "e",
            "correct": "a",
            "answer_location": {"text_0": "x"},
        }
    )
    data_path = tmp_path / "bench.json"
    data_path.write_text(json.dumps(raw))
    bundle, csv_rows = load_stage_b_task1_dev40(
        data_path,
        SYNTH_SPLIT,
        SYNTH_CSV,
        authorized_patients=["patient_02"],
        question_nos=(0,),
        execution=stage_b_authorized_execution(),
    )
    assert list(bundle.patients) == ["patient_02"]
    assert len(bundle.items) == 1
    assert bundle.items[0]["question_no"] == 0
    assert all(r["patient_id"] == "patient_02" for r in csv_rows)
    labels = freeze_complexity_labels(bundle.items, bundle.patients, csv_rows)
    assert labels["items"][0]["item_id"] == "patient_02_q00"
    assert "correct" not in labels["items"][0]


def test_stage_c_and_task23_access_rejected():
    with pytest.raises(ContextBudgetAuthorizationError, match="Tasks 2/3"):
        assert_tasks_2_3_blocked()


def test_stage_b_dummy_matrix(tmp_path):
    tok = WhitespaceTokenizer()
    out = run_stage_b(
        run_dir=tmp_path / "run",
        generate_fn=dummy_generate,
        tokenizer=tok,
        model=None,
        load_model=False,
        dataset_path=SYNTH_DATA,
        csv_path=SYNTH_CSV,
        split_path=SYNTH_SPLIT,
        authorized_patients=["patient_02"],
        question_nos=(0,),
        do_timing=True,
        skip_preflight=True,
        execution=stage_b_authorized_execution(),
    )
    assert out["n_items"] == 1
    assert out["n_patients"] == 1
    assert out["p0_zero_document_tokens"] is True
    assert out["no_silent_truncation_verified"] is True
    assert out["analysis"]["accuracy_by_requested_budget"]["0"]["n"] == 1
    assert out["analysis"]["p0"]["accuracy"] == 1.0
    metrics = json.loads((tmp_path / "run" / "metrics.json").read_text())
    blob = json.dumps(metrics)
    assert "must-not-load" not in blob
    assert "alpha beta" not in blob
