from __future__ import annotations

from collections import defaultdict
from typing import Any

from cac.analysis import conservative_accuracy, patient_clustered_bootstrap_accuracy, patient_clustered_bootstrap_diff
from cac.context_budget_analysis import (
    MEANINGFUL_GAIN_PP,
    PRIMARY_MARGIN_PP,
    REFERENCE_BUDGET,
    REQUESTED_16K_NARRATIVE,
    SENSITIVITY_MARGIN_PP,
    STAGE_B_HARM_SIGNAL,
    assert_stage_b_claim_language,
    plateau_designation,
    smallest_16k_equivalent_budget,
)
from cac.context_budget_protocol import FROZEN_BUDGETS

STAGE_B_BOOTSTRAP_SEED = 20260914
STAGE_B_BOOTSTRAP_REPLICATES = 10000
HARM_EFFECT_PP = -5.0
STAGE_B_INTERPRETATION = [
    "Retrieval substantially improved performance compared with zero context.",
    "Accuracy did not increase monotonically as more BM25 context was added.",
    "The highest observed accuracy occurred at the requested 4096-token condition.",
    (
        "The requested maximum-context condition had the same point accuracy as 2048 "
        "while requiring substantially more time and memory."
    ),
    (
        "These observations are consistent with the professor's idea that selecting "
        "an appropriate amount of information may matter."
    ),
    (
        "The development run cannot establish an optimal context amount, confirm harm, "
        "or support clinical or broader claims."
    ),
]
CLUSTER_WARNING = (
    "Four-patient clustered intervals are unstable and descriptive only. "
    "They cannot support confirmatory inference or claims beyond this development subset."
)
STAGE_C_CLUSTER_WARNING = (
    "Sixteen-patient clustered intervals are exploratory and descriptive only. "
    "They cannot support confirmatory inference or clinical claims."
)


def _rows_by_budget(accuracy: list[dict[str, Any]]) -> dict[int, list[dict[str, Any]]]:
    out: dict[int, list[dict[str, Any]]] = defaultdict(list)
    for row in accuracy:
        out[int(row["requested_budget"])].append(row)
    return dict(out)


def _qualify_budgets(by_budget: dict[int, list[dict[str, Any]]], margin_pp: float) -> list[int]:
    ref_rows = by_budget.get(REFERENCE_BUDGET) or []
    qualified: list[int] = []
    candidates = [b for b in FROZEN_BUDGETS if b != REFERENCE_BUDGET]
    for k in candidates:
        ok = True
        for m in FROZEN_BUDGETS:
            if m < k or m >= REFERENCE_BUDGET:
                continue
            diff = patient_clustered_bootstrap_diff(
                by_budget[m],
                ref_rows,
                seed=STAGE_B_BOOTSTRAP_SEED,
                replicates=STAGE_B_BOOTSTRAP_REPLICATES,
            )
            lo_pp = None if not diff.get("ci95") else float(diff["ci95"]["low_pp"])
            if lo_pp is None or lo_pp < margin_pp:
                ok = False
                break
        if ok:
            qualified.append(k)
    return qualified


def analyze_stage_b(
    accuracy: list[dict[str, Any]],
    timing: list[dict[str, Any]],
    *,
    collapse_counts: dict[str, Any],
    complexity: dict[str, Any] | None,
    cluster_warning: str | None = None,
    harm_wording: str | None = None,
    harm_label: str = "descriptive_stage_b_only",
    difference_note: str | None = None,
    bootstrap_label: str = "diagnostic_unstable_four_patient_clusters",
    include_stage_b_interpretation: bool = True,
) -> dict[str, Any]:
    warning = cluster_warning or CLUSTER_WARNING
    harm_phrase = STAGE_B_HARM_SIGNAL if harm_wording is None else harm_wording
    note = difference_note or "larger minus smaller; diagnostic four-patient clusters"
    by_budget = _rows_by_budget(accuracy)
    accuracy_table = {}
    for b in FROZEN_BUDGETS:
        rows = by_budget.get(b) or []
        acc = conservative_accuracy(rows)
        boot = patient_clustered_bootstrap_accuracy(
            rows, seed=STAGE_B_BOOTSTRAP_SEED, replicates=STAGE_B_BOOTSTRAP_REPLICATES
        )
        boot["label"] = bootstrap_label
        boot["warning"] = warning
        n_valid = sum(1 for r in rows if r.get("valid_ae"))
        n_invalid = sum(1 for r in rows if not r.get("valid_ae") and not r.get("technical_error"))
        n_tech = sum(1 for r in rows if r.get("technical_error"))
        tok_counts = [int(r["effective_document_tokens"]) for r in rows]
        accuracy_table[str(b)] = {
            "requested_budget": b,
            "accuracy": acc["accuracy"],
            "n": acc["n"],
            "n_success": acc["n_success"],
            "n_valid": n_valid,
            "n_invalid": n_invalid,
            "n_technical_failure": n_tech,
            "mean_effective_document_tokens": (sum(tok_counts) / len(tok_counts) if tok_counts else None),
            "max_effective_document_tokens": (max(tok_counts) if tok_counts else None),
            "clustered_bootstrap": boot,
        }

    paired = []
    ordered = list(FROZEN_BUDGETS)
    for a, b in zip(ordered, ordered[1:]):
        changed = any(
            r["effective_stream_sha256"] != s["effective_stream_sha256"]
            for r, s in zip(sorted(by_budget[a], key=lambda x: x["item_id"]), sorted(by_budget[b], key=lambda x: x["item_id"]))
        )
        diff = patient_clustered_bootstrap_diff(
            by_budget[b],
            by_budget[a],
            seed=STAGE_B_BOOTSTRAP_SEED,
            replicates=STAGE_B_BOOTSTRAP_REPLICATES,
        )
        paired.append(
            {
                "smaller_budget": a,
                "larger_budget": b,
                "independent_information_change": changed,
                "difference": diff,
                "difference_note": note,
            }
        )

    harm_hits = []
    for row in paired:
        if not row["independent_information_change"]:
            continue
        diff = row["difference"]
        ci = diff.get("ci95") or {}
        observed_pp = diff.get("observed_pp")
        if (
            observed_pp is not None
            and float(observed_pp) <= HARM_EFFECT_PP
            and ci.get("high") is not None
            and float(ci["high"]) < 0
        ):
            harm_hits.append(row)
    harm_result = {
        "threshold_met": bool(harm_hits),
        "wording": harm_phrase if harm_hits else None,
        "n_adjacent_pairs_meeting_threshold": len(harm_hits),
        "pairs": [
            {"smaller_budget": h["smaller_budget"], "larger_budget": h["larger_budget"]} for h in harm_hits
        ],
        "label": harm_label,
    }
    if harm_result["wording"]:
        assert_stage_b_claim_language(harm_result["wording"])

    qualified_m5 = _qualify_budgets(by_budget, PRIMARY_MARGIN_PP)
    qualified_m10 = _qualify_budgets(by_budget, SENSITIVITY_MARGIN_PP)
    smallest = smallest_16k_equivalent_budget(qualified_m5)
    smallest_m10 = smallest_16k_equivalent_budget(qualified_m10)

    accs = {b: accuracy_table[str(b)]["accuracy"] for b in FROZEN_BUDGETS}
    empirical_best = None
    if all(v is not None for v in accs.values()):
        empirical_best = max(FROZEN_BUDGETS, key=lambda b: (accs[b], -b))
    adjacent_gains = []
    for a, b in zip(ordered, ordered[1:]):
        if accs[a] is None or accs[b] is None:
            continue
        gain_pp = (accs[b] - accs[a]) * 100.0
        adjacent_gains.append(
            {
                "from_budget": a,
                "to_budget": b,
                "gain_pp": gain_pp,
                "below_meaningful_gain": gain_pp < MEANINGFUL_GAIN_PP,
            }
        )
    plateau = plateau_designation(
        qualified_16k_equivalent=qualified_m5,
        adjacent_gains=adjacent_gains,
    )

    timing_by_budget: dict[str, Any] = {}
    for b in FROZEN_BUDGETS:
        rows = [r for r in timing if int(r["requested_budget"]) == b]
        if not rows:
            timing_by_budget[str(b)] = {"n_measured": 0}
            continue

        def _mean(key: str) -> float | None:
            xs = [float(r[key]) for r in rows if r.get(key) is not None]
            return sum(xs) / len(xs) if xs else None

        timing_by_budget[str(b)] = {
            "n_measured": len(rows),
            "mean_ttft_s": _mean("time_to_first_token_s"),
            "mean_generation_s": _mean("generation_time_s"),
            "mean_end_to_end_s": _mean("end_to_end_s"),
            "mean_prompt_tokens_per_s": _mean("prompt_tokens_per_s"),
            "mean_generation_tokens_per_s": _mean("generation_tokens_per_s"),
            "mean_peak_metal_gb": _mean("peak_metal_gb"),
            "mean_effective_document_tokens": _mean("effective_document_tokens"),
            "mean_total_prompt_tokens": _mean("total_prompt_tokens"),
            "kv_cache_reused": False,
        }

    complexity_summaries = None
    if complexity and complexity.get("items"):
        by_item = {r["item_id"]: r for r in complexity["items"]}
        strata = defaultdict(lambda: defaultdict(list))
        keys = (
            "evidence_mass_tertile",
            "record_length_tertile",
            "concentrated_vs_distributed",
            "supporting_document_bin",
        )
        for row in accuracy:
            ann = by_item.get(row["item_id"]) or {}
            for key in keys:
                label = ann.get(key)
                if label is None:
                    continue
                strata[key][str(label)].append(row)
        complexity_summaries = {}
        for key, groups in strata.items():
            complexity_summaries[key] = {}
            for label, rows in groups.items():
                n_clusters = len({r["patient_id"] for r in rows})
                complexity_summaries[key][label] = {
                    "n_item_conditions": len(rows),
                    "n_patient_clusters": n_clusters,
                    "accuracy_by_budget": {
                        str(b): conservative_accuracy([r for r in rows if int(r["requested_budget"]) == b])
                        for b in FROZEN_BUDGETS
                    },
                    "exploratory_descriptive_only": True,
                    "contrast_allowed": n_clusters >= 2,
                }

    p0 = accuracy_table["0"]
    max_ctx = accuracy_table[str(REFERENCE_BUDGET)]
    narrative = {
        "smallest_16k_equivalent": smallest,
        "smallest_16k_equivalent_sensitivity_minus_10pp": smallest_m10,
        "clinical_sufficiency": False,
        "empirical_best_point_estimate_exploratory": empirical_best,
        "empirical_best_is_not_the_reference": True,
        "reference_budget": REFERENCE_BUDGET,
        "requested_16384_wording": REQUESTED_16K_NARRATIVE,
        "requested_16384_mean_effective_document_tokens": max_ctx.get("mean_effective_document_tokens"),
        "requested_16384_max_effective_document_tokens": max_ctx.get("max_effective_document_tokens"),
        "records_shorter_than_16384_unique_document_tokens": True,
        "plateau_result": plateau["result"],
        "cluster_intervals": warning,
        "four_patient_intervals": warning,
        "primary_failure_rule": "invalid_malformed_abstaining_crashed_missing_count_as_unsuccessful",
    }
    interpretation = STAGE_B_INTERPRETATION if include_stage_b_interpretation else None
    if interpretation is not None:
        narrative["interpretation"] = interpretation
    assert_stage_b_claim_language(
        json_safe_text(narrative) + json_safe_text(harm_result) + json_safe_text(plateau)
    )
    return {
        "accuracy_by_requested_budget": accuracy_table,
        "p0": p0,
        "paired_adjacent_differences": paired,
        "sixteen_k_equivalence": {
            "primary_margin_pp": PRIMARY_MARGIN_PP,
            "qualified_requested_budgets": qualified_m5,
            "result": smallest,
            "not_clinical_sufficiency": True,
        },
        "sixteen_k_equivalence_sensitivity_minus_10pp": {
            "margin_pp": SENSITIVITY_MARGIN_PP,
            "qualified_requested_budgets": qualified_m10,
            "result": smallest_m10,
            "labelled_separately": True,
        },
        "plateau": plateau,
        "harm_signal": harm_result,
        "interpretation": interpretation,
        "complexity_strata_exploratory": complexity_summaries,
        "timing_by_budget": timing_by_budget,
        "collapse": collapse_counts,
        "narrative": narrative,
        "n_valid": sum(1 for r in accuracy if r.get("valid_ae")),
        "n_invalid": sum(1 for r in accuracy if not r.get("valid_ae") and not r.get("technical_error")),
        "n_technical_failure": sum(1 for r in accuracy if r.get("technical_error")),
    }


def json_safe_text(obj: Any) -> str:
    import json

    return json.dumps(obj, sort_keys=True)
