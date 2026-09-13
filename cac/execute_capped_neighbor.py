from __future__ import annotations

import gc
import json
import resource
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from cac.annotations import load_dev_annotations
from cac.attribution import assign_span_category, count_categories
from cac.capped_neighbor import BM25_RESERVE_TOKENS, select_bm25_capped_neighbor
from cac.chunking import chunk_patients
from cac.config import config_hash, load_config
from cac.context import join_chunks
from cac.data import LongHealthAdapter, assert_no_reserved, load_split
from cac.diagnostic import load_jsonl, selected_char_intervals, wrap_tokenizer
from cac.evaluate import aggregate_accuracy, score_prediction, summarize_numeric, wilson_interval
from cac.execute_anchor_preserving import set_overlap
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

RUN_ID = "capped_neighbor_bm25_pilot_1"
METHOD_CONDITION = "bm25_capped_neighbor_2048"
READER_1P5B = {
    "name": "qwen25_1p5b",
    "repository": "mlx-community/Qwen2.5-1.5B-Instruct-4bit",
    "revision": "8b403126fc14f14cfc99bb4cfa72ecbc129ea677",
}
READER_3B = {
    "name": "qwen25_3b",
    "repository": "mlx-community/Qwen2.5-3B-Instruct-4bit",
    "revision": "4f83f8f146fdf28b512a06562b671d7af4fab457",
}


def _write_json(path: Path, obj: Any) -> None:
    path.write_text(json.dumps(redact(obj), indent=2) + "\n")


def _write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.write_text("".join(json.dumps(redact(r)) + "\n" for r in rows))


def sep_token_count(tokenizer) -> int:
    ids = tokenizer.encode(DOC_SEPARATOR, add_special_tokens=False)
    if hasattr(ids, "ids"):
        ids = list(ids.ids)
    return len(list(ids))


def precondition_ok(summary: dict[str, Any]) -> tuple[bool, list[str]]:
    fails = []
    if summary.get("n_valid_construction", 0) != 40:
        fails.append("valid_context_construction")
    if summary["context_tokens"]["max"] > 2048:
        fails.append("max_context_tokens")
    if (summary["coverage"]["csv"]["gold_document_included_rate"] or 0) < 0.925 - 1e-12:
        fails.append("supporting_document_inclusion")
    if (summary["coverage"]["csv"]["exact_evidence_coverage"] or 0) < 0.60 - 1e-12:
        fails.append("csv_exact_coverage")
    if summary.get("gold_used_during_selection"):
        fails.append("gold_used_during_selection")
    return (not fails), fails


def apply_decision(*, doc_incl: float, csv_exact: float, budget_ok: bool, accs: list[float], valids: list[float]) -> dict[str, Any]:
    retrieval = doc_incl >= 0.925 - 1e-12 and csv_exact >= 0.60 - 1e-12 and budget_ok
    valid_ok = all(v >= 0.95 - 1e-12 for v in valids) if valids else False
    best = max(accs) if accs else 0.0
    strong = retrieval and best >= 0.725 - 1e-12 and valid_ok
    practical = retrieval and best >= 0.675 - 1e-12 and valid_ok
    if strong:
        overall = "Strong practical pass"
    elif practical:
        overall = "Practical pass"
    elif retrieval:
        overall = "Retrieval pass"
    else:
        overall = "Fail"
    return {
        "retrieval_pass": retrieval,
        "strong_practical_pass": strong,
        "practical_pass": practical,
        "overall": overall,
        "best_reader_accuracy": best,
    }


def _cmap(rows: list[dict[str, Any]], cond: str | None = None) -> dict[str, bool]:
    out = {}
    for r in rows:
        if cond is not None and r.get("condition") != cond:
            continue
        out[r["item_id"]] = bool(r["correct"])
    return out


def execute_capped_neighbor_pilot(
    config_path: Path,
    *,
    tokenizer=None,
    generate_fn=None,
    skip_model_load: bool = False,
) -> Path:
    root = project_root()
    cfg = load_config(config_path)
    split = load_split(root / cfg.split_manifest)
    reserved = list(split["reserved_patients"])
    assert_no_reserved(list(split["dev_patients"]), reserved, context="capped-neighbor split")
    bundle = LongHealthAdapter().load(root / cfg.dataset_path, split)
    assert_no_reserved([i["patient_id"] for i in bundle.items], reserved, context="capped-neighbor items")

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

        tokenizer = AutoTokenizer.from_pretrained(READER_1P5B["repository"], revision=READER_1P5B["revision"])
    wrapped = wrap_tokenizer(tokenizer)
    chunks_by = chunk_patients(wrapped, bundle.patients, cfg.chunk_size_tokens, cfg.chunk_overlap_tokens)
    assert_no_reserved([c.patient_id for chs in chunks_by.values() for c in chs], reserved, context="capped-neighbor chunks")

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
    n_valid = 0
    for item in bundle.items:
        t0 = time.perf_counter()
        pid = item["patient_id"]
        chs = chunks_by[pid]
        ranked = rank_bm25(chs, item["question"])
        result = select_bm25_capped_neighbor(item, chs, budget, sep_n, DOC_SEPARATOR, ranked=ranked)
        sel_times.append(time.perf_counter() - t0)
        if result.metadata.get("gold_used_during_selection"):
            gold_used = True
        if result.metadata.get("valid_construction") and result.context_tokens <= budget and result.selected_chunk_ids:
            n_valid += 1
        new_ids = set(result.selected_chunk_ids)
        roles = {p["chunk_id"]: p["role"] for p in result.metadata.get("provenance") or []}
        n_neighbor = sum(1 for cid in new_ids if roles.get(cid) in {"prev", "next"})
        bm25_ids = set(bm25_sels[item["item_id"]].get("chunk_ids") or [])
        neigh_ids = set(neigh_sels[item["item_id"]].get("chunk_ids") or [])
        sel = {
            "condition": METHOD_CONDITION,
            "item_id": item["item_id"],
            "patient_id": pid,
            "question_no": item["question_no"],
            "budget": budget,
            "bm25_reserve": BM25_RESERVE_TOKENS,
            "document_context_tokens": result.context_tokens,
            "n_chunks": len(result.selected_chunk_ids),
            "chunk_ids": result.selected_chunk_ids,
            "selected_text_ids": result.selected_document_ids,
            "documents_sha256": documents_sha256(result.selected_text),
            "reordered_to_repository_order": True,
            "gold_used_during_selection": False,
            "n_bm25": result.metadata.get("n_bm25"),
            "n_neighbor": n_neighbor,
            "n_fill": result.metadata.get("n_fill"),
            "n_bm25_preserved": len(new_ids & bm25_ids),
            "n_bm25_displaced": len(bm25_ids - new_ids),
            "overlap_bm25": set_overlap(new_ids, bm25_ids),
            "overlap_neighborhood": set_overlap(new_ids, neigh_ids),
            "provenance": result.metadata.get("provenance"),
            "valid_construction": bool(result.metadata.get("valid_construction")),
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
        "n_valid_construction": n_valid,
        "context_tokens": ctx,
        "budget_ok": budget_ok,
        "coverage": sens,
        "total_bm25_preserved": sum(s["n_bm25_preserved"] for s in selections),
        "total_bm25_displaced": sum(s["n_bm25_displaced"] for s in selections),
        "total_neighbors_added": sum(s["n_neighbor"] for s in selections),
        "mean_neighbors_added": sum(s["n_neighbor"] for s in selections) / len(selections),
        "mean_bm25": sum((s["n_bm25"] or 0) for s in selections) / len(selections),
        "mean_fill": sum((s["n_fill"] or 0) for s in selections) / len(selections),
        "mean_jaccard_bm25": sum((s["overlap_bm25"]["jaccard"] or 0) for s in selections) / len(selections),
        "mean_jaccard_neighborhood": sum((s["overlap_neighborhood"]["jaccard"] or 0) for s in selections) / len(selections),
        "gold_used_during_selection": gold_used,
        "mean_selection_s": sum(sel_times) / len(sel_times),
    }
    passed, fails = precondition_ok(pre_summary)
    _write_json(dest / "precondition.json", {"passed": passed, "failed_conditions": fails, **pre_summary})
    _write_jsonl(dest / "selections.jsonl", selections)
    _write_jsonl(
        dest / "coverage_sensitivity.jsonl",
        [
            {
                "item_id": r["item_id"],
                "patient_id": r["patient_id"],
                "csv_full": r["csv"]["full_intervals_covered"],
                "json_full": r["json"]["full_intervals_covered"],
                "csv_any": r["csv"]["any_interval_overlap"],
                "csv_doc": r["csv"]["gold_document_included"],
                "annotation_agree": r["annotation_agree"],
            }
            for r in cov_rows
        ],
    )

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
            "stage_1_final_selector_attempt": True,
        }
        _write_json(dest / "metrics.json", metrics)
        (dest / "summary.md").write_text(f"# {RUN_ID}\n\nStatus: stopped_precondition\nFailed: {fails}\nInference: no.\n")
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

    parent_1p5b_bm25 = load_jsonl(root / "artifacts/runs/context_baseline_pilot_1/predictions.jsonl")
    parent_1p5b_nb = load_jsonl(root / "artifacts/runs/bm25_neighborhood_pilot_1_qwen25_1p5b/predictions.jsonl")
    parent_1p5b_or = load_jsonl(root / "artifacts/runs/failure_attribution_1_qwen25_1p5b/predictions.jsonl")
    parent_3b = load_jsonl(root / "artifacts/runs/qwen25_3b_reader_comparison_pilot_1/predictions.jsonl")

    reader_results: dict[str, Any] = {}
    all_predictions: list[dict[str, Any]] = []
    readers = [{"name": "dummy", "repository": "dummy", "revision": "dummy"}] if skip_model_load else [READER_1P5B, READER_3B]

    for spec in readers:
        from cac.mlx_infer import generate_one, load_mlx

        if skip_model_load:
            model, tok_reader, load_s = None, tokenizer, 0.0
            gen_fn = generate_fn
        else:
            t_load = time.perf_counter()
            model, tok_reader = load_mlx(spec["repository"], spec["revision"])
            load_s = time.perf_counter() - t_load
            gen_fn = generate_one
        warmup = []
        warm_item = bundle.items[0]
        warm_docs = docs_by[warm_item["item_id"]][:200] or "warmup"
        for i in range(3):
            gen = gen_fn(model, tok_reader, warm_item, documents=warm_docs, max_tokens=8)
            warmup.append({"i": i, "latency_s": gen.get("end_to_end_latency_s"), "technical_error": gen.get("technical_error")})
        predictions = []
        gen_times = []
        e2e_times = []
        for item, sel in zip(bundle.items, selections):
            t_e2e = time.perf_counter()
            docs = docs_by[item["item_id"]]
            gen = gen_fn(model, tok_reader, item, documents=docs, max_tokens=cfg.max_tokens)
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
                "reader": spec["name"],
                "reader_repository": spec["repository"],
                "reader_revision": spec["revision"],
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
        new_map = {p["item_id"]: bool(p["correct"]) for p in predictions}
        if spec["name"] == "qwen25_3b":
            paired = {
                "vs_bm25": compare_binary("capped", new_map, "bm25_3b", _cmap(parent_3b, "bm25_2048")),
                "vs_neighborhood": compare_binary("capped", new_map, "neighborhood_3b", _cmap(parent_3b, "bm25_neighbor_1_2048")),
                "vs_span_oracle": compare_binary("capped", new_map, "span_oracle_3b", _cmap(parent_3b, "span_oracle_padded")),
            }
        else:
            paired = {
                "vs_bm25": compare_binary("capped", new_map, "bm25_1p5b", _cmap(parent_1p5b_bm25, "bm25_2048")),
                "vs_neighborhood": compare_binary("capped", new_map, "neighborhood_1p5b", _cmap(parent_1p5b_nb, "bm25_neighbor_1_2048")),
                "vs_span_oracle": compare_binary("capped", new_map, "span_oracle_1p5b", _cmap(parent_1p5b_or, "span_oracle_padded")),
            }
        lo, hi = wilson_interval(agg["n_correct"], agg["n"]) if agg["n"] else (None, None)
        metal = [p.get("peak_metal_memory_gb") for p in predictions if p.get("peak_metal_memory_gb") is not None]
        reader_results[spec["name"]] = {
            "reader": spec,
            "reader_accuracy": agg,
            "wilson_95": {"low": lo, "high": hi},
            "output_classes": {
                "valid": sum(1 for p in predictions if p["output_class"] == "valid"),
                "invalid": sum(1 for p in predictions if p["output_class"] == "invalid"),
                "ambiguous": sum(1 for p in predictions if p["output_class"] == "ambiguous"),
            },
            "total_prompt_tokens": summarize_numeric([p["prompt_tokens"] for p in predictions if p.get("prompt_tokens") is not None]),
            "generation_time_s": summarize_numeric(gen_times),
            "end_to_end_time_s": summarize_numeric(e2e_times),
            "model_load_s": load_s,
            "failure_categories_csv": count_categories(predictions),
            "paired": paired,
            "timing": {
                "model_load_s": load_s,
                "warmup": warmup,
                "warmup_excluded_from_formal_latency": True,
                "peak_process_max_rss": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                "peak_metal_memory_gb_max": max(metal) if metal else None,
            },
        }
        all_predictions.extend(predictions)
        if not skip_model_load:
            del model
            gc.collect()
            try:
                import mlx.core as mx

                mx.clear_cache()
            except Exception:
                pass

    csv_exact = sens["csv"]["exact_evidence_coverage"] or 0.0
    doc_incl = sens["csv"]["gold_document_included_rate"] or 0.0
    accs = [reader_results[k]["reader_accuracy"]["accuracy"] or 0.0 for k in reader_results]
    valids = [reader_results[k]["reader_accuracy"]["valid_output_rate"] or 0.0 for k in reader_results]
    decision = apply_decision(doc_incl=doc_incl, csv_exact=csv_exact, budget_ok=budget_ok, accs=accs, valids=valids)
    metrics = {
        "experiment_id": cfg.experiment_id,
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "dev_patients": split["dev_patients"],
        "reserved_patients_accessed": False,
        "git_before_run": git,
        "prompt_template_version": PROMPT_ID,
        "precondition": {"passed": True, "failed_conditions": []},
        "offline": pre_summary,
        "document_context_tokens": ctx,
        "mean_selection_s": pre_summary["mean_selection_s"],
        "coverage_sensitivity": sens,
        "readers": reader_results,
        "decision": decision,
        "stage_1_final_selector_attempt": True,
        "groq_called": False,
        "config_hash": config_hash(cfg),
        "limitations": [
            "Development n=40 only.",
            "Final selector-development experiment on these 40 questions.",
            "Decision rules are development-stage and do not imply generalization.",
        ],
    }
    _write_json(dest / "metrics.json", metrics)
    _write_json(dest / "timing.json", {k: v.get("timing") for k, v in reader_results.items()})
    _write_jsonl(dest / "predictions.jsonl", all_predictions)
    lines = [f"# {RUN_ID}", "", f"Decision: {decision['overall']}", f"CSV exact: {csv_exact}", f"Doc inclusion: {doc_incl}"]
    for name, rr in reader_results.items():
        a = rr["reader_accuracy"]
        lines.append(f"{name}: {a['n_correct']}/{a['n']} = {a['accuracy']}")
    lines.append("Groq: no. Reserved: no.")
    (dest / "summary.md").write_text("\n".join(lines) + "\n")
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
            "parent_run_id": "context_baseline_pilot_1",
            "artifact_path": f"artifacts/runs/{cfg.fixed_run_id or RUN_ID}",
            "metrics_path": f"artifacts/runs/{cfg.fixed_run_id or RUN_ID}/metrics.json",
            "predictions_path": f"artifacts/runs/{cfg.fixed_run_id or RUN_ID}/predictions.jsonl",
            "config_path": f"artifacts/runs/{cfg.fixed_run_id or RUN_ID}/config.yaml",
            "workbook_sheet": "Capped Neighbor BM25 Pilot 1",
            "zotero_note_key": None,
            "model_revision": READER_1P5B["revision"],
            "dataset_revision": cfg.dataset_revision,
            "overwrite_protected": True,
        }
    )
    return dest
