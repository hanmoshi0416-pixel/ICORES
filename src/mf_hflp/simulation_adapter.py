from __future__ import annotations

from pathlib import Path
from statistics import mean
from typing import Any, Iterable

from .io import (
    centers_to_allocation,
    load_location_distance_matrix,
    load_simulation_data,
    write_json,
)
from .sim.network import HospitalNetwork
from .sim.scenarios import ScenarioGenerator
from .sim.simulation import SimulationEngine
from .types import LayoutSolution


def _percentile(values: list[float], fraction: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    index = min(len(ordered) - 1, max(0, int(len(ordered) * fraction + 0.999999) - 1))
    return float(ordered[index])


def edge_utilization_metrics(result: dict[str, Any]) -> dict[str, float | int]:
    """Return compact E8 channel metrics without retaining full flow traces.

    The simulator already computes per-edge peak utilisation for every run.
    E8 previously discarded those values unless ``include_flow_traces`` was
    enabled, making the channel-utilisation component of F7 unavailable.  This
    helper preserves only aggregate scalars, keeping all 200 E8 files small.
    """

    edge_stats = list(result.get("edge_stats", []))
    active_peaks = [float(item.get("max_utilization_pct", 0.0)) for item in edge_stats]
    non_elevator_peaks = [
        float(item.get("max_utilization_pct", 0.0))
        for item in edge_stats
        if item.get("category") != "elevator"
    ]
    elevator_trips = result.get("metrics", {}).get("elevator_trips", {})
    return {
        "active_edge_count": len(active_peaks),
        "peak_edge_utilization_pct": round(max(active_peaks, default=0.0), 2),
        "mean_active_edge_peak_utilization_pct": round(mean(active_peaks), 2) if active_peaks else 0.0,
        "p95_active_edge_peak_utilization_pct": round(_percentile(active_peaks, 0.95), 2),
        "peak_non_elevator_utilization_pct": round(max(non_elevator_peaks, default=0.0), 2),
        "p95_non_elevator_utilization_pct": round(_percentile(non_elevator_peaks, 0.95), 2),
        "total_edge_wait_min": round(sum(float(item.get("total_wait", 0.0)) for item in edge_stats), 2),
        "total_elevator_trips": int(sum(int(value) for value in elevator_trips.values())),
    }


def run_layout_simulation(
    allocation: dict[str, Any],
    *,
    scenario_ids: Iterable[str],
    seeds: Iterable[int],
    demand_scale: float = 1.0,
    include_flow_traces: bool = False,
    max_time: int = 1800,
    external_port_reference_allocation: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Run the existing 24-hour multi-agent simulator for a candidate layout.

    Metrics retain the original timing semantics: walking duration comes from
    edge distance divided by each agent's speed; elevator edges include their
    fixed travel/wait units; waiting is capacity-reservation delay.  Therefore
    neither time value is a hard-coded “one distance unit = one minute”.
    """

    data = load_simulation_data()
    location_distance_matrix = load_location_distance_matrix()
    generator = ScenarioGenerator(data["scenarios"])
    scenario_list = [str(value) for value in scenario_ids]
    seed_list = [int(value) for value in seeds]
    fixed_port_reference = external_port_reference_allocation or data["alloc_1"]
    rows: list[dict[str, Any]] = []
    traces: dict[str, Any] = {}
    external_port_signature: dict[str, Any] | None = None
    for scenario_id in scenario_list:
        for seed in seed_list:
            network = HospitalNetwork(
                data["layout"],
                data["distance"],
                allocation,
                data["dataset_info"].get("functions", {}),
                float(data["dataset_info"].get("footprint", {}).get("elevator_wait_units", 2.0)),
                float(data["dataset_info"].get("footprint", {}).get("elevator_per_floor_units", 1.0)),
                external_port_reference_allocation=fixed_port_reference,
                location_distance_matrix=location_distance_matrix,
            )
            signature = network.external_port_signature()
            if external_port_signature is None:
                external_port_signature = signature
            elif signature != external_port_signature:
                raise RuntimeError("external-port signature changed within one simulation report")
            flows = generator.generate(scenario_id, seed, demand_scale)
            result = SimulationEngine(network, max_time=max_time).run(flows)
            row = {
                "scenario_id": scenario_id,
                "seed": seed,
                "demand_scale": demand_scale,
                **result["metrics"],
                **edge_utilization_metrics(result),
            }
            rows.append(row)
            if include_flow_traces:
                traces[f"{scenario_id}:seed{seed}"] = {
                    "flow_type_summary": result["flow_type_summary"],
                    "edge_stats": result["edge_stats"],
                    "flows": result["flows"],
                    "failures": result["failures"],
                }
    return {
        "scenario_ids": scenario_list,
        "seeds": seed_list,
        "demand_scale": demand_scale,
        "runs": rows,
        "traces": traces,
        "external_port_audit": {
            "fixed": True,
            "reference_allocation": "alloc_1",
            "signature": external_port_signature,
        },
    }


def run_solution_simulation(
    solution: LayoutSolution,
    *,
    scenario_ids: Iterable[str],
    seeds: Iterable[int],
    replace_functions: set[int] | None = None,
    demand_scale: float = 1.0,
    include_flow_traces: bool = False,
) -> dict[str, Any]:
    data = load_simulation_data()
    allocation = centers_to_allocation(
        solution,
        base_allocation=data["alloc_1"],
        replace_functions=replace_functions or set(solution.centers),
        location_to_floor={
            int(location[1:]): int(floor)
            for floor, floor_data in data["layout"].get("floors", {}).items()
            for location in floor_data.get("locations", {})
        },
    )
    report = run_layout_simulation(
        allocation,
        scenario_ids=scenario_ids,
        seeds=seeds,
        demand_scale=demand_scale,
        include_flow_traces=include_flow_traces,
    )
    report["layout"] = allocation
    report["model_name"] = solution.model_name
    return report


def export_simulation_report(path: str | Path, report: dict[str, Any]) -> Path:
    return write_json(path, report)


def flow_trace_index(report: dict[str, Any]) -> list[dict[str, Any]]:
    """Flatten traces for a UI/table that lets a user inspect one flow's route."""

    rows: list[dict[str, Any]] = []
    for run_id, detail in report.get("traces", {}).items():
        for flow in detail.get("flows", []):
            rows.append(
                {
                    "run": run_id,
                    "flow_id": flow["id"],
                    "flow_type": flow["flow_type"],
                    "status": flow["status"],
                    "requested_start_min": flow["requested_start"],
                    "completion_min": flow["completion_time"],
                    "movement_time_min": round(
                        flow["completion_time"] - flow["actual_start"] - flow["service_time"], 2
                    ),
                    "waiting_time_min": flow["waiting_time"],
                    "distance_units": flow["distance"],
                    "stops": " → ".join(flow.get("stops", [])),
                }
            )
    return rows
