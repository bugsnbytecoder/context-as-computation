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
from cac.context import join_chunks, select_dense
from cac.coverage import item_coverage
from cac.data import LongHealthAdapter, assert_no_reserved, load_split
from cac.diagnostic import load_jsonl, selected_char_intervals, wrap_tokenizer
from cac.embeddings import BGEBackend, EmbeddingCache, assert_query_has_no_answers, index_chunks
from cac.evaluate import aggregate_accuracy, score_prediction, summarize_numeric, wilson_interval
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


def dense_decision(acc: float, csv_exact: float, valid_rate: float, budget_ok: bool) -> dict[str, Any]:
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
        "overall": "Pass" if promising else "Fail",
        "promising": promising,
    }


def interpret(decision: dict[str, Any], *, json_exact: float, csv_exact: float, agree_exact: float) -> dict[str, str]:
    disagreement_flips = (csv_exact - 0.525 >= 0.10) != (json_exact - 0.525 >= 0.10)
    if disagreement_flips:
        return {
            "primary": "annotation_disagreement_makes_coverage_conclusion_uncertain",
            "next": "Perform a small manual annotation-quality review on the development subset.",
        }
    if decision["coverage_improvement_ge_10pp"] and decision["accuracy_improvement_ge_10pp"] and decision["promising"]:
        return {
            "primary": "dense_improves_coverage_and_accuracy",
            "next": "Treat dense retrieval as an additional baseline and a potential future selector component. Do not access reserved patients.",
        }
    if decision["coverage_improvement_ge_10pp"] and not decision["accuracy_improvement_ge_10pp"]:
        return {
            "primary": "dense_improves_coverage_not_accuracy",
            "next": "Reader capability or evidence utilization may be limiting. Recommend a separately approved 3B comparison.",
        }
    if not decision["coverage_improvement_ge_10pp"]:
        return {
            "primary": "dense_does_not_improve_coverage",
            "next": "Keep BM25 as the stronger simple baseline. Evaluate a hybrid, entity-aware, or query-conditioned selector later. Do not implement it now.",
        }
    return {
        "primary": "mixed_or_fail_decision_rule",
        "next": "Keep BM25 as the stronger simple baseline unless a later approved experiment changes the comparison.",
    }


def execute_dense_pilot(config_path: Path) -> Path:
    root = project_root()
    cfg = load_config(config_path)
    split = load_split(root / cfg.split_manifest)
    reserved = list(split["reserved_patients"])
    assert_no_reserved(list(split["dev_patients"]), reserved, context="dense split")
    bundle = LongHealthAdapter().load(root / cfg.dataset_path, split)
    assert_no_reserved([i["patient_id"] for i in bundle.items], reserved, context="dense items")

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

    from cac.mlx_infer import generate_one, load_mlx

    t_reader_load = time.perf_counter()
    model, tokenizer = load_mlx(cfg.model_repo, cfg.model_revision)
    reader_load_s = time.perf_counter() - t_reader_load

    import platform as _platform

    device = "mps" if _platform.machine() == "arm64" else "cpu"
    embedder = BGEBackend(revision="5c38ec7c405ec4b44b94cc5a9bb96e735b38267a", device=device)
    embedder.load()
    model_load_s = embedder.load_s or 0.0

    wrapped = wrap_tokenizer(tokenizer)
    chunks_by = chunk_patients(wrapped, bundle.patients, cfg.chunk_size_tokens, cfg.chunk_overlap_tokens)
    all_chunks = []
    for pid in split["dev_patients"]:
        all_chunks.extend(chunks_by[pid])
    assert_no_reserved([c.patient_id for c in all_chunks], reserved, context="dense chunks")

    cache = EmbeddingCache(dest / "embedding_cache.json")
    t_index = time.perf_counter()
    # index per patient to keep ranking same-patient
    vectors_by_pid: dict[str, list[list[float]]] = {}
    index_encode_s = 0.0
    for pid in split["dev_patients"]:
        vecs, elapsed = index_chunks(embedder, chunks_by[pid], reserved=reserved, cache=cache)
        vectors_by_pid[pid] = vecs
        index_encode_s += elapsed
    index_s = time.perf_counter() - t_index
    cache.save()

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

    # documented reader warm-up (not scored)
    warmup = []
    warm_item = bundle.items[0]
    warm_docs = join_chunks(chunks_by[warm_item["patient_id"]][:1], DOC_SEPARATOR) if chunks_by[warm_item["patient_id"]] else "warmup"
    for i in range(3):
        gen = generate_one(model, tokenizer, warm_item, documents=warm_docs, max_tokens=8)
        warmup.append({"i": i, "latency_s": gen.get("end_to_end_latency_s"), "technical_error": gen.get("technical_error")})

    selections = []
    predictions = []
    cov_rows = []
    query_times = []
    rank_times = []
    gen_times = []
    e2e_times = []
    budget_ok = True

    for item in bundle.items:
        t_e2e = time.perf_counter()
        assert_query_has_no_answers(item["question"], item)
        pid = item["patient_id"]
        chs = chunks_by[pid]
        vecs = vectors_by_pid[pid]
        tq = time.perf_counter()
        qvec = embedder.embed([item["question"]], is_query=True)[0]
        query_times.append(time.perf_counter() - tq)
        tr = time.perf_counter()
        result = select_dense(item, chs, vecs, qvec, budget, sep_n, DOC_SEPARATOR)
        rank_times.append(time.perf_counter() - tr)
        if result.context_tokens > budget:
            budget_ok = False
        gen = generate_one(model, tokenizer, item, documents=result.selected_text, max_tokens=cfg.max_tokens)
        gen_times.append(gen.get("end_to_end_latency_s") or 0.0)
        e2e_times.append(time.perf_counter() - t_e2e)
        scored = score_prediction(item, gen.get("raw_output"), gen.get("technical_error"))
        sel = {
            "condition": "dense_2048",
            "item_id": item["item_id"],
            "patient_id": pid,
            "question_no": item["question_no"],
            "budget": budget,
            "document_context_tokens": result.context_tokens,
            "n_chunks": len(result.selected_chunk_ids),
            "chunk_ids": result.selected_chunk_ids,
            "selected_text_ids": result.selected_document_ids,
            "retrieval_ranks": result.metadata.get("retrieval_ranks"),
            "reordered_to_repository_order": True,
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
                "query_embed_s": query_times[-1],
                "rank_s": rank_times[-1],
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
    dense_correct = {p["item_id"]: bool(p["correct"]) for p in predictions}
    paired = paired_outcomes(dense_correct, bm25_correct)

    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    peak_gb = None
    metal = [p.get("peak_metal_memory_gb") for p in predictions if p.get("peak_metal_memory_gb") is not None]
    if metal:
        peak_gb = max(metal)

    acc = agg["accuracy"] or 0.0
    csv_exact = sens["csv"]["exact_evidence_coverage"] or 0.0
    decision = dense_decision(acc, csv_exact, agg["valid_output_rate"] or 0.0, budget_ok)
    branch = interpret(
        decision,
        json_exact=sens["json"]["exact_evidence_coverage"] or 0.0,
        csv_exact=csv_exact,
        agree_exact=sens["agreement_subset_csv"]["exact_evidence_coverage"] or 0.0,
    )

    # BM25 JSON coverage from saved selections, no BM25 rerun
    bm25_sels = [r for r in load_jsonl(root / "artifacts/runs/context_baseline_pilot_1/selections.jsonl") if r.get("condition") == "bm25_2048"]
    bm25_views = []
    for sel in bm25_sels:
        item = next(i for i in bundle.items if i["item_id"] == sel["item_id"])
        chosen = selected_char_intervals(sel, chunk_chars)
        bm25_views.append(coverage_views(anns[item["item_id"]], chosen, item["evidence_text_ids"], sel.get("selected_text_ids") or []))
    bm25_sens = aggregate_sensitivity(bm25_views)

    cats = count_categories(predictions)
    metrics = {
        "experiment_id": cfg.experiment_id,
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "dev_patients": split["dev_patients"],
        "reserved_patients_accessed": False,
        "git_before_run": git,
        "reader": {
            "repository": cfg.model_repo,
            "revision": cfg.model_revision,
            "prompt_unchanged": True,
            "parser_unchanged": True,
        },
        "dense_model": {
            "repository": embedder.model_id,
            "revision": embedder.revision,
            "license": "MIT",
            "parameters": "33.4M (model-card family listing)",
            "max_sequence_length": 512,
            "embedding_dimension": len(vectors_by_pid[split["dev_patients"][0]][0]) if vectors_by_pid[split["dev_patients"][0]] else None,
            "query_instruction": "Represent this sentence for searching relevant passages: ",
            "similarity": "cosine (normalized embeddings, dot product)",
            "normalize_embeddings": True,
            "device": device,
            "sentence_transformers": __import__("sentence_transformers").__version__,
            "torch": __import__("torch").__version__,
        },
        "reader_accuracy": agg,
        "document_context_tokens": summarize_numeric([p["document_context_tokens"] for p in predictions]),
        "total_prompt_tokens": summarize_numeric([p["prompt_tokens"] for p in predictions if p.get("prompt_tokens") is not None]),
        "coverage_sensitivity": sens,
        "bm25_coverage_sensitivity_reanalysis": bm25_sens,
        "failure_categories_csv": cats,
        "paired_dense_vs_bm25": paired,
        "timing": {
            "embedding_model_load_s": model_load_s,
            "reader_model_load_s": reader_load_s,
            "document_indexing_s": index_s,
            "document_encode_s": index_encode_s,
            "mean_query_embed_s": sum(query_times) / len(query_times),
            "mean_rank_s": sum(rank_times) / len(rank_times),
            "mean_reader_generation_s": sum(gen_times) / len(gen_times),
            "mean_end_to_end_s": sum(e2e_times) / len(e2e_times),
            "peak_process_max_rss": rss,
            "peak_metal_memory_gb_max": peak_gb,
            "warmup": warmup,
        },
        "decision": decision,
        "interpretation": branch,
        "groq_called": False,
        "different_reader": False,
        "parent_runs": list(cfg.parent_run_ids),
        "config_hash": config_hash(cfg),
        "limitations": [
            "Development n=40 fictional patients only.",
            "Not a final hardware benchmark.",
            "JSON/CSV span disagreement is reported; no span representation is treated as unquestionably correct.",
            "Dense vs BM25 uses saved BM25 predictions; BM25 was not rerun.",
        ],
    }
    _write_json(dest / "metrics.json", metrics)
    _write_json(dest / "timing.json", metrics["timing"])
    _write_jsonl(dest / "selections.jsonl", selections)
    slim_pred = []
    for p in predictions:
        slim_pred.append(p)
    _write_jsonl(dest / "predictions.jsonl", slim_pred)
    _write_jsonl(dest / "coverage_sensitivity.jsonl", [{k: v for k, v in r.items() if k not in {"csv", "json"}} | {"csv_full": r["csv"]["full_intervals_covered"], "json_full": r["json"]["full_intervals_covered"], "csv_any": r["csv"]["any_interval_overlap"], "json_any": r["json"]["any_interval_overlap"]} for r in cov_rows])
    _write_json(
        dest / "embedding_cache_meta.json",
        {
            "n_keys": len(cache.data),
            "model_id": embedder.model_id,
            "revision": embedder.revision,
            "patients": split["dev_patients"],
        },
    )
    (dest / "summary.md").write_text(
        f"# dense_retrieval_pilot_1_qwen25_1p5b\n\n"
        f"Accuracy: {agg['n_correct']}/{agg['n']} = {agg['accuracy']}\n"
        f"CSV exact coverage: {csv_exact}\n"
        f"JSON exact coverage: {sens['json']['exact_evidence_coverage']}\n"
        f"Agreement-subset exact coverage: {sens['agreement_subset_csv']['exact_evidence_coverage']}\n"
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
    upsert_run(
        {
            "run_id": cfg.fixed_run_id or cfg.experiment_id,
            "status": "completed",
            "experiment_id": cfg.experiment_id,
            "parent_run_id": "context_baseline_pilot_1",
            "artifact_path": f"artifacts/runs/{cfg.fixed_run_id or cfg.experiment_id}",
            "metrics_path": f"artifacts/runs/{cfg.fixed_run_id or cfg.experiment_id}/metrics.json",
            "predictions_path": f"artifacts/runs/{cfg.fixed_run_id or cfg.experiment_id}/predictions.jsonl",
            "config_path": f"artifacts/runs/{cfg.fixed_run_id or cfg.experiment_id}/config.yaml",
            "workbook_sheet": "Dense Retrieval Pilot 1",
            "zotero_note_key": None,
            "model_revision": cfg.model_revision,
            "embedding_model": embedder.model_id,
            "embedding_revision": embedder.revision,
            "dataset_revision": cfg.dataset_revision,
            "overwrite_protected": True,
        }
    )
    return dest
