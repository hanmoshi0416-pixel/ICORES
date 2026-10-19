#!/usr/bin/env python3
"""Analyze E4 rho scan: Pareto frontier, price of separation, and knee point."""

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
    with path.open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]) if rows else [])
        writer.writeheader()
        writer.writerows(rows)


def _dominates(left: dict[str, Any], right: dict[str, Any], prefix: str) -> bool:
    left_values = (
        float(left[f"{prefix}weighted_efficiency"]),
        float(left[f"{prefix}exposure_hinge"]),
    )
    right_values = (
        float(right[f"{prefix}weighted_efficiency"]),
        float(right[f"{prefix}exposure_hinge"]),
    )
    return all(a <= b + 1e-9 for a, b in zip(left_values, right_values)) and any(
        a < b - 1e-9 for a, b in zip(left_values, right_values)
    )


def pareto_indices(rows: list[dict[str, Any]], prefix: str = "model_") -> list[int]:
    return [
        int(row["index"])
        for row in rows
        if not any(_dominates(other, row, prefix) for other in rows if other is not row)
    ]


def congestion_hinge(report: dict[str, Any]) -> float:
    total = 0.0
    for edge in report.get("edge_loads", {}).values():
        raw_load = sum(float(edge.get(flow_class, 0.0)) for flow_class in FLOW_CLASSES)
        excess = max(0.0, raw_load - float(edge.get("threshold", 0.0)))
        total += float(edge.get("hazard", 1.0)) * excess
    return float(total)


def primary_objective(report: dict[str, Any], rho: float, beta: float) -> tuple[float, float]:
    congestion = congestion_hinge(report)
    value = (
        float(report["weighted_efficiency"])
        + float(rho) * float(report["exposure_hinge"])
        + float(beta) * congestion
    )
    return float(value), congestion


def select_knee(
    rows: list[dict[str, Any]],
    frontier: Iterable[int],
    *,
    prefix: str = "model_",
) -> dict[str, Any] | None:
    """Select the largest normalized distance from the extreme-point chord."""

    by_index = {int(row["index"]): row for row in rows}
    ordered = sorted(
        (by_index[int(index)] for index in frontier),
        key=lambda row: (
            float(row[f"{prefix}weighted_efficiency"]),
            float(row[f"{prefix}exposure_hinge"]),
            float(row["rho"]),
        ),
    )
    unique: list[dict[str, Any]] = []
    for row in ordered:
        if not unique or not (
            math.isclose(
                float(row[f"{prefix}weighted_efficiency"]),
                float(unique[-1][f"{prefix}weighted_efficiency"]),
                rel_tol=1e-9,
                abs_tol=1e-9,
            )
            and math.isclose(
                float(row[f"{prefix}exposure_hinge"]),
                float(unique[-1][f"{prefix}exposure_hinge"]),
                rel_tol=1e-9,
                abs_tol=1e-9,
            )
        ):
            unique.append(row)
    if len(unique) < 3:
        return None

    efficiencies = [float(row[f"{prefix}weighted_efficiency"]) for row in unique]
    exposures = [float(row[f"{prefix}exposure_hinge"]) for row in unique]
    efficiency_span = max(efficiencies) - min(efficiencies)
    exposure_span = max(exposures) - min(exposures)
    if efficiency_span <= 1e-12 or exposure_span <= 1e-12:
        return None

    points = [
        (
            (float(row[f"{prefix}weighted_efficiency"]) - min(efficiencies)) / efficiency_span,
            (float(row[f"{prefix}exposure_hinge"]) - min(exposures)) / exposure_span,
        )
        for row in unique
    ]
    x1, y1 = points[0]
    x2, y2 = points[-1]
    denominator = math.hypot(y2 - y1, x2 - x1)
    if denominator <= 1e-12:
        return None
    candidates = []
    for row, (x, y) in zip(unique[1:-1], points[1:-1]):
        distance = abs((y2 - y1) * x - (x2 - x1) * y + x2 * y1 - y2 * x1) / denominator
        candidates.append((distance, -float(row["rho"]), row))
    distance, _tie_break, knee = max(candidates)
    if distance <= 1e-8:
        return None
    return {**knee, "normalized_chord_distance": float(distance)}


def save_pareto_figure(
    rows: list[dict[str, Any]],
    frontier_indices: list[int],
    knee: dict[str, Any] | None,
    path: Path,
    *,
    experiment: str = "E4",
) -> None:
    import matplotlib

    matplotlib.use("Agg", force=True)
    import matplotlib.pyplot as plt

    frontier = sorted(
        (row for row in rows if int(row["index"]) in set(frontier_indices)),
        key=lambda row: float(row["model_weighted_efficiency"]),
    )
    figure, axis = plt.subplots(figsize=(8.2, 5.6))
    axis.scatter(
        [float(row["model_weighted_efficiency"]) for row in rows],
        [float(row["model_exposure_hinge"]) for row in rows],
        c=[math.log10(1.0 + float(row["rho"])) for row in rows],
        cmap="viridis",
        s=65,
        label="rho scan",
    )
    if frontier:
        axis.plot(
            [float(row["model_weighted_efficiency"]) for row in frontier],
            [float(row["model_exposure_hinge"]) for row in frontier],
            color="black",
            linewidth=1.3,
            label="nondominated frontier",
        )
    for row in rows:
        axis.annotate(
            f"rho={float(row['rho']):g}",
            (float(row["model_weighted_efficiency"]), float(row["model_exposure_hinge"])),
            xytext=(4, 4),
            textcoords="offset points",
            fontsize=8,
        )
    if knee is not None:
        axis.scatter(
            [float(knee["model_weighted_efficiency"])],
            [float(knee["model_exposure_hinge"])],
            marker="*",
            s=220,
            color="red",
            edgecolor="black",
            linewidth=0.8,
            label=f"knee (rho={float(knee['rho']):g})",
            zorder=5,
        )
    axis.set_xlabel("Flow-specific travel efficiency cost (lower is better)")
    axis.set_ylabel("Clean-dirty exposure hinge (lower is better)")
    axis.set_title(f"{experiment}: price of clean-dirty separation")
    axis.grid(alpha=0.2)
    axis.legend(loc="best")
    figure.tight_layout()
    figure.savefig(path, dpi=220, bbox_inches="tight")
    plt.close(figure)


def save_price_figure(
    rows: list[dict[str, Any]],
    knee: dict[str, Any] | None,
    path: Path,
    *,
    experiment: str = "E4",
) -> None:
    import matplotlib

    matplotlib.use("Agg", force=True)
    import matplotlib.pyplot as plt

    ordered = sorted(rows, key=lambda row: float(row["rho"]))
    figure, axis = plt.subplots(figsize=(7.8, 5.4))
    axis.plot(
        [float(row["exposure_reduction_pct_vs_anchor"]) for row in ordered],
        [float(row["efficiency_cost_pct_vs_anchor"]) for row in ordered],
        marker="o",
        color="#7b2cbf",
        linewidth=1.7,
    )
    for row in ordered:
        axis.annotate(
            f"{float(row['rho']):g}",
            (float(row["exposure_reduction_pct_vs_anchor"]), float(row["efficiency_cost_pct_vs_anchor"])),
            xytext=(4, 4),
            textcoords="offset points",
            fontsize=8,
        )
    if knee is not None:
        axis.scatter(
            [float(knee["exposure_reduction_pct_vs_anchor"])],
            [float(knee["efficiency_cost_pct_vs_anchor"])],
            marker="*",
            s=220,
            color="red",
            edgecolor="black",
            zorder=5,
        )
    axis.set_xlabel("Exposure reduction versus canonical efficiency anchor (%)")
    axis.set_ylabel("Efficiency cost versus canonical efficiency anchor (%)")
    axis.set_title(f"{experiment}: price-of-separation curve")
    axis.grid(alpha=0.2)
    figure.tight_layout()
    figure.savefig(path, dpi=220, bbox_inches="tight")
    plt.close(figure)


def _load_solutions(
    directory: Path,
    grid: list[dict[str, Any]],
    *,
    experiment: str = "E4",
    expected_top_q: float | None = None,
) -> list[Any]:
    from mf_hflp.io import load_solution

    indexed: dict[int, Any] = {}
    for path in sorted(directory.glob("*.json")):
        solution = load_solution(path)
        if solution.metadata.get("experiment") != experiment:
            continue
        index = int(solution.metadata.get("experiment_index", -1))
        if index in indexed:
            raise ValueError(f"Duplicate {experiment} index {index}: {path}")
        indexed[index] = solution
    expected = set(range(len(grid)))
    if set(indexed) != expected:
        raise ValueError(
            f"{experiment} grid is incomplete; missing={sorted(expected - set(indexed))}, "
            f"unexpected={sorted(set(indexed) - expected)}"
        )
    solutions = [indexed[index] for index in range(len(grid))]
    for point, solution in zip(grid, solutions):
        observed = float(solution.metadata.get("experiment_point", {}).get("rho", math.nan))
        if not math.isclose(observed, float(point["rho"]), rel_tol=0.0, abs_tol=1e-12):
            raise ValueError(f"{experiment} index {point['index']} has rho={observed}, expected {point['rho']}")
        if solution.metadata.get("instance_id") != "R2":
            raise ValueError(f"{experiment} index {point['index']} is not an R2 solution")
        if expected_top_q is not None:
            observed_top_q = float(
                solution.metadata.get("top_q_filter", {}).get("q_percent", math.nan)
            )
            if not math.isclose(observed_top_q, float(expected_top_q), rel_tol=0.0, abs_tol=1e-12):
                raise ValueError(
                    f"{experiment} index {point['index']} has top_q={observed_top_q}, "
                    f"expected {expected_top_q}"
                )
    return solutions


def analyze(args: argparse.Namespace) -> tuple[list[dict[str, Any]], dict[str, Any], dict[str, Any]]:
    from mf_hflp.config import load_config
    from mf_hflp.evaluator import evaluate_layout
    from mf_hflp.experiments import rho_calibrated_grid, rho_grid
    from mf_hflp.flow_data import FlowMatrices
    from mf_hflp.io import load_hammerfest_instance
    from mf_hflp.multinetwork import NetworkArtifacts
    from mf_hflp.r_instance import RInstance, apply_r_instance_overrides

    config = load_config(args.config)
    experiment = str(args.experiment).upper()
    grid = rho_grid() if experiment == "E4" else rho_calibrated_grid()
    solutions = _load_solutions(
        args.solutions_dir,
        grid,
        experiment=experiment,
        expected_top_q=float(args.top_q),
    )
    r_instance = RInstance.load(args.r_instance)
    instance = load_hammerfest_instance(
        area_increase_pct=float(config["r_instance"]["area_increase_pct"]),
        apply_locks=False,
    )
    apply_r_instance_overrides(r_instance, instance)
    artifacts = NetworkArtifacts.load(args.network)
    full_matrices = FlowMatrices.load(args.flow_matrices)
    model_matrices = full_matrices.filtered_top_q(float(args.top_q))
    flow_weights = {key: float(config["flow_weights"][key]) for key in FLOW_CLASSES}
    clean_weights = {key: float(config["clean_load_weights"][key]) for key in ("P", "S", "M")}
    dirty_weight = float(config["dirty_load_weight"])
    exposure_window = float(config["exposure_window_min"])
    beta = float(config["beta"] if args.beta is None else args.beta)

    model_reports: list[dict[str, Any]] = []
    full_reports: list[dict[str, Any]] = []
    rows: list[dict[str, Any]] = []
    consistency_violations: list[int] = []
    for point, solution in zip(grid, solutions):
        evaluation_arguments = {
            "artifacts": artifacts,
            "inst": instance,
            "flow_weights": flow_weights,
            "clean_load_weights": clean_weights,
            "dirty_load_weight": dirty_weight,
            "exposure_window_min": exposure_window,
        }
        model_report = evaluate_layout(solution, flow_matrices=model_matrices, **evaluation_arguments)
        full_report = evaluate_layout(solution, flow_matrices=full_matrices, **evaluation_arguments)
        model_reports.append(model_report)
        full_reports.append(full_report)
        rho = float(point["rho"])
        recomputed, congestion = primary_objective(model_report, rho, beta)
        reported = None if solution.objective is None else float(solution.objective)
        mip_gap = None if solution.mip_gap is None else float(solution.mip_gap)
        relative_tolerance = max(float(args.objective_tolerance), mip_gap or 0.0)
        tolerance = relative_tolerance * max(1.0, abs(recomputed), abs(reported or 0.0))
        consistent = reported is not None and abs(recomputed - reported) <= tolerance
        if not consistent:
            consistency_violations.append(int(point["index"]))
        rows.append(
            {
                "index": int(point["index"]),
                "rho": rho,
                "label": point["label"],
                "status": solution.status,
                "mip_gap": mip_gap,
                "runtime_s": float(solution.runtime_s),
                "functions_solved": len(solution.centers),
                "reported_objective": reported,
                "objective_recomputed": recomputed,
                "reported_minus_recomputed": None if reported is None else reported - recomputed,
                "objective_consistent": consistent,
                "model_weighted_efficiency": float(model_report["weighted_efficiency"]),
                "model_exposure_hinge": float(model_report["exposure_hinge"]),
                "model_congestion_hinge": congestion,
                "model_CDX": float(model_report["CDX"]),
                "model_congestion_index": float(model_report["congestion_index"]),
                "full_weighted_efficiency": float(full_report["weighted_efficiency"]),
                "full_exposure_hinge": float(full_report["exposure_hinge"]),
                "full_CDX": float(full_report["CDX"]),
                "full_congestion_index": float(full_report["congestion_index"]),
                "unique_layout_id": "|".join(
                    f"{function}:{location}" for function, location in sorted(solution.centers.items())
                ),
            }
        )

    unpenalized = rows[0]
    minimum_efficiency = min(float(row["model_weighted_efficiency"]) for row in rows)
    efficiency_anchor_tolerance = float(args.objective_tolerance) * max(1.0, abs(minimum_efficiency))
    efficiency_equivalent = [
        row
        for row in rows
        if float(row["model_weighted_efficiency"]) <= minimum_efficiency + efficiency_anchor_tolerance
    ]
    baseline = min(
        efficiency_equivalent,
        key=lambda row: (float(row["model_exposure_hinge"]), float(row["rho"])),
    )
    baseline_efficiency = float(baseline["model_weighted_efficiency"])
    baseline_exposure = float(baseline["model_exposure_hinge"])
    previous: dict[str, Any] | None = None
    for row in rows:
        efficiency_cost = float(row["model_weighted_efficiency"]) - baseline_efficiency
        exposure_reduction = baseline_exposure - float(row["model_exposure_hinge"])
        row["efficiency_cost_vs_anchor"] = efficiency_cost
        row["efficiency_cost_pct_vs_anchor"] = 100.0 * efficiency_cost / max(abs(baseline_efficiency), 1e-12)
        row["exposure_reduction_vs_anchor"] = exposure_reduction
        row["exposure_reduction_pct_vs_anchor"] = 100.0 * exposure_reduction / max(abs(baseline_exposure), 1e-12)
        if previous is None:
            row["marginal_efficiency_cost_per_exposure_reduction"] = None
        else:
            marginal_cost = float(row["model_weighted_efficiency"]) - float(previous["model_weighted_efficiency"])
            marginal_reduction = float(previous["model_exposure_hinge"]) - float(row["model_exposure_hinge"])
            row["marginal_efficiency_cost_per_exposure_reduction"] = (
                marginal_cost / marginal_reduction if marginal_reduction > 1e-12 else None
            )
        previous = row

    model_frontier = pareto_indices(rows, "model_")
    full_frontier = pareto_indices(rows, "full_")
    knee = select_knee(rows, model_frontier, prefix="model_")
    all_have_solutions = all(row["functions_solved"] == len(r_instance.functions) for row in rows)
    all_optimal = all(row["status"] == "Optimal" for row in rows)
    exposure_response = max(float(row["exposure_reduction_vs_anchor"]) for row in rows)
    unique_layout_count = len({row["unique_layout_id"] for row in rows})
    unique_metric_point_count = len(
        {
            (float(row["model_weighted_efficiency"]), float(row["model_exposure_hinge"]))
            for row in rows
        }
    )
    if consistency_violations:
        conclusion = "OBJECTIVE_AUDIT_FAILED"
    elif not all_have_solutions:
        conclusion = "INCOMPLETE_E4_GRID"
    elif not all_optimal:
        conclusion = "PARETO_FRONTIER_UNRESOLVED_DUE_TO_NONOPTIMAL_POINTS"
    elif exposure_response <= 1e-9:
        conclusion = "NO_EXPOSURE_RESPONSE_TO_RHO"
    elif len(model_frontier) < 2 or unique_layout_count < 2:
        conclusion = "NO_DISTINCT_PARETO_TRADEOFF"
    else:
        conclusion = "PARETO_TRADEOFF_IDENTIFIED"

    summary = {
        "experiment": experiment,
        "candidate_count": len(rows),
        "complete_grid": len(rows) == len(grid),
        "rho_values": [float(point["rho"]) for point in grid],
        "top_q_percent": float(args.top_q),
        "beta": beta,
        "objective_tolerance": float(args.objective_tolerance),
        "all_candidates_have_solutions": all_have_solutions,
        "all_candidates_optimal": all_optimal,
        "maximum_mip_gap": max((float(row["mip_gap"]) for row in rows if row["mip_gap"] is not None), default=None),
        "objective_consistency_violation_indices": consistency_violations,
        "unique_layout_count": unique_layout_count,
        "unique_metric_point_count": unique_metric_point_count,
        "model_metric_pareto_indices": model_frontier,
        "full_flow_metric_pareto_indices": full_frontier,
        "unpenalized_rho0_solution": {
            "weighted_efficiency": float(unpenalized["model_weighted_efficiency"]),
            "exposure_hinge": float(unpenalized["model_exposure_hinge"]),
            "is_model_metric_pareto": 0 in model_frontier,
        },
        "canonical_efficiency_anchor": {
            "index": int(baseline["index"]),
            "rho": float(baseline["rho"]),
            "weighted_efficiency": baseline_efficiency,
            "exposure_hinge": baseline_exposure,
            "definition": "lowest exposure among scanned layouts within objective tolerance of minimum travel efficiency",
        },
        "maximum_exposure_reduction_pct": max(float(row["exposure_reduction_pct_vs_anchor"]) for row in rows),
        "maximum_efficiency_cost_pct": max(float(row["efficiency_cost_pct_vs_anchor"]) for row in rows),
        "knee_definition": "maximum normalized perpendicular distance from the Pareto extreme-point chord",
        "knee_point": None if knee is None else {
            key: knee[key]
            for key in (
                "index",
                "rho",
                "model_weighted_efficiency",
                "model_exposure_hinge",
                "efficiency_cost_pct_vs_anchor",
                "exposure_reduction_pct_vs_anchor",
                "normalized_chord_distance",
            )
        },
        "conclusion": conclusion,
    }
    payload = {"model_reports": model_reports, "full_flow_reports": full_reports, "points": rows}
    return rows, summary, payload


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--experiment", choices=("E4", "E4B"), default="E4")
    parser.add_argument("--solutions-dir", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--r-instance", type=Path, required=True)
    parser.add_argument("--network", type=Path, required=True)
    parser.add_argument("--flow-matrices", type=Path, required=True)
    parser.add_argument("--config", type=Path, default=None)
    parser.add_argument("--top-q", type=float, default=30.0)
    parser.add_argument("--beta", type=float, default=None)
    parser.add_argument("--objective-tolerance", type=float, default=1e-6)
    args = parser.parse_args()

    rows, summary, payload = analyze(args)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    output_prefix = str(args.experiment).lower()
    points_path = args.output_dir / f"{output_prefix}_points.csv"
    summary_path = args.output_dir / f"{output_prefix}_summary.json"
    evaluation_path = args.output_dir / "evaluation.json"
    pareto_figure = args.output_dir / f"{output_prefix}_pareto.png"
    price_figure = args.output_dir / f"{output_prefix}_price_of_separation.png"
    _write_csv(points_path, rows)
    with evaluation_path.open("w", encoding="utf-8") as handle:
        json.dump(payload, handle, ensure_ascii=False, indent=2)
    try:
        knee = select_knee(rows, summary["model_metric_pareto_indices"], prefix="model_")
        save_pareto_figure(
            rows,
            summary["model_metric_pareto_indices"],
            knee,
            pareto_figure,
            experiment=str(args.experiment).upper(),
        )
        save_price_figure(rows, knee, price_figure, experiment=str(args.experiment).upper())
        summary["pareto_figure"] = str(pareto_figure)
        summary["price_of_separation_figure"] = str(price_figure)
    except Exception as exc:
        summary["figure_error"] = f"{type(exc).__name__}: {exc}"
    with summary_path.open("w", encoding="utf-8") as handle:
        json.dump(summary, handle, ensure_ascii=False, indent=2)
    print(json.dumps({"points": str(points_path), "summary": str(summary_path), **summary}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
