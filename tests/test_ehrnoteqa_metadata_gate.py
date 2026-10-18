"""Authorization and schema tests for the EHRNoteQA metadata gate."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from cac.ehrnoteqa_metadata_gate import (
    AuthorizationError,
    MetadataGateError,
    assert_execution_allowed,
    assert_public,
    assert_synthetic_path,
    build_report,
    inspect_records,
    load_config,
)

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "configs" / "ehrnoteqa_metadata_gate_v1.json"
FIXTURES = ROOT / "tests" / "fixtures" / "ehrnoteqa_metadata_gate"
SOURCE = ROOT / "cac" / "ehrnoteqa_metadata_gate.py"
SCRIPT = ROOT / "scripts" / "ehrnoteqa_metadata_gate.py"


def _config() -> dict:
    return load_config(CONFIG)


def _questions() -> list[dict]:
    return [json.loads(line) for line in (FIXTURES / "questions.jsonl").read_text(encoding="utf-8").splitlines()]


def _notes() -> list[dict]:
    return [json.loads(line) for line in (FIXTURES / "notes.jsonl").read_text(encoding="utf-8").splitlines()]


def test_default_config_refuses_real_data_and_allows_synthetic_only():
    config = _config()
    assert config["authorized_credentialed_data_access"] is False
    assert config["ehrnoteqa_metadata_inspection"] is False
    assert config["mimic_iv_note_linkage_inspection"] is False
    assert config["local_only_processing"] is False
    assert config["model_inference_authorized"] is False
    assert config["budget_freeze_authorized"] is False
    with pytest.raises(AuthorizationError):
        assert_execution_allowed(config, "real")
    assert_execution_allowed(config, "synthetic")


def test_blocked_capabilities_and_outside_paths_fail_closed(tmp_path: Path):
    config = _config()
    config["external_network_authorized"] = True
    with pytest.raises(AuthorizationError):
        assert_execution_allowed(config, "synthetic")
    opened = _config()
    for flag in (
        "authorized_credentialed_data_access",
        "ehrnoteqa_metadata_inspection",
        "mimic_iv_note_linkage_inspection",
        "local_only_processing",
    ):
        opened[flag] = True
    assert_execution_allowed(opened, "real")
    with pytest.raises(AuthorizationError):
        assert_execution_allowed(opened, "synthetic")
    outside = tmp_path / "questions.jsonl"
    outside.write_text("{}\n", encoding="utf-8")
    with pytest.raises(AuthorizationError):
        assert_synthetic_path(outside, FIXTURES)


def test_synthetic_schema_and_public_report_hide_text(tmp_path: Path):
    report = build_report(
        questions_path=FIXTURES / "questions.jsonl",
        notes_path=FIXTURES / "notes.jsonl",
        config=_config(),
        mode="synthetic",
    )
    records = report["records"]
    assert records["n_items"] == 5
    assert records["n_unique_patients"] == 5
    assert records["splits_present"] is False
    assert records["level_counts"] == {"Level1": 3, "Level2": 2, "other": 0}
    assert records["one_note_items"] == 3
    assert records["multi_note_items"] == 2
    assert records["unresolved_note_links"] == 0
    assert records["duplicate_question_hashes"] == 0
    assert records["answer_choice_counts"] == {letter: 1 for letter in "ABCDE"}
    assert records["budget_frozen"] is False
    assert report["inference_performed"] is False
    assert report["weights_loaded"] is False
    assert_public(report)
    blob = json.dumps(report)
    assert "marble clock" not in blob
    assert "yard-north" not in blob


def test_missing_duplicate_and_unresolved_records_are_counted():
    questions = _questions()
    notes = _notes()
    questions[0]["answer"] = ""
    questions.append(dict(questions[1]))
    notes = [note for note in notes if note["patient_key"] != "yard-west"]
    summary = inspect_records(questions, notes)
    assert summary["missing_or_invalid_field_count"] >= 1
    assert summary["duplicate_question_hashes"] == 1
    assert summary["patients_with_multiple_questions"] == 1
    assert summary["unresolved_note_links"] == 1


def test_missing_file_fails_without_reading_a_substitute(tmp_path: Path):
    with pytest.raises(MetadataGateError, match="missing"):
        build_report(
            questions_path=tmp_path / "absent.jsonl",
            notes_path=FIXTURES / "notes.jsonl",
            config=_config(),
            mode="synthetic",
        )


def test_implementation_does_not_generate_or_call_network():
    text = SOURCE.read_text(encoding="utf-8") + SCRIPT.read_text(encoding="utf-8")
    for token in ("mlx_lm", "requests", "httpx", "urllib", "stream_generate", "safetensors"):
        assert token not in text


def test_tokenizer_accounting_uses_local_tokenizers_only():
    from transformers import AutoTokenizer

    folders = {
        "llama32_1b": ROOT / "artifacts" / "models" / "meta-llama-Llama-3.2-1B-Instruct-mlx-4bit",
        "llama32_3b": ROOT / "artifacts" / "models" / "meta-llama-Llama-3.2-3B-Instruct-mlx-4bit",
        "llama31_8b": ROOT / "artifacts" / "models" / "meta-llama-Llama-3.1-8B-Instruct-mlx-4bit",
    }
    if not all((folder / "tokenizer.json").is_file() for folder in folders.values()):
        pytest.skip("local tokenizers are not present")
    tokenizers = {name: AutoTokenizer.from_pretrained(folder, local_files_only=True) for name, folder in folders.items()}
    from cac.ehrnoteqa_metadata_gate import tokenize_records

    report = tokenize_records(_questions(), _notes(), tokenizers, {name: 131072 for name in folders})
    assert report["document_token_ids_equal_across_models"] is True
    assert report["equivalent_document_content"] is True
    assert report["isolated_document_token_span_unchanged"] is False
    for name, row in report["models"].items():
        assert row["document_tokens"]["n"] == 5
        assert row["template_overhead_tokens"]["min"] > 0
        assert row["total_prompt_tokens"]["min"] > row["document_tokens"]["min"]
        assert row["effective_available_context_tokens"]["min"] > 0
        assert "16384" in row["document_tokens"]["share_reaching_candidate_length"]
    east = report["models"]["llama32_1b"]["document_tokens"]["max"]
    assert east >= 1024
    assert report["models"]["llama32_1b"]["document_tokens"]["share_reaching_candidate_length"]["8192"] == 0.0
