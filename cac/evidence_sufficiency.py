"""Candidate-evidence sufficiency packet. No inference and no outcome sampling."""

from __future__ import annotations

import csv
import hashlib
import json
import os
import random
from collections import defaultdict
from pathlib import Path
from statistics import quantiles

SEED = 20260928
PACKET_SIZE = 50
MIN_PER_PATIENT = 2
QUESTION_NOS = tuple(range(20))
MAX_SENTENCE_PAD = 400
OUTCOME_KEYS = {
    "correct",
    "accuracy",
    "prediction",
    "parsed_letter",
    "flip",
    "retrieval_score",
    "model_output",
    "is_correct",
}

PUBLIC_FORBIDDEN_KEYS = {
    "question",
    "answer_a",
    "answer_b",
    "answer_c",
    "answer_d",
    "answer_e",
    "correct",
    "patient_id",
    "question_no",
    "evidence_text",
    "document_text",
    "mapping",
}


def atomic_write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    with temporary.open("w", encoding="utf-8") as handle:
        handle.write(text)
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(temporary, path)


def atomic_json(path: Path, payload: dict | list) -> None:
    atomic_write(path, json.dumps(payload, indent=2, sort_keys=True) + "\n")


def assert_no_outcome_fields(rows: list[dict]) -> None:
    for row in rows:
        found = OUTCOME_KEYS.intersection(row)
        if found:
            raise ValueError(f"sampling row contains an outcome field: {sorted(found)[0]}")


def _tertile_cuts(values: list[float]) -> tuple[float, float]:
    if len(values) < 3:
        value = values[0] if values else 0.0
        return value, value
    cuts = quantiles(values, n=3, method="inclusive")
    return float(cuts[0]), float(cuts[1])


def _tertile(value: float, cuts: tuple[float, float]) -> str:
    if value <= cuts[0]:
        return "low"
    if value <= cuts[1]:
        return "middle"
    return "high"


def assign_strata(rows: list[dict]) -> list[dict]:
    assert_no_outcome_fields(rows)
    record_cuts = _tertile_cuts([float(row["record_length_chars"]) for row in rows])
    mass_cuts = _tertile_cuts([float(row["evidence_mass_chars"]) for row in rows])
    positions = [float(row["relative_evidence_position"]) for row in rows if row["relative_evidence_position"] is not None]
    position_cuts = _tertile_cuts(positions) if positions else (0.0, 0.0)
    labeled = []
    for row in rows:
        support = int(row["n_supporting_documents"])
        support_bin = "none" if support <= 0 else "one" if support == 1 else "several"
        if row["relative_evidence_position"] is None:
            position_bin = "unknown"
        else:
            position_bin = _tertile(float(row["relative_evidence_position"]), position_cuts)
        stratum = "|".join(
            (
                _tertile(float(row["record_length_chars"]), record_cuts),
                support_bin,
                position_bin,
                _tertile(float(row["evidence_mass_chars"]), mass_cuts),
            )
        )
        labeled.append({**row, "stratum": stratum, "support_bin": support_bin, "position_bin": position_bin})
    return labeled


def select_review_items(rows: list[dict], *, seed: int = SEED, n: int = PACKET_SIZE, per_patient: int = MIN_PER_PATIENT) -> dict:
    """Two items per patient, then extra items that cover the rarest remaining stratum."""
    labeled = assign_strata(rows)
    by_patient: dict[str, list[dict]] = defaultdict(list)
    for row in labeled:
        by_patient[row["patient_id"]].append(row)
    patients = sorted(by_patient)
    if n < len(patients) * per_patient:
        raise ValueError("packet size is smaller than the per-patient minimum")
    rng = random.Random(seed)
    selected: list[dict] = []
    chosen: set[tuple[str, int]] = set()

    def take(item: dict) -> None:
        selected.append(item)
        chosen.add((item["patient_id"], int(item["question_no"])))

    for patient in patients:
        pool = sorted(by_patient[patient], key=lambda row: int(row["question_no"]))
        rng.shuffle(pool)
        covered: set[str] = set()
        for _ in range(per_patient):
            remaining = [item for item in pool if (item["patient_id"], int(item["question_no"])) not in chosen]
            if not remaining:
                raise ValueError(f"{patient} does not have enough questions")
            remaining.sort(key=lambda item: (0 if item["stratum"] not in covered else 1, int(item["question_no"])))
            pick = remaining[0]
            covered.add(pick["stratum"])
            take(pick)
    patient_order = patients[:]
    rng.shuffle(patient_order)
    guard = 0
    while len(selected) < n:
        guard += 1
        if guard > n * len(patients) + 5:
            raise ValueError("could not fill the packet")
        progressed = False
        for patient in patient_order:
            if len(selected) >= n:
                break
            remaining = [item for item in by_patient[patient] if (item["patient_id"], int(item["question_no"])) not in chosen]
            if not remaining:
                continue
            counts = defaultdict(int)
            for item in selected:
                counts[item["stratum"]] += 1
            remaining.sort(key=lambda item: (counts[item["stratum"]], int(item["question_no"])))
            take(remaining[0])
            progressed = True
        if not progressed:
            raise ValueError("could not fill the packet without repeating an item")
    order = selected[:]
    rng.shuffle(order)
    cards = []
    for index, item in enumerate(order, start=1):
        cards.append({"card_id": f"C{index:02d}", "patient_id": item["patient_id"], "question_no": int(item["question_no"]), "stratum": item["stratum"]})
    return {"selected": selected, "cards": cards, "seed": seed}


def selection_hashes(result: dict) -> dict:
    identity = sorted((item["patient_id"], int(item["question_no"])) for item in result["selected"])
    order = [(card["card_id"], card["patient_id"], card["question_no"]) for card in result["cards"]]
    return {
        "selection_sha256": hashlib.sha256(json.dumps(identity, separators=(",", ":")).encode()).hexdigest(),
        "order_sha256": hashlib.sha256(json.dumps(order, separators=(",", ":")).encode()).hexdigest(),
    }


def coverage_counts(result: dict) -> dict:
    counts: dict[str, int] = defaultdict(int)
    for item in result["selected"]:
        counts[item["stratum"]] += 1
    patients = {item["patient_id"] for item in result["selected"]}
    per_patient = defaultdict(int)
    for item in result["selected"]:
        per_patient[item["patient_id"]] += 1
    return {
        "n_items": len(result["selected"]),
        "n_patients": len(patients),
        "min_items_per_patient": min(per_patient.values()) if per_patient else 0,
        "n_strata_used": len(counts),
    }


def expand_to_sentence(text: str, start: int, end: int, *, limit: int = MAX_SENTENCE_PAD) -> dict:
    """Grow a span to the nearest sentence boundary within a fixed character limit."""
    start = max(0, min(start, len(text)))
    end = max(start, min(end, len(text)))
    left = start
    floor = max(0, start - limit)
    cursor = start - 1
    while cursor >= floor:
        if text[cursor] in ".!?\n":
            left = cursor + 1
            while left < start and text[left].isspace():
                left += 1
            break
        cursor -= 1
    right = end
    ceiling = min(len(text), end + limit)
    cursor = end
    while cursor < ceiling:
        if text[cursor] in ".!?\n":
            right = cursor + 1 if text[cursor] != "\n" else cursor
            break
        cursor += 1
    return {
        "prefix": text[left:start],
        "exact": text[start:end],
        "suffix": text[end:right],
        "added_characters": (start - left) + (right - end),
    }


def validate_span(start: int, end: int, doc_len: int) -> list[str]:
    issues = []
    if start < 0 or end < 0:
        issues.append("negative_offset")
    if start > doc_len or end > doc_len:
        issues.append("offset_out_of_bounds")
    if end < start:
        issues.append("reversed_offsets")
    if end == start:
        issues.append("empty_span")
    return issues


def assert_public_safe(payload: dict) -> None:
    def walk(obj: object) -> None:
        if isinstance(obj, dict):
            found = PUBLIC_FORBIDDEN_KEYS.intersection(obj)
            if found:
                raise ValueError(f"public record contains protected field: {sorted(found)[0]}")
            for value in obj.values():
                walk(value)
        elif isinstance(obj, list):
            for value in obj:
                walk(value)

    walk(payload)


def loopback_only(host: str) -> None:
    if host != "127.0.0.1":
        raise ValueError("the review server binds only to 127.0.0.1")


def empty_annotation(card_id: str) -> dict:
    return {
        "card_id": card_id,
        "candidate_evidence_sufficient": None,
        "gold_answer_supported": None,
        "evidence_complete": None,
        "requires_outside_clinical_knowledge": None,
        "requires_temporal_ordering": None,
        "contains_competing_or_conflicting_information": None,
        "span_boundary_quality": None,
        "supporting_evidence_concentrated_or_distributed": None,
        "review_confidence": None,
        "reviewer_note": "",
    }


AI_LABELS = {
    "candidate_evidence_sufficient": {"yes", "no", "uncertain"},
    "gold_answer_supported": {"yes", "no", "uncertain"},
    "evidence_complete": {"complete", "partially_complete", "incomplete", "uncertain"},
    "requires_outside_clinical_knowledge": {"yes", "no", "uncertain"},
    "requires_temporal_ordering": {"yes", "no", "uncertain"},
    "contains_competing_or_conflicting_information": {"yes", "no", "uncertain"},
    "span_boundary_quality": {"good", "usable_but_imperfect", "poor", "uncertain"},
    "evidence_structure": {"concentrated", "distributed", "uncertain"},
    "confidence": {"high", "medium", "low"},
}


def validate_ai_labels(rows: dict) -> None:
    if len(rows) != PACKET_SIZE:
        raise ValueError("the annotation set must contain 50 cards")
    ids = set(rows)
    if len(ids) != PACKET_SIZE:
        raise ValueError("card ids are not unique")
    for card_id, row in rows.items():
        if row.get("card_id") not in (None, card_id):
            raise ValueError("card id mismatch")
        for field, allowed in AI_LABELS.items():
            if row.get(field) not in allowed:
                raise ValueError(f"invalid label for {field}")
        if "rationale" in row and not isinstance(row["rationale"], str):
            raise ValueError("rationale must be text")


def compare_passes(first: dict, second: dict) -> dict:
    validate_ai_labels(first)
    validate_ai_labels(second)
    if set(first) != set(second):
        raise ValueError("passes do not cover the same cards")
    disagreements = []
    field_counts = {field: 0 for field in AI_LABELS}
    for card_id in sorted(first):
        for field in AI_LABELS:
            if first[card_id][field] != second[card_id][field]:
                field_counts[field] += 1
                disagreements.append(
                    {
                        "card_id": card_id,
                        "field": field,
                        "pass_1": first[card_id][field],
                        "pass_2": second[card_id][field],
                    }
                )
    compared = len(first) * len(AI_LABELS)
    agreed = compared - len(disagreements)
    return {
        "cards": len(first),
        "fields_compared": compared,
        "agreed_fields": agreed,
        "disagreed_fields": len(disagreements),
        "field_agreement_rate": round(agreed / compared, 4),
        "disagreements_by_field": field_counts,
        "disagreements": disagreements,
    }


REQUIRED_FIELDS = (
    "candidate_evidence_sufficient",
    "gold_answer_supported",
    "evidence_complete",
    "requires_outside_clinical_knowledge",
    "requires_temporal_ordering",
    "contains_competing_or_conflicting_information",
    "span_boundary_quality",
    "supporting_evidence_concentrated_or_distributed",
    "review_confidence",
)


def annotation_complete(row: dict) -> bool:
    return all(row.get(field) not in (None, "") for field in REQUIRED_FIELDS)


def structural_census(dataset: dict, csv_rows: list[dict[str, str]]) -> list[dict]:
    """Lengths and span offsets only. Question text is not copied out."""
    rows = []
    grouped: dict[tuple[str, int], list[dict]] = defaultdict(list)
    for rec in csv_rows:
        if int(rec["question_id"]) not in QUESTION_NOS:
            continue
        grouped[(rec["patient_id"], int(rec["question_id"]))].append(rec)
    for patient_id, patient in dataset.items():
        texts = patient["texts"]
        lengths = {text_id: len(text) for text_id, text in texts.items()}
        record_length = sum(lengths.values())
        questions = {int(question["No"]): question for question in patient.get("questions") or []}
        for number in QUESTION_NOS:
            question = questions.get(number)
            if question is None:
                continue
            location = question.get("answer_location") or {}
            support_ids = [text_id for text_id in location.keys() if text_id in lengths]
            spans = grouped.get((patient_id, number), [])
            mass = 0
            relative = None
            for span in spans:
                start = int(span["answer_start"]) - int(span["text_start"])
                end = int(span["answer_end"]) - int(span["text_start"])
                if end > start:
                    mass += end - start
                if relative is None:
                    text_start = int(span["text_start"])
                    text_end = int(span["text_end"])
                    if text_end > text_start:
                        relative = (int(span["answer_start"]) - text_start) / (text_end - text_start)
            rows.append(
                {
                    "patient_id": patient_id,
                    "question_no": number,
                    "record_length_chars": record_length,
                    "n_supporting_documents": len(support_ids) or len({span["text_id"] for span in spans}),
                    "evidence_mass_chars": mass,
                    "relative_evidence_position": relative,
                }
            )
        del texts
    return rows


def _gold_letter(question: dict) -> str | None:
    correct = str(question.get("correct", "")).strip()
    matches = [letter for letter, key in zip("ABCDE", ("answer_a", "answer_b", "answer_c", "answer_d", "answer_e")) if str(question.get(key, "")).strip() == correct]
    if len(matches) != 1:
        return None
    return matches[0]


def build_cards(dataset: dict, csv_rows: list[dict[str, str]], selection: dict) -> tuple[list[dict], list[dict]]:
    grouped: dict[tuple[str, int], list[dict]] = defaultdict(list)
    for rec in csv_rows:
        grouped[(rec["patient_id"], int(rec["question_id"]))].append(rec)
    cards = []
    mapping = []
    for card in selection["cards"]:
        patient = dataset[card["patient_id"]]
        texts = patient["texts"]
        question = {int(item["No"]): item for item in patient["questions"]}[int(card["question_no"])]
        spans = grouped.get((card["patient_id"], int(card["question_no"])), [])
        blocks = []
        issues: list[str] = []
        seen: set[tuple[str, int, int]] = set()
        ordered = sorted(spans, key=lambda rec: (rec["text_id"], int(rec["answer_start"]), int(rec["answer_end"])))
        for rec in ordered:
            text_id = rec["text_id"]
            if text_id not in texts:
                issues.append("missing_document")
                blocks.append({"structurally_incomplete": True, "issues": ["missing_document"]})
                continue
            document = texts[text_id]
            start = int(rec["answer_start"]) - int(rec["text_start"])
            end = int(rec["answer_end"]) - int(rec["text_start"])
            span_issues = validate_span(start, end, len(document))
            key = (text_id, start, end)
            if key in seen:
                span_issues.append("duplicate_span")
            else:
                seen.add(key)
            for earlier in seen:
                if earlier == key or earlier[0] != text_id:
                    continue
                if min(end, earlier[2]) > max(start, earlier[1]):
                    span_issues.append("overlapping_span")
                    break
            blocking = [issue for issue in span_issues if issue in {"negative_offset", "offset_out_of_bounds", "reversed_offsets", "empty_span", "missing_document"}]
            if blocking:
                issues.extend(span_issues)
                blocks.append({"structurally_incomplete": True, "issues": span_issues})
                continue
            padded = expand_to_sentence(document, start, end)
            issues.extend(issue for issue in span_issues if issue not in blocking)
            if document[start:end] != padded["exact"]:
                issues.append("extraction_mismatch")
            blocks.append(
                {
                    "structurally_incomplete": False,
                    "issues": [issue for issue in span_issues if issue not in blocking],
                    "prefix": padded["prefix"],
                    "exact": padded["exact"],
                    "suffix": padded["suffix"],
                    "added_characters": padded["added_characters"],
                }
            )
        letter = _gold_letter(question)
        if letter is None:
            issues.append("gold_not_unique")
        source_count = len({rec["text_id"] for rec in spans if rec["text_id"] in texts})
        cards.append(
            {
                "card_id": card["card_id"],
                "question": question.get("question", ""),
                "choices": {
                    "A": question.get("answer_a", ""),
                    "B": question.get("answer_b", ""),
                    "C": question.get("answer_c", ""),
                    "D": question.get("answer_d", ""),
                    "E": question.get("answer_e", ""),
                },
                "gold_letter": letter,
                "gold_text": question.get("correct", "") if letter else None,
                "source_document_count": source_count,
                "blocks": blocks,
                "structurally_incomplete": any(
                    issue in {"negative_offset", "offset_out_of_bounds", "reversed_offsets", "empty_span", "missing_document", "gold_not_unique", "extraction_mismatch"}
                    for issue in issues
                ),
                "issues": sorted(set(issues)),
            }
        )
        mapping.append({"card_id": card["card_id"], "patient_id": card["patient_id"], "question_no": card["question_no"]})
    return cards, mapping


def write_public_summary(path: Path, *, seed: int, hashes: dict, coverage: dict, card_audit: dict) -> None:
    payload = {
        "seed": seed,
        "algorithm": "two_per_patient_then_rarest_stratum",
        "selection_sha256": hashes["selection_sha256"],
        "order_sha256": hashes["order_sha256"],
        "coverage": coverage,
        "card_audit": card_audit,
        "status": "evidence_sufficiency_packet_ready_pending_nirman_review",
    }
    assert_public_safe(payload)
    atomic_json(path, payload)


def load_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))
