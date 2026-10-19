from __future__ import annotations

from collections import defaultdict
from typing import Any, Iterable

import numpy as np

from hammerfest.data import Instance

from .constants import FLOW_CLASSES
from .flow_data import FlowMatrices
from .multinetwork import NetworkArtifacts
from .types import LayoutSolution


def solution_from_centers(
    centers: dict[int, int],
    *,
    inst: Instance,
    model_name: str = "as_built",
    status: str = "Reference",
) -> LayoutSolution:
    """Construct a reference layout record from one representative location per function."""

    return LayoutSolution(
        model_name=model_name,
        status=status,
        objective=None,
        runtime_s=0.0,
        mip_gap=None,
        centers=dict(centers),
        placements={function: [location] for function, location in centers.items()},
        fractions={(function, location): 1.0 for function, location in centers.items()},
        assignment={function: inst.floor_of[location] for function, location in centers.items()},
    )


def evaluate_layout(
    solution: LayoutSolution,
    *,
    flow_matrices: FlowMatrices,
    artifacts: NetworkArtifacts,
    inst: Instance,
    flow_weights: dict[str, float] | None = None,
    clean_load_weights: dict[str, float] | None = None,
    dirty_load_weight: float = 1.0,
    exposure_window_min: float | None = None,
    baseline_centers: dict[int, int] | None = None,
) -> dict[str, Any]:
    """Evaluate a layout on all four networks, independent of its objective.

    The OD matrices contain one value for each unordered facility pair.  Since
    both directions traverse the same undirected edge set in this layout model,
    the upper triangle is the appropriate single-count representation.
    """

    weights = {key: float((flow_weights or {}).get(key, 1.0)) for key in FLOW_CLASSES}
    clean_weights = {key: float((clean_load_weights or {}).get(key, 1.0)) for key in ("P", "S", "M")}
    exposure_window = float(
        exposure_window_min
        if exposure_window_min is not None
        else artifacts.metadata.get("exposure_window_min", 60.0)
    )
    centers = solution.centers
    functions = sorted(centers)
    per_flow_distance = {key: 0.0 for key in FLOW_CLASSES}
    per_flow_pairs = {key: 0 for key in FLOW_CLASSES}
    loads = {key: defaultdict(float) for key in FLOW_CLASSES}

    for f_position, f in enumerate(functions):
        origin = centers[f]
        for g in functions[f_position + 1 :]:
            destination = centers[g]
            for key in FLOW_CLASSES:
                volume = float(flow_matrices.matrices[key][f - 1, g - 1])
                if volume <= 1e-12:
                    continue
                distance = artifacts.distance(key, origin, destination)
                per_flow_distance[key] += volume * distance
                per_flow_pairs[key] += 1
                for edge_id in artifacts.path_edges(key, origin, destination):
                    loads[key][edge_id] += volume

    clean_load = defaultdict(float)
    dirty_load = defaultdict(float)
    for edge_id in artifacts.edges:
        for key in ("P", "S", "M"):
            clean_load[edge_id] += clean_weights[key] * loads[key][edge_id]
        dirty_load[edge_id] = float(dirty_load_weight) * loads["W"][edge_id]

    cdx = 0.0
    exposure = 0.0
    congestion_index = 0.0
    theta: dict[str, float] = {}
    edge_summary: dict[str, dict[str, float]] = {}
    for edge_id, properties in artifacts.edges.items():
        clean = float(clean_load[edge_id])
        dirty = float(dirty_load[edge_id])
        capacity = float(properties.get("capacity", 1.0)) * exposure_window
        excess = max(0.0, clean + dirty - capacity)
        hazard = float(properties.get("hazard", 1.0))
        cdx += min(clean, dirty)
        exposure += hazard * excess
        congestion_index += ((clean + dirty) / max(capacity, 1e-9)) ** 2
        if clean > 1e-12 or dirty > 1e-12 or excess > 1e-12:
            theta[edge_id] = excess
            edge_summary[edge_id] = {
                "P": float(loads["P"][edge_id]),
                "S": float(loads["S"][edge_id]),
                "M": float(loads["M"][edge_id]),
                "W": float(loads["W"][edge_id]),
                "clean": clean,
                "dirty": dirty,
                "threshold": capacity,
                "theta": excess,
                "hazard": hazard,
            }

    efficiency = sum(weights[key] * per_flow_distance[key] for key in FLOW_CLASSES)
    relocation = relocation_metrics(centers, baseline_centers or {}, inst)
    return {
        "model_name": solution.model_name,
        "status": solution.status,
        "solution_objective": solution.objective,
        "solution_runtime_s": solution.runtime_s,
        "solution_mip_gap": solution.mip_gap,
        "solution_metadata": {
            key: solution.metadata.get(key)
            for key in (
                "instance_id",
                "experiment",
                "experiment_index",
                "experiment_label",
                "experiment_point",
                "flow_weights",
                "top_q_filter",
            )
            if solution.metadata.get(key) is not None
        },
        "centers": {str(key): int(value) for key, value in solution.centers.items()},
        "assignment": {str(key): int(value) for key, value in solution.assignment.items()},
        "functions_evaluated": len(functions),
        "PT": {key: float(per_flow_distance[key]) for key in FLOW_CLASSES},
        "OD_pairs": per_flow_pairs,
        "weighted_efficiency": float(efficiency),
        "CDX": float(cdx),
        "exposure_hinge": float(exposure),
        "congestion_index": float(congestion_index),
        "edge_loads": edge_summary,
        "theta": theta,
        "relocation": relocation,
        "weights": {
            "flow": weights,
            "clean_load": clean_weights,
            "dirty_load": float(dirty_load_weight),
            "exposure_window_min": exposure_window,
        },
    }


def relocation_metrics(
    centers: dict[int, int],
    baseline_centers: dict[int, int],
    inst: Instance,
) -> dict[str, float | int]:
    common = sorted(set(centers).intersection(baseline_centers))
    if not common:
        return {
            "common_functions": 0,
            "moved_functions": 0,
            "average_relocation_distance": 0.0,
            "Delta_floor": 0,
        }
    distances = [float(inst.dist(centers[f], baseline_centers[f])) for f in common]
    floor_changes = [abs(inst.floor_of[centers[f]] - inst.floor_of[baseline_centers[f]]) for f in common]
    return {
        "common_functions": len(common),
        "moved_functions": sum(centers[f] != baseline_centers[f] for f in common),
        "average_relocation_distance": float(np.mean(distances)),
        "Delta_floor": int(sum(floor_changes)),
    }


def flatten_evaluation(evaluation: dict[str, Any], *, prefix: str = "") -> dict[str, Any]:
    """Turn the core metrics into one CSV-ready row without losing source JSON."""

    row: dict[str, Any] = {
        f"{prefix}model": evaluation["model_name"],
        f"{prefix}status": evaluation["status"],
        f"{prefix}solution_objective": evaluation.get("solution_objective"),
        f"{prefix}solution_runtime_s": evaluation.get("solution_runtime_s"),
        f"{prefix}solution_mip_gap": evaluation.get("solution_mip_gap"),
        f"{prefix}weighted_efficiency": evaluation["weighted_efficiency"],
        f"{prefix}CDX": evaluation["CDX"],
        f"{prefix}exposure_hinge": evaluation["exposure_hinge"],
        f"{prefix}congestion_index": evaluation["congestion_index"],
    }
    metadata = evaluation.get("solution_metadata", {})
    for key in ("instance_id", "experiment", "experiment_index", "experiment_label"):
        if key in metadata:
            row[f"{prefix}{key}"] = metadata[key]
    for key, value in evaluation["PT"].items():
        row[f"{prefix}PT_{key}"] = value
    for key, value in evaluation["relocation"].items():
        row[f"{prefix}{key}"] = value
    return row


def compare_evaluations(
    evaluations: Iterable[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Provide relative changes versus the first (normally M0/as-built) layout."""

    rows = [flatten_evaluation(item) for item in evaluations]
    if not rows:
        return rows
    baseline = rows[0]
    for row in rows:
        for metric in ("weighted_efficiency", "CDX", "exposure_hinge", "congestion_index"):
            current = float(row[metric])
            base = float(baseline[metric])
            row[f"Delta_{metric}"] = current - base
            row[f"DeltaPct_{metric}"] = 0.0 if abs(base) < 1e-12 else 100.0 * (current - base) / base
    return rows
