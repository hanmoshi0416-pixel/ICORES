#!/usr/bin/env python3
"""Paired M0-versus-M2 analysis for the fixed-port E8 experiment."""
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

METRICS: dict[str, dict[str, str]] = {
    "completion_rate_pct": {"label_zh": "Completion rate", "unit": "%", "direction": "higher"},
    "average_distance": {"label_zh": "Average travel distance", "unit": "distance unit", "direction": "lower"},
    "average_travel_time_min": {"label_zh": "Average pure movement time", "unit": "min", "direction": "lower"},
    "average_wait_min": {"label_zh": "Average capacity waiting time", "unit": "min", "direction": "lower"},
    "p95_wait_min": {"label_zh": "P95 waiting time", "unit": "min", "direction": "lower"},
    "average_operational_time_min": {"label_zh": "Average operational time", "unit": "min", "direction": "lower"},
    "average_total_time_min": {"label_zh": "Average total time", "unit": "min", "direction": "lower"},
    "delivery_on_time_pct": {"label_zh": "Delivery on-time rate", "unit": "%", "direction": "higher"},
    "emergency_average_total_min": {"label_zh": "Emergency average total time", "unit": "min", "direction": "lower"},
    "waste_average_total_min": {"label_zh": "Waste-stream average total time", "unit": "min", "direction": "lower"},
    "clean_dirty_edge_minute_conflicts": {"label_zh": "Clean-dirty edge-minute conflicts", "unit": "edge-min", "direction": "lower"},
    "public_dirty_edge_minute_conflicts": {"label_zh": "Public-waste-stream edge-minute conflicts", "unit": "edge-min", "direction": "lower"},
    "peak_edge_utilization_pct": {"label_zh": "Network-wide peak edge utilization", "unit": "%", "direction": "lower"},
    "mean_active_edge_peak_utilization_pct": {"label_zh": "Mean active-edge peak utilization", "unit": "%", "direction": "lower"},
    "p95_active_edge_peak_utilization_pct": {"label_zh": "P95 active-edge peak utilization", "unit": "%", "direction": "lower"},
    "peak_non_elevator_utilization_pct": {"label_zh": "Peak non-elevator utilization", "unit": "%", "direction": "lower"},
    "p95_non_elevator_utilization_pct": {"label_zh": "P95 non-elevator utilization", "unit": "%", "direction": "lower"},
    "total_edge_wait_min": {"label_zh": "Network-wide cumulative edge waiting", "unit": "min", "direction": "lower"},
    "total_elevator_trips": {"label_zh": "Elevator trip count", "unit": "trips", "direction": "neutral"},
}

KEY_METRICS = (
    "average_distance",
    "average_travel_time_min",
    "average_wait_min",
    "p95_wait_min",
    "delivery_on_time_pct",
    "emergency_average_total_min",
    "waste_average_total_min",
    "clean_dirty_edge_minute_conflicts",
    "public_dirty_edge_minute_conflicts",
    "total_edge_wait_min",
)


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _exact_sign_test(values: np.ndarray) -> float | None:
    nonzero = values[np.abs(values) > 1e-12]
    count = int(len(nonzero))
    if count == 0:
        return None
    positives = int(np.sum(nonzero > 0))
    extreme = min(positives, count - positives)
    probability = 2.0 * sum(math.comb(count, index) for index in range(extreme + 1)) / (2**count)
    return min(1.0, float(probability))


def _bootstrap_mean_ci(
    values: np.ndarray,
    rng: np.random.Generator,
    samples: int,
) -> tuple[float, float]:
    indices = rng.integers(0, len(values), size=(samples, len(values)))
    sample_means = values[indices].mean(axis=1)
    low, high = np.percentile(sample_means, [2.5, 97.5])
    return float(low), float(high)


def _holm_adjust(records: list[dict[str, Any]]) -> None:
    for scenario in SCENARIOS:
        group = [
            record
            for record in records
            if record["scenario_id"] == scenario and record["sign_test_p"] is not None
        ]
        ordered = sorted(group, key=lambda item: float(item["sign_test_p"]))
        running = 0.0
        for rank, record in enumerate(ordered):
            adjusted = min(1.0, float(record["sign_test_p"]) * (len(ordered) - rank))
            running = max(running, adjusted)
            record["sign_test_p_holm"] = running
    for record in records:
        record.setdefault("sign_test_p_holm", None)


def _solution_provenance(path: Path) -> dict[str, Any]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    details = payload.get("metadata", {}).get("backend_details", {})
    return {
        "path": str(path),
        "sha256": _sha256(path),
        "status": payload.get("status"),
        "objective": payload.get("objective"),
        "best_bound": details.get("best_bound"),
        "mip_gap": payload.get("mip_gap"),
        "runtime_s": payload.get("runtime_s"),
        "assigned_functions": len(payload.get("centers", {})),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runs", type=Path, required=True)
    parser.add_argument("--summary", type=Path, required=True)
    parser.add_argument("--m0", type=Path, required=True)
    parser.add_argument("--m2", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--bootstrap-samples", type=int, default=20_000)
    parser.add_argument("--random-seed", type=int, default=20260910)
    args = parser.parse_args()

    runs = pd.read_csv(args.runs, encoding="utf-8-sig")
    summary = json.loads(args.summary.read_text(encoding="utf-8"))
    expected = {
        (layout, scenario, seed)
        for layout in ("M0", "M2")
        for scenario in SCENARIOS
        for seed in range(1, 11)
    }
    observed = set(
        zip(runs["layout"].astype(str), runs["scenario_id"].astype(str), runs["seed"].astype(int))
    )
    if len(runs) != 100 or observed != expected:
        raise ValueError(
            f"paired E8 grid mismatch: rows={len(runs)}, missing={len(expected-observed)}, "
            f"unexpected={len(observed-expected)}"
        )
    if summary.get("complete_grid") is not True:
        raise ValueError("e8_summary.json does not certify a complete grid")
    if summary.get("external_port_audit", {}).get("valid") is not True:
        raise ValueError("e8_summary.json does not certify fixed external ports")

    rng = np.random.default_rng(args.random_seed)
    records: list[dict[str, Any]] = []
    for scenario in SCENARIOS:
        subset = runs[runs["scenario_id"] == scenario]
        m0 = subset[subset["layout"] == "M0"].set_index("seed").loc[range(1, 11)]
        m2 = subset[subset["layout"] == "M2"].set_index("seed").loc[range(1, 11)]
        for metric, metadata in METRICS.items():
            m0_values = m0[metric].to_numpy(dtype=float)
            m2_values = m2[metric].to_numpy(dtype=float)
            raw_difference = m2_values - m0_values
            direction = metadata["direction"]
            if direction == "lower":
                directional = m0_values - m2_values
            elif direction == "higher":
                directional = m2_values - m0_values
            else:
                directional = None

            m0_mean = float(m0_values.mean())
            m2_mean = float(m2_values.mean())
            if directional is None:
                improvement_absolute = None
                improvement_pct = None
                ci_low = None
                ci_high = None
                favorable = None
                unfavorable = None
                ties = None
                sign_test = None
                effect = "neutral metric"
            else:
                improvement_absolute = float(directional.mean())
                improvement_pct = (
                    100.0 * improvement_absolute / abs(m0_mean) if abs(m0_mean) > 1e-12 else None
                )
                ci_low, ci_high = _bootstrap_mean_ci(
                    directional, rng, samples=args.bootstrap_samples
                )
                favorable = int(np.sum(directional > 1e-12))
                unfavorable = int(np.sum(directional < -1e-12))
                ties = int(np.sum(np.abs(directional) <= 1e-12))
                sign_test = _exact_sign_test(directional)
                if improvement_absolute > 1e-12:
                    effect = "benefit"
                elif improvement_absolute < -1e-12:
                    effect = "cost"
                else:
                    effect = "no change"

            records.append(
                {
                    "scenario_id": scenario,
                    "metric": metric,
                    **metadata,
                    "n_pairs": 10,
                    "M0_mean": m0_mean,
                    "M0_sd": float(m0_values.std(ddof=1)),
                    "M2_mean": m2_mean,
                    "M2_sd": float(m2_values.std(ddof=1)),
                    "M2_minus_M0": float(raw_difference.mean()),
                    "directional_improvement_absolute": improvement_absolute,
                    "directional_improvement_pct": improvement_pct,
                    "bootstrap_95ci_low": ci_low,
                    "bootstrap_95ci_high": ci_high,
                    "favorable_seed_count": favorable,
                    "unfavorable_seed_count": unfavorable,
                    "tie_seed_count": ties,
                    "sign_test_p": sign_test,
                    "effect": effect,
                }
            )

    _holm_adjust(records)
    all_metrics = pd.DataFrame(records)
    key_results = all_metrics[all_metrics["metric"].isin(KEY_METRICS)].copy()
    key_results["metric_order"] = key_results["metric"].map(
        {metric: index for index, metric in enumerate(KEY_METRICS)}
    )
    key_results["scenario_order"] = key_results["scenario_id"].map(
        {scenario: index for index, scenario in enumerate(SCENARIOS)}
    )
    key_results = key_results.sort_values(["scenario_order", "metric_order"]).drop(
        columns=["scenario_order", "metric_order"]
    )

    wide = key_results.pivot(
        index="scenario_id", columns="metric", values="directional_improvement_pct"
    ).reset_index()
    wide.columns.name = None
    wide = wide.set_index("scenario_id").loc[list(SCENARIOS)].reset_index()

    args.output_dir.mkdir(parents=True, exist_ok=True)
    all_path = args.output_dir / "E8_M0_vs_M2_paired_comparison.csv"
    key_path = args.output_dir / "E8_M0_vs_M2_key_results.csv"
    wide_path = args.output_dir / "E8_M0_vs_M2_scenario_summary.csv"
    all_metrics.to_csv(all_path, index=False, encoding="utf-8-sig", float_format="%.6f")
    key_results.to_csv(key_path, index=False, encoding="utf-8-sig", float_format="%.6f")
    wide.to_csv(wide_path, index=False, encoding="utf-8-sig", float_format="%.6f")

    report = {
        "analysis": "E8_M0_previous_vs_M2_current_fixed_ports",
        "design_audit": {
            "run_count": len(runs),
            "layouts": ["M0", "M2"],
            "scenarios": list(SCENARIOS),
            "seeds": list(range(1, 11)),
            "paired_by_seed": True,
            "complete_grid": True,
            "fixed_external_ports": True,
        },
        "source_files": {
            "e8_runs": {"path": str(args.runs), "sha256": _sha256(args.runs)},
            "e8_summary": {"path": str(args.summary), "sha256": _sha256(args.summary)},
            "M0_solution": _solution_provenance(args.m0),
            "M2_solution": _solution_provenance(args.m2),
        },
        "metric_metadata": METRICS,
        "key_metrics": list(KEY_METRICS),
        "paired_results": records,
        "method_note": (
            "Within each scenario, M0 and M2 use identical seeds 1-10. Positive directional "
            "improvement denotes a favorable M2 change. Confidence intervals are percentile "
            "bootstrap intervals for the mean paired directional difference."
        ),
        "interpretation_guardrails": [
            "M0 is a TimeLimit best-known incumbent with a nonzero optimality gap, not a proven optimum.",
            "A 100% completion rate or capacity-capped 100% peak utilization is ceiling-censored and cannot discriminate layouts.",
            "Simulation results are computational validation under the stated demand model, not calibration against observed patient-level hospital data.",
        ],
        "outputs": {
            "all_metrics": str(all_path),
            "key_results": str(key_path),
            "scenario_summary": str(wide_path),
        },
    }
    json_path = args.output_dir / "E8_M0_vs_M2_paired_analysis.json"
    json_path.write_text(
        json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False), encoding="utf-8"
    )
    print(
        json.dumps(
            {
                "runs": len(runs),
                "all_metric_rows": len(all_metrics),
                "key_metric_rows": len(key_results),
                "analysis": str(json_path),
            },
            ensure_ascii=False,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
