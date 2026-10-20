from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd


SCENARIOS = (
    "baseline",
    "outpatient_peak",
    "emergency_surge",
    "logistics_stress",
    "infection_control",
)
LAYOUTS = ("as_built", "M0", "M2")
COMPARISONS = (
    ("M0", "as_built"),
    ("M2", "as_built"),
    ("M2", "M0"),
)
METRICS: dict[str, dict[str, str]] = {
    "average_travel_time_min": {"label": "Average pure movement time", "unit": "min", "direction": "lower"},
    "average_wait_min": {"label": "Average capacity waiting time", "unit": "min", "direction": "lower"},
    "p95_wait_min": {"label": "P95 waiting time", "unit": "min", "direction": "lower"},
    "delivery_on_time_pct": {"label": "Delivery on-time rate", "unit": "%", "direction": "higher"},
    "emergency_average_total_min": {"label": "Emergency average total time", "unit": "min", "direction": "lower"},
    "waste_average_total_min": {"label": "Waste-stream average total time", "unit": "min", "direction": "lower"},
    "clean_dirty_edge_minute_conflicts": {"label": "Clean-dirty edge-minute conflicts", "unit": "edge-min", "direction": "lower"},
    "public_dirty_edge_minute_conflicts": {"label": "Public-waste-stream edge-minute conflicts", "unit": "edge-min", "direction": "lower"},
    "mean_active_edge_peak_utilization_pct": {"label": "Mean active-edge peak utilization", "unit": "%", "direction": "lower"},
    "total_edge_wait_min": {"label": "Network-wide cumulative edge waiting", "unit": "min", "direction": "lower"},
    "total_elevator_trips": {"label": "Elevator trip count", "unit": "trips", "direction": "neutral"},
}


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _exact_sign_test(values: np.ndarray) -> float | None:
    nonzero = values[np.abs(values) > 1e-12]
    n = int(len(nonzero))
    if n == 0:
        return None
    positives = int(np.sum(nonzero > 0))
    k = min(positives, n - positives)
    probability = 2.0 * sum(math.comb(n, index) for index in range(k + 1)) / (2**n)
    return min(1.0, float(probability))


def _bootstrap_mean_ci(
    values: np.ndarray,
    rng: np.random.Generator,
    *,
    samples: int,
) -> tuple[float, float]:
    if len(values) == 0:
        return (float("nan"), float("nan"))
    indices = rng.integers(0, len(values), size=(samples, len(values)))
    means = values[indices].mean(axis=1)
    low, high = np.percentile(means, [2.5, 97.5])
    return float(low), float(high)


def _holm_adjust(records: list[dict[str, Any]]) -> None:
    groups: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for record in records:
        groups.setdefault((record["comparison"], record["scenario_id"]), []).append(record)
    for group in groups.values():
        testable = [record for record in group if record["sign_test_p"] is not None]
        ordered = sorted(testable, key=lambda item: float(item["sign_test_p"]))
        running = 0.0
        count = len(ordered)
        for rank, record in enumerate(ordered):
            adjusted = min(1.0, float(record["sign_test_p"]) * (count - rank))
            running = max(running, adjusted)
            record["sign_test_p_holm"] = running
        for record in group:
            record.setdefault("sign_test_p_holm", None)


def _load_solution(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _layout_comparison(m0: dict[str, Any], m2: dict[str, Any], layout_path: Path) -> dict[str, Any]:
    layout = json.loads(layout_path.read_text(encoding="utf-8"))
    floor_of = {
        int(location[1:]): int(floor)
        for floor, floor_data in layout.get("floors", {}).items()
        for location in floor_data.get("locations", {})
    }
    m0_centers = {int(key): int(value) for key, value in m0.get("centers", {}).items()}
    m2_centers = {int(key): int(value) for key, value in m2.get("centers", {}).items()}
    common = sorted(set(m0_centers).intersection(m2_centers))
    moved = [function for function in common if m0_centers[function] != m2_centers[function]]
    changed_floor = [
        function
        for function in common
        if floor_of[m0_centers[function]] != floor_of[m2_centers[function]]
    ]
    return {
        "common_functions": len(common),
        "moved_function_count": len(moved),
        "moved_function_share": len(moved) / len(common) if common else None,
        "floor_change_count": len(changed_floor),
        "floor_change_share": len(changed_floor) / len(common) if common else None,
        "moved_functions": [f"D{value}" for value in moved],
        "floor_changed_functions": [f"D{value}" for value in changed_floor],
        "critical_centers": {
            "M0": {f"D{value}": m0_centers.get(value) for value in (1, 2, 16)},
            "M2": {f"D{value}": m2_centers.get(value) for value in (1, 2, 16)},
        },
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Research-grade audit of final fixed-port E8")
    parser.add_argument("--runs", type=Path, required=True)
    parser.add_argument("--t6", type=Path, required=True)
    parser.add_argument("--summary", type=Path, required=True)
    parser.add_argument("--m0", type=Path, required=True)
    parser.add_argument("--m2", type=Path, required=True)
    parser.add_argument("--layout", type=Path, default=Path("data/simulation/layout.json"))
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--bootstrap-samples", type=int, default=20000)
    parser.add_argument("--random-seed", type=int, default=20260905)
    args = parser.parse_args()

    runs = pd.read_csv(args.runs, encoding="utf-8-sig")
    t6 = pd.read_csv(args.t6, encoding="utf-8-sig")
    summary = json.loads(args.summary.read_text(encoding="utf-8"))
    m0 = _load_solution(args.m0)
    m2 = _load_solution(args.m2)

    observed = set(
        zip(runs["layout"].astype(str), runs["scenario_id"].astype(str), runs["seed"].astype(int))
    )
    expected = {
        (layout, scenario, seed)
        for layout in LAYOUTS
        for scenario in SCENARIOS
        for seed in range(1, 11)
    }
    if observed != expected or len(runs) != 150:
        raise ValueError(
            f"E8 grid mismatch: rows={len(runs)}, missing={len(expected-observed)}, unexpected={len(observed-expected)}"
        )
    if summary.get("complete_grid") is not True:
        raise ValueError("e8_summary.json does not certify a complete grid")
    if summary.get("external_port_audit", {}).get("valid") is not True:
        raise ValueError("e8_summary.json does not certify fixed external ports")

    rng = np.random.default_rng(args.random_seed)
    paired: list[dict[str, Any]] = []
    for scenario in SCENARIOS:
        scenario_rows = runs[runs["scenario_id"] == scenario]
        for candidate, reference in COMPARISONS:
            candidate_rows = scenario_rows[scenario_rows["layout"] == candidate].set_index("seed")
            reference_rows = scenario_rows[scenario_rows["layout"] == reference].set_index("seed")
            for metric, metadata in METRICS.items():
                candidate_values = candidate_rows.loc[range(1, 11), metric].to_numpy(dtype=float)
                reference_values = reference_rows.loc[range(1, 11), metric].to_numpy(dtype=float)
                raw_difference = candidate_values - reference_values
                if metadata["direction"] == "lower":
                    directional = reference_values - candidate_values
                elif metadata["direction"] == "higher":
                    directional = candidate_values - reference_values
                else:
                    directional = np.zeros_like(raw_difference)
                ci_low, ci_high = (
                    _bootstrap_mean_ci(directional, rng, samples=args.bootstrap_samples)
                    if metadata["direction"] != "neutral"
                    else (float("nan"), float("nan"))
                )
                reference_mean = float(reference_values.mean())
                relative = (
                    100.0 * float(directional.mean()) / abs(reference_mean)
                    if metadata["direction"] != "neutral" and abs(reference_mean) > 1e-12
                    else None
                )
                paired.append(
                    {
                        "comparison": f"{candidate}_vs_{reference}",
                        "candidate": candidate,
                        "reference": reference,
                        "scenario_id": scenario,
                        "metric": metric,
                        **metadata,
                        "n_pairs": 10,
                        "candidate_mean": float(candidate_values.mean()),
                        "reference_mean": reference_mean,
                        "raw_mean_difference_candidate_minus_reference": float(raw_difference.mean()),
                        "directional_improvement_absolute": (
                            float(directional.mean()) if metadata["direction"] != "neutral" else None
                        ),
                        "directional_improvement_pct": relative,
                        "bootstrap_95ci_low": (
                            ci_low if metadata["direction"] != "neutral" else None
                        ),
                        "bootstrap_95ci_high": (
                            ci_high if metadata["direction"] != "neutral" else None
                        ),
                        "favorable_seed_count": (
                            int(np.sum(directional > 1e-12))
                            if metadata["direction"] != "neutral"
                            else None
                        ),
                        "unfavorable_seed_count": (
                            int(np.sum(directional < -1e-12))
                            if metadata["direction"] != "neutral"
                            else None
                        ),
                        "tie_seed_count": (
                            int(np.sum(np.abs(directional) <= 1e-12))
                            if metadata["direction"] != "neutral"
                            else None
                        ),
                        "sign_test_p": (
                            _exact_sign_test(directional)
                            if metadata["direction"] != "neutral"
                            else None
                        ),
                    }
                )
    _holm_adjust(paired)

    t6_records = t6.replace({np.nan: None}).to_dict(orient="records")
    ceiling_censored = {
        "completion_rate_pct": bool((runs["completion_rate_pct"] == 100.0).all()),
        "peak_edge_utilization_pct": bool((runs["peak_edge_utilization_pct"] == 100.0).all()),
        "p95_active_edge_peak_utilization_pct": bool(
            (runs["p95_active_edge_peak_utilization_pct"] == 100.0).all()
        ),
    }
    m2_vs_as_built = [
        record
        for record in paired
        if record["comparison"] == "M2_vs_as_built"
        and record["metric"]
        in {
            "average_travel_time_min",
            "average_wait_min",
            "p95_wait_min",
            "delivery_on_time_pct",
            "emergency_average_total_min",
            "clean_dirty_edge_minute_conflicts",
            "public_dirty_edge_minute_conflicts",
            "total_edge_wait_min",
        }
    ]
    report = {
        "analysis": "final_E8_F_instance_fixed_ports",
        "source_files": {
            "e8_runs.csv": {"path": str(args.runs), "sha256": _sha256(args.runs)},
            "T6_simulation_validation.csv": {"path": str(args.t6), "sha256": _sha256(args.t6)},
            "e8_summary.json": {"path": str(args.summary), "sha256": _sha256(args.summary)},
            "M0_solution": {"path": str(args.m0), "sha256": _sha256(args.m0)},
            "M2_solution": {"path": str(args.m2), "sha256": _sha256(args.m2)},
        },
        "design_audit": {
            "run_count": len(runs),
            "layouts": list(LAYOUTS),
            "scenarios": list(SCENARIOS),
            "seeds": list(range(1, 11)),
            "paired_by_seed": True,
            "fixed_external_ports": True,
            "ceiling_censored_metrics": ceiling_censored,
        },
        "solver_provenance": {
            "M0": {
                "status": m0.get("status"),
                "objective": m0.get("objective"),
                "best_bound": m0.get("metadata", {}).get("backend_details", {}).get("best_bound"),
                "mip_gap": m0.get("mip_gap"),
                "runtime_s": m0.get("runtime_s"),
            },
            "M2": {
                "status": m2.get("status"),
                "objective": m2.get("objective"),
                "best_bound": m2.get("metadata", {}).get("backend_details", {}).get("best_bound"),
                "mip_gap": m2.get("mip_gap"),
                "runtime_s": m2.get("runtime_s"),
            },
        },
        "layout_comparison": _layout_comparison(m0, m2, args.layout),
        "metric_metadata": METRICS,
        "t6_records": t6_records,
        "paired_comparisons": paired,
        "m2_vs_as_built_key_comparisons": m2_vs_as_built,
        "method_note": (
            "Ten stochastic seeds are paired within each scenario. Confidence intervals are percentile "
            "bootstrap intervals for the mean directional paired difference (20,000 resamples by default). "
            "Exact two-sided sign-test p-values are exploratory and Holm-adjusted within each scenario/comparison."
        ),
        "interpretation_guardrails": [
            "M0 reached the time limit with a nonzero optimality gap and must be described as the best-known incumbent, not a proven optimum.",
            "Peak and P95 utilization are ceiling-censored by capacity reservation and cannot discriminate layouts in this experiment.",
            "The simulator is a model-external computational validation, not a calibration against observed patient-level hospital data.",
            "A favorable waiting/conflict result does not by itself establish superiority for emergency response time; report trade-offs explicitly.",
        ],
    }

    args.output_dir.mkdir(parents=True, exist_ok=True)
    json_path = args.output_dir / "final_e8_research_analysis.json"
    json_path.write_text(
        json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False), encoding="utf-8"
    )

    lines = [
        "# Final E8 fixed-port research audit",
        "",
        f"- Complete paired grid: {len(runs)} runs (3 layouts × 5 scenarios × 10 seeds).",
        "- External ports: fixed and identical in all reports.",
        f"- M0: {m0.get('status')}, objective={m0.get('objective')}, gap={float(m0.get('mip_gap', 0))*100:.2f}%.",
        f"- M2: {m2.get('status')}, objective={float(m2.get('objective')):.3f}, gap={float(m2.get('mip_gap', 0))*100:.2f}%.",
        "",
        "## M2 versus as-built (positive means favorable)",
        "",
        "| Scenario | Metric | Candidate | Reference | Improvement | 95% paired bootstrap CI | Favorable seeds |",
        "|---|---|---:|---:|---:|---:|---:|",
    ]
    for record in m2_vs_as_built:
        lines.append(
            "| {scenario_id} | {label} | {candidate_mean:.3f} | {reference_mean:.3f} | "
            "{directional_improvement_pct:.2f}% | [{bootstrap_95ci_low:.3f}, {bootstrap_95ci_high:.3f}] {unit} | "
            "{favorable_seed_count}/10 |".format(**record)
        )
    lines.extend(
        [
            "",
            "## Interpretation constraints",
            "",
            *[f"- {value}" for value in report["interpretation_guardrails"]],
            "",
        ]
    )
    (args.output_dir / "final_e8_research_summary.md").write_text(
        "\n".join(lines), encoding="utf-8"
    )
    print(json.dumps({"analysis": str(json_path), "runs": len(runs)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
