"""Build manuscript figures and the number manifest from sanitized JSON only."""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
PLANNING = ROOT / "docs" / "planning"
OUT = ROOT / "docs" / "manuscript"
FIG = OUT / "figures"
TABLES = OUT / "tables"

BLUE = "#1f4e79"
ORANGE = "#c47b2b"
GREEN = "#2f6f4e"
RED = "#8c3a3a"
GRAY = "#5c6570"


def _load(name: str) -> dict:
    return json.loads((PLANNING / name).read_text(encoding="utf-8"))


def _style():
    plt.rcParams.update({
        "font.size": 11,
        "axes.titlesize": 13,
        "axes.labelsize": 11,
        "figure.dpi": 150,
        "savefig.bbox": "tight",
        "axes.spines.top": False,
        "axes.spines.right": False,
    })


def _save(fig, name: str) -> None:
    FIG.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIG / f"{name}.pdf")
    fig.savefig(FIG / f"{name}.svg")
    plt.close(fig)


def build() -> dict:
    stage_c = _load("stage_c_sanitized_aggregates.json")
    stage_b = _load("stage_b_sanitized_aggregates.json")
    rq3 = _load("rq3_model_scale_sanitized_aggregates.json")
    quality = _load("quality_aware_bm25_sanitized_aggregates.json")
    synthetic = _load("synthetic_mechanism_results.json")
    drops = _load("performance_drop_sanitized_aggregates.json")
    coding = _load("performance_drop_ai_annotation_sanitized_aggregates.json")
    oracle = _load("evidence_sufficiency_ai_annotation_aggregates.json")
    pilot = _load("verified_evidence_pilot_results.json")
    pubmed = _load("pubmedqa_closeout.json")
    synthesis = _load("cross_dataset_synthesis_v1.json")
    _style()

    order = ["0", "512", "1024", "2048", "4096", "8192", "16384"]
    labels = ["0", "512", "1K", "2K", "4K", "8K", "max"]
    acc_c = [stage_c["analysis"]["accuracy_by_requested_budget"][k]["accuracy"] for k in order]
    time_c = [stage_c["analysis"]["timing_by_budget"][k]["mean_end_to_end_s"] for k in order]

    fig, ax = plt.subplots(figsize=(7.2, 4.2))
    ax.plot(range(len(order)), [100 * v for v in acc_c], marker="o", color=BLUE, linewidth=2)
    ax.set_xticks(range(len(order)), labels)
    ax.set_ylim(0, 100)
    ax.set_ylabel("Accuracy (%)")
    ax.set_xlabel("Requested document-token budget")
    ax.set_title("Llama 3.2 3B on Stage C (160 items, 16 patients)")
    ax.annotate("Exploratory. The max label is not 16,384 tokens.", xy=(0.0, -0.22), xycoords="axes fraction", fontsize=9, color=GRAY)
    _save(fig, "fig1_stage_c_accuracy")

    fig, ax1 = plt.subplots(figsize=(7.2, 4.2))
    ax2 = ax1.twinx()
    ax1.plot(range(len(order)), [100 * v for v in acc_c], marker="o", color=BLUE, linewidth=2, label="Accuracy")
    ax2.plot(range(len(order)), time_c, marker="s", color=ORANGE, linewidth=2, label="Latency")
    ax1.set_xticks(range(len(order)), labels)
    ax1.set_ylim(0, 100)
    ax1.set_ylabel("Accuracy (%)", color=BLUE)
    ax2.set_ylabel("Mean end-to-end time (seconds)", color=ORANGE)
    ax1.set_xlabel("Requested document-token budget")
    ax1.set_title("Stage C accuracy and latency, Llama 3.2 3B")
    _save(fig, "fig2_accuracy_latency")

    budgets = ["0", "512", "1024", "2048", "4096", "8192", "16384"]
    one = [rq3["primary_curves"]["llama32_1b"]["by_budget"][k]["accuracy"] for k in budgets]
    three = [rq3["primary_curves"]["llama32_3b"]["by_budget"][k]["accuracy"] for k in budgets]
    fig, ax = plt.subplots(figsize=(7.2, 4.2))
    ax.plot(range(len(budgets)), [100 * v for v in one], marker="o", color=ORANGE, linewidth=2, label="1B")
    ax.plot(range(len(budgets)), [100 * v for v in three], marker="o", color=BLUE, linewidth=2, label="3B")
    ax.set_xticks(range(len(budgets)), labels)
    ax.set_ylim(0, 100)
    ax.set_ylabel("Accuracy (%)")
    ax.set_xlabel("Requested document-token budget")
    ax.set_title("Exploratory 1B versus saved 3B curve (questions 0–9)")
    ax.legend(frameon=False)
    _save(fig, "fig3_1b_vs_3b")

    conditions = [
        ("BM25 8K", quality["conditions"]["bm25_8192"]["accuracy"]),
        ("Lexical lure", quality["conditions"]["lure_8192"]["accuracy"]),
        ("Competing value", quality["conditions"]["competing_8192"]["accuracy"]),
        ("Dispersion", quality["conditions"]["dispersion_8192"]["accuracy"]),
        ("Combined", quality["conditions"]["combined_8192"]["accuracy"]),
    ]
    fig, ax = plt.subplots(figsize=(7.2, 4.2))
    ax.bar(range(len(conditions)), [100 * v for _, v in conditions], color=[BLUE, GRAY, GRAY, GRAY, RED])
    ax.axhline(100 * quality["conditions"]["bm25_4096"]["accuracy"], color=ORANGE, linestyle="--", label="BM25 4K reference")
    ax.set_xticks(range(len(conditions)), [name for name, _ in conditions], rotation=15)
    ax.set_ylim(0, 100)
    ax.set_ylabel("Accuracy (%)")
    ax.set_title("Quality-aware packs at 8,192 tokens (200 items)")
    ax.legend(frameon=False)
    _save(fig, "fig4_quality_aware_8k")

    models = [("1B", "llama32_1b"), ("3B", "llama32_3b"), ("8B", "llama31_8b")]
    contradiction = [100 * synthetic["contrasts"]["composition"]["contradiction_vs_neutral"][key]["difference"] for _, key in models]
    staleness = [100 * synthetic["contrasts"]["task_specific"]["staleness_vs_neutral"][key]["difference"] for _, key in models]
    fig, ax = plt.subplots(figsize=(7.2, 4.2))
    import numpy as np
    x = np.arange(len(models))
    ax.bar(x - 0.18, contradiction, width=0.36, color=RED, label="Contradiction minus neutral")
    ax.bar(x + 0.18, staleness, width=0.36, color=GREEN, label="Staleness minus temporal neutral")
    ax.axhline(0, color=GRAY, linewidth=1)
    ax.set_xticks(x, [name for name, _ in models])
    ax.set_ylabel("Accuracy difference (percentage points)")
    ax.set_title("Fictional benchmark: supported contrasts")
    ax.legend(frameon=False)
    _save(fig, "fig5_synthetic_effects")

    fig, ax = plt.subplots(figsize=(8.4, 4.8))
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 6)
    ax.axis("off")
    rows = [
        (0.4, 4.6, BLUE, "Completed\nStage A–C, drop coding,\nexploratory 1B/3B curve,\nsynthetic benchmark"),
        (3.6, 4.6, RED, "Failed or negative\nSpan oracle, reranker,\nPubMedQA matched control"),
        (6.8, 4.6, GREEN, "Confirmed inside EHRNoteQA\n3B +11.3 and 8B +9.1 points\n1B near zero"),
        (3.6, 1.5, GRAY, "No further experiment\nDatasets were not pooled.\nManuscript is the next focus."),
    ]
    for x0, y0, color, text in rows:
        ax.add_patch(plt.Rectangle((x0, y0), 2.8, 1.6, facecolor=color, alpha=0.15, edgecolor=color, linewidth=1.5))
        ax.text(x0 + 1.4, y0 + 0.8, text, ha="center", va="center", fontsize=9)
    ax.annotate("", xy=(5.0, 3.1), xytext=(5.0, 4.6), arrowprops={"arrowstyle": "->", "color": GRAY})
    ax.set_title("Research status after the closed confirmation")
    _save(fig, "fig6_research_status")

    import numpy as np
    ehr = synthesis["ehrnoteqa_confirmation"]["all_item_accuracy"]
    names = [("1B", "llama32_1b", ORANGE), ("3B", "llama32_3b", BLUE), ("8B", "llama31_8b", GREEN)]
    fig, axes = plt.subplots(1, 2, figsize=(8.6, 4.2))
    for label, key, color in names:
        ys = [100 * ehr[key]["P_2048"], 100 * ehr[key]["P_full"]]
        axes[0].plot([0, 1], ys, marker="o", color=color, linewidth=2, label=label)
    axes[0].set_xticks([0, 1], ["2,048 tokens", "Full record"])
    axes[0].set_ylim(0, 100)
    axes[0].set_ylabel("Accuracy (%)")
    axes[0].set_title("EHRNoteQA confirmation, 770 items")
    axes[0].legend(frameon=False)
    longhealth = synthesis["longhealth_stage_c_3b"]["accuracy"]
    axes[1].plot([0, 1, 2, 3], [100 * longhealth[k] for k in ("2048", "4096", "8192", "16384")], marker="o", color=BLUE, linewidth=2)
    axes[1].set_xticks([0, 1, 2, 3], ["2K", "4K", "8K", "max"])
    axes[1].set_ylim(0, 100)
    axes[1].set_title("LongHealth Stage C, 3B, 160 items")
    axes[1].annotate("Not pooled.", xy=(0.0, -0.22), xycoords="axes fraction", fontsize=9, color=GRAY)
    _save(fig, "fig7_accuracy_versus_context")

    fig, ax = plt.subplots(figsize=(7.2, 4.4))
    markers = {"always_2048": "o", "level_policy": "D", "always_full": "s"}
    legend_names = {"always_2048": "Always 2,048", "level_policy": "Exploratory level rule", "always_full": "Always full"}
    for label, key, color in names:
        model = synthesis["adaptive_policy"]["models"][key]
        for condition in ("always_2048", "level_policy", "always_full"):
            row = model[condition]
            ax.scatter(row["mean_end_to_end_s"], 100 * row["accuracy"], color=color, marker=markers[condition], s=50)
        ax.plot(
            [model[c]["mean_end_to_end_s"] for c in ("always_2048", "level_policy", "always_full")],
            [100 * model[c]["accuracy"] for c in ("always_2048", "level_policy", "always_full")],
            color=color,
            linewidth=1.5,
            label=label,
        )
    for condition, marker in markers.items():
        ax.scatter([], [], color=GRAY, marker=marker, label=legend_names[condition])
    ax.set_ylim(0, 100)
    ax.set_xlabel("Mean model time across 770 items (seconds)")
    ax.set_ylabel("Accuracy (%)")
    ax.set_title("EHRNoteQA accuracy and time, existing outputs")
    ax.legend(frameon=False, fontsize=8, ncol=2)
    _save(fig, "fig8_accuracy_versus_latency")

    fig, ax = plt.subplots(figsize=(7.4, 4.4))
    x = np.arange(3)
    width = 0.18
    level_rows = [
        ("Level 1, 2,048", synthesis["ehrnoteqa_confirmation"]["level1"], "P_2048", ORANGE),
        ("Level 1, full", synthesis["ehrnoteqa_confirmation"]["level1"], "P_full", "#e0b07a"),
        ("Level 2, 2,048", synthesis["ehrnoteqa_confirmation"]["level2"], "P_2048", BLUE),
        ("Level 2, full", synthesis["ehrnoteqa_confirmation"]["level2"], "P_full", "#8fb4d6"),
    ]
    for offset, (label, block, condition, color) in zip((-1.5, -0.5, 0.5, 1.5), level_rows):
        vals = [100 * block[key][condition]["accuracy"] for _, key, _ in names]
        ax.bar(x + offset * width, vals, width=width, color=color, label=label)
    ax.set_xticks(x, [label for label, _, _ in names])
    ax.set_ylim(0, 100)
    ax.set_ylabel("Accuracy (%)")
    ax.set_title("EHRNoteQA Level 1 versus Level 2")
    ax.legend(frameon=False, fontsize=8, ncol=2)
    _save(fig, "fig9_level_subgroups")

    flips = drops["secondary_nonzero_transitions"]["4096_8192"]["pooled_exploratory_descriptive"]["groups"]["outcome_counts"]
    manifest = {
        "stage_c_accuracy": {k: stage_c["analysis"]["accuracy_by_requested_budget"][k]["accuracy"] for k in order},
        "stage_c_n_success": {k: stage_c["analysis"]["accuracy_by_requested_budget"][k]["n_success"] for k in order},
        "stage_c_mean_effective_at_16384": stage_c["analysis"]["accuracy_by_requested_budget"]["16384"]["mean_effective_document_tokens"],
        "stage_c_max_effective_at_16384": stage_c["analysis"]["accuracy_by_requested_budget"]["16384"]["max_effective_document_tokens"],
        "stage_c_latency_s": {k: stage_c["analysis"]["timing_by_budget"][k]["mean_end_to_end_s"] for k in order},
        "stage_c_peak_gb": {k: stage_c["analysis"]["timing_by_budget"][k]["mean_peak_metal_gb"] for k in order},
        "stage_c_equivalence_met": stage_c["analysis"]["sixteen_k_equivalence"]["qualified_requested_budgets"],
        "stage_c_plateau": stage_c["analysis"]["plateau"]["identified"],
        "stage_c_harm": stage_c["analysis"]["harm_signal"]["threshold_met"],
        "stage_b_accuracy": {k: stage_b["analysis"]["accuracy_by_requested_budget"][k]["accuracy"] for k in order},
        "rq3_1b": {k: rq3["primary_curves"]["llama32_1b"]["by_budget"][k]["accuracy"] for k in budgets},
        "rq3_3b": {k: rq3["primary_curves"]["llama32_3b"]["by_budget"][k]["accuracy"] for k in budgets},
        "quality_accuracy": {name: quality["conditions"][name]["accuracy"] for name in quality["conditions"]},
        "quality_primary_estimate": quality["primary_combined_minus_bm25_8192"]["estimate"],
        "quality_retrieval_s_max": max(quality["conditions"][name]["mean_retrieval_s"] for name in quality["conditions"]),
        "flips_4k_to_8k": flips,
        "coding_irrelevant_any": {
            group: coding["groups"][group]["present_any_counts"]["irrelevant"] for group in coding["groups"]
        },
        "oracle_sufficient": oracle["sufficiency"]["sufficient"],
        "oracle_n": oracle["n_cards"],
        "pilot_signals": pilot["signals"],
        "contradiction_difference": {
            key: synthetic["contrasts"]["composition"]["contradiction_vs_neutral"][key]["difference"] for _, key in models
        },
        "staleness_difference": {
            key: synthetic["contrasts"]["task_specific"]["staleness_vs_neutral"][key]["difference"] for _, key in models
        },
        "pubmed_tier_a": pubmed["tier_a_count"],
        "pubmed_minimum": pubmed["tier_a_minimum"],
        "pubmed_inference": pubmed["inference_performed"],
        "ehrnoteqa_confirmation_effects": synthesis["ehrnoteqa_confirmation"]["effects"],
        "longhealth_max_minus_2048": synthesis["longhealth_stage_c_3b"]["max_minus_2048_point_difference"],
        "adaptive_policy_accuracy": {
            model_id: {
                name: synthesis["adaptive_policy"]["models"][model_id][name]["accuracy"]
                for name in ("always_2048", "always_full", "level_policy")
            }
            for model_id in synthesis["adaptive_policy"]["models"]
        },
    }
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "number_manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    _write_tables(manifest, quality, synthetic)
    return manifest


def _pct(value: float) -> str:
    text = f"{100 * value:.4f}".rstrip("0").rstrip(".")
    return text


def _write_tables(manifest: dict, quality: dict, synthetic: dict) -> None:
    TABLES.mkdir(parents=True, exist_ok=True)
    stage = "\n".join(
        f"| {budget} | {_pct(manifest['stage_c_accuracy'][budget])}% | {manifest['stage_c_n_success'][budget]}/160 |"
        for budget in ("0", "512", "1024", "2048", "4096", "8192", "16384")
    )
    (TABLES / "stage_c_accuracy.md").write_text(
        "| Requested budget | Accuracy | Correct |\n|---|---:|---:|\n" + stage + "\n",
        encoding="utf-8",
    )
    quality_rows = "\n".join(
        f"| {name} | {_pct(quality['conditions'][name]['accuracy'])}% | {quality['conditions'][name]['n_correct']}/200 |"
        for name in ("bm25_4096", "bm25_8192", "lure_8192", "competing_8192", "dispersion_8192", "combined_8192")
    )
    (TABLES / "quality_aware.md").write_text(
        "| Condition | Accuracy | Correct |\n|---|---:|---:|\n" + quality_rows + "\n",
        encoding="utf-8",
    )
    del synthetic


if __name__ == "__main__":
    build()
