#!/usr/bin/env python3
"""Analyze the E2 M1 weight-reachability set against one fixed M2 layout."""

from __future__ import annotations

import argparse
import csv
import json
import math
from pathlib import Path
from typing import Any, Callable


def _relative_delta(value: float, reference: float) -> float:
    return (value - reference) / max(abs(reference), 1e-12)


def _dominates(left: dict[str, Any], right: dict[str, Any]) -> bool:
    left_values = (float(left["weighted_efficiency"]), float(left["exposure_hinge"]))
    right_values = (float(right["weighted_efficiency"]), float(right["exposure_hinge"]))
    return all(a <= b + 1e-9 for a, b in zip(left_values, right_values)) and any(
        a < b - 1e-9 for a, b in zip(left_values, right_values)
    )


def analyze(
    payload: dict[str, Any],
    tolerance: float,
    *,
    objective_tolerance: float = 1e-6,
    m2_weight_objective: Callable[[dict[str, int], dict[str, float]], float] | None = None,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    reports = list(payload.get("reports", []))
    targets = [report for report in reports if report.get("model_name") == "M2"]
    if len(targets) != 1:
        raise ValueError(f"Expected exactly one fixed M2 report, found {len(targets)}")
    target = targets[0]
    candidates = [
        report
        for report in reports
        if report.get("model_name") == "M1"
        and report.get("solution_metadata", {}).get("experiment") == "E2"
    ]
    if not candidates:
        raise ValueError("No E2/M1 reports were found")

    target_centers = target.get("centers", {})
    rows: list[dict[str, Any]] = []
    for report in candidates:
        metadata = report.get("solution_metadata", {})
        point = metadata.get("experiment_point", {})
        weights = point.get("weights") or metadata.get("flow_weights", {})
        centers = report.get("centers", {})
        common = sorted(set(centers).intersection(target_centers))
        center_matches = sum(centers[key] == target_centers[key] for key in common)
        efficiency_delta = _relative_delta(
            float(report["weighted_efficiency"]), float(target["weighted_efficiency"])
        )
        exposure_delta = _relative_delta(
            float(report["exposure_hinge"]), float(target["exposure_hinge"])
        )
        row = {
            "index": int(metadata.get("experiment_index", -1)),
            "label": metadata.get("experiment_label", ""),
            "weight_P": float(weights.get("P", 0.0)),
            "weight_S": float(weights.get("S", 0.0)),
            "weight_M": float(weights.get("M", 0.0)),
            "weight_W": float(weights.get("W", 0.0)),
            "status": report.get("status"),
            "functions_evaluated": int(report.get("functions_evaluated", 0)),
            "solution_objective": report.get("solution_objective"),
            "solution_runtime_s": report.get("solution_runtime_s"),
            "solution_mip_gap": report.get("solution_mip_gap"),
            "weighted_efficiency": float(report["weighted_efficiency"]),
            "exposure_hinge": float(report["exposure_hinge"]),
            "CDX": float(report["CDX"]),
            "congestion_index": float(report["congestion_index"]),
            "relative_efficiency_delta": efficiency_delta,
            "relative_exposure_delta": exposure_delta,
            "joint_relative_distance": math.hypot(efficiency_delta, exposure_delta),
            "common_functions": len(common),
            "center_matches_with_M2": center_matches,
            "center_match_share": center_matches / len(common) if common else 0.0,
            "exact_center_layout": bool(common) and center_matches == len(common),
            "within_metric_tolerance": (
                abs(efficiency_delta) <= tolerance and abs(exposure_delta) <= tolerance
            ),
            "M1_dominates_M2": _dominates(report, target),
            "M2_dominates_M1": _dominates(target, report),
        }
        if m2_weight_objective is not None and row["solution_objective"] is not None:
            m2_primary = float(m2_weight_objective(target_centers, weights))
            optimum = float(row["solution_objective"])
            regret = m2_primary - optimum
            scale = max(1.0, abs(m2_primary), abs(optimum))
            row.update(
                {
                    "M2_layout_M1_objective": m2_primary,
                    "M2_layout_M1_absolute_regret": regret,
                    "M2_layout_M1_relative_regret": regret / scale,
                    "M2_is_M1_optimal": (
                        row["status"] == "Optimal" and abs(regret) <= objective_tolerance * scale
                    ),
                }
            )
        else:
            row.update(
                {
                    "M2_layout_M1_objective": None,
                    "M2_layout_M1_absolute_regret": None,
                    "M2_layout_M1_relative_regret": None,
                    "M2_is_M1_optimal": None,
                }
            )
        rows.append(row)
    rows.sort(key=lambda item: item["index"])

    pareto_indices = [
        row["index"]
        for row in rows
        if not any(_dominates(other, row) for other in rows if other is not row)
    ]
    best = min(rows, key=lambda item: item["joint_relative_distance"])
    complete_grid = len(rows) >= 50
    m2_optimal_indices = [row["index"] for row in rows if row["M2_is_M1_optimal"] is True]
    if not complete_grid:
        conclusion = "PILOT_ONLY_NO_SCIENTIFIC_CONCLUSION"
    elif m2_optimal_indices:
        conclusion = "M2_LAYOUT_IS_OPTIMAL_FOR_AT_LEAST_ONE_M1_WEIGHT"
    elif any(row["within_metric_tolerance"] for row in rows):
        conclusion = "M1_METRICALLY_CLOSE_WITHIN_TOLERANCE_BUT_LAYOUT_DIFFERS"
    else:
        conclusion = "NO_M1_WEIGHT_REPRODUCES_M2_WITHIN_TOLERANCE"

    summary = {
        "candidate_count": len(rows),
        "complete_grid": complete_grid,
        "required_grid_points": 50,
        "metric_tolerance": tolerance,
        "objective_tolerance": objective_tolerance,
        "all_candidates_have_solutions": all(
            row["status"] in {"Optimal", "TimeLimit", "Suboptimal"}
            and row["functions_evaluated"] == int(target.get("functions_evaluated", 0))
            for row in rows
        ),
        "all_candidates_optimal": all(row["status"] == "Optimal" for row in rows),
        "maximum_mip_gap": max(
            (float(row["solution_mip_gap"]) for row in rows if row["solution_mip_gap"] is not None),
            default=None,
        ),
        "zero_objective_indices": [
            row["index"]
            for row in rows
            if row["solution_objective"] is not None and abs(float(row["solution_objective"])) <= 1e-9
        ],
        "m2": {
            "weighted_efficiency": float(target["weighted_efficiency"]),
            "exposure_hinge": float(target["exposure_hinge"]),
            "CDX": float(target["CDX"]),
            "congestion_index": float(target["congestion_index"]),
        },
        "best_joint_match": best,
        "exact_center_layout_count": sum(row["exact_center_layout"] for row in rows),
        "m2_is_m1_optimal_indices": m2_optimal_indices,
        "objective_consistency_violation_indices": [
            row["index"]
            for row in rows
            if row["M2_layout_M1_relative_regret"] is not None
            and float(row["M2_layout_M1_relative_regret"]) < -objective_tolerance
        ],
        "within_metric_tolerance_count": sum(row["within_metric_tolerance"] for row in rows),
        "m1_dominates_m2_count": sum(row["M1_dominates_M2"] for row in rows),
        "m2_dominates_m1_count": sum(row["M2_dominates_M1"] for row in rows),
        "m1_efficiency_exposure_pareto_indices": pareto_indices,
        "conclusion": conclusion,
    }
    return rows, summary


def build_m1_objective_evaluator(flow_path: Path, top_q_percent: float) -> Callable[[dict[str, int], dict[str, float]], float]:
    from mf_hflp.flow_data import FlowMatrices
    from mf_hflp.io import load_hammerfest_instance

    matrices = FlowMatrices.load(flow_path).filtered_top_q(top_q_percent)
    instance = load_hammerfest_instance(apply_locks=False)

    def evaluate(centers: dict[str, int], weights: dict[str, float]) -> float:
        normalized = {str(key): int(value) for key, value in centers.items()}
        functions = sorted(int(key) for key in normalized)
        total = 0.0
        for offset, function in enumerate(functions):
            origin = normalized[str(function)]
            for other in functions[offset + 1 :]:
                destination = normalized[str(other)]
                coefficient = sum(
                    float(weights.get(flow_class, 0.0))
                    * float(matrices.matrices[flow_class][function - 1, other - 1])
                    for flow_class in ("P", "S", "M", "W")
                )
                total += coefficient * float(instance.dist(origin, destination))
        return float(total)

    return evaluate


def save_reachable_region(rows: list[dict[str, Any]], summary: dict[str, Any], path: Path) -> None:
    import matplotlib

    matplotlib.use("Agg", force=True)
    import matplotlib.pyplot as plt

    pareto = set(summary["m1_efficiency_exposure_pareto_indices"])
    pareto_rows = sorted(
        (row for row in rows if row["index"] in pareto),
        key=lambda row: row["weighted_efficiency"],
    )
    figure, axis = plt.subplots(figsize=(8.0, 5.5))
    points = axis.scatter(
        [row["weighted_efficiency"] for row in rows],
        [row["exposure_hinge"] for row in rows],
        c=[row["weight_W"] for row in rows],
        cmap="viridis",
        alpha=0.8,
        label="M1 weight grid",
    )
    if pareto_rows:
        axis.plot(
            [row["weighted_efficiency"] for row in pareto_rows],
            [row["exposure_hinge"] for row in pareto_rows],
            color="black",
            linewidth=1.2,
            label="M1 nondominated frontier",
        )
    m2 = summary["m2"]
    axis.scatter(
        [m2["weighted_efficiency"]],
        [m2["exposure_hinge"]],
        marker="*",
        s=220,
        color="red",
        edgecolor="black",
        linewidth=0.8,
        label="Fixed M2",
        zorder=5,
    )
    best = summary["best_joint_match"]
    axis.scatter(
        [best["weighted_efficiency"]],
        [best["exposure_hinge"]],
        facecolors="none",
        edgecolors="orange",
        linewidths=2.0,
        s=140,
        label=f"Closest M1 (index {best['index']})",
        zorder=6,
    )
    axis.set_xlabel("Common weighted efficiency (lower is better)")
    axis.set_ylabel("Exposure hinge (lower is better)")
    axis.set_title("E2: M1 reachable set versus fixed M2")
    axis.grid(alpha=0.2)
    axis.legend(loc="best")
    figure.colorbar(points, ax=axis, label="M1 waste-flow weight")
    figure.tight_layout()
    figure.savefig(path, dpi=220, bbox_inches="tight")
    plt.close(figure)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evaluation", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--tolerance", type=float, default=0.05)
    parser.add_argument("--objective-tolerance", type=float, default=1e-6)
    parser.add_argument("--flow-matrices", type=Path, default=None)
    parser.add_argument("--top-q", type=float, default=30.0)
    args = parser.parse_args()
    with args.evaluation.open(encoding="utf-8") as handle:
        payload = json.load(handle)
    objective_evaluator = (
        build_m1_objective_evaluator(args.flow_matrices, args.top_q)
        if args.flow_matrices is not None
        else None
    )
    rows, summary = analyze(
        payload,
        args.tolerance,
        objective_tolerance=args.objective_tolerance,
        m2_weight_objective=objective_evaluator,
    )
    args.output_dir.mkdir(parents=True, exist_ok=True)
    csv_path = args.output_dir / "e2_comparison.csv"
    with csv_path.open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    figure_path = args.output_dir / "e2_reachable_region.png"
    try:
        save_reachable_region(rows, summary, figure_path)
        summary["reachable_region_figure"] = str(figure_path)
    except Exception as exc:  # Analysis tables remain usable if a headless plot backend is unavailable.
        summary["reachable_region_figure_error"] = f"{type(exc).__name__}: {exc}"
    summary_path = args.output_dir / "e2_summary.json"
    with summary_path.open("w", encoding="utf-8") as handle:
        json.dump(summary, handle, ensure_ascii=False, indent=2)
    print(json.dumps({"comparison": str(csv_path), "summary": str(summary_path), **summary}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
