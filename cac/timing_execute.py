from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any, Callable

from cac.authorization import ReservedExecutionContext
from cac.checkpoints import CheckpointError, CheckpointStore, atomic_write_json, checkpoint_identity, context_checksum
from cac.protocol import MANDATORY_TIMED_CONDITIONS
from cac.reserved_reader import reader_name_for_condition
from cac.timing_schedule import (
    MEASURED_REPEATS,
    ONE_P5B_TIMED,
    THREE_B_TIMED,
    TIMING_QUESTION_INDEX,
    WARMUPS,
    balanced_3b_timing_order,
    timing_manifest,
)

SKY_WARMUP_ITEM = {
    "item_id": "warmup_sky_q00",
    "patient_id": "warmup_nonclinical",
    "question_no": 0,
    "question": "On a clear day, what color is the sky typically described as?",
    "answer_a": "blue",
    "answer_b": "green",
    "answer_c": "purple",
    "answer_d": "orange",
    "answer_e": "black",
    "correct_text": "blue",
    "evidence_text_ids": [],
}
SKY_WARMUP_DOCUMENTS = "The sky is blue."


def timing_execution_available() -> bool:
    return True


def _timing_completed_path(root: Path, condition_id: str, patient_id: str, repeat_k: int) -> Path:
    return root / "timing_checkpoints" / condition_id / f"{patient_id}_r{int(repeat_k):02d}" / "completed.json"


def _warmup_completed_path(root: Path, model_name: str, k: int) -> Path:
    return root / "timing_checkpoints" / "warmups" / model_name / f"warmup_{int(k):02d}.json"


def _write_timing_completed(path: Path, payload: dict[str, Any]) -> None:
    if path.is_file():
        existing = json.loads(path.read_text())
        if existing.get("status") == "completed":
            if existing == payload:
                return
            raise CheckpointError("Refusing to overwrite a completed timing record")
    atomic_write_json(path, payload)


def _reader_spec(ctx: ReservedExecutionContext, condition_id: str) -> dict[str, str]:
    name = reader_name_for_condition(condition_id)
    key = "primary" if name == "qwen25_3b" else "scale"
    return ctx.protocol["readers"][key]


def _item_q0(bundle, patient_id: str) -> dict[str, Any]:
    for item in bundle.items:
        if item["patient_id"] == patient_id and int(item["question_no"]) == TIMING_QUESTION_INDEX:
            return item
    raise RuntimeError(f"Missing frozen timing question index 0 for {patient_id}")


def _condition_row(ctx: ReservedExecutionContext, condition_id: str) -> dict[str, Any]:
    for row in ctx.protocol["conditions"]:
        if row["id"] == condition_id:
            return row
    raise RuntimeError(f"Unknown timing condition {condition_id}")


def run_timing_conditions(
    ctx: ReservedExecutionContext,
    *,
    dest: Path,
    store: CheckpointStore,
    bundle,
    chunks: dict[str, list],
    reader,
    tokenizer,
    select_context: Callable,
    clock: Callable[[], float] | None = None,
    warmup_item: dict[str, Any] | None = None,
    warmup_documents: str | None = None,
) -> dict[str, Any]:
    """Execute warm-ups and measured repeats. This is not a schedule-only writer."""
    ctx.assert_live()
    now = clock or time.perf_counter
    if tuple(MANDATORY_TIMED_CONDITIONS) != THREE_B_TIMED + (ONE_P5B_TIMED,):
        raise RuntimeError("Timed condition tuple drifted from protocol")
    patient_ids = sorted(bundle.patients)
    manifest = timing_manifest(patient_ids)
    orders = balanced_3b_timing_order(patient_ids)
    warm_item = warmup_item or SKY_WARMUP_ITEM
    warm_docs = warmup_documents if warmup_documents is not None else SKY_WARMUP_DOCUMENTS
    measured: list[dict[str, Any]] = []
    model_loads: dict[str, float] = {}
    actual_calls = 0

    def ensure_model(condition_id: str) -> None:
        name = reader_name_for_condition(condition_id)
        if getattr(reader, "loaded", None) != name:
            t0 = now()
            reader.load(condition_id)
            elapsed = getattr(reader, "last_load_s", None)
            model_loads[name] = float(elapsed if elapsed is not None else (now() - t0))

    def run_warmups(model_condition: str) -> None:
        name = reader_name_for_condition(model_condition)
        ensure_model(model_condition)
        for k in range(1, WARMUPS + 1):
            path = _warmup_completed_path(dest, name, k)
            if path.is_file() and json.loads(path.read_text()).get("status") == "completed":
                continue
            t0 = now()
            gen = reader.generate(warm_item, warm_docs)
            rec = {
                "status": "completed",
                "warmup_index": k,
                "model": name,
                "excluded_from_measured": True,
                "generation_time_s": gen.get("generation_time_s"),
                "end_to_end_time_s": now() - t0,
                "oom": bool(gen.get("oom")),
                "technical_error": gen.get("technical_error"),
            }
            _write_timing_completed(path, rec)
            nonlocal_calls()

    call_box = {"n": 0}

    def nonlocal_calls() -> None:
        call_box["n"] += 1

    def measure_one(condition_id: str, patient_id: str, repeat_k: int, selected: str, selection_s: float, csum: str) -> None:
        path = _timing_completed_path(dest, condition_id, patient_id, repeat_k)
        if path.is_file():
            existing = json.loads(path.read_text())
            if existing.get("status") == "completed":
                measured.append(existing)
                return
        spec = _reader_spec(ctx, condition_id)
        cond = _condition_row(ctx, condition_id)
        item = dict(_item_q0(bundle, patient_id))
        ident = checkpoint_identity(
            protocol_version="1.1",
            document_sha256=ctx.document_sha256,
            configuration_sha256=ctx.configuration_sha256,
            execution_commit=ctx.git_commit,
            dataset_revision=ctx.protocol["dataset"]["revision"],
            condition_id=f"timing::{condition_id}",
            model_repository=spec["repository"],
            model_revision=spec["revision"],
            patient_id=patient_id,
            question_index=TIMING_QUESTION_INDEX,
            prompt_version=ctx.protocol["prompt_template_version"],
            selector_version=cond["selector"],
            context_checksum=csum,
            attempt_number=repeat_k,
        )
        t0 = now()
        gen = reader.generate(item, selected)
        elapsed = now() - t0
        call_box["n"] += 1
        rec = {
            "status": "completed",
            "identity": ident,
            "condition_id": condition_id,
            "patient_id": patient_id,
            "question_index": TIMING_QUESTION_INDEX,
            "repeat_k": repeat_k,
            "warmup": False,
            "context_checksum": csum,
            "selection_time_s": selection_s,
            "model_load_time_s": model_loads.get(reader_name_for_condition(condition_id)),
            "time_to_first_token_s": gen.get("time_to_first_token_s"),
            "generation_time_s": gen.get("generation_time_s"),
            "end_to_end_time_s": gen.get("end_to_end_time_s", elapsed),
            "peak_metal_memory_gb": gen.get("peak_metal_memory_gb"),
            "process_max_rss_bytes": gen.get("process_max_rss_bytes"),
            "prompt_tokens": gen.get("prompt_tokens"),
            "document_tokens": gen.get("document_tokens"),
            "oom": bool(gen.get("oom")),
            "technical_error": gen.get("technical_error"),
            "energy_claimed": False,
        }
        if rec["oom"] or rec["technical_error"]:
            store.append_failure(ident, rec["technical_error"] or "timing_failure")
        _write_timing_completed(path, rec)
        measured.append(rec)

    run_warmups(THREE_B_TIMED[0])
    selections: dict[tuple[str, str], tuple[str, float, str]] = {}
    for pid in patient_ids:
        for cid in orders[pid]:
            key = (cid, pid)
            if key not in selections:
                cond = _condition_row(ctx, cid)
                item = dict(_item_q0(bundle, pid))
                item["_patient_texts"] = bundle.patients[pid]["texts"]
                t0 = now()
                selected, _doc_ids, _n = select_context(ctx, cond, item, chunks[pid], tokenizer)
                selections[key] = (selected, now() - t0, context_checksum(selected))
            selected, sel_s, csum = selections[key]
            ensure_model(cid)
            for rep in range(1, MEASURED_REPEATS + 1):
                measure_one(cid, pid, rep, selected, sel_s, csum)
    reader.unload()
    run_warmups(ONE_P5B_TIMED)
    ensure_model(ONE_P5B_TIMED)
    for pid in patient_ids:
        key = (ONE_P5B_TIMED, pid)
        if key not in selections:
            cond = _condition_row(ctx, ONE_P5B_TIMED)
            item = dict(_item_q0(bundle, pid))
            item["_patient_texts"] = bundle.patients[pid]["texts"]
            t0 = now()
            selected, _doc_ids, _n = select_context(ctx, cond, item, chunks[pid], tokenizer)
            selections[key] = (selected, now() - t0, context_checksum(selected))
        selected, sel_s, csum = selections[key]
        for rep in range(1, MEASURED_REPEATS + 1):
            measure_one(ONE_P5B_TIMED, pid, rep, selected, sel_s, csum)
    reader.unload()
    actual_calls = call_box["n"]
    n_patients = len(patient_ids)
    expected_measured = n_patients * 4 * MEASURED_REPEATS
    completed_measured = [m for m in measured if m.get("status") == "completed"]
    return {
        "manifest": manifest,
        "model_load_s": model_loads,
        "measured": completed_measured,
        "n_measured_records": len(completed_measured),
        "expected_measured_records": expected_measured,
        "actual_generate_calls_this_invocation": actual_calls,
        "warmups_excluded": WARMUPS,
        "measured_repeats": MEASURED_REPEATS,
        "question_index": TIMING_QUESTION_INDEX,
        "balanced_3b_order_by_patient": orders,
        "energy_claimed": False,
        "schedule_only": False,
    }
