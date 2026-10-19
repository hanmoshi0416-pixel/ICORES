"""Validation helpers for function-to-floor Stage 1 assignments.

The validator is intentionally independent of the Stage 1 solver backends.  It
checks a completed ``function -> floor`` mapping against the active
:class:`hammerfest.data.Instance`, including the instance's current (possibly
calibrated) floor capacities and lock configuration.
"""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from numbers import Integral, Real
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from .data import Instance


_AREA_TOLERANCE = 1e-9


@dataclass
class Stage1ValidationResult:
    """Structured outcome of a Stage 1 assignment validation.

    Attributes:
        valid: ``True`` when no validation errors were found.
        errors: Fatal assignment or constraint violations.
        warnings: Non-fatal instance-data issues encountered while validating.
        per_floor: Capacity and assigned-function statistics keyed by floor ID.
    """

    valid: bool
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    per_floor: dict[int, dict[str, Any]] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        """Return a detached, JSON-serializable representation of the result."""

        return {
            "valid": self.valid,
            "errors": list(self.errors),
            "warnings": list(self.warnings),
            "per_floor": {
                int(floor): {
                    key: list(value) if isinstance(value, list) else value
                    for key, value in statistics.items()
                }
                for floor, statistics in self.per_floor.items()
            },
        }


def validate_stage1_assignment(
    inst: Instance,
    assignment: Mapping[int, int],
    *,
    max_floor_utilization: float = 1.0,
) -> Stage1ValidationResult:
    """Validate a complete function-to-floor Stage 1 assignment.

    The following conditions are checked:

    * every function in ``inst.functions`` is assigned exactly once and no
      unknown function is present;
    * every assigned floor belongs to ``inst.floors``;
    * assigned function area does not exceed ``max_floor_utilization`` times
      the sum of the *current* ``inst.area_location`` values on each floor;
    * fixed-floor, forbidden-floor, window-floor, fixed-center-location,
      required-cover-location, and same-floor-pair constraints are respected.

    Args:
        inst: Active Hammerfest instance whose capacities and locks apply.
        assignment: Mapping from function ID to floor ID.

    Returns:
        A :class:`Stage1ValidationResult` containing all detected violations
        and per-floor capacity statistics.  Validation collects errors instead
        of failing fast so callers get a useful diagnosis in one pass.
    """

    if not 0 < max_floor_utilization <= 1:
        raise ValueError("max_floor_utilization must be in (0, 1]")

    errors: list[str] = []
    warnings: list[str] = []
    per_floor: dict[int, dict[str, Any]] = {}

    expected_functions = {int(function) for function in inst.functions}
    valid_floors = {int(floor) for floor in inst.floors}

    if len(expected_functions) != len(inst.functions):
        warnings.append("inst.functions contains duplicate function IDs")
    declared_function_count = getattr(inst, "n_functions", len(expected_functions))
    if declared_function_count != len(expected_functions):
        warnings.append(
            "inst.n_functions does not match inst.functions: "
            f"declared {declared_function_count}, actual {len(expected_functions)}"
        )

    normalized_assignment: dict[int, int] = {}
    if not isinstance(assignment, Mapping):
        errors.append(
            "assignment must be a mapping of function IDs to floor IDs; "
            f"got {type(assignment).__name__}"
        )
    else:
        for raw_function, raw_floor in assignment.items():
            if not isinstance(raw_function, Integral) or isinstance(raw_function, bool):
                errors.append(f"assignment contains a non-integer function ID: {raw_function!r}")
                continue
            function = int(raw_function)
            if not isinstance(raw_floor, Integral) or isinstance(raw_floor, bool):
                errors.append(
                    f"function {function} has a non-integer floor ID: {raw_floor!r}"
                )
                continue
            normalized_assignment[function] = int(raw_floor)

    assigned_functions = set(normalized_assignment)
    missing_functions = sorted(expected_functions - assigned_functions)
    extra_functions = sorted(assigned_functions - expected_functions)
    if missing_functions:
        errors.append(f"missing function assignments: {missing_functions}")
    if extra_functions:
        errors.append(f"assignment contains unknown functions: {extra_functions}")

    for function, floor in sorted(normalized_assignment.items()):
        if floor not in valid_floors:
            errors.append(
                f"function {function} is assigned to invalid floor {floor}; "
                f"valid floors are {sorted(valid_floors)}"
            )

    _build_per_floor_statistics(
        inst=inst,
        assignment=normalized_assignment,
        expected_functions=expected_functions,
        valid_floors=valid_floors,
        per_floor=per_floor,
        errors=errors,
        warnings=warnings,
        max_floor_utilization=max_floor_utilization,
    )
    _validate_lock_constraints(
        inst=inst,
        assignment=normalized_assignment,
        expected_functions=expected_functions,
        valid_floors=valid_floors,
        errors=errors,
        warnings=warnings,
    )

    return Stage1ValidationResult(
        valid=not errors,
        errors=errors,
        warnings=warnings,
        per_floor=per_floor,
    )


def _build_per_floor_statistics(
    *,
    inst: Instance,
    assignment: Mapping[int, int],
    expected_functions: set[int],
    valid_floors: set[int],
    per_floor: dict[int, dict[str, Any]],
    errors: list[str],
    warnings: list[str],
    max_floor_utilization: float,
) -> None:
    """Populate floor statistics and report capacity violations."""

    locations_by_floor: dict[int, list[int]] = {floor: [] for floor in valid_floors}
    for raw_location in inst.locations:
        location = int(raw_location)
        if location not in inst.floor_of:
            warnings.append(f"location {location} has no floor in inst.floor_of")
            continue
        floor = int(inst.floor_of[location])
        if floor not in valid_floors:
            warnings.append(f"location {location} belongs to unknown floor {floor}")
            continue
        locations_by_floor[floor].append(location)

    for floor in sorted(valid_floors):
        functions = sorted(
            function
            for function, assigned_floor in assignment.items()
            if function in expected_functions and assigned_floor == floor
        )

        used_area = 0.0
        for function in functions:
            area = inst.area_function.get(function)
            if not isinstance(area, Real) or isinstance(area, bool):
                errors.append(f"function {function} has no numeric area in inst.area_function")
                continue
            used_area += float(area)

        capacity = 0.0
        for location in locations_by_floor[floor]:
            area = inst.area_location.get(location)
            if not isinstance(area, Real) or isinstance(area, bool):
                errors.append(f"location {location} has no numeric area in inst.area_location")
                continue
            capacity += float(area)

        utilization_limit_area = capacity * max_floor_utilization
        slack = capacity - used_area
        reserve_slack = utilization_limit_area - used_area
        utilization = used_area / capacity if capacity > 0 else None
        per_floor[floor] = {
            "functions": functions,
            "function_count": len(functions),
            "used_area_m2": used_area,
            "capacity_m2": capacity,
            "utilization_limit": max_floor_utilization,
            "utilization_limit_area_m2": utilization_limit_area,
            "slack_m2": slack,
            "reserve_slack_m2": reserve_slack,
            "utilization": utilization,
        }

        if used_area > utilization_limit_area + _AREA_TOLERANCE:
            errors.append(
                f"floor {floor} exceeds the Stage 1 utilization limit: "
                f"used {used_area:g} m2, limit {utilization_limit_area:g} m2 "
                f"({max_floor_utilization:.3%} of {capacity:g} m2)"
            )


def _validate_lock_constraints(
    *,
    inst: Instance,
    assignment: Mapping[int, int],
    expected_functions: set[int],
    valid_floors: set[int],
    errors: list[str],
    warnings: list[str],
) -> None:
    """Validate all floor-level consequences of the instance lock data."""

    window_floors: set[int] = set()
    for raw_location in inst.window_locations:
        location = int(raw_location)
        floor = inst.floor_of.get(location)
        if floor is None:
            warnings.append(f"window location {location} has no floor in inst.floor_of")
            continue
        if int(floor) not in valid_floors:
            warnings.append(f"window location {location} belongs to unknown floor {floor}")
            continue
        window_floors.add(int(floor))

    for function in sorted(expected_functions):
        assigned_floor = assignment.get(function)
        if assigned_floor not in valid_floors:
            continue

        locked_floor = inst.locked_to_floor(function)
        if locked_floor is not None and assigned_floor != int(locked_floor):
            errors.append(
                f"function {function} must be on floor {int(locked_floor)} "
                f"but is assigned to floor {assigned_floor}"
            )

        forbidden = {int(floor) for floor in inst.forbidden_floors(function)}
        if assigned_floor in forbidden:
            errors.append(
                f"function {function} is assigned to forbidden floor {assigned_floor}"
            )

        if inst.window_required(function) and assigned_floor not in window_floors:
            errors.append(
                f"function {function} requires a window-capable floor but is assigned "
                f"to floor {assigned_floor}; window floors are {sorted(window_floors)}"
            )

        center_location = inst.center_locked_to(function)
        if center_location is not None:
            _check_required_location_floor(
                requirement="center",
                function=function,
                assigned_floor=assigned_floor,
                location=int(center_location),
                inst=inst,
                errors=errors,
            )

        for location in inst.covers_required(function):
            _check_required_location_floor(
                requirement="cover",
                function=function,
                assigned_floor=assigned_floor,
                location=int(location),
                inst=inst,
                errors=errors,
            )

    for raw_function, raw_other in inst.same_floor_pairs():
        function, other = int(raw_function), int(raw_other)
        unknown = sorted({function, other} - expected_functions)
        if unknown:
            warnings.append(
                f"same-floor pair ({function}, {other}) references unknown functions {unknown}"
            )
            continue
        function_floor = assignment.get(function)
        other_floor = assignment.get(other)
        if function_floor not in valid_floors or other_floor not in valid_floors:
            continue
        if function_floor != other_floor:
            errors.append(
                f"functions {function} and {other} must share a floor but are assigned "
                f"to floors {function_floor} and {other_floor}"
            )


def _check_required_location_floor(
    *,
    requirement: str,
    function: int,
    assigned_floor: int,
    location: int,
    inst: Instance,
    errors: list[str],
) -> None:
    """Check the floor implied by a center or cover location requirement."""

    required_floor = inst.floor_of.get(location)
    if required_floor is None:
        errors.append(
            f"function {function} has a required {requirement} location {location}, "
            "but that location has no floor"
        )
        return
    required_floor = int(required_floor)
    if assigned_floor != required_floor:
        errors.append(
            f"function {function} must be on floor {required_floor} because of required "
            f"{requirement} location {location}, but is assigned to floor {assigned_floor}"
        )
