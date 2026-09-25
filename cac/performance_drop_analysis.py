from __future__ import annotations

import json
import re
from collections import defaultdict
from pathlib import Path
from statistics import mean, median
from typing import Any

from cac.checkpoints import atomic_write_json
from cac.performance_drop_protocol import (
    SECONDARY_TRANSITIONS,
    assert_claim_language,
    assert_performance_drop_analysis_allowed,
    expected_hashes,
    validate_hash_manifest,
    validate_parent_v1_1_immutable,
    validate_performance_drop_protocol,
)
from cac.paths import project_root

STAGE_RUNS = {
    "B": "artifacts/stage_b/context_budget_sweep_v1_1",
    "C": "artifacts/stage_c/context_budget_sweep_v1_1",
}
PRIMARY = (4096, 8192)
P0_TRANSITION = (0, 512)
OUTCOME_KEYS = (
    "correct_to_incorrect",
    "incorrect_to_correct",
    "stable_correct",
    "stable_incorrect",
    "valid_to_invalid",
    "invalid_to_valid",
    "other_parser_status_change",
    "no_added_interval",
)
UNAVAILABLE_DEPLOYABLE = (
    "bm25_score_and_score_drop",
    "query_term_coverage",
    "query_term_density",
)
UNAVAILABLE_ORACLE = (
    "gold_answer_location",
    "added_interval_contains_gold_supporting_evidence",
    "gold_answer_or_answer_option_overlap",
)
DATE_RE = re.compile(
    r"\b(?:(?:19|20)\d{2}[-/.]\d{1,2}[-/.]\d{1,2}|\d{1,2}[-/.]\d{1,2}[-/.](?:19|20)\d{2}|(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?\s+\d{1,2},?\s+(?:19|20)\d{2})\b",
    re.I,
)
NUMBER_RE = re.compile(r"\b\d+(?:\.\d+)?\b")
MISSING_RULES = [
    {
        "rule": "evidence_card_case_selection",
        "blocker": (
            "Protocol v1.0 and the codebook do not specify which item-transitions receive "
            "evidence cards (primary census vs all secondary transitions) or how comparison "
            "cases are selected, matched, or randomized."
        ),
    },
    {
        "rule": "card_id_randomization_seed",
        "blocker": "No frozen seed or permutation rule exists for random card IDs or review order.",
    },
    {
        "rule": "flip_rate_clustered_interval_estimand",
        "blocker": (
            "Protocol v1.0 names patient clustering and diagnostic clustered intervals where "
            "appropriate but does not freeze seed, replicates, or the estimand for flip-rate "
            "intervals. Exact counts, percentages, and patient-level distributions are reported "
            "instead. Parent Stage B/C accuracy bootstrap parameters were not reused silently."
        ),
    },
]


def _load_json(path: Path) -> Any:
    return json.loads(path.read_text())


def classify_pair(row_k: dict[str, Any], row_m: dict[str, Any]) -> dict[str, Any]:
    ck = bool(row_k["correct"])
    cm = bool(row_m["correct"])
    vk = bool(row_k.get("valid_ae"))
    vm = bool(row_m.get("valid_ae"))
    pk = str(row_k.get("parse_status"))
    pm = str(row_m.get("parse_status"))
    if ck and not cm:
        outcome = "correct_to_incorrect"
    elif (not ck) and cm:
        outcome = "incorrect_to_correct"
    elif ck and cm:
        outcome = "stable_correct"
    else:
        outcome = "stable_incorrect"
    parser = "unchanged"
    if vk and not vm:
        parser = "valid_to_invalid"
    elif (not vk) and vm:
        parser = "invalid_to_valid"
    elif pk != pm and parser == "unchanged":
        parser = "other_parser_status_change"
    return {
        "outcome": outcome,
        "parser_change": parser,
        "correct_k": ck,
        "correct_m": cm,
        "valid_k": vk,
        "valid_m": vm,
        "parse_status_k": pk,
        "parse_status_m": pm,
        "primary_drop": outcome == "correct_to_incorrect",
        "technical_error_k": bool(row_k.get("technical_error")),
        "technical_error_m": bool(row_m.get("technical_error")),
    }


def added_provenance(prov_k: list[dict[str, Any]], prov_m: list[dict[str, Any]]) -> list[dict[str, Any]]:
    if len(prov_m) < len(prov_k):
        return []
    if prov_k and prov_m[: len(prov_k)] != prov_k:
        extra = []
        k_set = {(u.get("text_id"), u.get("start_token"), u.get("end_token")) for u in prov_k}
        for u in prov_m:
            key = (u.get("text_id"), u.get("start_token"), u.get("end_token"))
            if key not in k_set:
                extra.append(u)
        return extra
    return list(prov_m[len(prov_k) :])


def token_prefix_ok(ids_k: list[Any], ids_m: list[Any]) -> bool:
    return list(ids_m[: len(ids_k)]) == list(ids_k)


def _jaccard(a: set[Any], b: set[Any]) -> float | None:
    if not a and not b:
        return None
    return len(a & b) / len(a | b)


def _summarize(values: list[float]) -> dict[str, Any]:
    if not values:
        return {"n": 0, "n_missing": 0, "mean": None, "median": None, "min": None, "max": None}
    return {
        "n": len(values),
        "n_missing": 0,
        "mean": float(mean(values)),
        "median": float(median(values)),
        "min": float(min(values)),
        "max": float(max(values)),
    }


def deployable_features(
    *,
    ids_k: list[Any],
    ids_m: list[Any],
    prov_k: list[dict[str, Any]],
    prov_m: list[dict[str, Any]],
    text_k: str,
    text_m: str,
) -> dict[str, Any]:
    n_k = len(ids_k)
    n_m = len(ids_m)
    added_n = max(0, n_m - n_k)
    no_added = added_n == 0
    notes_k = {u["text_id"] for u in prov_k}
    notes_m = {u["text_id"] for u in prov_m}
    new_notes = notes_m - notes_k
    added_prov = added_provenance(prov_k, prov_m)
    added_note_n = len({u["text_id"] for u in added_prov}) if added_prov else (0 if no_added else len(new_notes))
    prefix_ids = set(map(str, ids_k))
    added_ids = set(map(str, ids_m[n_k:]))
    redundancy = _jaccard(prefix_ids, added_ids)
    aligned = text_m.startswith(text_k) if text_k is not None and text_m is not None else False
    added_text = text_m[len(text_k) :] if aligned else ""
    dates = DATE_RE.findall(added_text) if aligned and added_text else []
    numbers = NUMBER_RE.findall(added_text) if aligned and added_text else []
    out = {
        "effective_document_tokens_k": n_k,
        "effective_document_tokens_m": n_m,
        "added_document_tokens": added_n,
        "no_added_interval": no_added,
        "number_of_new_source_notes": len(new_notes),
        "n_source_notes_in_added_interval": added_note_n,
        "concentrated_single_new_note": (added_note_n == 1) if not no_added else None,
        "unique_token_yield_stream": added_n,
        "token_id_jaccard_added_vs_prefix": redundancy,
        "marginal_stream_tokens_per_extra_effective_token": 1.0 if added_n else None,
        "n_date_like_strings_in_added_text": len(dates) if aligned and not no_added else None,
        "n_numbers_in_added_text": len(numbers) if aligned and not no_added else None,
        "repeated_number_strings": (len(numbers) - len(set(numbers))) if aligned and not no_added else None,
        "text_suffix_aligned": aligned,
        "unavailable_deployable": list(UNAVAILABLE_DEPLOYABLE),
    }
    return out


def oracle_features(complexity: dict[str, Any] | None) -> dict[str, Any]:
    rel = None if complexity is None else complexity.get("relative_evidence_position")
    return {
        "item_level_relative_evidence_position": rel,
        "item_level_n_supporting_documents": None if complexity is None else complexity.get("n_supporting_documents"),
        "item_level_concentrated_vs_distributed": None if complexity is None else complexity.get("concentrated_vs_distributed"),
        "unavailable_oracle": list(UNAVAILABLE_ORACLE),
        "distance_between_gold_evidence_and_question": {
            "status": "item_level_relative_evidence_position_only",
            "value": rel,
            "not_added_interval_specific": True,
        },
    }


def _index_rows(rows: list[dict[str, Any]]) -> dict[tuple[str, int], dict[str, Any]]:
    out = {}
    for row in rows:
        out[(str(row["item_id"]), int(row["requested_budget"]))] = row
    return out


def _pack_index(packs: list[dict[str, Any]]) -> dict[tuple[str, int], dict[str, Any]]:
    out = {}
    for row in packs:
        out[(str(row["item_id"]), int(row["requested_budget"]))] = row
    return out


def load_stage(stage: str, root: Path) -> dict[str, Any]:
    run = root / STAGE_RUNS[stage]
    accuracy = _load_json(run / "protected" / "accuracy_rows.json")
    item_index = _load_json(run / "protected" / "item_index.json")
    complexity = _load_json(run / "protected" / "complexity_annotations.json")
    safe = _load_json(run / "input_manifest_safe.json")
    metrics = _load_json(run / "metrics.json")
    return {
        "stage": stage,
        "run_dir": run,
        "accuracy": accuracy,
        "item_index": item_index,
        "complexity_by_item": {r["item_id"]: r for r in complexity["items"]},
        "safe_packs": safe["packs"],
        "metrics": metrics,
        "n_items": len(item_index),
        "n_patients": len({r["patient_id"] for r in item_index}),
    }


def load_pack_token_ids(run_dir: Path, item_id: str, budget: int) -> tuple[list[Any], str]:
    rec = _load_json(run_dir / "protected" / "packs" / item_id / f"{budget}.json")
    return list(rec.get("document_token_ids") or []), str(rec.get("document_text") or "")


def count_groups(rows: list[dict[str, Any]]) -> dict[str, Any]:
    n = len(rows)
    outcomes = {
        "correct_to_incorrect": 0,
        "incorrect_to_correct": 0,
        "stable_correct": 0,
        "stable_incorrect": 0,
    }
    parser = {
        "valid_to_invalid": 0,
        "invalid_to_valid": 0,
        "other_parser_status_change": 0,
        "unchanged": 0,
    }
    n_no_added = 0
    n_primary_drop = 0
    for r in rows:
        outcomes[r["outcome"]] += 1
        parser[r.get("parser_change") or "unchanged"] += 1
        if r.get("no_added_interval"):
            n_no_added += 1
        if r.get("primary_drop"):
            n_primary_drop += 1
    return {
        "n": n,
        "outcome_counts": outcomes,
        "outcome_percentages": {k: (v / n if n else None) for k, v in outcomes.items()},
        "parser_change_counts": parser,
        "parser_change_percentages": {k: (v / n if n else None) for k, v in parser.items()},
        "n_no_added_interval": n_no_added,
        "n_primary_drop": n_primary_drop,
        "primary_drop_percentage": (n_primary_drop / n if n else None),
    }


def patient_distribution(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    by: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in rows:
        by[str(r["patient_id"])].append(r)
    out = []
    for pid in sorted(by):
        grp = count_groups(by[pid])
        out.append({"patient_id": pid, "n_items": grp["n"], "outcome_counts": grp["outcome_counts"], "n_primary_drop": grp["n_primary_drop"]})
    return out


def feature_summaries(rows: list[dict[str, Any]], fields: list[str]) -> dict[str, Any]:
    by_outcome: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in rows:
        by_outcome[r["outcome"]].append(r)
    summary: dict[str, Any] = {}
    for outcome, group in sorted(by_outcome.items()):
        feat: dict[str, Any] = {}
        for field in fields:
            vals = []
            missing = 0
            for r in group:
                v = r.get(field)
                if v is None:
                    missing += 1
                    continue
                if isinstance(v, bool):
                    vals.append(float(v))
                elif isinstance(v, (int, float)):
                    vals.append(float(v))
                else:
                    missing += 1
            block = _summarize(vals)
            block["n_missing"] = missing
            feat[field] = block
        summary[outcome] = {"n": len(group), "features": feat}
    return summary


NUMERIC_FEATURE_FIELDS = [
    "added_document_tokens",
    "number_of_new_source_notes",
    "n_source_notes_in_added_interval",
    "unique_token_yield_stream",
    "token_id_jaccard_added_vs_prefix",
    "effective_document_tokens_k",
    "effective_document_tokens_m",
    "n_date_like_strings_in_added_text",
    "n_numbers_in_added_text",
    "repeated_number_strings",
    "item_level_relative_evidence_position",
    "item_level_n_supporting_documents",
]


def analyze_transition(stage: str, loaded: dict[str, Any], k: int, m: int) -> dict[str, Any]:
    acc = _index_rows(loaded["accuracy"])
    packs = _pack_index(loaded["safe_packs"])
    items = loaded["item_index"]
    rows = []
    prefix_failures = 0
    for item in items:
        iid = item["item_id"]
        row_k = acc[(iid, k)]
        row_m = acc[(iid, m)]
        classified = classify_pair(row_k, row_m)
        pack_k = packs[(iid, k)]
        pack_m = packs[(iid, m)]
        ids_k, text_k = load_pack_token_ids(loaded["run_dir"], iid, k)
        ids_m, text_m = load_pack_token_ids(loaded["run_dir"], iid, m)
        nested = token_prefix_ok(ids_k, ids_m)
        if not nested:
            prefix_failures += 1
        feats = deployable_features(
            ids_k=ids_k,
            ids_m=ids_m,
            prov_k=pack_k.get("source_interval_provenance") or [],
            prov_m=pack_m.get("source_interval_provenance") or [],
            text_k=text_k,
            text_m=text_m,
        )
        oracle = oracle_features(loaded["complexity_by_item"].get(iid))
        rows.append(
            {
                "stage": stage,
                "item_id": iid,
                "patient_id": item["patient_id"],
                "question_no": item["question_no"],
                "from_budget": k,
                "to_budget": m,
                "exact_token_prefix": nested,
                **classified,
                **feats,
                **oracle,
                "no_added_interval": feats["no_added_interval"],
            }
        )
    grouped = count_groups(rows)
    return {
        "stage": stage,
        "from_budget": k,
        "to_budget": m,
        "n_items": len(rows),
        "n_prefix_failures": prefix_failures,
        "groups": grouped,
        "patient_distribution": patient_distribution(rows),
        "feature_summaries_by_outcome": feature_summaries(rows, NUMERIC_FEATURE_FIELDS),
        "rows": rows,
    }


def pool_rows(stage_b: dict[str, Any], stage_c: dict[str, Any]) -> dict[str, Any]:
    rows = list(stage_b["rows"]) + list(stage_c["rows"])
    return {
        "label": "pooled_20_patient_exploratory_descriptive_only",
        "not_confirmation": True,
        "not_replication": True,
        "exploratory_descriptive_only": True,
        "n_items": len(rows),
        "groups": count_groups(rows),
        "patient_distribution": patient_distribution(rows),
        "feature_summaries_by_outcome": feature_summaries(rows, NUMERIC_FEATURE_FIELDS),
        "n_stage_b": stage_b["n_items"],
        "n_stage_c": stage_c["n_items"],
    }


def strip_rows(block: dict[str, Any]) -> dict[str, Any]:
    out = dict(block)
    out.pop("rows", None)
    return out


def verify_frozen_identities(root: Path) -> dict[str, Any]:
    validate_parent_v1_1_immutable()
    validate_performance_drop_protocol()
    hashes = validate_hash_manifest()
    expected = expected_hashes()
    assert hashes == expected
    metrics_b = _load_json(root / STAGE_RUNS["B"] / "metrics.json")
    metrics_c = _load_json(root / STAGE_RUNS["C"] / "metrics.json")
    return {
        "hashes": hashes,
        "stage_b_n_items": metrics_b["n_items"],
        "stage_c_n_items": metrics_c["n_items"],
        "stage_b_n_patients": metrics_b["n_patients"],
        "stage_c_n_patients": metrics_c["n_patients"],
        "reader": "meta-llama/Llama-3.2-3B-Instruct",
        "revision": "0cb88a4f764b7a12671c53f0838cd831a0843b95",
    }


def sanitized_payload(identity: dict[str, Any], results: dict[str, Any]) -> dict[str, Any]:
    text = json.dumps(results["sanitized"], sort_keys=True)
    assert_claim_language(text)
    return {
        "protocol_id": "performance_drop_analysis_protocol",
        "protocol_version": "1.0",
        "analysis_kind": "existing_run_descriptive_only",
        "experiment_language": (
            "a custom nested-BM25 context-budget experiment based on LongHealth’s same-patient "
            "Task 1 setting, using question indices 0–9 from each of 20 patients."
        ),
        "not_complete_official_longhealth_task_1": True,
        "identity": identity,
        "missing_saved_fields": {
            "deployable": list(UNAVAILABLE_DEPLOYABLE),
            "oracle": list(UNAVAILABLE_ORACLE),
            "note": "Fields were not reconstructed from LongHealth.",
        },
        "protocol_blockers": MISSING_RULES,
        "human_review_cards_prepared": False,
        "human_review_cards_withheld_reason": MISSING_RULES[0]["blocker"],
        "interpretation_limits": [
            "associated with",
            "more common among observed correct-to-incorrect flips",
            "candidate retrieval signal",
            "exploratory pattern",
        ],
        **results["sanitized"],
    }


def run_existing_run_analysis(*, execution: dict[str, Any] | None = None) -> dict[str, Any]:
    exe = assert_performance_drop_analysis_allowed(execution)
    if exe.get("load_model") or exe.get("execute_inference") or exe.get("execute_longhealth_inference"):
        raise RuntimeError("inference flags must stay false")
    if exe.get("open_longhealth") or exe.get("tasks_2_3_authorized") or exe.get("stage_c_authorized"):
        raise RuntimeError("LongHealth, Stage C, and Tasks 2/3 must stay closed")
    root = project_root()
    identity = verify_frozen_identities(root)
    loaded_b = load_stage("B", root)
    loaded_c = load_stage("C", root)
    if loaded_b["n_items"] != 40 or loaded_c["n_items"] != 160:
        raise RuntimeError("unexpected item counts")
    transitions = {}
    protected_rows: list[dict[str, Any]] = []
    for pair in SECONDARY_TRANSITIONS:
        key = f"{pair[0]}_{pair[1]}"
        b = analyze_transition("B", loaded_b, pair[0], pair[1])
        c = analyze_transition("C", loaded_c, pair[0], pair[1])
        pooled = pool_rows(b, c)
        transitions[key] = {
            "stage_b": strip_rows(b),
            "stage_c": strip_rows(c),
            "pooled_exploratory_descriptive": {k: v for k, v in pooled.items() if k != "feature_summaries_by_outcome"}
            | {"feature_summaries_by_outcome": pooled["feature_summaries_by_outcome"]},
        }
        protected_rows.extend(b["rows"])
        protected_rows.extend(c["rows"])
    p0_b = analyze_transition("B", loaded_b, *P0_TRANSITION)
    p0_c = analyze_transition("C", loaded_c, *P0_TRANSITION)
    p0 = {
        "kept_separate": True,
        "must_not_dominate": True,
        "stage_b": strip_rows(p0_b),
        "stage_c": strip_rows(p0_c),
        "pooled_exploratory_descriptive": strip_rows(pool_rows(p0_b, p0_c)),
    }
    primary = transitions["4096_8192"]
    sanitized = {
        "n_items_total": 200,
        "n_patients_total": 20,
        "n_stage_b_items": 40,
        "n_stage_c_items": 160,
        "n_secondary_transitions": len(SECONDARY_TRANSITIONS),
        "n_item_transitions_nonzero": 200 * len(SECONDARY_TRANSITIONS),
        "primary_transition": "4096→8192",
        "primary": primary,
        "secondary_nonzero_transitions": {k: v for k, v in transitions.items() if k != "4096_8192"} | {"4096_8192": primary},
        "p0_0_to_512_separate": p0,
        "prefix_failures_total": sum(
            transitions[k]["stage_b"]["n_prefix_failures"] + transitions[k]["stage_c"]["n_prefix_failures"] for k in transitions
        ),
    }
    out_dir = root / "artifacts" / "performance_drop" / "existing_run_v1"
    out_dir.mkdir(parents=True, exist_ok=True)
    atomic_write_json(
        out_dir / "protected_item_transition_features.json",
        {
            "note": "Derived numeric features and outcome labels. No note text, questions, choices, prompts, or completions.",
            "n_rows": len(protected_rows),
            "rows": [
                {
                    key: row[key]
                    for key in row
                    if key
                    not in {
                        "unavailable_deployable",
                        "unavailable_oracle",
                        "distance_between_gold_evidence_and_question",
                    }
                }
                | {
                    "unavailable_deployable": row.get("unavailable_deployable"),
                    "unavailable_oracle": row.get("unavailable_oracle"),
                    "distance_between_gold_evidence_and_question_status": row.get("distance_between_gold_evidence_and_question", {}).get(
                        "status"
                    ),
                    "distance_between_gold_evidence_and_question_value": row.get("distance_between_gold_evidence_and_question", {}).get(
                        "value"
                    ),
                }
                for row in protected_rows
            ],
        },
    )
    atomic_write_json(
        out_dir / "EVIDENCE_CARDS_WITHHELD.json",
        {
            "cards_prepared": False,
            "protected_content_opened_for_cards": False,
            "reason": MISSING_RULES[0]["blocker"],
            "additional_missing_rules": MISSING_RULES[1:],
            "next": "Versioned protocol amendment required before blinded evidence-card content is written.",
        },
    )
    payload = sanitized_payload(identity, {"sanitized": sanitized})
    safe_path = root / "docs" / "planning" / "performance_drop_sanitized_aggregates.json"
    atomic_write_json(safe_path, payload)
    return payload
