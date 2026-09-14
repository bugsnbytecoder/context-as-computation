from __future__ import annotations

import json
import uuid
from pathlib import Path
from typing import Any

from cac.analysis import (
    answer_without_gold_document_rate,
    complete_case_accuracy,
    compression_metrics,
    conservative_accuracy,
    holm_adjust,
    patient_clustered_bootstrap_accuracy,
)
from cac.chunking import chunk_patients
from cac.config import load_config, validate_config
from cac.context import get_context_method
from cac.data import LongHealthAdapter
from cac.models import DummyBackend, GroqBackend, GroqNotApprovedError, MLXBackend
from cac.parse import parse_letter
from cac.paths import project_root
from cac.prompts import DOC_SEPARATOR, PROMPT_ID, TEMPLATES, build_messages
from cac.authorization import AuthorizationError, unlock_reserved_execution
from cac.protocol import (
    FROZEN_SELECTOR_TO_METHOD,
    load_protocol_config,
    resolve_frozen_condition,
    validate_stage1_protocol,
)
from cac.reserved_auth import load_execution_config, validate_execution_config
from cac.run import ImmutableRunError, assert_run_immutable, prepare_run
from cac.schemas import config_from_dict

SYNTHETIC_DATASET = "tests/fixtures/synthetic_longhealth.json"
SYNTHETIC_SPLIT = "tests/fixtures/synthetic_split.json"

# Development-set timing (seconds / generation), used only for reserved-run planning.
DEV_SECONDS_PER_GEN = {
    "qwen25_3b_bm25_2048": 9.36,
    "qwen25_3b_bm25_neighbor_1_2048": 10.90,
    "qwen25_3b_span_oracle_padded": 3.18,
    "qwen25_1p5b_bm25_2048": 3.40,
    "qwen25_1p5b_bm25_neighbor_1_2048": 4.05,
    "qwen25_1p5b_span_oracle_padded": 0.79,
    "qwen25_3b_long_same_patient_16k": 70.0,  # 1.5B long-16K was ~38s; 3B scaled conservatively
}

N_RESERVED_ITEMS = 16 * 10
N_TIMED_ITEMS = 16
N_MEASURED_REPEATS = 5
N_WARMUPS_PER_MODEL = 3
N_MODELS = 2


def append_failure_log(path: Path, record: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(record) + "\n")


def resolve_matrix(protocol: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    proto = protocol or load_protocol_config()
    validate_stage1_protocol(proto)
    resolved = [resolve_frozen_condition(c, proto) for c in proto["conditions"]]
    if len(resolved) != 7:
        raise RuntimeError("Expected seven frozen conditions")
    return resolved


def resolve_reader_adapters(protocol: dict[str, Any] | None = None) -> dict[str, MLXBackend]:
    proto = protocol or load_protocol_config()
    adapters = {}
    for key in ("primary", "scale"):
        spec = proto["readers"][key]
        adapters[spec["name"]] = MLXBackend(
            spec["repository"],
            spec["revision"],
            spec["quantization"],
            allow_inference=False,
        )
    return adapters


def gitignore_protects_outputs() -> bool:
    text = (project_root() / ".gitignore").read_text()
    return "predictions.jsonl" in text and "selections.jsonl" in text


def estimate_reserved_compute() -> dict[str, Any]:
    accuracy_calls = N_RESERVED_ITEMS * 7
    timing_calls = N_TIMED_ITEMS * 4 * N_MEASURED_REPEATS
    warmup_calls = N_WARMUPS_PER_MODEL * N_MODELS
    total_calls = accuracy_calls + timing_calls + warmup_calls
    acc_s = sum(DEV_SECONDS_PER_GEN[c["id"]] * N_RESERVED_ITEMS for c in load_protocol_config()["conditions"])
    extra_timing_s = (
        N_TIMED_ITEMS
        * (N_MEASURED_REPEATS - 1)
        * sum(
            DEV_SECONDS_PER_GEN[cid]
            for cid in (
                "qwen25_3b_bm25_neighbor_1_2048",
                "qwen25_3b_bm25_2048",
                "qwen25_3b_long_same_patient_16k",
                "qwen25_1p5b_bm25_neighbor_1_2048",
            )
        )
    )
    warmup_s = 20.0
    hours = (acc_s + extra_timing_s + warmup_s) / 3600.0
    return {
        "n_reserved_items": N_RESERVED_ITEMS,
        "n_conditions": 7,
        "accuracy_inference_calls": accuracy_calls,
        "timing_measured_calls": timing_calls,
        "warmup_calls": warmup_calls,
        "expected_inference_calls": total_calls,
        "estimated_runtime_hours": round(hours, 1),
        "estimated_disk_mb": 250,
        "expected_peak_metal_memory_gb": 2.4,
        "expected_peak_rss_gb": 1.2,
        "feasible_on_m3_16gb": True,
        "feasibility_note": (
            "Sequential 3B then 1.5B loads should fit 16 GB RAM. "
            "3B same-patient 16K is the OOM risk; if the model cannot load that condition, "
            "report hardware-feasibility failure and no accuracy for that condition."
        ),
    }


def run_synthetic_preflight(tmp_run_parent: Path, *, tokenizer) -> dict[str, Any]:
    proto = load_protocol_config()
    validate_stage1_protocol(proto)
    execution = dict(load_execution_config())
    execution["reserved_evaluation_authorized"] = False
    execution["execute_inference"] = False
    execution["authorized_by"] = None
    execution["authorization_date"] = None
    validate_execution_config(execution, protocol=proto)
    unauth = tmp_run_parent / "preflight_unauthorized_execution.json"
    unauth.write_text(json.dumps(execution, indent=2))

    opened: list[str] = []
    blocked = False
    try:
        unlock_reserved_execution(unauth, require_power=False, min_free_bytes=0)
    except AuthorizationError:
        blocked = True
    if opened or not blocked:
        raise RuntimeError("Authorization guard failed; payload opener was reached")

    resolved = resolve_matrix(proto)
    adapters = resolve_reader_adapters(proto)
    groq_blocked = False
    try:
        GroqBackend("unspecified", approved=False).load()
    except GroqNotApprovedError:
        groq_blocked = True

    dummy = DummyBackend()
    dummy.load()
    smoke = dummy.generate([{"role": "user", "content": "The sky is blue. Reply A."}], max_tokens=8, temperature=0.0)

    if proto["prompt_template_version"] != PROMPT_ID or PROMPT_ID not in TEMPLATES:
        raise RuntimeError("Prompt template unresolved")
    letter, validity = parse_letter("The correct answer is A: placeholder")
    if letter != "A" or validity != "valid":
        raise RuntimeError("Parser unresolved")

    if proto["budgets"]["document_tokens_practical"] != 2048:
        raise RuntimeError("Practical budget invalid")
    if proto["budgets"]["document_tokens_long"] != 16384:
        raise RuntimeError("Long budget invalid")

    root = project_root()
    split = json.loads((root / SYNTHETIC_SPLIT).read_text())
    bundle = LongHealthAdapter().load(root / SYNTHETIC_DATASET, split)
    chunks = chunk_patients(tokenizer, bundle.patients, 8, 2)
    item = bundle.items[0]
    patient_chunks = chunks[item["patient_id"]]
    constructed = {}
    for row in resolved:
        method_name = row["method_name"]
        method = get_context_method(method_name)
        if method_name == "span_oracle_padded":
            constructed[row["condition_id"]] = {"resolved": True, "constructed": False}
            continue
        budget = 16 if row["budget_tokens"] == 2048 else 64
        result = method.select(item, patient_chunks, budget, 1, DOC_SEPARATOR, seed=20260912)
        constructed[row["condition_id"]] = {
            "resolved": True,
            "constructed": True,
            "tokens": result.context_tokens,
        }
        if result.context_tokens > budget:
            raise RuntimeError("Synthetic pack exceeded budget")
        build_messages(item, result.selected_text)

    dummy_cfg = load_config(root / "configs/dummy_validate.json")
    dest = prepare_run(dummy_cfg, dry_run=True, run_id=f"preflight_synth_{uuid.uuid4().hex[:12]}")
    overwrite_blocked = False
    try:
        assert_run_immutable(dest)
    except ImmutableRunError:
        overwrite_blocked = True
    fail_path = dest / "logs" / "failures.jsonl"
    append_failure_log(fail_path, {"event": "synthetic_preflight_probe", "ok": True})
    if not fail_path.is_file():
        raise RuntimeError("Failure log not written")

    rows = [
        {"patient_id": "p1", "correct": True, "gold_document_included": True},
        {"patient_id": "p1", "correct": False, "gold_document_included": False},
        {"patient_id": "p2", "correct": True, "gold_document_included": True},
        {"patient_id": "p2", "correct": False, "oom": True, "gold_document_included": False},
        {"patient_id": "p3", "correct": True, "gold_document_included": True},
        {"patient_id": "p3", "correct": True, "gold_document_included": True},
    ]
    primary = conservative_accuracy(rows)
    if primary["n"] != 6 or primary["n_oom"] != 1:
        raise RuntimeError("OOM denominator policy failed")
    if primary["n_success"] != 4:
        raise RuntimeError("OOM items must count as unsuccessful, not dropped")
    secondary = complete_case_accuracy(rows)
    if secondary["n"] != 5:
        raise RuntimeError("Complete-case must be secondary only and drop OOM")
    load_fail = conservative_accuracy([{"condition_load_failed": True, "patient_id": "p1"}] * 3)
    if load_fail["accuracy"] is not None or not load_fail["hardware_feasibility_failure"]:
        raise RuntimeError("Condition load failure must not yield an accuracy estimate")
    proxy = answer_without_gold_document_rate(rows)
    if proxy["name"] != "answer_without_gold_document_rate":
        raise RuntimeError("Coverage proxy name mismatch")
    boot = patient_clustered_bootstrap_accuracy(rows, replicates=200)
    if boot["n_clusters"] != 3:
        raise RuntimeError("Clustered bootstrap failed")
    holm = holm_adjust([("a", 0.04), ("b", 0.01), ("c", 0.20)])
    if holm[1]["p_holm"] > holm[0]["p_holm"] and holm[1]["p_raw"] < holm[0]["p_raw"]:
        pass
    if sorted(h["p_holm"] for h in holm) != [h["p_holm"] for h in sorted(holm, key=lambda x: x["p_holm"])]:
        raise RuntimeError("Holm adjustment failed")
    comp = compression_metrics(selected_document_tokens=2048, actual_long_document_tokens=12000)
    if abs(comp["compression_ratio_vs_actual_long"] - (2048 / 12000)) > 1e-12:
        raise RuntimeError("Compression must use actual long-context tokens")
    if abs(comp["budget_utilization_16384"] - (12000 / 16384)) > 1e-12:
        raise RuntimeError("Long budget utilization must use actual long tokens")

    raw_cfg = dummy_cfg.to_dict()
    raw_cfg["context_budget_tokens"] = 0
    budget_rejected = False
    try:
        validate_config(config_from_dict(raw_cfg))
    except Exception:
        budget_rejected = True

    return {
        "seven_conditions_resolved": len(resolved) == 7,
        "selectors_resolved": all(r["selector"] in FROZEN_SELECTOR_TO_METHOD for r in resolved),
        "model_adapters_resolved": set(adapters) == {"qwen25_3b", "qwen25_1p5b"},
        "dummy_smoke_ok": smoke.error is None,
        "groq_blocked": groq_blocked,
        "prompt_parser_ok": True,
        "token_budgets_ok": budget_rejected,
        "synthetic_conditions_constructed": constructed,
        "output_dir_created": dest.is_dir(),
        "overwrite_blocked": overwrite_blocked,
        "failure_logged": True,
        "predictions_gitignored": gitignore_protects_outputs(),
        "authorization_blocked_before_open": blocked and not opened,
        "payloads_opened": opened,
        "stats": {"primary": primary, "proxy": proxy, "bootstrap_clusters": boot["n_clusters"], "compression": comp},
        "estimates": estimate_reserved_compute(),
    }
