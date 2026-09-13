from __future__ import annotations

import json
import random
from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path
from typing import Any

QUESTION_FIELDS = ("question", "answer_a", "answer_b", "answer_c", "answer_d", "answer_e", "correct")


@dataclass
class DatasetBundle:
    patients: dict[str, Any]
    items: list[dict[str, Any]]
    split: dict[str, Any]


class DatasetAdapter(ABC):
    @abstractmethod
    def load(self, dataset_path: Path, split: dict[str, Any]) -> DatasetBundle:
        raise NotImplementedError


def validate_longhealth_schema(raw: dict[str, Any]) -> None:
    if not isinstance(raw, dict) or not raw:
        raise ValueError("Dataset must be a non-empty object keyed by patient id")
    for pid, patient in raw.items():
        if not isinstance(patient, dict):
            raise ValueError(f"{pid}: patient record must be an object")
        texts = patient.get("texts")
        questions = patient.get("questions")
        if not isinstance(texts, dict) or not texts:
            raise ValueError(f"{pid}: missing texts")
        if not isinstance(questions, list) or not questions:
            raise ValueError(f"{pid}: missing questions")
        for q in questions:
            if "No" not in q:
                raise ValueError(f"{pid}: question missing No")
            for field in QUESTION_FIELDS:
                if field not in q:
                    raise ValueError(f"{pid} question {q.get('No')}: missing {field}")
            loc = q.get("answer_location") or {}
            if not isinstance(loc, dict) or not loc:
                raise ValueError(f"{pid} question {q.get('No')}: missing answer_location")
            for tid in loc:
                if tid not in texts:
                    raise ValueError(f"{pid} question {q.get('No')}: answer_location {tid} not in texts")


def load_split(path: Path) -> dict[str, Any]:
    split = json.loads(Path(path).read_text())
    if set(split["dev_patients"]) & set(split["reserved_patients"]):
        raise RuntimeError("Dev and reserved patients overlap")
    return split


def assert_no_reserved(patient_ids: list[str], reserved: list[str], *, context: str) -> None:
    leaked = sorted(set(patient_ids) & set(reserved))
    if leaked:
        raise RuntimeError(f"Reserved patient leakage ({context}): {leaked}")


def make_patient_grouped_split(patient_ids: list[str], seed: int, n_dev: int = 4) -> dict[str, Any]:
    population = sorted(patient_ids)
    rng = random.Random(seed)
    dev = sorted(rng.sample(population, n_dev))
    reserved = sorted(set(population) - set(dev))
    return {
        "seed": seed,
        "method": "random.Random(seed).sample(sorted_patient_ids, n_dev); then sort",
        "dev_patients": dev,
        "reserved_patients": reserved,
        "n_dev_patients": len(dev),
        "n_reserved_patients": len(reserved),
        "question_numbers": list(range(10)),
    }


def _text_sort(text_id: str) -> tuple[int, str]:
    parts = text_id.split("_")
    if len(parts) == 2 and parts[1].isdigit():
        return (int(parts[1]), text_id)
    return (10**9, text_id)


class LongHealthAdapter(DatasetAdapter):
    def load(self, dataset_path: Path, split: dict[str, Any]) -> DatasetBundle:
        allowed = list(split["dev_patients"])
        reserved = list(split["reserved_patients"])
        qnums = list(split["question_numbers"])
        assert_no_reserved(allowed, reserved, context="split definition")
        with Path(dataset_path).open() as f:
            data = json.load(f)
        validate_longhealth_schema(data)
        unknown = [pid for pid in allowed if pid not in data]
        if unknown:
            raise RuntimeError(f"Dev patients missing from dataset: {unknown}")
        data = {pid: data[pid] for pid in allowed}
        assert_no_reserved(list(data.keys()), reserved, context="after patient filter")
        patients: dict[str, Any] = {}
        items: list[dict[str, Any]] = []
        for pid in allowed:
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
                    raise RuntimeError(f"{pid} missing question number {n}")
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
                        "evidence_text_ids": sorted(loc.keys(), key=_text_sort),
                    }
                )
        assert_no_reserved([i["patient_id"] for i in items], reserved, context="items")
        return DatasetBundle(patients=patients, items=items, split=split)


def gold_documents_for_item(patients: dict[str, Any], item: dict[str, Any]) -> list[dict[str, str]]:
    bundle = patients[item["patient_id"]]
    return [{"text_id": tid, "text": bundle["texts"][tid]} for tid in item["evidence_text_ids"]]
