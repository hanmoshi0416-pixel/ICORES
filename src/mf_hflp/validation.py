from __future__ import annotations

from typing import Any, Mapping

from hammerfest.data import Instance

from .sim.network import EXTERNAL_PORT_NAMES, HospitalNetwork
from .types import LayoutSolution


def _function_locations(solution: LayoutSolution, function: int) -> set[int]:
    locations = {int(value) for value in solution.placements.get(function, [])}
    if not locations and function in solution.centers:
        locations.add(int(solution.centers[function]))
    return locations


def _fraction(solution: LayoutSolution, function: int, location: int) -> float:
    value = solution.fractions.get((function, location))
    if value is not None:
        return float(value)
    return 1.0 if solution.centers.get(function) == location else 0.0


def audit_locked_solution(
    solution: LayoutSolution,
    instance: Instance,
    *,
    require_complete: bool = True,
) -> dict[str, Any]:
    """Audit all Hammerfest lock families against a stored incumbent.

    JSON serialisation converts integer function identifiers to strings.  This
    function operates on ``LayoutSolution`` after deserialisation, so D1/D2/D16
    are correctly addressed as integer keys 1/2/16.
    """

    violations: list[str] = []
    expected_functions = set(int(value) for value in instance.functions)
    actual_functions = set(int(value) for value in solution.centers)
    if require_complete and actual_functions != expected_functions:
        missing = sorted(expected_functions - actual_functions)
        extra = sorted(actual_functions - expected_functions)
        violations.append(f"function coverage mismatch: missing={missing}, extra={extra}")

    for function, center in sorted(solution.centers.items()):
        if center not in instance.floor_of:
            violations.append(f"D{function} has invalid center L{center}")
            continue
        center_floor = int(instance.floor_of[center])
        locked_floor = instance.locked_to_floor(function)
        if locked_floor is not None and center_floor != int(locked_floor):
            violations.append(
                f"D{function} center L{center} is on floor {center_floor}, expected floor {locked_floor}"
            )
        forbidden = set(instance.forbidden_floors(function))
        if center_floor in forbidden:
            violations.append(
                f"D{function} center L{center} is on forbidden floor {center_floor}"
            )
        locked_center = instance.center_locked_to(function)
        if locked_center is not None and center != int(locked_center):
            violations.append(
                f"D{function} center is L{center}, expected locked center L{locked_center}"
            )

        occupied = _function_locations(solution, function)
        if instance.window_required(function) and not any(
            instance.is_window_location(location) for location in occupied
        ):
            violations.append(f"D{function} has no occupied window location")
        for required_location in instance.covers_required(function):
            if required_location not in occupied:
                violations.append(f"D{function} does not cover required L{required_location}")
            elif _fraction(solution, function, required_location) + 1e-9 < float(instance.delta):
                violations.append(
                    f"D{function} fraction at required L{required_location} is below delta={instance.delta}"
                )

    for first, second in instance.same_floor_pairs():
        if first not in solution.centers or second not in solution.centers:
            continue
        first_floor = int(instance.floor_of[solution.centers[first]])
        second_floor = int(instance.floor_of[solution.centers[second]])
        if first_floor != second_floor:
            violations.append(
                f"same-floor pair D{first}/D{second} is split across floors {first_floor}/{second_floor}"
            )

    critical_centers = {
        f"D{function}": solution.centers.get(function)
        for function in (1, 2, 16)
    }
    critical_floors = {
        name: (
            int(instance.floor_of[location])
            if location is not None and location in instance.floor_of
            else None
        )
        for name, location in critical_centers.items()
    }
    if critical_centers["D16"] != 25:
        violations.append(f"D16 must be centered at L25, got {critical_centers['D16']}")
    for name in ("D1", "D2"):
        if critical_floors[name] != 1:
            violations.append(f"{name} must be centered on floor 1, got {critical_floors[name]}")

    return {
        "model_name": solution.model_name,
        "status": solution.status,
        "assigned_functions": len(solution.centers),
        "critical_centers": critical_centers,
        "critical_floors": critical_floors,
        "lock_violation_count": len(violations),
        "violations": violations,
        "valid": not violations,
    }


def audit_fixed_external_ports(
    allocations: Mapping[str, dict[str, Any]],
    simulation_data: Mapping[str, Any],
    *,
    reference_allocation: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build each layout and prove that all physical external ports coincide."""

    reference = reference_allocation or simulation_data["alloc_1"]
    signatures: dict[str, dict[str, Any]] = {}
    violations: list[str] = []
    for layout_name, allocation in allocations.items():
        network = HospitalNetwork(
            simulation_data["layout"],
            simulation_data["distance"],
            allocation,
            simulation_data["dataset_info"].get("functions", {}),
            float(
                simulation_data["dataset_info"]
                .get("footprint", {})
                .get("elevator_wait_units", 2.0)
            ),
            float(
                simulation_data["dataset_info"]
                .get("footprint", {})
                .get("elevator_per_floor_units", 1.0)
            ),
            external_port_reference_allocation=reference,
        )
        signature = network.external_port_signature()
        signatures[str(layout_name)] = signature
        if signature.get("reference_mode") != "fixed_reference_allocation":
            violations.append(f"{layout_name}: external ports are not using the fixed reference")
        for port_name in sorted(EXTERNAL_PORT_NAMES):
            if signature.get("ports", {}).get(port_name, {}).get("missing"):
                violations.append(f"{layout_name}: missing external port {port_name}")

    reference_name = "as_built" if "as_built" in signatures else next(iter(signatures), None)
    reference_signature = signatures.get(reference_name, {}).get("ports", {})
    for layout_name, signature in signatures.items():
        if signature.get("ports", {}) != reference_signature:
            violations.append(
                f"{layout_name}: external-port signature differs from {reference_name}"
            )

    return {
        "reference_layout": reference_name,
        "external_port_names": sorted(EXTERNAL_PORT_NAMES),
        "signatures": signatures,
        "violation_count": len(violations),
        "violations": violations,
        "valid": bool(signatures) and not violations,
    }
