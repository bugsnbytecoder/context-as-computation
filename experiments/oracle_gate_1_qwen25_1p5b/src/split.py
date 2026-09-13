"""Deterministic patient-grouped development split. Never loads reserved patients into items."""
from __future__ import annotations

import json
import random
from pathlib import Path
from typing import Any


def load_patient_ids(dataset_json: Path) -> list[str]:
    with dataset_json.open() as f:
        data = json.load(f)
    ids = sorted(data.keys())
    if len(ids) != 20:
        raise RuntimeError(f"Expected 20 patients, found {len(ids)}")
    return ids


def make_split(patient_ids: list[str], seed: int, n_dev: int = 4) -> dict[str, Any]:
    population = sorted(patient_ids)
    rng = random.Random(seed)
    dev = sorted(rng.sample(population, n_dev))
    reserved = sorted(set(population) - set(dev))
    if len(dev) != n_dev or len(reserved) != 16:
        raise RuntimeError("Split sizes are not 4 / 16")
    if set(dev) & set(reserved):
        raise RuntimeError("Dev and reserved overlap")
    return {
        "seed": seed,
        "method": "random.Random(seed).sample(sorted_patient_ids, 4); then sort",
        "dev_patients": dev,
        "reserved_patients": reserved,
        "n_dev_patients": len(dev),
        "n_reserved_patients": len(reserved),
        "questions_per_dev_patient": 10,
        "question_numbers": list(range(10)),
        "note": "Reserved patients must never be read into oracle items.",
    }


def extract_dev_items(dataset_json: Path, split: dict[str, Any]) -> list[dict[str, Any]]:
    allowed = set(split["dev_patients"])
    forbidden = set(split["reserved_patients"])
    qnums = set(split["question_numbers"])
    with dataset_json.open() as f:
        data = json.load(f)
    # Drop reserved patients before constructing any items.
    data = {pid: data[pid] for pid in split["dev_patients"]}
    if set(data.keys()) != allowed:
        raise RuntimeError("Dev-patient filter failed")
    items = []
    for pid in split["dev_patients"]:
        if pid in forbidden or pid not in allowed:
            raise RuntimeError(f"Illegal patient access: {pid}")
        patient = data[pid]
        questions = {int(q["No"]): q for q in patient["questions"]}
        missing = [n for n in split["question_numbers"] if n not in questions]
        if missing:
            raise RuntimeError(f"{pid} missing question numbers {missing}")
        for n in split["question_numbers"]:
            q = questions[n]
            loc = q.get("answer_location") or {}
            if not loc:
                raise RuntimeError(f"{pid} question {n} has no answer_location")
            docs = []
            for text_id in sorted(loc.keys(), key=lambda x: int(x.split("_")[1])):
                docs.append({"text_id": text_id, "text": patient["texts"][text_id]})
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
                    "evidence_text_ids": [d["text_id"] for d in docs],
                    "best_available_documents": docs,
                    "context_label": "Best-available document-level evidence",
                }
            )
    if len(items) != 40:
        raise RuntimeError(f"Expected 40 items, got {len(items)}")
    leaked = [i["patient_id"] for i in items if i["patient_id"] not in allowed]
    if leaked:
        raise RuntimeError(f"Reserved patient leakage: {leaked}")
    return items
