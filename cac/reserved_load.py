from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Callable

from cac.authorization import AuthorizationError, ReservedExecutionContext, open_reserved_payloads
from cac.data import DatasetBundle, validate_longhealth_schema


def load_reserved_dataset(
    ctx: ReservedExecutionContext,
    *,
    opener: Callable[[Path], bytes] | None = None,
) -> tuple[DatasetBundle, bytes]:
    """Load reserved patients only. Requires a sealed capability. Opens payloads only after ctx.assert_live()."""
    if not isinstance(ctx, ReservedExecutionContext):
        raise AuthorizationError("Reserved loader requires a sealed ReservedExecutionContext")
    ctx.assert_live()
    raw_json, raw_csv = open_reserved_payloads(ctx, opener=opener)
    data = json.loads(raw_json.decode("utf-8"))
    validate_longhealth_schema(data)
    split = json.loads(ctx.split_path.read_text())
    reserved = list(split["reserved_patients"])
    dev = list(split["dev_patients"])
    qnums = [int(x) for x in split["question_numbers"]]
    if qnums != list(range(10)) and not ctx.synthetic:
        raise AuthorizationError("Production question indices must be 0–9")
    if set(dev) & set(reserved):
        raise AuthorizationError("Development and reserved patients overlap")
    unknown = [pid for pid in reserved if pid not in data]
    if unknown:
        raise AuthorizationError(f"Unknown reserved patients: {unknown}")
    leaked_dev = [pid for pid in reserved if pid in dev]
    if leaked_dev:
        raise AuthorizationError(f"Development patients in reserved list: {leaked_dev}")

    from cac.data import _text_sort

    patients: dict[str, Any] = {}
    items: list[dict[str, Any]] = []
    for pid in reserved:
        if pid in dev:
            raise AuthorizationError(f"Development patient rejected in reserved mode: {pid}")
        patient = data[pid]
        texts = patient["texts"]
        ordered_ids = sorted(texts.keys(), key=_text_sort)
        patients[pid] = {
            "patient_id": pid,
            "text_ids": ordered_ids,
            "texts": {tid: texts[tid] for tid in ordered_ids},
        }
        questions = {int(q["No"]): q for q in patient["questions"]}
        for n in qnums:
            if n not in questions:
                raise AuthorizationError(f"{pid} missing frozen question index {n}")
            q = questions[n]
            loc = q.get("answer_location") or {}
            items.append(
                {
                    "item_id": f"{pid}_q{n:02d}",
                    "patient_id": pid,
                    "question_no": n,
                    "question": q["question"],
                    "answer_a": q["answer_a"],
                    "answer_b": q["answer_b"],
                    "answer_c": q["answer_c"],
                    "answer_d": q["answer_d"],
                    "answer_e": q["answer_e"],
                    "correct_text": q["correct"],
                    "evidence_text_ids": sorted(loc.keys(), key=_text_sort) if isinstance(loc, dict) else [],
                    "json_answer_location": loc if isinstance(loc, dict) else None,
                }
            )
    if any(i["patient_id"] in dev for i in items):
        raise AuthorizationError("Development items leaked into reserved load")
    return DatasetBundle(patients=patients, items=items, split=split), raw_csv
