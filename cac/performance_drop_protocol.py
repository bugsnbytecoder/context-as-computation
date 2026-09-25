from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from cac.context_budget_protocol import (
    FORBIDDEN_PAYLOAD_SUBSTR,
    ContextBudgetAuthorizationError,
    ContextBudgetProtocolError,
    load_json,
    sha256_file,
)
from cac.paths import project_root

PROTOCOL_DOCUMENT = "docs/protocols/PERFORMANCE_DROP_ANALYSIS_PROTOCOL_v1.md"
PROTOCOL_CONFIG = "configs/performance_drop_analysis_protocol_v1.json"
CODEBOOK_DOCUMENT = "docs/protocols/PERFORMANCE_DROP_ANNOTATION_CODEBOOK_v1.md"
EXECUTION_CONFIG = "configs/performance_drop_analysis_execution.json"
HASH_MANIFEST = "configs/performance_drop_analysis_hash_manifest_v1.json"
PARENT_PROMPT = "configs/prompts/llama32_3b_mcq_v1.json"
PARENT_PROMPT_SHA256 = "d2ee84df07c02d0f3bf5cfed58ecb76ac9511add4f0eedd120bfa27022cd2ea3"
PARENT_PROTOCOL_DOCUMENT_SHA256 = "6d84af0a74f6ef8ddb54cfc1decb298a0ac5e0eba31a5f00d833e5fda799d78b"
PARENT_PROTOCOL_CONFIG_SHA256 = "200747750fbd12f86c570b581608aaa19f609c263603928e7f4f42dc36b1a0b8"

AMENDMENT_DOCUMENT = "docs/protocols/PERFORMANCE_DROP_ANALYSIS_PROTOCOL_AMENDMENT_1.md"
AMENDMENT_CONFIG = "configs/performance_drop_analysis_amendment_1.json"
AMENDMENT_HASH_MANIFEST = "configs/performance_drop_analysis_amendment_1_hash_manifest.json"
STATUS = "frozen_pending_analysis_authorization"
LIVE_ANALYSIS_STATUS = "existing_run_analysis_authorized"
CLOSED_ANALYSIS_STATUS = "performance_drop_computational_analysis_complete_pending_human_annotation"
CARD_AMENDMENT_STATUS = "performance_drop_card_amendment_frozen_pending_bounded_card_generation_authorization"
CARD_GEN_LIVE_STATUS = "bounded_card_generation_authorized"
CARDS_GENERATED_STATUS = "performance_drop_cards_generated_pending_nirman_review"
HUMAN_REVIEW_LIVE_STATUS = "performance_drop_human_annotation_authorized_pending_nirman"
HUMAN_REVIEW_COMPLETE_STATUS = "performance_drop_human_annotation_complete_pending_ingestion"
AI_ANNOTATION_CLOSED_STATUS = "performance_drop_ai_annotation_approved_exploratory_use_closed"
AMENDMENT_2_DOCUMENT = "docs/protocols/PERFORMANCE_DROP_ANALYSIS_PROTOCOL_AMENDMENT_2.md"
AMENDMENT_2_CONFIG = "configs/performance_drop_analysis_amendment_2.json"
AMENDMENT_2_HASH_MANIFEST = "configs/performance_drop_analysis_amendment_2_hash_manifest.json"
AI_FIRST_PASS_PROMPT = "docs/protocols/performance_drop_ai_annotation_prompts/first_pass_prompt_template.txt"
AI_SECOND_PASS_PROMPT = "docs/protocols/performance_drop_ai_annotation_prompts/second_pass_prompt_template.txt"
AI_ANNOTATION_SCHEMA = "docs/protocols/performance_drop_ai_annotation_schema/annotation_schema.json"
AI_CONSISTENCY_SCHEMA = "docs/protocols/performance_drop_ai_annotation_schema/consistency_schema.json"
STAGED_AMENDMENT_2_DOCUMENT_SHA256 = "00af47503a0bb2a98df1ab712bd9d3f957837a404c67d9368f0692017f53c622"
STAGED_AMENDMENT_2_CONFIG_SHA256 = "8905f097a9403de79972ef1f7a3c1bb4a45871c75320bdb319e06ca0164e3931"
STAGED_FIRST_PASS_PROMPT_SHA256 = "655c01efea33e82cdc878c8ed416bd5740b3dd29c68762887ed648aae4c66787"
STAGED_SECOND_PASS_PROMPT_SHA256 = "15b264ec9a37f0722d51e47f78c1a85be4b443a5b278f48cbafc6488749daf0b"
CARD_GEN_SCOPE = "bounded_44_card_generation_question_fields_only"
HUMAN_REVIEW_SCOPE = "blinded_44_card_packet_only"
ANALYSIS_SCOPE = "existing_stage_b_c_artifacts_only"
INTERFACE_VERSION = "performance_drop_review_interface_v1"
ALLOWED_CATEGORY_STATUS = ("present", "absent", "uncertain", "not_applicable")
ALLOWED_UNCERTAIN_OVERALL = ("true", "false")
EXPERIMENT_LANGUAGE = (
    "a custom nested-BM25 context-budget experiment based on LongHealth’s same-patient "
    "Task 1 setting, using question indices 0–9 from each of 20 patients."
)

PROTECTED_PATH_NEEDLES = FORBIDDEN_PAYLOAD_SUBSTR + (
    "artifacts/stage_b/",
    "artifacts/stage_c/",
    "artifacts/performance_drop/",
    "inspection/LongHealth/",
)

FORBIDDEN_CLAIM_NEEDLES = (
    "causation",
    "statistically confirmed",
    "statistical confirmation",
    "clinical validity",
    "superiority",
    "generalizable",
    "generalization",
    "proven cause",
    "optimal retrieval",
    "confirmatory result",
)

DEPLOYABLE_FEATURES = (
    "bm25_score_and_score_drop",
    "query_term_coverage",
    "query_term_density",
    "redundancy_or_similarity_to_selected_text",
    "number_of_new_source_notes",
    "unique_token_yield_after_overlap_removal",
    "temporal_spread_when_dates_available",
    "repeated_entities_numbers_medications_procedures",
    "concentrated_versus_distributed_retrieval",
    "marginal_information_per_extra_token",
    "effective_document_context_length",
)

ORACLE_FEATURES = (
    "gold_answer_location",
    "added_interval_contains_gold_supporting_evidence",
    "distance_between_gold_evidence_and_question",
    "gold_answer_or_answer_option_overlap",
)

ANNOTATION_CATEGORIES = (
    "irrelevant",
    "redundant",
    "conflicting_facts",
    "older_competing",
    "ambiguous_multi_value",
    "lexical_lure",
    "many_notes",
    "distant_spread",
    "added_answer_relevant",
    "added_partially_relevant",
    "no_clear_explanation",
    "position_or_attention",
)

SECONDARY_TRANSITIONS = (
    (512, 1024),
    (1024, 2048),
    (2048, 4096),
    (4096, 8192),
    (8192, 16384),
)

REQUIRED_FALSE_FLAGS = (
    "performance_drop_analysis_authorized",
    "performance_drop_human_review_authorized",
    "performance_drop_card_generation_authorized",
    "open_protected_stage_b_c_artifacts",
    "open_longhealth",
    "extract_question_fields",
    "execute_inference",
    "execute_longhealth_inference",
    "load_model",
    "stage_c_authorized",
    "tasks_2_3_authorized",
)


class PerformanceDropProtocolError(ContextBudgetProtocolError):
    pass


class PerformanceDropAuthorizationError(ContextBudgetAuthorizationError):
    pass


def expected_hashes() -> dict[str, str]:
    root = project_root()
    return {
        "protocol_document_sha256": sha256_file(root / PROTOCOL_DOCUMENT),
        "protocol_configuration_sha256": sha256_file(root / PROTOCOL_CONFIG),
        "codebook_sha256": sha256_file(root / CODEBOOK_DOCUMENT),
        "prompt_sha256": sha256_file(root / PARENT_PROMPT),
    }


def validate_parent_v1_1_immutable() -> None:
    root = project_root()
    if sha256_file(root / "docs/protocols/CONTEXT_BUDGET_SWEEP_PROTOCOL_v1.1.md") != PARENT_PROTOCOL_DOCUMENT_SHA256:
        raise PerformanceDropProtocolError("parent v1.1 protocol document hash changed")
    if sha256_file(root / "configs/context_budget_sweep_protocol_v1.1.json") != PARENT_PROTOCOL_CONFIG_SHA256:
        raise PerformanceDropProtocolError("parent v1.1 protocol configuration hash changed")
    if sha256_file(root / PARENT_PROMPT) != PARENT_PROMPT_SHA256:
        raise PerformanceDropProtocolError("parent prompt hash changed")


def validate_performance_drop_protocol(raw: dict[str, Any] | None = None) -> dict[str, Any]:
    cfg = raw if raw is not None else load_json(PROTOCOL_CONFIG)
    if cfg.get("protocol_id") != "performance_drop_analysis_protocol":
        raise PerformanceDropProtocolError("protocol_id mismatch")
    if cfg.get("protocol_version") != "1.0":
        raise PerformanceDropProtocolError("protocol_version must be 1.0")
    if cfg.get("status") != STATUS:
        raise PerformanceDropProtocolError("status must be frozen_pending_analysis_authorization")
    if cfg.get("parent_protocol_immutable") is not True:
        raise PerformanceDropProtocolError("parent protocol must remain immutable")
    if cfg.get("does_not_amend_v1_1") is not True:
        raise PerformanceDropProtocolError("this protocol must not amend v1.1")
    if cfg.get("experiment_language") != EXPERIMENT_LANGUAGE:
        raise PerformanceDropProtocolError("experiment_language mismatch")
    if cfg.get("not_complete_official_longhealth_task_1") is not True:
        raise PerformanceDropProtocolError("must not describe complete official LongHealth Task 1")
    if cfg.get("question_indices_10_19_are_not_tasks_2_3") is not True:
        raise PerformanceDropProtocolError("indices 10–19 must not be labelled Tasks 2/3")
    if "RQ3_model_scale" not in cfg.get("research_questions_out_of_scope", []):
        raise PerformanceDropProtocolError("RQ3 must remain out of scope")
    pop = cfg.get("analysis_population") or {}
    if pop.get("total_selected_questions") != 200 or pop.get("total_patients") != 20:
        raise PerformanceDropProtocolError("analysis population must be 20 patients / 200 questions")
    if pop.get("pooled_20_patient_view") != "explicitly_approved_exploratory_descriptive_only":
        raise PerformanceDropProtocolError("pooled view must be explicitly exploratory descriptive")
    if pop.get("pooled_is_not_confirmation_or_replication") is not True:
        raise PerformanceDropProtocolError("pooled view must not be confirmation")
    primary = cfg.get("primary_transition") or {}
    if primary.get("from_requested_tokens") != 4096 or primary.get("to_requested_tokens") != 8192:
        raise PerformanceDropProtocolError("primary transition must be 4096→8192")
    if tuple(map(tuple, cfg.get("secondary_adjacent_nonzero_transitions") or [])) != SECONDARY_TRANSITIONS:
        raise PerformanceDropProtocolError("secondary transitions mismatch")
    if cfg.get("p0_kept_separate") is not True:
        raise PerformanceDropProtocolError("P_0 must be kept separate")
    if cfg.get("added_context_unit") != "newly_appended_nested_document_token_interval_only":
        raise PerformanceDropProtocolError("added-context unit mismatch")
    if tuple(cfg.get("annotation_categories") or ()) != ANNOTATION_CATEGORIES:
        raise PerformanceDropProtocolError("annotation categories mismatch")
    if tuple(cfg.get("deployable_retrieval_signals") or ()) != DEPLOYABLE_FEATURES:
        raise PerformanceDropProtocolError("deployable features mismatch")
    if tuple(cfg.get("oracle_diagnostic_features") or ()) != ORACLE_FEATURES:
        raise PerformanceDropProtocolError("oracle features mismatch")
    if cfg.get("oracle_never_proposed_as_deployable") is not True:
        raise PerformanceDropProtocolError("oracle features must not be deployable")
    if (cfg.get("future_retrieval_method") or {}).get("implement_in_this_protocol") is not False:
        raise PerformanceDropProtocolError("must not implement a new retriever here")
    if (cfg.get("future_retrieval_method") or {}).get("task_2_not_assumed_confirmation") is not True:
        raise PerformanceDropProtocolError("Task 2 must not be assumed confirmation")
    overlap = set(DEPLOYABLE_FEATURES) & set(ORACLE_FEATURES)
    if overlap:
        raise PerformanceDropProtocolError(f"feature lists overlap: {overlap}")
    validate_parent_v1_1_immutable()
    return cfg


def _validate_inference_and_longhealth_closed(exe: dict[str, Any]) -> None:
    for key in (
        "open_longhealth",
        "execute_inference",
        "execute_longhealth_inference",
        "load_model",
        "stage_c_authorized",
        "tasks_2_3_authorized",
        "extract_question_fields",
        "performance_drop_human_review_authorized",
    ):
        if exe.get(key) is not False:
            raise PerformanceDropProtocolError(f"{key} must remain false during performance-drop analysis")


def _validate_performance_drop_live(exe: dict[str, Any]) -> dict[str, Any]:
    if exe.get("authorized_by") != "Nirman Khadka":
        raise PerformanceDropProtocolError("live analysis authorized_by must be Nirman Khadka")
    if exe.get("performance_drop_analysis_authorized") is not True:
        raise PerformanceDropProtocolError("performance_drop_analysis_authorized must be true for live analysis")
    if exe.get("open_protected_stage_b_c_artifacts") is not True:
        raise PerformanceDropProtocolError("open_protected_stage_b_c_artifacts must be true for live analysis")
    if exe.get("performance_drop_protocol_status") != LIVE_ANALYSIS_STATUS:
        raise PerformanceDropProtocolError("live performance_drop_protocol_status mismatch")
    if exe.get("authorization_scope") != ANALYSIS_SCOPE:
        raise PerformanceDropProtocolError("live authorization_scope must be existing_stage_b_c_artifacts_only")
    _validate_inference_and_longhealth_closed(exe)
    return exe


def _validate_performance_drop_closed(exe: dict[str, Any]) -> dict[str, Any]:
    if exe.get("authorized_by") is not None:
        raise PerformanceDropProtocolError("authorized_by must be null after analysis closeout")
    for key in REQUIRED_FALSE_FLAGS:
        if exe.get(key) is not False:
            raise PerformanceDropProtocolError(f"{key} must be false after analysis closeout")
    if exe.get("performance_drop_protocol_status") not in {
        CLOSED_ANALYSIS_STATUS,
        CARD_AMENDMENT_STATUS,
        CARDS_GENERATED_STATUS,
        HUMAN_REVIEW_COMPLETE_STATUS,
        AI_ANNOTATION_CLOSED_STATUS,
    }:
        raise PerformanceDropProtocolError("closed performance_drop_protocol_status mismatch")
    if exe.get("annotation_ingestion_authorized") not in (False, None):
        raise PerformanceDropProtocolError("annotation_ingestion_authorized must remain false")
    if exe.get("open_card_to_item_mapping") not in (False, None):
        raise PerformanceDropProtocolError("hidden identity mapping must remain closed")
    hist = exe.get("authorization_history")
    if not isinstance(hist, dict):
        raise PerformanceDropProtocolError("authorization_history must be preserved after closeout")
    if hist.get("authorized_by") != "Nirman Khadka":
        raise PerformanceDropProtocolError("history must record Nirman Khadka")
    if hist.get("authorization_scope") != ANALYSIS_SCOPE:
        raise PerformanceDropProtocolError("history scope mismatch")
    for key in ("authorization_date", "starting_commit"):
        if not hist.get(key):
            raise PerformanceDropProtocolError(f"authorization_history missing {key}")
    if exe.get("performance_drop_protocol_status") == AI_ANNOTATION_CLOSED_STATUS:
        ai = exe.get("ai_annotation_history")
        if not isinstance(ai, dict):
            raise PerformanceDropProtocolError("ai_annotation_history must be preserved")
        if ai.get("research_owner") != "Nirman Khadka" or ai.get("final_reviewer") != "Nirman Khadka":
            raise PerformanceDropProtocolError("research owner and final reviewer must be Nirman Khadka")
        if ai.get("annotation_method") != "AI-assisted":
            raise PerformanceDropProtocolError("annotation_method must be AI-assisted")
        if ai.get("clinician_validated") is not False:
            raise PerformanceDropProtocolError("must not mark labels clinician-validated")
        if ai.get("human_approved_for_use") is not True:
            raise PerformanceDropProtocolError("human_approved_for_use must be true after closeout")
        if ai.get("human_reviewed_all_cards") is not True or ai.get("human_verified") is not True:
            raise PerformanceDropProtocolError("card-by-card review flags missing")
        if ai.get("tool_model") != "Claude Fable 5.1":
            raise PerformanceDropProtocolError("reproducibility tool_model must remain Claude Fable 5.1")
        if ai.get("tool_model_id") != "claude-fable-5-1":
            raise PerformanceDropProtocolError("reproducibility tool_model_id must be claude-fable-5-1")
        if ai.get("n_cards") != 44:
            raise PerformanceDropProtocolError("ai_annotation_history n_cards must be 44")
    return exe


def _validate_card_generation_live(exe: dict[str, Any]) -> dict[str, Any]:
    if exe.get("authorized_by") != "Nirman Khadka":
        raise PerformanceDropProtocolError("card generation authorized_by must be Nirman Khadka")
    if exe.get("performance_drop_card_generation_authorized") is not True:
        raise PerformanceDropProtocolError("performance_drop_card_generation_authorized must be true")
    if exe.get("open_protected_stage_b_c_artifacts") is not True:
        raise PerformanceDropProtocolError("open_protected_stage_b_c_artifacts must be true for card generation")
    if exe.get("open_longhealth") is not True:
        raise PerformanceDropProtocolError("open_longhealth must be true only for the six allowed fields")
    if exe.get("extract_question_fields") is not True:
        raise PerformanceDropProtocolError("extract_question_fields must be true for card generation")
    if exe.get("performance_drop_protocol_status") != CARD_GEN_LIVE_STATUS:
        raise PerformanceDropProtocolError("live card-generation status mismatch")
    if exe.get("authorization_scope") != CARD_GEN_SCOPE:
        raise PerformanceDropProtocolError("card generation scope mismatch")
    if exe.get("performance_drop_human_review_authorized") is not False:
        raise PerformanceDropProtocolError("human review must remain unauthorized")
    if exe.get("performance_drop_analysis_authorized") is not False:
        raise PerformanceDropProtocolError("full analysis re-authorization is not this task")
    for key in (
        "execute_inference",
        "execute_longhealth_inference",
        "load_model",
        "stage_c_authorized",
        "tasks_2_3_authorized",
    ):
        if exe.get(key) is not False:
            raise PerformanceDropProtocolError(f"{key} must remain false during card generation")
    return exe


def _validate_human_review_live(exe: dict[str, Any]) -> dict[str, Any]:
    if exe.get("authorized_by") != "Nirman Khadka":
        raise PerformanceDropProtocolError("human review authorized_by must be Nirman Khadka")
    if exe.get("human_reviewer") != "Nirman Khadka":
        raise PerformanceDropProtocolError("human_reviewer must be Nirman Khadka")
    if exe.get("performance_drop_human_review_authorized") is not True:
        raise PerformanceDropProtocolError("performance_drop_human_review_authorized must be true")
    if exe.get("open_protected_review_packet_by_human") is not True:
        raise PerformanceDropProtocolError("open_protected_review_packet_by_human must be true")
    if exe.get("human_review_scope") != HUMAN_REVIEW_SCOPE:
        raise PerformanceDropProtocolError("human_review_scope mismatch")
    if exe.get("performance_drop_protocol_status") != HUMAN_REVIEW_LIVE_STATUS:
        raise PerformanceDropProtocolError("live human-review status mismatch")
    if exe.get("authorization_scope") != HUMAN_REVIEW_SCOPE:
        raise PerformanceDropProtocolError("human review authorization_scope mismatch")
    if exe.get("annotation_ingestion_authorized") is not False:
        raise PerformanceDropProtocolError("annotation ingestion must remain unauthorized")
    if exe.get("open_card_to_item_mapping") is not False:
        raise PerformanceDropProtocolError("hidden identity mapping must remain closed")
    if exe.get("performance_drop_analysis_authorized") is not False:
        raise PerformanceDropProtocolError("computational analysis re-authorization is not this task")
    if exe.get("performance_drop_card_generation_authorized") is not False:
        raise PerformanceDropProtocolError("card generation must remain closed")
    if exe.get("open_protected_stage_b_c_artifacts") is not False:
        raise PerformanceDropProtocolError("Stage B/C artifacts must remain closed during human review")
    for key in (
        "open_longhealth",
        "extract_question_fields",
        "execute_inference",
        "execute_longhealth_inference",
        "load_model",
        "stage_c_authorized",
        "tasks_2_3_authorized",
    ):
        if exe.get(key) is not False:
            raise PerformanceDropProtocolError(f"{key} must remain false during human review")
    return exe


def validate_performance_drop_execution(raw: dict[str, Any] | None = None) -> dict[str, Any]:
    exe = raw if raw is not None else load_json(EXECUTION_CONFIG)
    if exe.get("protocol_id") != "performance_drop_analysis_protocol":
        raise PerformanceDropProtocolError("execution protocol_id mismatch")
    if exe.get("protocol_version") != "1.0":
        raise PerformanceDropProtocolError("execution protocol_version mismatch")
    if exe.get("performance_drop_analysis_authorized") is True or exe.get("performance_drop_protocol_status") == LIVE_ANALYSIS_STATUS:
        return _validate_performance_drop_live(exe)
    if exe.get("performance_drop_card_generation_authorized") is True or exe.get("performance_drop_protocol_status") == CARD_GEN_LIVE_STATUS:
        return _validate_card_generation_live(exe)
    if exe.get("performance_drop_human_review_authorized") is True or exe.get("performance_drop_protocol_status") == HUMAN_REVIEW_LIVE_STATUS:
        return _validate_human_review_live(exe)
    closed = {
        CLOSED_ANALYSIS_STATUS,
        CARD_AMENDMENT_STATUS,
        CARDS_GENERATED_STATUS,
        HUMAN_REVIEW_COMPLETE_STATUS,
        AI_ANNOTATION_CLOSED_STATUS,
    }
    if exe.get("performance_drop_protocol_status") in closed or exe.get("status") in closed:
        return _validate_performance_drop_closed(exe)
    if exe.get("performance_drop_protocol_status") != STATUS:
        raise PerformanceDropProtocolError("performance_drop_protocol_status mismatch")
    if exe.get("authorized_by") is not None:
        raise PerformanceDropProtocolError("authorized_by must be null until written analysis authorization")
    for key in REQUIRED_FALSE_FLAGS:
        if exe.get(key) is not False:
            raise PerformanceDropProtocolError(f"{key} must be false")
    return exe


def validate_hash_manifest() -> dict[str, str]:
    hashes = expected_hashes()
    pinned = load_json(HASH_MANIFEST)
    for key, value in hashes.items():
        if pinned.get(key) != value:
            raise PerformanceDropProtocolError(f"hash manifest mismatch for {key}")
    if pinned.get("prompt_sha256") != PARENT_PROMPT_SHA256:
        raise PerformanceDropProtocolError("manifest prompt hash must match frozen v1.1 prompt")
    return hashes


def expected_amendment_hashes() -> dict[str, str]:
    root = project_root()
    return {
        "amendment_document_sha256": sha256_file(root / AMENDMENT_DOCUMENT),
        "amendment_configuration_sha256": sha256_file(root / AMENDMENT_CONFIG),
        "parent_protocol_document_sha256": sha256_file(root / PROTOCOL_DOCUMENT),
        "parent_protocol_configuration_sha256": sha256_file(root / PROTOCOL_CONFIG),
        "codebook_sha256": sha256_file(root / CODEBOOK_DOCUMENT),
        "prompt_sha256": sha256_file(root / PARENT_PROMPT),
    }


def validate_amendment() -> dict[str, Any]:
    cfg = load_json(AMENDMENT_CONFIG)
    if cfg.get("amendment_id") != "performance_drop_analysis_protocol_amendment_1":
        raise PerformanceDropProtocolError("amendment_id mismatch")
    if cfg.get("parent_immutable") is not True:
        raise PerformanceDropProtocolError("parent v1.0 must remain immutable")
    if cfg.get("first_packet", {}).get("n_cards") != 44:
        raise PerformanceDropProtocolError("first packet must be 44 cards")
    if cfg.get("randomization_seed") != 20260916:
        raise PerformanceDropProtocolError("randomization seed must be 20260916")
    if cfg.get("does_not_authorize_card_generation") is not True:
        raise PerformanceDropProtocolError("amendment must not authorize card generation")
    hashes = expected_hashes()
    if hashes["protocol_document_sha256"] != "6b49895e302feace547e03cc0d58d31d15a6befe858903bcb71090d45500c05b":
        raise PerformanceDropProtocolError("v1.0 protocol document hash changed")
    if hashes["protocol_configuration_sha256"] != "44faaf57ab1e82a7533b2e23d952838e5154488e689e62fa4a4c77296c16d59f":
        raise PerformanceDropProtocolError("v1.0 protocol configuration hash changed")
    if hashes["codebook_sha256"] != "8957f98eb6f9028237e995a8cc72f6d3676a8ca352a2b0c6ee8a74a3c132f00d":
        raise PerformanceDropProtocolError("v1.0 codebook hash changed")
    pinned = load_json(AMENDMENT_HASH_MANIFEST)
    computed = expected_amendment_hashes()
    for key, value in computed.items():
        if pinned.get(key) != value:
            raise PerformanceDropProtocolError(f"amendment hash manifest mismatch for {key}")
    return cfg


def expected_amendment_2_hashes() -> dict[str, str]:
    root = project_root()
    return {
        "amendment_document_sha256": sha256_file(root / AMENDMENT_2_DOCUMENT),
        "amendment_configuration_sha256": sha256_file(root / AMENDMENT_2_CONFIG),
        "first_pass_prompt_sha256": sha256_file(root / AI_FIRST_PASS_PROMPT),
        "second_pass_prompt_sha256": sha256_file(root / AI_SECOND_PASS_PROMPT),
        "annotation_schema_sha256": sha256_file(root / AI_ANNOTATION_SCHEMA),
        "consistency_schema_sha256": sha256_file(root / AI_CONSISTENCY_SCHEMA),
        "parent_protocol_document_sha256": sha256_file(root / PROTOCOL_DOCUMENT),
        "amendment_1_document_sha256": sha256_file(root / AMENDMENT_DOCUMENT),
        "codebook_sha256": sha256_file(root / CODEBOOK_DOCUMENT),
    }


def validate_amendment_2() -> dict[str, Any]:
    cfg = load_json(AMENDMENT_2_CONFIG)
    if cfg.get("amendment_id") != "performance_drop_analysis_protocol_amendment_2":
        raise PerformanceDropProtocolError("amendment_2 id mismatch")
    if cfg.get("parent_immutable") is not True:
        raise PerformanceDropProtocolError("parent v1.0 must remain immutable")
    if cfg.get("population", {}).get("n_cards") != 44:
        raise PerformanceDropProtocolError("amendment 2 population must remain 44 cards")
    annotator = cfg.get("annotator") or {}
    if annotator.get("research_owner") != "Nirman Khadka" or annotator.get("final_reviewer") != "Nirman Khadka":
        raise PerformanceDropProtocolError("research owner and final reviewer must be Nirman Khadka")
    if annotator.get("annotation_method") != "AI-assisted":
        raise PerformanceDropProtocolError("annotation_method must be AI-assisted")
    if annotator.get("clinician_validated") is not False:
        raise PerformanceDropProtocolError("clinician_validated must be false")
    if annotator.get("human_reviewed_all_cards") is not True or annotator.get("human_verified") is not True:
        raise PerformanceDropProtocolError("review flags required")
    if annotator.get("human_approved_for_use") is not True:
        raise PerformanceDropProtocolError("human_approved_for_use must be true")
    if annotator.get("tool_model") != "Claude Fable 5.1":
        raise PerformanceDropProtocolError("tool_model must be Claude Fable 5.1")
    if annotator.get("tool_model_id") != "claude-fable-5-1":
        raise PerformanceDropProtocolError("tool_model_id must be claude-fable-5-1")
    if tuple(cfg.get("categories") or ()) != ANNOTATION_CATEGORIES:
        raise PerformanceDropProtocolError("amendment 2 categories mismatch")
    if cfg.get("staged_amendment_document_sha256_before_cards_opened") != STAGED_AMENDMENT_2_DOCUMENT_SHA256:
        raise PerformanceDropProtocolError("staged amendment 2 pre-card hash mismatch")
    hashes = expected_hashes()
    if hashes["protocol_document_sha256"] != "6b49895e302feace547e03cc0d58d31d15a6befe858903bcb71090d45500c05b":
        raise PerformanceDropProtocolError("v1.0 protocol document hash changed")
    if hashes["codebook_sha256"] != "8957f98eb6f9028237e995a8cc72f6d3676a8ca352a2b0c6ee8a74a3c132f00d":
        raise PerformanceDropProtocolError("v1.0 codebook hash changed")
    if sha256_file(project_root() / AI_FIRST_PASS_PROMPT) != STAGED_FIRST_PASS_PROMPT_SHA256:
        raise PerformanceDropProtocolError("first-pass prompt hash changed after staging")
    if sha256_file(project_root() / AI_SECOND_PASS_PROMPT) != STAGED_SECOND_PASS_PROMPT_SHA256:
        raise PerformanceDropProtocolError("second-pass prompt hash changed after staging")
    pinned = load_json(AMENDMENT_2_HASH_MANIFEST)
    computed = expected_amendment_2_hashes()
    for key, value in computed.items():
        if pinned.get(key) != value:
            raise PerformanceDropProtocolError(f"amendment 2 hash manifest mismatch for {key}")
    return cfg


def assert_path_not_protected(path: str | Path) -> None:
    text = str(path)
    for needle in PROTECTED_PATH_NEEDLES:
        if needle.lower() in text.lower():
            raise PerformanceDropAuthorizationError(f"protected path blocked: {needle}")


def assert_performance_drop_human_review_allowed(execution: dict[str, Any] | None = None) -> dict[str, Any]:
    exe = execution if execution is not None else load_json(EXECUTION_CONFIG)
    if exe.get("performance_drop_human_review_authorized") is not True:
        raise PerformanceDropAuthorizationError("human review is not authorized")
    if exe.get("open_card_to_item_mapping"):
        raise PerformanceDropAuthorizationError("hidden identity mapping must remain closed")
    if exe.get("annotation_ingestion_authorized"):
        raise PerformanceDropAuthorizationError("annotation ingestion is not authorized")
    return _validate_human_review_live(exe)


def assert_performance_drop_card_generation_allowed(execution: dict[str, Any] | None = None) -> dict[str, Any]:
    exe = execution if execution is not None else load_json(EXECUTION_CONFIG)
    if exe.get("performance_drop_card_generation_authorized") is not True:
        raise PerformanceDropAuthorizationError("card generation is not authorized")
    return _validate_card_generation_live(exe)


def assert_performance_drop_analysis_allowed(execution: dict[str, Any] | None = None) -> dict[str, Any]:
    exe = execution if execution is not None else load_json(EXECUTION_CONFIG)
    if exe.get("performance_drop_analysis_authorized") is not True:
        raise PerformanceDropAuthorizationError("performance-drop analysis is not authorized")
    if exe.get("open_protected_stage_b_c_artifacts") is not True:
        raise PerformanceDropAuthorizationError("opening protected Stage B/C artifacts is not authorized")
    return _validate_performance_drop_live(exe)


def assert_protected_stage_b_c_blocked(execution: dict[str, Any] | None = None) -> None:
    exe = execution if execution is not None else load_json(EXECUTION_CONFIG)
    if exe.get("open_protected_stage_b_c_artifacts"):
        raise PerformanceDropAuthorizationError("protected Stage B/C artifacts are marked open but must be blocked")
    raise PerformanceDropAuthorizationError("protected Stage B/C artifacts are not authorized to open")


def assert_model_load_blocked(execution: dict[str, Any] | None = None) -> None:
    exe = execution if execution is not None else load_json(EXECUTION_CONFIG)
    if exe.get("load_model"):
        raise PerformanceDropAuthorizationError("load_model is true but must be blocked")
    raise PerformanceDropAuthorizationError("model loading is not authorized")


def assert_inference_blocked(execution: dict[str, Any] | None = None) -> None:
    exe = execution if execution is not None else load_json(EXECUTION_CONFIG)
    if exe.get("execute_inference") or exe.get("execute_longhealth_inference"):
        raise PerformanceDropAuthorizationError("inference flags are true but must be blocked")
    raise PerformanceDropAuthorizationError("inference is not authorized")


def assert_longhealth_and_tasks_blocked(execution: dict[str, Any] | None = None) -> None:
    exe = execution if execution is not None else load_json(EXECUTION_CONFIG)
    if exe.get("open_longhealth") or exe.get("tasks_2_3_authorized"):
        raise PerformanceDropAuthorizationError("LongHealth or Tasks 2/3 flags are open but must be blocked")
    raise PerformanceDropAuthorizationError("LongHealth and Tasks 2/3 remain unauthorized")


def assert_claim_language(text: str) -> None:
    lowered = text.lower()
    for needle in FORBIDDEN_CLAIM_NEEDLES:
        if needle in lowered:
            raise PerformanceDropProtocolError(f"forbidden claim language: {needle}")


def load_codebook() -> str:
    return (project_root() / CODEBOOK_DOCUMENT).read_text()


def codebook_requires_uncertainty() -> bool:
    text = load_codebook().lower()
    return "uncertain" in text


def refuse_automatic_clinical_judgment() -> bool:
    cfg = load_json(PROTOCOL_CONFIG)
    return cfg["human_review"]["agent_no_final_clinical_judgment"] is True
