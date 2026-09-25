from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from cac.paths import project_root

PROTOCOL_DOCUMENT = "docs/protocols/CONTEXT_BUDGET_SWEEP_PROTOCOL_v1.1.md"
PROTOCOL_CONFIG = "configs/context_budget_sweep_protocol_v1.1.json"
EXECUTION_CONFIG = "configs/context_budget_sweep_execution.json"
HASH_MANIFEST = "configs/context_budget_sweep_hash_manifest.json"
HASH_MANIFEST_V1 = "configs/context_budget_sweep_hash_manifest_v1.json"
PROMPT_CONFIG = "configs/prompts/llama32_3b_mcq_v1.json"
AMENDMENT_DOCUMENT = "docs/protocols/CONTEXT_BUDGET_SWEEP_PROTOCOL_AMENDMENT_1.md"
V1_DOCUMENT = "docs/protocols/CONTEXT_BUDGET_SWEEP_PROTOCOL_v1.md"
V1_CONFIG = "configs/context_budget_sweep_protocol_v1.json"

HISTORICAL_V1_DOCUMENT_SHA256 = "fa5cacc20cf286fcc6b7a0c3f86d7d663ee9bb723fbf7a27e550dc558497aff6"
HISTORICAL_V1_CONFIGURATION_SHA256 = "5fa343133f0855ac6815df6b49daf1f1bce4ca8be079e45c553b048b28c8195c"
HISTORICAL_V1_PROMPT_SHA256 = "d2ee84df07c02d0f3bf5cfed58ecb76ac9511add4f0eedd120bfa27022cd2ea3"

FORBIDDEN_PAYLOAD_SUBSTR = (
    "benchmark_v5.json",
    "LongHealth/data",
    "answer_locations.csv",
    "Tasks/2",
    "Tasks/3",
    "task2",
    "task3",
)

FROZEN_BUDGETS = (0, 512, 1024, 2048, 4096, 8192, 16384)
PRIMARY_READER_REPO = "meta-llama/Llama-3.2-3B-Instruct"
PRIMARY_READER_REVISION = "0cb88a4f764b7a12671c53f0838cd831a0843b95"
TOKENIZER_FINGERPRINT = "45f96a949e567f1a"
STATUS = "protocol_frozen_pending_execution_approval"
NO_QUALIFIED_16K_EQUIVALENCE = "No tested budget met the frozen 16K-equivalence criterion."


class ContextBudgetProtocolError(RuntimeError):
    pass


class ContextBudgetAuthorizationError(RuntimeError):
    pass


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def load_json(rel: str) -> dict[str, Any]:
    return json.loads((project_root() / rel).read_text())


def validate_historical_v1_immutable() -> None:
    root = project_root()
    if sha256_file(root / V1_DOCUMENT) != HISTORICAL_V1_DOCUMENT_SHA256:
        raise ContextBudgetProtocolError("historical v1 protocol document hash changed")
    if sha256_file(root / V1_CONFIG) != HISTORICAL_V1_CONFIGURATION_SHA256:
        raise ContextBudgetProtocolError("historical v1 protocol configuration hash changed")
    if sha256_file(root / PROMPT_CONFIG) != HISTORICAL_V1_PROMPT_SHA256:
        raise ContextBudgetProtocolError("prompt file hash changed; requires a versioned amendment")
    pinned = load_json(HASH_MANIFEST_V1)
    if pinned["protocol_document_sha256"] != HISTORICAL_V1_DOCUMENT_SHA256:
        raise ContextBudgetProtocolError("v1 hash manifest does not match frozen v1 document")


def validate_context_budget_protocol(raw: dict[str, Any] | None = None) -> dict[str, Any]:
    cfg = raw if raw is not None else load_json(PROTOCOL_CONFIG)
    if cfg.get("protocol_id") != "context_budget_sweep_protocol":
        raise ContextBudgetProtocolError("protocol_id mismatch")
    if cfg.get("protocol_version") != "1.1":
        raise ContextBudgetProtocolError("live protocol_version must be 1.1")
    if cfg.get("status") != STATUS:
        raise ContextBudgetProtocolError("status must remain protocol_frozen_pending_execution_approval")
    if cfg.get("scientific_execution_authorized") is not False:
        raise ContextBudgetProtocolError("protocol twin must not authorize execution")
    if cfg.get("execute_inference") is not False:
        raise ContextBudgetProtocolError("protocol twin must keep execute_inference false")
    reader = cfg["reader"]
    if reader["official_model_repository"] != PRIMARY_READER_REPO:
        raise ContextBudgetProtocolError("primary reader repository mismatch")
    if reader["exact_revision"] != PRIMARY_READER_REVISION:
        raise ContextBudgetProtocolError("primary reader revision mismatch")
    if reader["tokenizer_fingerprint"] != TOKENIZER_FINGERPRINT:
        raise ContextBudgetProtocolError("tokenizer fingerprint mismatch")
    if not reader.get("artifact_sha256", {}).get("tokenizer.json"):
        raise ContextBudgetProtocolError("full tokenizer.json SHA-256 is required")
    if reader.get("include_in_first_sweep") is False:
        raise ContextBudgetProtocolError("primary reader must be in the first sweep")
    fallback = cfg.get("fallback_reader") or {}
    if fallback.get("include_in_first_sweep") is not False:
        raise ContextBudgetProtocolError("Granite must not be in the first scientific sweep")
    budgets = tuple(cfg["document_context_budgets_tokens"])
    if budgets != FROZEN_BUDGETS:
        raise ContextBudgetProtocolError("frozen budget grid mismatch")
    if cfg.get("no_context_control") is not True:
        raise ContextBudgetProtocolError("P_0 zero-context baseline is required")
    if "qwen" in str(cfg["reader"]["official_model_repository"]).lower():
        raise ContextBudgetProtocolError("Qwen cannot be the reader")
    if cfg.get("groq_approved") is not False:
        raise ContextBudgetProtocolError("Groq remains unapproved")
    nesting = cfg["nested_construction"]
    if nesting.get("independent_retrieval_per_budget") is not False:
        raise ContextBudgetProtocolError("independent per-budget retrieval is prohibited")
    if nesting.get("reorder_when_budget_increases") is not False:
        raise ContextBudgetProtocolError("reordering packed evidence is prohibited")
    if cfg["prompt"]["version"] != "llama32_3b_mcq_v1":
        raise ContextBudgetProtocolError("prompt version mismatch")
    if cfg["decoding"].get("thinking_enabled") is not False:
        raise ContextBudgetProtocolError("thinking/reasoning mode must be disabled")
    eq = cfg.get("sixteen_k_equivalence") or {}
    if eq.get("name") != "smallest_16k_equivalent_budget":
        raise ContextBudgetProtocolError("16K-equivalence measure must be named smallest_16k_equivalent_budget")
    if eq.get("no_qualified_statement") != NO_QUALIFIED_16K_EQUIVALENCE:
        raise ContextBudgetProtocolError("no-qualified-budget wording mismatch")
    if cfg.get("smallest_sufficient"):
        raise ContextBudgetProtocolError("v1 smallest_sufficient name must not remain as the live primary measure")
    if cfg["bm25"].get("query") != "question_stem_only":
        raise ContextBudgetProtocolError("BM25 query must be question_stem_only")
    if cfg["statistics"].get("stage_b_confirmatory") is not False:
        raise ContextBudgetProtocolError("Stage B must not be labelled confirmatory")
    if cfg["statistics"].get("stage_c_confirmatory") is not False:
        raise ContextBudgetProtocolError("Stage C must not be labelled confirmatory")
    validate_historical_v1_immutable()
    return cfg


def _validate_common_execution_guards(exe: dict[str, Any]) -> None:
    if exe.get("protocol_version") != "1.1":
        raise ContextBudgetProtocolError("execution file must pin protocol 1.1")
    if exe.get("open_task2") is not False or exe.get("open_task3") is not False:
        raise ContextBudgetProtocolError("Task 2/3 must remain closed")
    if exe.get("tasks_2_3_authorized", False) is not False:
        raise ContextBudgetProtocolError("tasks_2_3_authorized must be false")
    if exe.get("groq_approved") is not False:
        raise ContextBudgetProtocolError("Groq remains unapproved")


def _validate_stage_b_closed(exe: dict[str, Any]) -> None:
    if exe.get("stage_b_authorization_status") != "consumed_and_closed":
        raise ContextBudgetProtocolError("closed Stage B must set stage_b_authorization_status consumed_and_closed")
    if exe.get("status") != "stage_b_completed_execution_closed":
        raise ContextBudgetProtocolError("closed Stage B status must be stage_b_completed_execution_closed")
    if exe.get("stage_b_status") != "completed_pending_human_interpretation":
        raise ContextBudgetProtocolError("closed Stage B stage_b_status mismatch")
    if exe.get("authorized_by") is not None:
        raise ContextBudgetProtocolError("live authorized_by must be null after Stage B closeout")
    for key in (
        "stage_a_synthetic_authorized",
        "stage_b_longhealth_authorized",
        "scientific_execution_authorized",
        "execute_inference",
        "execute_longhealth_inference",
        "open_longhealth",
        "construct_real_question_contexts",
        "stage_c_authorized",
        "tasks_2_3_authorized",
    ):
        if exe.get(key) is not False:
            raise ContextBudgetProtocolError(f"{key} must be false after Stage B closeout")
    _validate_stage_b_history_immutable(exe)


def _validate_stage_b_history_immutable(exe: dict[str, Any]) -> None:
    hist = exe.get("stage_b_authorization_history")
    if not isinstance(hist, dict):
        raise ContextBudgetProtocolError("stage_b_authorization_history must be preserved")
    if hist.get("authorized_by") != "Nirman Khadka":
        raise ContextBudgetProtocolError("immutable history must record Nirman Khadka authorization")
    if hist.get("authorization_scope") != "stage_b_task1_development_40_only":
        raise ContextBudgetProtocolError("immutable history must record Stage B authorization scope")
    for key in ("execution_commit", "starting_commit", "completed_run_identity", "authorization_date"):
        if not hist.get(key):
            raise ContextBudgetProtocolError(f"immutable history missing {key}")
    if exe.get("stage_b_longhealth_authorized") is not False:
        raise ContextBudgetProtocolError("Stage B live LongHealth authorization must remain consumed")
    if exe.get("stage_b_authorization_status") != "consumed_and_closed":
        raise ContextBudgetProtocolError("Stage B authorization must remain consumed_and_closed")


def _validate_stage_c_live(exe: dict[str, Any]) -> None:
    _validate_stage_b_history_immutable(exe)
    if exe.get("authorized_by") != "Nirman Khadka":
        raise ContextBudgetProtocolError("authorized_by must be Nirman Khadka")
    if exe.get("stage_c_authorized") is not True:
        raise ContextBudgetProtocolError("stage_c_authorized must be true for live Stage C")
    if exe.get("stage_c_scope") != "task1_remaining_160_only":
        raise ContextBudgetProtocolError("stage_c_scope must be task1_remaining_160_only")
    if exe.get("authorization_basis") != "professor_requested_more_patients":
        raise ContextBudgetProtocolError("authorization_basis must be professor_requested_more_patients")
    for key in ("scientific_execution_authorized", "execute_inference", "execute_longhealth_inference", "open_longhealth"):
        if exe.get(key) is not True:
            raise ContextBudgetProtocolError(f"{key} must be true for authorized Stage C")
    if exe.get("construct_real_question_contexts") is not True:
        raise ContextBudgetProtocolError("construct_real_question_contexts must be true for Stage C packs")
    if exe.get("stage_a_synthetic_authorized") is not False:
        raise ContextBudgetProtocolError("stage_a_synthetic_authorized must be false during Stage C")
    if exe.get("stage_c_authorized") is True and exe.get("tasks_2_3_authorized"):
        raise ContextBudgetProtocolError("Tasks 2/3 must remain unauthorized during Stage C")


def _validate_stage_c_closed(exe: dict[str, Any]) -> None:
    _validate_stage_b_history_immutable(exe)
    if exe.get("stage_c_authorization_status") != "consumed_and_closed":
        raise ContextBudgetProtocolError("closed Stage C must set stage_c_authorization_status consumed_and_closed")
    if exe.get("status") != "stage_c_completed_execution_closed":
        raise ContextBudgetProtocolError("closed Stage C status must be stage_c_completed_execution_closed")
    if exe.get("stage_c_status") != "completed_pending_human_review":
        raise ContextBudgetProtocolError("closed Stage C stage_c_status mismatch")
    if exe.get("authorized_by") is not None:
        raise ContextBudgetProtocolError("live authorized_by must be null after Stage C closeout")
    for key in (
        "stage_c_authorized",
        "scientific_execution_authorized",
        "execute_inference",
        "execute_longhealth_inference",
        "open_longhealth",
        "construct_real_question_contexts",
        "stage_b_longhealth_authorized",
        "tasks_2_3_authorized",
        "stage_a_synthetic_authorized",
        "load_model",
        "performance_drop_analysis_authorized",
        "open_protected_stage_b_c_artifacts",
        "extract_question_fields",
        "performance_drop_human_review_authorized",
        "performance_drop_card_generation_authorized",
    ):
        if exe.get(key) is not False:
            raise ContextBudgetProtocolError(f"{key} must be false after Stage C closeout")
    pd_status = exe.get("performance_drop_protocol_status")
    if pd_status not in {
        "frozen_pending_analysis_authorization",
        "performance_drop_computational_analysis_complete_pending_human_annotation",
        "performance_drop_card_amendment_frozen_pending_bounded_card_generation_authorization",
        "performance_drop_cards_generated_pending_nirman_review",
        "performance_drop_human_annotation_authorized_pending_nirman",
        "performance_drop_human_annotation_complete_pending_ingestion",
        "performance_drop_ai_annotation_approved_exploratory_use_closed",
    }:
        raise ContextBudgetProtocolError("performance_drop_protocol_status is not a closed analysis state")
    hist = exe.get("stage_c_authorization_history")
    if not isinstance(hist, dict):
        raise ContextBudgetProtocolError("stage_c_authorization_history must be preserved")
    if hist.get("authorized_by") != "Nirman Khadka":
        raise ContextBudgetProtocolError("immutable Stage C history must record Nirman Khadka")
    if hist.get("authorization_scope") != "stage_c_task1_remaining_160_only":
        raise ContextBudgetProtocolError("immutable Stage C history scope mismatch")
    for key in ("execution_commit", "starting_commit", "completed_run_identity", "authorization_date"):
        if not hist.get(key):
            raise ContextBudgetProtocolError(f"immutable Stage C history missing {key}")


def validate_execution_file(raw: dict[str, Any] | None = None) -> dict[str, Any]:
    exe = raw if raw is not None else load_json(EXECUTION_CONFIG)
    _validate_common_execution_guards(exe)
    stage_c_closed = (
        exe.get("stage_c_authorization_status") == "consumed_and_closed"
        or exe.get("status") == "stage_c_completed_execution_closed"
    )
    if stage_c_closed:
        _validate_stage_c_closed(exe)
        return exe
    if exe.get("stage_c_authorized"):
        _validate_stage_c_live(exe)
        return exe
    closed = (
        exe.get("stage_b_authorization_status") == "consumed_and_closed"
        or exe.get("status") == "stage_b_completed_execution_closed"
    )
    if closed:
        _validate_stage_b_closed(exe)
        return exe
    if exe.get("authorized_by") != "Nirman Khadka":
        raise ContextBudgetProtocolError("authorized_by must be Nirman Khadka")
    if exe.get("stage_b_longhealth_authorized"):
        for key in ("scientific_execution_authorized", "execute_inference", "execute_longhealth_inference"):
            if exe.get(key) is not True:
                raise ContextBudgetProtocolError(f"{key} must be true for authorized Stage B")
        if exe.get("stage_b_scope") != "task1_development_40_only":
            raise ContextBudgetProtocolError("stage_b_scope must be task1_development_40_only")
        if exe.get("authorization_scope") != "stage_b_task1_development_40_only":
            raise ContextBudgetProtocolError("authorization_scope must be stage_b_task1_development_40_only")
        if exe.get("open_longhealth") is not True:
            raise ContextBudgetProtocolError("open_longhealth must be true only for the Stage B subset loader")
        if exe.get("stage_a_synthetic_authorized") is not True:
            raise ContextBudgetProtocolError("stage_a_synthetic_authorized must remain true during live Stage B")
        return exe
    for key in ("scientific_execution_authorized", "execute_inference"):
        if exe.get(key) is not False:
            raise ContextBudgetProtocolError(f"{key} must remain false when Stage B is unauthorized")
    if exe.get("execute_longhealth_inference", False) is not False:
        raise ContextBudgetProtocolError("execute_longhealth_inference must be false")
    if exe.get("open_longhealth") is not False:
        raise ContextBudgetProtocolError("open_longhealth must be false")
    if exe.get("authorization_scope") != "stage_a_synthetic_runner_validation_only":
        raise ContextBudgetProtocolError("authorization_scope mismatch for Stage A-only state")
    if exe.get("stage_a_synthetic_authorized") is not True:
        raise ContextBudgetProtocolError("stage_a_synthetic_authorized must remain true after Stage A PASS")
    return exe


def assert_path_not_restricted(path: str | Path) -> None:
    text = str(path)
    for needle in FORBIDDEN_PAYLOAD_SUBSTR:
        if needle.lower() in text.lower():
            raise ContextBudgetAuthorizationError(f"restricted path blocked: {needle}")


def assert_context_budget_execution_allowed(execution: dict[str, Any] | None = None) -> None:
    exe = validate_execution_file(execution)
    if not exe.get("stage_b_longhealth_authorized"):
        raise ContextBudgetAuthorizationError(
            "Stage B LongHealth execution is not authorized."
        )
    if not exe.get("scientific_execution_authorized") or not exe.get("execute_inference"):
        raise ContextBudgetAuthorizationError("Stage B scientific flags are not set")


def assert_stage_a_synthetic_allowed(execution: dict[str, Any] | None = None) -> dict[str, Any]:
    exe = validate_execution_file(execution)
    if not exe.get("stage_a_synthetic_authorized"):
        raise ContextBudgetAuthorizationError("Stage A synthetic runner validation is not authorized")
    if exe.get("open_task2") or exe.get("open_task3") or exe.get("stage_c_authorized"):
        raise ContextBudgetAuthorizationError("Stage A/B must keep Task 2/3 and Stage C closed")
    return exe


def assert_stage_b_allowed(execution: dict[str, Any] | None = None) -> dict[str, Any]:
    exe = validate_execution_file(execution)
    if not exe.get("stage_b_longhealth_authorized"):
        raise ContextBudgetAuthorizationError("Stage B is not authorized")
    if exe.get("stage_b_scope") != "task1_development_40_only":
        raise ContextBudgetAuthorizationError("Stage B scope is not task1_development_40_only")
    if exe.get("stage_c_authorized") or exe.get("tasks_2_3_authorized"):
        raise ContextBudgetAuthorizationError("Stage C / Tasks 2/3 are not authorized")
    return exe


def assert_stage_c_allowed(execution: dict[str, Any] | None = None) -> dict[str, Any]:
    exe = validate_execution_file(execution)
    if not exe.get("stage_c_authorized"):
        raise ContextBudgetAuthorizationError("Stage C is not authorized")
    if exe.get("stage_c_scope") != "task1_remaining_160_only":
        raise ContextBudgetAuthorizationError("Stage C scope is not task1_remaining_160_only")
    if exe.get("stage_b_longhealth_authorized"):
        raise ContextBudgetAuthorizationError("Stage B must remain closed during Stage C")
    if exe.get("tasks_2_3_authorized") or exe.get("open_task2") or exe.get("open_task3"):
        raise ContextBudgetAuthorizationError("Tasks 2/3 are not authorized")
    return exe


def assert_stage_c_blocked(execution: dict[str, Any] | None = None) -> None:
    exe = execution if execution is not None else load_json(EXECUTION_CONFIG)
    if exe.get("stage_c_authorized"):
        raise ContextBudgetAuthorizationError("Stage C authorization is present but must be blocked")
    raise ContextBudgetAuthorizationError("Stage C is not authorized")


def assert_tasks_2_3_blocked(execution: dict[str, Any] | None = None) -> None:
    exe = execution if execution is not None else load_json(EXECUTION_CONFIG)
    if exe.get("open_task2") or exe.get("open_task3") or exe.get("tasks_2_3_authorized"):
        raise ContextBudgetAuthorizationError("Tasks 2/3 authorization is present but must be blocked")
    raise ContextBudgetAuthorizationError("Tasks 2/3 are not authorized")


def assert_aggregates_hidden_until_complete(run_dir: Path, *, status: dict[str, Any] | None = None) -> None:
    status_path = run_dir / "status.json"
    metrics_path = run_dir / "metrics.json"
    st = status if status is not None else (json.loads(status_path.read_text()) if status_path.is_file() else {})
    if st.get("status") == "completed":
        return
    if metrics_path.is_file():
        raise ContextBudgetProtocolError("Interim accuracy aggregates must stay hidden until the planned matrix is complete")


def expected_hashes() -> dict[str, str]:
    root = project_root()
    return {
        "protocol_document_sha256": sha256_file(root / PROTOCOL_DOCUMENT),
        "protocol_configuration_sha256": sha256_file(root / PROTOCOL_CONFIG),
        "prompt_sha256": sha256_file(root / PROMPT_CONFIG),
        "amendment_document_sha256": sha256_file(root / AMENDMENT_DOCUMENT),
    }
