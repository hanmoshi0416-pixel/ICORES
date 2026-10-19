"""Local interactive service for final full-instance MF-HFLP layouts."""
from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from .io import (
    centers_to_allocation,
    load_location_distance_matrix,
    load_simulation_data,
    load_solution,
)
from .sim.models import FLOW_COLORS, FLOW_NAMES_ZH
from .sim.network import ELEVATOR_POLICIES, HospitalNetwork, parse_node_id
from .sim.scenarios import ScenarioGenerator
from .sim.simulation import SimulationEngine


PORT_NAMES_ZH = {
    "MAIN_ENTRANCE": "主入口",
    "EMERGENCY_ENTRANCE": "急诊入口",
    "STAFF_ENTRANCE": "员工入口",
    "SERVICE_ENTRANCE": "后勤入口",
    "WASTE_EXIT": "污物出口",
    "PHARMACY": "药房服务点",
    "BLOOD_BANK": "血库服务点",
    "MORGUE": "太平间服务点",
}


def resolve_solution_pair(
    project_root: str | Path,
    *,
    solution_dir: str | Path | None = None,
    explicit: dict[str, str | Path] | None = None,
) -> dict[str, Path]:
    """Resolve one internally consistent M0/M2 pair for visualization.

    A completed polished manual-neighbor run is preferred.  A directory is
    eligible only when both models exist, preventing a mixed old/new graph in
    the same visualization session.
    """

    root = Path(project_root).resolve()
    supplied = {key: Path(value).resolve() for key, value in (explicit or {}).items()}
    env_paths = {
        "M0": os.environ.get("MF_HFLP_M0_SOLUTION"),
        "M2": os.environ.get("MF_HFLP_M2_SOLUTION"),
    }
    for key, value in env_paths.items():
        if value and key not in supplied:
            supplied[key] = Path(value).resolve()
    if supplied:
        missing = [key for key in ("M0", "M2") if key not in supplied]
        if missing:
            raise ValueError(f"Explicit visualization solution pair is incomplete: {missing}")
        for key, path in supplied.items():
            if not path.is_file():
                raise FileNotFoundError(f"{key} visualization solution not found: {path}")
        return supplied

    requested_dir = solution_dir or os.environ.get("MF_HFLP_STRICT_RUN_DIR")
    directories: list[Path]
    if requested_dir:
        directories = [Path(requested_dir).resolve()]
    else:
        directories = sorted(
            (root / "outputs" / "solutions").glob("manual_neighbors_*/"),
            key=lambda path: path.name,
            reverse=True,
        )
    for directory in directories:
        pair = {
            "M0": directory / "M0_polished.json",
            "M2": directory / "M2_polished.json",
        }
        if all(path.is_file() for path in pair.values()):
            return pair
    if requested_dir:
        raise FileNotFoundError(
            f"No complete M0_polished.json/M2_polished.json pair in {directories[0]}"
        )
    return {
        "M0": root / "outputs" / "solutions" / "F_M0_memory_safe_wls_retry_from_M2.json",
        "M2": root / "outputs" / "solutions" / "F_M2_q10_rho10.json",
    }


class MFHFLPVisualizationService:
    """Run small local trace simulations for as-built, final M0 and final M2.

    This service uses the same simulation modules and fixed external-port
    reference as final E8.  Its output is intended for route inspection and
    animation; it does not replace the 150-run E8 statistical experiment.
    """

    def __init__(
        self,
        project_root: str | Path,
        *,
        solution_dir: str | Path | None = None,
        solution_paths: dict[str, str | Path] | None = None,
    ) -> None:
        self.root = Path(project_root).resolve()
        self.data = load_simulation_data()
        self.location_distance_matrix = load_location_distance_matrix(
            self.root / "data" / "base" / "distance_matrix_88x88.csv"
        )
        self.function_info = self.data["dataset_info"].get("functions", {})
        self.generator = ScenarioGenerator(self.data["scenarios"])
        self._location_to_floor = {
            int(location[1:]): int(floor)
            for floor, floor_data in self.data["layout"].get("floors", {}).items()
            for location in floor_data.get("locations", {})
        }
        self.allocations: dict[str, dict[str, Any]] = {"as_built": self.data["alloc_1"]}
        self.layout_meta: dict[str, dict[str, Any]] = {
            "as_built": {
                "id": "as_built",
                "name": "现状布局（as-built）",
                "description": "最终 E8 的现实参照布局；五个建筑外部入口的固定坐标来源。",
                "status": "Reference",
                "mip_gap": None,
            }
        }
        selected = resolve_solution_pair(
            self.root,
            solution_dir=solution_dir,
            explicit=solution_paths,
        )
        self._load_solution_layout(
            "M0",
            selected["M0"],
            "M0 单流基准（当前 154 边同源最佳可行解）",
        )
        self._load_solution_layout(
            "M2",
            selected["M2"],
            "M2 多流分化布局（当前 154 边同源解，q=10%，ρ=10）",
        )

    def _load_solution_layout(self, key: str, path: Path, description: str) -> None:
        if not path.is_file():
            return
        solution = load_solution(path)
        if len(solution.centers) != 57:
            raise ValueError(f"{path.name} is not a 57-function full-instance solution")
        allocation = centers_to_allocation(
            solution,
            base_allocation=self.data["alloc_1"],
            replace_functions=set(solution.centers),
            location_to_floor=self._location_to_floor,
        )
        self.allocations[key] = allocation
        gap_text = ""
        if solution.mip_gap is not None:
            gap_text = f"；MIP gap={100.0 * float(solution.mip_gap):.2f}%"
        self.layout_meta[key] = {
            "id": key,
            "name": description,
            "description": f"求解状态={solution.status}{gap_text}",
            "status": solution.status,
            "mip_gap": solution.mip_gap,
            "objective": solution.objective,
            "source": str(path),
            "allocation_polished": bool(
                solution.metadata.get("allocation_polishing", {}).get("valid", False)
            ),
            "neighbor_graph": solution.metadata.get("neighborhood", {}),
        }

    def _network(self, layout_id: str) -> HospitalNetwork:
        if layout_id not in self.allocations:
            raise ValueError(f"未知布局: {layout_id}")
        footprint = self.data["dataset_info"].get("footprint", {})
        return HospitalNetwork(
            self.data["layout"],
            self.data["distance"],
            self.allocations[layout_id],
            self.function_info,
            float(footprint.get("elevator_wait_units", 2.0)),
            float(footprint.get("elevator_per_floor_units", 1.0)),
            external_port_reference_allocation=self.data["alloc_1"],
            location_distance_matrix=self.location_distance_matrix,
        )

    def bootstrap(self) -> dict[str, Any]:
        default_layout = "M2" if "M2" in self.allocations else "as_built"
        network = self._network(default_layout)
        stats = network.stats()
        return {
            "project": {
                "name": "MF-HFLP 多流医院动态验证平台",
                "version": "1.1.0",
                "purpose": "最终 F 实例布局的代表性轨迹演示与个体任务审计",
            },
            "network": {
                "nodes": stats.node_count,
                "edges": stats.edge_count,
                "floors": stats.floors,
                "departments": stats.departments,
            },
            "layout": network.simplified_layout(),
            "default_layout": default_layout,
            "layouts": list(self.layout_meta.values()),
            "scenarios": self.data["scenarios"].get("scenarios", []),
            "flow_types": [
                {"id": key, "name": FLOW_NAMES_ZH[key], "color": FLOW_COLORS[key]}
                for key in FLOW_NAMES_ZH
            ],
            "functions": self.function_info,
            "elevators": [
                {"id": key, "policies": sorted(value)}
                for key, value in ELEVATOR_POLICIES.items()
            ],
        }

    def simulate(self, request: dict[str, Any]) -> dict[str, Any]:
        layout_id = str(request.get("layout_id", "M2"))
        scenario_id = str(request.get("scenario_id", "baseline"))
        seed = int(request.get("seed", 1))
        scale = float(request.get("demand_scale", 1.0))
        if layout_id not in self.allocations:
            raise ValueError(f"未知布局: {layout_id}")
        scenario_ids = {
            str(item.get("id")) for item in self.data["scenarios"].get("scenarios", [])
        }
        if scenario_id not in scenario_ids:
            raise ValueError(f"未知场景: {scenario_id}")
        if not 1 <= seed <= 2_147_483_647:
            raise ValueError("随机种子必须是正整数")
        if not 0.05 <= scale <= 1.5:
            raise ValueError("动态演示需求规模必须位于 5%..150%")

        network = self._network(layout_id)
        flows = self.generator.generate(scenario_id, seed, scale)
        result = SimulationEngine(network, max_time=1800).run(flows)
        for flow in result.get("flows", []):
            self._enrich_flow(flow, network)
        result.update(
            {
                "request": {
                    "layout_id": layout_id,
                    "scenario_id": scenario_id,
                    "seed": seed,
                    "demand_scale": scale,
                },
                "layout_meta": self.layout_meta[layout_id],
                "layout": network.simplified_layout(),
                "network": {
                    "nodes": len(network.nodes),
                    "edges": len(network.edges),
                },
                "flow_colors": FLOW_COLORS,
                "flow_names": FLOW_NAMES_ZH,
                "external_port_audit": {
                    "fixed": True,
                    "reference_layout": "as_built",
                    "signature": network.external_port_signature(),
                },
                "timing_definitions": {
                    "movement_time_min": "所有实际占用通道/电梯边的时长之和",
                    "waiting_time_min": "因通道或电梯容量预约产生的延迟之和",
                    "service_time_min": "各任务停靠点办理、检查、装卸或处置时间之和",
                    "operational_time_min": "移动时间 + 等待时间",
                    "total_time_min": "从请求时刻到完成时刻，含移动、等待和停靠服务",
                },
            }
        )
        return result

    def _enrich_flow(self, flow: dict[str, Any], network: HospitalNetwork) -> None:
        segments = flow.get("segments", [])
        movement = sum(
            max(0.0, float(segment.get("t1", 0.0)) - float(segment.get("t0", 0.0)))
            for segment in segments
        )
        requested = float(flow.get("requested_start", 0.0))
        completion = float(flow.get("completion_time", requested))
        service = float(flow.get("service_time", 0.0))
        wait = float(flow.get("waiting_time", 0.0))
        flow["movement_time_min"] = round(movement, 2)
        flow["waiting_time_min"] = round(wait, 2)
        flow["operational_time_min"] = round(movement + wait, 2)
        flow["total_time_min"] = round(completion - requested, 2)
        flow["service_time_min"] = round(service, 2)
        flow["stop_details"] = [self._describe_stop(stop, network) for stop in flow.get("stops", [])]

        traversed: list[dict[str, Any]] = []
        seen_locations: set[str] = set()
        for node_identifier in flow.get("nodes", []):
            try:
                floor, kind, name = parse_node_id(str(node_identifier))
            except ValueError:
                continue
            if kind != "LOC" or node_identifier in seen_locations:
                continue
            seen_locations.add(str(node_identifier))
            node = network.nodes.get(str(node_identifier))
            traversed.append(
                {
                    "node": str(node_identifier),
                    "floor": floor,
                    "location": name,
                    "occupants": node.label if node is not None else name,
                }
            )
        flow["traversed_locations"] = traversed
        flow["elevators_used"] = list(
            dict.fromkeys(
                str(segment["elevator"])
                for segment in segments
                if segment.get("category") == "elevator" and segment.get("elevator")
            )
        )

    def _describe_stop(self, stop: str, network: HospitalNetwork) -> dict[str, Any]:
        stop = str(stop)
        node_identifier = network.resolve_stop(stop)
        if node_identifier and node_identifier in network.nodes:
            node = network.nodes[node_identifier]
            location = node.name if node.kind == "LOC" else network.port_anchor_nodes.get(stop, "")
            if location and ":" in location:
                _, _, location = parse_node_id(location)
            floor = int(node.floor)
        else:
            location = ""
            floor = None
        info = self.function_info.get(stop, {})
        return {
            "id": stop,
            "name": PORT_NAMES_ZH.get(stop, str(info.get("name", stop))),
            "floor": floor,
            "location": location,
            "node": node_identifier,
        }
