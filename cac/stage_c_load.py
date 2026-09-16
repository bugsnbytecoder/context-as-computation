from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Iterable, Sequence

from cac.context_budget_protocol import (
    ContextBudgetAuthorizationError,
    ContextBudgetProtocolError,
    assert_stage_c_allowed,
    assert_tasks_2_3_blocked,
)
from cac.data import DatasetBundle, _text_sort, validate_longhealth_schema
from cac.stage_b_load import (
    DATASET_REVISION,
    DEFAULT_CSV_REL,
    DEFAULT_DATASET_REL,
    DEFAULT_SPLIT_REL,
    DEV_PATIENTS,
    TASK1_QUESTION_NOS,
    _filter_csv,
    _keep_task1_questions,
)

RESERVED_PATIENTS = (
    "patient_01",
    "patient_03",
    "patient_05",
    "patient_06",
    "patient_08",
    "patient_09",
    "patient_10",
    "patient_11",
    "patient_12",
    "patient_13",
    "patient_15",
    "patient_16",
    "patient_17",
    "patient_18",
    "patient_19",
    "patient_20",
)


def verify_frozen_stage_c_split(split: dict[str, Any]) -> None:
    reserved = list(split["reserved_patients"])
    if reserved != list(RESERVED_PATIENTS):
        raise ContextBudgetProtocolError("frozen Stage C reserved patient list mismatch")
    if list(split["dev_patients"]) != list(DEV_PATIENTS):
        raise ContextBudgetProtocolError("frozen Stage B development patients must remain excluded")
    if set(RESERVED_PATIENTS) & set(DEV_PATIENTS):
        raise ContextBudgetProtocolError("Stage C patients overlap Stage B patients")
    nos = [int(n) for n in split.get("question_numbers") or TASK1_QUESTION_NOS]
    if nos != list(TASK1_QUESTION_NOS):
        raise ContextBudgetProtocolError("Stage C question indices must be 0–9")
    if len(reserved) * 10 != 160:
        raise ContextBudgetProtocolError("frozen Stage C split is not 16 patients × 10 questions")


def load_stage_c_task1_remaining160(
    dataset_path: Path,
    split_path: Path,
    csv_path: Path,
    *,
    authorized_patients: Sequence[str] = RESERVED_PATIENTS,
    question_nos: Sequence[int] = TASK1_QUESTION_NOS,
    execution: dict[str, Any] | None = None,
) -> tuple[DatasetBundle, list[dict[str, str]]]:
    """Open only the frozen Stage C Task-1 remaining-160 subset."""
    assert_stage_c_allowed(execution)
    try:
        assert_tasks_2_3_blocked(execution)
    except ContextBudgetAuthorizationError as exc:
        if "Tasks 2/3" not in str(exc):
            raise
    else:
        raise ContextBudgetAuthorizationError("Tasks 2/3 access was not rejected")

    split = json.loads(Path(split_path).read_text())
    expected = list(authorized_patients)
    if set(expected) & set(DEV_PATIENTS):
        raise ContextBudgetProtocolError("Stage C authorized patients include Stage B patients")
    if list(expected) == list(RESERVED_PATIENTS):
        verify_frozen_stage_c_split(split)
        if not set(expected) <= set(split["reserved_patients"]):
            raise ContextBudgetProtocolError("Stage C authorized patients are not in the reserved set")
    else:
        if not set(expected) <= set(split.get("reserved_patients") or []):
            raise ContextBudgetProtocolError("Stage C authorized patients are not in the reserved set")
    if any(int(n) >= 10 for n in question_nos):
        raise ContextBudgetProtocolError("Stage C cannot open Task 2/3 question numbers")

    with Path(dataset_path).open() as fh:
        raw = json.load(fh)

    patients: dict[str, Any] = {}
    items: list[dict[str, Any]] = []
    for pid in expected:
        if pid in DEV_PATIENTS:
            raise ContextBudgetProtocolError(f"Stage B patient leaked into Stage C loader: {pid}")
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

    if any(int(i["question_no"]) >= 10 for i in items):
        raise ContextBudgetProtocolError("Task 2/3 question leaked into Stage C items")
    if any(i["patient_id"] in DEV_PATIENTS for i in items):
        raise ContextBudgetProtocolError("Stage B patient leaked into Stage C items")
    if set(patients) - set(expected):
        raise ContextBudgetProtocolError("unexpected patient in Stage C bundle")

    csv_rows = _filter_csv(Path(csv_path).read_bytes(), expected, question_nos)
    bundle = DatasetBundle(patients=patients, items=items, split=split)
    return bundle, csv_rows


def assert_stage_c_manifest_scope(
    bundle: DatasetBundle,
    *,
    n_items: int | None = None,
    n_patients: int | None = None,
    authorized_patients: Iterable[str] = RESERVED_PATIENTS,
) -> dict[str, Any]:
    patients = list(bundle.patients)
    items = bundle.items
    expected = list(authorized_patients)
    if sorted(expected) == sorted(RESERVED_PATIENTS):
        n_items = 160 if n_items is None else n_items
        n_patients = 16 if n_patients is None else n_patients
    elif n_items is None or n_patients is None:
        raise ContextBudgetProtocolError("subset Stage C tests must pass explicit n_items and n_patients")
    if len(items) != n_items:
        raise ContextBudgetProtocolError(f"Stage C manifest must contain {n_items} items, got {len(items)}")
    if len(patients) != n_patients:
        raise ContextBudgetProtocolError(f"Stage C manifest must contain {n_patients} patients, got {len(patients)}")
    if sorted(patients) != sorted(expected):
        raise ContextBudgetProtocolError("Stage C patient set mismatch")
    if any(int(i["question_no"]) >= 10 for i in items):
        raise ContextBudgetProtocolError("Stage C manifest contains Task 2/3 material")
    if any(i["patient_id"] in DEV_PATIENTS for i in items):
        raise ContextBudgetProtocolError("Stage C manifest contains a Stage B patient")
    if n_items != 160 or n_patients != 16:
        if sorted(expected) == sorted(RESERVED_PATIENTS):
            raise ContextBudgetProtocolError("full Stage C scope is not 160 questions / 16 patients")
    return {
        "n_items": len(items),
        "n_patients": len(patients),
        "patient_ids": sorted(patients),
        "question_numbers": sorted({int(i["question_no"]) for i in items}),
        "n_task2_3_items": 0,
        "n_stage_b_items": 0,
        "task2_3_blocked": True,
        "stage_b_patients_excluded": True,
    }
