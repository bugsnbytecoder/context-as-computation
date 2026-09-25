"""Load only an authorized question-index slice from benchmark_v5.

Tasks 2 and 3 paths are refused. Question text is not logged.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Sequence

from cac.data import _text_sort, validate_longhealth_schema
from cac.paths import project_root

DEFAULT_DATASET_REL = "inspection/LongHealth/data/benchmark_v5.json"
FORBIDDEN_PATH_PARTS = ("Tasks/2", "Tasks/3", "task2", "task3", "evaluate_accuracy_task2")
DEV_INDICES = tuple(range(10))
HOLDOUT_INDICES = tuple(range(10, 20))


class QualityAwareProtocolError(RuntimeError):
    pass


def assert_dataset_path_allowed(path: Path) -> None:
    text = str(path)
    for part in FORBIDDEN_PATH_PARTS:
        if part in text:
            raise QualityAwareProtocolError(f"refusing Tasks 2/3 path: {part}")
    if path.name != "benchmark_v5.json":
        raise QualityAwareProtocolError("only benchmark_v5.json may be opened")


def load_question_slice(
    dataset_path: Path,
    question_nos: Sequence[int],
    *,
    patient_ids: Sequence[str] | None = None,
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Copy only the requested question numbers into the returned bundle."""
    assert_dataset_path_allowed(Path(dataset_path))
    allowed = tuple(int(n) for n in question_nos)
    if allowed not in (DEV_INDICES, HOLDOUT_INDICES):
        raise QualityAwareProtocolError("question slice must be exactly 0-9 or exactly 10-19")
    with Path(dataset_path).open() as fh:
        raw = json.load(fh)
    if not isinstance(raw, dict) or len(raw) != 20:
        raise QualityAwareProtocolError("benchmark must contain 20 patients")
    expected = list(patient_ids) if patient_ids is not None else sorted(raw)
    if sorted(expected) != sorted(raw):
        raise QualityAwareProtocolError("patient id set mismatch")
    patients: dict[str, Any] = {}
    items: list[dict[str, Any]] = []
    for pid in expected:
        rec = raw[pid]
        texts = rec["texts"]
        kept = [q for q in (rec.get("questions") or []) if int(q.get("No", -1)) in set(allowed)]
        nos = sorted(int(q["No"]) for q in kept)
        if nos != sorted(allowed):
            raise QualityAwareProtocolError(f"{pid}: question numbers incomplete for the authorized slice")
        validate_longhealth_schema({pid: {"texts": texts, "questions": kept}})
        ordered_ids = sorted(texts.keys(), key=_text_sort)
        patients[pid] = {
            "patient_id": pid,
            "text_ids": ordered_ids,
            "texts": {tid: texts[tid] for tid in ordered_ids},
        }
        by_no = {int(q["No"]): q for q in kept}
        for n in allowed:
            q = by_no[int(n)]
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
                }
            )
    if any(int(i["question_no"]) not in set(allowed) for i in items):
        raise QualityAwareProtocolError("unauthorized question number remained in the bundle")
    if len(items) != 20 * len(allowed):
        raise QualityAwareProtocolError("expected 200 items in the slice")
    return patients, items


def default_dataset_path() -> Path:
    return project_root() / DEFAULT_DATASET_REL
