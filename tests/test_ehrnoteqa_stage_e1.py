"""Runner tests for EHRNoteQA Stage E1. Fixtures are synthetic and nonclinical."""

from __future__ import annotations

import json

import pytest

from cac.ehrnoteqa_stage_e1 import (
    AuthorizationError,
    assert_development_keys,
    assert_stage_e1_open,
    execute_matrix,
    execute_timing,
    prompt_token_ids,
    summarize_accuracy,
)
from cac.template_fairness import canonical_message, render_native


class FakeTokenizer:
    def encode(self, text, add_special_tokens=False):
        return [ord(character) for character in text]

    def decode(self, ids):
        return "".join(chr(int(token)) for token in ids)

    def apply_chat_template(self, messages, tokenize=False, add_generation_prompt=True, date_string=None):
        assert date_string == "26 Jul 2024"
        return "DATE 26 Jul 2024\n" + messages[0]["content"] + "\n" + messages[1]["content"]

    chat_template = "date_string"


def _item(key: str, text: str, answer: str = "A") -> dict:
    choices = {"A": "red", "B": "blue", "C": "green", "D": "yellow", "E": "white"}
    return {
        "internal_key": key,
        "item_sha256": f"sha-{key}",
        "stratum": "level1|1",
        "assignment": "development",
        "question": "Which color is named?",
        "choices": choices,
        "answer": answer,
        "question_sha256": f"question-{key}",
        "construction_status": "ok",
        "full_document_tokens": len(text),
        "document_ids": [ord(character) for character in text],
        "construction_seconds": 0.01,
    }


def _ok(text="The correct answer is A"):
    return {
        "raw_output": text,
        "generation_tokens": 6,
        "capped": False,
        "finish_reason": "stop",
        "ttft_s": 0.1,
        "end_to_end_s": 0.2,
        "prompt_tps": 100.0,
        "generation_tps": 30.0,
        "peak_metal_memory_gb": 1.0,
    }


def test_confirmation_keys_are_rejected():
    assert_development_keys(["dev"], {"dev"}, {"conf"})
    with pytest.raises(AuthorizationError):
        assert_development_keys(["conf"], {"dev"}, {"conf"})


def test_closed_authorization_rejects_execution():
    with pytest.raises(AuthorizationError):
        assert_stage_e1_open({"stage_e1_authorized": False})
    with pytest.raises(AuthorizationError):
        assert_stage_e1_open(
            {
                "authorized_by": "Nirman Khadka",
                "authorized_scope": "ehrnoteqa_stage_e1_development_192_only",
                "stage_e1_authorized": True,
                "stage_e2_authorized": True,
            }
        )


def test_prompt_tokens_keep_exact_document_prefix():
    tokenizer = FakeTokenizer()
    full = [ord(character) for character in "abcdef"]
    prefix = full[:3]
    choices = {"A": "red", "B": "blue", "C": "green", "D": "yellow", "E": "white"}
    full_ids = prompt_token_ids(tokenizer, full, "abcdef", "Which color is named?", choices)
    prompt_token_ids(tokenizer, prefix, "abc", "Which color is named?", choices)
    assert any(full_ids[index : index + len(full)] == full for index in range(len(full_ids) - len(full) + 1))
    assert prefix == full[: len(prefix)]


def test_identical_conditions_collapse_and_resume(tmp_path):
    tokenizer = FakeTokenizer()
    calls = {"n": 0}

    def generate(_prompt):
        calls["n"] += 1
        if calls["n"] == 2:
            raise KeyboardInterrupt
        return _ok()

    items = [_item("one", "short"), _item("two", "other")]
    keys = {"one", "two"}
    progress = tmp_path / "progress.json"
    errors = tmp_path / "errors.jsonl"
    with pytest.raises(KeyboardInterrupt):
        execute_matrix(
            items,
            model_id="llama32_1b",
            conditions=("P_512", "P_full"),
            checkpoint_dir=tmp_path / "calls",
            generate_fn=generate,
            development_keys=keys,
            confirmation_keys=set(),
            progress_path=progress,
            error_path=errors,
            started=0.0,
            decode_prefix=tokenizer.decode,
            tokenizer=tokenizer,
        )
    first = json.loads(next((tmp_path / "calls").glob("*one*P_512*")).read_text(encoding="utf-8"))
    assert first["parsed_letter"] == "A"
    assert first["correct"] is True
    calls["n"] = 0

    def generate_again(_prompt):
        calls["n"] += 1
        return _ok("The correct answer is B")

    execute_matrix(
        items,
        model_id="llama32_1b",
        conditions=("P_512", "P_full"),
        checkpoint_dir=tmp_path / "calls",
        generate_fn=generate_again,
        development_keys=keys,
        confirmation_keys=set(),
        progress_path=progress,
        error_path=errors,
        started=0.0,
        decode_prefix=tokenizer.decode,
        tokenizer=tokenizer,
    )
    reread = json.loads(next((tmp_path / "calls").glob("*one*P_512*")).read_text(encoding="utf-8"))
    assert reread["parsed_letter"] == "A"
    assert reread["raw_output"] == "The correct answer is A"
    siblings = list((tmp_path / "calls").glob("*one*"))
    assert len(siblings) == 2
    assert sum(1 for path in siblings if json.loads(path.read_text(encoding="utf-8"))["reused"]) == 1
    assert calls["n"] == 1
    progress_row = json.loads(progress.read_text(encoding="utf-8"))
    assert "accuracy" not in progress_row
    assert "question" not in progress.read_text(encoding="utf-8")


def test_summary_uses_changed_context_only():
    rows = []
    for model_id, full_correct in (("llama32_3b", True), ("llama31_8b", False)):
        for item, full_len, correct_full in (("a", 3000, full_correct), ("b", 1000, True)):
            for requested, correct in (("P_2048", False), ("P_full", correct_full)):
                rows.append(
                    {
                        "model_id": model_id,
                        "item_sha256": item,
                        "requested": requested,
                        "effective_document_tokens": min(2048, full_len) if requested == "P_2048" else full_len,
                        "full_document_tokens": full_len,
                        "correct": correct,
                        "parser_status": "valid",
                        "technical_status": "success",
                        "stratum": "level1|1",
                        "reused": False,
                        "capped": False,
                        "prompt_sha256": f"{model_id}-{item}-{requested}",
                    }
                )
    summary = summarize_accuracy(rows)
    assert summary["models"]["llama32_3b"]["contrasts"]["full_minus_2048"]["n"] == 1
    assert summary["confirmatory_rule"] == "reserved_for_stage_e2"
    assert summary["interaction_8b_minus_3b"]["n"] == 1


def test_timing_checkpoints_keep_warmups_separate(tmp_path):
    tokenizer = FakeTokenizer()
    calls = {"n": 0}

    def generate(_prompt):
        calls["n"] += 1
        return _ok()

    execute_timing(
        [_item("one", "timing-note")],
        model_id="llama32_1b",
        checkpoint_dir=tmp_path,
        generate_fn=generate,
        development_keys={"one"},
        confirmation_keys=set(),
        progress_path=tmp_path / "progress.json",
        error_path=tmp_path / "errors.jsonl",
        started=0.0,
        decode_prefix=tokenizer.decode,
        tokenizer=tokenizer,
    )
    assert calls["n"] == 15
    rows = [json.loads(path.read_text(encoding="utf-8")) for path in tmp_path.glob("*.json") if path.name != "progress.json"]
    assert sum(1 for row in rows if row["role"] == "warmup") == 6
    assert sum(1 for row in rows if row["role"] == "measured") == 9
    assert all(row["kv_cache_reused"] is False for row in rows)


def test_native_template_date_constant_is_used():
    tokenizer = FakeTokenizer()
    message = canonical_message(
        document="alpha",
        question="Which color is named?",
        choices={"A": "red", "B": "blue", "C": "green", "D": "yellow", "E": "white"},
    )
    rendered = render_native(tokenizer, message)
    assert "26 Jul 2024" in rendered
    assert "gold" not in message["system_instruction"].lower()
