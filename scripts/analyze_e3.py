#!/usr/bin/env python3
"""Analyze the E3 flow-composition scan and identify auditable layout transitions."""

from __future__ import annotations

import argparse
import csv
import json
import math
from pathlib import Path
from typing import Any, Iterable


FLOW_CLASSES = ("P", "S", "M", "W")


def _write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = list(rows[0]) if rows else []
    with path.open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def _scaled_tolerance(left: float, right: float, relative_tolerance: float) -> float:
    return float(relative_tolerance) * max(1.0, abs(float(left)), abs(float(right)))


def congestion_hinge_from_report(report: dict[str, Any]) -> float:
    """Reconstruct the exact optional congestion term used by the M2 solver."""

    total = 0.0
    for edge in report.get("edge_loads", {}).values():
        raw_load = sum(float(edge.get(flow_class, 0.0)) for flow_class in FLOW_CLASSES)
        excess = max(0.0, raw_load - float(edge.get("threshold", 0.0)))
        total += float(edge.get("hazard", 1.0)) * excess
    return float(total)


def primary_objective_from_report(
    report: dict[str, Any],
    *,
    rho: float,
    beta: float,
) -> tuple[float, float]:
    """Return the exact M2 primary objective and its congestion component."""

    congestion_hinge = congestion_hinge_from_report(report)
    objective = (
        float(report["weighted_efficiency"])
        + float(rho) * float(report["exposure_hinge"])
        + float(beta) * congestion_hinge
    )
    return float(objective), congestion_hinge


def layout_transition(
    previous_centers: dict[int, int],
    current_centers: dict[int, int],
    instance: Any,
) -> dict[str, Any]:
    """Compute the brief's adjacent-layout Delta, distance, and floor-change share."""

    common = sorted(set(previous_centers).intersection(current_centers))
    if not common:
        return {
            "common_functions": 0,
            "center_change_count": 0,
            "center_change_share": 0.0,
            "floor_change_count": 0,
            "floor_change_share": 0.0,
            "average_relocation_distance": 0.0,
        }
    center_changes = [previous_centers[f] != current_centers[f] for f in common]
    floor_changes = [
        instance.floor_of[previous_centers[f]] != instance.floor_of[current_centers[f]]
        for f in common
    ]
    distances = [
        float(instance.dist(previous_centers[f], current_centers[f]))
        for f in common
    ]
    return {
        "common_functions": len(common),
        "center_change_count": int(sum(center_changes)),
        "center_change_share": float(sum(center_changes) / len(common)),
        "floor_change_count": int(sum(floor_changes)),
        "floor_change_share": float(sum(floor_changes) / len(common)),
        "average_relocation_distance": float(sum(distances) / len(common)),
    }


def select_principal_transition(rows: Iterable[dict[str, Any]]) -> dict[str, Any] | None:
    """Choose lambda-star deterministically from transitions proven to be forced."""

    forced = [row for row in rows if row.get("classification") == "FORCED_TRANSITION"]
    if not forced:
        return None
    return max(
        forced,
        key=lambda row: (
            float(row["center_change_share"]),
            float(row["floor_change_share"]),
            float(row["average_relocation_distance"]),
            -float(row["lambda"]),
        ),
    )


def classify_transition(
    transition: dict[str, Any],
    *,
    current_status: str,
    previous_layout_regret: float,
    tolerance: float,
) -> str:
    """Separate genuine transitions from arbitrary switches within an optimal face."""

    changed = int(transition["center_change_count"]) > 0
    if current_status != "Optimal":
        return "UNRESOLVED_NONOPTIMAL"
    if previous_layout_regret < -tolerance:
        return "OBJECTIVE_INCONSISTENCY"
    if not changed:
        return "NO_LAYOUT_CHANGE" if previous_layout_regret <= tolerance else "OBJECTIVE_INCONSISTENCY"
    if previous_layout_regret > tolerance:
        return "FORCED_TRANSITION"
    return "OPTIMAL_FACE_SWITCH"


def save_threshold_figure(
    point_rows: list[dict[str, Any]],
    transition_rows: list[dict[str, Any]],
    summary: dict[str, Any],
    path: Path,
) -> None:
    import matplotlib

    matplotlib.use("Agg", force=True)
    import matplotlib.pyplot as plt

    lambdas = [float(row["lambda"]) for row in point_rows]
    objectives = [float(row["objective_recomputed"]) for row in point_rows]
    center_delta = [float(row["center_change_share"]) for row in transition_rows]
    floor_delta = [float(row["floor_change_share"]) for row in transition_rows]

    figure, axis_objective = plt.subplots(figsize=(9.0, 5.6))
    axis_structure = axis_objective.twinx()
    line = axis_objective.plot(
        lambdas,
        objectives,
        marker="o",
        color="#1f4e79",
        linewidth=1.8,
        label="M2 objective",
    )[0]
    bars = axis_structure.bar(
        [value - 0.008 for value in lambdas],
        center_delta,
        width=0.016,
        color="#e07a5f",
        alpha=0.62,
        label="Center-change share",
    )
    floor_line = axis_structure.plot(
        lambdas,
        floor_delta,
        marker="s",
        color="#3d9970",
        linewidth=1.4,
        label="Floor-change share",
    )[0]

    for row in transition_rows:
        if row.get("classification") == "FORCED_TRANSITION":
            axis_objective.axvline(float(row["lambda"]), color="#8b0000", alpha=0.25, linewidth=1.0)
    principal = summary.get("principal_lambda_star")
    if principal is not None:
        value = float(principal["lambda"])
        axis_objective.axvline(value, color="#8b0000", linestyle="--", linewidth=1.8)
        axis_objective.annotate(
            f"primary lambda*={value:.2f}",
            xy=(value, max(objectives)),
            xytext=(6, -10),
            textcoords="offset points",
            color="#8b0000",
            rotation=90,
            va="top",
        )

    axis_objective.set_xlabel("Flow-composition parameter lambda")
    axis_objective.set_ylabel("M2 primary objective (lower is better)", color="#1f4e79")
    axis_structure.set_ylabel("Adjacent layout change share", color="#7a3326")
    axis_structure.set_ylim(0.0, 1.05)
    axis_objective.set_xticks(lambdas)
    axis_objective.tick_params(axis="x", rotation=45)
    axis_objective.grid(axis="y", alpha=0.2)
    axis_objective.set_title("E3: flow composition and structural layout transitions")
    axis_objective.legend([line, bars, floor_line], [
        "M2 objective",
        "Center-change share",
        "Floor-change share",
    ], loc="best")
    figure.tight_layout()
    figure.savefig(path, dpi=220, bbox_inches="tight")
    plt.close(figure)


def _load_indexed_solutions(directory: Path, expected_count: int) -> list[Any]:
    from mf_hflp.io import load_solution

    indexed: dict[int, Any] = {}
    for path in sorted(directory.glob("*.json")):
        solution = load_solution(path)
        if solution.metadata.get("experiment") != "E3":
            continue
        index = int(solution.metadata.get("experiment_index", -1))
        if index in indexed:
            raise ValueError(f"Duplicate E3 index {index}: {path}")
        indexed[index] = solution
    expected = set(range(expected_count))
    if set(indexed) != expected:
        missing = sorted(expected.difference(indexed))
        unexpected = sorted(set(indexed).difference(expected))
        raise ValueError(f"E3 grid is incomplete; missing={missing}, unexpected={unexpected}")
    return [indexed[index] for index in range(expected_count)]


def analyze_scan(args: argparse.Namespace) -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, Any], dict[str, Any]]:
    from mf_hflp.config import load_config
    from mf_hflp.evaluator import evaluate_layout
    from mf_hflp.experiments import lambda_grid
    from mf_hflp.flow_data import FlowMatrices
    from mf_hflp.io import load_hammerfest_instance
    from mf_hflp.multinetwork import NetworkArtifacts
    from mf_hflp.r_instance import RInstance, apply_r_instance_overrides

    config = load_config(args.config)
    grid = lambda_grid(step=float(args.lambda_step))
    solutions = _load_indexed_solutions(args.solutions_dir, len(grid))
    for point, solution in zip(grid, solutions):
        metadata = solution.metadata
        observed_lambda = float(metadata.get("experiment_point", {}).get("lambda", math.nan))
        if not math.isclose(observed_lambda, float(point["lambda"]), rel_tol=0.0, abs_tol=1e-12):
            raise ValueError(
                f"E3 index {point['index']} has lambda={observed_lambda}, expected {point['lambda']}"
            )
        if metadata.get("instance_id") != "R2":
            raise ValueError(f"E3 index {point['index']} is not an R2 solution")
        preprocessing = metadata.get("flow_matrix_metadata", {}).get("composition_preprocessing", {})
        if preprocessing.get("mode") != "filter_each_endpoint_then_blend":
            raise ValueError(
                f"E3 index {point['index']} lacks symmetric endpoint-filtering metadata"
            )
    r_instance = RInstance.load(args.r_instance)
    instance = load_hammerfest_instance(
        area_increase_pct=float(config["r_instance"]["area_increase_pct"]),
        apply_locks=False,
    )
    apply_r_instance_overrides(r_instance, instance)
    artifacts = NetworkArtifacts.load(args.network)
    baseline = FlowMatrices.load(args.flow_matrices)
    alternative = FlowMatrices.load(args.alternative_flow_matrices)
    matrices_by_point = [
        baseline.composition_blend(
            alternative,
            float(point["lambda"]),
            top_q_percent=float(args.top_q),
        )
        for point in grid
    ]

    flow_weights = {key: float(config["flow_weights"][key]) for key in FLOW_CLASSES}
    clean_weights = {key: float(config["clean_load_weights"][key]) for key in ("P", "S", "M")}
    dirty_weight = float(config["dirty_load_weight"])
    exposure_window = float(config["exposure_window_min"])
    rho = float(config["rho"] if args.rho is None else args.rho)
    beta = float(config["beta"] if args.beta is None else args.beta)

    reports: list[dict[str, Any]] = []
    objective_matrix: list[list[float]] = []
    congestion_matrix: list[list[float]] = []
    for matrix in matrices_by_point:
        objective_row: list[float] = []
        congestion_row: list[float] = []
        for solution in solutions:
            report = evaluate_layout(
                solution,
                flow_matrices=matrix,
                artifacts=artifacts,
                inst=instance,
                flow_weights=flow_weights,
                clean_load_weights=clean_weights,
                dirty_load_weight=dirty_weight,
                exposure_window_min=exposure_window,
            )
            objective, congestion_hinge = primary_objective_from_report(report, rho=rho, beta=beta)
            objective_row.append(objective)
            congestion_row.append(congestion_hinge)
        objective_matrix.append(objective_row)
        congestion_matrix.append(congestion_row)

    point_rows: list[dict[str, Any]] = []
    consistency_violations: list[int] = []
    for index, (point, solution, matrix) in enumerate(zip(grid, solutions, matrices_by_point)):
        own_report = evaluate_layout(
            solution,
            flow_matrices=matrix,
            artifacts=artifacts,
            inst=instance,
            flow_weights=flow_weights,
            clean_load_weights=clean_weights,
            dirty_load_weight=dirty_weight,
            exposure_window_min=exposure_window,
        )
        reports.append(own_report)
        recomputed = objective_matrix[index][index]
        reported = None if solution.objective is None else float(solution.objective)
        mip_gap = None if solution.mip_gap is None else float(solution.mip_gap)
        relative_tolerance = max(float(args.objective_tolerance), mip_gap or 0.0)
        tolerance = _scaled_tolerance(recomputed, reported if reported is not None else recomputed, relative_tolerance)
        reported_delta = None if reported is None else recomputed - reported
        candidate_best = min(objective_matrix[index])
        candidate_best_index = objective_matrix[index].index(candidate_best)
        candidate_tolerance = _scaled_tolerance(recomputed, candidate_best, relative_tolerance)
        candidate_optimal_indices = [
            candidate_index
            for candidate_index, value in enumerate(objective_matrix[index])
            if abs(value - recomputed) <= candidate_tolerance
        ]
        reported_consistent = reported is not None and abs(float(reported_delta)) <= tolerance
        envelope_consistent = (
            solution.status != "Optimal" or candidate_best >= recomputed - candidate_tolerance
        )
        consistent = reported_consistent and envelope_consistent
        if not consistent:
            consistency_violations.append(index)
        flow_totals = matrix.totals()
        row = {
            "index": index,
            "lambda": float(point["lambda"]),
            "label": point["label"],
            "status": solution.status,
            "mip_gap": mip_gap,
            "runtime_s": float(solution.runtime_s),
            "functions_solved": len(solution.centers),
            "reported_objective": reported,
            "objective_recomputed": recomputed,
            "reported_minus_recomputed": None if reported_delta is None else -float(reported_delta),
            "objective_consistent": consistent,
            "candidate_envelope_best_objective": candidate_best,
            "candidate_envelope_best_index": candidate_best_index,
            "candidate_optimal_indices": ";".join(str(value) for value in candidate_optimal_indices),
            "weighted_efficiency": float(own_report["weighted_efficiency"]),
            "exposure_hinge": float(own_report["exposure_hinge"]),
            "congestion_hinge": congestion_matrix[index][index],
            "CDX": float(own_report["CDX"]),
            "congestion_index": float(own_report["congestion_index"]),
            "PT_P": float(own_report["PT"]["P"]),
            "PT_S": float(own_report["PT"]["S"]),
            "PT_M": float(own_report["PT"]["M"]),
            "PT_W": float(own_report["PT"]["W"]),
            "flow_total_P": float(flow_totals["P"]),
            "flow_total_S": float(flow_totals["S"]),
            "flow_total_M": float(flow_totals["M"]),
            "flow_total_W": float(flow_totals["W"]),
        }
        point_rows.append(row)

    transition_rows: list[dict[str, Any]] = []
    for index, point in enumerate(grid):
        if index == 0:
            transition_rows.append(
                {
                    "index": 0,
                    "lambda": float(point["lambda"]),
                    "previous_index": None,
                    "previous_lambda": None,
                    "classification": "ORIGIN",
                    "common_functions": len(solutions[0].centers),
                    "center_change_count": 0,
                    "center_change_share": 0.0,
                    "floor_change_count": 0,
                    "floor_change_share": 0.0,
                    "average_relocation_distance": 0.0,
                    "previous_layout_objective_at_lambda": None,
                    "current_layout_objective": objective_matrix[0][0],
                    "previous_layout_absolute_regret": None,
                    "previous_layout_relative_regret": None,
                    "previous_layout_remains_optimal": None,
                    "objective_slope_from_previous": None,
                }
            )
            continue
        transition = layout_transition(solutions[index - 1].centers, solutions[index].centers, instance)
        previous_objective = objective_matrix[index][index - 1]
        current_objective = objective_matrix[index][index]
        regret = previous_objective - current_objective
        mip_gap = point_rows[index]["mip_gap"]
        relative_tolerance = max(float(args.objective_tolerance), float(mip_gap or 0.0))
        tolerance = _scaled_tolerance(previous_objective, current_objective, relative_tolerance)
        classification = classify_transition(
            transition,
            current_status=str(point_rows[index]["status"]),
            previous_layout_regret=regret,
            tolerance=tolerance,
        )
        lambda_delta = float(point["lambda"]) - float(grid[index - 1]["lambda"])
        transition_rows.append(
            {
                "index": index,
                "lambda": float(point["lambda"]),
                "previous_index": index - 1,
                "previous_lambda": float(grid[index - 1]["lambda"]),
                "classification": classification,
                **transition,
                "previous_layout_objective_at_lambda": previous_objective,
                "current_layout_objective": current_objective,
                "previous_layout_absolute_regret": regret,
                "previous_layout_relative_regret": regret / max(1.0, abs(previous_objective), abs(current_objective)),
                "previous_layout_remains_optimal": (
                    point_rows[index]["status"] == "Optimal" and abs(regret) <= tolerance
                ),
                "objective_slope_from_previous": (
                    current_objective - objective_matrix[index - 1][index - 1]
                ) / lambda_delta,
            }
        )

    principal = select_principal_transition(transition_rows)
    forced = [row for row in transition_rows if row["classification"] == "FORCED_TRANSITION"]
    face_switches = [row for row in transition_rows if row["classification"] == "OPTIMAL_FACE_SWITCH"]
    unresolved = [row for row in transition_rows if row["classification"] == "UNRESOLVED_NONOPTIMAL"]
    transition_inconsistencies = [
        row for row in transition_rows if row["classification"] == "OBJECTIVE_INCONSISTENCY"
    ]
    all_have_solutions = all(row["functions_solved"] == len(r_instance.functions) for row in point_rows)
    all_optimal = all(row["status"] == "Optimal" for row in point_rows)
    if consistency_violations or transition_inconsistencies:
        conclusion = "OBJECTIVE_AUDIT_FAILED"
    elif not all_have_solutions:
        conclusion = "INCOMPLETE_E3_GRID"
    elif not all_optimal or unresolved:
        conclusion = "STRUCTURAL_THRESHOLD_UNRESOLVED_DUE_TO_NONOPTIMAL_POINTS"
    elif forced:
        conclusion = "FORCED_STRUCTURAL_THRESHOLD_DETECTED"
    elif face_switches:
        conclusion = "ONLY_OPTIMAL_FACE_SWITCHES_DETECTED"
    else:
        conclusion = "NO_STRUCTURAL_TRANSITION_ON_0P05_GRID"

    unique_layouts = {
        tuple(sorted((int(function), int(location)) for function, location in solution.centers.items()))
        for solution in solutions
    }
    summary = {
        "candidate_count": len(point_rows),
        "complete_grid": len(point_rows) == len(grid),
        "lambda_start": float(grid[0]["lambda"]),
        "lambda_end": float(grid[-1]["lambda"]),
        "lambda_step": float(args.lambda_step),
        "top_q_percent": float(args.top_q),
        "composition_definition": "F(lambda)=(1-lambda)*F_baseline_topq + lambda*F_infection_control_topq",
        "endpoint_filtering": "each endpoint filtered independently before blending",
        "rho": rho,
        "beta": beta,
        "objective_tolerance": float(args.objective_tolerance),
        "all_candidates_have_solutions": all_have_solutions,
        "all_candidates_optimal": all_optimal,
        "maximum_mip_gap": max((float(row["mip_gap"]) for row in point_rows if row["mip_gap"] is not None), default=None),
        "objective_consistency_violation_indices": sorted(set(consistency_violations)),
        "transition_objective_inconsistency_indices": [row["index"] for row in transition_inconsistencies],
        "unique_layout_count": len(unique_layouts),
        "layout_change_indices": [row["index"] for row in transition_rows if row["center_change_count"] > 0],
        "forced_transition_indices": [row["index"] for row in forced],
        "optimal_face_switch_indices": [row["index"] for row in face_switches],
        "unresolved_transition_indices": [row["index"] for row in unresolved],
        "principal_lambda_star": None if principal is None else {
            "index": int(principal["index"]),
            "lambda": float(principal["lambda"]),
            "center_change_share": float(principal["center_change_share"]),
            "floor_change_share": float(principal["floor_change_share"]),
            "average_relocation_distance": float(principal["average_relocation_distance"]),
            "previous_layout_relative_regret": float(principal["previous_layout_relative_regret"]),
        },
        "conclusion": conclusion,
    }
    evaluation_payload = {
        "reports": reports,
        "point_rows": point_rows,
        "transition_rows": transition_rows,
        "objective_matrix": objective_matrix,
    }
    return point_rows, transition_rows, summary, evaluation_payload


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--solutions-dir", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--r-instance", type=Path, required=True)
    parser.add_argument("--network", type=Path, required=True)
    parser.add_argument("--flow-matrices", type=Path, required=True)
    parser.add_argument("--alternative-flow-matrices", type=Path, required=True)
    parser.add_argument("--config", type=Path, default=None)
    parser.add_argument("--lambda-step", type=float, default=0.05)
    parser.add_argument("--top-q", type=float, default=30.0)
    parser.add_argument("--rho", type=float, default=None)
    parser.add_argument("--beta", type=float, default=None)
    parser.add_argument("--objective-tolerance", type=float, default=1e-6)
    args = parser.parse_args()

    point_rows, transition_rows, summary, evaluation_payload = analyze_scan(args)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    points_path = args.output_dir / "e3_points.csv"
    transitions_path = args.output_dir / "e3_transitions.csv"
    summary_path = args.output_dir / "e3_summary.json"
    evaluation_path = args.output_dir / "evaluation.json"
    figure_path = args.output_dir / "e3_threshold.png"
    _write_csv(points_path, point_rows)
    _write_csv(transitions_path, transition_rows)
    with evaluation_path.open("w", encoding="utf-8") as handle:
        json.dump(evaluation_payload, handle, ensure_ascii=False, indent=2)
    try:
        save_threshold_figure(point_rows, transition_rows, summary, figure_path)
        summary["threshold_figure"] = str(figure_path)
    except Exception as exc:
        summary["threshold_figure_error"] = f"{type(exc).__name__}: {exc}"
    with summary_path.open("w", encoding="utf-8") as handle:
        json.dump(summary, handle, ensure_ascii=False, indent=2)
    print(json.dumps({
        "points": str(points_path),
        "transitions": str(transitions_path),
        "summary": str(summary_path),
        **summary,
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
