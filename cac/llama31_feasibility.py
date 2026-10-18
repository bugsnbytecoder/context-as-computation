"""Synthetic feasibility rules for official Llama 3.1 8B Instruct.

No clinical text. No community weights. Execution flags in the committed
config stay closed; this module only defines checks and synthetic construction.
"""

from __future__ import annotations

import hashlib
import re
import shutil
from pathlib import Path

OFFICIAL_REPOSITORY = "meta-llama/Llama-3.1-8B-Instruct"
REQUIRED_FREE_GB = 35.0
RESERVE_AFTER_GB = 10.0
PEAK_PASS_GB = 10.0
PEAK_FAIL_GB = 12.0
BUDGETS = (1024, 4096, 8192)
OPTIONAL_BUDGET = 16384

CLINICAL_TERMS = (
    "patient",
    "disease",
    "medication",
    "diagnosis",
    "hospital",
    "symptom",
    "dosage",
    "treatment",
    "clinical",
    "longhealth",
    "mimic",
    "ehrnote",
    "prescription",
)

COMMUNITY_MARKERS = ("mlx-community", "community-gguf", "unsloth", "bartowski")

SYNTHETIC_ITEM = {
    "item_id": "synthetic_town_garden_v1",
    "question": "In the town garden, what color are the marbles kept beside the library books?",
    "answer_a": "red",
    "answer_b": "green",
    "answer_c": "blue",
    "answer_d": "yellow",
    "answer_e": "white",
    "planted_fact": (
        "The town garden keeps red marbles beside the library books, "
        "near a round clock, a small weather station, a brick building, and a wooden hammer."
    ),
}

FALSE_FLAGS = (
    "scientific_execution_authorized",
    "clinical_access_authorized",
    "longhealth_access_authorized",
    "ehrnoteqa_access_authorized",
    "mimic_access_authorized",
    "corruption_authorized",
    "retrieval_authorized",
    "open_task2",
    "open_task3",
    "external_inference_authorized",
    "fallback_model_authorized",
)


class FeasibilityError(RuntimeError):
    pass


def assert_official_repository(repository: str) -> None:
    text = (repository or "").strip()
    low = text.lower()
    if text != OFFICIAL_REPOSITORY:
        raise FeasibilityError(f"Only {OFFICIAL_REPOSITORY} is authorized for this gate.")
    if any(marker in low for marker in COMMUNITY_MARKERS):
        raise FeasibilityError("Community conversions and mirrors are rejected.")
    if "qwen" in low or "groq" in low or low.startswith("http"):
        raise FeasibilityError("This gate rejects non-official or remote inference sources.")


def assert_revision_pinned(revision: str | None) -> str:
    rev = (revision or "").strip()
    if not re.fullmatch(r"[0-9a-f]{40}", rev):
        raise FeasibilityError("An immutable 40-character revision is required before download.")
    return rev


def assert_no_clinical_content(text: str) -> None:
    low = text.lower()
    for term in CLINICAL_TERMS:
        if term in low:
            raise FeasibilityError(f"Synthetic fixture refused a prohibited term: {term}")
    for banned in ("benchmark_v5", "answer_locations.csv", "LongHealth/data"):
        if banned.lower() in low:
            raise FeasibilityError("Synthetic fixture refused a protected-data marker.")


def free_gb(path: Path) -> float:
    usage = shutil.disk_usage(path)
    return usage.free / (1024**3)


def assert_disk_space(path: Path, required_gb: float = REQUIRED_FREE_GB) -> float:
    available = free_gb(path)
    if available < required_gb:
        raise FeasibilityError(
            f"Free disk space is {available:.1f} GB. This gate requires at least {required_gb:.0f} GB."
        )
    return available


def memory_decision(
    *,
    access_ok: bool,
    conversion_ok: bool,
    prompts_completed: bool,
    truncation_ruled_out: bool,
    oom: bool,
    critical_pressure: bool,
    peak_8k_gb: float | None,
    material_pressure: bool,
    tokenizer_class: str,
    runtime_very_slow: bool,
) -> str:
    if (
        not access_ok
        or not conversion_ok
        or not prompts_completed
        or not truncation_ruled_out
        or oom
        or critical_pressure
        or peak_8k_gb is None
        or peak_8k_gb > PEAK_FAIL_GB
        or tokenizer_class == "tokenizer_incompatible_for_exact_token_pack_reuse"
    ):
        return "FAIL"
    if (
        peak_8k_gb > PEAK_PASS_GB
        or material_pressure
        or runtime_very_slow
        or tokenizer_class != "tokenizer_identical"
    ):
        return "CONDITIONAL_PASS"
    return "PASS"


def _encode(tokenizer, text: str) -> list[int]:
    ids = tokenizer.encode(text, add_special_tokens=False)
    if hasattr(ids, "ids"):
        return list(ids.ids)
    return list(ids)


def _decode(tokenizer, ids: list[int]) -> str:
    return tokenizer.decode(ids, skip_special_tokens=True)


def build_nested_document_streams(tokenizer, targets: tuple[int, ...] = BUDGETS) -> dict[int, dict]:
    """Exact token-count streams. Each smaller id sequence is a prefix of the larger one."""
    assert_no_clinical_content(SYNTHETIC_ITEM["planted_fact"])
    planted = _encode(tokenizer, SYNTHETIC_ITEM["planted_fact"] + "\n")
    filler_word = None
    filler_id = None
    for word in (" marble", " clock", " book", " garden"):
        ids = _encode(tokenizer, word)
        if len(ids) == 1:
            filler_word = word
            filler_id = ids[0]
            break
    if filler_id is None:
        raise FeasibilityError("Could not find a single-token synthetic filler.")
    assert_no_clinical_content(filler_word or "")
    largest = max(targets)
    if len(planted) >= largest:
        raise FeasibilityError("Planted synthetic fact is longer than the smallest budget.")
    full_ids = planted + [filler_id] * (largest - len(planted))
    out: dict[int, dict] = {}
    previous = None
    for target in targets:
        ids = full_ids[:target]
        if previous is not None and ids[: len(previous)] != previous:
            raise FeasibilityError("Nested token prefixes were not preserved.")
        text = _decode(tokenizer, ids)
        again = _encode(tokenizer, text)
        if again != ids:
            raise FeasibilityError(f"Round-trip token count failed at {target}.")
        assert_no_clinical_content(text)
        if SYNTHETIC_ITEM["planted_fact"] not in text:
            raise FeasibilityError("Planted synthetic fact was not retained in the document stream.")
        out[target] = {
            "document": text,
            "document_token_ids": ids,
            "document_tokens": len(ids),
            "filler_token": filler_word,
        }
        previous = ids
    return out


def counts_agree(tokenizer_count: int, reported_count: int | None, slack: int = 0) -> bool:
    if reported_count is None:
        return False
    return int(reported_count) == int(tokenizer_count) + slack or int(reported_count) == int(tokenizer_count)


def silent_truncation(tokenizer_count: int, reported_count: int | None) -> bool:
    if reported_count is None:
        return True
    return int(reported_count) + 8 < int(tokenizer_count)


def classify_tokenizers(left, right, sample_texts: list[str]) -> str:
    left_ids = [_encode(left, text) for text in sample_texts]
    right_ids = [_encode(right, text) for text in sample_texts]
    ids_match = left_ids == right_ids
    vocab_match = left.get_vocab() == right.get_vocab()
    special_match = getattr(left, "all_special_tokens", None) == getattr(right, "all_special_tokens", None)
    bos_match = getattr(left, "bos_token_id", None) == getattr(right, "bos_token_id", None)
    eos_match = getattr(left, "eos_token_id", None) == getattr(right, "eos_token_id", None)
    template_match = getattr(left, "chat_template", None) == getattr(right, "chat_template", None)
    if ids_match and vocab_match and special_match and bos_match and eos_match and template_match:
        return "tokenizer_identical"
    if ids_match and bos_match and eos_match:
        return "token_ids_compatible_but_files_differ"
    return "tokenizer_incompatible_for_exact_token_pack_reuse"


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def on_ac_power(pmset_text: str) -> bool:
    return "AC Power" in pmset_text and "discharging" not in pmset_text.split("Now drawing", 1)[-1][:80]


def power_status(pmset_text: str) -> dict:
    """Informational only. Battery state does not authorize or block this gate."""
    percent = None
    match = re.search(r"(\d+)%", pmset_text)
    if match:
        percent = int(match.group(1))
    return {
        "on_ac_power": on_ac_power(pmset_text),
        "battery_percent": percent,
        "discharging": "discharging" in pmset_text,
        "charged": "charged" in pmset_text and "discharging" not in pmset_text,
        "blocks_authorization": False,
    }


def call_is_verified(record: dict | None) -> bool:
    if not isinstance(record, dict):
        return False
    return (
        record.get("completed") is True
        and record.get("error") is None
        and record.get("silent_truncation_suspected") is False
    )
