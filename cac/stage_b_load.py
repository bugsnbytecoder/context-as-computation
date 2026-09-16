from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Iterable, Sequence

from cac.context_budget_protocol import (
    ContextBudgetAuthorizationError,
    ContextBudgetProtocolError,
    assert_stage_b_allowed,
    assert_stage_c_blocked,
    assert_tasks_2_3_blocked,
)
from cac.csv_span_oracle import parse_csv_bytes
from cac.data import DatasetBundle, _text_sort, assert_no_reserved, validate_longhealth_schema

DEV_PATIENTS = ("patient_02", "patient_04", "patient_07", "patient_14")
TASK1_QUESTION_NOS = tuple(range(10))
DATASET_REVISION = "479922279ce8fa528fe2cd87d854c6a2f8365d21"
DEFAULT_DATASET_REL = "inspection/LongHealth/data/benchmark_v5.json"
DEFAULT_CSV_REL = "inspection/LongHealth/data/answer_locations.csv"
DEFAULT_SPLIT_REL = "data/manifests/dev_reserved_split.json"


def _keep_task1_questions(questions: list[dict[str, Any]], allowed_nos: Sequence[int]) -> list[dict[str, Any]]:
    allowed = set(int(n) for n in allowed_nos)
    kept: list[dict[str, Any]] = []
    for q in questions or []:
        n = int(q.get("No", -1))
        if n not in allowed:
            continue
        kept.append(q)
    return kept


def load_stage_b_task1_dev40(
    dataset_path: Path,
    split_path: Path,
    csv_path: Path,
    *,
    authorized_patients: Sequence[str] = DEV_PATIENTS,
    question_nos: Sequence[int] = TASK1_QUESTION_NOS,
    execution: dict[str, Any] | None = None,
) -> tuple[DatasetBundle, list[dict[str, str]]]:
    """Open only the frozen Stage B Task-1 development subset.

    Reserved patients and Task-2/3 question numbers are never copied into the bundle.
    """
    assert_stage_b_allowed(execution)
    split = json.loads(Path(split_path).read_text())
    reserved = list(split["reserved_patients"])
    expected = list(authorized_patients)
    if list(split["dev_patients"]) != list(DEV_PATIENTS) and list(authorized_patients) == list(DEV_PATIENTS):
        raise ContextBudgetProtocolError("frozen development patients do not match the split manifest")
    if set(expected) & set(reserved):
        raise ContextBudgetProtocolError("authorized Stage B patients overlap the reserved set")
    assert_no_reserved(list(expected), reserved, context="stage b authorized patients")

    with Path(dataset_path).open() as fh:
        raw = json.load(fh)

    patients: dict[str, Any] = {}
    items: list[dict[str, Any]] = []
    for pid in expected:
        if pid not in raw:
            raise ContextBudgetProtocolError(f"authorized patient missing from dataset object: {pid}")
        rec = raw[pid]
        texts = rec["texts"]
        kept_q = _keep_task1_questions(list(rec.get("questions") or []), question_nos)
        nos = sorted(int(q["No"]) for q in kept_q)
        if nos != sorted(int(n) for n in question_nos):
            raise ContextBudgetProtocolError(f"{pid}: Task-1 question numbers are incomplete after filter")
        validate_longhealth_schema({pid: {"texts": texts, "questions": kept_q}})
        ordered_ids = sorted(texts.keys(), key=_text_sort)
        patients[pid] = {
            "patient_id": pid,
            "text_ids": ordered_ids,
            "texts": {tid: texts[tid] for tid in ordered_ids},
        }
        by_no = {int(q["No"]): q for q in kept_q}
        for n in question_nos:
            q = by_no[int(n)]
            loc = q.get("answer_location") or {}
            items.append(
                {
                    "item_id": f"{pid}_q{int(n):02d}",
                    "patient_id": pid,
                    "question_no": int(n),
                    "question": q["question"],
                    "answer_a": q["answer_a"],
                    "answer_b": q["answer_b"],
                    "answer_c": q["answer_c"],
                    "answer_d": q["answer_d"],
                    "answer_e": q["answer_e"],
                    "correct_text": q["correct"],
                    "evidence_text_ids": sorted(loc.keys(), key=_text_sort),
                }
            )

    assert_no_reserved([i["patient_id"] for i in items], reserved, context="stage b items")
    if any(int(i["question_no"]) >= 10 for i in items):
        raise ContextBudgetProtocolError("Task 2/3 question leaked into Stage B items")
    if set(patients) - set(expected):
        raise ContextBudgetProtocolError("unexpected patient in Stage B bundle")

    csv_rows = _filter_csv(Path(csv_path).read_bytes(), expected, question_nos)
    bundle = DatasetBundle(patients=patients, items=items, split=split)
    return bundle, csv_rows


def _filter_csv(raw: bytes, patients: Sequence[str], question_nos: Sequence[int]) -> list[dict[str, str]]:
    allowed_p = set(patients)
    allowed_q = {int(n) for n in question_nos}
    out: list[dict[str, str]] = []
    for rec in parse_csv_bytes(raw):
        pid = rec.get("patient_id")
        if pid not in allowed_p:
            continue
        qid = int(rec["question_id"])
        if qid not in allowed_q:
            continue
        out.append(rec)
    return out


def assert_stage_b_manifest_scope(
    bundle: DatasetBundle,
    *,
    n_items: int = 40,
    n_patients: int = 4,
    authorized_patients: Iterable[str] = DEV_PATIENTS,
) -> dict[str, Any]:
    patients = list(bundle.patients)
    items = bundle.items
    if len(items) != n_items:
        raise ContextBudgetProtocolError(f"Stage B manifest must contain {n_items} items, got {len(items)}")
    if len(patients) != n_patients:
        raise ContextBudgetProtocolError(f"Stage B manifest must contain {n_patients} patients, got {len(patients)}")
    if sorted(patients) != sorted(authorized_patients):
        raise ContextBudgetProtocolError("Stage B patient set mismatch")
    if any(int(i["question_no"]) >= 10 for i in items):
        raise ContextBudgetProtocolError("Stage B manifest contains Task 2/3 material")
    if any(i["patient_id"] not in set(authorized_patients) for i in items):
        raise ContextBudgetProtocolError("Stage B manifest contains a non-authorized patient")
    return {
        "n_items": len(items),
        "n_patients": len(patients),
        "patient_ids": sorted(patients),
        "question_numbers": sorted({int(i["question_no"]) for i in items}),
        "n_task2_3_items": 0,
        "n_stage_c_items": 0,
        "task2_3_blocked": True,
        "stage_c_blocked": True,
    }


def confirm_stage_c_and_task23_blocked(execution: dict[str, Any] | None = None) -> None:
    try:
        assert_stage_c_blocked(execution)
    except ContextBudgetAuthorizationError as exc:
        if "Stage C is not authorized" not in str(exc) and "must be blocked" not in str(exc):
            raise
    else:
        raise ContextBudgetAuthorizationError("Stage C access was not rejected")
    try:
        assert_tasks_2_3_blocked(execution)
    except ContextBudgetAuthorizationError as exc:
        if "Tasks 2/3" not in str(exc):
            raise
    else:
        raise ContextBudgetAuthorizationError("Tasks 2/3 access was not rejected")
