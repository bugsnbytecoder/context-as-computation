from __future__ import annotations

import itertools
import random
from typing import Any

from cac.protocol import MANDATORY_TIMED_CONDITIONS

THREE_B_TIMED = (
    "qwen25_3b_bm25_neighbor_1_2048",
    "qwen25_3b_bm25_2048",
    "qwen25_3b_long_same_patient_16k",
)
ONE_P5B_TIMED = "qwen25_1p5b_bm25_neighbor_1_2048"
TIMING_QUESTION_INDEX = 0
WARMUPS = 3
MEASURED_REPEATS = 5


def balanced_3b_timing_order(patient_ids: list[str], *, seed: int = 20260912) -> dict[str, list[str]]:
    """Deterministic counterbalanced order of the three 3B timing conditions across patients."""
    perms = list(itertools.permutations(THREE_B_TIMED))
    rng = random.Random(seed)
    assignment = list(perms)
    rng.shuffle(assignment)
    out: dict[str, list[str]] = {}
    for i, pid in enumerate(sorted(patient_ids)):
        out[pid] = list(assignment[i % len(assignment)])
    return out


def timing_manifest(patient_ids: list[str], *, seed: int = 20260912) -> dict[str, Any]:
    if tuple(MANDATORY_TIMED_CONDITIONS) != THREE_B_TIMED + (ONE_P5B_TIMED,):
        raise RuntimeError("Timed condition tuple drifted from protocol")
    return {
        "seed": seed,
        "question_index": TIMING_QUESTION_INDEX,
        "warmups_excluded": WARMUPS,
        "measured_repeats": MEASURED_REPEATS,
        "three_b_order_by_patient": balanced_3b_timing_order(patient_ids, seed=seed),
        "one_p5b_block": {
            "condition_id": ONE_P5B_TIMED,
            "separate_from_3b": True,
            "patient_order": sorted(patient_ids),
        },
        "model_load_excluded_from_item_latency": True,
        "energy_claimed": False,
    }
