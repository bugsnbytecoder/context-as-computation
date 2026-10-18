"""Stage E1 development runner for the frozen EHRNoteQA context-amount protocol.

This module prepares development items, checkpoints generations, and summarizes
counts. It refuses confirmation items. It does not change the scientific design.
"""

from __future__ import annotations

import hashlib
import json
import os
import random
import time
from pathlib import Path
from typing import Any, Callable

from cac.ehrnoteqa_context_protocol import (
    REQUESTED_CONFIRMATION,
    REQUESTED_DEVELOPMENT,
    SEED,
    interpret_pair,
    TIMING_CONDITIONS,
    AuthorizationError,
    ProtocolError,
    chronological_order,
    document_stream,
    membership_hash,
    prefix_ids,
    primary_eligible,
    select_timing_subset,
    stream_hash,
)
from cac.parse import parse_letter
from cac.prompts import DOC_SEPARATOR
from cac.synthetic_explanation import atomic_json
from cac.template_fairness import FROZEN_DATE_STRING, canonical_message, render_native

SCOPE = "ehrnoteqa_stage_e1_development_192_only"
CLOSED_STATUS = "ehrnoteqa_stage_e1_complete_execution_closed"
PROTOCOL_SHA256 = "afddefb8f4a149db3d05e4db485ddf8b027c2feab6196543e891da913ddf2211"
CONFIG_SHA256 = "fa3b07bc536b8135e4a973fd466426e6e277fda3a50e6bf349749e30c0a3b14f"
MAPPING_SHA256 = "5eeeddf359f3886ee1e8b07ff15da406e7310a52b35fbec1b7e87ff9a1b7d5f9"
DEVELOPMENT_MEMBERSHIP_SHA256 = "45685901772d64a23f591077b629a4d1aecdab2fd310395971043c464e95e963"
CONFIRMATION_MEMBERSHIP_SHA256 = "075aadf0ca26abdbe15b4087f4941f5a880e7e2472f25533abb785c38f4df8b0"
EXPECTED_DEVELOPMENT = {
    "level1|1": 52,
    "level1|2": 53,
    "level2|1": 29,
    "level2|2": 29,
    "level2|3": 29,
}
CONTEXT_LIMIT = 131072
MAX_NEW_TOKENS = 64
MODEL_ORDER = ("llama31_8b", "llama32_3b", "llama32_1b")
LENGTH_STRATA = (
    ("full_at_most_2048", 0, 2048),
    ("full_2049_to_4095", 2049, 4095),
    ("full_at_least_4096", 4096, 10**9),
)
GenerateFn = Callable[[list[int]], dict[str, Any]]


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def item_hash(internal_key: str) -> str:
    return sha256_text(f"ehrnoteqa_stage_e1|{internal_key}")


def question_hash(question: str, choices: dict[str, str]) -> str:
    payload = json.dumps({"choices": choices, "question": question}, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return sha256_text(payload)


E2_SCOPE = "ehrnoteqa_stage_e2_confirmation_770_only"
E2_CLOSED = "ehrnoteqa_stage_e2_complete_execution_closed"


def assert_stage_e2_open(config: dict) -> None:
    if config.get("authorized_scope") != E2_SCOPE or config.get("authorized_by") != "Nirman Khadka":
        raise AuthorizationError("stage E2 is not authorized")
    if config.get("stage_e2_authorized") is not True or config.get("stage_e1_authorized") is True:
        raise AuthorizationError("stage E2 is not authorized")
    if config.get("external_network_authorized") is True or config.get("external_inference") is True or config.get("retrieval_authorized") is True:
        raise AuthorizationError("external access is not authorized")
    if config.get("confirmation_access") is not True:
        raise AuthorizationError("confirmation access is not authorized")


def assert_stage_e1_open(config: dict) -> None:
    if config.get("authorized_scope") != SCOPE or config.get("authorized_by") != "Nirman Khadka":
        raise AuthorizationError("stage E1 is not authorized")
    if config.get("stage_e1_authorized") is not True:
        raise AuthorizationError("stage E1 is not authorized")
    blocked = (
        "stage_e2_authorized",
        "confirmation_access_authorized",
        "confirmation_access",
        "external_network_authorized",
        "external_inference",
        "retrieval_authorized",
    )
    if any(config.get(flag) is True for flag in blocked):
        raise AuthorizationError("confirmation access is not authorized")


def assert_confirmation_keys(keys: list[str], confirmation: set[str], development: set[str]) -> None:
    if any(key in development for key in keys):
        raise AuthorizationError("development item encountered")
    if any(key not in confirmation for key in keys):
        raise AuthorizationError("item is outside the confirmation split")
    if development & confirmation:
        raise AuthorizationError("split overlap")


def assert_development_keys(keys: list[str], development: set[str], confirmation: set[str]) -> None:
    if any(key in confirmation for key in keys):
        raise AuthorizationError("confirmation item encountered")
    if any(key not in development for key in keys):
        raise AuthorizationError("item is outside the development split")
    if development & confirmation:
        raise AuthorizationError("split overlap")


def development_records(mapping: dict) -> tuple[list[dict], set[str], set[str]]:
    items = mapping["items"]
    development = [row for row in items if row.get("assignment") == "development"]
    confirmation = [row for row in items if row.get("assignment") == "confirmation"]
    if membership_hash(development) != DEVELOPMENT_MEMBERSHIP_SHA256:
        raise ProtocolError("development split identity does not match")
    if membership_hash(confirmation) != CONFIRMATION_MEMBERSHIP_SHA256:
        raise ProtocolError("confirmation split identity does not match")
    dev_keys = {row["internal_key"] for row in development}
    conf_keys = {row["internal_key"] for row in confirmation}
    assert_development_keys(list(dev_keys), dev_keys, conf_keys)
    counts: dict[str, int] = {}
    for row in development:
        counts[row["stratum"]] = counts.get(row["stratum"], 0) + 1
    if counts != EXPECTED_DEVELOPMENT or len(development) != 192 or len(confirmation) != 770:
        raise ProtocolError("development population does not match the frozen counts")
    return development, dev_keys, conf_keys


def encode_text(tokenizer, text: str) -> list[int]:
    encoded = tokenizer.encode(text, add_special_tokens=False)
    return [int(token) for token in list(encoded)]


def prompt_token_ids(tokenizer, document_ids: list[int], document_text: str, question: str, choices: dict[str, str]) -> list[int]:
    message = canonical_message(document=document_text, question=question, choices=choices)
    rendered = render_native(tokenizer, message)
    if rendered.count(document_text) != 1:
        raise ProtocolError("document text is not present once")
    if "26 Jul 2024" not in rendered or "2026" in rendered:
        raise ProtocolError("template date is not pinned")
    if FROZEN_DATE_STRING != "26 Jul 2024":
        raise ProtocolError("template date is not pinned")
    start = rendered.index(document_text)
    left = encode_text(tokenizer, rendered[:start])
    right = encode_text(tokenizer, rendered[start + len(document_text) :])
    prompt_ids = left + list(document_ids) + right
    if document_ids != prompt_ids[len(left) : len(left) + len(document_ids)]:
        raise ProtocolError("document tokens are not an exact span")
    if len(prompt_ids) > CONTEXT_LIMIT:
        raise ProtocolError("prompt exceeds the context limit")
    return prompt_ids


def condition_plan(document_ids: list[int], conditions: tuple[str, ...]) -> dict[str, dict[str, Any]]:
    plan = {}
    for name in conditions:
        prefix = prefix_ids(document_ids, name)
        if prefix != document_ids[: len(prefix)]:
            raise ProtocolError("condition is not a prefix of the full stream")
        plan[name] = {
            "effective_document_tokens": len(prefix),
            "stream_sha256": stream_hash(prefix),
            "ids": prefix,
        }
    return plan


def generation_key(model_id: str, document_ids: list[int], question_sha: str) -> str:
    payload = f"{model_id}|{stream_hash(document_ids)}|{question_sha}|{FROZEN_DATE_STRING}|greedy|64"
    return sha256_text(payload)


def checkpoint_name(model_id: str, item_sha: str, requested: str) -> str:
    return f"{model_id}__{item_sha}__{requested}.json"


def read_checkpoint(path: Path) -> dict | None:
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def write_success_once(path: Path, payload: dict) -> dict:
    existing = read_checkpoint(path)
    if existing and existing.get("technical_status") == "success":
        return existing
    atomic_json(path, payload)
    return payload


def _success_row(
    *,
    model_id: str,
    item_sha: str,
    stratum: str,
    requested: str,
    effective: int,
    stream_sha: str,
    prompt_sha: str,
    question_sha: str,
    full_tokens: int,
    parsed: str | None,
    parser_status: str,
    correct: bool,
    generation: dict,
    attempts: int,
    reused: bool,
    prompt_tokens: int,
) -> dict:
    return {
        "model_id": model_id,
        "item_sha256": item_sha,
        "stratum": stratum,
        "requested": requested,
        "effective_document_tokens": effective,
        "full_document_tokens": full_tokens,
        "stream_sha256": stream_sha,
        "prompt_sha256": prompt_sha,
        "question_sha256": question_sha,
        "parser_status": parser_status,
        "parsed_letter": parsed,
        "correct": correct,
        "generation_tokens": generation.get("generation_tokens"),
        "capped": bool(generation.get("capped")),
        "technical_status": "success",
        "attempts": attempts,
        "truncation": False,
        "prompt_tokens": prompt_tokens,
        "reused": reused,
        "kv_cache_reused": False,
        "protocol_sha256": PROTOCOL_SHA256,
        "config_sha256": CONFIG_SHA256,
        "raw_output": generation.get("raw_output"),
        "ttft_s": generation.get("ttft_s"),
        "end_to_end_s": generation.get("end_to_end_s"),
        "prompt_tps": generation.get("prompt_tps"),
        "generation_tps": generation.get("generation_tps"),
        "peak_metal_memory_gb": generation.get("peak_metal_memory_gb"),
        "finish_reason": generation.get("finish_reason"),
    }


def execute_matrix(
    items: list[dict],
    *,
    model_id: str,
    conditions: tuple[str, ...],
    checkpoint_dir: Path,
    generate_fn: GenerateFn,
    development_keys: set[str],
    confirmation_keys: set[str],
    progress_path: Path,
    error_path: Path,
    started: float,
    decode_prefix: Callable[[list[int]], str],
    tokenizer,
    max_attempts: int = 3,
    split_role: str = "development",
) -> dict[str, int]:
    identities = [row["internal_key"] for row in items]
    if split_role == "confirmation":
        assert_confirmation_keys(identities, confirmation_keys, development_keys)
    elif split_role == "development":
        assert_development_keys(identities, development_keys, confirmation_keys)
    else:
        raise AuthorizationError("split role is not authorized")
    checkpoint_dir.mkdir(parents=True, exist_ok=True)
    completed = 0
    unique = 0
    reused = 0
    total = len(items) * len(conditions)
    for item in items:
        if item.get("construction_status") != "ok":
            for requested in conditions:
                path = checkpoint_dir / checkpoint_name(model_id, item["item_sha256"], requested)
                if read_checkpoint(path) and read_checkpoint(path).get("technical_status") == "success":
                    completed += 1
                    continue
                write_success_once(
                    path,
                    {
                        "model_id": model_id,
                        "item_sha256": item["item_sha256"],
                        "stratum": item["stratum"],
                        "requested": requested,
                        "effective_document_tokens": None,
                        "full_document_tokens": item.get("full_document_tokens"),
                        "technical_status": "construction_failure",
                        "correct": False,
                        "parser_status": "invalid",
                        "parsed_letter": None,
                        "attempts": 0,
                        "truncation": False,
                        "reused": False,
                        "capped": False,
                        "protocol_sha256": PROTOCOL_SHA256,
                    },
                )
                completed += 1
            _write_progress(progress_path, model_id, "construction", completed, total - completed, started)
            continue
        groups: dict[str, list[str]] = {}
        plans = condition_plan(item["document_ids"], conditions)
        for requested, plan in plans.items():
            groups.setdefault(generation_key(model_id, plan["ids"], item["question_sha256"]), []).append(requested)
        for key, requested_names in groups.items():
            pending = []
            for requested in requested_names:
                path = checkpoint_dir / checkpoint_name(model_id, item["item_sha256"], requested)
                existing = read_checkpoint(path)
                if existing and existing.get("technical_status") in {"success", "construction_failure"}:
                    completed += 1
                    if existing.get("reused"):
                        reused += 1
                elif existing and existing.get("technical_status") == "technical_failure" and int(existing.get("attempts") or 0) >= max_attempts:
                    completed += 1
                else:
                    pending.append(requested)
            if not pending:
                continue
            source = plans[pending[0]]
            donor = None
            for requested in requested_names:
                existing = read_checkpoint(checkpoint_dir / checkpoint_name(model_id, item["item_sha256"], requested))
                if existing and existing.get("technical_status") == "success" and "raw_output" in existing:
                    donor = existing
                    break
            try:
                text = decode_prefix(source["ids"])
                if encode_text(tokenizer, text) != source["ids"]:
                    raise ProtocolError("document prefix does not round-trip")
                prompt_ids = prompt_token_ids(tokenizer, source["ids"], text, item["question"], item["choices"])
            except AuthorizationError:
                raise
            except Exception as exc:  # noqa: BLE001
                _record_failure(checkpoint_dir, error_path, item, model_id, pending, type(exc).__name__, max_attempts)
                completed += len(pending)
                continue
            if len(prompt_ids) > CONTEXT_LIMIT:
                _record_failure(checkpoint_dir, error_path, item, model_id, pending, "ContextLimit", max_attempts, truncation=False)
                completed += len(pending)
                continue
            if donor is not None:
                generation = {
                    "raw_output": donor.get("raw_output"),
                    "generation_tokens": donor.get("generation_tokens"),
                    "capped": donor.get("capped"),
                    "ttft_s": donor.get("ttft_s"),
                    "end_to_end_s": donor.get("end_to_end_s"),
                    "prompt_tps": donor.get("prompt_tps"),
                    "generation_tps": donor.get("generation_tps"),
                    "peak_metal_memory_gb": donor.get("peak_metal_memory_gb"),
                    "finish_reason": donor.get("finish_reason"),
                    "attempts": donor.get("attempts") or 1,
                    "technical_status": "success",
                }
            else:
                generation = _generate_with_retries(generate_fn, prompt_ids, error_path, key, max_attempts)
            prompt_sha = sha256_text(",".join(map(str, prompt_ids)))
            letter, parser_status = parse_letter(generation.get("raw_output") if generation else None)
            correct = parser_status == "valid" and letter == item["answer"]
            attempts = int(generation.get("attempts") or max_attempts) if generation else max_attempts
            status = "success" if generation and generation.get("technical_status", "success") == "success" else "technical_failure"
            for index, requested in enumerate(pending):
                plan = plans[requested]
                path = checkpoint_dir / checkpoint_name(model_id, item["item_sha256"], requested)
                if status != "success":
                    atomic_json(
                        path,
                        {
                            "model_id": model_id,
                            "item_sha256": item["item_sha256"],
                            "stratum": item["stratum"],
                            "requested": requested,
                            "effective_document_tokens": plan["effective_document_tokens"],
                            "full_document_tokens": item["full_document_tokens"],
                            "stream_sha256": plan["stream_sha256"],
                            "technical_status": "technical_failure",
                            "correct": False,
                            "parser_status": "invalid",
                            "parsed_letter": None,
                            "attempts": attempts,
                            "truncation": False,
                            "reused": False,
                            "capped": False,
                            "protocol_sha256": PROTOCOL_SHA256,
                        },
                    )
                else:
                    write_success_once(
                        path,
                        _success_row(
                            model_id=model_id,
                            item_sha=item["item_sha256"],
                            stratum=item["stratum"],
                            requested=requested,
                            effective=plan["effective_document_tokens"],
                            stream_sha=plan["stream_sha256"],
                            prompt_sha=prompt_sha,
                            question_sha=item["question_sha256"],
                            full_tokens=item["full_document_tokens"],
                            parsed=letter,
                            parser_status=parser_status,
                            correct=correct,
                            generation=generation,
                            attempts=attempts,
                            reused=index > 0 or donor is not None,
                            prompt_tokens=len(prompt_ids),
                        ),
                    )
                completed += 1
                if index > 0 or donor is not None:
                    reused += 1
            if status == "success" and donor is None:
                unique += 1
            _write_progress(progress_path, model_id, ",".join(pending), completed, total - completed, started)
    return {"completed": completed, "unique_new": unique, "reused_labels": reused, "requested": total}


def _generate_with_retries(generate_fn: GenerateFn, prompt_ids: list[int], error_path: Path, key: str, max_attempts: int) -> dict | None:
    last_error = "TechnicalFailure"
    for attempt in range(1, max_attempts + 1):
        try:
            result = generate_fn(prompt_ids)
            result["attempts"] = attempt
            result["technical_status"] = "success"
            return result
        except (AuthorizationError, ProtocolError):
            raise
        except Exception as exc:  # noqa: BLE001
            last_error = type(exc).__name__
            _append_error(error_path, {"model_condition": key[:12], "error_type": last_error, "attempt": attempt})
    return None


def _record_failure(checkpoint_dir: Path, error_path: Path, item: dict, model_id: str, requested_names: list[str], error_type: str, attempts: int, truncation: bool = False) -> None:
    _append_error(error_path, {"model_condition": model_id, "error_type": error_type, "attempt": attempts})
    for requested in requested_names:
        path = checkpoint_dir / checkpoint_name(model_id, item["item_sha256"], requested)
        existing = read_checkpoint(path)
        if existing and existing.get("technical_status") == "success":
            continue
        atomic_json(
            path,
            {
                "model_id": model_id,
                "item_sha256": item["item_sha256"],
                "stratum": item["stratum"],
                "requested": requested,
                "technical_status": "technical_failure",
                "correct": False,
                "parser_status": "invalid",
                "parsed_letter": None,
                "attempts": attempts,
                "truncation": truncation,
                "reused": False,
                "capped": False,
                "full_document_tokens": item.get("full_document_tokens"),
                "protocol_sha256": PROTOCOL_SHA256,
            },
        )


def _write_progress(path: Path, model_id: str, condition: str, completed: int, remaining: int, started: float) -> None:
    elapsed = time.perf_counter() - started
    rate = completed / elapsed if elapsed and completed else 0.0
    eta = (remaining / rate) if rate else None
    payload = {
        "model": model_id,
        "requested_condition": condition,
        "completed": completed,
        "remaining": remaining,
        "elapsed_s": round(elapsed, 1),
        "eta_s": None if eta is None else round(eta, 1),
    }
    atomic_json(path, payload)
    print(
        f"E1 model={payload['model']} condition={payload['requested_condition']} completed={payload['completed']} remaining={payload['remaining']} elapsed_s={payload['elapsed_s']} eta_s={payload['eta_s']}",
        flush=True,
    )


def _append_error(path: Path, row: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    forbidden = ("question", "choice", "note", "patient", "answer", "prompt", "output")
    if any(any(word in str(value).lower() for word in forbidden) for value in row.values()):
        row = {"error_type": "redacted"}
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(row, sort_keys=True) + "\n")


def load_development_questions(path: Path, development: set[str], confirmation: set[str]) -> dict[str, dict]:
    kept: dict[str, dict] = {}
    with path.open(encoding="utf-8") as handle:
        for line in handle:
            if not line.strip():
                continue
            raw = json.loads(line)
            key = str(raw.get("patient_id"))
            if key in confirmation or key not in development:
                del raw
                continue
            assert_development_keys([key], development, confirmation)
            choices = {letter: str(raw[f"choice_{letter}"]) for letter in "ABCDE"}
            kept[key] = {
                "question": str(raw["question"]),
                "choices": choices,
                "answer": str(raw["answer"]).strip().upper(),
                "num_notes": int(raw["num_notes"]),
            }
            del raw
    if len(kept) != len(development):
        raise ProtocolError("development question count does not match the split")
    return kept


def load_confirmation_questions(path: Path, confirmation: set[str], development: set[str]) -> dict[str, dict]:
    kept: dict[str, dict] = {}
    with path.open(encoding="utf-8") as handle:
        for line in handle:
            if not line.strip():
                continue
            raw = json.loads(line)
            key = str(raw.get("patient_id"))
            if key in development or key not in confirmation:
                del raw
                continue
            assert_confirmation_keys([key], confirmation, development)
            choices = {letter: str(raw[f"choice_{letter}"]) for letter in "ABCDE"}
            kept[key] = {
                "question": str(raw["question"]),
                "choices": choices,
                "answer": str(raw["answer"]).strip().upper(),
                "num_notes": int(raw["num_notes"]),
            }
            del raw
    if len(kept) != len(confirmation):
        raise ProtocolError("confirmation question count does not match the split")
    return kept


def load_development_notes(discharge_path: Path, questions: dict[str, dict]) -> dict[str, list[dict]]:
    if discharge_path.name != "discharge.csv.gz" or "radiology" in discharge_path.parts or "discharge_detail" in discharge_path.name:
        raise AuthorizationError("only the discharge-note table may be linked")
    import csv
    import gzip

    wanted = set(questions)
    grouped: dict[str, list[dict]] = {key: [] for key in wanted}
    with gzip.open(discharge_path, "rt", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        expected = ("note_id", "subject_id", "hadm_id", "note_type", "note_seq", "charttime", "storetime", "text")
        if tuple(reader.fieldnames or ()) != expected:
            raise ProtocolError("discharge table schema is not the expected note table")
        for row in reader:
            subject = str(row.get("subject_id") or "")
            if subject not in wanted:
                continue
            if row.get("note_type") != "DS":
                continue
            grouped[subject].append(
                {
                    "note_seq": row.get("note_seq"),
                    "charttime": row.get("charttime"),
                    "text": row.get("text") or "",
                }
            )
    prepared: dict[str, list[dict]] = {}
    for key, question in questions.items():
        notes = grouped.get(key, [])
        if len(notes) != question["num_notes"] or any(not str(note["text"]).strip() for note in notes):
            prepared[key] = []
            continue
        try:
            ordered = chronological_order(notes)
        except ProtocolError:
            prepared[key] = []
            continue
        prepared[key] = ordered
    return prepared


def build_items(
    development: list[dict],
    questions: dict[str, dict],
    notes: dict[str, list[dict]],
    tokenizers: dict[str, Any],
    *,
    rejected_keys: set[str] | None = None,
) -> list[dict]:
    reference_name = next(iter(tokenizers))
    items = []
    allowed = {item["internal_key"] for item in development}
    for row in development:
        key = row["internal_key"]
        if rejected_keys is None:
            assert_development_keys([key], allowed, set())
        else:
            assert_confirmation_keys([key], allowed, rejected_keys)
        question = questions[key]
        ordered = notes.get(key) or []
        base = {
            "internal_key": key,
            "item_sha256": item_hash(key),
            "stratum": row["stratum"],
            "assignment": row.get("assignment"),
            "question": question["question"],
            "choices": question["choices"],
            "answer": question["answer"],
            "question_sha256": question_hash(question["question"], question["choices"]),
        }
        if len(ordered) != question["num_notes"]:
            items.append({**base, "construction_status": "construction_failure", "full_document_tokens": None, "document_ids": []})
            continue
        started = time.perf_counter()
        text = document_stream([note["text"] for note in ordered])
        if DOC_SEPARATOR not in text and len(ordered) > 1:
            raise ProtocolError("document separator is missing")
        reference_ids = encode_text(tokenizers[reference_name], text)
        for name, tokenizer in tokenizers.items():
            other = encode_text(tokenizer, text)
            if other != reference_ids:
                raise ProtocolError("document token ids differ across the pinned tokenizers")
            prefix_text = tokenizer.decode(reference_ids[: min(8, len(reference_ids))])
            if encode_text(tokenizer, prefix_text) != reference_ids[: min(8, len(reference_ids))]:
                raise ProtocolError("document prefix does not round-trip")
        items.append(
            {
                **base,
                "construction_status": "ok",
                "full_document_tokens": len(reference_ids),
                "document_ids": reference_ids,
                "construction_seconds": time.perf_counter() - started,
                "document_text": text,
            }
        )
    return items


def freeze_timing_subset(items: list[dict]) -> list[dict]:
    rows = []
    for item in items:
        if item["construction_status"] != "ok":
            continue
        rows.append(
            {
                "assignment": "development",
                "stratum": item["stratum"],
                "internal_key": item["internal_key"],
                "full_document_tokens": item["full_document_tokens"],
            }
        )
    chosen = select_timing_subset(rows)
    if len(chosen) != 18:
        raise ProtocolError("timing subset is not the frozen size")
    return chosen


def length_stratum(full_tokens: int | None) -> str:
    if full_tokens is None:
        return "unknown"
    for name, low, high in LENGTH_STRATA:
        if low <= full_tokens <= high:
            return name
    return "unknown"


def _percentile(values: list[float], q: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    index = min(len(ordered) - 1, max(0, int(round((len(ordered) - 1) * q))))
    return ordered[index]


def paired_contrast(rows: list[dict], model_id: str, left: str, right: str, *, changed_only: bool) -> dict:
    by_item: dict[str, dict[str, dict]] = {}
    for row in rows:
        if row.get("model_id") != model_id:
            continue
        if row.get("requested") not in {left, right}:
            continue
        by_item.setdefault(row["item_sha256"], {})[row["requested"]] = row
    paired = []
    for item_rows in by_item.values():
        if left not in item_rows or right not in item_rows:
            continue
        a = item_rows[left]
        b = item_rows[right]
        if changed_only and a.get("effective_document_tokens") == b.get("effective_document_tokens"):
            continue
        paired.append((a, b))
    successes_left = [bool(row[0].get("correct")) for row in paired]
    successes_right = [bool(row[1].get("correct")) for row in paired]
    n = len(paired)
    if n == 0:
        return {"n": 0, "difference": None}
    difference = (sum(successes_left) / n) - (sum(successes_right) / n)
    rng = random.Random(SEED)
    draws = []
    for _ in range(10_000):
        picks = [rng.randrange(n) for _ in range(n)]
        draws.append((sum(successes_left[i] for i in picks) / n) - (sum(successes_right[i] for i in picks) / n))
    draws.sort()
    correct_to_incorrect = sum(1 for a, b in zip(successes_left, successes_right) if a and not b)
    incorrect_to_correct = sum(1 for a, b in zip(successes_left, successes_right) if b and not a)
    stable_correct = sum(1 for a, b in zip(successes_left, successes_right) if a and b)
    stable_unsuccessful = sum(1 for a, b in zip(successes_left, successes_right) if not a and not b)
    invalid_changes = sum(
        1
        for left_row, right_row in paired
        if left_row.get("parser_status") != right_row.get("parser_status")
    )
    discordant = correct_to_incorrect + incorrect_to_correct
    p_value = _mcnemar_p(min(correct_to_incorrect, incorrect_to_correct), discordant)
    return {
        "n": n,
        "left": left,
        "right": right,
        "correct_left": sum(successes_left),
        "correct_right": sum(successes_right),
        "difference": difference,
        "ci95": _ci(draws),
        "correct_to_incorrect": correct_to_incorrect,
        "incorrect_to_correct": incorrect_to_correct,
        "stable_correct": stable_correct,
        "stable_unsuccessful": stable_unsuccessful,
        "invalid_status_changes": invalid_changes,
        "mcnemar_p": p_value,
        "changed_context_only": changed_only,
    }


def _ci(draws: list[float]) -> dict[str, float]:
    last = len(draws) - 1
    return {"low": draws[int(0.025 * last)], "high": draws[int(0.975 * last)]}


def _mcnemar_p(smaller: int, discordant: int) -> float:
    import math

    if discordant <= 0:
        return 1.0

    def log_probability(count: int) -> float:
        return math.lgamma(discordant + 1) - math.lgamma(count + 1) - math.lgamma(discordant - count + 1) - discordant * math.log(2)

    logs = [log_probability(count) for count in range(smaller + 1)]
    peak = max(logs)
    tail = math.exp(peak) * sum(math.exp(value - peak) for value in logs)
    return min(1.0, 2.0 * tail)


def holm_alphas(named: list[tuple[str, float]], *, family_alpha: float = 0.05) -> dict[str, float]:
    """Step-down critical levels for a prespecified Holm family.

    The smallest raw p-value uses family_alpha / m. The next uses family_alpha / (m - 1).
    """
    ordered = sorted(named, key=lambda item: (item[1], item[0]))
    count = len(ordered)
    return {name: family_alpha / (count - index) for index, (name, _value) in enumerate(ordered)}


def _interval_at(draws: list[float], alpha: float) -> dict[str, float]:
    last = len(draws) - 1
    return {"low": draws[int((alpha / 2) * last)], "high": draws[int((1 - alpha / 2) * last)]}


def confirmation_decision(rows: list[dict]) -> dict:
    """Lock the frozen confirmation contrast before any development comparison."""
    if tuple(REQUESTED_CONFIRMATION) != ("P_2048", "P_full"):
        raise ProtocolError("confirmation conditions changed")
    contrasts = {
        model_id: paired_contrast(rows, model_id, "P_full", "P_2048", changed_only=True)
        for model_id in MODEL_ORDER
    }
    family = [
        ("llama32_3b_full_minus_2048", contrasts["llama32_3b"].get("mcnemar_p")),
        ("llama31_8b_full_minus_2048", contrasts["llama31_8b"].get("mcnemar_p")),
    ]
    if any(value is None for _name, value in family):
        return {"decision": "unavailable", "contrasts": contrasts}
    alphas = holm_alphas([(name, float(value)) for name, value in family])
    corrected = {}
    for model_id, label in (("llama32_3b", "llama32_3b_full_minus_2048"), ("llama31_8b", "llama31_8b_full_minus_2048")):
        draws = _contrast_draws(rows, model_id)
        corrected[model_id] = {**_interval_at(draws, alphas[label]), "holm_alpha": alphas[label]}
    decision = interpret_pair(
        float(contrasts["llama32_3b"]["difference"]),
        corrected["llama32_3b"]["low"],
        corrected["llama32_3b"]["high"],
        float(contrasts["llama31_8b"]["difference"]),
        corrected["llama31_8b"]["low"],
        corrected["llama31_8b"]["high"],
    )
    reported = {}
    for model_id, contrast in contrasts.items():
        reported[model_id] = {
            "n": contrast["n"],
            "difference": contrast["difference"],
            "ci95": contrast["ci95"],
            "holm_corrected_interval": corrected.get(model_id),
            "incorrect_to_correct": contrast.get("correct_to_incorrect"),
            "correct_to_incorrect": contrast.get("incorrect_to_correct"),
            "stable_correct": contrast.get("stable_correct"),
            "stable_unsuccessful": contrast.get("stable_unsuccessful"),
            "invalid_status_changes": contrast.get("invalid_status_changes"),
            "mcnemar_p": contrast.get("mcnemar_p"),
            "correct_full": contrast.get("correct_left"),
            "correct_2048": contrast.get("correct_right"),
        }
    return {
        "estimand": "accuracy(P_full) - accuracy(P_2048)",
        "eligible_rule": "full_document_tokens > 2048",
        "decision": decision,
        "holm": holm([(name, float(value)) for name, value in family]),
        "models": reported,
        "interaction_8b_minus_3b": interaction_contrast(rows),
        "margin": 0.05,
        "confirmatory_rule_applied": True,
    }


def _contrast_draws(rows: list[dict], model_id: str) -> list[float]:
    contrast_rows = [row for row in rows if row.get("model_id") == model_id and row.get("requested") in {"P_full", "P_2048"}]
    by_item: dict[str, dict[str, dict]] = {}
    for row in contrast_rows:
        by_item.setdefault(row["item_sha256"], {})[row["requested"]] = row
    paired = []
    for item_rows in by_item.values():
        if "P_full" not in item_rows or "P_2048" not in item_rows:
            continue
        if item_rows["P_full"].get("effective_document_tokens") == item_rows["P_2048"].get("effective_document_tokens"):
            continue
        paired.append((bool(item_rows["P_full"].get("correct")), bool(item_rows["P_2048"].get("correct"))))
    n = len(paired)
    if n == 0:
        return [0.0]
    left = [1.0 if item[0] else 0.0 for item in paired]
    right = [1.0 if item[1] else 0.0 for item in paired]
    rng = random.Random(SEED)
    draws = []
    for _ in range(10_000):
        picks = [rng.randrange(n) for _ in range(n)]
        draws.append((sum(left[i] for i in picks) / n) - (sum(right[i] for i in picks) / n))
    draws.sort()
    return draws


def holm(named: list[tuple[str, float]]) -> list[dict]:
    ordered = sorted(named, key=lambda item: (item[1], item[0]))
    running = 0.0
    rows = []
    count = len(ordered)
    for index, (name, value) in enumerate(ordered):
        adjusted = min(1.0, (count - index) * value)
        running = max(running, adjusted)
        rows.append({"contrast": name, "p_raw": value, "p_holm": running})
    return rows


def interaction_contrast(rows: list[dict]) -> dict:
    by_model: dict[str, dict[str, dict[str, dict]]] = {}
    for row in rows:
        if row.get("requested") not in {"P_full", "P_2048"}:
            continue
        if not primary_eligible(int(row.get("full_document_tokens") or 0)):
            continue
        by_model.setdefault(row["model_id"], {}).setdefault(row["item_sha256"], {})[row["requested"]] = row
    left = by_model.get("llama31_8b", {})
    right = by_model.get("llama32_3b", {})
    shared = sorted(set(left) & set(right))
    values = []
    for key in shared:
        if "P_full" not in left[key] or "P_2048" not in left[key] or "P_full" not in right[key] or "P_2048" not in right[key]:
            continue
        effect_8b = int(bool(left[key]["P_full"].get("correct"))) - int(bool(left[key]["P_2048"].get("correct")))
        effect_3b = int(bool(right[key]["P_full"].get("correct"))) - int(bool(right[key]["P_2048"].get("correct")))
        values.append(effect_8b - effect_3b)
    n = len(values)
    if n == 0:
        return {"n": 0, "difference": None}
    observed = sum(values) / n
    rng = random.Random(SEED)
    draws = []
    for _ in range(10_000):
        picks = [values[rng.randrange(n)] for _ in range(n)]
        draws.append(sum(picks) / n)
    draws.sort()
    return {"n": n, "difference": observed, "ci95": _ci(draws)}


def summarize_accuracy(rows: list[dict]) -> dict:
    by_model: dict[str, dict] = {}
    for model_id in MODEL_ORDER:
        conditions = {}
        model_rows = [row for row in rows if row.get("model_id") == model_id]
        for condition in REQUESTED_DEVELOPMENT:
            selected = [row for row in model_rows if row.get("requested") == condition]
            lengths = [int(row["effective_document_tokens"]) for row in selected if isinstance(row.get("effective_document_tokens"), int)]
            conditions[condition] = {
                "correct": sum(1 for row in selected if row.get("correct")),
                "total": len(selected),
                "accuracy": None if not selected else sum(1 for row in selected if row.get("correct")) / len(selected),
                "valid": sum(1 for row in selected if row.get("parser_status") == "valid"),
                "invalid": sum(1 for row in selected if row.get("parser_status") != "valid"),
                "technical_failures": sum(1 for row in selected if row.get("technical_status") != "success"),
                "capped": sum(1 for row in selected if row.get("capped")),
                "reused": sum(1 for row in selected if row.get("reused")),
                "unique_prompts": len({row.get("prompt_sha256") for row in selected if row.get("prompt_sha256")}),
                "effective_document_tokens": {
                    "n": len(lengths),
                    "min": min(lengths) if lengths else None,
                    "median": _percentile(lengths, 0.5),
                    "mean": None if not lengths else sum(lengths) / len(lengths),
                    "max": max(lengths) if lengths else None,
                },
            }
        contrasts = {
            "512_to_1024": paired_contrast(model_rows, model_id, "P_1024", "P_512", changed_only=True),
            "1024_to_2048": paired_contrast(model_rows, model_id, "P_2048", "P_1024", changed_only=True),
            "2048_to_4096": paired_contrast(model_rows, model_id, "P_4096", "P_2048", changed_only=True),
            "4096_to_full": paired_contrast(model_rows, model_id, "P_full", "P_4096", changed_only=True),
            "full_minus_2048": paired_contrast(model_rows, model_id, "P_full", "P_2048", changed_only=True),
        }
        by_model[model_id] = {"conditions": conditions, "contrasts": contrasts}
    family = []
    for model_id, label in (("llama32_3b", "llama32_3b_full_minus_2048"), ("llama31_8b", "llama31_8b_full_minus_2048")):
        p_value = by_model[model_id]["contrasts"]["full_minus_2048"].get("mcnemar_p")
        if p_value is not None:
            family.append((label, p_value))
    subgroups = _subgroups(rows)
    return {
        "models": by_model,
        "holm_primary_family": holm(family),
        "interaction_8b_minus_3b": interaction_contrast(rows),
        "subgroups": subgroups,
        "confirmatory_rule": "reserved_for_stage_e2",
        "stage_e2_population_changed": False,
    }


def _subgroups(rows: list[dict]) -> dict:
    def bucket(row: dict) -> list[str]:
        stratum = str(row.get("stratum") or "")
        level = "level1" if stratum.startswith("level1") else "level2" if stratum.startswith("level2") else "other"
        note_count = stratum.split("|")[-1]
        multi = "one_note" if note_count == "1" else "multi_note"
        return [level, multi, f"notes_{note_count}", length_stratum(row.get("full_document_tokens"))]

    grouped: dict[str, dict[str, dict[str, list]]] = {}
    for row in rows:
        for name in bucket(row):
            grouped.setdefault(name, {}).setdefault(row["model_id"], {}).setdefault(row["requested"], []).append(bool(row.get("correct")))
    summary = {}
    for name, models in grouped.items():
        summary[name] = {}
        for model_id, conditions in models.items():
            summary[name][model_id] = {
                condition: {
                    "correct": sum(values),
                    "total": len(values),
                    "accuracy": None if not values else sum(values) / len(values),
                }
                for condition, values in conditions.items()
            }
    return summary


def summarize_timing(rows: list[dict]) -> dict:
    measured = [row for row in rows if row.get("role") == "measured"]
    summary: dict[str, dict] = {}
    for row in measured:
        slot = summary.setdefault(row["model_id"], {}).setdefault(row["requested"], [])
        slot.append(row)
    rendered = {}
    for model_id, conditions in summary.items():
        rendered[model_id] = {}
        for condition, group in conditions.items():
            def mean(field: str) -> float | None:
                values = [float(item[field]) for item in group if isinstance(item.get(field), (int, float))]
                return None if not values else sum(values) / len(values)

            rendered[model_id][condition] = {
                "measured_repetitions": len(group),
                "ttft_s_mean": mean("ttft_s"),
                "end_to_end_s_mean": mean("end_to_end_s"),
                "prompt_tps_mean": mean("prompt_tps"),
                "generation_tps_mean": mean("generation_tps"),
                "peak_metal_memory_gb_mean": mean("peak_metal_memory_gb"),
                "construction_s_mean": mean("construction_seconds"),
                "kv_cache_reused": any(bool(item.get("kv_cache_reused")) for item in group),
            }
    return {"warmup_excluded": True, "models": rendered}


def public_accuracy_row(row: dict) -> dict:
    hidden = {"raw_output", "internal_key", "question", "choices", "answer", "document_text", "document_ids"}
    return {key: value for key, value in row.items() if key not in hidden}


def execute_timing(
    items: list[dict],
    *,
    model_id: str,
    checkpoint_dir: Path,
    generate_fn: GenerateFn,
    development_keys: set[str],
    confirmation_keys: set[str],
    progress_path: Path,
    error_path: Path,
    started: float,
    decode_prefix: Callable[[list[int]], str],
    tokenizer,
) -> dict[str, int]:
    assert_development_keys([row["internal_key"] for row in items], development_keys, confirmation_keys)
    checkpoint_dir.mkdir(parents=True, exist_ok=True)
    roles = (("warmup", 1), ("warmup", 2), ("measured", 1), ("measured", 2), ("measured", 3))
    total = len(items) * len(TIMING_CONDITIONS) * len(roles)
    completed = 0
    for item in items:
        plans = condition_plan(item["document_ids"], TIMING_CONDITIONS) if item.get("construction_status") == "ok" else {}
        for requested in TIMING_CONDITIONS:
            for role, repeat in roles:
                path = checkpoint_dir / f"{model_id}__{item['item_sha256']}__{requested}__{role}{repeat}.json"
                existing = read_checkpoint(path)
                if existing and existing.get("technical_status") in {"success", "technical_failure", "construction_failure"}:
                    completed += 1
                    continue
                if item.get("construction_status") != "ok":
                    atomic_json(path, {"model_id": model_id, "requested": requested, "role": role, "repeat": repeat, "technical_status": "construction_failure", "kv_cache_reused": False})
                    completed += 1
                    continue
                plan = plans[requested]
                text = decode_prefix(plan["ids"])
                prompt_ids = prompt_token_ids(tokenizer, plan["ids"], text, item["question"], item["choices"])
                generation = _generate_with_retries(generate_fn, prompt_ids, error_path, item["item_sha256"], 3)
                payload = {
                    "model_id": model_id,
                    "item_sha256": item["item_sha256"],
                    "requested": requested,
                    "role": role,
                    "repeat": repeat,
                    "effective_document_tokens": plan["effective_document_tokens"],
                    "construction_seconds": item.get("construction_seconds"),
                    "kv_cache_reused": False,
                    "technical_status": "success" if generation else "technical_failure",
                    "truncation": False,
                }
                if generation:
                    payload.update(
                        {
                            "ttft_s": generation.get("ttft_s"),
                            "end_to_end_s": generation.get("end_to_end_s"),
                            "prompt_tps": generation.get("prompt_tps"),
                            "generation_tps": generation.get("generation_tps"),
                            "peak_metal_memory_gb": generation.get("peak_metal_memory_gb"),
                            "generation_tokens": generation.get("generation_tokens"),
                            "capped": generation.get("capped"),
                            "prompt_tokens": len(prompt_ids),
                        }
                    )
                atomic_json(path, payload)
                completed += 1
                _write_progress(progress_path, model_id, requested, completed, total - completed, started)
    return {"completed": completed, "requested": total}


def assert_free_disk(path: Path, minimum_bytes: int = 15 * 1024**3) -> None:
    usage = os.statvfs(path)
    free = usage.f_bavail * usage.f_frsize
    if free < minimum_bytes:
        raise ProtocolError("free disk is below the safety margin")


def unload_model(model) -> None:
    import gc

    del model
    gc.collect()
    try:
        import mlx.core as mx

        mx.metal.clear_cache()
    except Exception:
        return
