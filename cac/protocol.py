from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from cac.paths import project_root

PROTOCOL_PATH = "docs/protocols/STAGE1_TASK1_RESERVED_PROTOCOL.md"
PROTOCOL_CONFIG_PATH = "configs/stage1_task1_reserved_protocol.json"
ORIGINAL_V1_0_DOCUMENT_SHA256 = "3345e0c1f52c2944c1fbcea6d6aec7258e61902f4113c05787ed67096aaa8697"
ORIGINAL_V1_0_CONFIGURATION_SHA256 = "26489f4ffc5cd9d3188795c1cd49ba385365a785e5a8296fd3cb5eea671fb554"

FROZEN_SELECTOR_TO_METHOD = {
    "bm25_neighbor_1_2048": "bm25_neighbor",
    "bm25_2048": "bm25",
    "long_same_patient_16k": "long_context",
    "span_oracle_padded": "span_oracle_padded",
}
MANDATORY_TIMED_CONDITIONS = (
    "qwen25_3b_bm25_neighbor_1_2048",
    "qwen25_3b_bm25_2048",
    "qwen25_3b_long_same_patient_16k",
    "qwen25_1p5b_bm25_neighbor_1_2048",
)

ALLOWED_CONDITION_IDS = frozenset(
    {
        "qwen25_3b_bm25_neighbor_1_2048",
        "qwen25_3b_bm25_2048",
        "qwen25_3b_long_same_patient_16k",
        "qwen25_1p5b_bm25_neighbor_1_2048",
        "qwen25_1p5b_bm25_2048",
        "qwen25_3b_span_oracle_padded",
        "qwen25_1p5b_span_oracle_padded",
    }
)
ALLOWED_SELECTORS = frozenset(
    {"bm25_neighbor_1_2048", "bm25_2048", "long_same_patient_16k", "span_oracle_padded"}
)
PROHIBITED_CONDITION_TOKENS = (
    "random_context",
    "repository_head",
    "dense",
    "bge",
    "bm25_capped_neighbor",
    "bm25_anchor_preserving_neighbor",
    "clear",
    "qccs",
    "7b",
    "groq",
    "llama",
)
REQUIRED_KEYS = (
    "protocol_id",
    "status",
    "reserved_evaluation_authorized",
    "execute_inference",
    "groq_approved",
    "dataset",
    "split",
    "readers",
    "prompt_template_version",
    "parser",
    "decoding",
    "chunking",
    "budgets",
    "selectors",
    "conditions",
    "prohibited_condition_tokens",
    "primary_outcome",
    "primary_comparison",
    "secondary_comparisons",
    "statistics",
    "efficiency",
    "span_oracle_reporting",
    "protocol_version",
    "original_v1_0_hashes",
    "token_accounting",
    "long_context_rule",
    "oom_policy",
    "coverage_proxy",
)


class ProtocolError(ValueError):
    pass


def load_protocol_config(path: Path | None = None) -> dict[str, Any]:
    p = path or (project_root() / PROTOCOL_CONFIG_PATH)
    return json.loads(p.read_text())


def validate_stage1_protocol(raw: dict[str, Any]) -> None:
    missing = [k for k in REQUIRED_KEYS if k not in raw]
    if missing:
        raise ProtocolError(f"Missing protocol fields: {missing}")
    if raw["protocol_id"] != "stage1_task1_reserved_protocol":
        raise ProtocolError("Unexpected protocol_id")
    if raw.get("protocol_version") != "1.1":
        raise ProtocolError("Protocol version must be 1.1")
    hashes = raw.get("original_v1_0_hashes") or {}
    if hashes.get("document_sha256") != ORIGINAL_V1_0_DOCUMENT_SHA256:
        raise ProtocolError("Original document hash mismatch")
    if hashes.get("configuration_sha256") != ORIGINAL_V1_0_CONFIGURATION_SHA256:
        raise ProtocolError("Original configuration hash mismatch")
    if raw["status"] != "frozen_awaiting_approval":
        raise ProtocolError("Protocol is not in frozen_awaiting_approval status")
    if raw["reserved_evaluation_authorized"] is not False:
        raise ProtocolError("Reserved evaluation must remain unauthorized until Nirman approves")
    if raw["execute_inference"] is not False:
        raise ProtocolError("Protocol freeze must not enable inference")
    if raw["groq_approved"] is not False:
        raise ProtocolError("Groq is not approved in this protocol")
    if raw["dataset"]["revision"] != "479922279ce8fa528fe2cd87d854c6a2f8365d21":
        raise ProtocolError("Dataset revision mismatch")
    if raw["prompt_template_version"] != "oracle_gate1_fixed_v1":
        raise ProtocolError("Prompt mismatch")
    if raw["parser"] != "fixed_a_e":
        raise ProtocolError("Parser mismatch")
    dec = raw["decoding"]
    if dec["temperature"] != 0.0 or dec["sampling"] is not False or dec["greedy"] is not True:
        raise ProtocolError("Decoding configuration mismatch")
    if raw["chunking"] != {"chunk_size_tokens": 256, "chunk_overlap_tokens": 32}:
        raise ProtocolError("Chunking mismatch")
    if raw["budgets"]["document_tokens_practical"] != 2048:
        raise ProtocolError("Practical budget mismatch")
    if raw["budgets"]["document_tokens_long"] != 16384:
        raise ProtocolError("Long-context budget mismatch")
    if raw["selectors"]["candidate"] != "bm25_neighbor_1_2048":
        raise ProtocolError("Candidate selector mismatch")
    if raw["selectors"]["baseline"] != "bm25_2048":
        raise ProtocolError("Baseline selector mismatch")
    readers = raw["readers"]
    if readers["primary"]["revision"] != "4f83f8f146fdf28b512a06562b671d7af4fab457":
        raise ProtocolError("Primary reader revision mismatch")
    if readers["scale"]["revision"] != "8b403126fc14f14cfc99bb4cfa72ecbc129ea677":
        raise ProtocolError("Scale reader revision mismatch")
    if set(raw["split"]["dev_patients"]) & set(raw["split"]["reserved_patients"]):
        raise ProtocolError("Development and reserved patients overlap")
    ids = []
    for cond in raw["conditions"]:
        cid = cond["id"]
        ids.append(cid)
        if cid not in ALLOWED_CONDITION_IDS:
            raise ProtocolError(f"Unpermitted condition: {cid}")
        if cond["selector"] not in ALLOWED_SELECTORS:
            raise ProtocolError(f"Unpermitted selector: {cond['selector']}")
        if cond["role"] == "diagnostic_oracle" and cond.get("deployable"):
            raise ProtocolError("Span oracle must not be deployable")
    if set(ids) != ALLOWED_CONDITION_IDS:
        raise ProtocolError("Condition matrix does not match the frozen set")
    joined = " ".join(ids).lower()
    for token in PROHIBITED_CONDITION_TOKENS:
        if token in joined:
            raise ProtocolError(f"Prohibited condition token in matrix: {token}")
    listed = tuple(raw["prohibited_condition_tokens"])
    if listed != PROHIBITED_CONDITION_TOKENS:
        raise ProtocolError("prohibited_condition_tokens must match the frozen list")
    pc = raw["primary_comparison"]
    if pc["a"] != "qwen25_3b_bm25_neighbor_1_2048" or pc["b"] != "qwen25_3b_long_same_patient_16k":
        raise ProtocolError("Primary comparison mismatch")
    if pc["strict_noninferiority_margin_pp"] != -5.0:
        raise ProtocolError("Strict NI margin mismatch")
    if pc["sensitivity_noninferiority_margin_pp"] != -10.0:
        raise ProtocolError("Sensitivity NI margin mismatch")
    stats = raw["statistics"]
    if stats["bootstrap_seed"] != 20260912 or stats["bootstrap_replicates"] < 10000:
        raise ProtocolError("Bootstrap plan mismatch")
    if stats["cluster_unit"] != "patient":
        raise ProtocolError("Cluster unit must be patient")
    if raw["efficiency"]["question_index"] != 0:
        raise ProtocolError("Efficiency subset must use frozen question index 0")
    if raw["efficiency"]["measured_repeats"] != 5 or raw["efficiency"]["warmups_excluded"] != 3:
        raise ProtocolError("Efficiency repeat plan mismatch")
    if tuple(raw["efficiency"]["timed_conditions"]) != MANDATORY_TIMED_CONDITIONS:
        raise ProtocolError("Mandatory timed conditions mismatch")
    if raw["coverage_proxy"]["name"] != "answer_without_gold_document_rate":
        raise ProtocolError("Coverage proxy name mismatch")
    if raw["oom_policy"]["primary_denominator"] != "all_eligible_items":
        raise ProtocolError("OOM primary denominator mismatch")
    if raw["span_oracle_reporting"].get("canonical_construction") != "csv_document_relative_exclusive_offsets":
        raise ProtocolError("Span-oracle construction mismatch")
    if raw["span_oracle_reporting"].get("agreement_subset_filters_predictions_not_contexts") is not True:
        raise ProtocolError("Agreement-subset rule mismatch")
    if raw["long_context_rule"].get("chronological") is not False:
        raise ProtocolError("Long context must not be claimed chronological")
    if raw["token_accounting"]["document_budget_includes_separators"] is not True:
        raise ProtocolError("Separator accounting mismatch")
    if raw["span_oracle_reporting"]["deployable"] is not False:
        raise ProtocolError("Span oracle reporting must remain diagnostic")


def sha256_file(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def resolve_frozen_condition(condition: dict[str, Any], protocol: dict[str, Any]) -> dict[str, Any]:
    selector = condition["selector"]
    if selector not in FROZEN_SELECTOR_TO_METHOD:
        raise ProtocolError(f"Unresolvable selector: {selector}")
    if condition["reader"] == "qwen25_3b":
        reader = protocol["readers"]["primary"]
    elif condition["reader"] == "qwen25_1p5b":
        reader = protocol["readers"]["scale"]
    else:
        raise ProtocolError(f"Unresolvable reader: {condition['reader']}")
    return {
        "condition_id": condition["id"],
        "method_name": FROZEN_SELECTOR_TO_METHOD[selector],
        "selector": selector,
        "reader": reader,
        "budget_tokens": condition["budget_tokens"],
        "prompt_template_version": protocol["prompt_template_version"],
        "parser": protocol["parser"],
        "deployable": condition.get("deployable"),
    }
