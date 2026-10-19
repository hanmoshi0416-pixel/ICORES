from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from .constants import FLOW_CLASSES
from .flow_data import FlowMatrices
from .multinetwork import NetworkArtifacts
from .types import LayoutSolution


def save_flow_summary_figure(flow_matrices: FlowMatrices, path: str | Path) -> Path:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    values = [flow_matrices.unordered_total(key) for key in FLOW_CLASSES]
    fig, ax = plt.subplots(figsize=(7, 4), dpi=160)
    bars = ax.bar(list(FLOW_CLASSES), values, color=["#2563eb", "#16a34a", "#f59e0b", "#dc2626"])
    ax.set_ylabel("Mean daily functional legs")
    ax.set_title("F1: OD volume by flow class")
    for bar, value in zip(bars, values):
        ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height(), f"{value:.0f}", ha="center", va="bottom", fontsize=8)
    fig.tight_layout()
    fig.savefig(target, bbox_inches="tight")
    plt.close(fig)
    return target


def save_distance_difference_heatmap(artifacts: NetworkArtifacts, path: str | Path) -> Path:
    """F2 diagnostic: D^P-D^W visibly demonstrates non-identical subnets."""

    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    difference = artifacts.distances["P"] - artifacts.distances["W"]
    maximum = float(np.abs(difference).max()) or 1.0
    fig, ax = plt.subplots(figsize=(6.6, 5.5), dpi=160)
    image = ax.imshow(difference, cmap="coolwarm", vmin=-maximum, vmax=maximum, interpolation="nearest")
    ax.set_title("F2: Flow-network distance difference D(P) - D(W)")
    ax.set_xlabel("Destination location L_j")
    ax.set_ylabel("Origin location L_i")
    ticks = [0, 21, 43, 65, 87]
    ax.set_xticks(ticks, [str(item + 1) for item in ticks])
    ax.set_yticks(ticks, [str(item + 1) for item in ticks])
    fig.colorbar(image, ax=ax, label="Distance-unit difference")
    fig.tight_layout()
    fig.savefig(target, bbox_inches="tight")
    plt.close(fig)
    return target


def save_solution_floor_map(
    solution: LayoutSolution,
    artifacts: NetworkArtifacts,
    path: str | Path,
) -> Path:
    """E9 layout graphic showing R/F function centres on their assigned floors."""

    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    floor_ids = sorted(set(solution.assignment.values()))
    if not floor_ids:
        floor_ids = [1]
    fig, axes = plt.subplots(1, len(floor_ids), figsize=(4.2 * len(floor_ids), 4.0), dpi=160, squeeze=False)
    by_floor: dict[int, list[tuple[int, int]]] = {floor: [] for floor in floor_ids}
    for function, location in solution.centers.items():
        floor = solution.assignment.get(function)
        if floor in by_floor:
            by_floor[floor].append((function, location))
    for axis, floor in zip(axes[0], floor_ids):
        axis.set_title(f"Floor {floor}: {solution.model_name} centres")
        # Edge coordinates are sufficient to establish the drawing range even
        # where a location has no active path in this particular evaluation.
        points = [
            (float(edge["x_a"]), float(edge["y_a"]))
            for edge in artifacts.edges.values()
            if int(edge["floor_a"]) == floor and "x_a" in edge
        ]
        points += [
            (float(edge["x_b"]), float(edge["y_b"]))
            for edge in artifacts.edges.values()
            if int(edge["floor_b"]) == floor and "x_b" in edge
        ]
        if points:
            xvals, yvals = zip(*points)
            axis.scatter(xvals, yvals, s=3, color="#cbd5e1", zorder=1)
        for function, location in by_floor[floor]:
            node_id = artifacts.location_nodes.get(location)
            loc_edges = [edge for edge in artifacts.edges.values() if edge["a"] == node_id or edge["b"] == node_id]
            if not loc_edges:
                continue
            edge = loc_edges[0]
            if edge["a"] == node_id:
                x, y = float(edge["x_a"]), float(edge["y_a"])
            else:
                x, y = float(edge["x_b"]), float(edge["y_b"])
            axis.scatter([x], [y], s=70, color="#2563eb", zorder=3)
            axis.text(x, y, f"D{function}\nL{location}", fontsize=7, ha="center", va="bottom", zorder=4)
        axis.set_aspect("equal", adjustable="box")
        axis.set_xticks([])
        axis.set_yticks([])
    fig.tight_layout()
    fig.savefig(target, bbox_inches="tight")
    plt.close(fig)
    return target


def save_clean_dirty_edge_map(
    evaluation: dict,
    artifacts: NetworkArtifacts,
    path: str | Path,
) -> Path:
    """E9 map: red width is static clean/dirty edge overlap (CDX contribution)."""

    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    floors = sorted({int(edge["floor_a"]) for edge in artifacts.edges.values()} | {int(edge["floor_b"]) for edge in artifacts.edges.values()})
    fig, axes = plt.subplots(1, len(floors), figsize=(4.0 * len(floors), 4.0), dpi=160, squeeze=False)
    summaries = evaluation.get("edge_loads", {})
    for axis, floor in zip(axes[0], floors):
        axis.set_title(f"Floor {floor}: clean/dirty overlap")
        for edge_id, edge in artifacts.edges.items():
            if int(edge["floor_a"]) != floor or int(edge["floor_b"]) != floor:
                continue
            x1, y1 = float(edge["x_a"]), float(edge["y_a"])
            x2, y2 = float(edge["x_b"]), float(edge["y_b"])
            values = summaries.get(edge_id, {})
            overlap = min(float(values.get("clean", 0.0)), float(values.get("dirty", 0.0)))
            width = 0.5 + min(7.0, overlap / 10.0)
            color = "#dc2626" if overlap > 0 else "#cbd5e1"
            axis.plot([x1, x2], [y1, y2], color=color, linewidth=width, alpha=0.85)
        axis.set_aspect("equal", adjustable="box")
        axis.set_xticks([])
        axis.set_yticks([])
    fig.suptitle("E9: Clean/dirty overlap by edge (red width = CDX contribution)", y=1.02)
    fig.tight_layout()
    fig.savefig(target, bbox_inches="tight")
    plt.close(fig)
    return target
