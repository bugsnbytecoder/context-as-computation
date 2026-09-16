from __future__ import annotations

import os
import random
import shutil
import subprocess
import time
from pathlib import Path
from typing import Any, Callable

from cac.checkpoints import CheckpointStore, atomic_write_json, checkpoint_identity
from cac.chunking import chunk_patients
from cac.context_budget_protocol import (
    FROZEN_BUDGETS,
    PRIMARY_READER_REPO,
    PRIMARY_READER_REVISION,
    ContextBudgetProtocolError,
    assert_aggregates_hidden_until_complete,
    assert_stage_b_allowed,
    expected_hashes,
    sha256_file,
    validate_execution_file,
)
from cac.evaluate import score_prediction
from cac.model_policy import assert_weight_load_allowed
from cac.nested_bm25 import (
    assert_exact_nesting,
    encode_document,
    pack_nested_budgets,
)
from cac.paths import project_root
from cac.prompts import DOC_SEPARATOR, LLAMA_PROMPT_ID, build_messages
from cac.stage_a_runner import (
    EXPECTED_ARTIFACT_REL,
    collapse_plan,
    count_tokens,
    generate_llama,
    load_pinned_mlx,
    prompt_sha256,
    verify_local_artifacts,
    verify_protocol_hashes,
)
from cac.stage_b_analysis import analyze_stage_b
from cac.stage_b_complexity import freeze_complexity_labels
from cac.stage_b_load import (
    DATASET_REVISION,
    DEFAULT_CSV_REL,
    DEFAULT_DATASET_REL,
    DEFAULT_SPLIT_REL,
    DEV_PATIENTS,
    assert_stage_b_manifest_scope,
    confirm_stage_c_and_task23_blocked,
    load_stage_b_task1_dev40,
)

MIN_FREE_BYTES = 5 * 1024 * 1024 * 1024
TIMING_SEED_BASE = 20260914


def _offline_env() -> None:
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["TRANSFORMERS_OFFLINE"] = "1"
    os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"


def git_head(root: Path | None = None) -> str:
    cwd = root or project_root()
    out = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=cwd, text=True)
    return out.strip()


def git_status_text(root: Path | None = None) -> str:
    cwd = root or project_root()
    return subprocess.check_output(["git", "status", "--porcelain"], cwd=cwd, text=True)


def hash_weight_blobs(mlx_dir: Path | None = None) -> dict[str, str]:
    path = mlx_dir or (project_root() / EXPECTED_ARTIFACT_REL)
    out: dict[str, str] = {}
    shards = sorted(path.glob("model*.safetensors"))
    if not shards:
        raise ContextBudgetProtocolError("MLX weight blobs missing")
    for blob in shards:
        out[blob.name] = sha256_file(blob)
    return out


def prefix_source_intervals(units: list[dict[str, Any]], tokenizer, separator: str, n_keep: int) -> list[dict[str, Any]]:
    if n_keep <= 0:
        return []
    remaining = n_keep
    prev = None
    sep_ids = encode_document(tokenizer, separator)
    out: list[dict[str, Any]] = []
    for unit in units:
        if prev is not None:
            same_cont = prev["text_id"] == unit["text_id"] and prev["end_token"] == unit["start_token"]
            if not same_cont:
                nsep = len(sep_ids)
                if remaining <= nsep:
                    break
                remaining -= nsep
        piece = encode_document(tokenizer, unit["text"])
        take = min(len(piece), remaining)
        if take <= 0:
            break
        out.append(
            {
                "text_id": unit["text_id"],
                "start_token": unit["start_token"],
                "end_token": unit["start_token"] + take,
            }
        )
        remaining -= take
        prev = unit
        if remaining <= 0:
            break
    return out


def formatted_prompt(tokenizer, item: dict[str, Any], documents: str) -> str:
    messages = build_messages(item, documents, LLAMA_PROMPT_ID)
    apply = getattr(tokenizer, "apply_chat_template", None)
    if callable(apply):
        return apply(messages, tokenize=False, add_generation_prompt=True)
    return str(messages[0]["content"]) + "\n" + str(messages[1]["content"])


def generate_stage_b(model, tokenizer, item, documents, *, max_tokens: int = 64) -> dict[str, Any]:
    return generate_llama(
        model,
        tokenizer,
        item,
        documents,
        max_tokens=max_tokens,
        enforce_synthetic=False,
        require_exact_prompt_tokens=True,
    )


def write_progress(run_dir: Path, **fields: Any) -> None:
    payload = {
        "completed_call_count": fields.get("completed_call_count"),
        "remaining_call_count": fields.get("remaining_call_count"),
        "technical_failures": fields.get("technical_failures"),
        "elapsed_s": fields.get("elapsed_s"),
        "peak_metal_gb": fields.get("peak_metal_gb"),
        "checkpoint_health": fields.get("checkpoint_health"),
        "phase": fields.get("phase"),
    }
    atomic_write_json(run_dir / "logs" / "progress.json", payload)
    print(
        f"progress phase={payload.get('phase')} completed={payload.get('completed_call_count')} "
        f"remaining={payload.get('remaining_call_count')} tech={payload.get('technical_failures')} "
        f"elapsed_s={payload.get('elapsed_s')}",
        flush=True,
    )


def preflight(*, mlx_dir: Path | None = None, execution: dict[str, Any] | None = None) -> dict[str, Any]:
    _offline_env()
    assert_stage_b_allowed(execution)
    confirm_stage_c_and_task23_blocked()
    validate_execution_file(execution)
    hashes = verify_protocol_hashes()
    artifacts = verify_local_artifacts(mlx_dir)
    weights = hash_weight_blobs(mlx_dir)
    path = mlx_dir or (project_root() / EXPECTED_ARTIFACT_REL)
    if not path.is_dir():
        raise ContextBudgetProtocolError("approved local MLX artifact missing")
    assert_weight_load_allowed(PRIMARY_READER_REPO, PRIMARY_READER_REVISION)
    free = int(shutil.disk_usage(project_root()).free)
    if free < MIN_FREE_BYTES:
        raise ContextBudgetProtocolError("insufficient disk space")
    return {
        "starting_commit": git_head(),
        "git_status_porcelain": git_status_text(),
        "protocol_hashes": hashes,
        "artifact_hashes": artifacts,
        "weight_blob_sha256": weights,
        "mlx_path_rel": EXPECTED_ARTIFACT_REL,
        "hf_hub_offline": os.environ.get("HF_HUB_OFFLINE"),
        "disk_free_bytes": free,
        "stage_c_blocked": True,
        "tasks_2_3_blocked": True,
        "reader": PRIMARY_READER_REPO,
        "revision": PRIMARY_READER_REVISION,
    }


def prepare_stage_b(
    run_dir: Path,
    tokenizer,
    *,
    dataset_path: Path | None = None,
    csv_path: Path | None = None,
    split_path: Path | None = None,
    authorized_patients=DEV_PATIENTS,
    question_nos=tuple(range(10)),
    execution: dict[str, Any] | None = None,
) -> dict[str, Any]:
    assert_stage_b_allowed(execution)
    root = project_root()
    dataset_path = dataset_path or (root / DEFAULT_DATASET_REL)
    csv_path = csv_path or (root / DEFAULT_CSV_REL)
    split_path = split_path or (root / DEFAULT_SPLIT_REL)
    bundle, csv_rows = load_stage_b_task1_dev40(
        dataset_path,
        split_path,
        csv_path,
        authorized_patients=authorized_patients,
        question_nos=question_nos,
        execution=execution,
    )
    scope = assert_stage_b_manifest_scope(
        bundle,
        n_items=len(list(question_nos)) * len(list(authorized_patients)),
        n_patients=len(list(authorized_patients)),
        authorized_patients=authorized_patients,
    )
    complexity = freeze_complexity_labels(bundle.items, bundle.patients, csv_rows)
    chunks_by = chunk_patients(tokenizer, bundle.patients, 256, 32)
    protected = run_dir / "protected"
    protected.mkdir(parents=True, exist_ok=True)
    atomic_write_json(protected / "complexity_annotations.json", complexity)
    pack_rows: list[dict[str, Any]] = []
    unique_exec = 0
    for item in bundle.items:
        chunks = chunks_by[item["patient_id"]]
        packs = pack_nested_budgets(item, chunks, tokenizer, list(FROZEN_BUDGETS), separator=DOC_SEPARATOR)
        assert_exact_nesting(packs)
        from cac.nested_bm25 import build_max_stream

        stream = build_max_stream(item, chunks, tokenizer, separator=DOC_SEPARATOR)
        plan = collapse_plan(packs)
        unique_exec += int(plan["n_unique_executions"])
        item_dir = protected / "packs" / item["item_id"]
        item_dir.mkdir(parents=True, exist_ok=True)
        for budget, pack in packs.items():
            prompt = formatted_prompt(tokenizer, item, pack.document_text)
            n_prompt = count_tokens(tokenizer, prompt)
            provenance = prefix_source_intervals(stream["units"], tokenizer, DOC_SEPARATOR, pack.actual_document_tokens)
            rec = {
                "item_id": item["item_id"],
                "patient_id": item["patient_id"],
                "question_no": item["question_no"],
                "requested_budget": budget,
                "effective_document_tokens": pack.actual_document_tokens,
                "prompt_overhead_tokens": max(0, n_prompt - pack.actual_document_tokens),
                "total_prompt_tokens": n_prompt,
                "source_interval_provenance": provenance,
                "context_stream_sha256": pack.effective_stream_sha256,
                "document_field_sha256": pack.document_field_sha256,
                "final_prompt_sha256": prompt_sha256(prompt),
                "ranking_sha256": pack.ranking_sha256,
                "empty_document_context": pack.empty_document_context,
                "identical_condition_group": plan["groups"][pack.effective_stream_sha256],
                "unique_execution": budget == plan["execute_requested_budget_for_hash"][pack.effective_stream_sha256],
            }
            atomic_write_json(
                item_dir / f"{budget}.json",
                {**rec, "document_text": pack.document_text, "document_token_ids": [str(x) for x in pack.document_token_ids]},
            )
            pack_rows.append(rec)
    safe_manifest = {
        "dataset_revision": DATASET_REVISION,
        "scope": scope,
        "n_pack_rows": len(pack_rows),
        "n_unique_accuracy_prompts": unique_exec,
        "n_requested_accuracy_prompts": len(bundle.items) * len(FROZEN_BUDGETS),
        "complexity_cuts": complexity["cuts"],
        "complexity_n": complexity["n_items"],
        "packs": pack_rows,
        "p0_all_empty": all(r["effective_document_tokens"] == 0 for r in pack_rows if r["requested_budget"] == 0),
    }
    atomic_write_json(run_dir / "input_manifest_safe.json", safe_manifest)
    atomic_write_json(protected / "item_index.json", [{"item_id": i["item_id"], "patient_id": i["patient_id"], "question_no": i["question_no"]} for i in bundle.items])
    return {
        "bundle": bundle,
        "complexity": complexity,
        "safe_manifest": safe_manifest,
        "chunks_by": chunks_by,
    }


def _checkpoint_record(gen: dict[str, Any], pack_meta: dict[str, Any], scored: dict[str, Any]) -> dict[str, Any]:
    return {
        "valid_ae": gen.get("valid_ae"),
        "parsed_letter": gen.get("parsed_letter"),
        "parse_status": gen.get("parse_status"),
        "correct": bool(scored.get("correct")),
        "gold_letter": scored.get("gold"),
        "prompt_tokens_tokenizer": gen.get("prompt_tokens_tokenizer"),
        "prompt_tokens_reported": gen.get("prompt_tokens_reported"),
        "no_silent_truncation_verified": gen.get("no_silent_truncation_verified"),
        "effective_document_tokens": pack_meta["effective_document_tokens"],
        "requested_budget": pack_meta["requested_budget"],
        "effective_stream_sha256": pack_meta["context_stream_sha256"],
        "formatted_prompt_sha256": gen.get("formatted_prompt_sha256"),
        "generation_tokens": gen.get("generation_tokens"),
        "end_to_end_s": gen.get("end_to_end_s"),
        "peak_metal_gb": gen.get("peak_metal_gb"),
        "technical_error": bool(gen.get("error")),
        "error": gen.get("error"),
        "failure_category": (
            "technical" if gen.get("error") else ("invalid" if not gen.get("valid_ae") else "none")
        ),
    }


def run_accuracy(
    run_dir: Path,
    tokenizer,
    model,
    prepared: dict[str, Any],
    *,
    generate_fn: Callable[..., dict[str, Any]] = generate_stage_b,
    hashes: dict[str, str] | None = None,
    starting_commit: str | None = None,
) -> list[dict[str, Any]]:
    hashes = hashes or expected_hashes()
    store = CheckpointStore(run_dir)
    items = prepared["bundle"].items
    chunks_by = prepared["chunks_by"]
    t0 = time.perf_counter()
    planned_unique = int(prepared["safe_manifest"]["n_unique_accuracy_prompts"])
    done_unique = 0
    tech = 0
    accuracy: list[dict[str, Any]] = []
    for item in items:
        packs = pack_nested_budgets(
            item, chunks_by[item["patient_id"]], tokenizer, list(FROZEN_BUDGETS), separator=DOC_SEPARATOR
        )
        plan = collapse_plan(packs)
        executed: dict[str, dict[str, Any]] = {}
        for stream_hash in plan["unique_hashes"]:
            req_b = plan["execute_requested_budget_for_hash"][stream_hash]
            pack = packs[req_b]
            condition_id = f"llama32_3b_nested_bm25_{req_b}"
            ident = checkpoint_identity(
                protocol_version="1.1",
                document_sha256=hashes["protocol_document_sha256"],
                configuration_sha256=hashes["protocol_configuration_sha256"],
                execution_commit=starting_commit,
                dataset_revision=DATASET_REVISION,
                condition_id=condition_id,
                model_repository=PRIMARY_READER_REPO,
                model_revision=PRIMARY_READER_REVISION,
                patient_id=item["patient_id"],
                question_index=item["question_no"],
                prompt_version=LLAMA_PROMPT_ID,
                selector_version="nested_bm25_v1",
                context_checksum=pack.effective_stream_sha256,
                attempt_number=store.next_attempt(condition_id, item["patient_id"], item["question_no"]),
            )
            if store.should_skip(ident):
                completed = store.get_completed(condition_id, item["patient_id"], item["question_no"])
                executed[stream_hash] = completed["record"]
                done_unique += 1
                continue
            gen = generate_fn(model, tokenizer, item, pack.document_text, max_tokens=64)
            if gen.get("error") and "prompt_token_mismatch" in str(gen.get("error")):
                raise ContextBudgetProtocolError(str(gen["error"]))
            attempt = 1
            while gen.get("error") and "prompt_token_mismatch" not in str(gen.get("error")) and attempt < 2:
                store.write_attempt(ident, {"technical_error": True, "error": gen.get("error"), "retry": True})
                store.append_failure(ident, str(gen.get("error")))
                tech += 1
                attempt += 1
                ident = {**ident, "attempt_number": store.next_attempt(condition_id, item["patient_id"], item["question_no"])}
                ident.pop("identity_sha256", None)
                ident = checkpoint_identity(**{k: ident[k] for k in ident if k != "identity_sha256"})
                gen = generate_fn(model, tokenizer, item, pack.document_text, max_tokens=64)
            if gen.get("no_silent_truncation_verified") is not True:
                raise ContextBudgetProtocolError("no_silent_truncation_verified is not true")
            scored = score_prediction(item, gen.get("raw_output"), technical_error=gen.get("error"))
            pack_meta = {
                "requested_budget": req_b,
                "effective_document_tokens": pack.actual_document_tokens,
                "context_stream_sha256": pack.effective_stream_sha256,
            }
            record = _checkpoint_record(gen, pack_meta, scored)
            store.write_attempt(ident, record)
            if gen.get("error"):
                store.append_failure(ident, str(gen.get("error")))
                tech += 1
            else:
                store.finalize_completed(ident, record)
            raw_path = run_dir / "protected" / "generations" / f"{item['item_id']}_{req_b}.json"
            atomic_write_json(
                raw_path,
                {
                    "item_id": item["item_id"],
                    "requested_budget": req_b,
                    "raw_output": gen.get("raw_output"),
                    "formatted_prompt_sha256": gen.get("formatted_prompt_sha256"),
                },
            )
            executed[stream_hash] = {**record, "prompt_overhead_tokens": gen.get("prompt_overhead_tokens")}
            done_unique += 1
            write_progress(
                run_dir,
                completed_call_count=done_unique,
                remaining_call_count=max(0, planned_unique - done_unique),
                technical_failures=tech,
                elapsed_s=time.perf_counter() - t0,
                peak_metal_gb=gen.get("peak_metal_gb"),
                checkpoint_health="ok",
                phase="accuracy",
            )
        for budget, pack in packs.items():
            reused = executed[pack.effective_stream_sha256]
            accuracy.append(
                {
                    "item_id": item["item_id"],
                    "patient_id": item["patient_id"],
                    "question_no": item["question_no"],
                    "requested_budget": budget,
                    "effective_document_tokens": pack.actual_document_tokens,
                    "empty_document_context": pack.empty_document_context,
                    "effective_stream_sha256": pack.effective_stream_sha256,
                    "unique_execution": budget == plan["execute_requested_budget_for_hash"][pack.effective_stream_sha256],
                    "prompt_overhead_tokens": reused.get("prompt_overhead_tokens"),
                    "total_prompt_tokens": reused.get("prompt_tokens_tokenizer"),
                    "generation_tokens": reused.get("generation_tokens"),
                    "parsed_letter": reused.get("parsed_letter"),
                    "parse_status": reused.get("parse_status"),
                    "valid_ae": reused.get("valid_ae"),
                    "correct": reused.get("correct"),
                    "technical_error": reused.get("technical_error"),
                    "failure_category": reused.get("failure_category"),
                    "no_silent_truncation_verified": reused.get("no_silent_truncation_verified"),
                    "formatted_prompt_sha256": reused.get("formatted_prompt_sha256"),
                    "end_to_end_s": reused.get("end_to_end_s"),
                    "peak_metal_gb": reused.get("peak_metal_gb"),
                    "error": reused.get("error"),
                }
            )
    atomic_write_json(run_dir / "protected" / "accuracy_rows.json", accuracy)
    return accuracy


def run_timing(
    run_dir: Path,
    tokenizer,
    model,
    prepared: dict[str, Any],
    *,
    generate_fn: Callable[..., dict[str, Any]] = generate_stage_b,
    patients: tuple[str, ...] = DEV_PATIENTS,
) -> list[dict[str, Any]]:
    items_by = {(i["patient_id"], int(i["question_no"])): i for i in prepared["bundle"].items}
    chunks_by = prepared["chunks_by"]
    rows: list[dict[str, Any]] = []
    t0 = time.perf_counter()
    planned = len(patients) * len(FROZEN_BUDGETS) * 8
    done = 0
    tech = 0
    for p_index, pid in enumerate(patients):
        item = items_by[(pid, 0)]
        packs = pack_nested_budgets(item, chunks_by[pid], tokenizer, list(FROZEN_BUDGETS), separator=DOC_SEPARATOR)
        order = list(FROZEN_BUDGETS)
        rng = random.Random(TIMING_SEED_BASE + p_index)
        rng.shuffle(order)
        for budget in order:
            pack = packs[budget]
            for kind in (["warmup"] * 3 + ["measured"] * 5):
                gen = generate_fn(model, tokenizer, item, pack.document_text, max_tokens=64)
                if gen.get("no_silent_truncation_verified") is not True:
                    raise ContextBudgetProtocolError("timing: no_silent_truncation_verified is not true")
                if gen.get("error"):
                    tech += 1
                done += 1
                if kind == "measured":
                    rows.append(
                        {
                            "item_id": item["item_id"],
                            "patient_id": pid,
                            "question_no": 0,
                            "requested_budget": budget,
                            "repeat_kind": kind,
                            "effective_document_tokens": pack.actual_document_tokens,
                            "total_prompt_tokens": gen.get("prompt_tokens_tokenizer"),
                            "time_to_first_token_s": gen.get("time_to_first_token_s"),
                            "generation_time_s": gen.get("generation_time_s"),
                            "end_to_end_s": gen.get("end_to_end_s"),
                            "prompt_tokens_per_s": gen.get("prompt_tokens_per_s"),
                            "generation_tokens_per_s": gen.get("generation_tokens_per_s"),
                            "peak_metal_gb": gen.get("peak_metal_gb"),
                            "kv_cache_reused": False,
                            "error": gen.get("error"),
                        }
                    )
                write_progress(
                    run_dir,
                    completed_call_count=done,
                    remaining_call_count=max(0, planned - done),
                    technical_failures=tech,
                    elapsed_s=time.perf_counter() - t0,
                    peak_metal_gb=gen.get("peak_metal_gb"),
                    checkpoint_health="ok",
                    phase="timing",
                )
    atomic_write_json(run_dir / "protected" / "timing_rows.json", rows)
    return rows


def complete_analysis(run_dir: Path, prepared: dict[str, Any], accuracy: list[dict[str, Any]], timing: list[dict[str, Any]]) -> dict[str, Any]:
    expected = len(prepared["bundle"].items) * len(FROZEN_BUDGETS)
    if len(accuracy) != expected:
        raise ContextBudgetProtocolError("Stage B accuracy matrix incomplete")
    status = {"status": "completed"}
    assert_aggregates_hidden_until_complete(run_dir, status=status)
    collapse = {
        "n_requested": prepared["safe_manifest"]["n_requested_accuracy_prompts"],
        "n_unique": prepared["safe_manifest"]["n_unique_accuracy_prompts"],
    }
    analysis = analyze_stage_b(accuracy, timing, collapse_counts=collapse, complexity=prepared["complexity"])
    trunc_ok = all(r.get("no_silent_truncation_verified") for r in accuracy if r.get("unique_execution"))
    if not trunc_ok:
        raise ContextBudgetProtocolError("truncation verification failed")
    p0_ok = all(r["effective_document_tokens"] == 0 and r["empty_document_context"] for r in accuracy if r["requested_budget"] == 0)
    sanitized = {
        "stage": "B",
        "scope": "task1_development_40_only",
        "n_items": len(prepared["bundle"].items),
        "n_patients": len(prepared["bundle"].patients),
        "patient_ids": sorted(prepared["bundle"].patients),
        "budgets": list(FROZEN_BUDGETS),
        "p0_zero_document_tokens": p0_ok,
        "no_silent_truncation_verified": True,
        "analysis": analysis,
        "claim_language": "descriptive_exploratory_only",
    }
    atomic_write_json(run_dir / "metrics.json", sanitized)
    return sanitized


def run_stage_b(
    *,
    run_dir: Path,
    generate_fn: Callable[..., dict[str, Any]] = generate_stage_b,
    tokenizer=None,
    model=None,
    load_model: bool = False,
    dataset_path: Path | None = None,
    csv_path: Path | None = None,
    split_path: Path | None = None,
    authorized_patients=DEV_PATIENTS,
    question_nos=tuple(range(10)),
    do_timing: bool = True,
    skip_preflight: bool = False,
    execution: dict[str, Any] | None = None,
) -> dict[str, Any]:
    run_dir.mkdir(parents=True, exist_ok=True)
    pre = {} if skip_preflight else preflight(execution=execution)
    if pre:
        atomic_write_json(run_dir / "protected" / "preflight.json", pre)
        atomic_write_json(
            run_dir / "weight_blob_sha256.json",
            {"mlx_path_rel": pre.get("mlx_path_rel"), "weight_blob_sha256": pre.get("weight_blob_sha256")},
        )
    if load_model:
        model, tokenizer, _ = load_pinned_mlx()
    if tokenizer is None:
        raise ContextBudgetProtocolError("tokenizer required")
    prepared = prepare_stage_b(
        run_dir,
        tokenizer,
        dataset_path=dataset_path,
        csv_path=csv_path,
        split_path=split_path,
        authorized_patients=authorized_patients,
        question_nos=question_nos,
        execution=execution,
    )
    hashes = expected_hashes()
    accuracy = run_accuracy(
        run_dir,
        tokenizer,
        model,
        prepared,
        generate_fn=generate_fn,
        hashes=hashes,
        starting_commit=pre.get("starting_commit"),
    )
    timing: list[dict[str, Any]] = []
    if do_timing:
        timing = run_timing(
            run_dir,
            tokenizer,
            model,
            prepared,
            generate_fn=generate_fn,
            patients=tuple(authorized_patients),
        )
    sanitized = complete_analysis(run_dir, prepared, accuracy, timing)
    sanitized["preflight"] = {k: v for k, v in pre.items() if k != "git_status_porcelain"}
    sanitized["git_status_present"] = bool(pre.get("git_status_porcelain") is not None)
    return sanitized
