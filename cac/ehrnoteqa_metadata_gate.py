"""Fail-closed EHRNoteQA metadata gate.

The gate counts schema fields and token lengths. It does not generate text,
build context packs, freeze budgets, or call a network service.
"""

from __future__ import annotations

import hashlib
import json
import statistics
from pathlib import Path
from typing import Any

from cac.template_fairness import canonical_message, render_native

REAL_FLAGS = (
    "authorized_credentialed_data_access",
    "ehrnoteqa_metadata_inspection",
    "mimic_iv_note_linkage_inspection",
    "local_only_processing",
)
BLOCKED_FLAGS = (
    "external_network_authorized",
    "cloud_inference_authorized",
    "model_inference_authorized",
    "context_pack_construction_authorized",
    "budget_freeze_authorized",
)
QUESTION_FIELDS = (
    "category",
    "num_notes",
    "patient_key",
    "question",
    "choice_A",
    "choice_B",
    "choice_C",
    "choice_D",
    "choice_E",
    "answer",
)
NOTE_FIELDS = ("note_id", "patient_key", "text")
CANDIDATE_LENGTHS = (1024, 2048, 4096, 8192, 16384)
FORBIDDEN_REPORT_KEYS = {
    "question",
    "text",
    "note",
    "choice_A",
    "choice_B",
    "choice_C",
    "choice_D",
    "choice_E",
    "patient_key",
    "patient_id",
    "subject_id",
    "note_id",
    "prompt",
    "document",
    "completion",
}


class AuthorizationError(RuntimeError):
    """Raised when a run is not explicitly allowed."""


class MetadataGateError(RuntimeError):
    """Raised when the synthetic or authorized files cannot be inspected."""


def load_config(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def real_access_enabled(config: dict) -> bool:
    return all(config.get(flag) is True for flag in REAL_FLAGS)


def assert_execution_allowed(config: dict, mode: str) -> None:
    blocked = [flag for flag in BLOCKED_FLAGS if config.get(flag) is True]
    if blocked:
        raise AuthorizationError("blocked capability is enabled")
    if mode == "synthetic":
        if config.get("synthetic_fixture_execution") is not True:
            raise AuthorizationError("synthetic fixture execution is not enabled")
        if real_access_enabled(config):
            raise AuthorizationError("synthetic mode cannot run while credentialed access is enabled")
        return
    if mode == "real":
        if not real_access_enabled(config):
            raise AuthorizationError("credentialed metadata inspection is not authorized")
        return
    raise AuthorizationError("unknown execution mode")


def assert_synthetic_path(path: Path, fixture_root: Path) -> Path:
    resolved = path.resolve()
    root = fixture_root.resolve()
    if root not in resolved.parents and resolved != root:
        raise AuthorizationError("synthetic mode refused a path outside the fixture directory")
    return resolved


def _read_jsonl(path: Path) -> list[dict]:
    if not path.is_file():
        raise MetadataGateError("expected input file is missing")
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        rows.append(json.loads(line))
    return rows


def _quartile_summary(values: list[int]) -> dict:
    if not values:
        return {"n": 0, "min": None, "q1": None, "median": None, "q3": None, "max": None}
    ordered = sorted(values)
    if len(ordered) == 1:
        only = ordered[0]
        return {"n": 1, "min": only, "q1": only, "median": only, "q3": only, "max": only}
    quarters = statistics.quantiles(ordered, n=4, method="inclusive")
    return {
        "n": len(ordered),
        "min": ordered[0],
        "q1": quarters[0],
        "median": statistics.median(ordered),
        "q3": quarters[2],
        "max": ordered[-1],
    }


def _threshold_shares(lengths: list[int]) -> dict[str, float]:
    count = len(lengths)
    return {
        str(threshold): round(sum(length >= threshold for length in lengths) / count, 4) if count else 0.0
        for threshold in CANDIDATE_LENGTHS
    }


def _question_issues(row: dict) -> list[str]:
    issues = []
    for field in QUESTION_FIELDS:
        if field not in row or row[field] in (None, ""):
            issues.append(f"missing_{field}")
    if "answer" in row and row["answer"] not in {"A", "B", "C", "D", "E"}:
        issues.append("answer_not_a_letter")
    if "num_notes" in row and not isinstance(row["num_notes"], int):
        issues.append("num_notes_not_integer")
    return issues


def _link_notes(questions: list[dict], notes: list[dict]) -> list[dict]:
    by_patient: dict[str, list[dict]] = {}
    for note in notes:
        if not all(note.get(field) not in (None, "") for field in NOTE_FIELDS):
            continue
        by_patient.setdefault(str(note["patient_key"]), []).append(note)
    linked = []
    for row in questions:
        patient = str(row.get("patient_key") or "")
        matches = sorted(by_patient.get(patient, []), key=lambda item: str(item["note_id"]))
        linked.append({"row": row, "notes": matches})
    return linked


def _pack(notes: list[dict]) -> str:
    return "\n".join(str(note["text"]) for note in notes)


def inspect_records(questions: list[dict], notes: list[dict]) -> dict:
    issues = []
    answer_counts = {letter: 0 for letter in "ABCDE"}
    level_counts = {"Level1": 0, "Level2": 0, "other": 0}
    question_hashes: dict[str, int] = {}
    patient_counts: dict[str, int] = {}
    split_counts: dict[str, int] = {}
    character_lengths = []
    resolved_note_counts = []
    declared_mismatches = 0
    unresolved = 0
    one_note = 0
    multi_note = 0
    evidence_span_present = 0
    malformed_notes = sum(1 for note in notes if any(note.get(field) in (None, "") for field in NOTE_FIELDS))
    for row in questions:
        issues.extend(_question_issues(row))
        answer = row.get("answer")
        if answer in answer_counts:
            answer_counts[answer] += 1
        category = row.get("category")
        if category in {"Level1", "Level2"}:
            level_counts[category] += 1
        else:
            level_counts["other"] += 1
        question = row.get("question") or ""
        digest = hashlib.sha256(question.encode("utf-8")).hexdigest()
        question_hashes[digest] = question_hashes.get(digest, 0) + 1
        patient = str(row.get("patient_key") or "")
        if patient:
            patient_counts[patient] = patient_counts.get(patient, 0) + 1
        if "split" in row and row["split"] not in (None, ""):
            split_counts[str(row["split"])] = split_counts.get(str(row["split"]), 0) + 1
        if row.get("evidence_span") not in (None, ""):
            evidence_span_present += 1
    linked = _link_notes(questions, notes)
    for item in linked:
        count = len(item["notes"])
        resolved_note_counts.append(count)
        if count == 0:
            unresolved += 1
        elif count == 1:
            one_note += 1
        else:
            multi_note += 1
        declared = item["row"].get("num_notes")
        if isinstance(declared, int) and declared != count:
            declared_mismatches += 1
        if count:
            character_lengths.append(len(_pack(item["notes"])))
    duplicate_questions = sum(count - 1 for count in question_hashes.values() if count > 1)
    patients_with_multiple_questions = sum(1 for count in patient_counts.values() if count > 1)
    return {
        "n_items": len(questions),
        "n_unique_patients": len(patient_counts),
        "questions_per_patient_max": max(patient_counts.values()) if patient_counts else 0,
        "patients_with_multiple_questions": patients_with_multiple_questions,
        "duplicate_question_hashes": duplicate_questions,
        "identifier_collisions": patients_with_multiple_questions,
        "missing_or_invalid_field_count": len(issues),
        "malformed_note_rows": malformed_notes,
        "answer_choice_counts": answer_counts,
        "level_counts": level_counts,
        "splits_present": bool(split_counts),
        "split_counts": split_counts,
        "evidence_span_field_present": evidence_span_present > 0,
        "unresolved_note_links": unresolved,
        "declared_note_count_mismatches": declared_mismatches,
        "one_note_items": one_note,
        "multi_note_items": multi_note,
        "linked_note_count_summary": _quartile_summary(resolved_note_counts),
        "character_length_summary": _quartile_summary(character_lengths),
        "budget_frozen": False,
        "candidate_lengths_are_descriptive_only": True,
    }


def _distribution(lengths: list[int]) -> dict:
    summary = _quartile_summary(lengths)
    summary["share_reaching_candidate_length"] = _threshold_shares(lengths)
    return summary


def tokenize_records(questions: list[dict], notes: list[dict], tokenizers: dict[str, Any], context_lengths: dict[str, int]) -> dict:
    linked = _link_notes(questions, notes)
    documents = [_pack(item["notes"]) for item in linked if item["notes"]]
    per_model = {}
    id_rows = []
    span_ok = {}
    string_ok = {}
    for name, tokenizer in tokenizers.items():
        document_lengths = []
        overheads = []
        totals = []
        available = []
        encoded = []
        spans = 0
        strings = 0
        for item in linked:
            if not item["notes"]:
                continue
            document = _pack(item["notes"])
            row = item["row"]
            choices = {letter: str(row.get(f"choice_{letter}") or "") for letter in "ABCDE"}
            message = canonical_message(document=document, question=str(row.get("question") or ""), choices=choices)
            prompt = render_native(tokenizer, message)
            document_ids = tokenizer.encode(document, add_special_tokens=False)
            prompt_ids = tokenizer.encode(prompt, add_special_tokens=False)
            width = len(document_ids)
            present = bool(width) and any(
                prompt_ids[index : index + width] == document_ids for index in range(0, len(prompt_ids) - width + 1)
            )
            spans += int(present)
            strings += int(prompt.count(document) == 1)
            document_lengths.append(width)
            overheads.append(len(prompt_ids) - width)
            totals.append(len(prompt_ids))
            limit = context_lengths.get(name)
            available.append(None if limit is None else limit - len(prompt_ids))
            encoded.append(document_ids)
        id_rows.append(encoded)
        span_ok[name] = spans == len(documents) and len(documents) > 0
        string_ok[name] = strings == len(documents) and len(documents) > 0
        per_model[name] = {
            "document_tokens": _distribution(document_lengths),
            "template_overhead_tokens": _quartile_summary(overheads),
            "total_prompt_tokens": _quartile_summary(totals),
            "effective_available_context_tokens": _quartile_summary([value for value in available if value is not None]),
            "document_string_present_once": string_ok[name],
            "isolated_document_token_span_unchanged": span_ok[name],
            "context_length": context_lengths.get(name),
        }
    compatible = bool(id_rows) and all(row == id_rows[0] for row in id_rows[1:])
    return {
        "document_token_ids_equal_across_models": compatible,
        "equivalent_document_content": all(string_ok.values()) and compatible,
        "isolated_document_token_span_unchanged": all(span_ok.values()) and bool(span_ok),
        "native_templates_may_differ": True,
        "models": per_model,
    }


def assert_public(report: dict) -> None:
    def walk(value: Any, key: str | None = None) -> None:
        if key in FORBIDDEN_REPORT_KEYS:
            raise MetadataGateError("public report contains a protected field")
        if isinstance(value, dict):
            for child_key, child in value.items():
                walk(child, child_key)
        elif isinstance(value, list):
            for child in value:
                walk(child)
        elif isinstance(value, str) and len(value) > 128 and key not in {"file_sha256", "tokenizer_sha256", "identity_sha256"}:
            raise MetadataGateError("public report contains a long string")

    walk(report)


def build_report(
    *,
    questions_path: Path,
    notes_path: Path,
    config: dict,
    mode: str,
    tokenizers: dict[str, Any] | None = None,
    tokenizer_fingerprints: dict[str, str] | None = None,
    context_lengths: dict[str, int] | None = None,
    software: dict | None = None,
) -> dict:
    assert_execution_allowed(config, mode)
    questions = _read_jsonl(questions_path)
    notes = _read_jsonl(notes_path)
    report = {
        "mode": mode,
        "budget_frozen": False,
        "inference_performed": False,
        "weights_loaded": False,
        "network_calls": 0,
        "questions_sha256": hashlib.sha256(questions_path.read_bytes()).hexdigest(),
        "notes_sha256": hashlib.sha256(notes_path.read_bytes()).hexdigest(),
        "records": inspect_records(questions, notes),
        "software": software or {},
        "tokenizer_sha256": tokenizer_fingerprints or {},
    }
    if tokenizers:
        report["tokenization"] = tokenize_records(questions, notes, tokenizers, context_lengths or {})
    assert_public(report)
    return report
