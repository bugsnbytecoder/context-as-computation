from __future__ import annotations

import json
import resource
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from cac.annotations import load_dev_annotations
from cac.attribution import assign_span_category, count_categories, paired_outcomes
from cac.chunking import chunk_patients
from cac.config import config_hash, load_config
from cac.context import join_chunks
from cac.data import LongHealthAdapter, assert_no_reserved, load_split
from cac.diagnostic import load_jsonl, selected_char_intervals, wrap_tokenizer
from cac.evaluate import aggregate_accuracy, score_prediction, summarize_numeric, wilson_interval
from cac.neighborhood import (
    PRECONDITION_MIN_DISTANCE1_GAINS,
    aggregate_annotation_proximity,
    proximity_for_views,
    select_bm25_neighbor_1,
)
from cac.offsets import token_span_to_chars
from cac.paths import project_root
from cac.prompts import DOC_SEPARATOR
from cac.registry import upsert_run
from cac.run import git_status, prepare_run, write_checksums
from cac.secrets import redact
from cac.sensitivity import aggregate_sensitivity, coverage_views


def _write_json(path: Path, obj: Any) -> None:
    path.write_text(json.dumps(redact(obj), indent=2) + "\n")


def _write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.write_text("".join(json.dumps(redact(r)) + "\n" for r in rows))


def sep_token_count(tokenizer) -> int:
    ids = tokenizer.encode(DOC_SEPARATOR, add_special_tokens=False)
    if hasattr(ids, "ids"):
        ids = list(ids.ids)
    return len(list(ids))


def neighborhood_decision(acc: float, csv_exact: float, valid_rate: float, budget_ok: bool) -> dict[str, Any]:
    acc_gain = acc - 0.625
    cov_gain = csv_exact - 0.525
    above_random = acc > 0.325
    valid_ok = valid_rate >= 0.95
    acc_10 = acc_gain >= 0.10 - 1e-12
    cov_10 = cov_gain >= 0.10 - 1e-12
    promising = (acc_10 or cov_10) and above_random and valid_ok and budget_ok
    return {
        "accuracy_improvement_ge_10pp": acc_10,
        "coverage_improvement_ge_10pp": cov_10,
        "accuracy_above_random": above_random,
        "valid_outputs_ge_95": valid_ok,
        "budget_respected": budget_ok,
        "acc_gain_pp": acc_gain * 100.0,
        "csv_exact_gain_pp": cov_gain * 100.0,
        "accuracy_threshold": 0.725,
        "csv_exact_threshold": 0.625,
        "overall": "Pass" if promising else "Fail",
        "promising": promising,
    }


def interpret(decision: dict[str, Any]) -> dict[str, str]:
    cov = decision["coverage_improvement_ge_10pp"]
    acc = decision["accuracy_improvement_ge_10pp"]
    if cov and acc and decision["promising"]:
        return {
            "primary": "neighborhood_improves_coverage_and_accuracy",
            "next": "Treat BM25 neighborhood expansion as a candidate component of the future selector. Do not access reserved patients.",
        }
    if cov and not acc:
        return {
            "primary": "neighborhood_improves_coverage_not_accuracy",
            "next": "Increased evidence availability without corresponding reader improvement. Recommend a separately approved Qwen2.5-3B comparison.",
        }
    if acc and not cov:
        return {
            "primary": "neighborhood_improves_accuracy_not_measured_coverage",
            "next": "Investigate annotation disagreement and context interactions before making a retrieval claim. Do not assume causation.",
        }
    return {
        "primary": "neighborhood_does_not_improve_coverage_or_accuracy",
        "next": "Keep ordinary BM25 as the strongest simple baseline. Recommend a separately approved 3B capability comparison or a more substantially different selector such as entity-aware or query-conditioned selection. Do not implement either automatically.",
    }


def _register(cfg, status: str, extra: dict[str, Any] | None = None) -> None:
    rid = cfg.fixed_run_id or cfg.experiment_id
    row = {
        "run_id": rid,
        "status": status,
        "experiment_id": cfg.experiment_id,
        "parent_run_id": "context_baseline_pilot_1",
        "artifact_path": f"artifacts/runs/{rid}",
        "metrics_path": f"artifacts/runs/{rid}/metrics.json",
        "predictions_path": f"artifacts/runs/{rid}/predictions.jsonl",
        "config_path": f"artifacts/runs/{rid}/config.yaml",
        "workbook_sheet": "BM25 Neighborhood Pilot 1",
        "zotero_note_key": None,
        "model_revision": cfg.model_revision,
        "dataset_revision": cfg.dataset_revision,
        "overwrite_protected": True,
    }
    if extra:
        row.update(extra)
    upsert_run(row)


def execute_neighborhood_pilot(
    config_path: Path,
    *,
    run_inference: bool | None = None,
    tokenizer=None,
    model=None,
    bm25_selections: list[dict[str, Any]] | None = None,
) -> Path:
    root = project_root()
    cfg = load_config(config_path)
    split = load_split(root / cfg.split_manifest)
    reserved = list(split["reserved_patients"])
    assert_no_reserved(list(split["dev_patients"]), reserved, context="neighborhood split")
    bundle = LongHealthAdapter().load(root / cfg.dataset_path, split)
    assert_no_reserved([i["patient_id"] for i in bundle.items], reserved, context="neighborhood items")

    dest = prepare_run(cfg, dry_run=False, run_id=cfg.fixed_run_id or cfg.experiment_id)
    git = git_status()

    anns_list = load_dev_annotations(
        dataset_path=root / cfg.dataset_path,
        csv_path=root / cfg.annotation_csv,
        items=bundle.items,
        patients=bundle.patients,
        reserved=reserved,
        question_numbers=split["question_numbers"],
    )
    anns = {a.item_id: a for a in anns_list}

    reader_load_s = 0.0
    if tokenizer is None:
        from cac.mlx_infer import load_mlx

        t_reader_load = time.perf_counter()
        model, tokenizer = load_mlx(cfg.model_repo, cfg.model_revision)
        reader_load_s = time.perf_counter() - t_reader_load
    wrapped = wrap_tokenizer(tokenizer)
    chunks_by = chunk_patients(wrapped, bundle.patients, cfg.chunk_size_tokens, cfg.chunk_overlap_tokens)
    all_chunks = []
    for pid in split["dev_patients"]:
        all_chunks.extend(chunks_by[pid])
    assert_no_reserved([c.patient_id for c in all_chunks], reserved, context="neighborhood chunks")

    maps = {}
    chunk_chars = {}
    for pid, chs in chunks_by.items():
        texts = bundle.patients[pid]["texts"]
        for ch in chs:
            key = (pid, ch.text_id)
            if key not in maps:
                maps[key] = wrapped.offset_mapping(texts[ch.text_id])
            a, b = token_span_to_chars(maps[key], ch.start_token, ch.end_token)
            from cac.intervals import CharInterval

            chunk_chars[ch.chunk_id] = CharInterval(ch.text_id, a, b, source="chunk")

    bm25_sels = bm25_selections
    if bm25_sels is None:
        bm25_sels = [
            r
            for r in load_jsonl(root / "artifacts/runs/context_baseline_pilot_1/selections.jsonl")
            if r.get("condition") == "bm25_2048"
        ]
    if len(bm25_sels) != len(bundle.items):
        raise RuntimeError(f"Expected {len(bundle.items)} BM25 selections, found {len(bm25_sels)}")

    prox_rows = []
    for sel in bm25_sels:
        item = next(i for i in bundle.items if i["item_id"] == sel["item_id"])
        pid = item["patient_id"]
        prox_rows.append(
            proximity_for_views(item, chunks_by[pid], sel.get("chunk_ids") or [], chunk_chars, anns[item["item_id"]])
        )
    proximity = aggregate_annotation_proximity(prox_rows)
    _write_json(dest / "proximity_diagnostic.json", proximity)

    passed = bool(proximity["precondition_passed"])
    do_infer = cfg.execute_inference if run_inference is None else run_inference
    if not passed:
        metrics = {
            "experiment_id": cfg.experiment_id,
            "timestamp_utc": datetime.now(timezone.utc).isoformat(),
            "dev_patients": split["dev_patients"],
            "reserved_patients_accessed": False,
            "git_before_run": git,
            "parent_bm25_run": "context_baseline_pilot_1",
            "chunking": {"chunk_size_tokens": cfg.chunk_size_tokens, "chunk_overlap_tokens": cfg.chunk_overlap_tokens},
            "context_budget_tokens": cfg.context_budget_tokens,
            "proximity_diagnostic": {k: v for k, v in proximity.items() if k != "csv"} | {
                "csv": {k: v for k, v in proximity["csv"].items() if k != "items"}
            },
            "precondition": {
                "passed": False,
                "min_gains": PRECONDITION_MIN_DISTANCE1_GAINS,
                "n_distance1_full_coverage_gains_csv": proximity["n_distance1_full_coverage_gains_csv"],
                "reason": (
                    "Fewer than four development questions could gain full CSV exact-evidence coverage "
                    "by adding a distance-1 neighboring chunk to the saved BM25 selection."
                ),
            },
            "inference_performed": False,
            "decision": {
                "overall": "Stopped precondition",
                "promising": False,
                "accuracy_improvement_ge_10pp": False,
                "coverage_improvement_ge_10pp": False,
                "accuracy_above_random": None,
                "valid_outputs_ge_95": None,
                "budget_respected": None,
            },
            "interpretation": {
                "primary": "immediate_neighbor_expansion_unlikely_to_meet_10pp_coverage_threshold",
                "next": (
                    "Keep ordinary BM25 as the strongest simple baseline. Recommend a separately approved "
                    "3B capability comparison or a more substantially different selector such as entity-aware "
                    "or query-conditioned selection. Do not implement either automatically."
                ),
            },
            "groq_called": False,
            "different_reader": False,
            "config_hash": config_hash(cfg),
        }
        _write_json(dest / "metrics.json", metrics)
        _write_json(dest / "timing.json", {"inference_performed": False, "warmup": []})
        (dest / "summary.md").write_text(
            f"# bm25_neighborhood_pilot_1_qwen25_1p5b\n\n"
            f"Status: stopped_precondition\n"
            f"CSV BM25 misses: {proximity['csv']['n_misses']}/40\n"
            f"Distance-1 full-coverage gains: {proximity['n_distance1_full_coverage_gains_csv']}\n"
            f"Precondition requires {PRECONDITION_MIN_DISTANCE1_GAINS}. Inference was not run.\n"
            f"Groq: no. Reserved patients: no.\n"
        )
        _write_json(
            dest / "status.json",
            {
                "run_id": cfg.fixed_run_id or cfg.experiment_id,
                "status": "stopped_precondition",
                "inference_performed": False,
                "groq_called": False,
                "reserved_patients_accessed": False,
            },
        )
        write_checksums(dest)
        _register(cfg, "stopped_precondition")
        return dest

    if not do_infer:
        _write_json(
            dest / "status.json",
            {
                "run_id": cfg.fixed_run_id or cfg.experiment_id,
                "status": "precondition_passed_inference_skipped",
                "inference_performed": False,
                "groq_called": False,
            },
        )
        write_checksums(dest)
        _register(cfg, "precondition_passed_inference_skipped")
        return dest

    from cac.mlx_infer import generate_one

    if model is None:
        raise RuntimeError("Reader model was not loaded; cannot run neighborhood inference")
    sep_n = sep_token_count(tokenizer)
    budget = cfg.context_budget_tokens

    warmup = []
    warm_item = bundle.items[0]
    warm_docs = join_chunks(chunks_by[warm_item["patient_id"]][:1], DOC_SEPARATOR) if chunks_by[warm_item["patient_id"]] else "warmup"
    for i in range(3):
        gen = generate_one(model, tokenizer, warm_item, documents=warm_docs, max_tokens=8)
        warmup.append({"i": i, "latency_s": gen.get("end_to_end_latency_s"), "technical_error": gen.get("technical_error")})

    selections = []
    predictions = []
    cov_rows = []
    sel_times = []
    gen_times = []
    e2e_times = []
    budget_ok = True

    for item in bundle.items:
        t_e2e = time.perf_counter()
        pid = item["patient_id"]
        chs = chunks_by[pid]
        ts = time.perf_counter()
        result = select_bm25_neighbor_1(item, chs, budget, sep_n, DOC_SEPARATOR)
        sel_times.append(time.perf_counter() - ts)
        if result.context_tokens > budget:
            budget_ok = False
        gen = generate_one(model, tokenizer, item, documents=result.selected_text, max_tokens=cfg.max_tokens)
        gen_times.append(gen.get("end_to_end_latency_s") or 0.0)
        e2e_times.append(time.perf_counter() - t_e2e)
        scored = score_prediction(item, gen.get("raw_output"), gen.get("technical_error"))
        sel = {
            "condition": "bm25_neighbor_1_2048",
            "item_id": item["item_id"],
            "patient_id": pid,
            "question_no": item["question_no"],
            "budget": budget,
            "document_context_tokens": result.context_tokens,
            "n_chunks": len(result.selected_chunk_ids),
            "chunk_ids": result.selected_chunk_ids,
            "selected_text_ids": result.selected_document_ids,
            "reordered_to_repository_order": True,
            "provenance": result.metadata.get("provenance"),
            "bm25_ranks": result.metadata.get("bm25_ranks"),
            "gold_used_during_selection": False,
            **result.evidence,
        }
        selections.append(sel)
        chosen = selected_char_intervals(sel, chunk_chars)
        views = coverage_views(anns[item["item_id"]], chosen, item["evidence_text_ids"], result.selected_document_ids)
        cov_rows.append({"item_id": item["item_id"], "patient_id": pid, **views})
        cat = assign_span_category(
            correct=bool(scored["correct"]),
            validity=str(scored["validity"]),
            technical_error=scored["technical_error"],
            gold_document_included=bool(views["csv"]["gold_document_included"]),
            any_interval_overlap=bool(views["csv"]["any_interval_overlap"]),
            full_intervals_covered=bool(views["csv"]["full_intervals_covered"]),
            annotation_ok=True,
        )
        predictions.append(
            {
                **sel,
                "gold_letter": scored["gold"],
                "parsed_letter": scored["pred"],
                "output_validity": scored["validity"],
                "correct": scored["correct"],
                "technical_error": scored["technical_error"],
                "raw_output": gen.get("raw_output"),
                "prompt_tokens": gen.get("prompt_tokens"),
                "generation_tokens": gen.get("generation_tokens"),
                "end_to_end_latency_s": gen.get("end_to_end_latency_s"),
                "peak_metal_memory_gb": gen.get("peak_metal_memory_gb"),
                "selection_s": sel_times[-1],
                "e2e_s": e2e_times[-1],
                "span_category": cat,
                "csv_full": views["csv"]["full_intervals_covered"],
                "json_full": views["json"]["full_intervals_covered"],
                "annotation_agree": views["annotation_agree"],
            }
        )

    agg = aggregate_accuracy(
        [
            {
                "item_id": p["item_id"],
                "patient_id": p["patient_id"],
                "correct": p["correct"],
                "validity": p["output_validity"],
                "technical_error": p["technical_error"],
            }
            for p in predictions
        ]
    )
    sens = aggregate_sensitivity(cov_rows)
    parent_preds = load_jsonl(root / "artifacts/runs/context_baseline_pilot_1/predictions.jsonl")
    bm25_correct = {r["item_id"]: bool(r["correct"]) for r in parent_preds if r.get("condition") == "bm25_2048"}
    neigh_correct = {p["item_id"]: bool(p["correct"]) for p in predictions}
    paired = paired_outcomes(neigh_correct, bm25_correct)

    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    peak_gb = None
    metal = [p.get("peak_metal_memory_gb") for p in predictions if p.get("peak_metal_memory_gb") is not None]
    if metal:
        peak_gb = max(metal)

    acc = agg["accuracy"] or 0.0
    csv_exact = sens["csv"]["exact_evidence_coverage"] or 0.0
    decision = neighborhood_decision(acc, csv_exact, agg["valid_output_rate"] or 0.0, budget_ok)
    branch = interpret(decision)
    cats = count_categories(predictions)
    lo, hi = wilson_interval(agg["n_correct"], agg["n"]) if agg["n"] else (None, None)

    metrics = {
        "experiment_id": cfg.experiment_id,
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "dev_patients": split["dev_patients"],
        "reserved_patients_accessed": False,
        "git_before_run": git,
        "parent_bm25_run": "context_baseline_pilot_1",
        "reader": {
            "repository": cfg.model_repo,
            "revision": cfg.model_revision,
            "prompt_unchanged": True,
            "parser_unchanged": True,
        },
        "chunking": {"chunk_size_tokens": cfg.chunk_size_tokens, "chunk_overlap_tokens": cfg.chunk_overlap_tokens},
        "context_budget_tokens": cfg.context_budget_tokens,
        "proximity_diagnostic": {
            "csv_misses": proximity["csv"]["n_misses"],
            "csv_miss_buckets": proximity["csv"]["miss_buckets"],
            "json_miss_buckets": proximity["json"]["miss_buckets"],
            "agreement_subset": proximity["agreement_subset_csv"],
            "n_distance1_full_coverage_gains_csv": proximity["n_distance1_full_coverage_gains_csv"],
            "precondition_passed": True,
        },
        "reader_accuracy": agg,
        "wilson_95": {"low": lo, "high": hi},
        "document_context_tokens": summarize_numeric([p["document_context_tokens"] for p in predictions]),
        "total_prompt_tokens": summarize_numeric([p["prompt_tokens"] for p in predictions if p.get("prompt_tokens") is not None]),
        "coverage_sensitivity": sens,
        "failure_categories_csv": cats,
        "paired_neighborhood_vs_bm25": paired,
        "timing": {
            "reader_model_load_s": reader_load_s,
            "mean_selection_s": sum(sel_times) / len(sel_times),
            "mean_reader_generation_s": sum(gen_times) / len(gen_times),
            "mean_end_to_end_s": sum(e2e_times) / len(e2e_times),
            "peak_process_max_rss": rss,
            "peak_metal_memory_gb_max": peak_gb,
            "warmup": warmup,
            "warmup_excluded_from_formal_latency": True,
        },
        "decision": decision,
        "interpretation": branch,
        "inference_performed": True,
        "groq_called": False,
        "different_reader": False,
        "parent_runs": list(cfg.parent_run_ids),
        "config_hash": config_hash(cfg),
        "tokenizer_note": "Chunk pool rebuilt with the Qwen reader tokenizer; BM25 rankings reconstructed deterministically; saved BM25 manifests used only for the proximity diagnostic.",
        "limitations": [
            "Development n=40 fictional patients only.",
            "Not a final hardware benchmark.",
            "Neighborhood width is fixed at 1; other widths were not tested.",
            "JSON/CSV span disagreement is reported; no span representation is treated as unquestionably correct.",
        ],
    }
    _write_json(dest / "metrics.json", metrics)
    _write_json(dest / "timing.json", metrics["timing"])
    _write_jsonl(dest / "selections.jsonl", selections)
    _write_jsonl(dest / "predictions.jsonl", predictions)
    _write_jsonl(
        dest / "coverage_sensitivity.jsonl",
        [
            {
                "item_id": r["item_id"],
                "patient_id": r["patient_id"],
                "csv_full": r["csv"]["full_intervals_covered"],
                "json_full": r["json"]["full_intervals_covered"],
                "csv_any": r["csv"]["any_interval_overlap"],
                "json_any": r["json"]["any_interval_overlap"],
                "annotation_agree": r["annotation_agree"],
            }
            for r in cov_rows
        ],
    )
    (dest / "summary.md").write_text(
        f"# bm25_neighborhood_pilot_1_qwen25_1p5b\n\n"
        f"Accuracy: {agg['n_correct']}/{agg['n']} = {agg['accuracy']}\n"
        f"CSV exact coverage: {csv_exact}\n"
        f"JSON exact coverage: {sens['json']['exact_evidence_coverage']}\n"
        f"Decision: {decision['overall']} ({branch['primary']})\n"
        f"Groq: no. Reserved patients: no.\n"
    )
    _write_json(
        dest / "status.json",
        {
            "run_id": cfg.fixed_run_id or cfg.experiment_id,
            "status": "completed",
            "inference_performed": True,
            "groq_called": False,
            "reserved_patients_accessed": False,
        },
    )
    write_checksums(dest)
    _register(cfg, "completed")
    return dest
