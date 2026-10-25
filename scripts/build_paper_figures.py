"""Paper figures from sanitized JSON only. No model and no protected text."""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
PLANNING = ROOT / "docs" / "planning"
FIG = ROOT / "docs" / "manuscript" / "figures"
GRAY = FIG / "grayscale"

# Okabe–Ito colors named in the Nature research figure guide.
# Markers and line styles carry the same meaning, so color is not the only cue.
MODEL = {
    "llama32_1b": {"name": "1B", "color": "#0072B2", "marker": "o", "line": "-"},
    "llama32_3b": {"name": "3B", "color": "#D55E00", "marker": "s", "line": "--"},
    "llama31_8b": {"name": "8B", "color": "#009E73", "marker": "D", "line": ":"},
}
ORDER = ("llama32_1b", "llama32_3b", "llama31_8b")
INK = "#1a1a1a"
MID = "#4d4d4d"
PALE = "#6e6e6e"
RULE = "#bdbdbd"


def _load(name: str) -> dict:
    return json.loads((PLANNING / name).read_text(encoding="utf-8"))


def _style() -> None:
    plt.rcParams.update({
        "font.family": "sans-serif",
        "font.sans-serif": ["Arial", "Helvetica", "DejaVu Sans"],
        "font.size": 9,
        "axes.titlesize": 10,
        "axes.labelsize": 9,
        "xtick.labelsize": 8,
        "ytick.labelsize": 8,
        "axes.linewidth": 0.6,
        "xtick.major.width": 0.6,
        "ytick.major.width": 0.6,
        "xtick.major.size": 3,
        "ytick.major.size": 3,
        "pdf.fonttype": 42,
        "ps.fonttype": 42,
        "svg.fonttype": "none",
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.edgecolor": INK,
        "text.color": INK,
        "axes.labelcolor": INK,
        "xtick.color": INK,
        "ytick.color": INK,
        "figure.facecolor": "white",
        "axes.facecolor": "white",
        "savefig.facecolor": "white",
        "savefig.bbox": "tight",
        "savefig.pad_inches": 0.04,
    })


def _save(fig, name: str) -> None:
    FIG.mkdir(parents=True, exist_ok=True)
    GRAY.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIG / f"{name}.pdf")
    fig.savefig(FIG / f"{name}.svg")
    png = FIG / f"{name}.png"
    fig.savefig(png, dpi=140)
    Image.open(png).convert("L").save(GRAY / f"{name}.png")
    png.unlink()
    plt.close(fig)


def _pp(value: float) -> float:
    return 100 * value


def _check(stage_c: dict, e1: dict, e2: dict, synthesis: dict) -> None:
    acc = stage_c["analysis"]["accuracy_by_requested_budget"]
    timing = stage_c["analysis"]["timing_by_budget"]
    assert acc["2048"]["accuracy"] == 0.70625
    assert acc["8192"]["accuracy"] == 0.675
    assert acc["16384"]["mean_effective_document_tokens"] == 11346.5875
    assert timing["16384"]["mean_end_to_end_s"] == 60.99492508442199
    assert e2["decision"]["models"]["llama32_3b"]["difference"] == 0.11334552102376594
    assert e2["decision"]["models"]["llama31_8b"]["holm_corrected_interval"]["low"] == 0.054844606946983565
    assert e1["accuracy"]["models"]["llama32_1b"]["contrasts"]["full_minus_2048"]["n"] == 135
    level2 = e2["subgroups"]["level2"]["llama32_1b"]
    change = level2["P_full"]["accuracy"] - level2["P_2048"]["accuracy"]
    assert change < 0
    full = synthesis["adaptive_policy"]["models"]["llama31_8b"]["always_full"]
    assert full["correct"] == 630
    assert full["mean_end_to_end_s"] > 37


def build() -> None:
    stage_c = _load("stage_c_sanitized_aggregates.json")
    e2 = _load("ehrnoteqa_stage_e2_aggregates.json")
    e1 = _load("ehrnoteqa_stage_e1_aggregates.json")
    synthesis = _load("cross_dataset_synthesis_v1.json")
    _check(stage_c, e1, e2, synthesis)
    _style()
    _design()
    _longhealth(stage_c)
    _effects(e1, e2)
    _levels(e2)
    _tradeoff(synthesis)


def _box(ax, x: float, y: float, w: float, h: float, text: str, size: float = 7.4) -> None:
    ax.add_patch(plt.Rectangle((x, y), w, h, fill=False, edgecolor=INK, linewidth=0.7))
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=size, linespacing=1.25, color=INK)


def _down(ax, x: float, y_top: float, y_bot: float) -> None:
    ax.annotate(
        "",
        xy=(x, y_bot),
        xytext=(x, y_top),
        arrowprops={"arrowstyle": "-|>", "color": INK, "lw": 0.7, "mutation_scale": 7, "shrinkA": 0, "shrinkB": 0},
    )


def _design() -> None:
    fig, ax = plt.subplots(figsize=(6.7, 3.55))
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 100)
    ax.axis("off")
    left, width, gap = 24.0, 36.0, 4.0
    right = left + width + gap
    c1, c2 = left + width / 2, right + width / 2
    ax.text(1, 78, "Construction", ha="left", va="center", fontsize=8)
    _box(ax, left, 64, width, 28, "LongHealth\nFictional patient records\nBM25 nested prefixes\nExploratory 3B curve\n160 items, 16 patients", 7.2)
    _box(ax, right, 64, width, 28, "EHRNoteQA\nLinked discharge summaries\nPrefix versus full note\n192-patient development\n770-patient confirmation", 7.2)
    _down(ax, c1, 64, 58)
    _down(ax, c2, 64, 58)
    ax.text(1, 50, "Amount", ha="left", va="center", fontsize=8)
    _box(ax, left, 40, width, 16, "None to the longest\navailable context", 7.3)
    _box(ax, right, 40, width, 16, "2,048-token prefix\nversus the full summary", 7.3)
    _down(ax, c1, 40, 34)
    _down(ax, c2, 40, 34)
    ax.plot([c1, c2], [34, 34], color=INK, lw=0.7)
    _down(ax, 50, 34, 30)
    ax.text(1, 22, "Capacity", ha="left", va="center", fontsize=8)
    _box(ax, left, 14, width * 2 + gap, 14, "Three local scales: 1B, 3B, and 8B", 7.6)
    _down(ax, 50, 14, 10)
    ax.text(1, 5.5, "Outcomes", ha="left", va="center", fontsize=8)
    _box(ax, left, 1.2, width * 2 + gap, 8, "Accuracy, latency, and peak memory", 7.6)
    _save(fig, "paper_fig1_design")


def _longhealth(stage_c: dict) -> None:
    order = ["0", "512", "1024", "2048", "4096", "8192", "16384"]
    labels = ["0", "512", "1,024", "2,048", "4,096", "8,192", "max"]
    acc = [_pp(stage_c["analysis"]["accuracy_by_requested_budget"][k]["accuracy"]) for k in order]
    time = [stage_c["analysis"]["timing_by_budget"][k]["mean_end_to_end_s"] for k in order]
    style = MODEL["llama32_3b"]
    fig, axes = plt.subplots(1, 2, figsize=(6.7, 2.55))
    axes[0].plot(range(7), acc, color=style["color"], marker=style["marker"], linestyle=style["line"], linewidth=1.8, markersize=5.5)
    axes[1].plot(range(7), time, color=style["color"], marker=style["marker"], linestyle=style["line"], linewidth=1.8, markersize=5.5)
    for ax, ylabel, title in (
        (axes[0], "Accuracy (%)", "Accuracy, 160 items"),
        (axes[1], "Mean time (seconds)", "Time, 80 calls"),
    ):
        ax.set_xticks(range(7), labels, rotation=0)
        ax.tick_params(axis="x", labelsize=7)
        ax.set_xlabel("Requested document tokens")
        ax.set_ylabel(ylabel)
        ax.set_title(title, loc="left", color=INK)
    axes[0].set_ylim(0, 100)
    axes[1].set_ylim(0, 75)
    fig.tight_layout(w_pad=2.2)
    _save(fig, "paper_fig2_longhealth")


def _effects(e1: dict, e2: dict) -> None:
    rows = []
    for prefix, source in (
        ("Held-out", e2["decision"]["models"]),
        ("Development", None),
    ):
        for key in ORDER:
            style = MODEL[key]
            if source is None:
                blob = e1["accuracy"]["models"][key]["contrasts"]["full_minus_2048"]
                interval = blob["ci95"]
            else:
                blob = source[key]
                interval = blob["holm_corrected_interval"] if blob.get("holm_corrected_interval") else blob["ci95"]
            rows.append((f"{prefix} {style['name']}", style, prefix == "Held-out", _pp(blob["difference"]), _pp(interval["low"]), _pp(interval["high"])))
    fig, ax = plt.subplots(figsize=(6.7, 3.15))
    ys = list(range(len(rows) - 1, -1, -1))
    for y, (label, style, filled, est, low, high) in zip(ys, rows):
        ax.plot([low, high], [y, y], color=style["color"], linewidth=1.5, solid_capstyle="butt")
        ax.plot(
            est, y,
            marker=style["marker"],
            color=style["color"],
            markerfacecolor=style["color"] if filled else "white",
            markeredgecolor=style["color"],
            markeredgewidth=1.2,
            markersize=6,
            linestyle="None",
        )
    ax.axvline(0, color=INK, linewidth=0.7)
    ax.axvline(5, color=PALE, linewidth=0.8, linestyle=":")
    ax.set_yticks(ys, [row[0] for row in rows])
    ax.set_xlabel("Full minus 2,048 tokens (percentage points)")
    ax.set_xlim(-8, 32)
    ax.set_ylim(-0.55, 5.55)
    ax.text(5, 5.72, "5-point margin", ha="center", va="bottom", fontsize=8, color=MID, clip_on=False)
    _save(fig, "paper_fig3_effects")


def _levels(e2: dict) -> None:
    fig, ax = plt.subplots(figsize=(6.2, 3.05))
    x = np.arange(len(ORDER))
    width = 0.34
    for offset, level, hatch in ((-width / 2, "level1", "///"), (width / 2, "level2", None)):
        heights = []
        for key in ORDER:
            block = e2["subgroups"][level][key]
            heights.append(_pp(block["P_full"]["accuracy"] - block["P_2048"]["accuracy"]))
        colors = [MODEL[key]["color"] for key in ORDER]
        if hatch:
            ax.bar(x + offset, heights, width, facecolor="white", edgecolor=colors, hatch=hatch, linewidth=1.1)
        else:
            ax.bar(x + offset, heights, width, color=colors, edgecolor=colors, linewidth=0.4)
    ax.axhline(0, color=INK, linewidth=0.7)
    ax.set_ylim(-2.5, 18)
    ax.set_xticks(x, [MODEL[key]["name"] for key in ORDER])
    ax.set_ylabel("Full minus 2,048 (percentage points)")
    ax.legend(
        handles=[
            plt.Rectangle((0, 0), 1, 1, facecolor="white", edgecolor=INK, hatch="///", label="Level 1"),
            plt.Rectangle((0, 0), 1, 1, facecolor=MID, edgecolor=MID, label="Level 2"),
        ],
        frameon=False,
        loc="upper left",
    )
    _save(fig, "paper_fig4_levels")


def _tradeoff(synthesis: dict) -> None:
    fig, ax = plt.subplots(figsize=(6.2, 3.15))
    offsets = {"llama32_1b": (6, 8), "llama32_3b": (6, 8), "llama31_8b": (6, 8)}
    for key in ORDER:
        style = MODEL[key]
        model = synthesis["adaptive_policy"]["models"][key]
        xs = [model["always_2048"]["mean_end_to_end_s"], model["always_full"]["mean_end_to_end_s"]]
        ys = [_pp(model["always_2048"]["accuracy"]), _pp(model["always_full"]["accuracy"])]
        ax.plot(xs, ys, color=style["color"], linestyle=style["line"], marker=style["marker"], linewidth=1.7, markersize=6)
        ax.annotate(style["name"], (xs[1], ys[1]), textcoords="offset points", xytext=offsets[key], fontsize=9, color=INK, va="bottom")
    ax.set_ylim(0, 100)
    ax.set_xlim(0, 48)
    ax.set_xlabel("Mean time across 770 items (seconds)")
    ax.set_ylabel("Accuracy (%)")
    _save(fig, "paper_fig5_tradeoff")


if __name__ == "__main__":
    build()
