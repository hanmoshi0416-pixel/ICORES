"""
Chart rendering for the Hammerfest reproduction scripts.
"""
from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np


def draw_figure_8_2(
    outpath: str | Path,
    instance1_same_diff: dict[int, tuple[int, int]],
    instance2_same_diff: dict[int, tuple[int, int]] | None = None,
    figsize=(10, 5),
) -> str:
    fig, axes = plt.subplots(1, 2 if instance2_same_diff else 1, figsize=figsize, sharey=True)
    if not instance2_same_diff:
        axes = [axes]

    datasets = [("Instance 1 (locked)", instance1_same_diff)]
    if instance2_same_diff:
        datasets.append(("Instance 2 (not locked)", instance2_same_diff))

    for ax, (label, data) in zip(axes, datasets):
        prox_vals = sorted(data.keys())
        same = [data[p][0] for p in prox_vals]
        diff = [data[p][1] for p in prox_vals]
        x = np.arange(len(prox_vals))
        ax.bar(x, same, label="Same floor", color="#4a90d9", edgecolor="#235a8a")
        ax.bar(x, diff, bottom=same, label="Different floor", color="#d96a4a", edgecolor="#8a3a23")
        ax.set_xticks(x)
        ax.set_xticklabels([str(p) for p in prox_vals])
        ax.set_xlabel("Proximity value")
        ax.set_title(label, fontsize=10)
        ax.legend(fontsize=8)

    axes[0].set_ylabel("# of function pairs")
    fig.suptitle("Figure 8.2 - Relationships on same floor / different floor", fontsize=12)
    fig.tight_layout(rect=[0, 0, 1, 0.95])
    fig.savefig(outpath, dpi=150, bbox_inches="tight")
    plt.close(fig)
    return str(outpath)


def draw_figure_8_3(
    outpath: str | Path,
    series: dict[str, dict[int, tuple[float, int]]],
    figsize=(9, 6),
) -> str:
    fig, ax = plt.subplots(figsize=figsize)
    colors = ["#2060b2", "#20a060", "#d04030", "#a050d0", "#b0901a", "#444444"]

    all_prox = sorted({p for d in series.values() for p in d if p >= 1})
    if not all_prox:
        ax.text(0.5, 0.5, "No complete layout available", ha="center", va="center", transform=ax.transAxes)
    else:
        for idx, (label, data) in enumerate(series.items()):
            ys = [data[p][0] if p in data and data[p][1] > 0 else None for p in all_prox]
            xs = [p for p, y in zip(all_prox, ys) if y is not None]
            ys = [y for y in ys if y is not None]
            if xs:
                ax.plot(xs, ys, marker="o", label=label, color=colors[idx % len(colors)], linewidth=1.5)
        ax.set_xticks(all_prox)
        ax.legend(fontsize=9)

    ax.set_xlabel("Proximity value")
    ax.set_ylabel("Average distance (units)")
    ax.grid(True, alpha=0.3)
    ax.set_title("Figure 8.3 - Average distances between functions of equal proximity", fontsize=12)
    fig.tight_layout()
    fig.savefig(outpath, dpi=150, bbox_inches="tight")
    plt.close(fig)
    return str(outpath)


def draw_approach_comparison(
    outpath: str | Path,
    results: dict[str, tuple[float | None, float]],
    figsize=(10, 5),
) -> str:
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=figsize)
    labels = list(results.keys())
    objs = [results[label][0] if results[label][0] is not None else np.nan for label in labels]
    runs = [results[label][1] for label in labels]
    x = np.arange(len(labels))

    ax1.bar(x, objs, color="#4a90d9", edgecolor="#235a8a")
    ax1.set_xticks(x)
    ax1.set_xticklabels(labels, rotation=45, ha="right", fontsize=8)
    ax1.set_ylabel("Objective value (Stage 2)")
    ax1.set_title("Objective value by approach")
    ax1.grid(True, alpha=0.3, axis="y")

    ax2.bar(x, runs, color="#d96a4a", edgecolor="#8a3a23")
    ax2.set_xticks(x)
    ax2.set_xticklabels(labels, rotation=45, ha="right", fontsize=8)
    ax2.set_ylabel("Runtime (seconds)")
    ax2.set_title("Computation time by approach")
    ax2.set_yscale("log")
    ax2.grid(True, alpha=0.3, axis="y")

    fig.suptitle("Table 8.5 - Stage 2 solution approach comparison", fontsize=11)
    fig.tight_layout(rect=[0, 0, 1, 0.94])
    fig.savefig(outpath, dpi=150, bbox_inches="tight")
    plt.close(fig)
    return str(outpath)


def draw_proximity_heatmap(
    outpath: str | Path,
    P: np.ndarray,
    title="Proximity matrix",
    figsize=(9, 8),
) -> str:
    fig, ax = plt.subplots(figsize=figsize)
    im = ax.imshow(P, cmap="YlOrRd", vmin=0, vmax=10)
    ax.set_xlabel("Function g")
    ax.set_ylabel("Function f")
    ax.set_title(title, fontsize=11)
    fig.colorbar(im, ax=ax, shrink=0.8)
    fig.tight_layout()
    fig.savefig(outpath, dpi=150, bbox_inches="tight")
    plt.close(fig)
    return str(outpath)
