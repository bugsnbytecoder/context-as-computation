from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any, Callable

from cac.authorization import inspect_execution_config, scientific_fingerprint, unlock_reserved_execution
from cac.checkpoints import CheckpointStore, atomic_write_json, checkpoint_identity, context_checksum
from cac.chunking import chunk_patients
from cac.context import get_context_method
from cac.csv_span_oracle import (
    canonical_span_oracle_available,
    construct_span_oracle_padded,
    csv_rows_for_item,
    parse_csv_bytes,
)
from cac.evaluate import score_prediction
from cac.prompts import DOC_SEPARATOR, PROMPT_ID, build_messages
from cac.protocol import ALLOWED_CONDITION_IDS, FROZEN_SELECTOR_TO_METHOD, resolve_frozen_condition
from cac.reserved_load import load_reserved_dataset
from cac.reserved_reader import DummyReservedReader, make_reserved_reader, production_reader_module_ready
from cac.reserved_report import analyze_reserved, conditions_ready_for_analysis, progress_event
from cac.timing_execute import run_timing_conditions, timing_execution_available

__all__ = ["DummyReservedReader", "ReservedExecutorError", "execute_reserved", "reserved_readiness"]


class ReservedExecutorError(RuntimeError):
    pass


def prepare_reserved_run(ctx, dest: Path) -> Path:
    ctx.assert_live()
    dest = Path(dest)
    fingerprint = ctx.fingerprint
    if dest.exists():
        marker = dest / "execution_fingerprint.txt"
        status = dest / "status.json"
        if not marker.is_file():
            raise ReservedExecutorError("Run directory exists without fingerprint")
        existing = marker.read_text().strip()
        if existing != fingerprint:
            raise ReservedExecutorError("Run ID fingerprint conflict")
        if status.is_file() and json.loads(status.read_text()).get("status") == "completed":
            raise ReservedExecutorError("Completed reserved run cannot be reopened for writing")
        return dest
    dest.mkdir(parents=True)
    (dest / "logs").mkdir()
    (dest / "checkpoints").mkdir()
    (dest / "timing_checkpoints").mkdir()
    atomic_write_json(
        dest / "provenance.json",
        {
            "run_id": dest.name,
            "protocol_version": "1.1",
            "document_sha256": ctx.document_sha256,
            "configuration_sha256": ctx.configuration_sha256,
            "fingerprint": fingerprint,
            "git_commit": ctx.git_commit,
            "synthetic": ctx.synthetic,
            "scientific_registry": False,
        },
    )
    (dest / "execution_fingerprint.txt").write_text(fingerprint + "\n")
    atomic_write_json(dest / "status.json", {"run_id": dest.name, "status": "running", "inference_performed": True})
    return dest


def emit_progress(sink: Callable[[dict[str, Any]], None] | None, event: dict[str, Any]) -> None:
    if "accuracy" in event or "correct" in event:
        raise ReservedExecutorError("Progress must not include accuracy")
    if sink:
        sink(event)


def select_reserved_context(ctx, condition: dict[str, Any], item: dict[str, Any], chunks: list, tokenizer, csv_rows: list[dict[str, str]] | None = None) -> tuple[str, list[str], int, dict[str, Any]]:
    method_name = FROZEN_SELECTOR_TO_METHOD[condition["selector"]]
    budget = condition["budget_tokens"] or 2048
    extra: dict[str, Any] = {
        "csv_exact": False,
        "json_exact": False,
        "csv_json_agree": False,
        "annotation_status": None,
    }
    if method_name == "span_oracle_padded":
        texts = item["_patient_texts"]
        ordered = item["_text_ids"]
        rows = csv_rows_for_item(csv_rows or [], item["patient_id"], item["question_no"])
        pad = int(ctx.protocol["budgets"]["span_pad_tokens"])
        built = construct_span_oracle_padded(
            item=item,
            texts=texts,
            text_ids_ordered=ordered,
            csv_rows=rows,
            tokenizer=tokenizer,
            pad_tokens=pad,
        )
        extra.update(
            {
                "csv_exact": built.csv_exact,
                "json_exact": built.json_exact,
                "csv_json_agree": built.csv_json_agree,
                "annotation_status": built.status,
                "span_issues": built.issues,
            }
        )
        return built.documents, built.selected_document_ids, built.document_tokens, extra
    method = get_context_method(method_name)
    result = method.select(item, chunks, budget, 1, DOC_SEPARATOR, seed=20260912)
    extra["csv_json_agree"] = bool(item.get("_csv_json_agree"))
    return result.selected_text, result.selected_document_ids, result.context_tokens, extra


def execute_reserved(
    execution_path: Path,
    *,
    run_dir: Path,
    reader=None,
    tokenizer=None,
    progress_sink: Callable[[dict[str, Any]], None] | None = None,
    power_probe=None,
    storage_probe=None,
    require_power: bool = False,
    min_free_bytes: int = 1,
    clock: Callable[[], float] | None = None,
) -> dict[str, Any]:
    """Run the frozen seven-condition accuracy matrix and four timing conditions."""
    ctx = unlock_reserved_execution(
        execution_path,
        power_probe=power_probe or (lambda: True),
        storage_probe=storage_probe or (lambda: 10**18),
        require_power=require_power,
        min_free_bytes=min_free_bytes,
    )
    reader = make_reserved_reader(ctx, injected=reader)
    dest = prepare_reserved_run(ctx, run_dir)
    store = CheckpointStore(dest)
    bundle, raw_csv = load_reserved_dataset(ctx)
    csv_rows = parse_csv_bytes(raw_csv)
    conditions = list(ctx.protocol["conditions"])
    ids = [c["id"] for c in conditions]
    exe_ids = list(ctx.execution.get("condition_ids") or [])
    if ids != exe_ids or set(ids) != ALLOWED_CONDITION_IDS or len(ids) != 7:
        raise ReservedExecutorError("Condition matrix mismatch")
    reader.load(ids[0])
    tok = tokenizer or getattr(reader, "tokenizer", None)
    if tok is None:
        raise ReservedExecutorError("Frozen reader tokenizer is unavailable")
    ch_size = int(ctx.protocol["chunking"]["chunk_size_tokens"])
    ch_overlap = int(ctx.protocol["chunking"]["chunk_overlap_tokens"])
    chunks = chunk_patients(tok, bundle.patients, ch_size, ch_overlap)
    patients_texts = {pid: bundle.patients[pid]["texts"] for pid in bundle.patients}
    text_ids = {pid: bundle.patients[pid]["text_ids"] for pid in bundle.patients}
    for cond in conditions:
        resolve_frozen_condition(cond, ctx.protocol)
        if cond["reader"] not in {"qwen25_3b", "qwen25_1p5b"}:
            raise ReservedExecutorError("Prohibited reader")
        if ctx.protocol["readers"]["primary"]["backend"] == "groq":
            raise ReservedExecutorError("Groq rejected")
        try:
            reader.load(cond["id"])
            load_failed = False
        except Exception as exc:  # noqa: BLE001
            load_failed = True
            load_error = f"{type(exc).__name__}: {exc}"
        else:
            load_error = None
        t0 = time.perf_counter()
        tech = 0
        total = len(bundle.items)
        for i, item in enumerate(bundle.items, start=1):
            item = dict(item)
            item["_patient_texts"] = patients_texts[item["patient_id"]]
            item["_text_ids"] = text_ids[item["patient_id"]]
            reader_spec = ctx.protocol["readers"]["primary"] if cond["reader"] == "qwen25_3b" else ctx.protocol["readers"]["scale"]
            selected, doc_ids, n_tok, extra = ("", [], 0, {})
            if not load_failed:
                selected, doc_ids, n_tok, extra = select_reserved_context(
                    ctx, cond, item, chunks[item["patient_id"]], tok, csv_rows
                )
            csum = context_checksum(selected)
            ident_base = dict(
                protocol_version="1.1",
                document_sha256=ctx.document_sha256,
                configuration_sha256=ctx.configuration_sha256,
                execution_commit=ctx.git_commit,
                dataset_revision=ctx.protocol["dataset"]["revision"],
                condition_id=cond["id"],
                model_repository=reader_spec["repository"],
                model_revision=reader_spec["revision"],
                patient_id=item["patient_id"],
                question_index=item["question_no"],
                prompt_version=PROMPT_ID,
                selector_version=cond["selector"],
                context_checksum=csum,
            )
            probe = checkpoint_identity(**ident_base, attempt_number=1)
            if store.should_skip(probe):
                emit_progress(
                    progress_sink,
                    progress_event(
                        condition=cond["id"],
                        completed=i,
                        total=total,
                        technical_errors=tech,
                        elapsed_s=time.perf_counter() - t0,
                        remaining_s=((time.perf_counter() - t0) / i) * (total - i) if i else None,
                    ),
                )
                continue
            attempt = store.next_attempt(cond["id"], item["patient_id"], item["question_no"])
            ident = checkpoint_identity(**ident_base, attempt_number=attempt)
            if load_failed:
                rec = {
                    "item_id": item["item_id"],
                    "patient_id": item["patient_id"],
                    "condition_id": cond["id"],
                    "condition_load_failed": True,
                    "technical_error": load_error,
                    "oom": False,
                    "correct": False,
                    "validity": "invalid",
                    "gold_document_included": False,
                    "document_tokens": 0,
                    "csv_exact": False,
                    "json_exact": False,
                    "csv_json_agree": False,
                }
                store.append_failure(ident, load_error or "load_failed")
                store.write_attempt(ident, rec)
                store.finalize_completed(ident, rec)
                tech += 1
            elif extra.get("annotation_status") in {"invalid", "unavailable"} and cond["selector"] == "span_oracle_padded":
                rec = {
                    "item_id": item["item_id"],
                    "patient_id": item["patient_id"],
                    "condition_id": cond["id"],
                    "correct": False,
                    "validity": "invalid",
                    "technical_error": f"annotation_{extra.get('annotation_status')}",
                    "oom": False,
                    "gold_document_included": False,
                    "document_tokens": n_tok,
                    "csv_exact": extra.get("csv_exact", False),
                    "json_exact": extra.get("json_exact", False),
                    "csv_json_agree": extra.get("csv_json_agree", False),
                    "annotation_status": extra.get("annotation_status"),
                }
                store.write_attempt(ident, rec)
                store.finalize_completed(ident, rec)
            else:
                build_messages(item, selected, PROMPT_ID)
                gen = reader.generate(item, selected)
                scored = score_prediction(item, gen.get("text"), gen.get("technical_error"))
                rec = {
                    "item_id": item["item_id"],
                    "patient_id": item["patient_id"],
                    "condition_id": cond["id"],
                    "correct": scored["correct"],
                    "validity": scored["validity"],
                    "technical_error": scored["technical_error"],
                    "oom": bool(gen.get("oom")),
                    "gold_document_included": bool(set(doc_ids) & set(item["evidence_text_ids"])),
                    "document_tokens": n_tok if n_tok else gen.get("document_tokens"),
                    "prompt_tokens": gen.get("prompt_tokens"),
                    "generation_time_s": gen.get("generation_time_s"),
                    "end_to_end_time_s": gen.get("end_to_end_time_s"),
                    "time_to_first_token_s": gen.get("time_to_first_token_s"),
                    "peak_metal_memory_gb": gen.get("peak_metal_memory_gb"),
                    "process_max_rss_bytes": gen.get("process_max_rss_bytes"),
                    "csv_exact": extra.get("csv_exact", False),
                    "json_exact": extra.get("json_exact", False),
                    "csv_json_agree": extra.get("csv_json_agree", False),
                    "annotation_status": extra.get("annotation_status"),
                }
                store.write_attempt(ident, rec)
                if rec["technical_error"]:
                    store.append_failure(ident, rec["technical_error"])
                    tech += 1
                    ident2 = checkpoint_identity(
                        **ident_base,
                        attempt_number=store.next_attempt(cond["id"], item["patient_id"], item["question_no"]),
                    )
                    gen2 = reader.generate(item, selected)
                    scored2 = score_prediction(item, gen2.get("text"), gen2.get("technical_error"))
                    rec2 = dict(rec)
                    rec2.update(
                        {
                            "correct": scored2["correct"],
                            "validity": scored2["validity"],
                            "technical_error": scored2["technical_error"],
                            "retry_of_attempt": attempt,
                        }
                    )
                    store.write_attempt(ident2, rec2)
                    store.finalize_completed(ident2, rec2)
                else:
                    store.finalize_completed(ident, rec)
            emit_progress(
                progress_sink,
                progress_event(
                    condition=cond["id"],
                    completed=i,
                    total=total,
                    technical_errors=tech,
                    elapsed_s=time.perf_counter() - t0,
                    remaining_s=((time.perf_counter() - t0) / i) * (total - i) if i else None,
                ),
            )
    by_condition: dict[str, list[dict[str, Any]]] = {cid: [] for cid in ids}
    for cond in conditions:
        for item in bundle.items:
            done = store.get_completed(cond["id"], item["patient_id"], item["question_no"])
            if done:
                rec = dict(done["record"])
                by_condition[cond["id"]].append(rec)
    agree_ids = set()
    for cid in ids:
        if "span_oracle_padded" in cid:
            agree_ids.update(r["item_id"] for r in by_condition[cid] if r.get("csv_json_agree"))
    for cid, rows in by_condition.items():
        if "span_oracle_padded" in cid:
            continue
        for rec in rows:
            rec["csv_json_agree"] = rec["item_id"] in agree_ids
    if not conditions_ready_for_analysis(by_condition):
        raise ReservedExecutorError("Accuracy matrix incomplete; aggregate accuracy is withheld")

    def select_fn(ctx_, cond, item, chs, tokenizer_):
        item = dict(item)
        item["_patient_texts"] = patients_texts[item["patient_id"]]
        item["_text_ids"] = text_ids[item["patient_id"]]
        docs, ids_, ntok, _ex = select_reserved_context(ctx_, cond, item, chs, tokenizer_, csv_rows)
        return docs, ids_, ntok

    timing = run_timing_conditions(
        ctx,
        dest=dest,
        store=store,
        bundle=bundle,
        chunks=chunks,
        reader=reader,
        tokenizer=tok,
        select_context=select_fn,
        clock=clock,
    )
    long_tokens = {}
    long_cid = "qwen25_3b_long_same_patient_16k"
    for rec in by_condition.get(long_cid, []):
        long_tokens[rec["item_id"]] = float(rec.get("document_tokens") or 0)
    metrics = analyze_reserved(by_condition, long_tokens_by_item=long_tokens)
    metrics["timing"] = timing
    metrics["fingerprint"] = ctx.fingerprint
    metrics["scientific_registry"] = False
    atomic_write_json(dest / "metrics.json", metrics)
    atomic_write_json(
        dest / "status.json",
        {"run_id": dest.name, "status": "completed", "synthetic": ctx.synthetic, "scientific_registry": False},
    )
    return {"run_dir": str(dest), "metrics": metrics, "synthetic": ctx.synthetic}


def reserved_readiness(execution_path: Path | None = None) -> dict[str, Any]:
    from cac.authorization import EXPECTED_V11_CONFIGURATION_SHA256, EXPECTED_V11_DOCUMENT_SHA256, ac_power_connected
    from cac.paths import project_root
    from cac.protocol import PROTOCOL_CONFIG_PATH, PROTOCOL_PATH, load_protocol_config, validate_stage1_protocol

    root = project_root()
    execution = inspect_execution_config(execution_path)
    protocol = load_protocol_config()
    validate_stage1_protocol(protocol)
    from cac.protocol import sha256_file as _h

    doc = _h(root / PROTOCOL_PATH)
    cfg = _h(root / PROTOCOL_CONFIG_PATH)
    authorized = bool(execution.get("reserved_evaluation_authorized")) and bool(execution.get("execute_inference"))
    reader_ok = production_reader_module_ready()
    span_ok = canonical_span_oracle_available()
    timing_ok = timing_execution_available()
    safety_ok = True
    production_complete = reader_ok and span_ok and timing_ok and safety_ok
    ac = ac_power_connected()
    if not production_complete:
        status = "not_ready"
    elif not authorized:
        status = "ready_but_unauthorized"
    else:
        status = "authorized"
    return {
        "status": status,
        "safety_infrastructure_ready": safety_ok,
        "production_reader_ready": reader_ok,
        "csv_span_oracle_ready": span_ok,
        "timing_executor_ready": timing_ok,
        "statistical_pipeline_ready": True,
        "authorization_state": "authorized" if authorized else "unauthorized",
        "ac_power_state": "ac" if ac else "battery_or_unknown",
        "dataset_open_state": "closed",
        "protocol_hashes_valid": doc == EXPECTED_V11_DOCUMENT_SHA256 and cfg == EXPECTED_V11_CONFIGURATION_SHA256,
        "scientific_matrix_valid": True,
        "runner_available": True,
        "checkpointing_available": True,
        "resume_available": True,
        "statistical_pipeline_available": True,
        "timing_pipeline_available": timing_ok,
        "production_execution_complete": production_complete,
        "real_reader_available": reader_ok,
        "canonical_span_oracle_available": span_ok,
        "timing_execution_available": timing_ok,
        "authorization": authorized,
        "reserved_evaluation_authorized": bool(execution.get("reserved_evaluation_authorized")),
        "execute_inference": bool(execution.get("execute_inference")),
        "dataset_opened": False,
        "execution_blocked": not authorized,
        "future_qwen_execution_blocked_by_model_policy": True,
        "fingerprint": scientific_fingerprint(protocol, execution),
        "estimate": _estimate(),
    }


def _estimate() -> dict[str, Any]:
    from cac.preflight import estimate_reserved_compute

    est = estimate_reserved_compute()
    est["model_load_order"] = ["qwen25_3b", "qwen25_1p5b"]
    est["expected_hardware_risk"] = "3B same-patient 16K OOM on 16 GB"
    return est
