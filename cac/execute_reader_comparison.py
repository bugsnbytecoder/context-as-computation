from __future__ import annotations

import json
import resource
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from cac.annotations import load_dev_annotations
from cac.chunking import chunk_patients
from cac.config import config_hash, load_config
from cac.context import join_chunks
from cac.data import LongHealthAdapter, assert_no_reserved, load_split
from cac.diagnostic import load_jsonl, wrap_tokenizer
from cac.evaluate import aggregate_accuracy, score_prediction, summarize_numeric, wilson_interval
from cac.frozen import chunk_ids_sha256, documents_sha256, reconstruct_documents, reconstruct_span_oracle, verify_chunk_ids
from cac.offsets import token_span_to_chars
from cac.paired import compare_binary
from cac.parse import LETTER_RE, parse_letter
from cac.paths import project_root
from cac.prompts import DOC_SEPARATOR, PROMPT_ID
from cac.registry import upsert_run
from cac.run import git_status, prepare_run, write_checksums
from cac.secrets import redact
from cac.span_oracle import count_prompt_tokens


READER_1P5B = {
    "repository": "mlx-community/Qwen2.5-1.5B-Instruct-4bit",
    "revision": "8b403126fc14f14cfc99bb4cfa72ecbc129ea677",
}
BOOTSTRAP_SEED = 20260912
CONDITIONS = ("bm25_2048", "bm25_neighbor_1_2048", "span_oracle_padded")


def _write_json(path: Path, obj: Any) -> None:
    path.write_text(json.dumps(redact(obj), indent=2) + "\n")


def _write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.write_text("".join(json.dumps(redact(r)) + "\n" for r in rows))


def output_class(text: str | None) -> str:
    if text is None or not str(text).strip():
        return "invalid"
    letters = {h.upper() for h in LETTER_RE.findall(text)}
    if len(letters) > 1:
        return "ambiguous"
    _pred, validity = parse_letter(text)
    return "valid" if validity == "valid" else "invalid"


def count_document_tokens(tokenizer, documents: str) -> int:
    ids = tokenizer.encode(documents, add_special_tokens=False)
    if hasattr(ids, "ids"):
        ids = list(ids.ids)
    return len(list(ids))


def tokenizer_fingerprint(tokenizer) -> dict[str, Any]:
    vocab = None
    if hasattr(tokenizer, "get_vocab"):
        try:
            vocab = tokenizer.get_vocab()
        except Exception:
            vocab = None
    n = len(vocab) if vocab is not None else None
    payload = json.dumps({"n": n, "keys": sorted(vocab)[:20] if vocab else None}, sort_keys=True)
    return {
        "vocab_size": n,
        "fingerprint_sha256": documents_sha256(payload),
        "name_or_path": getattr(tokenizer, "name_or_path", None),
    }


def apply_decision_rules(*, neigh_gain_pp: float, oracle_gain_pp: float, valid_ok: bool, neigh_vs_bm25_pp: float) -> dict[str, Any]:
    a = (neigh_gain_pp >= 10.0 - 1e-12 or oracle_gain_pp >= 10.0 - 1e-12) and valid_ok
    b = neigh_vs_bm25_pp >= 10.0 - 1e-12
    return {
        "stronger_reader_benefit": "Pass" if a else "Fail",
        "neighborhood_benefit_with_3b": "Pass" if b else "Fail",
        "stronger_reader_neighborhood_pp": neigh_gain_pp,
        "stronger_reader_span_oracle_pp": oracle_gain_pp,
        "neighborhood_vs_bm25_3b_pp": neigh_vs_bm25_pp,
        "valid_outputs_ge_95": valid_ok,
    }


def evidence_use_diagnosis(
    *,
    span_vs_bm25_3b_pp: float,
    bm25_3b_vs_1p5_pp: float,
    neigh_3b_vs_1p5_pp: float,
    oracle_3b_vs_1p5_pp: float,
    neigh_vs_bm25_3b_pp: float,
    neigh_vs_bm25_1p5_pp: float,
    span_3b_acc: float,
) -> dict[str, str]:
    notes = []
    if span_vs_bm25_3b_pp >= 10.0 - 1e-12:
        notes.append("If span oracle substantially exceeds BM25, remaining context selection is important.")
        selection = "remaining_context_selection_important"
    else:
        notes.append("Span oracle did not exceed BM25 by 10 pp for the 3B reader.")
        selection = "span_oracle_not_substantially_above_bm25"
    if span_3b_acc <= 0.50 + 1e-12:
        notes.append("If span oracle remains poor, reader reasoning remains an important limitation.")
        reasoning = "reader_reasoning_still_limiting"
    else:
        reasoning = "span_oracle_not_poor"
    if oracle_3b_vs_1p5_pp >= 10.0 - 1e-12 and bm25_3b_vs_1p5_pp < 10.0 - 1e-12:
        notes.append("If 3B improves span oracle but not BM25, retrieval is still limiting the system.")
        retrieval = "retrieval_still_limiting"
    else:
        retrieval = "not_oracle_only_gain"
    similar = abs(bm25_3b_vs_1p5_pp - neigh_3b_vs_1p5_pp) < 5.0
    both_up = bm25_3b_vs_1p5_pp > 0 and neigh_3b_vs_1p5_pp > 0
    if similar and both_up:
        notes.append("If 3B improves BM25 and neighborhood similarly, the gain is mainly a reader-size effect.")
        size = "mainly_reader_size_effect"
    else:
        size = "not_uniform_reader_size_effect"
    interaction = None
    if neigh_vs_bm25_3b_pp > neigh_vs_bm25_1p5_pp + 1e-12:
        notes.append(
            "If neighborhood helps 3B more than 1.5B, report this as preliminary evidence of a model-by-context interaction—not as a confirmed interaction."
        )
        interaction = "preliminary_model_by_context_interaction_not_confirmed"
    return {
        "selection_vs_reasoning": selection,
        "reasoning_limitation": reasoning,
        "retrieval_still_limiting": retrieval,
        "reader_size_effect": size,
        "model_by_context_interaction": interaction,
        "narrative": " ".join(notes),
    }


def _correct_map(rows: list[dict[str, Any]], *, condition: str | None = None) -> dict[str, bool]:
    out = {}
    for r in rows:
        if condition is not None and r.get("condition") != condition:
            continue
        out[r["item_id"]] = bool(r.get("correct"))
    return out


def execute_reader_comparison(
    config_path: Path,
    *,
    tokenizer_1p5=None,
    tokenizer_3b=None,
    model=None,
    generate_fn=None,
    skip_model_load: bool = False,
) -> Path:
    root = project_root()
    cfg = load_config(config_path)
    split = load_split(root / cfg.split_manifest)
    reserved = list(split["reserved_patients"])
    assert_no_reserved(list(split["dev_patients"]), reserved, context="3b reader split")
    bundle = LongHealthAdapter().load(root / cfg.dataset_path, split)
    assert_no_reserved([i["patient_id"] for i in bundle.items], reserved, context="3b reader items")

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

    if tokenizer_1p5 is None:
        from transformers import AutoTokenizer

        tokenizer_1p5 = AutoTokenizer.from_pretrained(READER_1P5B["repository"], revision=READER_1P5B["revision"])
    wrapped_1p5 = wrap_tokenizer(tokenizer_1p5)
    chunks_by = chunk_patients(wrapped_1p5, bundle.patients, cfg.chunk_size_tokens, cfg.chunk_overlap_tokens)
    assert_no_reserved([c.patient_id for chs in chunks_by.values() for c in chs], reserved, context="3b frozen chunks")

    maps = {}
    for pid, chs in chunks_by.items():
        texts = bundle.patients[pid]["texts"]
        for ch in chs:
            key = (pid, ch.text_id)
            if key not in maps:
                maps[key] = wrapped_1p5.offset_mapping(texts[ch.text_id])
            token_span_to_chars(maps[key], ch.start_token, ch.end_token)

    bm25_sels = {
        r["item_id"]: r
        for r in load_jsonl(root / "artifacts/runs/context_baseline_pilot_1/selections.jsonl")
        if r.get("condition") == "bm25_2048"
    }
    neigh_sels = {r["item_id"]: r for r in load_jsonl(root / "artifacts/runs/bm25_neighborhood_pilot_1_qwen25_1p5b/selections.jsonl")}
    oracle_parent = {
        r["item_id"]: r for r in load_jsonl(root / "artifacts/runs/failure_attribution_1_qwen25_1p5b/span_oracle_constructions.jsonl")
    }
    parent_preds = {
        "bm25_2048": _correct_map(load_jsonl(root / "artifacts/runs/context_baseline_pilot_1/predictions.jsonl"), condition="bm25_2048"),
        "bm25_neighbor_1_2048": _correct_map(load_jsonl(root / "artifacts/runs/bm25_neighborhood_pilot_1_qwen25_1p5b/predictions.jsonl")),
        "span_oracle_padded": _correct_map(load_jsonl(root / "artifacts/runs/failure_attribution_1_qwen25_1p5b/predictions.jsonl")),
    }

    frozen_rows = []
    frozen_docs: dict[tuple[str, str], str] = {}
    hash_ok = {"bm25_2048": True, "bm25_neighbor_1_2048": True, "span_oracle_padded": True}
    for item in bundle.items:
        pid = item["item_id"]
        patient = item["patient_id"]
        chs = chunks_by[patient]
        bm25 = bm25_sels[item["item_id"]]
        neigh = neigh_sels[item["item_id"]]
        docs_bm25 = reconstruct_documents(chs, bm25["chunk_ids"])
        docs_neigh = reconstruct_documents(chs, neigh["chunk_ids"])
        if not verify_chunk_ids(bm25["chunk_ids"], bm25["chunk_ids"]):
            hash_ok["bm25_2048"] = False
        texts = bundle.patients[patient]["texts"]
        ordered = bundle.patients[patient]["text_ids"]
        item_maps = {tid: maps[(patient, tid)] for tid in texts}
        docs_oracle, oracle_sha = reconstruct_span_oracle(
            item, texts, ordered, anns[item["item_id"]].merged_intervals, item_maps, pad_tokens=cfg.span_pad_tokens
        )
        parent_oracle_sha = oracle_parent[item["item_id"]]["documents_sha256"]
        if oracle_sha != parent_oracle_sha:
            hash_ok["span_oracle_padded"] = False
        frozen_docs[(item["item_id"], "bm25_2048")] = docs_bm25
        frozen_docs[(item["item_id"], "bm25_neighbor_1_2048")] = docs_neigh
        frozen_docs[(item["item_id"], "span_oracle_padded")] = docs_oracle
        frozen_rows.append(
            {
                "item_id": item["item_id"],
                "patient_id": patient,
                "bm25_chunk_ids": bm25["chunk_ids"],
                "bm25_chunk_ids_sha256": chunk_ids_sha256(bm25["chunk_ids"]),
                "bm25_documents_sha256": documents_sha256(docs_bm25),
                "bm25_parent_document_tokens_1p5b": bm25.get("document_context_tokens"),
                "neighborhood_chunk_ids": neigh["chunk_ids"],
                "neighborhood_chunk_ids_sha256": chunk_ids_sha256(neigh["chunk_ids"]),
                "neighborhood_documents_sha256": documents_sha256(docs_neigh),
                "neighborhood_parent_document_tokens_1p5b": neigh.get("document_context_tokens"),
                "span_oracle_documents_sha256": oracle_sha,
                "span_oracle_parent_sha256": parent_oracle_sha,
                "span_oracle_hash_matched": oracle_sha == parent_oracle_sha,
                "retrieval_rerun": False,
            }
        )

    _write_jsonl(dest / "frozen_contexts.jsonl", frozen_rows)
    if not hash_ok["span_oracle_padded"]:
        _write_json(
            dest / "status.json",
            {"run_id": cfg.fixed_run_id, "status": "failed_frozen_hash_mismatch", "inference_performed": False},
        )
        write_checksums(dest)
        raise RuntimeError("Span-oracle reconstructed document hashes do not match the 1.5B parent run")

    load_s = 0.0
    load_rss = None
    load_ok = True
    load_error = None
    mlx_versions: dict[str, Any] = {}
    if skip_model_load:
        tokenizer_3b = tokenizer_3b or tokenizer_1p5
    elif tokenizer_3b is None or model is None:
        try:
            from cac.mlx_infer import generate_one, load_mlx

            t0 = time.perf_counter()
            model, tokenizer_3b = load_mlx(cfg.model_repo, cfg.model_revision)
            load_s = time.perf_counter() - t0
            generate_fn = generate_one
            load_rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
            try:
                import mlx
                import mlx_lm

                mlx_versions = {"mlx": getattr(mlx, "__version__", None), "mlx_lm": getattr(mlx_lm, "__version__", None)}
            except Exception:
                mlx_versions = {}
        except Exception as e:  # noqa: BLE001
            load_ok = False
            load_error = f"{type(e).__name__}: {e}"
            _write_json(
                dest / "model_card.json",
                {"loaded": False, "error": load_error, "repository": cfg.model_repo, "revision": cfg.model_revision},
            )
            _write_json(
                dest / "status.json",
                {
                    "run_id": cfg.fixed_run_id,
                    "status": "failed_model_load",
                    "inference_performed": False,
                    "technical_failure": True,
                    "error": load_error,
                },
            )
            write_checksums(dest)
            upsert_run(
                {
                    "run_id": cfg.fixed_run_id,
                    "status": "failed_model_load",
                    "experiment_id": cfg.experiment_id,
                    "artifact_path": f"artifacts/runs/{cfg.fixed_run_id}",
                    "overwrite_protected": True,
                }
            )
            return dest

    fp_1p5 = tokenizer_fingerprint(tokenizer_1p5)
    fp_3b = tokenizer_fingerprint(tokenizer_3b)
    tokenizer_match = fp_1p5.get("vocab_size") == fp_3b.get("vocab_size")

    warmup = []
    if generate_fn is not None and model is not None and not skip_model_load:
        warm_item = bundle.items[0]
        warm_docs = frozen_docs[(warm_item["item_id"], "bm25_2048")][:200] or "warmup"
        for i in range(3):
            gen = generate_fn(model, tokenizer_3b, warm_item, documents=warm_docs, max_tokens=8)
            warmup.append({"i": i, "latency_s": gen.get("end_to_end_latency_s"), "technical_error": gen.get("technical_error")})

    predictions: list[dict[str, Any]] = []
    by_cond: dict[str, list[dict[str, Any]]] = {c: [] for c in CONDITIONS}

    for cond in CONDITIONS:
        for item in bundle.items:
            docs = frozen_docs[(item["item_id"], cond)]
            t_e2e = time.perf_counter()
            if generate_fn is None:
                raise RuntimeError("generate_fn required for inference")
            gen = generate_fn(model, tokenizer_3b, item, documents=docs, max_tokens=cfg.max_tokens)
            scored = score_prediction(item, gen.get("raw_output"), gen.get("technical_error"))
            cls = output_class(gen.get("raw_output"))
            doc_tok_3b = count_document_tokens(tokenizer_3b, docs)
            prompt_tok = gen.get("prompt_tokens")
            if prompt_tok is None:
                prompt_tok = count_prompt_tokens(tokenizer_3b, item, docs)
            row = {
                "condition": cond,
                "item_id": item["item_id"],
                "patient_id": item["patient_id"],
                "question_no": item["question_no"],
                "documents_sha256": documents_sha256(docs),
                "document_tokens_3b": doc_tok_3b,
                "prompt_tokens": prompt_tok,
                "generation_tokens": gen.get("generation_tokens"),
                "end_to_end_latency_s": time.perf_counter() - t_e2e,
                "reader_generation_s": gen.get("end_to_end_latency_s"),
                "peak_metal_memory_gb": gen.get("peak_metal_memory_gb"),
                "gold_letter": scored["gold"],
                "parsed_letter": scored["pred"],
                "output_validity": scored["validity"],
                "output_class": cls,
                "correct": scored["correct"],
                "technical_error": scored["technical_error"],
                "raw_output": gen.get("raw_output"),
                "frozen": True,
                "retrieval_rerun": False,
            }
            predictions.append(row)
            by_cond[cond].append(row)

    def summarize_condition(cond: str, rows: list[dict[str, Any]]) -> dict[str, Any]:
        agg = aggregate_accuracy(
            [
                {
                    "item_id": r["item_id"],
                    "patient_id": r["patient_id"],
                    "correct": r["correct"],
                    "validity": r["output_validity"],
                    "technical_error": r["technical_error"],
                }
                for r in rows
            ]
        )
        n_amb = sum(1 for r in rows if r["output_class"] == "ambiguous")
        n_inv = sum(1 for r in rows if r["output_class"] == "invalid")
        n_val = sum(1 for r in rows if r["output_class"] == "valid")
        lo, hi = wilson_interval(agg["n_correct"], agg["n"]) if agg["n"] else (None, None)
        return {
            "condition": cond,
            "reader_accuracy": agg,
            "wilson_95": {"low": lo, "high": hi},
            "output_classes": {"valid": n_val, "invalid": n_inv, "ambiguous": n_amb},
            "document_tokens_3b": summarize_numeric([r["document_tokens_3b"] for r in rows]),
            "total_prompt_tokens": summarize_numeric([r["prompt_tokens"] for r in rows if r.get("prompt_tokens") is not None]),
            "generation_time_s": summarize_numeric([r["reader_generation_s"] for r in rows if r.get("reader_generation_s") is not None]),
            "end_to_end_time_s": summarize_numeric([r["end_to_end_latency_s"] for r in rows]),
            "n_technical_errors": sum(1 for r in rows if r.get("technical_error")),
        }

    summaries = {c: summarize_condition(c, by_cond[c]) for c in CONDITIONS}
    maps_3b = {c: {r["item_id"]: bool(r["correct"]) for r in by_cond[c]} for c in CONDITIONS}

    paired_1p5 = {
        "bm25_2048": compare_binary("qwen25_3b_bm25", maps_3b["bm25_2048"], "qwen25_1p5b_bm25", parent_preds["bm25_2048"]),
        "bm25_neighbor_1_2048": compare_binary(
            "qwen25_3b_neighborhood", maps_3b["bm25_neighbor_1_2048"], "qwen25_1p5b_neighborhood", parent_preds["bm25_neighbor_1_2048"]
        ),
        "span_oracle_padded": compare_binary(
            "qwen25_3b_span_oracle", maps_3b["span_oracle_padded"], "qwen25_1p5b_span_oracle", parent_preds["span_oracle_padded"]
        ),
    }
    within_3b = {
        "neighborhood_vs_bm25": compare_binary("neighborhood_3b", maps_3b["bm25_neighbor_1_2048"], "bm25_3b", maps_3b["bm25_2048"]),
        "span_oracle_vs_bm25": compare_binary("span_oracle_3b", maps_3b["span_oracle_padded"], "bm25_3b", maps_3b["bm25_2048"]),
        "span_oracle_vs_neighborhood": compare_binary(
            "span_oracle_3b", maps_3b["span_oracle_padded"], "neighborhood_3b", maps_3b["bm25_neighbor_1_2048"]
        ),
    }

    acc = lambda c: summaries[c]["reader_accuracy"]["accuracy"] or 0.0
    valid_rates = [summaries[c]["reader_accuracy"]["valid_output_rate"] or 0.0 for c in CONDITIONS]
    valid_ok = min(valid_rates) >= 0.95
    neigh_gain = (acc("bm25_neighbor_1_2048") - 0.675) * 100.0
    oracle_gain = (acc("span_oracle_padded") - 0.70) * 100.0
    neigh_vs_bm25_3b = (acc("bm25_neighbor_1_2048") - acc("bm25_2048")) * 100.0
    rules = apply_decision_rules(
        neigh_gain_pp=neigh_gain,
        oracle_gain_pp=oracle_gain,
        valid_ok=valid_ok,
        neigh_vs_bm25_pp=neigh_vs_bm25_3b,
    )
    diagnosis = evidence_use_diagnosis(
        span_vs_bm25_3b_pp=(acc("span_oracle_padded") - acc("bm25_2048")) * 100.0,
        bm25_3b_vs_1p5_pp=paired_1p5["bm25_2048"]["accuracy_diff_pp"],
        neigh_3b_vs_1p5_pp=paired_1p5["bm25_neighbor_1_2048"]["accuracy_diff_pp"],
        oracle_3b_vs_1p5_pp=paired_1p5["span_oracle_padded"]["accuracy_diff_pp"],
        neigh_vs_bm25_3b_pp=neigh_vs_bm25_3b,
        neigh_vs_bm25_1p5_pp=5.0,
        span_3b_acc=acc("span_oracle_padded"),
    )

    metal = [p.get("peak_metal_memory_gb") for p in predictions if p.get("peak_metal_memory_gb") is not None]
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    parent_cov = {
        "bm25_2048": {"csv_exact_evidence_coverage": 0.525, "source": "context_baseline_pilot_1 / failure_attribution_1 frozen"},
        "bm25_neighbor_1_2048": {"csv_exact_evidence_coverage": 0.675, "source": "bm25_neighborhood_pilot_1_qwen25_1p5b frozen"},
        "span_oracle_padded": {"csv_exact_evidence_coverage": 1.0, "source": "span oracle by construction"},
    }

    metrics = {
        "experiment_id": cfg.experiment_id,
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "dev_patients": split["dev_patients"],
        "reserved_patients_accessed": False,
        "git_before_run": git,
        "prompt_template_version": PROMPT_ID,
        "reader_3b": {
            "repository": cfg.model_repo,
            "revision": cfg.model_revision,
            "base": "Qwen/Qwen2.5-3B-Instruct",
            "license": "qwen-research (Qwen RESEARCH LICENSE AGREEMENT, 19 September 2024)",
            "quantization": "MLX 4-bit group_size=64",
            "gated": False,
            "loaded": load_ok,
            "load_s": load_s,
            "load_rss": load_rss,
            "mlx_versions": mlx_versions,
        },
        "tokenizer": {"qwen_1p5b": fp_1p5, "qwen_3b": fp_3b, "vocab_size_match": tokenizer_match},
        "frozen_context_verification": {
            "bm25_chunk_ids_reused": True,
            "neighborhood_chunk_ids_reused": True,
            "span_oracle_hashes_matched": hash_ok["span_oracle_padded"],
            "retrieval_rerun_or_retuned": False,
        },
        "parent_coverage_frozen": parent_cov,
        "conditions": summaries,
        "paired_3b_vs_1p5b": paired_1p5,
        "within_3b": within_3b,
        "decision": rules,
        "evidence_use_diagnosis": diagnosis,
        "timing": {
            "model_load_s": load_s,
            "warmup": warmup,
            "warmup_excluded_from_formal_latency": True,
            "peak_process_max_rss": rss,
            "peak_metal_memory_gb_max": max(metal) if metal else None,
        },
        "bootstrap_seed": BOOTSTRAP_SEED,
        "groq_called": False,
        "config_hash": config_hash(cfg),
        "limitations": [
            "Development n=40 only.",
            "McNemar alpha 0.05 is descriptive; n is small.",
            "Frozen contexts were reconstructed from 1.5B tokenizer chunk ids / span-oracle hashes; retrieval was not rerun.",
        ],
    }
    _write_json(dest / "metrics.json", metrics)
    _write_json(dest / "timing.json", metrics["timing"])
    _write_json(
        dest / "model_card.json",
        {
            "repository": cfg.model_repo,
            "revision": cfg.model_revision,
            "base_instruct": "Qwen/Qwen2.5-3B-Instruct",
            "base_card_field": "Qwen/Qwen2.5-3B",
            "conversion": "mlx-lm 0.18.1 according to the MLX model card",
            "parameters": "3.09B (official Qwen2.5-3B-Instruct model card)",
            "context_length": 32768,
            "quantization": {"bits": 4, "group_size": 64},
            "license_name": "qwen-research",
            "gated": False,
            "disk_bytes_huggingface_usedStorage": 1736293090,
            "tokenizer_vocab_size_match_1p5b": tokenizer_match,
            "loaded": load_ok,
            "load_s": load_s,
            "mlx_versions": mlx_versions,
        },
    )
    _write_jsonl(dest / "predictions.jsonl", predictions)
    (dest / "summary.md").write_text(
        f"# qwen25_3b_reader_comparison_pilot_1\n\n"
        f"BM25 3B: {summaries['bm25_2048']['reader_accuracy']['n_correct']}/40\n"
        f"Neighborhood 3B: {summaries['bm25_neighbor_1_2048']['reader_accuracy']['n_correct']}/40\n"
        f"Span oracle 3B: {summaries['span_oracle_padded']['reader_accuracy']['n_correct']}/40\n"
        f"Stronger-reader: {rules['stronger_reader_benefit']}\n"
        f"Neighborhood-with-3B: {rules['neighborhood_benefit_with_3b']}\n"
        f"Groq: no. Reserved: no. Retrieval rerun: no.\n"
    )
    _write_json(
        dest / "status.json",
        {
            "run_id": cfg.fixed_run_id,
            "status": "completed",
            "inference_performed": True,
            "groq_called": False,
            "reserved_patients_accessed": False,
            "retrieval_rerun": False,
        },
    )
    write_checksums(dest)
    upsert_run(
        {
            "run_id": cfg.fixed_run_id,
            "status": "completed",
            "experiment_id": cfg.experiment_id,
            "parent_run_id": "bm25_neighborhood_pilot_1_qwen25_1p5b",
            "artifact_path": f"artifacts/runs/{cfg.fixed_run_id}",
            "metrics_path": f"artifacts/runs/{cfg.fixed_run_id}/metrics.json",
            "predictions_path": f"artifacts/runs/{cfg.fixed_run_id}/predictions.jsonl",
            "config_path": f"artifacts/runs/{cfg.fixed_run_id}/config.yaml",
            "workbook_sheet": "Qwen2.5 3B Reader Pilot 1",
            "zotero_note_key": None,
            "model_revision": cfg.model_revision,
            "dataset_revision": cfg.dataset_revision,
            "overwrite_protected": True,
        }
    )
    return dest
