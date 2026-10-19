from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

import numpy as np

from .flow_data import FlowMatrices
from .io import allocation_to_centers, load_simulation_data


@dataclass(slots=True)
class RInstance:
    """Small, auditable instance used for model and parameter scans.

    The full 57-function instance is deliberately reserved for the limited
    F-instance confirmation runs.  An R-instance keeps the facilities selected
    by a documented flow-based ranking, rather than by hand-picked examples.
    """

    instance_id: str
    functions: list[int]
    locations: list[int]
    floors: list[int]
    selection_score: dict[int, float]
    baseline_centers: dict[int, int]
    metadata: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["selection_score"] = {str(k): v for k, v in self.selection_score.items()}
        payload["baseline_centers"] = {str(k): v for k, v in self.baseline_centers.items()}
        return payload

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> "RInstance":
        return cls(
            instance_id=str(payload["instance_id"]),
            functions=[int(value) for value in payload["functions"]],
            locations=[int(value) for value in payload["locations"]],
            floors=[int(value) for value in payload["floors"]],
            selection_score={int(k): float(v) for k, v in payload["selection_score"].items()},
            baseline_centers={int(k): int(v) for k, v in payload.get("baseline_centers", {}).items()},
            metadata=dict(payload.get("metadata", {})),
        )

    def save(self, path: str | Path) -> Path:
        target = Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(self.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8")
        return target

    @classmethod
    def load(cls, path: str | Path) -> "RInstance":
        return cls.from_dict(json.loads(Path(path).read_text(encoding="utf-8")))


def build_r_instance(
    flow_matrices: FlowMatrices,
    *,
    floor_of: dict[int, int],
    floors: list[int] | tuple[int, ...] = (1, 2),
    target_functions: int = 22,
    min_functions: int = 20,
    max_functions: int = 25,
    max_locations: int = 32,
    location_area: dict[int, float] | None = None,
    function_area: dict[int, float] | None = None,
    area_buffer: float = 1.02,
    instance_id: str = "R1",
    allocation_id: str = "alloc_1",
) -> RInstance:
    """Create a 20–25-function, one/two-floor experimental instance.

    Ranking uses each function's incident volume over all four matrices.  A
    small baseline-location bonus makes the test clinically interpretable:
    highly connected functions already located on the selected floors are
    retained first, while high-flow functions elsewhere remain eligible.
    """

    if not min_functions <= target_functions <= max_functions:
        raise ValueError("target_functions must fall within [min_functions, max_functions]")
    valid_floors = sorted({int(value) for value in floors})
    floor_locations = sorted(location for location, floor in floor_of.items() if floor in valid_floors)
    if not floor_locations:
        raise ValueError(f"No locations found on floors {valid_floors}")

    simulation = load_simulation_data()
    if allocation_id not in simulation:
        raise KeyError(f"Unknown allocation: {allocation_id}")
    baseline_centers = allocation_to_centers(simulation[allocation_id])

    aggregate = sum(flow_matrices.matrices.values())
    incident = aggregate.sum(axis=0)
    max_incident = float(incident.max()) if float(incident.max()) > 0 else 1.0
    ranked: list[tuple[float, float, int]] = []
    scores: dict[int, float] = {}
    for function in range(1, 58):
        raw = float(incident[function - 1])
        baseline_bonus = 0.05 * max_incident if floor_of.get(baseline_centers.get(function, -1)) in valid_floors else 0.0
        score = raw + baseline_bonus
        scores[function] = score
        ranked.append((score, raw, function))
    ranked.sort(key=lambda item: (item[0], item[1], -item[2]), reverse=True)
    functions = sorted(item[2] for item in ranked[:target_functions])

    if max_locations < target_functions:
        raise ValueError("max_locations must be at least target_functions")
    baseline_locations = {
        location
        for function, location in baseline_centers.items()
        if function in functions and location in floor_locations
    }
    # The original no-lock formulation still preserves entrance-cover
    # constraints for D8/D26.  Retaining these locations keeps an R-instance
    # feasible regardless of whether those functions enter the top-flow set.
    required_cover_locations = {1, 6, 7, 8, 9}.intersection(floor_locations)
    mandatory_locations = baseline_locations | required_cover_locations
    if len(mandatory_locations) > max_locations:
        max_locations = len(mandatory_locations)
    area = location_area or {}
    candidates = sorted(
        (location for location in floor_locations if location not in mandatory_locations),
        key=lambda location: (float(area.get(location, 0.0)), -location),
        reverse=True,
    )
    locations = sorted(mandatory_locations | set(candidates[: max_locations - len(mandatory_locations)]))
    required_area = sum(float((function_area or {}).get(function, 0.0)) for function in functions) * area_buffer
    if location_area and required_area > 0:
        chosen = set(locations)
        for location in candidates[max(0, max_locations - len(mandatory_locations)) :]:
            if sum(float(location_area.get(item, 0.0)) for item in chosen) >= required_area:
                break
            chosen.add(location)
        locations = sorted(chosen)

    selected_area_note = {
        "location_count": len(locations),
        "floor_location_count_before_screening": len(floor_locations),
        "candidate_location_area": sum(float((location_area or {}).get(item, 0.0)) for item in locations),
        "required_function_area_with_buffer": required_area,
        "total_location_floor_area_is_checked_by_the_MILP": True,
    }
    return RInstance(
        instance_id=instance_id,
        functions=functions,
        locations=locations,
        floors=valid_floors,
        selection_score={function: scores[function] for function in functions},
        baseline_centers={function: baseline_centers[function] for function in functions if function in baseline_centers},
        metadata={
            "selection_method": "four-flow incident OD volume plus 5% selected-floor baseline bonus",
            "flow_totals": flow_matrices.totals(),
            "allocation_id": allocation_id,
            "target_functions": target_functions,
            "max_locations": max_locations,
            "area_buffer": area_buffer,
            "candidate_functions": 57,
            "selected_area_note": selected_area_note,
        },
    )


def build_compact_r_instance(
    source: RInstance,
    *,
    inst: Any,
    target_locations: int = 24,
    instance_id: str = "R2",
) -> RInstance:
    """Coarsen an R-instance into auditable same-floor location zones.

    Every zone is represented by an original location ID, so the existing
    distance and multi-flow path matrices remain valid. Area and node
    capacities are summed over zone members. Function selection is unchanged,
    preserving the P/S/M/W flow-coverage audit exactly.
    """

    source_locations = sorted(set(source.locations))
    if not source_locations:
        raise ValueError("Cannot compact an R-instance without locations")
    if target_locations < len(source.floors):
        raise ValueError("target_locations must leave at least one zone per floor")
    target_locations = min(int(target_locations), len(source_locations))
    source_set = set(source_locations)

    # Preserve as-built centers on the selected floors and entrance-cover
    # locations from the Chapter 5 data as explicit representatives.
    representatives = {
        location
        for location in source.baseline_centers.values()
        if location in source_set
    }
    representatives |= {1, 6, 7, 8, 9}.intersection(source_set)
    for floor in source.floors:
        floor_locations = [location for location in source_locations if inst.floor_of[location] == floor]
        if floor_locations and not any(inst.floor_of[location] == floor for location in representatives):
            representatives.add(max(floor_locations, key=lambda location: (float(inst.area_location[location]), -location)))

    actual_target = max(target_locations, len(representatives))
    while len(representatives) < actual_target:
        candidates = [location for location in source_locations if location not in representatives]

        def coverage_key(location: int) -> tuple[float, float, int]:
            same_floor = [
                representative
                for representative in representatives
                if inst.floor_of[representative] == inst.floor_of[location]
            ]
            nearest = min(float(inst.dist(location, representative)) for representative in same_floor)
            return nearest, float(inst.area_location[location]), -location

        representatives.add(max(candidates, key=coverage_key))

    zone_of: dict[int, int] = {}
    zone_members: dict[int, list[int]] = {representative: [] for representative in representatives}
    for location in source_locations:
        candidates = [
            representative
            for representative in representatives
            if inst.floor_of[representative] == inst.floor_of[location]
        ]
        representative = min(candidates, key=lambda item: (inst.dist(location, item), item))
        zone_of[location] = representative
        zone_members[representative].append(location)

    area_location = {
        representative: sum(float(inst.area_location[member]) for member in members)
        for representative, members in zone_members.items()
    }
    max_centers = {
        representative: sum(int(inst.max_centers[member]) for member in members)
        for representative, members in zone_members.items()
    }
    max_funcs_per_node = {
        representative: sum(int(inst.max_funcs_per_node[member]) for member in members)
        for representative, members in zone_members.items()
    }

    neighbors: dict[int, set[int]] = {representative: set() for representative in representatives}
    for location in source_locations:
        left = zone_of[location]
        for neighbor in inst.neighbors.get(location, []):
            if neighbor not in source_set:
                continue
            right = zone_of[neighbor]
            if left != right:
                neighbors[left].add(right)
                neighbors[right].add(left)
    for representative in representatives:
        if neighbors[representative]:
            continue
        same_floor = [
            item
            for item in representatives
            if item != representative and inst.floor_of[item] == inst.floor_of[representative]
        ]
        if same_floor:
            nearest = min(same_floor, key=lambda item: (inst.dist(representative, item), item))
            neighbors[representative].add(nearest)
            neighbors[nearest].add(representative)

    radii = [float(inst.dist(member, representative)) for member, representative in zone_of.items()]
    floor_zone_counts = {
        str(floor): sum(inst.floor_of[representative] == floor for representative in representatives)
        for floor in source.floors
    }
    window_locations = sorted(
        representative
        for representative, members in zone_members.items()
        if any(member in inst.window_locations for member in members)
    )
    metadata = json.loads(json.dumps(source.metadata))
    selected_area_note = dict(metadata.get("selected_area_note", {}))
    selected_area_note.update(
        {
            "location_count": len(representatives),
            "source_location_count": len(source_locations),
            "candidate_location_area": sum(area_location.values()),
            "representation": "same-floor aggregate zones",
        }
    )
    metadata.update(
        {
            "selection_method": f"{metadata.get('selection_method', 'flow ranking')}; deterministic same-floor zone coarsening",
            "parent_instance_id": source.instance_id,
            "max_locations": len(representatives),
            "selected_area_note": selected_area_note,
            "zone_aggregation": {
                "enabled": True,
                "requested_zone_count": int(target_locations),
                "actual_zone_count": len(representatives),
                "source_locations": source_locations,
                "zone_members": {str(key): value for key, value in sorted(zone_members.items())},
                "zone_of_location": {str(key): value for key, value in sorted(zone_of.items())},
                "area_location": {str(key): value for key, value in sorted(area_location.items())},
                "max_centers": {str(key): value for key, value in sorted(max_centers.items())},
                "max_funcs_per_node": {str(key): value for key, value in sorted(max_funcs_per_node.items())},
                "neighbors": {str(key): sorted(value) for key, value in sorted(neighbors.items())},
                "window_locations": window_locations,
                "floor_zone_counts": floor_zone_counts,
                "mean_member_to_representative_distance": sum(radii) / len(radii),
                "max_member_to_representative_distance": max(radii),
            },
            "original_baseline_centers": {str(key): value for key, value in source.baseline_centers.items()},
        }
    )
    mapped_baseline = {
        function: zone_of[location]
        for function, location in source.baseline_centers.items()
        if location in zone_of
    }
    return RInstance(
        instance_id=instance_id,
        functions=list(source.functions),
        locations=sorted(representatives),
        floors=list(source.floors),
        selection_score=dict(source.selection_score),
        baseline_centers=mapped_baseline,
        metadata=metadata,
    )


def apply_r_instance_overrides(instance: RInstance, inst: Any) -> Any:
    """Apply compact-zone area, capacity, and adjacency data to an instance."""

    aggregation = instance.metadata.get("zone_aggregation", {})
    if not aggregation.get("enabled"):
        return inst
    for key, value in aggregation.get("area_location", {}).items():
        inst.area_location[int(key)] = float(value)
    for key, value in aggregation.get("max_centers", {}).items():
        inst.max_centers[int(key)] = int(value)
    for key, value in aggregation.get("max_funcs_per_node", {}).items():
        inst.max_funcs_per_node[int(key)] = int(value)
    for key, value in aggregation.get("neighbors", {}).items():
        inst.neighbors[int(key)] = [int(item) for item in value]
    inst.window_locations = sorted(
        set(inst.window_locations) | {int(item) for item in aggregation.get("window_locations", [])}
    )
    return inst


def r_instance_flow_coverage(instance: RInstance, flow_matrices: FlowMatrices) -> dict[str, float]:
    """Report what share of each class's OD volume the R-instance retains."""

    selected = [function - 1 for function in instance.functions]
    report: dict[str, float] = {}
    for key, matrix in flow_matrices.matrices.items():
        total = float(np.triu(matrix, k=1).sum())
        retained = float(np.triu(matrix[np.ix_(selected, selected)], k=1).sum())
        report[key] = retained / total if total > 0 else 1.0
    return report
