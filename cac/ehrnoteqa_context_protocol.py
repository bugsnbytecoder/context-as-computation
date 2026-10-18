"""Frozen EHRNoteQA context-amount protocol helpers.

These functions define the split, document prefixes, prompt identity, and
execution guards. They do not load weights or call a model.
"""

from __future__ import annotations

import hashlib
import math
from typing import Any

from cac.prompts import DOC_SEPARATOR, LLAMA_SYSTEM_PROMPT, LLAMA_USER_TEMPLATE
from cac.template_fairness import FROZEN_DATE_STRING

PROTOCOL_ID = "ehrnoteqa_context_amount_v1"
STATUS = "ehrnoteqa_context_amount_protocol_frozen_pending_stage_e1_authorization"
SEED = 20261016
DEVELOPMENT_N = 192
CONFIRMATION_N = 770
POPULATION_N = 962
BOOTSTRAP_REPLICATES = 10_000
PRIMARY_MARGIN = 0.05
REQUESTED_DEVELOPMENT = ("P_512", "P_1024", "P_2048", "P_4096", "P_full")
REQUESTED_CONFIRMATION = ("P_2048", "P_full")
REQUESTED_BUDGETS = {"P_512": 512, "P_1024": 1024, "P_2048": 2048, "P_4096": 4096}
TIMING_CONDITIONS = ("P_1024", "P_2048", "P_full")
TIMING_TARGET = 18
TIMING_PER_STRATUM = 3
FORBIDDEN_SPLIT_FIELDS = (
    "answer",
    "question",
    "text",
    "choice_A",
    "choice_B",
    "choice_C",
    "choice_D",
    "choice_E",
    "gold",
    "correct",
    "latency",
)
INFERENCE_FLAGS = (
    "stage_e1_authorized",
    "stage_e2_authorized",
    "model_loading_authorized",
    "model_inference_authorized",
    "accuracy_calculation_authorized",
    "timing_inference_authorized",
    "retrieval_authorized",
    "real_prompt_execution_authorized",
    "confirmation_access_authorized",
    "external_network_authorized",
)


class ProtocolError(RuntimeError):
    """Raised when a frozen rule is broken."""


class AuthorizationError(RuntimeError):
    """Raised when execution is not authorized."""


def stratum_name(level: str, note_count: int) -> str:
    normalized = str(level).strip().lower().replace(" ", "").replace("_", "")
    if normalized not in {"level1", "level2"}:
        raise ProtocolError("stratum level is not Level 1 or Level 2")
    if note_count not in {1, 2, 3}:
        raise ProtocolError("stratum note count is not 1, 2, or 3")
    return f"{normalized}|{note_count}"


def internal_key(patient_id: Any) -> str:
    if patient_id in (None, ""):
        raise ProtocolError("patient key is missing")
    return str(patient_id)


def rank_digest(key: str, *, seed: int = SEED, domain: str = "split") -> str:
    payload = f"{seed}|{PROTOCOL_ID}|{domain}|{key}".encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def largest_remainder(counts: dict[str, int], total_development: int) -> dict[str, int]:
    total = sum(counts.values())
    if total <= 0 or total_development < 0 or total_development > total:
        raise ProtocolError("development size is outside the population")
    quotas = {name: total_development * count / total for name, count in counts.items()}
    allocation = {name: math.floor(quota) for name, quota in quotas.items()}
    remaining = total_development - sum(allocation.values())
    order = sorted(counts, key=lambda name: (-(quotas[name] - allocation[name]), name))
    for name in order:
        if remaining <= 0:
            break
        if allocation[name] < counts[name]:
            allocation[name] += 1
            remaining -= 1
    if sum(allocation.values()) != total_development or remaining != 0:
        raise ProtocolError("largest-remainder allocation did not reach the development size")
    return allocation


def assign_split(records: list[dict], *, seed: int = SEED, development_n: int = DEVELOPMENT_N) -> dict:
    for row in records:
        if any(field in row for field in FORBIDDEN_SPLIT_FIELDS):
            raise ProtocolError("split input contains a label, question, or outcome field")
    grouped: dict[str, list[str]] = {}
    for row in records:
        key = internal_key(row.get("patient_id"))
        name = stratum_name(row.get("category") or row.get("level"), int(row["num_notes"]))
        grouped.setdefault(name, []).append(key)
    if len({key for keys in grouped.values() for key in keys}) != sum(len(keys) for keys in grouped.values()):
        raise ProtocolError("duplicate patient key")
    allocation = largest_remainder({name: len(keys) for name, keys in grouped.items()}, development_n)
    development = []
    confirmation = []
    strata = {}
    for name, keys in sorted(grouped.items()):
        ordered = sorted(keys, key=lambda key: (rank_digest(key, seed=seed), key))
        take = allocation[name]
        dev_keys = ordered[:take]
        conf_keys = ordered[take:]
        development.extend({"internal_key": key, "stratum": name, "assignment": "development"} for key in dev_keys)
        confirmation.extend({"internal_key": key, "stratum": name, "assignment": "confirmation"} for key in conf_keys)
        strata[name] = {
            "population": len(keys),
            "development": len(dev_keys),
            "confirmation": len(conf_keys),
        }
    dev_ids = {row["internal_key"] for row in development}
    conf_ids = {row["internal_key"] for row in confirmation}
    if dev_ids & conf_ids or len(dev_ids) != len(development) or len(conf_ids) != len(confirmation):
        raise ProtocolError("split overlap")
    return {
        "seed": seed,
        "development": development,
        "confirmation": confirmation,
        "strata": strata,
        "overlap_patients": len(dev_ids & conf_ids),
        "labels_used": False,
        "text_used": False,
    }


def membership_hash(rows: list[dict]) -> str:
    lines = [f"{row['assignment']}|{row['stratum']}|{row['internal_key']}" for row in rows]
    return hashlib.sha256("\n".join(sorted(lines)).encode("utf-8")).hexdigest()


def public_split_summary(result: dict, *, mapping_sha256: str) -> dict:
    development = result["development"]
    confirmation = result["confirmation"]
    return {
        "protocol_id": PROTOCOL_ID,
        "seed": result["seed"],
        "algorithm": "seeded_sha256_rank_within_level_by_note_count_largest_remainder",
        "n_population": len(development) + len(confirmation),
        "n_development": len(development),
        "n_confirmation": len(confirmation),
        "overlap_patients": result["overlap_patients"],
        "overlap_items": result["overlap_patients"],
        "labels_used": False,
        "text_used": False,
        "outcomes_used": False,
        "strata": result["strata"],
        "mapping_sha256": mapping_sha256,
        "development_membership_sha256": membership_hash(development),
        "confirmation_membership_sha256": membership_hash(confirmation),
    }


def chronological_order(notes: list[dict]) -> list[dict]:
    """Order discharge summaries by MIMIC note_seq.

    EHRNoteQA's construction prompt says earlier notes come before later notes.
    MIMIC-IV-Note defines note_seq as the chronological sort within a note type.
    """
    sequences = []
    for note in notes:
        try:
            sequence = int(note["note_seq"])
        except (KeyError, TypeError, ValueError) as exc:
            raise ProtocolError("note sequence is missing") from exc
        sequences.append(sequence)
    if len(sequences) != len(set(sequences)):
        raise ProtocolError("note sequence is not unique")
    ordered = sorted(notes, key=lambda note: int(note["note_seq"]))
    times = [str(note.get("charttime") or "") for note in ordered]
    if any(times[index] > times[index + 1] for index in range(len(times) - 1) if times[index] and times[index + 1]):
        raise ProtocolError("chart time disagrees with note sequence")
    return ordered


def document_stream(note_texts: list[str]) -> str:
    return DOC_SEPARATOR.join(note_texts)


def prefix_ids(full_ids: list[int], requested: str) -> list[int]:
    if requested == "P_full":
        return list(full_ids)
    if requested not in REQUESTED_BUDGETS:
        raise ProtocolError("unknown requested condition")
    budget = REQUESTED_BUDGETS[requested]
    return list(full_ids[: min(budget, len(full_ids))])


def requested_streams(full_ids: list[int], conditions: tuple[str, ...]) -> dict[str, list[int]]:
    streams = {name: prefix_ids(full_ids, name) for name in conditions}
    for name, ids in streams.items():
        if ids != full_ids[: len(ids)]:
            raise ProtocolError("condition is not a prefix of the full stream")
    return streams


def collapse_equivalent(streams: dict[str, list[int]]) -> dict[str, list[str]]:
    groups: dict[tuple[int, ...], list[str]] = {}
    for name, ids in streams.items():
        groups.setdefault(tuple(ids), []).append(name)
    return {hashlib.sha256(",".join(map(str, ids)).encode("utf-8")).hexdigest(): names for ids, names in groups.items()}


def stream_hash(ids: list[int]) -> str:
    return hashlib.sha256(",".join(map(str, ids)).encode("utf-8")).hexdigest()


def primary_eligible(full_document_tokens: int) -> bool:
    return full_document_tokens > 2048


def render_prompt(*, documents: str, question: str, choices: dict[str, str]) -> str:
    for field in ("level", "num_notes", "split", "answer", "gold"):
        if field in choices:
            raise ProtocolError("prompt choices contain a forbidden field")
    user = LLAMA_USER_TEMPLATE.format(
        documents=documents,
        question=question,
        answer_a=choices["A"],
        answer_b=choices["B"],
        answer_c=choices["C"],
        answer_d=choices["D"],
        answer_e=choices["E"],
    )
    skeleton = LLAMA_SYSTEM_PROMPT + "\n" + LLAMA_USER_TEMPLATE
    if "gold" in skeleton.lower() or "{level" in skeleton or "{split" in skeleton:
        raise ProtocolError("prompt template contains a forbidden label")
    return user


def prompt_identity(*, model_id: str, requested: str, document_ids: list[int], question_sha256: str) -> str:
    payload = {
        "model_id": model_id,
        "requested": requested,
        "document_sha256": stream_hash(document_ids),
        "effective_document_tokens": len(document_ids),
        "question_sha256": question_sha256,
        "date_string": FROZEN_DATE_STRING,
        "system_sha256": hashlib.sha256(LLAMA_SYSTEM_PROMPT.encode("utf-8")).hexdigest(),
    }
    raw = "|".join(f"{key}={payload[key]}" for key in sorted(payload))
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def assert_inference_closed(config: dict) -> None:
    enabled = [flag for flag in INFERENCE_FLAGS if config.get(flag) is True]
    if config.get("confirmation_access") is True or config.get("execute_inference") is True or config.get("external_inference") is True:
        enabled.append("live_execution")
    if enabled:
        raise AuthorizationError("inference or confirmation access is enabled")
    allowed = {
        STATUS,
        "ehrnoteqa_stage_e1_complete_execution_closed",
        "ehrnoteqa_stage_e2_complete_execution_closed",
    }
    if config.get("status") not in allowed:
        raise AuthorizationError("protocol status is not a closed state")


def select_timing_subset(rows: list[dict], *, seed: int = SEED, target: int = TIMING_TARGET) -> list[dict]:
    """Pick development items only. Length spread uses full-document token counts."""
    development = [row for row in rows if row.get("assignment") == "development"]
    if any("answer" in row or "question" in row or "text" in row for row in development):
        raise ProtocolError("timing selection received a label or text field")
    by_stratum: dict[str, list[dict]] = {}
    for row in development:
        by_stratum.setdefault(row["stratum"], []).append(row)
    chosen = []
    chosen_keys = set()
    for name in sorted(by_stratum):
        pool = sorted(
            by_stratum[name],
            key=lambda row: (int(row["full_document_tokens"]), rank_digest(row["internal_key"], seed=seed, domain="timing"), row["internal_key"]),
        )
        if len(pool) <= TIMING_PER_STRATUM:
            picks = pool
        else:
            middle = pool[(len(pool) - 1) // 2]
            picks = [pool[0], middle, pool[-1]]
        for row in picks:
            if row["internal_key"] not in chosen_keys:
                chosen.append(row)
                chosen_keys.add(row["internal_key"])
    leftovers = [
        row
        for row in development
        if row["internal_key"] not in chosen_keys
    ]
    leftovers.sort(
        key=lambda row: (
            -abs(int(row["full_document_tokens"]) - 2356),
            rank_digest(row["internal_key"], seed=seed, domain="timing"),
            row["internal_key"],
        )
    )
    for row in leftovers:
        if len(chosen) >= target:
            break
        chosen.append(row)
        chosen_keys.add(row["internal_key"])
    if len(by_stratum) >= 5 and len(chosen) < target:
        raise ProtocolError("timing fallback could not reach the frozen size")
    return chosen[:target]


def _meets_harm(effect: float, upper: float) -> bool:
    return effect <= -PRIMARY_MARGIN and upper < 0


def _meets_benefit(effect: float, lower: float) -> bool:
    return effect >= PRIMARY_MARGIN and lower > 0


def interpret_pair(effect_3b: float, lower_3b: float, upper_3b: float, effect_8b: float, lower_8b: float, upper_8b: float) -> str:
    harm_3b = _meets_harm(effect_3b, upper_3b)
    harm_8b = _meets_harm(effect_8b, upper_8b)
    benefit_3b = _meets_benefit(effect_3b, lower_3b)
    benefit_8b = _meets_benefit(effect_8b, lower_8b)
    if harm_3b and harm_8b:
        return "common_long_context_harm"
    if benefit_3b and benefit_8b:
        return "common_long_context_benefit"
    directions_disagree = (effect_3b > 0 > effect_8b) or (effect_8b > 0 > effect_3b)
    one_meets = (harm_3b or benefit_3b) ^ (harm_8b or benefit_8b)
    if directions_disagree or one_meets:
        return "mixed_model_response"
    return "neutral_or_inconclusive"
