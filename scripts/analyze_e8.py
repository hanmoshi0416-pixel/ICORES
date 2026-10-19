from __future__ import annotations

import argparse
import csv
import json
import math
from collections import Counter, defaultdict
from pathlib import Path
from statistics import mean, stdev
from typing import Any, Iterable


DEFAULT_LAYOUTS = ("as_built", "M0", "M1", "M2")
DEFAULT_SCENARIOS = (
    "baseline",
    "outpatient_peak",
    "emergency_surge",
    "logistics_stress",
    "infection_control",
)
CORE_METRICS: dict[str, str] = {
    "completion_rate_pct": "higher",
    "average_distance": "lower",
    "average_travel_time_min": "lower",
    "average_wait_min": "lower",
    "p95_wait_min": "lower",
    "average_operational_time_min": "lower",
    "average_total_time_min": "lower",
    "delivery_on_time_pct": "higher",
    "emergency_average_total_min": "lower",
    "waste_average_total_min": "lower",
    "clean_dirty_edge_minute_conflicts": "lower",
    "public_dirty_edge_minute_conflicts": "lower",
    "peak_edge_utilization_pct": "lower",
    "p95_active_edge_peak_utilization_pct": "lower",
    "peak_non_elevator_utilization_pct": "lower",
    "p95_non_elevator_utilization_pct": "lower",
    "total_edge_wait_min": "lower",
    "total_elevator_trips": "neutral",
}

METRIC_DEFINITIONS: dict[str, str] = {
    "average_travel_time_min": "pure edge-occupancy movement time; excludes capacity waiting and stop service",
    "average_wait_min": "sum of capacity-reservation delays over all traversed edges",
    "p95_wait_min": "95th percentile of per-flow capacity-reservation delay",
    "average_operational_time_min": "movement plus all capacity waiting; excludes stop service",
    "average_total_time_min": "request-to-completion elapsed time including movement, waiting, and stop service",
    "clean_dirty_edge_minute_conflicts": "edge-minute cells used by both clean/clinical and dirty/restricted policies",
    "peak_edge_utilization_pct": "maximum peak load/capacity among active edges; bounded at 100% by reservation",
}


def _write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    keys = list(rows[0]) if rows else []
    with path.open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=keys)
        if keys:
            writer.writeheader()
            writer.writerows(rows)


def _finite_number(value: Any) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    number = float(value)
    return number if math.isfinite(number) else None


def load_runs(input_dir: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for path in sorted(input_dir.glob("*.json")):
        with path.open(encoding="utf-8") as handle:
            report = json.load(handle)
        layout = str(report.get("model_name", ""))
        for raw in report.get("runs", []):
            elevator_trips = raw.get("elevator_trips", {})
            row: dict[str, Any] = {
                "layout": layout,
                "scenario_id": str(raw.get("scenario_id", "")),
                "seed": int(raw.get("seed", -1)),
                "source_file": path.name,
            }
            for key, value in raw.items():
                number = _finite_number(value)
                if number is not None:
                    row[key] = number
            if "total_elevator_trips" not in row and isinstance(elevator_trips, dict):
                row["total_elevator_trips"] = float(sum(float(value) for value in elevator_trips.values()))
            rows.append(row)
    return rows


def audit_external_port_reports(input_dir: Path) -> dict[str, Any]:
    """Verify that every E8 report used the same fixed physical entrances."""

    signatures: dict[str, dict[str, Any]] = {}
    missing: list[str] = []
    not_fixed: list[str] = []
    malformed: list[str] = []
    for path in sorted(input_dir.glob("*.json")):
        with path.open(encoding="utf-8") as handle:
            report = json.load(handle)
        audit = report.get("external_port_audit")
        if not isinstance(audit, dict):
            missing.append(path.name)
            continue
        if audit.get("fixed") is not True:
            not_fixed.append(path.name)
        signature = audit.get("signature")
        if not isinstance(signature, dict) or not isinstance(signature.get("ports"), dict):
            malformed.append(path.name)
            continue
        signatures[path.name] = signature

    reference_file = next(iter(signatures), None)
    reference_signature = signatures.get(reference_file)
    mismatched = [
        name
        for name, signature in signatures.items()
        if reference_signature is not None and signature != reference_signature
    ]
    report_count = len(list(input_dir.glob("*.json")))
    valid = bool(report_count) and not (missing or not_fixed or malformed or mismatched)
    return {
        "report_count": report_count,
        "audited_report_count": len(signatures),
        "reference_file": reference_file,
        "missing_audit": missing,
        "not_fixed": not_fixed,
        "malformed_signature": malformed,
        "signature_mismatches": mismatched,
        "signature": reference_signature,
        "valid": valid,
    }


def completeness_audit(
    rows: Iterable[dict[str, Any]],
    layouts: Iterable[str],
    scenarios: Iterable[str],
    seeds: Iterable[int],
) -> dict[str, Any]:
    expected = {
        (str(layout), str(scenario), int(seed))
        for layout in layouts
        for scenario in scenarios
        for seed in seeds
    }
    observed = [
        (str(row["layout"]), str(row["scenario_id"]), int(row["seed"]))
        for row in rows
    ]
    counts = Counter(observed)
    observed_set = set(observed)
    return {
        "expected_run_count": len(expected),
        "observed_run_count": len(observed),
        "complete_grid": observed_set == expected and all(value == 1 for value in counts.values()),
        "missing": [list(item) for item in sorted(expected - observed_set)],
        "unexpected": [list(item) for item in sorted(observed_set - expected)],
        "duplicates": [list(item) + [count] for item, count in sorted(counts.items()) if count > 1],
    }


def summarize_runs(
    rows: list[dict[str, Any]],
    metrics: dict[str, str] = CORE_METRICS,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    grouped: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        grouped[(str(row["layout"]), str(row["scenario_id"]))].append(row)

    means: dict[tuple[str, str, str], float] = {}
    long_rows: list[dict[str, Any]] = []
    for (layout, scenario), group in sorted(grouped.items()):
        for metric, direction in metrics.items():
            values = [float(row[metric]) for row in group if _finite_number(row.get(metric)) is not None]
            if not values:
                continue
            metric_mean = mean(values)
            means[(layout, scenario, metric)] = metric_mean
            long_rows.append(
                {
                    "layout": layout,
                    "scenario_id": scenario,
                    "metric": metric,
                    "direction": direction,
                    "n": len(values),
                    "mean": round(metric_mean, 6),
                    "sd": round(stdev(values), 6) if len(values) > 1 else 0.0,
                    "minimum": round(min(values), 6),
                    "maximum": round(max(values), 6),
                    "as_built_mean": None,
                    "improvement_pct_vs_as_built": None,
                }
            )

    for row in long_rows:
        base = means.get(("as_built", row["scenario_id"], row["metric"]))
        if base is None:
            continue
        row["as_built_mean"] = round(base, 6)
        if abs(base) <= 1e-12 or row["direction"] == "neutral":
            continue
        current = float(row["mean"])
        if row["direction"] == "higher":
            improvement = 100.0 * (current - base) / abs(base)
        else:
            improvement = 100.0 * (base - current) / abs(base)
        row["improvement_pct_vs_as_built"] = round(improvement, 6)

    wide_rows: list[dict[str, Any]] = []
    for (layout, scenario), group in sorted(grouped.items()):
        wide: dict[str, Any] = {"layout": layout, "scenario_id": scenario, "seed_count": len(group)}
        for metric in metrics:
            match = next(
                (
                    row
                    for row in long_rows
                    if row["layout"] == layout
                    and row["scenario_id"] == scenario
                    and row["metric"] == metric
                ),
                None,
            )
            if match is None:
                continue
            wide[f"{metric}_mean"] = match["mean"]
            wide[f"{metric}_sd"] = match["sd"]
            wide[f"{metric}_improvement_pct_vs_as_built"] = match["improvement_pct_vs_as_built"]
        wide_rows.append(wide)
    return long_rows, wide_rows


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate and summarize E8 simulation outputs")
    parser.add_argument("--input-dir", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--layouts", default=",".join(DEFAULT_LAYOUTS))
    parser.add_argument("--scenarios", default=",".join(DEFAULT_SCENARIOS))
    parser.add_argument("--seed-start", type=int, default=1)
    parser.add_argument("--seed-count", type=int, default=10)
    args = parser.parse_args()

    layouts = tuple(value.strip() for value in args.layouts.split(",") if value.strip())
    scenarios = tuple(value.strip() for value in args.scenarios.split(",") if value.strip())
    seeds = range(args.seed_start, args.seed_start + args.seed_count)
    rows = load_runs(args.input_dir)
    audit = completeness_audit(rows, layouts, scenarios, seeds)
    external_port_audit = audit_external_port_reports(args.input_dir)
    long_rows, wide_rows = summarize_runs(rows)

    args.output_dir.mkdir(parents=True, exist_ok=True)
    _write_csv(args.output_dir / "e8_runs.csv", rows)
    _write_csv(args.output_dir / "e8_summary_long.csv", long_rows)
    _write_csv(args.output_dir / "T6_simulation_validation.csv", wide_rows)
    payload = {
        **audit,
        "external_port_audit": external_port_audit,
        "layouts": list(layouts),
        "scenarios": list(scenarios),
        "seeds": list(seeds),
        "core_metrics": CORE_METRICS,
        "metric_definitions": METRIC_DEFINITIONS,
        "run_table": str(args.output_dir / "e8_runs.csv"),
        "long_summary": str(args.output_dir / "e8_summary_long.csv"),
        "t6_table": str(args.output_dir / "T6_simulation_validation.csv"),
    }
    (args.output_dir / "e8_summary.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 0 if audit["complete_grid"] and external_port_audit["valid"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
