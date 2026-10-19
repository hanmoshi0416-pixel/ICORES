from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from hammerfest.analysis import evaluate_objective

from mf_hflp.io import (
    allocation_to_centers,
    centers_to_allocation,
    load_hammerfest_instance,
    load_simulation_data,
    load_solution,
    write_json,
)
from mf_hflp.validation import audit_fixed_external_ports, audit_locked_solution


def _critical_baseline_audit(
    centers: dict[int, int], floor_of: dict[int, int]
) -> dict[str, Any]:
    critical = {f"D{function}": centers.get(function) for function in (1, 2, 16)}
    floors = {
        name: floor_of.get(location) if location is not None else None
        for name, location in critical.items()
    }
    violations: list[str] = []
    if critical["D16"] != 25:
        violations.append(f"as-built D16 must resolve to L25, got {critical['D16']}")
    for name in ("D1", "D2"):
        if floors[name] != 1:
            violations.append(f"as-built {name} must resolve to floor 1, got {floors[name]}")
    return {
        "critical_centers": critical,
        "critical_floors": floors,
        "violation_count": len(violations),
        "violations": violations,
        "valid": not violations,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Fail-closed audit for the final fixed-port F-instance E8"
    )
    parser.add_argument(
        "--m0",
        type=Path,
        default=Path("outputs/solutions/F_M0_memory_safe_wls_retry_from_M2.json"),
    )
    parser.add_argument(
        "--m2",
        type=Path,
        default=Path("outputs/solutions/F_M2_q10_rho10.json"),
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("outputs/audits/final_e8_input_audit.json"),
    )
    parser.add_argument("--objective-tolerance", type=float, default=1e-6)
    args = parser.parse_args()

    instance = load_hammerfest_instance(apply_locks=True)
    data = load_simulation_data()
    m0 = load_solution(args.m0)
    m2 = load_solution(args.m2)

    solution_audits = {
        "M0": audit_locked_solution(m0, instance),
        "M2": audit_locked_solution(m2, instance),
    }
    objective_checks: dict[str, Any] = {}
    objective_violations: list[str] = []
    for name, solution in (("M0", m0), ("M2", m2)):
        recomputed = float(evaluate_objective(instance, solution.centers))
        objective_checks[name] = {
            "stored_objective": solution.objective,
            "M0_objective_recomputed": recomputed,
            "absolute_difference": (
                abs(float(solution.objective) - recomputed)
                if name == "M0" and solution.objective is not None
                else None
            ),
        }
        if (
            name == "M0"
            and solution.objective is not None
            and abs(float(solution.objective) - recomputed) > args.objective_tolerance
        ):
            objective_violations.append(
                f"M0 stored/recomputed objective mismatch: {solution.objective} vs {recomputed}"
            )

    location_to_floor = {
        int(location): int(floor) for location, floor in instance.floor_of.items()
    }
    allocations = {
        "as_built": data["alloc_1"],
        "M0": centers_to_allocation(
            m0,
            base_allocation=data["alloc_1"],
            replace_functions=set(m0.centers),
            location_to_floor=location_to_floor,
        ),
        "M2": centers_to_allocation(
            m2,
            base_allocation=data["alloc_1"],
            replace_functions=set(m2.centers),
            location_to_floor=location_to_floor,
        ),
    }
    external_ports = audit_fixed_external_ports(allocations, data)
    as_built = _critical_baseline_audit(
        allocation_to_centers(data["alloc_1"]), instance.floor_of
    )

    violations = [
        *objective_violations,
        *as_built["violations"],
        *solution_audits["M0"]["violations"],
        *solution_audits["M2"]["violations"],
        *external_ports["violations"],
    ]
    report = {
        "audit": "final_F_instance_E8_fixed_external_ports",
        "m0_path": str(args.m0),
        "m2_path": str(args.m2),
        "models": {
            "M0": {
                "status": m0.status,
                "objective": m0.objective,
                "mip_gap": m0.mip_gap,
            },
            "M2": {
                "status": m2.status,
                "objective": m2.objective,
                "mip_gap": m2.mip_gap,
            },
        },
        "objective_checks": objective_checks,
        "as_built_critical": as_built,
        "solution_lock_audits": solution_audits,
        "external_port_audit": external_ports,
        "violation_count": len(violations),
        "violations": violations,
        "valid": not violations,
    }
    write_json(args.output, report)
    print(
        json.dumps(
            {
                "valid": report["valid"],
                "violation_count": report["violation_count"],
                "output": str(args.output),
                "M0": {
                    **report["models"]["M0"],
                    **solution_audits["M0"],
                    **objective_checks["M0"],
                },
                "M2": {
                    **report["models"]["M2"],
                    **solution_audits["M2"],
                    **objective_checks["M2"],
                },
                "external_ports_valid": external_ports["valid"],
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0 if report["valid"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
