from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from cac.annotations import ItemAnnotation
from cac.config import config_hash, load_config
from cac.data import LongHealthAdapter, assert_no_reserved, load_split
from cac.diagnostic import (
    bm25_attribution,
    coverage_for_conditions,
    descriptive_tables,
    index_by_item,
    load_jsonl,
    maybe_run_span_oracle,
    rebuild_chunk_lookup,
    run_annotation_audit,
)
from cac.attribution import apply_decision_rule, count_categories, paired_outcomes
from cac.coverage import aggregate_coverage
from cac.evaluate import median
from cac.paths import project_root
from cac.registry import upsert_run
from cac.run import ImmutableRunError, prepare_run, write_checksums
from cac.schemas import ExperimentConfig
from cac.secrets import redact


CONDITION_LABELS = [
    "gold_documents",
    "long_same_patient_16k",
    "repository_head_2048",
    "random_2048_20260913",
    "random_2048_20260914",
    "random_2048_20260915",
    "bm25_2048",
]


def _write_json(path: Path, obj: Any) -> None:
    path.write_text(json.dumps(redact(obj), indent=2) + "\n")


def _write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.write_text("".join(json.dumps(redact(r)) + "\n" for r in rows))


def execute_failure_attribution(config_path: Path, *, run_span_oracle: bool | None = None) -> Path:
    root = project_root()
    cfg = load_config(config_path)
    split = load_split(root / cfg.split_manifest)
    reserved = list(split["reserved_patients"])
    assert_no_reserved(list(split["dev_patients"]), reserved, context="diagnostic split")
    bundle = LongHealthAdapter().load(root / cfg.dataset_path, split)
    assert_no_reserved([i["patient_id"] for i in bundle.items], reserved, context="diagnostic items")

    dest = prepare_run(cfg, dry_run=False, run_id=cfg.fixed_run_id or cfg.experiment_id)

    audit_cfg = {
        "annotation_csv": cfg.annotation_csv,
        "dataset_path": cfg.dataset_path,
    }
    item_anns, audit_summary = run_annotation_audit(audit_cfg, bundle, reserved)
    anns = {a.item_id: a for a in item_anns}

    parent_pilot = root / "artifacts/runs/context_baseline_pilot_1"
    parent_oracle = root / "artifacts/runs/oracle_gate_1_qwen25_1p5b"
    selections = load_jsonl(parent_pilot / "selections.jsonl")
    preds = load_jsonl(parent_pilot / "predictions.jsonl")
    oracle_preds = load_jsonl(parent_oracle / "predictions.jsonl")

    from cac.offsets import HuggingFaceOffsetTokenizer

    tokenizer = None
    model = None
    generate_fn = None
    try:
        from cac.mlx_infer import generate_one, load_mlx

        model, tokenizer = load_mlx(cfg.model_repo, cfg.model_revision)
        generate_fn = generate_one
    except Exception as e:  # noqa: BLE001
        tokenizer_error = f"{type(e).__name__}: {e}"
        tokenizer = None
    else:
        tokenizer_error = None

    if tokenizer is None:
        # Coverage still needs token alignment; fail clearly if tokenizer cannot load.
        raise RuntimeError(f"Cannot load local tokenizer/model for chunk alignment: {tokenizer_error}")

    lookup = rebuild_chunk_lookup(tokenizer, bundle.patients, cfg.chunk_size_tokens, cfg.chunk_overlap_tokens)
    cov = coverage_for_conditions(bundle, anns, selections, lookup["chunk_chars"], oracle_preds)
    cov_agg = {k: aggregate_coverage(cov.get(k, [])) for k in CONDITION_LABELS}

    bm25_rows = bm25_attribution(bundle, anns, cov.get("bm25_2048", []), preds)
    cats = count_categories(bm25_rows)
    desc = descriptive_tables(bm25_rows)

    oracle_correct = {r["item_id"]: bool(r["correct"]) for r in oracle_preds}
    bm25_correct = {r["item_id"]: bool(r["correct"]) for r in preds if r.get("condition") == "bm25_2048"}
    long_correct = {r["item_id"]: bool(r["correct"]) for r in preds if r.get("condition") == "long_same_patient_16k"}
    paired = {
        "oracle_vs_bm25": paired_outcomes(oracle_correct, bm25_correct),
        "long_vs_bm25": paired_outcomes(long_correct, bm25_correct),
    }

    permit = bool(audit_summary.get("span_oracle_permitted"))
    if run_span_oracle is None:
        run_span_oracle = permit and cfg.execute_inference
    span_result: dict[str, Any]
    if not permit:
        span_result = {
            "run": False,
            "reason": "annotation_audit_did_not_permit_span_oracle",
            "predictions": [],
            "excluded_overlength_items": [],
            "constructions": [],
        }
    elif not run_span_oracle:
        span_result = {
            "run": False,
            "reason": "span_oracle_not_executed",
            "predictions": [],
            "excluded_overlength_items": [],
            "constructions": [],
        }
    else:
        span_result = maybe_run_span_oracle(
            cfg=cfg.to_dict(),
            bundle=bundle,
            annotations=anns,
            tokenizer=tokenizer,
            offset_maps=lookup["offset_maps"],
            model=model,
            generate_fn=generate_fn,
            context_limit=cfg.context_limit_tokens,
            pad_tokens=cfg.span_pad_tokens,
        )

    bm25_acc = 0.625
    span_acc = None
    if span_result.get("run") and span_result.get("aggregate"):
        span_acc = span_result["aggregate"]["accuracy"]
        n_primary = span_result["aggregate"]["n"]
        if span_result.get("excluded_overlength_items"):
            # primary already excludes overlength
            pass
    decision = apply_decision_rule(
        bm25_exact_coverage=cov_agg["bm25_2048"].get("exact_evidence_coverage"),
        bm25_accuracy=bm25_acc,
        span_oracle_accuracy=span_acc,
        n_exact_and_incorrect=cats.get("exact_evidence_present_and_incorrect", 0),
        annotations_reliable=str(audit_summary.get("annotation_reliability")),
        span_oracle_run=bool(span_result.get("run")),
    )

    metrics = {
        "experiment_id": cfg.experiment_id,
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "dev_patients": split["dev_patients"],
        "reserved_patients_accessed": False,
        "annotation_audit": audit_summary,
        "coverage_by_condition": cov_agg,
        "bm25_span_categories": cats,
        "paired_outcomes": paired,
        "descriptive": desc,
        "span_oracle": {
            "run": span_result.get("run"),
            "reason": span_result.get("reason"),
            "excluded_overlength_items": span_result.get("excluded_overlength_items"),
            "n_eligible": span_result.get("n_eligible"),
            "aggregate": span_result.get("aggregate"),
            "mean_latency_s": span_result.get("mean_latency_s"),
            "median_latency_s": span_result.get("median_latency_s"),
            "mean_input_tokens": span_result.get("mean_input_tokens"),
            "median_input_tokens": span_result.get("median_input_tokens"),
            "invalid_outputs": (span_result.get("aggregate") or {}).get("n_invalid"),
        },
        "decision": decision,
        "groq_called": False,
        "different_model_run": False,
        "parent_runs": list(cfg.parent_run_ids),
        "config_hash": config_hash(cfg),
        "model_revision": cfg.model_revision,
        "dataset_revision": cfg.dataset_revision,
        "limitations": [
            "Development patients only (n=40).",
            "JSON fractional spans and CSV offsets disagree on some intervals; canonical source is CSV document-relative exclusive offsets.",
            "Document-level gold IDs are not the same as exact annotated passage coverage.",
            "No reserved-set or publication-level claim.",
        ],
    }

    _write_json(dest / "metrics.json", metrics)
    _write_json(dest / "annotation_audit.json", audit_summary)
    _write_jsonl(
        dest / "annotation_item_stats.jsonl",
        [
            {
                "item_id": a.item_id,
                "patient_id": a.patient_id,
                "question_no": a.question_no,
                "gold_text_ids": a.gold_text_ids,
                "json_raw_span_count": a.json_raw_span_count,
                "csv_raw_row_count": a.csv_raw_row_count,
                "merged_interval_count": len(a.merged_intervals),
                "n_json_csv_agree": a.n_json_csv_agree,
                "n_json_csv_disagree": a.n_json_csv_disagree,
                "merged_intervals": [
                    {"text_id": iv.text_id, "start": iv.start, "end": iv.end} for iv in a.merged_intervals
                ],
                "issues": a.issues,
            }
            for a in item_anns
        ],
    )
    for cond, rows in cov.items():
        slim = [{k: v for k, v in r.items() if k != "intervals"} | {"n_interval_rows": len(r.get("intervals") or [])} for r in rows]
        _write_jsonl(dest / f"coverage_{cond}.jsonl", slim)
    _write_jsonl(dest / "bm25_attribution.jsonl", bm25_rows)
    _write_json(dest / "paired_outcomes.json", paired)
    constructions = span_result.get("constructions") or []
    _write_jsonl(dest / "span_oracle_constructions.jsonl", constructions)
    pred_rows = span_result.get("predictions") or []
    _write_jsonl(dest / "predictions.jsonl", pred_rows)

    summary = _markdown_summary(metrics)
    (dest / "summary.md").write_text(summary)
    status = {
        "run_id": cfg.fixed_run_id or cfg.experiment_id,
        "status": "completed",
        "inference_performed": bool(span_result.get("run")),
        "groq_called": False,
        "reserved_patients_accessed": False,
    }
    _write_json(dest / "status.json", status)
    write_checksums(dest)

    upsert_run(
        {
            "run_id": cfg.fixed_run_id or cfg.experiment_id,
            "status": "completed",
            "experiment_id": cfg.experiment_id,
            "parent_run_id": cfg.parent_run_ids[0] if cfg.parent_run_ids else None,
            "artifact_path": f"artifacts/runs/{cfg.fixed_run_id or cfg.experiment_id}",
            "metrics_path": f"artifacts/runs/{cfg.fixed_run_id or cfg.experiment_id}/metrics.json",
            "predictions_path": f"artifacts/runs/{cfg.fixed_run_id or cfg.experiment_id}/predictions.jsonl",
            "config_path": f"artifacts/runs/{cfg.fixed_run_id or cfg.experiment_id}/config.yaml",
            "workbook_sheet": "Failure Attribution 1",
            "zotero_note_key": None,
            "model_revision": cfg.model_revision,
            "dataset_revision": cfg.dataset_revision,
            "overwrite_protected": True,
        }
    )
    return dest


def _markdown_summary(metrics: dict[str, Any]) -> str:
    audit = metrics["annotation_audit"]
    cov = metrics["coverage_by_condition"]
    cats = metrics["bm25_span_categories"]
    so = metrics["span_oracle"]
    dec = metrics["decision"]
    lines = [
        "# failure_attribution_1_qwen25_1p5b",
        "",
        "Development diagnostic. No reserved patients. Groq not used. Parent runs not rerun.",
        "",
        f"Annotation reliability: {audit.get('annotation_reliability')}",
        f"Canonical spans: {audit.get('canonical_source')}",
        "",
        "Exact-evidence coverage (share of items with all merged annotated intervals fully covered):",
    ]
    for k in CONDITION_LABELS:
        row = cov.get(k) or {}
        lines.append(f"- {k}: {row.get('exact_evidence_coverage')}")
    lines += ["", "BM25 span categories:"]
    for k, v in cats.items():
        lines.append(f"- {k}: {v}")
    lines += [
        "",
        f"Span-oracle run: {so.get('run')} ({so.get('reason')})",
        f"Decision: {dec.get('primary_bottleneck')}",
        f"Recommendation: {dec.get('recommendation')}",
        "",
        "Do not treat document-level recall as exact evidence recall.",
    ]
    return "\n".join(lines) + "\n"
