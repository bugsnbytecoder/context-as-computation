from __future__ import annotations

import json
from pathlib import Path
from typing import Any

DEV = ["patient_02", "patient_04", "patient_07", "patient_14"]
RESERVED = [
    "patient_01", "patient_03", "patient_05", "patient_06", "patient_08",
    "patient_09", "patient_10", "patient_11", "patient_12", "patient_13",
    "patient_15", "patient_16", "patient_17", "patient_18", "patient_19",
    "patient_20",
]


def load_dev_bundle(dataset_json: Path, split: dict[str, Any]) -> tuple[dict, list[dict]]:
    allowed = set(split["dev_patients"])
    if sorted(allowed) != DEV:
        raise RuntimeError("Split dev patients do not match Oracle Gate 1")
    with dataset_json.open() as f:
        data = json.load(f)
    data = {pid: data[pid] for pid in split["dev_patients"]}
    if set(data.keys()) & set(RESERVED):
        raise RuntimeError("Reserved patient leakage after filter")
    patients = {}
    items = []
    for pid in split["dev_patients"]:
        patient = data[pid]
        texts = patient["texts"]
        ordered_ids = sorted(texts.keys(), key=lambda x: int(x.split("_")[1]))
        patients[pid] = {
            "patient_id": pid,
            "text_ids": ordered_ids,
            "texts": {tid: texts[tid] for tid in ordered_ids},
        }
        questions = {int(q["No"]): q for q in patient["questions"]}
        for n in split["question_numbers"]:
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
                    "evidence_text_ids": sorted(loc.keys(), key=lambda x: int(x.split("_")[1])),
                }
            )
    if len(items) != 40:
        raise RuntimeError(f"expected 40 items, got {len(items)}")
    return patients, items
