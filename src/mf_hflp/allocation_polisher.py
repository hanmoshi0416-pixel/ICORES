"""Second-stage allocation polishing for fixed MF-HFLP department centers.

The M0/M2 research objectives depend on the selected department centers.  The
continuous room fractions can consequently have many equivalent solutions,
including visually fragmented slivers.  This module keeps every center fixed
and lexicographically minimizes the occupied-room pattern before the result is
rendered or passed to the dynamic simulator.
"""
from __future__ import annotations
from hammerfest.portable_solver import make_solver

import copy
import time
from dataclasses import dataclass
from typing import Any

import pulp

from hammerfest.data import Instance

from .types import LayoutSolution
from .validation import audit_locked_solution


FRACTION_TOLERANCE = 1e-6
# CBC may return a boundary allocation a few 1e-4 m² below the mathematical
# right-hand side after floating-point extraction.  One thousandth of a square
# metre is far below the precision of the source area data but safely above
# that numerical noise.
AREA_TOLERANCE_M2 = 1e-3


@dataclass(slots=True)
class PolishingResult:
    solution: LayoutSolution
    audit: dict[str, Any]


def _allowed_locations(instance: Instance, centers: dict[int, int]) -> dict[int, list[int]]:
    allowed: dict[int, list[int]] = {}
    for function in instance.functions:
        if function not in centers:
            raise ValueError(f"Missing fixed center for D{function}")
        center = int(centers[function])
        if center not in instance.locations:
            raise ValueError(f"D{function} has invalid center L{center}")
        candidates = {center, *instance.neighbors.get(center, [])}
        candidates = {
            location
            for location in candidates
            if location in instance.locations
            and instance.floor_of[location] == instance.floor_of[center]
        }
        allowed[function] = sorted(candidates)
    return allowed


def audit_polished_allocation(
    solution: LayoutSolution,
    instance: Instance,
    *,
    expected_centers: dict[int, int] | None = None,
) -> dict[str, Any]:
    """Audit the fixed-center room allocation constraints used for polishing."""

    violations: list[str] = []
    expected = expected_centers or solution.centers
    if solution.centers != expected:
        violations.append("department centers changed during allocation polishing")
    allowed = _allowed_locations(instance, solution.centers)
    active_by_location = {location: 0 for location in instance.locations}
    fraction_by_location = {location: 0.0 for location in instance.locations}

    for function in instance.functions:
        center = solution.centers[function]
        occupied = sorted(solution.placements.get(function, []))
        if center not in occupied:
            violations.append(f"D{function} does not occupy its center L{center}")
        if len(occupied) > instance.max_spread[function]:
            violations.append(
                f"D{function} occupies {len(occupied)} locations; max is "
                f"{instance.max_spread[function]}"
            )
        area = 0.0
        for location in occupied:
            if location not in allowed[function]:
                violations.append(
                    f"D{function} occupies L{location}, which is not its center or a direct neighbor"
                )
            fraction = float(solution.fractions.get((function, location), 0.0))
            if (
                fraction + FRACTION_TOLERANCE < instance.delta
                or fraction > 1.0 + FRACTION_TOLERANCE
            ):
                violations.append(
                    f"D{function} has invalid fraction {fraction:.8f} at L{location}"
                )
            area += instance.area_location[location] * fraction
            active_by_location[location] += 1
            fraction_by_location[location] += fraction
        if area + AREA_TOLERANCE_M2 < instance.area_function[function]:
            violations.append(
                f"D{function} area {area:.6f} is below {instance.area_function[function]}"
            )
        center_fraction = float(solution.fractions.get((function, center), 0.0))
        center_minimum = min(
            1.0,
            instance.gamma
            * instance.area_function[function]
            / instance.area_location[center],
        )
        if center_fraction + FRACTION_TOLERANCE < center_minimum:
            violations.append(
                f"D{function} center fraction is below gamma requirement at L{center}"
            )
        for required in instance.covers_required(function):
            if required not in occupied:
                violations.append(f"D{function} does not cover required L{required}")
        if instance.window_required(function) and not any(
            instance.is_window_location(location) for location in occupied
        ):
            violations.append(f"D{function} has no occupied window location")

    for location in instance.locations:
        if fraction_by_location[location] > 1.0 + FRACTION_TOLERANCE:
            violations.append(
                f"L{location} total fraction is {fraction_by_location[location]:.8f}"
            )
        if active_by_location[location] > instance.max_funcs_per_node[location]:
            violations.append(
                f"L{location} has {active_by_location[location]} functions; max is "
                f"{instance.max_funcs_per_node[location]}"
            )

    if {1, 2, 16}.issubset(set(instance.functions)):
        lock_audit = audit_locked_solution(solution, instance)
    else:
        # Small technical-test instances do not contain the Hammerfest-specific
        # D1/D2/D16 lock family.
        lock_audit = {"valid": True, "violations": [], "lock_violation_count": 0}
    violations.extend(f"lock: {item}" for item in lock_audit["violations"])
    return {
        "valid": not violations,
        "violation_count": len(violations),
        "violations": violations,
        "occupied_location_count": sum(len(v) for v in solution.placements.values()),
        "shared_location_count": sum(value > 1 for value in active_by_location.values()),
        "maximum_location_fraction": max(fraction_by_location.values(), default=0.0),
        "lock_audit": lock_audit,
    }


def polish_fixed_center_allocation(
    source: LayoutSolution,
    instance: Instance,
    *,
    time_limit: int = 900,
    threads: int = 4,
    verbose: bool = False,
) -> PolishingResult:
    """Return a compact allocation without changing centers or primary metrics.

    Four exact, small MILP/LP stages are used: minimize occupied locations,
    minimize center-to-room distance, eliminate surplus allocated area, then
    place the required area as close to its center as possible.
    """

    if set(source.centers) != set(instance.functions):
        raise ValueError("Allocation polishing requires a complete full-instance solution")
    centers = {function: int(location) for function, location in source.centers.items()}
    allowed = _allowed_locations(instance, centers)
    started = time.monotonic()
    deadline = started + max(1, int(time_limit))
    model = pulp.LpProblem("fixed_center_allocation_polish", pulp.LpMinimize)
    keys = [(function, location) for function in instance.functions for location in allowed[function]]
    w = pulp.LpVariable.dicts("w", keys, cat="Binary")
    t = pulp.LpVariable.dicts("t", keys, lowBound=0.0, upBound=1.0)

    for function in instance.functions:
        center = centers[function]
        model += w[function, center] == 1, f"center_occupied_{function}"
        model += (
            pulp.lpSum(w[function, location] for location in allowed[function])
            <= instance.max_spread[function]
        ), f"spread_{function}"
        model += (
            pulp.lpSum(
                instance.area_location[location] * t[function, location]
                for location in allowed[function]
            )
            >= instance.area_function[function]
        ), f"area_{function}"
        for location in allowed[function]:
            model += t[function, location] <= w[function, location], f"upper_{function}_{location}"
            model += (
                t[function, location] >= instance.delta * w[function, location]
            ), f"minimum_{function}_{location}"
        center_minimum = min(
            1.0,
            instance.gamma
            * instance.area_function[function]
            / instance.area_location[center],
        )
        model += t[function, center] >= center_minimum, f"gamma_{function}"
        for required in instance.covers_required(function):
            if required not in allowed[function]:
                raise ValueError(
                    f"Fixed center L{center} for D{function} cannot directly cover required L{required}"
                )
            model += w[function, required] == 1, f"required_{function}_{required}"
        if instance.window_required(function):
            windows = [
                location
                for location in allowed[function]
                if instance.is_window_location(location)
            ]
            if not windows:
                raise ValueError(f"Fixed center L{center} gives D{function} no direct window location")
            model += pulp.lpSum(w[function, location] for location in windows) >= 1, f"window_{function}"

    for location in instance.locations:
        location_keys = [
            (function, location)
            for function in instance.functions
            if location in allowed[function]
        ]
        model += pulp.lpSum(t[key] for key in location_keys) <= 1, f"capacity_{location}"
        model += (
            pulp.lpSum(w[key] for key in location_keys)
            <= instance.max_funcs_per_node[location]
        ), f"function_limit_{location}"

    stages: list[tuple[str, Any, bool]] = [
        ("occupied_locations", pulp.lpSum(w.values()), True),
        (
            "occupancy_distance",
            pulp.lpSum(
                instance.dist(centers[function], location) * w[function, location]
                for function, location in keys
            ),
            True,
        ),
        (
            "allocated_area",
            pulp.lpSum(
                instance.area_location[location] * t[function, location]
                for function, location in keys
            ),
            False,
        ),
        (
            "area_distance",
            pulp.lpSum(
                instance.dist(centers[function], location)
                * instance.area_location[location]
                * t[function, location]
                for function, location in keys
            ),
            False,
        ),
    ]
    stage_values: dict[str, float] = {}
    for index, (name, objective, integral) in enumerate(stages):
        remaining = max(1, int(deadline - time.monotonic()))
        model.setObjective(objective)
        solver = make_solver(
            msg=bool(verbose),
            timeLimit=remaining,
            threads=max(1, int(threads)),
            gapRel=0.0,
        )
        model.solve(solver)
        if model.sol_status != pulp.LpSolutionOptimal:
            raise RuntimeError(
                f"Allocation polishing stage {name} was not optimal: {pulp.LpStatus[model.status]}"
            )
        value = float(pulp.value(objective))
        stage_values[name] = value
        if index < len(stages) - 1:
            if integral:
                model += objective == int(round(value)), f"fix_{name}"
            else:
                model += objective <= value + AREA_TOLERANCE_M2, f"fix_{name}"

    placements: dict[int, list[int]] = {}
    fractions: dict[tuple[int, int], float] = {}
    for function in instance.functions:
        occupied = []
        for location in allowed[function]:
            if float(w[function, location].value() or 0.0) > 0.5:
                occupied.append(location)
                fractions[function, location] = float(t[function, location].value() or 0.0)
        placements[function] = occupied

    metadata = copy.deepcopy(source.metadata)
    before_count = sum(len(values) for values in source.placements.values())
    metadata["allocation_polishing"] = {
        "valid": True,
        "method": "fixed-center lexicographic native MILP",
        "centers_changed": 0,
        "primary_objective_changed": False,
        "primary_status_preserved": source.status,
        "occupied_locations_before": before_count,
        "occupied_locations_after": sum(len(values) for values in placements.values()),
        "stages": stage_values,
        "neighbor_mode": "paper_manual",
        "adjacency_sha256": getattr(instance, "neighborhood_metadata", {}).get(
            "adjacency_sha256"
        ),
        "runtime_s": time.monotonic() - started,
        "area_tolerance_m2": AREA_TOLERANCE_M2,
    }
    polished = LayoutSolution(
        model_name=source.model_name,
        status=source.status,
        objective=source.objective,
        runtime_s=source.runtime_s,
        mip_gap=source.mip_gap,
        centers=centers,
        placements=placements,
        fractions=fractions,
        assignment=dict(source.assignment),
        objective_components=dict(source.objective_components),
        edge_loads=copy.deepcopy(source.edge_loads),
        theta=dict(source.theta),
        metadata=metadata,
    )
    audit = audit_polished_allocation(polished, instance, expected_centers=centers)
    if not audit["valid"]:
        raise RuntimeError(f"Polished allocation audit failed: {audit['violations']}")
    polished.metadata["allocation_polishing"]["audit"] = audit
    return PolishingResult(solution=polished, audit=audit)
