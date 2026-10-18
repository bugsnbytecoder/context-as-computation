"""Schema and linkage tests for the real EHRNoteQA metadata adapter."""

from __future__ import annotations

import gzip
import hashlib
import json
from pathlib import Path

import pytest

from cac.ehrnoteqa_metadata_gate import AuthorizationError
from cac.ehrnoteqa_real_metadata import (
    build_real_report,
    full_length_distribution,
    gate_decision,
    link_discharge_notes,
    recommend_budget_grid,
)

ROOT = Path(__file__).resolve().parents[1]


class _Tokenizer:
    def encode(self, text, add_special_tokens=False):
        return [ord(character) for character in text]

    def apply_chat_template(self, messages, tokenize=False, add_generation_prompt=True, date_string=None):
        return messages[1]["content"]


def _question(**overrides) -> dict:
    row = {
        "category": "Level1",
        "num_notes": 1,
        "patient_id": 1,
        "clinician": "reviewer",
        "question": "Which color does the north yard registry assign?",
        "choice_A": "amber",
        "choice_B": "crimson",
        "choice_C": "ivory",
        "choice_D": "violet",
        "choice_E": "copper",
        "answer": "A",
    }
    row.update(overrides)
    return row


def _write_question_file(directory: Path, rows: list[dict]) -> Path:
    path = directory / "EHRNoteQA.jsonl"
    path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    (directory / "SHA256SUMS.txt").write_text(f"{digest}  EHRNoteQA.jsonl\n", encoding="utf-8")
    return path


def _write_discharge(directory: Path, rows: list[dict]) -> Path:
    note_dir = directory / "note"
    note_dir.mkdir()
    path = note_dir / "discharge.csv.gz"
    header = "note_id,subject_id,hadm_id,note_type,note_seq,charttime,storetime,text"
    lines = [header]
    for row in rows:
        lines.append(",".join(str(row[key]) for key in header.split(",")))
    with gzip.open(path, "wt", encoding="utf-8", newline="") as handle:
        handle.write("\n".join(lines) + "\n")
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    (directory / "SHA256SUMS.txt").write_text(f"{digest}  discharge.csv.gz\n", encoding="utf-8")
    return path


def _config() -> dict:
    return {
        "authorized_credentialed_data_access": True,
        "ehrnoteqa_metadata_inspection": True,
        "mimic_iv_note_linkage_inspection": True,
        "local_only_processing": True,
        "authorized_by": "Nirman Khadka",
        "external_network_authorized": False,
        "cloud_inference_authorized": False,
        "model_inference_authorized": False,
        "context_pack_construction_authorized": False,
        "budget_freeze_authorized": False,
    }


def test_length_distribution_reports_requested_percentiles():
    summary = full_length_distribution(list(range(1, 101)))
    assert summary["minimum"] == 1
    assert summary["maximum"] == 100
    assert summary["p10"] == 10.9
    assert summary["share_reaching_at_least"]["512"] == 0.0
    assert "population_standard_deviation" in summary


def test_discharge_link_keeps_exact_matches_and_drops_extra_notes(tmp_path: Path):
    questions = [_question(patient_id=1, num_notes=1), _question(patient_id=2, num_notes=1, question="Which color does the south yard registry assign?")]
    path = _write_discharge(
        tmp_path,
        [
            {"note_id": "n1", "subject_id": 1, "hadm_id": 10, "note_type": "DS", "note_seq": 1, "charttime": "2180-01-01", "storetime": "2180-01-02", "text": "The north yard registry says amber."},
            {"note_id": "n2", "subject_id": 2, "hadm_id": 20, "note_type": "DS", "note_seq": 1, "charttime": "2180-01-01", "storetime": "2180-01-02", "text": "The south yard registry says crimson."},
            {"note_id": "n3", "subject_id": 2, "hadm_id": 21, "note_type": "DS", "note_seq": 2, "charttime": "2180-02-01", "storetime": "2180-02-02", "text": "An extra south yard board is not requested."},
            {"note_id": "n9", "subject_id": 9, "hadm_id": 90, "note_type": "DS", "note_seq": 1, "charttime": "2180-01-01", "storetime": "2180-01-02", "text": "Unrequested yard text stays out of the pack."},
        ],
    )
    linked = link_discharge_notes(questions, path)
    assert linked["resolved_items"] == 1
    assert linked["ambiguous_items"] == 1
    assert linked["unique_linked_notes"] == 1
    assert linked["radiology_opened"] is False
    assert linked["unrelated_discharge_text_retained"] is False
    assert linked["items"][1]["notes"] == []


def test_radiology_table_is_refused(tmp_path: Path):
    path = tmp_path / "radiology.csv.gz"
    path.write_bytes(b"")
    with pytest.raises(AuthorizationError):
        link_discharge_notes([_question()], path)


def test_real_report_hides_note_text_and_can_pass(tmp_path: Path):
    questions_dir = tmp_path / "questions"
    discharge_dir = tmp_path / "discharge"
    questions_dir.mkdir()
    discharge_dir.mkdir()
    long_text = "The east yard registry says ivory. " * 200
    short_text = "The west yard registry says violet. " * 80
    questions_path = _write_question_file(
        questions_dir,
        [
            _question(patient_id=1, category="Level1", question="Which color does the east yard registry assign?"),
            _question(patient_id=2, category="Level2", answer="B", question="Which color does the west yard registry assign?"),
        ],
    )
    discharge_path = _write_discharge(
        discharge_dir,
        [
            {"note_id": "n1", "subject_id": 1, "hadm_id": 10, "note_type": "DS", "note_seq": 1, "charttime": "2180-01-01", "storetime": "2180-01-02", "text": long_text},
            {"note_id": "n2", "subject_id": 2, "hadm_id": 11, "note_type": "DS", "note_seq": 1, "charttime": "2180-01-03", "storetime": "2180-01-04", "text": short_text},
        ],
    )
    report = build_real_report(
        questions_path=questions_path,
        discharge_path=discharge_path,
        questions_dir=questions_dir,
        discharge_dir=discharge_dir,
        config=_config(),
        tokenizers={"llama32_1b": _Tokenizer(), "llama32_3b": _Tokenizer(), "llama31_8b": _Tokenizer()},
        tokenizer_fingerprints={"llama32_1b": "abc"},
        context_lengths={"llama32_1b": 131072, "llama32_3b": 131072, "llama31_8b": 131072},
    )
    blob = json.dumps(report)
    assert "east yard registry says ivory" not in blob
    assert "Which color" not in blob
    assert report["population"]["n_items"] == 2
    assert report["population"]["official_level_field_present"] is True
    assert report["linkage"]["resolved_items"] == 2
    assert report["decision"]["decision"] == "PASS"
    assert report["candidate_budget_grid"]["frozen"] is False
    assert report["weights_loaded"] is False
    assert report["dataset_identity"]["radiology_used_for_linkage"] is False


def test_gate_decision_narrows_when_level_is_absent():
    population = {
        "n_items": 10,
        "missing_field_counts": {},
        "invalid_answer_letters": 0,
        "official_level_field_present": False,
    }
    linkage = {
        "resolved_items": 10,
        "ambiguous_items": 0,
        "unresolved_items": 0,
        "non_discharge_rows_in_requested_patients": 0,
    }
    grid = {"p90_minus_p10_tokens": 1000, "packs_reach_4096": True, "natural_contrast_supported": True}
    assert gate_decision(population, linkage, grid)["decision"] == "CONDITIONAL PASS"
    grid = recommend_budget_grid({"document_tokens": {"p10": 100, "p25": 200, "median": 300, "p75": 400, "p90": 500, "p95": 600, "maximum": 700, "share_reaching_at_least": {}}})
    assert grid["frozen"] is False
    assert grid["natural_contrast_supported"] is False


def test_committed_real_authorization_stays_closed():
    path = ROOT / "configs" / "ehrnoteqa_real_metadata_authorization_v1.json"
    if not path.is_file():
        pytest.skip("real authorization history is written by the credentialed run")
    config = json.loads(path.read_text(encoding="utf-8"))
    for flag in (
        "authorized_credentialed_data_access",
        "ehrnoteqa_metadata_inspection",
        "mimic_iv_note_linkage_inspection",
        "local_only_processing",
        "model_inference_authorized",
        "budget_freeze_authorized",
    ):
        assert config[flag] is False
