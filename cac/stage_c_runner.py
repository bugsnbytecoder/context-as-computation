from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Callable

from cac.checkpoints import atomic_write_json
from cac.chunking import chunk_patients
from cac.context_budget_analysis import STAGE_C_HARM_SIGNAL
from cac.context_budget_protocol import (
    FROZEN_BUDGETS,
    PRIMARY_READER_REPO,
    PRIMARY_READER_REVISION,
    ContextBudgetAuthorizationError,
    ContextBudgetProtocolError,
    assert_aggregates_hidden_until_complete,
    assert_stage_b_allowed,
    assert_stage_c_allowed,
    assert_tasks_2_3_blocked,
    expected_hashes,
    validate_execution_file,
)
from cac.model_policy import assert_weight_load_allowed
from cac.nested_bm25 import assert_exact_nesting, build_max_stream, pack_nested_budgets
from cac.paths import project_root
from cac.prompts import DOC_SEPARATOR
from cac.stage_a_runner import (
    EXPECTED_ARTIFACT_REL,
    collapse_plan,
    count_tokens,
    load_pinned_mlx,
    prompt_sha256,
    verify_local_artifacts,
    verify_protocol_hashes,
)
from cac.stage_b_analysis import STAGE_C_CLUSTER_WARNING, analyze_stage_b
from cac.stage_b_complexity import freeze_complexity_labels
from cac.stage_b_load import DATASET_REVISION, DEFAULT_CSV_REL, DEFAULT_DATASET_REL, DEFAULT_SPLIT_REL
from cac.stage_b_runner import (
    MIN_FREE_BYTES,
    formatted_prompt,
    generate_stage_b,
    git_head,
    git_status_text,
    hash_weight_blobs,
    prefix_source_intervals,
    run_accuracy,
    run_timing,
)
from cac.stage_c_load import (
    RESERVED_PATIENTS,
    assert_stage_c_manifest_scope,
    load_stage_c_task1_remaining160,
)
import shutil


def _offline_env() -> None:
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["TRANSFORMERS_OFFLINE"] = "1"
    os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"


def preflight_stage_c(*, mlx_dir: Path | None = None, execution: dict[str, Any] | None = None) -> dict[str, Any]:
    _offline_env()
    assert_stage_c_allowed(execution)
    try:
        assert_stage_b_allowed(execution)
    except ContextBudgetAuthorizationError:
        pass
    else:
        raise ContextBudgetAuthorizationError("Stage B must remain closed during Stage C")
    try:
        assert_tasks_2_3_blocked(execution)
    except ContextBudgetAuthorizationError as exc:
        if "Tasks 2/3" not in str(exc):
            raise
    else:
        raise ContextBudgetAuthorizationError("Tasks 2/3 access was not rejected")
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
        "stage_b_closed": True,
        "tasks_2_3_blocked": True,
        "reader": PRIMARY_READER_REPO,
        "revision": PRIMARY_READER_REVISION,
    }


def prepare_stage_c(
    run_dir: Path,
    tokenizer,
    *,
    dataset_path: Path | None = None,
    csv_path: Path | None = None,
    split_path: Path | None = None,
    authorized_patients=RESERVED_PATIENTS,
    question_nos=tuple(range(10)),
    execution: dict[str, Any] | None = None,
) -> dict[str, Any]:
    assert_stage_c_allowed(execution)
    root = project_root()
    dataset_path = dataset_path or (root / DEFAULT_DATASET_REL)
    csv_path = csv_path or (root / DEFAULT_CSV_REL)
    split_path = split_path or (root / DEFAULT_SPLIT_REL)
    bundle, csv_rows = load_stage_c_task1_remaining160(
        dataset_path,
        split_path,
        csv_path,
        authorized_patients=authorized_patients,
        question_nos=question_nos,
        execution=execution,
    )
    n_full = len(list(RESERVED_PATIENTS)) * 10
    subset = list(authorized_patients) != list(RESERVED_PATIENTS)
    scope = assert_stage_c_manifest_scope(
        bundle,
        n_items=None if not subset else len(bundle.items),
        n_patients=None if not subset else len(bundle.patients),
        authorized_patients=authorized_patients,
    )
    if not subset and (scope["n_items"] != 160 or scope["n_patients"] != 16):
        raise ContextBudgetProtocolError("Stage C frozen scope is not 160 items / 16 patients")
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
        "stage_b_patients_excluded": True,
        "n_full_authorized_items": n_full,
    }
    atomic_write_json(run_dir / "input_manifest_safe.json", safe_manifest)
    atomic_write_json(
        protected / "item_index.json",
        [{"item_id": i["item_id"], "patient_id": i["patient_id"], "question_no": i["question_no"]} for i in bundle.items],
    )
    return {
        "bundle": bundle,
        "complexity": complexity,
        "safe_manifest": safe_manifest,
        "chunks_by": chunks_by,
    }


def complete_stage_c_analysis(
    run_dir: Path, prepared: dict[str, Any], accuracy: list[dict[str, Any]], timing: list[dict[str, Any]]
) -> dict[str, Any]:
    expected = len(prepared["bundle"].items) * len(FROZEN_BUDGETS)
    if len(accuracy) != expected:
        raise ContextBudgetProtocolError("Stage C accuracy matrix incomplete")
    status = {"status": "completed"}
    assert_aggregates_hidden_until_complete(run_dir, status=status)
    collapse = {
        "n_requested": prepared["safe_manifest"]["n_requested_accuracy_prompts"],
        "n_unique": prepared["safe_manifest"]["n_unique_accuracy_prompts"],
    }
    analysis = analyze_stage_b(
        accuracy,
        timing,
        collapse_counts=collapse,
        complexity=prepared["complexity"],
        cluster_warning=STAGE_C_CLUSTER_WARNING,
        harm_wording=STAGE_C_HARM_SIGNAL,
        harm_label="descriptive_stage_c_exploratory_only",
        difference_note="larger minus smaller; exploratory sixteen-patient clusters",
        bootstrap_label="exploratory_sixteen_patient_clusters",
        include_stage_b_interpretation=False,
    )
    trunc_ok = all(r.get("no_silent_truncation_verified") for r in accuracy if r.get("unique_execution"))
    if not trunc_ok:
        raise ContextBudgetProtocolError("truncation verification failed")
    p0_ok = all(
        r["effective_document_tokens"] == 0 and r["empty_document_context"] for r in accuracy if r["requested_budget"] == 0
    )
    sanitized = {
        "stage": "C",
        "scope": "task1_remaining_160_only",
        "claim_language": "exploratory_post_confirmatory_not_confirmation",
        "n_items": len(prepared["bundle"].items),
        "n_patients": len(prepared["bundle"].patients),
        "patient_ids": sorted(prepared["bundle"].patients),
        "stage_b_patients_excluded": True,
        "budgets": list(FROZEN_BUDGETS),
        "p0_zero_document_tokens": p0_ok,
        "no_silent_truncation_verified": True,
        "pooled_200_item_analysis": {
            "performed": False,
            "reason": (
                "Frozen protocol v1.1 does not authorize a pooled 200-item / 20-patient primary analysis. "
                "A versioned analysis decision is required."
            ),
        },
        "analysis": analysis,
    }
    atomic_write_json(run_dir / "metrics.json", sanitized)
    return sanitized


def run_stage_c(
    *,
    run_dir: Path,
    generate_fn: Callable[..., dict[str, Any]] = generate_stage_b,
    tokenizer=None,
    model=None,
    load_model: bool = False,
    dataset_path: Path | None = None,
    csv_path: Path | None = None,
    split_path: Path | None = None,
    authorized_patients=RESERVED_PATIENTS,
    question_nos=tuple(range(10)),
    do_timing: bool = True,
    skip_preflight: bool = False,
    execution: dict[str, Any] | None = None,
) -> dict[str, Any]:
    run_dir.mkdir(parents=True, exist_ok=True)
    pre = {} if skip_preflight else preflight_stage_c(execution=execution)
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
    prepared = prepare_stage_c(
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
    sanitized = complete_stage_c_analysis(run_dir, prepared, accuracy, timing)
    sanitized["preflight"] = {k: v for k, v in pre.items() if k != "git_status_porcelain"}
    sanitized["git_status_present"] = bool(pre.get("git_status_porcelain") is not None)
    return sanitized
