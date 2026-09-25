"""Offline calibration and held-out execution for quality-aware BM25.

Question text is never printed. Held-out indices stay closed until lambda is frozen.
"""

from __future__ import annotations

import json
import os
import time
from pathlib import Path
from typing import Any

from cac.chunking import chunk_patients
from cac.context_budget_protocol import sha256_file
from cac.evaluate import score_prediction
from cac.parse import parse_letter
from cac.paths import project_root
from cac.quality_aware_load import (
    DEV_INDICES,
    HOLDOUT_INDICES,
    QualityAwareProtocolError,
    default_dataset_path,
    load_question_slice,
)
from cac.quality_aware_stats import accuracy, cluster_bootstrap_mean, holm, paired_difference
from cac.quality_rerank import (
    LAMBDAS,
    OPTION_KEYS,
    median,
    pack_ranked,
    rerank,
    retrieval_change,
    select_lambda,
)
from cac.stage_a_runner import EXPECTED_ARTIFACT_REL, generate_llama, load_pinned_mlx, verify_local_artifacts
from cac.checkpoints import atomic_write_json

PROTOCOL_DOC = "docs/protocols/QUALITY_AWARE_BM25_PROTOCOL_v1.md"
PROTOCOL_CFG = "configs/quality_aware_bm25_protocol_v1.json"
EXECUTION_CFG = "configs/quality_aware_bm25_execution.json"
HASH_MANIFEST = "configs/quality_aware_bm25_hash_manifest.json"
CONDITIONS = (
    ("bm25_4096", "bm25", 4096),
    ("bm25_8192", "bm25", 8192),
    ("lure_8192", "lure", 8192),
    ("competing_8192", "competing", 8192),
    ("dispersion_8192", "dispersion", 8192),
    ("combined_8192", "combined", 8192),
)
PINNED_FILES = {
    "protocol_document_sha256": PROTOCOL_DOC,
    "protocol_configuration_sha256": PROTOCOL_CFG,
    "prompt_sha256": "cac/prompts.py",
    "bm25_sha256": "cac/bm25.py",
    "chunking_sha256": "cac/chunking.py",
    "nested_bm25_sha256": "cac/nested_bm25.py",
    "quality_rerank_sha256": "cac/quality_rerank.py",
    "parser_sha256": "cac/parse.py",
}


def _root() -> Path:
    return project_root()


def _offline() -> None:
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["TRANSFORMERS_OFFLINE"] = "1"
    os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"


def artifact_dir() -> Path:
    path = _root() / "artifacts" / "quality_aware_bm25"
    path.mkdir(parents=True, exist_ok=True)
    (path / "protected").mkdir(parents=True, exist_ok=True)
    return path


def load_execution() -> dict[str, Any]:
    return json.loads((_root() / EXECUTION_CFG).read_text())


def save_execution(payload: dict[str, Any]) -> None:
    atomic_write_json(_root() / EXECUTION_CFG, payload)


def expected_hashes() -> dict[str, str]:
    root = _root()
    return {key: sha256_file(root / rel) for key, rel in PINNED_FILES.items()}


def validate_hash_manifest() -> dict[str, str]:
    live = expected_hashes()
    pinned = json.loads((_root() / HASH_MANIFEST).read_text())
    for key, value in live.items():
        if pinned.get(key) != value:
            raise QualityAwareProtocolError(f"hash mismatch for {key}")
    return live


def write_hash_manifest() -> dict[str, str]:
    live = expected_hashes()
    atomic_write_json(_root() / HASH_MANIFEST, live)
    return live


def _options(item: dict[str, Any]) -> list[str]:
    return [item[key] for key in OPTION_KEYS]


def _chunks_for(patients: dict[str, Any], tokenizer) -> dict[str, list]:
    return chunk_patients(tokenizer, patients, 256, 32)


def _pack_item(item: dict[str, Any], chunks: list, tokenizer, mode: str, lam: float, budget: int) -> dict[str, Any]:
    t0 = time.perf_counter()
    ranked = rerank(chunks, item["question"], _options(item), mode=mode, lam=lam)
    packed = pack_ranked(ranked, tokenizer, budget)
    packed["retrieval_s"] = time.perf_counter() - t0
    if packed["effective_tokens"] > budget or packed["padded"]:
        raise QualityAwareProtocolError("token accounting failed")
    return packed


def calibrate(tokenizer) -> dict[str, Any]:
    exe = load_execution()
    if exe.get("heldout_questions_authorized") is not False:
        raise QualityAwareProtocolError("held-out questions must stay closed during calibration")
    if exe.get("development_questions_authorized") is not True:
        raise QualityAwareProtocolError("development calibration is not authorized")
    if exe.get("tasks_2_3_authorized") or exe.get("open_task2") or exe.get("open_task3"):
        raise QualityAwareProtocolError("Tasks 2/3 must stay closed")
    patients, items = load_question_slice(default_dataset_path(), DEV_INDICES)
    if any(int(i["question_no"]) > 9 for i in items):
        raise QualityAwareProtocolError("calibration loaded a held-out question")
    chunks_by = _chunks_for(patients, tokenizer)
    changes: dict[float, list[float]] = {lam: [] for lam in LAMBDAS}
    for item in items:
        chunks = chunks_by[item["patient_id"]]
        base_ids = _pack_item(item, chunks, tokenizer, "bm25", 0.0, 8192)["contributing_chunk_ids"]
        for lam in LAMBDAS:
            alt_ids = _pack_item(item, chunks, tokenizer, "combined", lam, 8192)["contributing_chunk_ids"]
            changes[lam].append(retrieval_change(base_ids, alt_ids))
    medians = {lam: median(changes[lam]) for lam in LAMBDAS}
    chosen = select_lambda(medians)
    report = {
        "n_items": len(items),
        "question_indices": list(DEV_INDICES),
        "uses_generation": False,
        "uses_gold_or_correctness": False,
        "median_retrieval_change": {f"{lam:.2f}": medians[lam] for lam in LAMBDAS},
        "selected_lambda": chosen,
        "rule": "smallest lambda with median retrieval change in [0.10, 0.25]",
    }
    atomic_write_json(_root() / "docs/planning/quality_aware_bm25_calibration.json", report)
    exe["selected_lambda"] = chosen
    exe["status"] = "calibrated_pending_holdout" if chosen is not None else "stopped_no_lambda_in_range"
    exe["development_questions_authorized"] = False
    save_execution(exe)
    if chosen is None:
        raise QualityAwareProtocolError("no lambda produced a median retrieval change inside [0.10, 0.25]")
    return report


def preflight(tokenizer) -> dict[str, Any]:
    exe = load_execution()
    if exe.get("selected_lambda") is None:
        raise QualityAwareProtocolError("lambda is not frozen")
    if exe.get("tasks_2_3_authorized") or exe.get("open_task2") or exe.get("open_task3"):
        raise QualityAwareProtocolError("Tasks 2/3 must stay closed")
    verify_local_artifacts()
    validate_hash_manifest()
    patients, items = load_question_slice(default_dataset_path(), HOLDOUT_INDICES)
    if sorted({int(i["question_no"]) for i in items}) != list(HOLDOUT_INDICES):
        raise QualityAwareProtocolError("held-out question numbers mismatch")
    chunks = _chunks_for(patients, tokenizer)
    sample = items[0]
    for _cid, mode, budget in CONDITIONS:
        packed = _pack_item(sample, chunks[sample["patient_id"]], tokenizer, mode, float(exe["selected_lambda"]), budget)
        if packed["effective_tokens"] > budget:
            raise QualityAwareProtocolError("preflight token accounting failed")
    summary = {
        "n_items": len(items),
        "n_patients": len(patients),
        "question_indices": list(HOLDOUT_INDICES),
        "selected_lambda": exe["selected_lambda"],
        "artifact": EXPECTED_ARTIFACT_REL,
        "tasks_2_3_opened": False,
        "generation": False,
    }
    atomic_write_json(artifact_dir() / "preflight.json", summary)
    return summary


def _prediction_path() -> Path:
    return artifact_dir() / "protected" / "predictions.jsonl"


def _load_done(path: Path) -> set[str]:
    done: set[str] = set()
    if not path.is_file():
        return done
    for line in path.read_text().splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        done.add(f"{row['condition']}|{row['item_id']}")
    return done


def _append(path: Path, row: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a") as fh:
        fh.write(json.dumps(row, sort_keys=True) + "\n")
        fh.flush()


def execute(model, tokenizer) -> dict[str, int]:
    exe = load_execution()
    lam = exe.get("selected_lambda")
    if lam is None:
        raise QualityAwareProtocolError("refusing held-out execution without a frozen lambda")
    if exe.get("tasks_2_3_authorized"):
        raise QualityAwareProtocolError("Tasks 2/3 must stay closed")
    exe["heldout_questions_authorized"] = True
    exe["model_generation_authorized"] = True
    exe["status"] = "heldout_execution_running"
    save_execution(exe)
    patients, items = load_question_slice(default_dataset_path(), HOLDOUT_INDICES)
    chunks_by = _chunks_for(patients, tokenizer)
    path = _prediction_path()
    done = _load_done(path)
    print(
        f"accuracy resume: {len(done)}/{len(items) * len(CONDITIONS)} predictions already saved; "
        "completed items are not regenerated",
        flush=True,
    )
    failures = 0
    for index, item in enumerate(items, start=1):
        chunks = chunks_by[item["patient_id"]]
        for condition, mode, budget in CONDITIONS:
            key = f"{condition}|{item['item_id']}"
            if key in done:
                continue
            packed = _pack_item(item, chunks, tokenizer, mode, float(lam), budget)
            gen = generate_llama(
                model,
                tokenizer,
                item,
                packed["document_text"],
                max_tokens=64,
                enforce_synthetic=False,
                require_exact_prompt_tokens=True,
            )
            if gen.get("silent_truncation_suspected"):
                raise QualityAwareProtocolError(f"silent truncation on {key}")
            if not gen.get("no_silent_truncation_verified"):
                raise QualityAwareProtocolError(f"prompt token mismatch on {key}")
            try:
                scored = score_prediction(item, gen.get("raw_output"), gen.get("error"))
            except ValueError:
                pred, validity = parse_letter(gen.get("raw_output"))
                scored = {
                    "correct": False,
                    "pred": pred,
                    "gold": None,
                    "validity": "gold_not_unique",
                }
            if gen.get("error"):
                failures += 1
            row = {
                "condition": condition,
                "item_id": item["item_id"],
                "patient_id": item["patient_id"],
                "question_no": item["question_no"],
                "correct": scored["correct"],
                "pred": scored["pred"],
                "gold": scored["gold"],
                "validity": scored["validity"],
                "technical_error": gen.get("error"),
                "requested_tokens": budget,
                "effective_tokens": packed["effective_tokens"],
                "truncated_to_budget": packed["truncated_to_budget"],
                "retrieval_s": packed["retrieval_s"],
                "model_s": gen.get("end_to_end_s"),
                "peak_memory_gb": gen.get("peak_metal_gb"),
                "contributing_chunk_ids": packed["contributing_chunk_ids"],
                "raw_output": gen.get("raw_output"),
            }
            _append(path, row)
            done.add(key)
        if index % 5 == 0 or index == len(items):
            print(
                f"accuracy progress {index}/{len(items)} saved={len(done)}/{len(items) * len(CONDITIONS)} "
                f"technical_failures={failures}",
                flush=True,
            )
    print("accuracy phase complete; starting timing subset", flush=True)
    exe["model_generation_authorized"] = False
    exe["status"] = "heldout_predictions_complete"
    save_execution(exe)
    return {"n_items": len(items), "technical_failures": failures}


def _rows(condition: str) -> list[dict[str, Any]]:
    path = _prediction_path()
    rows = []
    for line in path.read_text().splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        if row["condition"] == condition:
            rows.append(row)
    rows.sort(key=lambda r: (r["patient_id"], r["question_no"]))
    if len(rows) != 200:
        raise QualityAwareProtocolError(f"{condition} has {len(rows)} rows, expected 200")
    return rows


def _jaccard(a: list[str], b: list[str]) -> float:
    left, right = set(a), set(b)
    if not left and not right:
        return 1.0
    return len(left & right) / len(left | right)


def aggregate() -> dict[str, Any]:
    by = {cid: _rows(cid) for cid, _mode, _budget in CONDITIONS}
    base8 = by["bm25_8192"]
    combined = by["combined_8192"]
    primary = cluster_bootstrap_mean(paired_difference(base8, combined))
    growth_pairs = paired_difference(by["bm25_4096"], base8)
    context_growth = cluster_bootstrap_mean(growth_pairs)
    correct_to_incorrect = sum(1 for row in growth_pairs if row["correct_a"] and not row["correct_b"])
    incorrect_to_correct = sum(1 for row in growth_pairs if (not row["correct_a"]) and row["correct_b"])
    secondary = []
    p_for_holm = []
    for cid in ("lure_8192", "competing_8192", "dispersion_8192"):
        summary = cluster_bootstrap_mean(paired_difference(base8, by[cid]))
        secondary.append({"condition": cid, **summary})
        p_for_holm.append((cid, summary["p_value"]))
    holm_rows = holm(p_for_holm)
    base4 = {(r["patient_id"], r["question_no"]): r for r in by["bm25_4096"]}
    base8_map = {(r["patient_id"], r["question_no"]): r for r in base8}
    comb_map = {(r["patient_id"], r["question_no"]): r for r in combined}
    drops = recoveries = new_errors = 0
    for key, row4 in base4.items():
        row8 = base8_map[key]
        rowc = comb_map[key]
        if row4["correct"] and not row8["correct"]:
            drops += 1
            if rowc["correct"]:
                recoveries += 1
        if row8["correct"] and not rowc["correct"]:
            new_errors += 1
    jaccards = []
    for row in base8:
        other = comb_map[(row["patient_id"], row["question_no"])]
        jaccards.append(_jaccard(row["contributing_chunk_ids"], other["contributing_chunk_ids"]))
    def _mean(vals: list[float]) -> float | None:
        return sum(vals) / len(vals) if vals else None
    conditions = {}
    for cid, rows in by.items():
        requested = rows[0]["requested_tokens"]
        effective = [r["effective_tokens"] for r in rows]
        conditions[cid] = {
            "n": len(rows),
            "n_correct": sum(1 for r in rows if r["correct"]),
            "accuracy": accuracy(rows),
            "n_invalid": sum(1 for r in rows if r["validity"] != "valid"),
            "n_technical": sum(1 for r in rows if r["technical_error"]),
            "requested_tokens": requested,
            "mean_effective_tokens": _mean(effective),
            "n_truncated": sum(1 for r in rows if r["truncated_to_budget"]),
            "n_shorter_than_requested": sum(1 for r in rows if r["effective_tokens"] < requested),
            "mean_retrieval_s": _mean([r["retrieval_s"] for r in rows if r["retrieval_s"] is not None]),
            "mean_model_s": _mean([r["model_s"] for r in rows if r["model_s"] is not None]),
        }
    out = {
        "analysis_kind": "unseen_question_evaluation_within_the_same_20_patients",
        "not_new_patient_generalization": True,
        "not_clinically_validated": True,
        "n_items": 200,
        "n_patients": 20,
        "selected_lambda": load_execution().get("selected_lambda"),
        "conditions": conditions,
        "bm25_8192_minus_bm25_4096": {
            **context_growth,
            "contrast": "original_bm25_8192_minus_original_bm25_4096",
            "seed": 20260922,
            "correct_to_incorrect": correct_to_incorrect,
            "incorrect_to_correct": incorrect_to_correct,
            "interpretation": "descriptive_context_growth_contrast_not_a_reranker_success",
        },
        "primary_combined_minus_bm25_8192": primary,
        "secondary_vs_bm25_8192": secondary,
        "holm": holm_rows,
        "baseline_4k_to_8k_drops": drops,
        "drops_recovered_by_combined": recoveries,
        "new_errors_vs_bm25_8192": new_errors,
        "mean_chunk_jaccard_combined_vs_bm25_8192": _mean(jaccards),
        "median_chunk_jaccard_combined_vs_bm25_8192": median(jaccards),
        "tasks_2_3_accessed": False,
        "external_inference": False,
    }
    atomic_write_json(_root() / "docs/planning/quality_aware_bm25_sanitized_aggregates.json", out)
    return out


def timing(model, tokenizer) -> dict[str, Any]:
    exe = load_execution()
    lam = float(exe["selected_lambda"])
    patients, items = load_question_slice(default_dataset_path(), HOLDOUT_INDICES)
    subset = [i for i in items if int(i["question_no"]) == 10]
    if len(subset) != 20:
        raise QualityAwareProtocolError("timing subset must be question index 10 from 20 patients")
    chunks_by = _chunks_for(patients, tokenizer)
    wanted = {"bm25_4096": ("bm25", 4096), "bm25_8192": ("bm25", 8192), "combined_8192": ("combined", 8192)}
    path = artifact_dir() / "protected" / "timing.jsonl"
    done = set()
    if path.is_file():
        for line in path.read_text().splitlines():
            if line.strip():
                row = json.loads(line)
                done.add(f"{row['condition']}|{row['item_id']}|{row['repeat']}")
    total = len(subset) * len(wanted) * 8
    print(
        f"timing resume: {len(done)}/{total} runs already saved; {total - len(done)} remaining "
        "(question index 10, 3 conditions, 3 warm-ups + 5 measured)",
        flush=True,
    )
    for item_i, item in enumerate(subset, start=1):
        chunks = chunks_by[item["patient_id"]]
        for cid, (mode, budget) in wanted.items():
            for repeat in range(8):
                key = f"{cid}|{item['item_id']}|{repeat}"
                if key in done:
                    continue
                print(
                    f"timing running {len(done) + 1}/{total} patient {item_i}/{len(subset)} "
                    f"condition={cid} repeat={repeat + 1}/8",
                    flush=True,
                )
                packed = _pack_item(item, chunks, tokenizer, mode, lam, budget)
                gen = generate_llama(
                    model,
                    tokenizer,
                    item,
                    packed["document_text"],
                    max_tokens=64,
                    enforce_synthetic=False,
                    require_exact_prompt_tokens=True,
                )
                if gen.get("silent_truncation_suspected") or not gen.get("no_silent_truncation_verified"):
                    raise QualityAwareProtocolError(f"timing truncation on {key}")
                _append(
                    path,
                    {
                        "condition": cid,
                        "item_id": item["item_id"],
                        "patient_id": item["patient_id"],
                        "repeat": repeat,
                        "warmup": repeat < 3,
                        "retrieval_s": packed["retrieval_s"],
                        "model_s": gen.get("end_to_end_s"),
                        "peak_memory_gb": gen.get("peak_metal_gb"),
                    },
                )
                done.add(key)
                kind = "warmup" if repeat < 3 else "measured"
                print(
                    f"timing progress {len(done)}/{total} patient {item_i}/{len(subset)} "
                    f"condition={cid} {kind} {repeat + 1}/8",
                    flush=True,
                )
    print(f"timing phase complete: {len(done)}/{total}", flush=True)
    measured = []
    for line in path.read_text().splitlines():
        row = json.loads(line)
        if not row["warmup"]:
            measured.append(row)
    summary: dict[str, Any] = {"question_index": 10, "warmups_discarded": 3, "measured_repeats": 5, "conditions": {}}
    for cid in wanted:
        rows = [r for r in measured if r["condition"] == cid]
        summary["conditions"][cid] = {
            "n": len(rows),
            "mean_retrieval_s": sum(r["retrieval_s"] for r in rows) / len(rows),
            "mean_model_s": sum(r["model_s"] for r in rows) / len(rows),
            "max_peak_memory_gb": max(r["peak_memory_gb"] or 0 for r in rows),
        }
    atomic_write_json(_root() / "docs/planning/quality_aware_bm25_timing.json", summary)
    return summary


def close() -> None:
    exe = load_execution()
    exe["development_questions_authorized"] = False
    exe["heldout_questions_authorized"] = False
    exe["model_generation_authorized"] = False
    exe["tasks_2_3_authorized"] = False
    exe["open_task2"] = False
    exe["open_task3"] = False
    exe["external_inference"] = False
    exe["status"] = "quality_aware_bm25_heldout_closed"
    save_execution(exe)
