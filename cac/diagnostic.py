from __future__ import annotations

import hashlib
import json
from collections import defaultdict
from pathlib import Path
from typing import Any

from cac.annotations import (
    ItemAnnotation,
    corpus_csv_structure_stats,
    load_dev_annotations,
    summarize_audit,
)
from cac.attribution import apply_decision_rule, assign_span_category, count_categories, paired_outcomes
from cac.chunking import chunk_patients
from cac.coverage import aggregate_coverage, gold_document_char_selection, item_coverage
from cac.data import LongHealthAdapter, assert_no_reserved, load_split
from cac.evaluate import aggregate_accuracy, gold_letter, score_prediction, wilson_interval
from cac.intervals import CharInterval
from cac.offsets import HuggingFaceOffsetTokenizer, token_span_to_chars
from cac.paths import project_root
from cac.prompts import PROMPT_ID, build_messages
from cac.span_oracle import construct_padded_context, count_prompt_tokens, validate_prompt_length

CONDITION_MAP = {
    "gold_documents": "gold_documents",
    "long_same_patient_16k": "long_same_patient_16k",
    "repository_head_2048": "repository_head_2048",
    "random_2048_20260913": "random_2048_20260913",
    "random_2048_20260914": "random_2048_20260914",
    "random_2048_20260915": "random_2048_20260915",
    "bm25_2048": "bm25_2048",
}


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    rows = []
    if not path.exists():
        return rows
    for line in path.read_text().splitlines():
        if line.strip():
            rows.append(json.loads(line))
    return rows


def index_by_item(rows: list[dict[str, Any]], *, condition: str | None = None) -> dict[str, dict[str, Any]]:
    out = {}
    for r in rows:
        if condition is not None and r.get("condition") != condition:
            continue
        out[r["item_id"]] = r
    return out


def wrap_tokenizer(tokenizer: Any):
    if hasattr(tokenizer, "offset_mapping"):
        return tokenizer
    return HuggingFaceOffsetTokenizer(tokenizer)


def rebuild_chunk_lookup(tokenizer, patients: dict[str, Any], size: int, overlap: int) -> dict[str, Any]:
    wrapped = wrap_tokenizer(tokenizer)
    chunks = chunk_patients(wrapped, patients, size, overlap)
    maps: dict[tuple[str, str], list[tuple[int, int]]] = {}
    lookup: dict[str, CharInterval] = {}
    for pid, chs in chunks.items():
        texts = patients[pid]["texts"]
        for ch in chs:
            key = (pid, ch.text_id)
            if key not in maps:
                maps[key] = wrapped.offset_mapping(texts[ch.text_id])
            a, b = token_span_to_chars(maps[key], ch.start_token, ch.end_token)
            lookup[ch.chunk_id] = CharInterval(ch.text_id, a, b, source="chunk")
    return {"chunks": chunks, "offset_maps": maps, "chunk_chars": lookup, "tokenizer": wrapped}


def selected_char_intervals(sel: dict[str, Any], chunk_chars: dict[str, CharInterval]) -> list[CharInterval]:
    out = []
    for cid in sel.get("chunk_ids") or []:
        if cid in chunk_chars:
            out.append(chunk_chars[cid])
    return out


def run_annotation_audit(cfg: dict[str, Any], bundle, reserved: list[str]) -> tuple[list[ItemAnnotation], dict[str, Any]]:
    root = project_root()
    csv_path = root / cfg["annotation_csv"]
    dataset_path = root / cfg["dataset_path"]
    allowed = {it["patient_id"] for it in bundle.items}
    corpus = corpus_csv_structure_stats(csv_path, reserved, allowed)
    rows = load_dev_annotations(
        dataset_path=dataset_path,
        csv_path=csv_path,
        items=bundle.items,
        patients=bundle.patients,
        reserved=reserved,
        question_numbers=bundle.split["question_numbers"],
    )
    summary = summarize_audit(rows, corpus_csv_stats=corpus)
    return rows, summary


def coverage_for_conditions(
    bundle,
    annotations: dict[str, ItemAnnotation],
    selections: list[dict[str, Any]],
    chunk_chars: dict[str, CharInterval],
    oracle_preds: list[dict[str, Any]],
) -> dict[str, list[dict[str, Any]]]:
    by_cond: dict[str, list[dict[str, Any]]] = defaultdict(list)
    oracle_idx = {r["item_id"]: r for r in oracle_preds}
    for item in bundle.items:
        ann = annotations[item["item_id"]]
        texts = bundle.patients[item["patient_id"]]["texts"]
        gold_sel = gold_document_char_selection(item["evidence_text_ids"], texts)
        gold_cov = item_coverage(ann.merged_intervals, gold_sel, item["evidence_text_ids"], item["evidence_text_ids"])
        gold_cov.update({"item_id": item["item_id"], "patient_id": item["patient_id"], "condition": "gold_documents"})
        by_cond["gold_documents"].append(gold_cov)
    for sel in selections:
        item_id = sel["item_id"]
        item = next(i for i in bundle.items if i["item_id"] == item_id)
        ann = annotations[item_id]
        chosen = selected_char_intervals(sel, chunk_chars)
        cov = item_coverage(
            ann.merged_intervals,
            chosen,
            item["evidence_text_ids"],
            sel.get("selected_text_ids") or [],
        )
        cov.update(
            {
                "item_id": item_id,
                "patient_id": item["patient_id"],
                "condition": sel["condition"],
                "document_context_tokens": sel.get("document_context_tokens"),
            }
        )
        by_cond[sel["condition"]].append(cov)
    return dict(by_cond)


def bm25_attribution(
    bundle,
    annotations: dict[str, ItemAnnotation],
    coverage_rows: list[dict[str, Any]],
    predictions: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    pred_idx = {r["item_id"]: r for r in predictions if r.get("condition") == "bm25_2048"}
    cov_idx = {r["item_id"]: r for r in coverage_rows}
    out = []
    for item in bundle.items:
        pred = pred_idx[item["item_id"]]
        cov = cov_idx[item["item_id"]]
        ann = annotations[item["item_id"]]
        annotation_ok = bool(ann.merged_intervals) and not any(
            x in {"reversed_offsets", "offset_out_of_bounds"} for x in ann.issues
        )
        cat = assign_span_category(
            correct=bool(pred.get("correct")),
            validity=str(pred.get("output_validity") or "invalid"),
            technical_error=pred.get("technical_error"),
            gold_document_included=bool(cov["gold_document_included"]),
            any_interval_overlap=bool(cov["any_interval_overlap"]),
            full_intervals_covered=bool(cov["full_intervals_covered"]),
            annotation_ok=annotation_ok,
        )
        gold_len = sum(len(bundle.patients[item["patient_id"]]["texts"][tid]) for tid in item["evidence_text_ids"])
        pos = pred.get("gold_positions") or []
        first_pos = min((p.get("selected_index", 10**9) for p in pos), default=None)
        out.append(
            {
                "item_id": item["item_id"],
                "patient_id": item["patient_id"],
                "question_no": item["question_no"],
                "gold_letter": pred.get("gold_letter"),
                "parsed_letter": pred.get("parsed_letter"),
                "correct": pred.get("correct"),
                "n_gold_docs": len(item["evidence_text_ids"]),
                "multi_document_required": len(item["evidence_text_ids"]) > 1,
                "n_merged_intervals": len(ann.merged_intervals),
                "n_original_csv_rows": ann.csv_raw_row_count,
                "gold_document_chars": gold_len,
                "selected_context_tokens": pred.get("document_context_tokens"),
                "first_gold_chunk_index": first_pos,
                "character_coverage": cov.get("character_coverage"),
                "span_category": cat,
                "json_csv_disagree_spans": ann.n_json_csv_disagree,
                **{k: cov[k] for k in (
                    "gold_document_included",
                    "any_interval_overlap",
                    "full_intervals_covered",
                    "evidence_truncated_by_budget",
                    "evidence_absent",
                )},
            }
        )
    return out


def descriptive_tables(rows: list[dict[str, Any]]) -> dict[str, Any]:
    def acc(xs):
        return (sum(1 for r in xs if r["correct"]) / len(xs)) if xs else None

    by_patient = {}
    for r in rows:
        by_patient.setdefault(r["patient_id"], []).append(r)
    by_ndocs = {}
    for r in rows:
        by_ndocs.setdefault(str(r["n_gold_docs"]), []).append(r)
    by_multi = {
        "single_document": [r for r in rows if not r["multi_document_required"]],
        "multi_document": [r for r in rows if r["multi_document_required"]],
    }
    by_letter = {}
    for r in rows:
        by_letter.setdefault(str(r.get("gold_letter")), []).append(r)
    return {
        "by_patient": {k: {"n": len(v), "n_correct": sum(1 for r in v if r["correct"]), "accuracy": acc(v)} for k, v in by_patient.items()},
        "by_n_gold_docs": {k: {"n": len(v), "accuracy": acc(v)} for k, v in by_ndocs.items()},
        "by_multi_document": {k: {"n": len(v), "accuracy": acc(v)} for k, v in by_multi.items()},
        "by_gold_letter": {k: {"n": len(v), "accuracy": acc(v)} for k, v in by_letter.items()},
        "note": "Descriptive development diagnostics only. No statistical significance or generalization is claimed.",
    }


def maybe_run_span_oracle(
    *,
    cfg: dict[str, Any],
    bundle,
    annotations: dict[str, ItemAnnotation],
    tokenizer,
    offset_maps: dict[tuple[str, str], list[tuple[int, int]]],
    model=None,
    generate_fn=None,
    context_limit: int,
    pad_tokens: int,
) -> dict[str, Any]:
    constructions = []
    excluded = []
    eligible = []
    wrapped = wrap_tokenizer(tokenizer)
    for item in bundle.items:
        pid = item["patient_id"]
        texts = bundle.patients[pid]["texts"]
        ordered = bundle.patients[pid]["text_ids"]
        maps = {tid: offset_maps[(pid, tid)] for tid in texts}
        docs, rec = construct_padded_context(
            item=item,
            texts=texts,
            text_ids_ordered=ordered,
            merged=annotations[item["item_id"]].merged_intervals,
            offset_maps=maps,
            pad_tokens=pad_tokens,
        )
        n_tok = count_prompt_tokens(tokenizer, item, docs)
        rec.prompt_tokens = n_tok
        rec.over_context_limit = not validate_prompt_length(n_tok, context_limit)
        payload = {
            "item_id": item["item_id"],
            "patient_id": pid,
            "n_source_docs": rec.n_source_docs,
            "merged_before_pad": rec.merged_before_pad,
            "merged_after_pad": rec.merged_after_pad,
            "pad_tokens": rec.pad_tokens,
            "context_char_count": rec.context_char_count,
            "interval_token_counts": rec.interval_token_counts,
            "prompt_tokens": n_tok,
            "over_context_limit": rec.over_context_limit,
            "documents_sha256": hashlib.sha256(docs.encode()).hexdigest(),
        }
        constructions.append(payload)
        if rec.over_context_limit:
            excluded.append(item["item_id"])
        else:
            eligible.append((item, docs, payload))

    predictions = []
    if generate_fn is None:
        return {
            "run": False,
            "reason": "generate_fn_not_provided",
            "constructions": constructions,
            "excluded_overlength_items": excluded,
            "predictions": [],
        }

    for item, docs, payload in eligible:
        gen_item = dict(item)
        gen_item["best_available_documents"] = [{"text": docs}]
        gen_item["context_label"] = "span_oracle_padded"
        gen = generate_fn(model, tokenizer, gen_item, documents=docs)
        scored = score_prediction(item, gen.get("raw_output"), gen.get("technical_error"))
        rec = {
            **payload,
            "condition": "span_oracle_padded",
            "raw_output_redacted": True,
            "output_validity": scored["validity"],
            "parsed_letter": scored["pred"],
            "gold_letter": scored["gold"],
            "correct": scored["correct"],
            "technical_error": scored["technical_error"],
            "prompt_tokens_runtime": gen.get("prompt_tokens"),
            "generation_tokens": gen.get("generation_tokens"),
            "end_to_end_latency_s": gen.get("end_to_end_latency_s"),
            "peak_metal_memory_gb": gen.get("peak_metal_memory_gb"),
        }
        rec["raw_output"] = gen.get("raw_output")
        predictions.append(rec)

    primary = [p for p in predictions]
    agg = aggregate_accuracy(
        [
            {
                "item_id": p["item_id"],
                "patient_id": p["patient_id"],
                "correct": p["correct"],
                "validity": p["output_validity"],
                "technical_error": p["technical_error"],
            }
            for p in primary
        ]
    )
    lats = [p["end_to_end_latency_s"] for p in primary if p.get("end_to_end_latency_s") is not None]
    toks = [p["prompt_tokens"] for p in primary if p.get("prompt_tokens") is not None]
    return {
        "run": True,
        "reason": "csv_intervals_mapped_in_bounds; json_csv_disagreement_recorded",
        "constructions": constructions,
        "excluded_overlength_items": excluded,
        "predictions": predictions,
        "n_eligible": len(eligible),
        "aggregate": agg,
        "mean_latency_s": (sum(lats) / len(lats)) if lats else None,
        "median_latency_s": (sorted(lats)[len(lats) // 2] if lats else None),
        "mean_input_tokens": (sum(toks) / len(toks)) if toks else None,
        "median_input_tokens": (sorted(toks)[len(toks) // 2] if toks else None),
        "context_limit_tokens": context_limit,
    }
