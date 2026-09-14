#!/usr/bin/env python3
"""Aggregate figures for Stage-1 synthesis. No reserved item text."""
from __future__ import annotations

from pathlib import Path

import matplotlib as mpl
import matplotlib.pyplot as plt
import numpy as np

OUT = Path(__file__).resolve().parent / "figures"

C_3B = "#4477AA"
C_15 = "#EE6677"
C_LONG = "#228833"
C_ORACLE = "#CCBB44"
C_BM25 = "#66CCEE"
C_NEI = "#AA3377"
GRAY = "#333333"


def save(fig: plt.Figure, name: str) -> None:
    fig.tight_layout()
    fig.savefig(OUT / f"{name}.png", bbox_inches="tight")
    fig.savefig(OUT / f"{name}.pdf", bbox_inches="tight")
    plt.close(fig)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    mpl.rcParams.update(
        {
            "font.family": "sans-serif",
            "font.sans-serif": ["Helvetica Neue", "Arial", "DejaVu Sans"],
            "font.size": 10,
            "axes.labelsize": 11,
            "axes.titlesize": 12,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "axes.linewidth": 0.8,
            "figure.dpi": 150,
            "savefig.dpi": 300,
            "pdf.fonttype": 42,
            "ps.fonttype": 42,
        }
    )

    acc = [
        ("1.5B BM25 2K", 97 / 160, 0.51875, 0.6875, C_15),
        ("1.5B neigh. 2K", 101 / 160, 0.5375, 0.71875, C_15),
        ("1.5B oracle", 113 / 160, 0.64375, 0.775, C_15),
        ("3B BM25 2K", 115 / 160, 0.65625, 0.78125, C_3B),
        ("3B neigh. 2K", 114 / 160, 0.625, 0.80, C_3B),
        ("3B long 16K", 123 / 160, 0.70625, 0.83125, C_3B),
        ("3B oracle", 115 / 160, 0.64375, 0.79375, C_3B),
    ]
    fig, ax = plt.subplots(figsize=(7.2, 4.2))
    x = np.arange(len(acc))
    vals = np.array([a[1] for a in acc])
    lo = np.array([a[2] for a in acc])
    hi = np.array([a[3] for a in acc])
    ax.bar(x, vals * 100, color=[a[4] for a in acc], width=0.72, zorder=2, edgecolor="none")
    ax.errorbar(x, vals * 100, yerr=np.vstack([vals - lo, hi - vals]) * 100, fmt="none", ecolor=GRAY, elinewidth=1.1, capsize=3, zorder=3)
    ax.set_xticks(x)
    ax.set_xticklabels([a[0] for a in acc], rotation=28, ha="right")
    ax.set_ylabel("Conservative accuracy (%)")
    ax.set_ylim(40, 90)
    ax.set_title("Stage-1 Task-1 reserved accuracy (n = 160, 16 patients)")
    ax.axhline(76.875, color=C_LONG, lw=0.8, ls="--", alpha=0.7)
    fig.text(0.01, 0.01, "Error bars: patient-clustered bootstrap 95% CI. Span oracle is diagnostic, not deployable.", fontsize=7.5, color="#555555")
    save(fig, "fig01_accuracy_by_condition")

    lat_labels = ["3B BM25 2K", "3B neigh. 2K", "1.5B neigh. 2K", "3B long 16K"]
    lat_med = [10.03, 12.803, 6.996, 79.883]
    lat_mean = [10.447, 12.374, 7.081, 87.182]
    fig, ax = plt.subplots(figsize=(6.4, 4.0))
    x = np.arange(len(lat_labels))
    w = 0.36
    ax.bar(x - w / 2, lat_med, w, label="Median", color=C_3B, zorder=2)
    ax.bar(x + w / 2, lat_mean, w, label="Mean", color="#BBCCEE", zorder=2)
    ax.set_xticks(x)
    ax.set_xticklabels(lat_labels, rotation=20, ha="right")
    ax.set_ylabel("End-to-end latency (s)")
    ax.set_title("Stage-1 efficiency subset (question index 0; 5 repeats × 16 patients)")
    ax.legend(frameon=False)
    fig.text(0.01, 0.01, "Warm-ups excluded. Energy not claimed. Hardware: this MacBook Air only.", fontsize=7.5, color="#555555")
    save(fig, "fig02_latency_by_condition")

    fig, ax = plt.subplots(figsize=(6.2, 4.4))
    for name, lat, accp, c in [
        ("1.5B neigh. 2K", 6.996, 63.125, C_15),
        ("3B BM25 2K", 10.03, 71.875, C_BM25),
        ("3B neigh. 2K", 12.803, 71.25, C_NEI),
        ("3B long 16K", 79.883, 76.875, C_LONG),
    ]:
        ax.scatter(lat, accp, s=70, color=c, zorder=3)
        ax.annotate(name, (lat, accp), textcoords="offset points", xytext=(8, 6 if accp < 76 else -12), fontsize=8)
    ax.set_xlabel("Median end-to-end latency (s)")
    ax.set_ylabel("Reserved Task-1 accuracy (%)")
    ax.set_title("Accuracy–latency tradeoff on the frozen reserved evaluation")
    ax.set_xlim(0, 95)
    ax.set_ylim(58, 82)
    fig.text(0.01, 0.01, "Latency uses the efficiency subset; accuracy uses all 160 Task-1 items.", fontsize=7.5, color="#555555")
    save(fig, "fig03_accuracy_vs_latency")

    fig, ax = plt.subplots(figsize=(5.8, 3.8))
    cov_l = ["Long 16K", "BM25 2K", "Neighborhood 2K", "Span oracle"]
    cov_v = [100.0, 58.75, 56.25, 100.0]
    ax.bar(cov_l, cov_v, color=[C_LONG, C_BM25, C_NEI, C_ORACLE], width=0.65, zorder=2)
    for i, v in enumerate(cov_v):
        ax.text(i, v + 1.5, f"{v:g}%", ha="center", fontsize=8)
    ax.set_ylabel("CSV exact-span coverage (%)")
    ax.set_ylim(0, 115)
    ax.set_title("Corrected exact-span coverage (independent reconstruction)")
    fig.text(0.01, 0.01, "Not the original 0% saved flags. Same selected contexts for 1.5B and 3B.", fontsize=7.5, color="#555555")
    save(fig, "fig04_exact_span_coverage")

    fig, ax = plt.subplots(figsize=(5.8, 4.0))
    labs = ["BM25 2K", "Neighborhood 2K", "Span oracle"]
    x = np.arange(len(labs))
    w = 0.36
    ax.bar(x - w / 2, [60.625, 63.125, 70.625], w, label="Qwen2.5-1.5B", color=C_15, zorder=2)
    ax.bar(x + w / 2, [71.875, 71.25, 71.875], w, label="Qwen2.5-3B", color=C_3B, zorder=2)
    ax.set_xticks(x)
    ax.set_xticklabels(labs)
    ax.set_ylabel("Conservative accuracy (%)")
    ax.set_ylim(50, 85)
    ax.legend(frameon=False)
    ax.set_title("Identical frozen contexts: 1.5B versus 3B")
    fig.text(0.01, 0.01, "Holm-adjusted McNemar: BM25 p_holm=0.057; neighborhood p_holm=0.266.", fontsize=7.5, color="#555555")
    save(fig, "fig05_1p5b_vs_3b")
    print("wrote", sorted(p.name for p in OUT.iterdir()))


if __name__ == "__main__":
    main()
