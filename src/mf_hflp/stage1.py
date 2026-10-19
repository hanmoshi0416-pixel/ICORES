from __future__ import annotations

from typing import Any, Mapping

from hammerfest.data import Instance
from hammerfest.stage1_layout_precheck import precheck_stage1_layout


def stage1_feasibility_precheck(
    inst: Instance,
    assignment: Mapping[int, int],
    *,
    large_function_fraction: float = 0.20,
) -> dict[str, Any]:
    """Optional Day-10 feasibility screen before expensive M2 runs.

    It is deliberately a *necessary* precheck, not a new optimisation model:
    it detects floor assignments whose room capacity, star neighbourhood, window
    or maximum-spread requirements can never be satisfied in Stage 2.
    """

    result = precheck_stage1_layout(
        inst,
        assignment,
        large_function_fraction=large_function_fraction,
    )
    payload = result.to_dict()
    payload["recommended_no_good_cuts"] = [
        {"floor": floor, "functions": check["functions"], "reason": check["violations"]}
        for floor, check in payload["per_floor"].items()
        if not check["valid"] and check["functions"]
    ]
    payload["note"] = (
        "Recommended cuts are review items. Apply a no-good cut only after the "
        "specific infeasible floor-function combination has been checked."
    )
    return payload
