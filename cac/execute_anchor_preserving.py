from __future__ import annotations

import json
import resource
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from cac.anchor_preserving import ANCHOR_BUDGET_TOKENS, select_bm25_anchor_preserving_neighbor
from cac.annotations import load_dev_annotations
from cac.attribution import assign_span_category, count_categories
from cac.chunking import chunk_patients
from cac.config import config_hash, load_config
from cac.context import join_chunks
from cac.data import LongHealthAdapter, assert_no_reserved, load_split
from cac.diagnostic import load_jsonl, selected_char_intervals, wrap_tokenizer
from cac.evaluate import aggregate_accuracy, score_prediction, summarize_numeric, wilson_interval
from cac.execute_reader_comparison import output_class
from cac.frozen import documents_sha256
from cac.neighborhood import rank_bm25
from cac.offsets import token_span_to_chars
from cac.paired import compare_binary
from cac.paths import project_root
from cac.prompts import DOC_SEPARATOR, PROMPT_ID
from cac.registry import upsert_run
from cac.run import git_status, prepare_run, write_checksums
from cac.secrets import redact
from cac.sensitivity import aggregate_sensitivity, coverage_views
from cac.span_oracle import count_prompt_tokens

READER_3B = {
    "repository": "mlx-community/Qwen2.5-3B-Instruct-4bit",
    "revision": "4f83f8f146fdf28b512a06562b671d7af4fab457",
}
RUN_ID = "bm25_anchor_preserving_neighbor_pilot_1_qwen25_3b"


def _write_json(path: Path, obj: Any) -> None:
    path.write_text(json.dumps(redact(obj), indent=2) + "\n")


def _write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.write_text("".join(json.dumps(redact(r)) + "\n" for r in rows))


def sep_token_count(tokenizer) -> int:
    ids = tokenizer.encode(DOC_SEPARATOR, add_special_tokens=False)
    if hasattr(ids, "ids"):
        ids = list(ids.ids)
    return len(list(ids))


def set_overlap(a: set[str], b: set[str]) -> dict[str, Any]:
    inter = a & b
    union = a | b
    return {
        "n_a": len(a),
        "n_b": len(b),
        "n_intersection": len(inter),
        "n_union": len(union),
        "jaccard": (len(inter) / len(union)) if union else None,
        "n_a_only": len(a - b),
        "n_b_only": len(b - a),
    }


def precondition_ok(summary: dict[str, Any]) -> tuple[bool, list[str]]:
    fails = []
    if summary["context_tokens"]["max"] > 2048:
        fails.append("max_context_tokens")
    if (summary["coverage"]["csv"]["gold_document_included_rate"] or 0) < 0.925 - 1e-12:
        fails.append("supporting_document_inclusion")
    if (summary["coverage"]["csv"]["exact_evidence_coverage"] or 0) < 0.675 - 1e-12:
        fails.append("csv_exact_coverage")
    if (summary["coverage"]["agreement_subset_csv"]["exact_evidence_coverage"] or 0) < 0.692 - 1e-12:
        fails.append("agreement_subset_coverage")
    if summary.get("gold_used_during_selection"):
        fails.append("gold_used_during_selection")
    return (not fails), fails


def apply_decision(*, acc: float, doc_incl: float, csv_exact: float, valid: float, budget_ok: bool, vs_neigh: float) -> dict[str, Any]:
    strong = (
        acc >= 0.725 - 1e-12
        and doc_incl >= 0.925 - 1e-12
        and csv_exact >= 0.675 - 1e-12
        and valid >= 0.95 - 1e-12
        and budget_ok
    )
    practical = (
        acc >= 0.675 - 1e-12
        and vs_neigh >= -1e-12
        and doc_incl >= 0.925 - 1e-12
        and csv_exact >= 0.675 - 1e-12
        and valid >= 0.95 - 1e-12
        and budget_ok
    )
    fail = (
        acc < 0.675 - 1e-12
        or doc_incl < 0.925 - 1e-12
        or csv_exact < 0.675 - 1e-12
        or valid < 0.95 - 1e-12
        or not budget_ok
    )
    if strong:
        overall = "Strong pass"
    elif practical:
        overall = "Practical pass"
    else:
        overall = "Fail"
    return {
        "strong_pass": strong,
        "practical_pass": practical,
        "fail": fail,
        "overall": overall,
    }


def execute_anchor_preserving_pilot(
    config_path: Path,
    *,
    tokenizer=None,
    model=None,
    generate_fn=None,
    skip_model_load: bool = False,
) -> Path:
    root = project_root()
    cfg = load_config(config_path)
    split = load_split(root / cfg.split_manifest)
    reserved = list(split["reserved_patients"])
    assert_no_reserved(list(split["dev_patients"]), reserved, context="anchor-preserving split")
    bundle = LongHealthAdapter().load(root / cfg.dataset_path, split)
    assert_no_reserved([i["patient_id"] for i in bundle.items], reserved, context="anchor-preserving items")

    dest = prepare_run(cfg, dry_run=False, run_id=cfg.fixed_run_id or RUN_ID)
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

    if tokenizer is None:
        from transformers import AutoTokenizer

        tokenizer = AutoTokenizer.from_pretrained(cfg.model_repo, revision=cfg.model_revision)
    wrapped = wrap_tokenizer(tokenizer)
    chunks_by = chunk_patients(wrapped, bundle.patients, cfg.chunk_size_tokens, cfg.chunk_overlap_tokens)
    assert_no_reserved([c.patient_id for chs in chunks_by.values() for c in chs], reserved, context="anchor-preserving chunks")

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

    sep_n = sep_token_count(tokenizer)
    budget = cfg.context_budget_tokens
    bm25_sels = {
        r["item_id"]: r
        for r in load_jsonl(root / "artifacts/runs/context_baseline_pilot_1/selections.jsonl")
        if r.get("condition") == "bm25_2048"
    }
    neigh_sels = {r["item_id"]: r for r in load_jsonl(root / "artifacts/runs/bm25_neighborhood_pilot_1_qwen25_1p5b/selections.jsonl")}

    selections = []
    cov_rows = []
    sel_times = []
    gold_used = False
    for item in bundle.items:
        t0 = time.perf_counter()
        pid = item["patient_id"]
        chs = chunks_by[pid]
        ranked = rank_bm25(chs, item["question"])
        result = select_bm25_anchor_preserving_neighbor(
            item, chs, budget, sep_n, DOC_SEPARATOR, ranked=ranked, anchor_budget=ANCHOR_BUDGET_TOKENS
        )
        sel_times.append(time.perf_counter() - t0)
        if result.metadata.get("gold_used_during_selection"):
            gold_used = True
        bm25_ids = set(bm25_sels[item["item_id"]].get("chunk_ids") or [])
        neigh_ids = set(neigh_sels[item["item_id"]].get("chunk_ids") or [])
        new_ids = set(result.selected_chunk_ids)
        roles = {p["chunk_id"]: p["role"] for p in result.metadata.get("provenance") or []}
        n_neighbor = sum(1 for cid in new_ids if roles.get(cid) in {"prev", "next"})
        n_anchor = sum(1 for cid in new_ids if roles.get(cid) == "anchor")
        n_fill = sum(1 for cid in new_ids if roles.get(cid) == "fill")
        preserved = new_ids & bm25_ids
        displaced = bm25_ids - new_ids
        sel = {
            "condition": "bm25_anchor_preserving_neighbor_2048",
            "item_id": item["item_id"],
            "patient_id": pid,
            "question_no": item["question_no"],
            "budget": budget,
            "anchor_budget": ANCHOR_BUDGET_TOKENS,
            "document_context_tokens": result.context_tokens,
            "n_chunks": len(result.selected_chunk_ids),
            "chunk_ids": result.selected_chunk_ids,
            "selected_text_ids": result.selected_document_ids,
            "documents_sha256": documents_sha256(result.selected_text),
            "reordered_to_repository_order": True,
            "gold_used_during_selection": False,
            "n_anchor": n_anchor,
            "n_neighbor": n_neighbor,
            "n_fill": n_fill,
            "n_bm25_preserved": len(preserved),
            "n_bm25_displaced": len(displaced),
            "overlap_bm25": set_overlap(new_ids, bm25_ids),
            "overlap_neighborhood": set_overlap(new_ids, neigh_ids),
            "provenance": result.metadata.get("provenance"),
            **result.evidence,
        }
        selections.append(sel)
        chosen = selected_char_intervals(sel, chunk_chars)
        views = coverage_views(anns[item["item_id"]], chosen, item["evidence_text_ids"], result.selected_document_ids)
        cov_rows.append({"item_id": item["item_id"], "patient_id": pid, **views})

    sens = aggregate_sensitivity(cov_rows)
    ctx = summarize_numeric([s["document_context_tokens"] for s in selections])
    budget_ok = (ctx["max"] or 0) <= budget
    pre_summary = {
        "n": len(selections),
        "context_tokens": ctx,
        "budget_ok": budget_ok,
        "coverage": sens,
        "total_bm25_preserved": sum(s["n_bm25_preserved"] for s in selections),
        "total_bm25_displaced": sum(s["n_bm25_displaced"] for s in selections),
        "total_neighbors_added": sum(s["n_neighbor"] for s in selections),
        "total_anchors": sum(s["n_anchor"] for s in selections),
        "total_fill": sum(s["n_fill"] for s in selections),
        "mean_bm25_preserved": sum(s["n_bm25_preserved"] for s in selections) / len(selections),
        "mean_bm25_displaced": sum(s["n_bm25_displaced"] for s in selections) / len(selections),
        "mean_neighbors_added": sum(s["n_neighbor"] for s in selections) / len(selections),
        "mean_anchors": sum(s["n_anchor"] for s in selections) / len(selections),
        "mean_fill": sum(s["n_fill"] for s in selections) / len(selections),
        "mean_jaccard_bm25": sum((s["overlap_bm25"]["jaccard"] or 0) for s in selections) / len(selections),
        "mean_jaccard_neighborhood": sum((s["overlap_neighborhood"]["jaccard"] or 0) for s in selections) / len(selections),
        "gold_used_during_selection": gold_used,
        "mean_selection_s": sum(sel_times) / len(sel_times),
    }
    passed, fails = precondition_ok(pre_summary)
    _write_json(dest / "precondition.json", {"passed": passed, "failed_conditions": fails, **pre_summary})
    _write_jsonl(dest / "selections.jsonl", selections)
    slim_cov = [
        {
            "item_id": r["item_id"],
            "patient_id": r["patient_id"],
            "csv_full": r["csv"]["full_intervals_covered"],
            "json_full": r["json"]["full_intervals_covered"],
            "csv_any": r["csv"]["any_interval_overlap"],
            "json_any": r["json"]["any_interval_overlap"],
            "csv_doc": r["csv"]["gold_document_included"],
            "annotation_agree": r["annotation_agree"],
        }
        for r in cov_rows
    ]
    _write_jsonl(dest / "coverage_sensitivity.jsonl", slim_cov)

    if not passed:
        metrics = {
            "experiment_id": cfg.experiment_id,
            "timestamp_utc": datetime.now(timezone.utc).isoformat(),
            "inference_performed": False,
            "precondition": {"passed": False, "failed_conditions": fails},
            "offline": pre_summary,
            "git_before_run": git,
            "groq_called": False,
            "reserved_patients_accessed": False,
            "config_hash": config_hash(cfg),
        }
        _write_json(dest / "metrics.json", metrics)
        (dest / "summary.md").write_text(
            f"# {RUN_ID}\n\nStatus: stopped_precondition\nFailed: {fails}\nInference: no.\n"
        )
        _write_json(
            dest / "status.json",
            {
                "run_id": cfg.fixed_run_id or RUN_ID,
                "status": "stopped_precondition",
                "inference_performed": False,
                "groq_called": False,
                "reserved_patients_accessed": False,
            },
        )
        write_checksums(dest)
        return dest

    docs_by = {}
    for s in selections:
        chs = chunks_by[s["patient_id"]]
        by_id = {c.chunk_id: c for c in chs}
        ordered = [by_id[i] for i in s["chunk_ids"]]
        docs_by[s["item_id"]] = join_chunks(ordered, DOC_SEPARATOR)

    load_s = 0.0
    if skip_model_load:
        if generate_fn is None:
            raise RuntimeError("generate_fn required when skip_model_load")
        tok_reader = tokenizer
        model = None
    else:
        from cac.mlx_infer import generate_one, load_mlx

        t_load = time.perf_counter()
        model, tok_reader = load_mlx(cfg.model_repo, cfg.model_revision)
        load_s = time.perf_counter() - t_load
        generate_fn = generate_one

    warmup = []
    warm_item = bundle.items[0]
    warm_docs = docs_by[warm_item["item_id"]][:200] or "warmup"
    for i in range(3):
        gen = generate_fn(model, tok_reader, warm_item, documents=warm_docs, max_tokens=8)
        warmup.append({"i": i, "latency_s": gen.get("end_to_end_latency_s"), "technical_error": gen.get("technical_error")})

    predictions = []
    gen_times = []
    e2e_times = []
    for item, sel in zip(bundle.items, selections):
        t_e2e = time.perf_counter()
        docs = docs_by[item["item_id"]]
        gen = generate_fn(model, tok_reader, item, documents=docs, max_tokens=cfg.max_tokens)
        scored = score_prediction(item, gen.get("raw_output"), gen.get("technical_error"))
        views = next(r for r in cov_rows if r["item_id"] == item["item_id"])
        cat = assign_span_category(
            correct=bool(scored["correct"]),
            validity=str(scored["validity"]),
            technical_error=scored["technical_error"],
            gold_document_included=bool(views["csv"]["gold_document_included"]),
            any_interval_overlap=bool(views["csv"]["any_interval_overlap"]),
            full_intervals_covered=bool(views["csv"]["full_intervals_covered"]),
            annotation_ok=True,
        )
        prompt_tok = gen.get("prompt_tokens")
        if prompt_tok is None:
            prompt_tok = count_prompt_tokens(tok_reader, item, docs)
        row = {
            **{k: v for k, v in sel.items() if k != "provenance"},
            "gold_letter": scored["gold"],
            "parsed_letter": scored["pred"],
            "output_validity": scored["validity"],
            "output_class": output_class(gen.get("raw_output")),
            "correct": scored["correct"],
            "technical_error": scored["technical_error"],
            "raw_output": gen.get("raw_output"),
            "prompt_tokens": prompt_tok,
            "generation_tokens": gen.get("generation_tokens"),
            "reader_generation_s": gen.get("end_to_end_latency_s"),
            "end_to_end_latency_s": time.perf_counter() - t_e2e,
            "peak_metal_memory_gb": gen.get("peak_metal_memory_gb"),
            "span_category": cat,
            "csv_full": views["csv"]["full_intervals_covered"],
            "annotation_agree": views["annotation_agree"],
        }
        predictions.append(row)
        gen_times.append(row["reader_generation_s"] or 0.0)
        e2e_times.append(row["end_to_end_latency_s"])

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
    parent_3b = load_jsonl(root / "artifacts/runs/qwen25_3b_reader_comparison_pilot_1/predictions.jsonl")
    new_map = {p["item_id"]: bool(p["correct"]) for p in predictions}

    def cmap(cond: str) -> dict[str, bool]:
        return {r["item_id"]: bool(r["correct"]) for r in parent_3b if r.get("condition") == cond}

    paired = {
        "vs_bm25": compare_binary("anchor_preserving", new_map, "bm25_3b", cmap("bm25_2048")),
        "vs_neighborhood": compare_binary("anchor_preserving", new_map, "neighborhood_3b", cmap("bm25_neighbor_1_2048")),
        "vs_span_oracle": compare_binary("anchor_preserving", new_map, "span_oracle_3b", cmap("span_oracle_padded")),
    }
    acc = agg["accuracy"] or 0.0
    csv_exact = sens["csv"]["exact_evidence_coverage"] or 0.0
    doc_incl = sens["csv"]["gold_document_included_rate"] or 0.0
    valid = agg["valid_output_rate"] or 0.0
    vs_neigh = paired["vs_neighborhood"]["accuracy_diff_pp"] / 100.0
    decision = apply_decision(acc=acc, doc_incl=doc_incl, csv_exact=csv_exact, valid=valid, budget_ok=budget_ok, vs_neigh=vs_neigh)
    cats = count_categories(predictions)
    lo, hi = wilson_interval(agg["n_correct"], agg["n"]) if agg["n"] else (None, None)
    metal = [p.get("peak_metal_memory_gb") for p in predictions if p.get("peak_metal_memory_gb") is not None]
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    metrics = {
        "experiment_id": cfg.experiment_id,
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "dev_patients": split["dev_patients"],
        "reserved_patients_accessed": False,
        "git_before_run": git,
        "prompt_template_version": PROMPT_ID,
        "reader": {"repository": cfg.model_repo, "revision": cfg.model_revision},
        "precondition": {"passed": True, "failed_conditions": []},
        "offline": pre_summary,
        "reader_accuracy": agg,
        "wilson_95": {"low": lo, "high": hi},
        "output_classes": {
            "valid": sum(1 for p in predictions if p["output_class"] == "valid"),
            "invalid": sum(1 for p in predictions if p["output_class"] == "invalid"),
            "ambiguous": sum(1 for p in predictions if p["output_class"] == "ambiguous"),
        },
        "document_context_tokens": ctx,
        "total_prompt_tokens": summarize_numeric([p["prompt_tokens"] for p in predictions if p.get("prompt_tokens") is not None]),
        "generation_time_s": summarize_numeric(gen_times),
        "end_to_end_time_s": summarize_numeric(e2e_times),
        "mean_selection_s": pre_summary["mean_selection_s"],
        "model_load_s": load_s,
        "coverage_sensitivity": sens,
        "failure_categories_csv": cats,
        "paired": paired,
        "decision": decision,
        "timing": {
            "model_load_s": load_s,
            "warmup": warmup,
            "warmup_excluded_from_formal_latency": True,
            "peak_process_max_rss": rss,
            "peak_metal_memory_gb_max": max(metal) if metal else None,
        },
        "groq_called": False,
        "config_hash": config_hash(cfg),
        "limitations": [
            "Development n=40 only.",
            "Fixed packing rule; no hyperparameter search.",
            "Decision rules are development-stage and do not imply generalization.",
        ],
    }
    _write_json(dest / "metrics.json", metrics)
    _write_json(dest / "timing.json", metrics["timing"])
    _write_jsonl(dest / "predictions.jsonl", predictions)
    (dest / "summary.md").write_text(
        f"# {RUN_ID}\n\nAccuracy: {agg['n_correct']}/{agg['n']} = {agg['accuracy']}\n"
        f"CSV exact: {csv_exact}\nDoc inclusion: {doc_incl}\nDecision: {decision['overall']}\n"
        f"Groq: no. Reserved: no.\n"
    )
    _write_json(
        dest / "status.json",
        {
            "run_id": cfg.fixed_run_id or RUN_ID,
            "status": "completed",
            "inference_performed": True,
            "groq_called": False,
            "reserved_patients_accessed": False,
        },
    )
    write_checksums(dest)
    upsert_run(
        {
            "run_id": cfg.fixed_run_id or RUN_ID,
            "status": "completed",
            "experiment_id": cfg.experiment_id,
            "parent_run_id": "qwen25_3b_reader_comparison_pilot_1",
            "artifact_path": f"artifacts/runs/{cfg.fixed_run_id or RUN_ID}",
            "metrics_path": f"artifacts/runs/{cfg.fixed_run_id or RUN_ID}/metrics.json",
            "predictions_path": f"artifacts/runs/{cfg.fixed_run_id or RUN_ID}/predictions.jsonl",
            "config_path": f"artifacts/runs/{cfg.fixed_run_id or RUN_ID}/config.yaml",
            "workbook_sheet": "Anchor-Preserving Neighborhood Pilot 1",
            "zotero_note_key": None,
            "model_revision": cfg.model_revision,
            "dataset_revision": cfg.dataset_revision,
            "overwrite_protected": True,
        }
    )
    return dest
