"""Existing-results synthesis. No model calls and no new datasets.

Reads sanitized planning JSON plus local EHRNoteQA confirmation checkpoints.
Writes only aggregate numbers. Prompt text, completions, and identifiers are dropped.
"""

from __future__ import annotations

import hashlib
import json
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PLANNING = ROOT / "docs" / "planning"
CHECKPOINTS = (
    ROOT
    / "physionet-protected"
    / "ehrnoteqa-context-amount-v1"
    / "stage_e2"
    / "checkpoints"
)
OUT = PLANNING / "cross_dataset_synthesis_v1.json"
SEED = 20261016
REPS = 10_000
SAFE_FIELDS = (
    "correct",
    "effective_document_tokens",
    "end_to_end_s",
    "full_document_tokens",
    "item_sha256",
    "model_id",
    "parser_status",
    "requested",
    "reused",
    "stratum",
    "technical_status",
)
EXPECTED = {
    "docs/protocols/EHRNOTEQA_CONTEXT_AMOUNT_PROTOCOL_v1.md": "afddefb8f4a149db3d05e4db485ddf8b027c2feab6196543e891da913ddf2211",
    "configs/ehrnoteqa_context_amount_protocol_v1.json": "fa3b07bc536b8135e4a973fd466426e6e277fda3a50e6bf349749e30c0a3b14f",
}
SOURCE_FILES = (
    "docs/planning/ehrnoteqa_stage_e1_aggregates.json",
    "docs/planning/ehrnoteqa_stage_e2_aggregates.json",
    "docs/planning/stage_c_sanitized_aggregates.json",
    "docs/planning/rq3_model_scale_sanitized_aggregates.json",
    "docs/planning/quality_aware_bm25_sanitized_aggregates.json",
    "docs/planning/synthetic_mechanism_results.json",
    "docs/planning/pubmedqa_closeout.json",
    "docs/planning/ehrnoteqa_context_amount_protocol_manifest.json",
)


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _ci(draws: list[float]) -> dict[str, float]:
    last = len(draws) - 1
    return {"low": draws[int(0.025 * last)], "high": draws[int(0.975 * last)]}


def _bootstrap_mean_difference(left: list[float], right: list[float]) -> dict:
    n = len(left)
    if n == 0 or n != len(right):
        raise RuntimeError("paired vectors differ")
    observed = (sum(left) / n) - (sum(right) / n)
    rng = random.Random(SEED)
    draws = []
    for _ in range(REPS):
        picks = [rng.randrange(n) for _ in range(n)]
        draws.append((sum(left[i] for i in picks) / n) - (sum(right[i] for i in picks) / n))
    draws.sort()
    return {"n": n, "difference": observed, "ci95": _ci(draws), "seed": SEED, "replicates": REPS}


def _bootstrap_ratio_savings(baseline: list[float], policy: list[float]) -> dict:
    n = len(baseline)
    observed_base = sum(baseline) / n
    observed_policy = sum(policy) / n
    observed = (observed_base - observed_policy) / observed_base
    rng = random.Random(SEED)
    draws = []
    for _ in range(REPS):
        picks = [rng.randrange(n) for _ in range(n)]
        base = sum(baseline[i] for i in picks) / n
        chosen = sum(policy[i] for i in picks) / n
        draws.append((base - chosen) / base)
    draws.sort()
    return {
        "savings_fraction": observed,
        "ci95": _ci(draws),
        "baseline_mean": observed_base,
        "policy_mean": observed_policy,
        "seed": SEED,
        "replicates": REPS,
    }


def _load_rows() -> tuple[list[dict], str]:
    if not CHECKPOINTS.is_dir():
        raise RuntimeError("confirmation checkpoints are not available locally")
    digest = hashlib.sha256()
    rows = []
    for path in sorted(CHECKPOINTS.glob("*.json")):
        payload = json.loads(path.read_text(encoding="utf-8"))
        row = {field: payload[field] for field in SAFE_FIELDS}
        if row["technical_status"] != "success":
            raise RuntimeError("non-success checkpoint encountered")
        rows.append(row)
        digest.update(json.dumps(row, sort_keys=True, separators=(",", ":")).encode())
    return rows, digest.hexdigest()


def _paired(rows: list[dict]) -> dict[str, dict[str, dict]]:
    grouped: dict[str, dict[str, dict]] = {}
    for row in rows:
        grouped.setdefault(f"{row['model_id']}|{row['item_sha256']}", {})[row["requested"]] = row
    return grouped


def _selected(short: dict, full: dict) -> dict:
    if short["full_document_tokens"] != full["full_document_tokens"]:
        raise RuntimeError("paired full length disagrees")
    if short["stratum"] != full["stratum"]:
        raise RuntimeError("paired stratum disagrees")
    level = short["stratum"].split("|", 1)[0]
    identical = short["effective_document_tokens"] == full["effective_document_tokens"]
    if short["full_document_tokens"] <= 2048 and not identical:
        raise RuntimeError("short record was not an identical stream")
    if identical and short["correct"] != full["correct"]:
        raise RuntimeError("identical stream changed the saved label")
    if level == "level1" or identical:
        chosen = short
    elif level == "level2":
        chosen = full
    else:
        raise RuntimeError("unexpected level")
    if identical:
        donor = short if not short["reused"] else full
        return {
            "correct": donor["correct"],
            "tokens": donor["effective_document_tokens"],
            "seconds": donor["end_to_end_s"],
            "condition": "identical_stream",
        }
    return {
        "correct": chosen["correct"],
        "tokens": chosen["effective_document_tokens"],
        "seconds": chosen["end_to_end_s"],
        "condition": chosen["requested"],
    }


def _policy(rows: list[dict]) -> dict:
    grouped = _paired(rows)
    by_model: dict[str, list[dict]] = {}
    for key, pair in grouped.items():
        model_id, _item = key.split("|", 1)
        if set(pair) != {"P_2048", "P_full"}:
            raise RuntimeError("item is missing a frozen condition")
        by_model.setdefault(model_id, []).append(pair)
    models = {}
    for model_id, pairs in sorted(by_model.items()):
        always_short_correct = []
        always_full_correct = []
        policy_correct = []
        short_tokens = []
        full_tokens = []
        policy_tokens = []
        short_seconds = []
        full_seconds = []
        policy_seconds = []
        level1 = 0
        level2 = 0
        identical = 0
        for pair in pairs:
            short = pair["P_2048"]
            full = pair["P_full"]
            chosen = _selected(short, full)
            if chosen["condition"] == "identical_stream":
                identical += 1
                full_row = short if not short["reused"] else full
            else:
                full_row = full
            if short["stratum"].startswith("level1"):
                level1 += 1
            elif short["stratum"].startswith("level2"):
                level2 += 1
            always_short_correct.append(float(bool(short["correct"])))
            always_full_correct.append(float(bool(full["correct"])))
            policy_correct.append(float(bool(chosen["correct"])))
            short_tokens.append(float(short["effective_document_tokens"]))
            full_tokens.append(float(full_row["effective_document_tokens"]))
            policy_tokens.append(float(chosen["tokens"]))
            short_seconds.append(float(short["end_to_end_s"] if not short["reused"] else full_row["end_to_end_s"]))
            full_seconds.append(float(full_row["end_to_end_s"]))
            policy_seconds.append(float(chosen["seconds"]))
        n = len(pairs)
        models[model_id] = {
            "n": n,
            "level1_items": level1,
            "level2_items": level2,
            "identical_stream_items": identical,
            "always_2048": {
                "correct": int(sum(always_short_correct)),
                "accuracy": sum(always_short_correct) / n,
                "mean_document_tokens": sum(short_tokens) / n,
                "mean_end_to_end_s": sum(short_seconds) / n,
            },
            "always_full": {
                "correct": int(sum(always_full_correct)),
                "accuracy": sum(always_full_correct) / n,
                "mean_document_tokens": sum(full_tokens) / n,
                "mean_end_to_end_s": sum(full_seconds) / n,
            },
            "level_policy": {
                "correct": int(sum(policy_correct)),
                "accuracy": sum(policy_correct) / n,
                "mean_document_tokens": sum(policy_tokens) / n,
                "mean_end_to_end_s": sum(policy_seconds) / n,
                "rule": "Level 1 uses P_2048; Level 2 uses P_full; full length at or below 2048 reuses the identical stream",
            },
            "contrasts": {
                "policy_minus_always_2048_accuracy": _bootstrap_mean_difference(policy_correct, always_short_correct),
                "policy_minus_always_full_accuracy": _bootstrap_mean_difference(policy_correct, always_full_correct),
                "full_minus_2048_accuracy_all_items": _bootstrap_mean_difference(always_full_correct, always_short_correct),
                "token_savings_versus_always_full": _bootstrap_ratio_savings(full_tokens, policy_tokens),
                "time_savings_versus_always_full": _bootstrap_ratio_savings(full_seconds, policy_seconds),
            },
        }
    return models


def _verify_sources() -> dict[str, str]:
    hashes = {}
    for relative, expected in EXPECTED.items():
        actual = _sha256(ROOT / relative)
        if actual != expected:
            raise RuntimeError(f"hash mismatch for {relative}")
        hashes[relative] = actual
    for relative in SOURCE_FILES:
        hashes[relative] = _sha256(ROOT / relative)
    return hashes


def build() -> dict:
    hashes = _verify_sources()
    e2 = json.loads((PLANNING / "ehrnoteqa_stage_e2_aggregates.json").read_text(encoding="utf-8"))
    stage_c = json.loads((PLANNING / "stage_c_sanitized_aggregates.json").read_text(encoding="utf-8"))
    if e2["status"] != "ehrnoteqa_stage_e2_complete_execution_closed":
        raise RuntimeError("Stage E2 is not closed")
    if e2["decision"]["decision"] != "common_long_context_benefit":
        raise RuntimeError("frozen decision changed")
    rows, checkpoint_digest = _load_rows()
    if len(rows) != e2["checkpoint_rows"]:
        raise RuntimeError("checkpoint count disagrees with the aggregate")
    from cac.ehrnoteqa_stage_e1 import confirmation_decision

    recomputed = confirmation_decision(rows)
    if recomputed["decision"] != "common_long_context_benefit":
        raise RuntimeError("recomputed decision disagrees")
    for model_id in ("llama32_3b", "llama31_8b", "llama32_1b"):
        saved = e2["decision"]["models"][model_id]["difference"]
        if recomputed["models"][model_id]["difference"] != saved:
            raise RuntimeError(f"recomputed effect disagrees for {model_id}")
    budgets = stage_c["analysis"]["accuracy_by_requested_budget"]
    payload = {
        "analysis_class": "existing_results_only",
        "new_inference": False,
        "new_dataset": False,
        "protocol_changed": False,
        "observations_pooled_across_datasets": False,
        "central_hypothesis_status": "not_supported",
        "central_hypothesis_wording": "Compact high-utility context has not been shown to make the 1B model comparable to a larger model on unfiltered context.",
        "narrower_supported_statement": "Inside the EHRNoteQA confirmation set, full discharge context improved 3B and 8B accuracy relative to 2,048 tokens. The 1B effect was near zero. The LongHealth 3B maximum-context point estimate matched 2,048 tokens.",
        "future_experiment_authorized": False,
        "recommended_next_focus": "manuscript_completion",
        "source_sha256": hashes,
        "checkpoint_safe_field_sha256": checkpoint_digest,
        "ehrnoteqa_confirmation": {
            "patients": e2["population"],
            "primary_n": e2["decision"]["models"]["llama32_3b"]["n"],
            "decision": e2["decision"]["decision"],
            "effects": {
                model_id: {
                    "difference": e2["decision"]["models"][model_id]["difference"],
                    "ci95": e2["decision"]["models"][model_id]["ci95"],
                    "holm_corrected_interval": e2["decision"]["models"][model_id]["holm_corrected_interval"],
                }
                for model_id in ("llama32_1b", "llama32_3b", "llama31_8b")
            },
            "level1": e2["subgroups"]["level1"],
            "level2": e2["subgroups"]["level2"],
            "all_item_accuracy": {
                "llama32_1b": {"P_2048": 332 / 770, "P_full": 334 / 770},
                "llama32_3b": {"P_2048": 533 / 770, "P_full": 595 / 770},
                "llama31_8b": {"P_2048": 580 / 770, "P_full": 630 / 770},
            },
        },
        "longhealth_stage_c_3b": {
            "n": 160,
            "accuracy": {key: budgets[key]["accuracy"] for key in ("2048", "4096", "8192", "16384")},
            "max_minus_2048_point_difference": budgets["16384"]["accuracy"] - budgets["2048"]["accuracy"],
            "mean_effective_tokens_at_requested_maximum": budgets["16384"]["mean_effective_document_tokens"],
        },
        "ehrnoteqa_development_effects": e2["e1_comparison"]["e1_effects"],
        "adaptive_policy": {
            "label": "post_hoc_exploratory",
            "not_confirmation": True,
            "not_an_optimized_selector": True,
            "not_a_validated_deployment_policy": True,
            "frozen_before_stage_e2": False,
            "models": _policy(rows),
        },
        "claim_separation": {
            "confirmed_within_ehrnoteqa": "3B and 8B full-minus-2048 common benefit on 547 confirmation items",
            "replicated_between_development_and_confirmation": "positive direction for 3B and 8B inside EHRNoteQA",
            "different_across_datasets": "LongHealth 3B maximum versus 2048 point difference is zero; EHRNoteQA 3B and 8B effects are positive",
            "exploratory": "Level 1 uses 2048 and Level 2 uses full context, computed after E2",
            "contradicted": "quality-aware reranker did not beat BM25; context does not substitute for scale",
            "unsupported": "central hypothesis; clinical validation; a cause for the dataset difference; a deployment policy",
        },
    }
    if payload["longhealth_stage_c_3b"]["max_minus_2048_point_difference"] != 0:
        raise RuntimeError("LongHealth point difference is not the saved zero")
    text = json.dumps(payload, indent=2, sort_keys=True)
    for forbidden in ("raw_output", "patient_id", "BEGIN DOCUMENTS", "/Users/", "choice_A", "question"):
        if forbidden in text:
            raise RuntimeError(f"forbidden marker in synthesis output: {forbidden}")
    OUT.write_text(text + "\n", encoding="utf-8")
    return payload


if __name__ == "__main__":
    result = build()
    policy = result["adaptive_policy"]["models"]
    for model_id, row in policy.items():
        print(
            model_id,
            "policy",
            round(row["level_policy"]["accuracy"], 4),
            "full",
            round(row["always_full"]["accuracy"], 4),
            "2048",
            round(row["always_2048"]["accuracy"], 4),
            "token_save",
            round(row["contrasts"]["token_savings_versus_always_full"]["savings_fraction"], 4),
            "time_save",
            round(row["contrasts"]["time_savings_versus_always_full"]["savings_fraction"], 4),
        )
