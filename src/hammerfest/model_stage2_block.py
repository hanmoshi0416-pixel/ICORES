"""Joint multi-floor Stage 2 model used by solution approaches 1, 7, and 8.

Unlike :mod:`hammerfest.model_stage2`, which solves one floor at a time and
approximates not-yet-placed cross-floor relations, this module solves an
arbitrary block of functions and locations jointly.  Function/location domains
are pruned before variables are created, making fixed-floor joint solves much
smaller than a full Cartesian one-stage model.
"""
from __future__ import annotations

from dataclasses import dataclass
import math
from pathlib import Path
from time import perf_counter
from typing import TYPE_CHECKING, Any, Collection, Mapping, Sequence

if TYPE_CHECKING:
    from .data import Instance


_BINARY_TOLERANCE = 1e-5
_FEASIBILITY_TOLERANCE = 1e-5


@dataclass
class Stage2BlockSolution:
    """Solution and diagnostics for a joint Stage 2 block.

    ``objective`` is the exact objective over the variable functions together
    with ``fixed_external_centers``.  It therefore includes the constant
    fixed-fixed offset.  ``runtime_s`` measures the solver call only, while
    ``wall_runtime_s`` includes validation, model construction, solving, and
    solution extraction performed by :func:`solve_stage2_block`.
    """

    centers: dict[int, int]
    placements: dict[int, list[int]]
    fractions: dict[tuple[int, int], float]
    assignment: dict[int, int]
    objective: float
    status: str
    runtime_s: float
    wall_runtime_s: float
    has_incumbent: bool
    best_bound: float | None
    mip_gap: float | None
    raw: Any
    model_stats: dict[str, Any]
    log_path: str | None
    fixed_fixed_offset: float = 0.0


# Strategies use this spelling; retain the earlier name as a compatibility
# alias for callers that imported the module while it was being developed.
BlockStage2Solution = Stage2BlockSolution


@dataclass
class _PreparedBlock:
    functions: list[int]
    locations: list[int]
    block_floors: list[int]
    allowed_floors: dict[int, list[int]]
    center_domain: dict[int, list[int]]
    occupancy_domain: dict[int, list[int]]
    relation_pairs: list[tuple[int, int, float]]
    fixed_external_centers: dict[int, int]
    fixed_fixed_offset: float
    infeasibility_reasons: list[str]


def solve_stage2_block(
    inst: Instance,
    functions: Sequence[int],
    locations: Sequence[int],
    *,
    allowed_floors_by_function: Mapping[int, Collection[int]] | None = None,
    fixed_external_centers: Mapping[int, int] | None = None,
    apply_hard_locks: bool = True,
    time_limit: int | float = 1800,
    backend: str = "pulp",
    verbose: bool = False,
    log_dir: str | Path | None = None,
    log_tag: str | None = None,
) -> Stage2BlockSolution:
    """Solve a joint Stage 2 block over selected functions and locations.

    Args:
        inst: Active Hammerfest instance.
        functions: Functions whose centers and occupied locations are variables.
        locations: Locations available to the variable functions.
        allowed_floors_by_function: Optional allowed floor IDs for each variable
            function.  Domains are pruned using these sets before ``x``, ``w``,
            ``t``, ``q``, or ``y`` variables are created.
        fixed_external_centers: Already solved function centers outside the
            variable block.  Their relations to variable centers are included
            exactly as linear objective terms.  Their pairwise contribution is
            retained as a constant offset.
        apply_hard_locks: Enforce the instance's floor, forbidden-floor,
            window, center, cover, and same-floor locks.
        time_limit: Solver time limit in seconds.
        backend: ``"pulp"`` (CBC) or ``"gurobi"``.
        verbose: Enable solver console output.
        log_dir: Optional solver-log directory.
        log_tag: Optional filename tag for the solver log.

    Returns:
        A :class:`Stage2BlockSolution`.  A solution is marked as an incumbent
        only when exactly one center was extracted for every variable function.

    Raises:
        ValueError: If IDs, arguments, or backend selection are invalid.
    """

    wall_start = perf_counter()
    if time_limit <= 0:
        raise ValueError(f"time_limit must be positive; got {time_limit}")
    if backend not in {"pulp", "gurobi"}:
        raise ValueError(f"backend must be 'pulp' or 'gurobi'; got {backend!r}")

    prepared = _prepare_block(
        inst,
        functions,
        locations,
        allowed_floors_by_function=allowed_floors_by_function,
        fixed_external_centers=fixed_external_centers,
        apply_hard_locks=apply_hard_locks,
    )
    log_path = _solver_log_path(log_dir, backend, log_tag)

    if not prepared.functions:
        stats = _base_model_stats(prepared)
        stats.update(
            {
                "n_q": 0,
                "n_x": 0,
                "n_w": 0,
                "n_t": 0,
                "n_y": 0,
                "n_constraints": 0,
                "n_variables": 0,
                "n_variable_fixed_terms": 0,
            }
        )
        objective = prepared.fixed_fixed_offset
        return Stage2BlockSolution(
            centers={},
            placements={},
            fractions={},
            assignment={},
            objective=objective,
            status="Empty",
            runtime_s=0.0,
            wall_runtime_s=perf_counter() - wall_start,
            has_incumbent=True,
            best_bound=objective,
            mip_gap=0.0,
            raw=None,
            model_stats=stats,
            log_path=str(log_path) if log_path is not None else None,
            fixed_fixed_offset=prepared.fixed_fixed_offset,
        )

    if backend == "pulp":
        return _solve_pulp(
            inst,
            prepared,
            apply_hard_locks=apply_hard_locks,
            time_limit=float(time_limit),
            verbose=verbose,
            log_path=log_path,
            wall_start=wall_start,
        )
    return _solve_gurobi(
        inst,
        prepared,
        apply_hard_locks=apply_hard_locks,
        time_limit=float(time_limit),
        verbose=verbose,
        log_path=log_path,
        wall_start=wall_start,
    )


def _prepare_block(
    inst: Instance,
    functions: Sequence[int],
    locations: Sequence[int],
    *,
    allowed_floors_by_function: Mapping[int, Collection[int]] | None,
    fixed_external_centers: Mapping[int, int] | None,
    apply_hard_locks: bool,
) -> _PreparedBlock:
    """Validate IDs and derive all variable domains before model creation."""

    function_list = [int(function) for function in functions]
    location_list = [int(location) for location in locations]
    if len(set(function_list)) != len(function_list):
        raise ValueError("functions contains duplicate IDs")
    if len(set(location_list)) != len(location_list):
        raise ValueError("locations contains duplicate IDs")

    instance_functions = {int(function) for function in inst.functions}
    instance_locations = {int(location) for location in inst.locations}
    unknown_functions = sorted(set(function_list) - instance_functions)
    unknown_locations = sorted(set(location_list) - instance_locations)
    if unknown_functions:
        raise ValueError(f"unknown variable functions: {unknown_functions}")
    if unknown_locations:
        raise ValueError(f"unknown block locations: {unknown_locations}")

    for location in location_list:
        if location not in inst.floor_of:
            raise ValueError(f"location {location} has no floor in inst.floor_of")

    instance_floors = {int(floor) for floor in inst.floors}
    represented_floors = {int(inst.floor_of[location]) for location in location_list}
    block_floors = [int(floor) for floor in inst.floors if int(floor) in represented_floors]

    explicit_allowed = allowed_floors_by_function or {}
    extra_allowed_keys = sorted({int(function) for function in explicit_allowed} - set(function_list))
    if extra_allowed_keys:
        raise ValueError(
            "allowed_floors_by_function contains non-variable functions: "
            f"{extra_allowed_keys}"
        )

    external = {int(function): int(location) for function, location in (fixed_external_centers or {}).items()}
    overlap = sorted(set(function_list) & set(external))
    if overlap:
        raise ValueError(f"functions cannot also be fixed external functions: {overlap}")
    unknown_external_functions = sorted(set(external) - instance_functions)
    unknown_external_locations = sorted(set(external.values()) - instance_locations)
    if unknown_external_functions:
        raise ValueError(f"unknown fixed external functions: {unknown_external_functions}")
    if unknown_external_locations:
        raise ValueError(f"unknown fixed external center locations: {unknown_external_locations}")
    for function, location in external.items():
        if location not in inst.floor_of:
            raise ValueError(
                f"fixed external function {function} uses location {location} without a floor"
            )

    infeasible: list[str] = []
    allowed: dict[int, list[int]] = {}
    center_domain: dict[int, list[int]] = {}
    occupancy_domain: dict[int, list[int]] = {}
    location_set = set(location_list)
    window_locations = {int(location) for location in inst.window_locations}
    window_floors_in_block = {
        int(inst.floor_of[location])
        for location in window_locations
        if location in inst.floor_of and location in location_set
    }

    same_floor_external_requirements: dict[int, set[int]] = {
        function: set() for function in function_list
    }
    if apply_hard_locks:
        active_set = set(function_list)
        for raw_f, raw_g in inst.same_floor_pairs():
            f, g = int(raw_f), int(raw_g)
            if f in active_set and g in external:
                same_floor_external_requirements[f].add(int(inst.floor_of[external[g]]))
            elif g in active_set and f in external:
                same_floor_external_requirements[g].add(int(inst.floor_of[external[f]]))

    for function in function_list:
        if function in explicit_allowed:
            raw_floors = explicit_allowed[function]
            try:
                floor_set = {int(floor) for floor in raw_floors}
            except TypeError as exc:
                raise ValueError(
                    f"allowed floors for function {function} must be an iterable"
                ) from exc
            invalid_floors = sorted(floor_set - instance_floors)
            if invalid_floors:
                raise ValueError(
                    f"function {function} has invalid allowed floors {invalid_floors}"
                )
        else:
            floor_set = set(represented_floors)
        floor_set &= represented_floors

        center_location: int | None = None
        if apply_hard_locks:
            locked_floor = inst.locked_to_floor(function)
            if locked_floor is not None:
                floor_set &= {int(locked_floor)}
            floor_set -= {int(floor) for floor in inst.forbidden_floors(function)}

            for required_floor in same_floor_external_requirements[function]:
                floor_set &= {required_floor}

            if inst.window_required(function):
                floor_set &= window_floors_in_block

            center_location_raw = inst.center_locked_to(function)
            if center_location_raw is not None:
                center_location = int(center_location_raw)
                if center_location not in inst.floor_of:
                    infeasible.append(
                        f"function {function} center location {center_location} has no floor"
                    )
                    floor_set.clear()
                else:
                    floor_set &= {int(inst.floor_of[center_location])}

            for required_location_raw in inst.covers_required(function):
                required_location = int(required_location_raw)
                if required_location not in inst.floor_of:
                    infeasible.append(
                        f"function {function} cover location {required_location} has no floor"
                    )
                    floor_set.clear()
                else:
                    floor_set &= {int(inst.floor_of[required_location])}

        allowed_floors = [floor for floor in block_floors if floor in floor_set]
        allowed[function] = allowed_floors
        occupancy_locations = [
            location
            for location in location_list
            if int(inst.floor_of[location]) in floor_set
        ]
        occupancy_domain[function] = occupancy_locations

        if center_location is not None:
            if center_location not in location_set or center_location not in occupancy_locations:
                infeasible.append(
                    f"function {function} requires center location {center_location} "
                    "outside its block domain"
                )
                center_domain[function] = []
            else:
                center_domain[function] = [center_location]
        else:
            center_domain[function] = list(occupancy_locations)

        if not allowed_floors:
            infeasible.append(f"function {function} has no allowed floor in the block")
        if not center_domain[function]:
            infeasible.append(f"function {function} has no eligible center location")

        if apply_hard_locks:
            if inst.window_required(function):
                eligible_windows = window_locations & set(occupancy_locations)
                if not eligible_windows:
                    infeasible.append(
                        f"function {function} requires a window but has no eligible window location"
                    )
            for required_location_raw in inst.covers_required(function):
                required_location = int(required_location_raw)
                if required_location not in occupancy_locations:
                    infeasible.append(
                        f"function {function} requires cover location {required_location} "
                        "outside its block domain"
                    )

    if apply_hard_locks:
        for function, location in external.items():
            floor = int(inst.floor_of[location])
            locked_floor = inst.locked_to_floor(function)
            if locked_floor is not None and floor != int(locked_floor):
                infeasible.append(
                    f"fixed external function {function} violates locked floor {locked_floor}"
                )
            if floor in {int(value) for value in inst.forbidden_floors(function)}:
                infeasible.append(
                    f"fixed external function {function} is on forbidden floor {floor}"
                )
            center_location = inst.center_locked_to(function)
            if center_location is not None and location != int(center_location):
                infeasible.append(
                    f"fixed external function {function} violates center location {center_location}"
                )

        for raw_f, raw_g in inst.same_floor_pairs():
            f, g = int(raw_f), int(raw_g)
            if f in external and g in external:
                f_floor = int(inst.floor_of[external[f]])
                g_floor = int(inst.floor_of[external[g]])
                if f_floor != g_floor:
                    infeasible.append(
                        f"fixed external same-floor pair ({f}, {g}) occupies floors "
                        f"{f_floor} and {g_floor}"
                    )

    relation_pairs: list[tuple[int, int, float]] = []
    for position, function in enumerate(function_list):
        for other in function_list[position + 1 :]:
            coefficient = float(inst.prox(function, other))
            if abs(coefficient) > 1e-12:
                relation_pairs.append((function, other, coefficient))

    offset = _fixed_fixed_offset(inst, external)
    return _PreparedBlock(
        functions=function_list,
        locations=location_list,
        block_floors=block_floors,
        allowed_floors=allowed,
        center_domain=center_domain,
        occupancy_domain=occupancy_domain,
        relation_pairs=relation_pairs,
        fixed_external_centers=external,
        fixed_fixed_offset=offset,
        infeasibility_reasons=_deduplicate(infeasible),
    )


def _solve_pulp(
    inst: Instance,
    prepared: _PreparedBlock,
    *,
    apply_hard_locks: bool,
    time_limit: float,
    verbose: bool,
    log_path: Path | None,
    wall_start: float,
) -> Stage2BlockSolution:
    import pulp

    F = prepared.functions
    N = prepared.locations
    q = {
        (function, floor): pulp.LpVariable(f"q_{function}_{floor}", cat="Binary")
        for function in F
        for floor in prepared.allowed_floors[function]
    }
    x = {
        (function, location): pulp.LpVariable(f"x_{function}_{location}", cat="Binary")
        for function in F
        for location in prepared.center_domain[function]
    }
    w = {
        (function, location): pulp.LpVariable(f"w_{function}_{location}", cat="Binary")
        for function in F
        for location in prepared.occupancy_domain[function]
    }
    t = {
        (function, location): pulp.LpVariable(
            f"t_{function}_{location}", lowBound=0, upBound=1
        )
        for function in F
        for location in prepared.occupancy_domain[function]
    }
    y = {
        (f, i, g, j): pulp.LpVariable(f"y_{f}_{i}_{g}_{j}", lowBound=0, upBound=1)
        for f, g, _coefficient in prepared.relation_pairs
        for i in prepared.center_domain[f]
        for j in prepared.center_domain[g]
    }

    model = pulp.LpProblem("stage2_joint_block", pulp.LpMinimize)
    active_objective = pulp.lpSum(
        coefficient * inst.dist(i, j) * y[f, i, g, j]
        for f, g, coefficient in prepared.relation_pairs
        for i in prepared.center_domain[f]
        for j in prepared.center_domain[g]
    )
    external_objective, variable_fixed_terms = _pulp_external_objective(
        pulp, inst, prepared, x
    )
    model += active_objective + external_objective + prepared.fixed_fixed_offset

    for index, _reason in enumerate(prepared.infeasibility_reasons, start=1):
        model += pulp.lpSum([]) == 1, f"known_infeasible_{index}"

    for function in F:
        model += (
            pulp.lpSum(q[function, floor] for floor in prepared.allowed_floors[function])
            == 1
        ), f"one_floor_{function}"
        model += (
            pulp.lpSum(x[function, location] for location in prepared.center_domain[function])
            == 1
        ), f"one_center_{function}"
        for floor in prepared.allowed_floors[function]:
            floor_centers = [
                location
                for location in prepared.center_domain[function]
                if int(inst.floor_of[location]) == floor
            ]
            model += (
                pulp.lpSum(x[function, location] for location in floor_centers)
                == q[function, floor]
            ), f"center_floor_{function}_{floor}"

        for location in prepared.occupancy_domain[function]:
            floor = int(inst.floor_of[location])
            model += w[function, location] <= q[function, floor], f"wq_{function}_{location}"
            model += t[function, location] <= q[function, floor], f"tq_{function}_{location}"
            model += t[function, location] <= w[function, location], f"tw_{function}_{location}"
            model += t[function, location] >= inst.delta * w[function, location], f"delta_{function}_{location}"
            if (function, location) in x:
                model += x[function, location] <= w[function, location], f"xw_{function}_{location}"
                gamma_ratio = min(
                    1.0,
                    inst.gamma * inst.area_function[function] / inst.area_location[location],
                )
                model += (
                    t[function, location] >= gamma_ratio * x[function, location]
                ), f"gamma_{function}_{location}"

            neighbor_centers = [
                neighbor
                for neighbor in inst.neighbors.get(location, [])
                if (function, int(neighbor)) in x
            ]
            own_center = x[function, location] if (function, location) in x else 0
            model += (
                w[function, location]
                <= own_center
                + pulp.lpSum(x[function, int(neighbor)] for neighbor in neighbor_centers)
            ), f"neighbor_{function}_{location}"

        model += (
            pulp.lpSum(
                inst.area_location[location] * t[function, location]
                for location in prepared.occupancy_domain[function]
            )
            >= inst.area_function[function]
        ), f"area_{function}"
        model += (
            pulp.lpSum(w[function, location] for location in prepared.occupancy_domain[function])
            <= inst.max_spread[function]
        ), f"spread_{function}"

    for location in N:
        model += (
            pulp.lpSum(
                t[function, location]
                for function in F
                if (function, location) in t
            )
            <= 1
        ), f"fraction_capacity_{location}"
        model += (
            pulp.lpSum(
                x[function, location]
                for function in F
                if (function, location) in x
            )
            <= inst.max_centers[location]
        ), f"center_capacity_{location}"
        model += (
            pulp.lpSum(
                w[function, location]
                for function in F
                if (function, location) in w
            )
            <= inst.max_funcs_per_node[location]
        ), f"function_capacity_{location}"

    for f, g, _coefficient in prepared.relation_pairs:
        model += (
            pulp.lpSum(
                y[f, i, g, j]
                for i in prepared.center_domain[f]
                for j in prepared.center_domain[g]
            )
            == 1
        ), f"sum_y_{f}_{g}"
        for i in prepared.center_domain[f]:
            model += (
                x[f, i]
                == pulp.lpSum(y[f, i, g, j] for j in prepared.center_domain[g])
            ), f"xy_tie_{f}_{i}_{g}"
            for j in prepared.center_domain[g]:
                model += (
                    x[f, i] + x[g, j] - y[f, i, g, j] <= 1
                ), f"linearize_{f}_{i}_{g}_{j}"

    if apply_hard_locks:
        _add_pulp_hard_locks(model, pulp, inst, prepared, q, x, w, t)

    solver_kwargs: dict[str, Any] = {
        "msg": bool(verbose),
        "timeLimit": time_limit,
    }
    if log_path is not None:
        solver_kwargs["logPath"] = str(log_path)
    solver = pulp.PULP_CBC_CMD(**solver_kwargs)
    solve_start = perf_counter()
    model.solve(solver)
    runtime = perf_counter() - solve_start
    status = pulp.LpStatus.get(model.status, f"Status_{model.status}")

    centers, placements, fractions = _extract_pulp_solution(prepared, x, w, t)
    incumbent_errors = _validate_extracted_incumbent(
        inst,
        prepared,
        q_values={key: variable.value() for key, variable in q.items()},
        x_values={key: variable.value() for key, variable in x.items()},
        w_values={key: variable.value() for key, variable in w.items()},
        t_values={key: variable.value() for key, variable in t.items()},
        centers=centers,
        apply_hard_locks=apply_hard_locks,
    )
    has_incumbent = not incumbent_errors and status not in {
        "Infeasible",
        "Unbounded",
        "Undefined",
    }
    rejected_candidate_center_count = 0
    if not has_incumbent:
        # CBC may expose an LP relaxation or otherwise invalid candidate.  Do
        # not let diagnostic variable values masquerade as a usable layout.
        rejected_candidate_center_count = len(centers)
        centers = {}
        placements = {}
        fractions = {}
    assignment = {
        function: int(inst.floor_of[location]) for function, location in centers.items()
    }
    objective = (
        _exact_objective(inst, centers, prepared.fixed_external_centers)
        if has_incumbent
        else float("nan")
    )

    stats = _base_model_stats(prepared)
    stats.update(
        {
            "n_q": len(q),
            "n_x": len(x),
            "n_w": len(w),
            "n_t": len(t),
            "n_y": len(y),
            "n_constraints": len(model.constraints),
            "n_variables": len(model.variables()),
            "n_variable_fixed_terms": variable_fixed_terms,
            "incumbent_validation_errors": incumbent_errors,
            "rejected_candidate_center_count": rejected_candidate_center_count,
        }
    )
    return Stage2BlockSolution(
        centers=centers,
        placements=placements,
        fractions=fractions,
        assignment=assignment,
        objective=objective,
        status=status,
        runtime_s=runtime,
        wall_runtime_s=perf_counter() - wall_start,
        has_incumbent=has_incumbent,
        best_bound=None,
        mip_gap=None,
        raw=model,
        model_stats=stats,
        log_path=str(log_path) if log_path is not None else None,
        fixed_fixed_offset=prepared.fixed_fixed_offset,
    )


def _add_pulp_hard_locks(model, pulp, inst, prepared, q, x, w, t) -> None:
    Fset = set(prepared.functions)
    external = prepared.fixed_external_centers
    for function in prepared.functions:
        if inst.window_required(function):
            windows = [
                location
                for location in prepared.occupancy_domain[function]
                if inst.is_window_location(location)
            ]
            model += (
                pulp.lpSum(w[function, location] for location in windows) >= 1
            ), f"window_{function}"

        center_location = inst.center_locked_to(function)
        if center_location is not None and (function, int(center_location)) in x:
            model += x[function, int(center_location)] == 1, f"center_lock_{function}"

        for required_location_raw in inst.covers_required(function):
            location = int(required_location_raw)
            if (function, location) in w:
                model += w[function, location] == 1, f"cover_{function}_{location}"
                model += (
                    t[function, location] >= inst.delta
                ), f"cover_fraction_{function}_{location}"

    for raw_f, raw_g in inst.same_floor_pairs():
        f, g = int(raw_f), int(raw_g)
        if f in Fset and g in Fset:
            for floor in prepared.block_floors:
                has_left = (f, floor) in q
                has_right = (g, floor) in q
                if not has_left and not has_right:
                    continue
                left = q[f, floor] if has_left else 0
                right = q[g, floor] if has_right else 0
                model += left == right, f"same_floor_{f}_{g}_{floor}"
        elif f in Fset and g in external:
            floor = int(inst.floor_of[external[g]])
            if (f, floor) in q:
                model += q[f, floor] == 1, f"same_floor_external_{f}_{g}"
        elif g in Fset and f in external:
            floor = int(inst.floor_of[external[f]])
            if (g, floor) in q:
                model += q[g, floor] == 1, f"same_floor_external_{g}_{f}"


def _solve_gurobi(
    inst: Instance,
    prepared: _PreparedBlock,
    *,
    apply_hard_locks: bool,
    time_limit: float,
    verbose: bool,
    log_path: Path | None,
    wall_start: float,
) -> Stage2BlockSolution:
    import gurobipy as gp
    from gurobipy import GRB

    F = prepared.functions
    N = prepared.locations
    model = gp.Model("stage2_joint_block")
    model.Params.OutputFlag = int(verbose or log_path is not None)
    model.Params.LogToConsole = int(verbose)
    if log_path is not None:
        model.Params.LogFile = str(log_path)
    model.Params.TimeLimit = time_limit

    q = model.addVars(
        [
            (function, floor)
            for function in F
            for floor in prepared.allowed_floors[function]
        ],
        vtype=GRB.BINARY,
        name="q",
    )
    x = model.addVars(
        [
            (function, location)
            for function in F
            for location in prepared.center_domain[function]
        ],
        vtype=GRB.BINARY,
        name="x",
    )
    w = model.addVars(
        [
            (function, location)
            for function in F
            for location in prepared.occupancy_domain[function]
        ],
        vtype=GRB.BINARY,
        name="w",
    )
    t = model.addVars(
        [
            (function, location)
            for function in F
            for location in prepared.occupancy_domain[function]
        ],
        lb=0,
        ub=1,
        name="t",
    )
    y = model.addVars(
        [
            (f, i, g, j)
            for f, g, _coefficient in prepared.relation_pairs
            for i in prepared.center_domain[f]
            for j in prepared.center_domain[g]
        ],
        lb=0,
        ub=1,
        name="y",
    )

    active_objective = gp.quicksum(
        coefficient * inst.dist(i, j) * y[f, i, g, j]
        for f, g, coefficient in prepared.relation_pairs
        for i in prepared.center_domain[f]
        for j in prepared.center_domain[g]
    )
    external_objective, variable_fixed_terms = _gurobi_external_objective(
        gp, inst, prepared, x
    )
    model.setObjective(
        active_objective + external_objective + prepared.fixed_fixed_offset,
        GRB.MINIMIZE,
    )

    for index, _reason in enumerate(prepared.infeasibility_reasons, start=1):
        model.addConstr(gp.LinExpr(0) == 1, name=f"known_infeasible_{index}")

    for function in F:
        model.addConstr(
            gp.quicksum(q[function, floor] for floor in prepared.allowed_floors[function])
            == 1,
            name=f"one_floor_{function}",
        )
        model.addConstr(
            gp.quicksum(x[function, location] for location in prepared.center_domain[function])
            == 1,
            name=f"one_center_{function}",
        )
        for floor in prepared.allowed_floors[function]:
            floor_centers = [
                location
                for location in prepared.center_domain[function]
                if int(inst.floor_of[location]) == floor
            ]
            model.addConstr(
                gp.quicksum(x[function, location] for location in floor_centers)
                == q[function, floor],
                name=f"center_floor_{function}_{floor}",
            )

        for location in prepared.occupancy_domain[function]:
            floor = int(inst.floor_of[location])
            model.addConstr(w[function, location] <= q[function, floor])
            model.addConstr(t[function, location] <= q[function, floor])
            model.addConstr(t[function, location] <= w[function, location])
            model.addConstr(t[function, location] >= inst.delta * w[function, location])
            if (function, location) in x:
                model.addConstr(x[function, location] <= w[function, location])
                gamma_ratio = min(
                    1.0,
                    inst.gamma * inst.area_function[function] / inst.area_location[location],
                )
                model.addConstr(
                    t[function, location] >= gamma_ratio * x[function, location]
                )

            neighbor_centers = [
                int(neighbor)
                for neighbor in inst.neighbors.get(location, [])
                if (function, int(neighbor)) in x
            ]
            own_center = x[function, location] if (function, location) in x else 0
            model.addConstr(
                w[function, location]
                <= own_center
                + gp.quicksum(x[function, neighbor] for neighbor in neighbor_centers)
            )

        model.addConstr(
            gp.quicksum(
                inst.area_location[location] * t[function, location]
                for location in prepared.occupancy_domain[function]
            )
            >= inst.area_function[function],
            name=f"area_{function}",
        )
        model.addConstr(
            gp.quicksum(
                w[function, location]
                for location in prepared.occupancy_domain[function]
            )
            <= inst.max_spread[function],
            name=f"spread_{function}",
        )

    for location in N:
        model.addConstr(
            gp.quicksum(
                t[function, location]
                for function in F
                if (function, location) in t
            )
            <= 1,
            name=f"fraction_capacity_{location}",
        )
        model.addConstr(
            gp.quicksum(
                x[function, location]
                for function in F
                if (function, location) in x
            )
            <= inst.max_centers[location],
            name=f"center_capacity_{location}",
        )
        model.addConstr(
            gp.quicksum(
                w[function, location]
                for function in F
                if (function, location) in w
            )
            <= inst.max_funcs_per_node[location],
            name=f"function_capacity_{location}",
        )

    for f, g, _coefficient in prepared.relation_pairs:
        model.addConstr(
            gp.quicksum(
                y[f, i, g, j]
                for i in prepared.center_domain[f]
                for j in prepared.center_domain[g]
            )
            == 1,
            name=f"sum_y_{f}_{g}",
        )
        for i in prepared.center_domain[f]:
            model.addConstr(
                x[f, i]
                == gp.quicksum(y[f, i, g, j] for j in prepared.center_domain[g]),
                name=f"xy_tie_{f}_{i}_{g}",
            )
            for j in prepared.center_domain[g]:
                model.addConstr(
                    x[f, i] + x[g, j] - y[f, i, g, j] <= 1,
                    name=f"linearize_{f}_{i}_{g}_{j}",
                )

    if apply_hard_locks:
        _add_gurobi_hard_locks(model, gp, inst, prepared, q, x, w, t)

    model.update()
    solve_start = perf_counter()
    model.optimize()
    runtime = perf_counter() - solve_start
    status = _gurobi_status_name(model.Status, GRB)

    centers, placements, fractions = _extract_gurobi_solution(
        prepared, x, w, t, model.SolCount
    )
    if model.SolCount > 0:
        incumbent_errors = _validate_extracted_incumbent(
            inst,
            prepared,
            q_values={key: variable.X for key, variable in q.items()},
            x_values={key: variable.X for key, variable in x.items()},
            w_values={key: variable.X for key, variable in w.items()},
            t_values={key: variable.X for key, variable in t.items()},
            centers=centers,
            apply_hard_locks=apply_hard_locks,
        )
    else:
        incumbent_errors = ["solver reported no incumbent"]
    has_incumbent = model.SolCount > 0 and not incumbent_errors
    rejected_candidate_center_count = 0
    if not has_incumbent:
        rejected_candidate_center_count = len(centers)
        centers = {}
        placements = {}
        fractions = {}
    assignment = {
        function: int(inst.floor_of[location]) for function, location in centers.items()
    }
    objective = (
        _exact_objective(inst, centers, prepared.fixed_external_centers)
        if has_incumbent
        else float("nan")
    )
    best_bound = _finite_solver_attribute(model, "ObjBound")
    # A gap is meaningful only for an incumbent accepted by the independent
    # application-level feasibility check.  The best bound remains useful even
    # when a solver candidate is rejected.
    mip_gap = _finite_solver_attribute(model, "MIPGap") if has_incumbent else None

    model.update()
    stats = _base_model_stats(prepared)
    stats.update(
        {
            "n_q": len(q),
            "n_x": len(x),
            "n_w": len(w),
            "n_t": len(t),
            "n_y": len(y),
            "n_constraints": int(model.NumConstrs),
            "n_variables": int(model.NumVars),
            "n_variable_fixed_terms": variable_fixed_terms,
            "incumbent_validation_errors": incumbent_errors,
            "rejected_candidate_center_count": rejected_candidate_center_count,
        }
    )
    return Stage2BlockSolution(
        centers=centers,
        placements=placements,
        fractions=fractions,
        assignment=assignment,
        objective=objective,
        status=status,
        runtime_s=runtime,
        wall_runtime_s=perf_counter() - wall_start,
        has_incumbent=has_incumbent,
        best_bound=best_bound,
        mip_gap=mip_gap,
        raw=model,
        model_stats=stats,
        log_path=str(log_path) if log_path is not None else None,
        fixed_fixed_offset=prepared.fixed_fixed_offset,
    )


def _add_gurobi_hard_locks(model, gp, inst, prepared, q, x, w, t) -> None:
    Fset = set(prepared.functions)
    external = prepared.fixed_external_centers
    for function in prepared.functions:
        if inst.window_required(function):
            windows = [
                location
                for location in prepared.occupancy_domain[function]
                if inst.is_window_location(location)
            ]
            model.addConstr(
                gp.quicksum(w[function, location] for location in windows) >= 1,
                name=f"window_{function}",
            )

        center_location = inst.center_locked_to(function)
        if center_location is not None and (function, int(center_location)) in x:
            model.addConstr(
                x[function, int(center_location)] == 1,
                name=f"center_lock_{function}",
            )

        for required_location_raw in inst.covers_required(function):
            location = int(required_location_raw)
            if (function, location) in w:
                model.addConstr(
                    w[function, location] == 1,
                    name=f"cover_{function}_{location}",
                )
                model.addConstr(
                    t[function, location] >= inst.delta,
                    name=f"cover_fraction_{function}_{location}",
                )

    for raw_f, raw_g in inst.same_floor_pairs():
        f, g = int(raw_f), int(raw_g)
        if f in Fset and g in Fset:
            for floor in prepared.block_floors:
                left = q[f, floor] if (f, floor) in q else gp.LinExpr(0)
                right = q[g, floor] if (g, floor) in q else gp.LinExpr(0)
                model.addConstr(left == right, name=f"same_floor_{f}_{g}_{floor}")
        elif f in Fset and g in external:
            floor = int(inst.floor_of[external[g]])
            if (f, floor) in q:
                model.addConstr(q[f, floor] == 1, name=f"same_floor_external_{f}_{g}")
        elif g in Fset and f in external:
            floor = int(inst.floor_of[external[f]])
            if (g, floor) in q:
                model.addConstr(q[g, floor] == 1, name=f"same_floor_external_{g}_{f}")


def _pulp_external_objective(pulp, inst, prepared, x):
    terms = []
    count = 0
    for function in prepared.functions:
        for external_function, external_location in prepared.fixed_external_centers.items():
            coefficient = float(inst.prox(function, external_function))
            if abs(coefficient) <= 1e-12:
                continue
            for location in prepared.center_domain[function]:
                terms.append(
                    coefficient
                    * inst.dist(location, external_location)
                    * x[function, location]
                )
                count += 1
    return pulp.lpSum(terms), count


def _gurobi_external_objective(gp, inst, prepared, x):
    terms = []
    count = 0
    for function in prepared.functions:
        for external_function, external_location in prepared.fixed_external_centers.items():
            coefficient = float(inst.prox(function, external_function))
            if abs(coefficient) <= 1e-12:
                continue
            for location in prepared.center_domain[function]:
                terms.append(
                    coefficient
                    * inst.dist(location, external_location)
                    * x[function, location]
                )
                count += 1
    return gp.quicksum(terms), count


def _validate_extracted_incumbent(
    inst: Instance,
    prepared: _PreparedBlock,
    *,
    q_values: Mapping[tuple[int, int], float | None],
    x_values: Mapping[tuple[int, int], float | None],
    w_values: Mapping[tuple[int, int], float | None],
    t_values: Mapping[tuple[int, int], float | None],
    centers: Mapping[int, int],
    apply_hard_locks: bool,
) -> list[str]:
    """Independently reject fractional or constraint-violating candidates.

    PuLP/CBC can expose LP-relaxation variable values when no integer incumbent
    was found.  Solver status alone is therefore insufficient.  This check is
    deliberately backend-independent and is also applied to Gurobi incumbents.
    """

    errors: list[str] = []
    tolerance = _FEASIBILITY_TOLERANCE

    for name, values in (("q", q_values), ("x", x_values), ("w", w_values)):
        for key, raw_value in values.items():
            if raw_value is None:
                errors.append(f"{name}{key} has no value")
                continue
            value = float(raw_value)
            if not math.isfinite(value) or min(abs(value), abs(value - 1.0)) > _BINARY_TOLERANCE:
                errors.append(f"{name}{key} is not integral: {value!r}")

    numeric_t: dict[tuple[int, int], float] = {}
    for key, raw_value in t_values.items():
        if raw_value is None:
            errors.append(f"t{key} has no value")
            continue
        value = float(raw_value)
        if not math.isfinite(value) or value < -tolerance or value > 1.0 + tolerance:
            errors.append(f"t{key} is outside [0,1]: {value!r}")
            continue
        numeric_t[key] = value

    if not _complete_centers(centers, prepared.functions):
        missing = sorted(set(prepared.functions) - set(centers))
        extra = sorted(set(centers) - set(prepared.functions))
        errors.append(f"center set is incomplete: missing={missing}, extra={extra}")

    selected_floor: dict[int, int] = {}
    for function in prepared.functions:
        floors = [
            floor
            for floor in prepared.allowed_floors[function]
            if q_values.get((function, floor)) is not None
            and float(q_values[function, floor]) > 0.5
        ]
        if len(floors) != 1:
            errors.append(
                f"function {function} selects {len(floors)} floors instead of one: {floors}"
            )
        else:
            selected_floor[function] = floors[0]

        selected_centers = [
            location
            for location in prepared.center_domain[function]
            if x_values.get((function, location)) is not None
            and float(x_values[function, location]) > 0.5
        ]
        if len(selected_centers) != 1:
            errors.append(
                f"function {function} selects {len(selected_centers)} centers instead of one: "
                f"{selected_centers}"
            )
            continue
        center = selected_centers[0]
        if centers.get(function) != center:
            errors.append(
                f"function {function} extracted center {centers.get(function)} does not match x center {center}"
            )
        center_floor = int(inst.floor_of[center])
        if function in selected_floor and center_floor != selected_floor[function]:
            errors.append(
                f"function {function} center floor {center_floor} differs from q floor "
                f"{selected_floor[function]}"
            )

        occupied = [
            location
            for location in prepared.occupancy_domain[function]
            if w_values.get((function, location)) is not None
            and float(w_values[function, location]) > 0.5
        ]
        for location in occupied:
            if int(inst.floor_of[location]) != center_floor:
                errors.append(
                    f"function {function} occupies location {location} on a different floor than center {center}"
                )
            allowed_centers = {
                int(candidate) for candidate in inst.neighbors.get(location, [])
            }
            if location != center and center not in allowed_centers:
                errors.append(
                    f"function {function} occupies non-neighbor location {location} from center {center}"
                )

        area = 0.0
        for location in prepared.occupancy_domain[function]:
            key = (function, location)
            w_value = w_values.get(key)
            t_value = numeric_t.get(key)
            if w_value is None or t_value is None:
                continue
            w_number = float(w_value)
            if t_value > w_number + tolerance:
                errors.append(f"t{key}={t_value:g} exceeds w{key}={w_number:g}")
            if w_number > 0.5 and t_value + tolerance < inst.delta:
                errors.append(
                    f"function {function} location {location} violates delta: "
                    f"t={t_value:g} < {inst.delta:g}"
                )
            if int(inst.floor_of[location]) != center_floor and t_value > tolerance:
                errors.append(
                    f"function {function} has positive fraction at location {location} outside its center floor"
                )
            area += inst.area_location[location] * t_value

        if area + tolerance < inst.area_function[function]:
            errors.append(
                f"function {function} has insufficient area: {area:g} < "
                f"{inst.area_function[function]:g}"
            )

        center_t = numeric_t.get((function, center))
        if center_t is not None:
            gamma_ratio = min(
                1.0,
                inst.gamma * inst.area_function[function] / inst.area_location[center],
            )
            if center_t + tolerance < gamma_ratio:
                errors.append(
                    f"function {function} center {center} violates gamma: "
                    f"t={center_t:g} < {gamma_ratio:g}"
                )

        spread = sum(
            float(w_values[function, location])
            for location in prepared.occupancy_domain[function]
            if w_values.get((function, location)) is not None
        )
        if spread > inst.max_spread[function] + tolerance:
            errors.append(
                f"function {function} exceeds spread: {spread:g} > {inst.max_spread[function]}"
            )

    for location in prepared.locations:
        fraction_total = sum(
            numeric_t.get((function, location), 0.0)
            for function in prepared.functions
        )
        if fraction_total > 1.0 + tolerance:
            errors.append(
                f"location {location} exceeds fraction capacity: {fraction_total:g} > 1"
            )
        center_total = sum(
            float(x_values[function, location])
            for function in prepared.functions
            if x_values.get((function, location)) is not None
        )
        if center_total > inst.max_centers[location] + tolerance:
            errors.append(
                f"location {location} exceeds center capacity: {center_total:g} > "
                f"{inst.max_centers[location]}"
            )
        function_total = sum(
            float(w_values[function, location])
            for function in prepared.functions
            if w_values.get((function, location)) is not None
        )
        if function_total > inst.max_funcs_per_node[location] + tolerance:
            errors.append(
                f"location {location} exceeds function capacity: {function_total:g} > "
                f"{inst.max_funcs_per_node[location]}"
            )

    if apply_hard_locks:
        _validate_hard_locks_on_candidate(
            inst,
            prepared,
            centers=centers,
            selected_floor=selected_floor,
            w_values=w_values,
            t_values=numeric_t,
            errors=errors,
        )

    return _deduplicate(errors)


def _validate_hard_locks_on_candidate(
    inst: Instance,
    prepared: _PreparedBlock,
    *,
    centers: Mapping[int, int],
    selected_floor: Mapping[int, int],
    w_values: Mapping[tuple[int, int], float | None],
    t_values: Mapping[tuple[int, int], float],
    errors: list[str],
) -> None:
    """Validate the floor and location locks against an extracted candidate."""

    active = set(prepared.functions)
    external = prepared.fixed_external_centers
    tolerance = _FEASIBILITY_TOLERANCE
    for function in prepared.functions:
        floor = selected_floor.get(function)
        center = centers.get(function)
        if floor is None or center is None:
            continue
        locked_floor = inst.locked_to_floor(function)
        if locked_floor is not None and floor != int(locked_floor):
            errors.append(
                f"function {function} violates locked floor {int(locked_floor)} with floor {floor}"
            )
        if floor in {int(value) for value in inst.forbidden_floors(function)}:
            errors.append(f"function {function} occupies forbidden floor {floor}")
        if inst.window_required(function):
            window_total = sum(
                float(w_values.get((function, location)) or 0.0)
                for location in prepared.occupancy_domain[function]
                if inst.is_window_location(location)
            )
            if window_total < 1.0 - tolerance:
                errors.append(f"function {function} has no occupied window location")
        center_lock = inst.center_locked_to(function)
        if center_lock is not None and center != int(center_lock):
            errors.append(
                f"function {function} center {center} violates required center {int(center_lock)}"
            )
        for required_location_raw in inst.covers_required(function):
            location = int(required_location_raw)
            w_value = w_values.get((function, location))
            t_value = t_values.get((function, location))
            if w_value is None or float(w_value) < 1.0 - _BINARY_TOLERANCE:
                errors.append(
                    f"function {function} does not cover required location {location}"
                )
            if t_value is None or t_value + tolerance < inst.delta:
                errors.append(
                    f"function {function} has insufficient fraction at required location {location}"
                )

    for raw_f, raw_g in inst.same_floor_pairs():
        f, g = int(raw_f), int(raw_g)
        if f in active and g in active:
            if f in selected_floor and g in selected_floor and selected_floor[f] != selected_floor[g]:
                errors.append(
                    f"same-floor pair ({f}, {g}) occupies floors "
                    f"{selected_floor[f]} and {selected_floor[g]}"
                )
        elif f in active and g in external and f in selected_floor:
            external_floor = int(inst.floor_of[external[g]])
            if selected_floor[f] != external_floor:
                errors.append(
                    f"same-floor pair ({f}, {g}) occupies floors "
                    f"{selected_floor[f]} and {external_floor}"
                )
        elif g in active and f in external and g in selected_floor:
            external_floor = int(inst.floor_of[external[f]])
            if selected_floor[g] != external_floor:
                errors.append(
                    f"same-floor pair ({f}, {g}) occupies floors "
                    f"{external_floor} and {selected_floor[g]}"
                )


def _extract_pulp_solution(prepared, x, w, t):
    centers: dict[int, int] = {}
    placements: dict[int, list[int]] = {function: [] for function in prepared.functions}
    fractions: dict[tuple[int, int], float] = {}
    for function in prepared.functions:
        selected_centers = []
        for location in prepared.center_domain[function]:
            value = x[function, location].value()
            if value is not None and value > 0.5:
                selected_centers.append(location)
        if len(selected_centers) == 1:
            centers[function] = selected_centers[0]

        for location in prepared.occupancy_domain[function]:
            w_value = w[function, location].value()
            t_value = t[function, location].value()
            if w_value is not None and w_value > 0.5:
                placements[function].append(location)
            if t_value is not None and t_value > 1e-6:
                fractions[function, location] = float(t_value)
    return centers, placements, fractions


def _extract_gurobi_solution(prepared, x, w, t, solution_count):
    centers: dict[int, int] = {}
    placements: dict[int, list[int]] = {function: [] for function in prepared.functions}
    fractions: dict[tuple[int, int], float] = {}
    if solution_count <= 0:
        return centers, placements, fractions

    for function in prepared.functions:
        selected_centers = [
            location
            for location in prepared.center_domain[function]
            if x[function, location].X > 0.5
        ]
        if len(selected_centers) == 1:
            centers[function] = selected_centers[0]
        for location in prepared.occupancy_domain[function]:
            if w[function, location].X > 0.5:
                placements[function].append(location)
            if t[function, location].X > 1e-6:
                fractions[function, location] = float(t[function, location].X)
    return centers, placements, fractions


def _fixed_fixed_offset(inst: Instance, fixed_centers: Mapping[int, int]) -> float:
    total = 0.0
    functions = sorted(fixed_centers)
    for position, function in enumerate(functions):
        for other in functions[position + 1 :]:
            coefficient = float(inst.prox(function, other))
            if abs(coefficient) > 1e-12:
                total += coefficient * inst.dist(
                    fixed_centers[function], fixed_centers[other]
                )
    return total


def _exact_objective(
    inst: Instance,
    variable_centers: Mapping[int, int],
    fixed_centers: Mapping[int, int],
) -> float:
    centers = {int(function): int(location) for function, location in fixed_centers.items()}
    centers.update(
        {int(function): int(location) for function, location in variable_centers.items()}
    )
    total = 0.0
    functions = sorted(centers)
    for position, function in enumerate(functions):
        for other in functions[position + 1 :]:
            coefficient = float(inst.prox(function, other))
            if abs(coefficient) > 1e-12:
                total += coefficient * inst.dist(centers[function], centers[other])
    return total


def _complete_centers(centers: Mapping[int, int], functions: Sequence[int]) -> bool:
    return set(centers) == set(functions)


def _base_model_stats(prepared: _PreparedBlock) -> dict[str, Any]:
    return {
        "n_functions": len(prepared.functions),
        "n_locations": len(prepared.locations),
        "n_block_floors": len(prepared.block_floors),
        "n_relation_pairs": len(prepared.relation_pairs),
        "n_fixed_external_centers": len(prepared.fixed_external_centers),
        "fixed_fixed_offset": prepared.fixed_fixed_offset,
        "allowed_floors_by_function": {
            str(function): list(floors)
            for function, floors in prepared.allowed_floors.items()
        },
        "center_domain_sizes": {
            str(function): len(domain)
            for function, domain in prepared.center_domain.items()
        },
        "occupancy_domain_sizes": {
            str(function): len(domain)
            for function, domain in prepared.occupancy_domain.items()
        },
        "infeasibility_reasons": list(prepared.infeasibility_reasons),
    }


def _solver_log_path(
    log_dir: str | Path | None,
    backend: str,
    log_tag: str | None,
) -> Path | None:
    if log_dir is None:
        return None
    safe_tag = "".join(
        character if character.isalnum() or character in {"-", "_", "."} else "_"
        for character in (log_tag or "block")
    )
    path = Path(log_dir) / f"{backend}_{safe_tag}.log"
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def _gurobi_status_name(status_code: int, GRB) -> str:
    names = {
        GRB.OPTIMAL: "Optimal",
        GRB.INFEASIBLE: "Infeasible",
        GRB.INF_OR_UNBD: "InfOrUnbd",
        GRB.UNBOUNDED: "Unbounded",
        GRB.TIME_LIMIT: "TimeLimit",
        GRB.SUBOPTIMAL: "Suboptimal",
        GRB.INTERRUPTED: "Interrupted",
    }
    return names.get(status_code, f"Status_{status_code}")


def _finite_solver_attribute(model, name: str) -> float | None:
    try:
        value = float(getattr(model, name))
    except Exception:  # Gurobi raises its own error type for unavailable attributes.
        return None
    return value if math.isfinite(value) and abs(value) < 1e100 else None


def _deduplicate(values: Sequence[str]) -> list[str]:
    return list(dict.fromkeys(values))
