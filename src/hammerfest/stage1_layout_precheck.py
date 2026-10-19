"""Fast structural checks between Stage 1 floor assignment and Stage 2.

The checks are deliberately necessary rather than sufficient.  They reject
assignments that cannot possibly satisfy Stage 2's node-capacity, neighborhood,
window and maximum-spread rules, without building the much larger proximity
objective used by the full Stage 2 MILP.
"""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import asdict, dataclass, field
from typing import Any

from .data import Instance


_TOLERANCE = 1e-9


@dataclass
class FunctionNodeCheck:
    function: int
    area_m2: float
    floor_capacity_fraction: float
    large_function: bool
    max_spread: int
    minimum_nodes: int | None
    maximum_cover_area_m2: float
    best_center: int | None
    feasible: bool
    reason: str | None = None


@dataclass
class FloorLayoutPrecheck:
    floor: int
    functions: list[int]
    used_area_m2: float
    capacity_m2: float
    utilization: float | None
    minimum_node_uses: int
    node_slot_capacity: int
    function_count: int
    center_slot_capacity: int
    valid: bool
    violations: list[str] = field(default_factory=list)
    function_checks: list[FunctionNodeCheck] = field(default_factory=list)


@dataclass
class Stage1LayoutPrecheckResult:
    valid: bool
    invalid_floors: list[int]
    per_floor: dict[int, FloorLayoutPrecheck]

    def to_dict(self) -> dict[str, Any]:
        return {
            "valid": self.valid,
            "invalid_floors": list(self.invalid_floors),
            "per_floor": {
                str(floor): asdict(check)
                for floor, check in sorted(self.per_floor.items())
            },
        }


def _maximum_area_with_k_nodes(
    inst: Instance,
    function: int,
    allowed: set[int],
    required: set[int],
    k: int,
) -> float | None:
    """Return the largest area cover for one center/star and exactly <= k nodes."""
    if len(required) > k or not required.issubset(allowed):
        return None

    optional = allowed - required
    need_window = inst.window_required(function) and not any(
        inst.is_window_location(location) for location in required
    )
    remaining = k - len(required)
    if need_window and remaining < 1:
        return None

    required_area = sum(inst.area_location[location] for location in required)
    if not need_window:
        extra = sorted(
            (inst.area_location[location] for location in optional),
            reverse=True,
        )[:remaining]
        return required_area + sum(extra)

    best: float | None = None
    for window_location in optional:
        if not inst.is_window_location(window_location):
            continue
        others = optional - {window_location}
        extra = sorted(
            (inst.area_location[location] for location in others),
            reverse=True,
        )[: remaining - 1]
        candidate = required_area + inst.area_location[window_location] + sum(extra)
        best = candidate if best is None else max(best, candidate)
    return best


def _check_function_on_floor(
    inst: Instance,
    function: int,
    floor: int,
    floor_capacity: float,
    large_function_fraction: float,
) -> FunctionNodeCheck:
    locations = set(inst.locations_on_floor(floor))
    locked_center = inst.center_locked_to(function)
    centers = [locked_center] if locked_center is not None else sorted(locations)
    centers = [center for center in centers if center in locations]
    required_covers = set(inst.covers_required(function))
    max_spread = int(inst.max_spread[function])
    required_area = float(inst.area_function[function])

    best_by_k: dict[int, tuple[float, int]] = {}
    for center in centers:
        # Stage 2 permits node i when the selected center is i or belongs to
        # neighbors[i].  Using this inverse form remains correct even if a
        # supplied neighborhood graph is not perfectly symmetric.
        allowed = {
            location
            for location in locations
            if location == center or center in inst.neighbors.get(location, [])
        }
        required = {center, *required_covers}
        for node_count in range(len(required), max_spread + 1):
            cover = _maximum_area_with_k_nodes(
                inst,
                function,
                allowed,
                required,
                node_count,
            )
            if cover is None:
                continue
            previous = best_by_k.get(node_count)
            if previous is None or cover > previous[0]:
                best_by_k[node_count] = (cover, center)

    feasible_counts = [
        node_count
        for node_count, (cover, _center) in best_by_k.items()
        if cover + _TOLERANCE >= required_area
    ]
    minimum_nodes = min(feasible_counts) if feasible_counts else None
    maximum_cover = max((value[0] for value in best_by_k.values()), default=0.0)
    best_center = None
    if best_by_k:
        best_center = max(best_by_k.values(), key=lambda item: item[0])[1]
    feasible = minimum_nodes is not None
    reason = None
    if not centers:
        reason = "no eligible center location exists on the assigned floor"
    elif not feasible:
        reason = (
            f"requires {required_area:g} m2 but at most {maximum_cover:g} m2 can be "
            f"covered within max_spread={max_spread} in one center neighborhood"
        )

    fraction = required_area / floor_capacity if floor_capacity > 0 else float("inf")
    return FunctionNodeCheck(
        function=function,
        area_m2=required_area,
        floor_capacity_fraction=fraction,
        large_function=fraction >= large_function_fraction,
        max_spread=max_spread,
        minimum_nodes=minimum_nodes,
        maximum_cover_area_m2=maximum_cover,
        best_center=best_center,
        feasible=feasible,
        reason=reason,
    )


def precheck_stage1_layout(
    inst: Instance,
    assignment: Mapping[int, int],
    *,
    large_function_fraction: float = 0.20,
) -> Stage1LayoutPrecheckResult:
    """Run quick necessary Stage 2 layout checks for every assigned floor."""
    if not 0 <= large_function_fraction <= 1:
        raise ValueError("large_function_fraction must be in [0, 1]")

    per_floor: dict[int, FloorLayoutPrecheck] = {}
    invalid_floors: list[int] = []
    for floor in inst.floors:
        functions = sorted(
            function
            for function, assigned_floor in assignment.items()
            if assigned_floor == floor
        )
        locations = inst.locations_on_floor(floor)
        capacity = sum(inst.area_location[location] for location in locations)
        used_area = sum(inst.area_function[function] for function in functions)
        function_checks = [
            _check_function_on_floor(
                inst,
                function,
                floor,
                capacity,
                large_function_fraction,
            )
            for function in functions
        ]
        violations = [
            f"function {check.function}: {check.reason}"
            for check in function_checks
            if not check.feasible
        ]
        minimum_node_uses = sum(
            check.minimum_nodes or 0 for check in function_checks
        )
        node_slot_capacity = sum(inst.max_funcs_per_node[location] for location in locations)
        center_slot_capacity = sum(inst.max_centers[location] for location in locations)
        if minimum_node_uses > node_slot_capacity:
            violations.append(
                f"minimum required node uses {minimum_node_uses} exceed node-slot "
                f"capacity {node_slot_capacity}"
            )
        if len(functions) > center_slot_capacity:
            violations.append(
                f"function count {len(functions)} exceeds center-slot capacity "
                f"{center_slot_capacity}"
            )

        check = FloorLayoutPrecheck(
            floor=floor,
            functions=functions,
            used_area_m2=float(used_area),
            capacity_m2=float(capacity),
            utilization=(used_area / capacity if capacity else None),
            minimum_node_uses=minimum_node_uses,
            node_slot_capacity=node_slot_capacity,
            function_count=len(functions),
            center_slot_capacity=center_slot_capacity,
            valid=not violations,
            violations=violations,
            function_checks=function_checks,
        )
        per_floor[floor] = check
        if not check.valid:
            invalid_floors.append(floor)

    return Stage1LayoutPrecheckResult(
        valid=not invalid_floors,
        invalid_floors=invalid_floors,
        per_floor=per_floor,
    )
