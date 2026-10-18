"""Real EHRNoteQA metadata inspection.

This module counts schema fields, discharge-note links, and token lengths.
It does not load model weights, generate answers, build experimental context
packs, or freeze a budget.
"""

from __future__ import annotations

import csv
import gzip
import hashlib
import math
import re
import statistics
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from cac.ehrnoteqa_metadata_gate import (
    AuthorizationError,
    MetadataGateError,
    assert_execution_allowed,
    assert_public,
    inspect_records,
)
from cac.prompts import DOC_SEPARATOR
from cac.template_fairness import canonical_message, render_native

QUESTION_FILENAME = "EHRNoteQA.jsonl"
DISCHARGE_FILENAME = "discharge.csv.gz"
THRESHOLDS = (512, 1024, 2048, 4096, 8192, 16384)
LEVEL_ALIASES = {
    "level1": "Level1",
    "level 1": "Level1",
    "level_1": "Level1",
    "level2": "Level2",
    "level 2": "Level2",
    "level_2": "Level2",
}
SAFE_LABEL = re.compile(r"^[A-Za-z][A-Za-z0-9 ._-]{0,48}$")
REQUIRED_QUESTION_FIELDS = (
    "category",
    "num_notes",
    "patient_id",
    "question",
    "choice_A",
    "choice_B",
    "choice_C",
    "choice_D",
    "choice_E",
    "answer",
)
DISCHARGE_COLUMNS = (
    "note_id",
    "subject_id",
    "hadm_id",
    "note_type",
    "note_seq",
    "charttime",
    "storetime",
    "text",
)


def full_length_distribution(values: list[int]) -> dict:
    if not values:
        empty = {
            "n": 0,
            "minimum": None,
            "maximum": None,
            "mean": None,
            "median": None,
            "population_standard_deviation": None,
            "p10": None,
            "p25": None,
            "p75": None,
            "p90": None,
            "p95": None,
            "p99": None,
        }
        empty["share_reaching_at_least"] = {str(threshold): 0.0 for threshold in THRESHOLDS}
        return empty
    ordered = sorted(values)
    count = len(ordered)
    return {
        "n": count,
        "minimum": ordered[0],
        "maximum": ordered[-1],
        "mean": round(statistics.fmean(ordered), 2),
        "median": statistics.median(ordered),
        "population_standard_deviation": round(statistics.pstdev(ordered), 2) if count else None,
        "p10": _percentile(ordered, 10),
        "p25": _percentile(ordered, 25),
        "p75": _percentile(ordered, 75),
        "p90": _percentile(ordered, 90),
        "p95": _percentile(ordered, 95),
        "p99": _percentile(ordered, 99),
        "percentile_method": "hyndman_fan_type_7",
        "share_reaching_at_least": {
            str(threshold): round(sum(value >= threshold for value in ordered) / count, 4) for threshold in THRESHOLDS
        },
    }


def _percentile(ordered: list[int], pct: float) -> float:
    if len(ordered) == 1:
        return float(ordered[0])
    rank = (pct / 100) * (len(ordered) - 1)
    low = math.floor(rank)
    high = math.ceil(rank)
    if low == high:
        return float(ordered[low])
    weight = rank - low
    return round(ordered[low] * (1 - weight) + ordered[high] * weight, 2)


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _locate(directory: Path, filename: str) -> Path:
    if filename.lower().startswith("radiology"):
        raise AuthorizationError("radiology tables are outside this metadata gate")
    matches = [path for path in directory.rglob(filename) if path.is_file() and "radiology" not in path.parts]
    if len(matches) != 1:
        raise MetadataGateError("expected local file was not found exactly once")
    return matches[0]


def _read_manifest(directory: Path) -> dict[str, str]:
    manifests = list(directory.rglob("SHA256SUMS.txt"))
    if len(manifests) != 1:
        raise MetadataGateError("expected checksum manifest was not found exactly once")
    found = {}
    for line in manifests[0].read_text(encoding="utf-8").splitlines():
        parts = line.split()
        if len(parts) >= 2 and len(parts[0]) == 64:
            found[Path(parts[-1]).name] = parts[0]
    return found


def _inventory(path: Path, role: str) -> dict:
    return {
        "filename": path.name,
        "role": role,
        "bytes": path.stat().st_size,
        "sha256": _sha256(path),
    }


def _safe_label_counts(values: list[str]) -> dict:
    counts = Counter(values)
    if not counts or len(counts) > 20 or any(not SAFE_LABEL.fullmatch(label) for label in counts):
        return {"released": False, "distinct_labels": len(counts)}
    levels = {LEVEL_ALIASES.get(label.strip().lower()) for label in counts}
    return {
        "released": True,
        "distinct_labels": len(counts),
        "counts": dict(sorted(counts.items())),
        "maps_to_official_levels": levels <= {"Level1", "Level2"} and None not in levels and bool(levels),
    }


def load_questions(path: Path) -> tuple[list[dict], dict]:
    import json

    rows = []
    keys = None
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        if keys is None:
            keys = list(row.keys())
        elif list(row.keys()) != keys:
            raise MetadataGateError("question schema is not stable across rows")
        rows.append(row)
    if not rows or keys is None:
        raise MetadataGateError("question file has no rows")
    missing_columns = [name for name in REQUIRED_QUESTION_FIELDS if name not in keys]
    return rows, {"columns": keys, "missing_required_columns": missing_columns, "n_rows": len(rows)}


def link_discharge_notes(questions: list[dict], discharge_path: Path) -> dict:
    if discharge_path.name != DISCHARGE_FILENAME or "radiology" in discharge_path.parts:
        raise AuthorizationError("only the discharge-note table may be linked")
    wanted = {str(row.get("patient_id")) for row in questions if row.get("patient_id") not in (None, "")}
    grouped: dict[str, list[dict]] = defaultdict(list)
    scanned = 0
    non_discharge = 0
    duplicate_rows = 0
    seen_ids: set[str] = set()
    with gzip.open(discharge_path, "rt", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        if tuple(reader.fieldnames or ()) != DISCHARGE_COLUMNS:
            raise MetadataGateError("discharge table schema is not the expected note table")
        for row in reader:
            scanned += 1
            if scanned % 50000 == 0:
                print(f"DISCHARGE_SCAN rows={scanned}", flush=True)
            subject = str(row.get("subject_id") or "")
            if subject not in wanted:
                continue
            if row.get("note_type") != "DS":
                non_discharge += 1
                continue
            note_key = str(row.get("note_id") or "")
            if note_key in seen_ids:
                duplicate_rows += 1
            seen_ids.add(note_key)
            grouped[subject].append(
                {
                    "note_key": note_key,
                    "subject_key": subject,
                    "admission_key": str(row.get("hadm_id") or ""),
                    "sequence": str(row.get("note_seq") or ""),
                    "chart_time": str(row.get("charttime") or ""),
                    "text": str(row.get("text") or ""),
                }
            )
    resolved = []
    unresolved = 0
    ambiguous = 0
    empty_text = 0
    patient_mismatches = 0
    admission_missing = 0
    multi_admission = 0
    request_counts = Counter()
    for row in questions:
        declared = row.get("num_notes")
        request_counts[declared if isinstance(declared, int) else "other"] += 1
        patient = str(row.get("patient_id") or "")
        notes = list(grouped.get(patient, []))
        for note in notes:
            if note["subject_key"] != patient:
                patient_mismatches += 1
        if not isinstance(declared, int) or len(notes) != declared or declared < 1:
            if isinstance(declared, int) and len(notes) > declared:
                ambiguous += 1
            else:
                unresolved += 1
            resolved.append({"row": row, "notes": [], "status": "unresolved" if not (isinstance(declared, int) and len(notes) > declared) else "ambiguous"})
            continue
        if any(not note["text"].strip() for note in notes):
            empty_text += 1
            unresolved += 1
            resolved.append({"row": row, "notes": [], "status": "unresolved"})
            continue
        ordered = sorted(notes, key=lambda note: (note["chart_time"], note["sequence"], note["note_key"]))
        admissions = {note["admission_key"] for note in ordered}
        if "" in admissions:
            admission_missing += sum(1 for note in ordered if not note["admission_key"])
        if len(admissions - {""}) > 1:
            multi_admission += 1
        resolved.append({"row": row, "notes": ordered, "status": "resolved"})
    requested = sum(count * notes_n for notes_n, count in request_counts.items() if isinstance(notes_n, int))
    resolved_items = sum(1 for item in resolved if item["status"] == "resolved")
    resolved_refs = sum(len(item["notes"]) for item in resolved)
    unique_notes = {note["note_key"] for item in resolved for note in item["notes"]}
    unique_patients = {str(item["row"].get("patient_id")) for item in resolved if item["status"] == "resolved"}
    return {
        "scanned_discharge_rows": scanned,
        "non_discharge_rows_in_requested_patients": non_discharge,
        "duplicate_discharge_rows": duplicate_rows,
        "items": resolved,
        "request_counts": {str(key): value for key, value in sorted(request_counts.items(), key=lambda item: str(item[0]))},
        "resolved_items": resolved_items,
        "unresolved_items": unresolved,
        "ambiguous_items": ambiguous,
        "empty_text_items": empty_text,
        "requested_references": requested,
        "resolved_references": resolved_refs,
        "resolved_reference_percent": round(100 * resolved_refs / requested, 2) if requested else 0.0,
        "unique_linked_notes": len(unique_notes),
        "unique_linked_patients": len(unique_patients),
        "patient_mismatches": patient_mismatches,
        "admission_identifier_missing": admission_missing,
        "items_spanning_multiple_admissions": multi_admission,
        "radiology_opened": False,
        "discharge_detail_opened": False,
        "unrelated_discharge_text_retained": False,
    }


def _pack(notes: list[dict]) -> str:
    return DOC_SEPARATOR.join(note["text"] for note in notes)


def _adapted_questions(questions: list[dict]) -> list[dict]:
    adapted = []
    for row in questions:
        adapted.append(
            {
                "category": row.get("category") if str(row.get("category") or "").strip().lower() in LEVEL_ALIASES else "other",
                "num_notes": row.get("num_notes"),
                "patient_key": str(row.get("patient_id") or ""),
                "question": row.get("question"),
                "choice_A": row.get("choice_A"),
                "choice_B": row.get("choice_B"),
                "choice_C": row.get("choice_C"),
                "choice_D": row.get("choice_D"),
                "choice_E": row.get("choice_E"),
                "answer": row.get("answer"),
            }
        )
    return adapted


def summarize_population(questions: list[dict], linked: dict) -> dict:
    field_missing = Counter()
    answers = Counter()
    invalid_answers = 0
    patients = []
    question_hashes = Counter()
    context_hashes = Counter()
    clinicians_missing = 0
    categories = []
    for item in linked["items"]:
        row = item["row"]
        for field in REQUIRED_QUESTION_FIELDS:
            if row.get(field) in (None, ""):
                field_missing[f"missing_{field}"] += 1
        if row.get("clinician") in (None, ""):
            clinicians_missing += 1
        answer = row.get("answer")
        if answer in set("ABCDE"):
            answers[answer] += 1
        else:
            invalid_answers += 1
        patient = str(row.get("patient_id") or "")
        if patient:
            patients.append(patient)
        question = str(row.get("question") or "")
        question_hashes[hashlib.sha256(question.encode("utf-8")).hexdigest()] += 1
        if item["status"] == "resolved":
            context_hashes[hashlib.sha256((question + "\n" + _pack(item["notes"])).encode("utf-8")).hexdigest()] += 1
        if isinstance(row.get("category"), str):
            categories.append(row["category"])
    patient_counts = Counter(patients)
    label_info = _safe_label_counts(categories)
    level_counts = {"Level1": 0, "Level2": 0, "other": 0}
    if label_info.get("maps_to_official_levels"):
        for label, count in label_info["counts"].items():
            level_counts[LEVEL_ALIASES[label.strip().lower()]] += count
    else:
        level_counts["other"] = len(categories)
    one_note = sum(1 for item in linked["items"] if item["status"] == "resolved" and len(item["notes"]) == 1)
    multi_note = sum(1 for item in linked["items"] if item["status"] == "resolved" and len(item["notes"]) > 1)
    declared_one = sum(1 for row in questions if row.get("num_notes") == 1)
    declared_multi = sum(1 for row in questions if isinstance(row.get("num_notes"), int) and row["num_notes"] > 1)
    base = inspect_records(_adapted_questions(questions), [])
    return {
        "n_items": len(questions),
        "n_unique_patients": len(patient_counts),
        "questions_per_patient_max": max(patient_counts.values()) if patient_counts else 0,
        "patients_with_multiple_questions": sum(1 for count in patient_counts.values() if count > 1),
        "duplicate_item_identifiers": sum(count - 1 for count in patient_counts.values() if count > 1),
        "duplicate_question_hashes": sum(count - 1 for count in question_hashes.values() if count > 1),
        "duplicate_question_and_context_hashes": sum(count - 1 for count in context_hashes.values() if count > 1),
        "missing_field_counts": dict(sorted(field_missing.items())),
        "missing_reviewer_field": clinicians_missing,
        "invalid_answer_letters": invalid_answers,
        "answer_letter_counts": {letter: answers.get(letter, 0) for letter in "ABCDE"},
        "category_labels": {key: value for key, value in label_info.items() if key != "counts" or label_info.get("released")},
        "official_level_field_present": bool(label_info.get("maps_to_official_levels")),
        "level_counts": level_counts,
        "declared_one_note_items": declared_one,
        "declared_multi_note_items": declared_multi,
        "resolved_one_note_items": one_note,
        "resolved_multi_note_items": multi_note,
        "official_split_present": "split" in (questions[0].keys() if questions else []),
        "split_fields_found": [],
        "development_confirmation_overlap_items": None,
        "development_confirmation_overlap_reason": "no split field is present, so no development or confirmation population is defined",
        "evidence_span_field_present": any(
            key.lower() in {"evidence_span", "supporting_sentence", "evidence"} for key in (questions[0].keys() if questions else [])
        ),
        "contradiction_or_staleness_labels_present": False,
        "synthetic_gate_missing_or_invalid_field_count": base["missing_or_invalid_field_count"],
        "budget_frozen": False,
    }


def _subgroup_documents(linked: dict) -> dict[str, list[dict]]:
    groups = {
        "resolved_packs": [],
        "individual_notes": [],
        "level1_packs": [],
        "level2_packs": [],
        "one_note_packs": [],
        "multi_note_packs": [],
    }
    for item in linked["items"]:
        if item["status"] != "resolved":
            continue
        row = item["row"]
        choices = {letter: str(row.get(f"choice_{letter}") or "") for letter in "ABCDE"}
        pack = {
            "document": _pack(item["notes"]),
            "question": str(row.get("question") or ""),
            "choices": choices,
        }
        groups["resolved_packs"].append(pack)
        level = LEVEL_ALIASES.get(str(row.get("category") or "").strip().lower())
        if level == "Level1":
            groups["level1_packs"].append(pack)
        elif level == "Level2":
            groups["level2_packs"].append(pack)
        if len(item["notes"]) == 1:
            groups["one_note_packs"].append(pack)
        else:
            groups["multi_note_packs"].append(pack)
        for note in item["notes"]:
            groups["individual_notes"].append({"document": note["text"], "question": pack["question"], "choices": choices})
    return groups


def tokenize_groups(groups: dict[str, list[dict]], tokenizers: dict[str, Any], context_lengths: dict[str, int]) -> dict:
    per_model = {}
    pack_ids = []
    print(f"TOKENIZE models={len(tokenizers)} packs={len(groups['resolved_packs'])}", flush=True)
    for name, tokenizer in tokenizers.items():
        model_groups = {}
        encoded_packs = []
        span_ok = True
        string_ok = True
        for group_name, rows in groups.items():
            document_lengths = []
            overheads = []
            totals = []
            available = []
            for row in rows:
                document = row["document"]
                message = canonical_message(document=document, question=row["question"], choices=row["choices"])
                prompt = render_native(tokenizer, message)
                document_ids = tokenizer.encode(document, add_special_tokens=False)
                prompt_ids = tokenizer.encode(prompt, add_special_tokens=False)
                width = len(document_ids)
                present = bool(width) and any(
                    prompt_ids[index : index + width] == document_ids for index in range(0, len(prompt_ids) - width + 1)
                )
                span_ok = span_ok and present
                string_ok = string_ok and prompt.count(document) == 1
                document_lengths.append(width)
                overheads.append(len(prompt_ids) - width)
                totals.append(len(prompt_ids))
                limit = context_lengths.get(name)
                available.append(None if limit is None else limit - len(prompt_ids))
                if group_name == "resolved_packs":
                    encoded_packs.append(document_ids)
            model_groups[group_name] = {
                "document_tokens": full_length_distribution(document_lengths),
                "prompt_overhead_tokens": full_length_distribution(overheads),
                "total_prompt_tokens": full_length_distribution(totals),
                "remaining_context_tokens": full_length_distribution([value for value in available if value is not None]),
            }
        pack_ids.append(encoded_packs)
        per_model[name] = {
            "context_length": context_lengths.get(name),
            "groups": model_groups,
            "document_string_present_once": string_ok and bool(groups["resolved_packs"]),
            "isolated_document_token_span_unchanged": span_ok and bool(groups["resolved_packs"]),
            "weights_loaded": False,
        }
    names = list(tokenizers)
    pairwise = {}
    for left in range(len(pack_ids)):
        for right in range(left + 1, len(pack_ids)):
            same = pack_ids[left] == pack_ids[right]
            length_deltas = [abs(len(a) - len(b)) for a, b in zip(pack_ids[left], pack_ids[right])]
            pairwise[f"{names[left]}__{names[right]}"] = {
                "document_token_ids_equal": same,
                "packs_with_different_lengths": sum(delta > 0 for delta in length_deltas),
                "maximum_absolute_length_difference": max(length_deltas) if length_deltas else 0,
            }
    return {
        "document_token_ids_equal_across_models": bool(pack_ids) and all(row == pack_ids[0] for row in pack_ids[1:]),
        "pairwise": pairwise,
        "document_field_includes_in_note_dates_labels_and_separators": True,
        "extra_provenance_headers_added": False,
        "pack_separator": "established_new_document_separator",
        "models": per_model,
    }


def recommend_budget_grid(reference: dict) -> dict:
    document = reference.get("document_tokens") or {}
    p10 = document.get("p10")
    p25 = document.get("p25")
    p75 = document.get("p75")
    p90 = document.get("p90")
    p95 = document.get("p95")
    spread = None if p10 is None or p90 is None else p90 - p10
    return {
        "frozen": False,
        "label": "recommendation_for_the_next_protocol_not_a_frozen_decision",
        "fill_share_was_prespecified_before_measurement": False,
        "reason": (
            "The opening authorization did not set a minimum pack-fill share, "
            "so these lengths stay descriptive."
        ),
        "reference_quantile_candidates_tokens": {"p25": p25, "p50": document.get("median"), "p75": p75},
        "measured_threshold_coverage": document.get("share_reaching_at_least"),
        "natural_contrast_supported": bool(spread is not None and spread >= 512),
        "p90_minus_p10_tokens": None if spread is None else round(spread, 2),
        "packs_reach_4096": bool(p95 is not None and p95 >= 4096),
        "packs_reach_8192": bool((document.get("maximum") or 0) >= 8192),
    }


def gate_decision(population: dict, linkage: dict, grid: dict) -> dict:
    required_missing = sum(population["missing_field_counts"].values()) + population["invalid_answer_letters"]
    resolved_fraction = linkage["resolved_items"] / population["n_items"] if population["n_items"] else 0
    if population["n_items"] == 0 or required_missing:
        decision = "FAIL"
        reason = "required fields are incomplete"
    elif resolved_fraction < 0.8:
        decision = "FAIL"
        reason = "too many question rows lack an unambiguous discharge-note link"
    elif grid.get("p90_minus_p10_tokens") is not None and grid["p90_minus_p10_tokens"] < 256 and not grid["packs_reach_4096"]:
        decision = "FAIL"
        reason = "linked packs do not vary enough to support a context-amount study"
    else:
        narrower = []
        if linkage["ambiguous_items"] or linkage["unresolved_items"] or linkage["non_discharge_rows_in_requested_patients"]:
            narrower.append("some rows do not have an unambiguous discharge-note link")
        if not population["official_level_field_present"]:
            narrower.append("the file has no official Level 1 or Level 2 field")
        if not grid.get("packs_reach_4096"):
            narrower.append("measured packs do not support treating 4K or 8K labels as actual lengths")
        if not grid.get("natural_contrast_supported"):
            narrower.append("pack lengths are too similar for a strong natural length contrast")
        decision = "CONDITIONAL PASS" if narrower else "PASS"
        reason = "required fields and discharge links can support a protocol" if decision == "PASS" else "usable with a narrower protocol"
    return {
        "decision": decision,
        "reason": reason,
        "based_on_model_outcomes": False,
        "budget_frozen": False,
    }


def support_matrix(population: dict, linkage: dict, grid: dict, tokenization: dict) -> dict:
    resolved_fraction = linkage["resolved_items"] / population["n_items"] if population["n_items"] else 0
    one = population["declared_one_note_items"]
    multi = population["declared_multi_note_items"]
    return {
        "natural_context_amount_comparison": bool(grid.get("natural_contrast_supported") and resolved_fraction >= 0.8),
        "level_1_versus_level_2": bool(population["official_level_field_present"] and min(population["level_counts"]["Level1"], population["level_counts"]["Level2"]) > 0),
        "one_note_versus_multi_note": bool(one > 0 and multi > 0 and resolved_fraction >= 0.8),
        "three_model_comparison": bool(len(tokenization.get("models") or {}) == 3 and resolved_fraction >= 0.8),
        "independent_patient_confirmation": bool(
            population["questions_per_patient_max"] == 1 and population["n_unique_patients"] == population["n_items"] and not population["official_split_present"]
        ),
        "independent_patient_confirmation_note": "One item per patient allows a future holdout. No split is in the file.",
        "contradiction_or_staleness_without_fabricated_evidence": False,
        "cross_model_and_cross_dataset_generalization": False,
        "cross_dataset_note": "One clinical dataset only. A second long-context dataset is not in this file.",
    }


def build_real_report(
    *,
    questions_path: Path,
    discharge_path: Path,
    questions_dir: Path,
    discharge_dir: Path,
    config: dict,
    tokenizers: dict[str, Any] | None = None,
    tokenizer_fingerprints: dict[str, str] | None = None,
    context_lengths: dict[str, int] | None = None,
    software: dict | None = None,
) -> dict:
    assert_execution_allowed(config, "real")
    if config.get("authorized_by") != "Nirman Khadka":
        raise AuthorizationError("real metadata inspection must name Nirman Khadka")
    questions, question_schema = load_questions(questions_path)
    if question_schema["missing_required_columns"]:
        raise MetadataGateError("question schema is missing required columns")
    question_manifest = _read_manifest(questions_dir)
    discharge_manifest = _read_manifest(discharge_dir)
    question_file = _inventory(questions_path, "ehrnoteqa_questions")
    discharge_file = _inventory(discharge_path, "mimic_iv_note_discharge")
    linked = link_discharge_notes(questions, discharge_path)
    population = summarize_population(questions, linked)
    linkage_public = {key: value for key, value in linked.items() if key != "items"}
    tokenization = None
    grid = {"frozen": False}
    if tokenizers:
        groups = _subgroup_documents(linked)
        tokenization = tokenize_groups(groups, tokenizers, context_lengths or {})
        reference_name = next(iter(tokenizers))
        grid = recommend_budget_grid(tokenization["models"][reference_name]["groups"]["resolved_packs"])
        grid["reference_tokenizer"] = reference_name
    if tokenization is None:
        decision = {
            "decision": "FAIL",
            "reason": "token lengths were not measured",
            "based_on_model_outcomes": False,
            "budget_frozen": False,
        }
    else:
        decision = gate_decision(population, linkage_public, grid)
    report = {
        "mode": "real",
        "dataset_identity": {
            "ehrnoteqa_version": "1.0.1",
            "mimic_iv_note_version": "2.2",
            "question_columns": question_schema["columns"],
            "discharge_columns": list(DISCHARGE_COLUMNS),
            "files": [question_file, discharge_file],
            "question_manifest_matches": question_manifest.get(questions_path.name) == question_file["sha256"],
            "discharge_manifest_matches": discharge_manifest.get(discharge_path.name) == discharge_file["sha256"],
            "radiology_used_for_linkage": False,
            "discharge_detail_used_for_linkage": False,
        },
        "population": population,
        "linkage": linkage_public,
        "tokenization": tokenization,
        "candidate_budget_grid": grid,
        "decision": decision,
        "support": support_matrix(population, linkage_public, grid, tokenization or {}),
        "budget_frozen": False,
        "inference_performed": False,
        "weights_loaded": False,
        "network_calls": 0,
        "software": software or {},
        "tokenizer_sha256": tokenizer_fingerprints or {},
        "authorized_by": "Nirman Khadka",
    }
    assert_public(report)
    return report
