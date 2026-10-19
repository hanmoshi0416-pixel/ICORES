"""
Stage 1 MILP — assign functions to floors.

Implements equations (6.1)-(6.12) of Kvillum & Vigerust (2018).

Backend: PuLP (wraps CBC, Gurobi, CPLEX). Install via `pip install pulp`.
"""
from __future__ import annotations
from dataclasses import dataclass
from collections.abc import Sequence
import math
from typing import Any
from .data import Instance


@dataclass
class Stage1Solution:
    assignment: dict[int, int]           # function -> floor
    objective:  float
    status:     str
    runtime_s:  float
    raw:        Any = None
    has_incumbent: bool = False
    incumbent_validation_errors: list[str] | None = None


def _extract_binary_assignment(
    values,
    functions: Sequence[int],
    floors: Sequence[int],
    *,
    tolerance: float = 1e-5,
) -> tuple[dict[int, int], list[str]]:
    """Accept a Stage 1 incumbent only when every p variable is truly binary."""
    assignment: dict[int, int] = {}
    errors: list[str] = []
    for function in functions:
        row: list[tuple[int, float]] = []
        missing = False
        for floor in floors:
            raw_value = values(function, floor)
            if raw_value is None:
                missing = True
                continue
            value = float(raw_value)
            if not math.isfinite(value):
                errors.append(f"p[{function},{floor}] is non-finite")
                continue
            row.append((floor, value))
            if min(abs(value), abs(value - 1.0)) > tolerance:
                errors.append(f"p[{function},{floor}]={value:.8g} is fractional")
        if missing:
            errors.append(f"function {function} has an undefined p value")
            continue
        selected = [floor for floor, value in row if abs(value - 1.0) <= tolerance]
        if len(selected) != 1:
            errors.append(
                f"function {function} has {len(selected)} selected floors; expected exactly one"
            )
        else:
            assignment[function] = selected[0]
    if errors:
        assignment = {}
    if len(errors) > 25:
        omitted = len(errors) - 25
        errors = errors[:25] + [f"{omitted} additional binary-value errors omitted"]
    return assignment, errors


def _validate_pulp_incumbent(model, assignment_errors: list[str], *, tolerance: float = 1e-5) -> list[str]:
    errors = list(assignment_errors)
    for name, constraint in model.constraints.items():
        try:
            valid = constraint.valid(tolerance)
        except (TypeError, ValueError):
            valid = False
        if not valid:
            errors.append(f"constraint {name} is violated or undefined")
            if len(errors) >= 25:
                errors.append("additional incumbent validation errors omitted")
                break
    if len(errors) > 26:
        errors = errors[:25] + ["additional incumbent validation errors omitted"]
    return errors


def solve_stage1(
    inst: Instance,
    *,
    time_limit: int = 600,
    backend: str = "pulp",
    verbose: bool = False,
    formulation: str = "floor",
    max_floor_utilization: float = 1.0,
    forbidden_floor_groups: Sequence[tuple[int, Sequence[int]]] | None = None,
) -> Stage1Solution:
    """
    Stage 1 model (6.1)-(6.12):
        min  sum_{f<g, e, d}  P_{fg} * D^E_{e,d} * v_{f,e,g,d}
        s.t.
          sum_e p_{f,e} = 1                            (6.8)
          p_{f,e} + p_{g,d} - v_{f,e,g,d} <= 1         (6.7)  linearize
          sum_{e,d} v_{f,e,g,d} = 1                    (6.10) valid ineq.
          sum_f A_f * p_{f,e} <= u * sum_{i in Ne} Q_i (6.6) capacity/reserve
        plus Table 8.3 lock constraints.

    v is relaxed to continuous in [0,1] per thesis §6.2.4.
    ``max_floor_utilization`` is ``u`` (1.0 preserves the original model).
    Each ``forbidden_floor_groups`` entry adds a no-good cut that prevents all
    listed functions from appearing together on the specified floor.
    """
    if not 0 < max_floor_utilization <= 1:
        raise ValueError("max_floor_utilization must be in (0, 1]")
    no_good_groups = _normalize_forbidden_floor_groups(inst, forbidden_floor_groups)

    if formulation in ("paper", "paper_relaxed"):
        if backend == "pulp":
            return _solve_stage1_paper_pulp(
                inst,
                time_limit=time_limit,
                verbose=verbose,
                max_floor_utilization=max_floor_utilization,
                forbidden_floor_groups=no_good_groups,
            )
        elif backend == "gurobi":
            return _solve_stage1_paper_gurobi(
                inst,
                time_limit=time_limit,
                verbose=verbose,
                max_floor_utilization=max_floor_utilization,
                forbidden_floor_groups=no_good_groups,
            )
        else:
            raise ValueError(f"Unknown backend: {backend}")

    if formulation not in ("floor", "simplified"):
        raise ValueError(f"Unknown Stage 1 formulation: {formulation}")

    if backend == "pulp":
        return _solve_stage1_pulp(
            inst,
            time_limit=time_limit,
            verbose=verbose,
            max_floor_utilization=max_floor_utilization,
            forbidden_floor_groups=no_good_groups,
        )
    elif backend == "gurobi":
        return _solve_stage1_gurobi(
            inst,
            time_limit=time_limit,
            verbose=verbose,
            max_floor_utilization=max_floor_utilization,
            forbidden_floor_groups=no_good_groups,
        )
    else:
        raise ValueError(f"Unknown backend: {backend}")


def _normalize_forbidden_floor_groups(
    inst: Instance,
    groups: Sequence[tuple[int, Sequence[int]]] | None,
) -> list[tuple[int, tuple[int, ...]]]:
    """Validate and de-duplicate Stage 1 no-good floor combinations."""
    normalized: list[tuple[int, tuple[int, ...]]] = []
    seen: set[tuple[int, tuple[int, ...]]] = set()
    valid_functions = set(inst.functions)
    for raw_floor, raw_functions in groups or ():
        floor = int(raw_floor)
        functions = tuple(sorted({int(function) for function in raw_functions}))
        if floor not in inst.floors:
            raise ValueError(f"no-good cut refers to unknown floor {floor}")
        unknown = sorted(set(functions) - valid_functions)
        if unknown:
            raise ValueError(f"no-good cut refers to unknown functions: {unknown}")
        if not functions:
            raise ValueError("no-good cut must contain at least one function")
        key = (floor, functions)
        if key not in seen:
            normalized.append(key)
            seen.add(key)
    return normalized


def _add_stage1_pulp_no_good_cuts(m, pulp, p, groups) -> None:
    for index, (floor, functions) in enumerate(groups, start=1):
        m += (
            pulp.lpSum(p[function, floor] for function in functions)
            <= len(functions) - 1
        ), f"nogood_floor_{floor}_{index}"


def _solve_stage1_pulp(
    inst: Instance,
    *,
    time_limit: int,
    verbose: bool,
    max_floor_utilization: float,
    forbidden_floor_groups,
) -> Stage1Solution:
    import pulp, time
    F, E = inst.functions, inst.floors
    DE = inst.floor_distance
    P = inst.proximity_matrix

    m = pulp.LpProblem("stage1", pulp.LpMinimize)
    p = {(f, e): pulp.LpVariable(f"p_{f}_{e}", cat="Binary") for f in F for e in E}

    pairs = [(f, g) for f in F for g in F if f < g and P[f - 1, g - 1] > 0]
    v = {(f, e, g, d): pulp.LpVariable(f"v_{f}_{e}_{g}_{d}", lowBound=0, upBound=1,
                                        cat="Continuous")
         for (f, g) in pairs for e in E for d in E}

    # (6.1)
    m += pulp.lpSum(P[f - 1, g - 1] * DE[e - 1, d - 1] * v[f, e, g, d]
                    for (f, g) in pairs for e in E for d in E)

    # (6.8)
    for f in F:
        m += pulp.lpSum(p[f, e] for e in E) == 1, f"one_floor_{f}"
    # (6.7)
    for (f, g) in pairs:
        for e in E:
            for d in E:
                m += p[f, e] + p[g, d] - v[f, e, g, d] <= 1, f"lin_{f}_{e}_{g}_{d}"
        # (6.10)
        m += pulp.lpSum(v[f, e, g, d] for e in E for d in E) == 1, f"sumv_{f}_{g}"

    # (6.6) floor capacity
    total_loc_area = {e: sum(inst.area_location[i]
                              for i in inst.locations_on_floor(e)) for e in E}
    for e in E:
        m += pulp.lpSum(inst.area_function[f] * p[f, e] for f in F) \
             <= max_floor_utilization * total_loc_area[e], f"cap_{e}"

    _add_stage1_pulp_no_good_cuts(m, pulp, p, forbidden_floor_groups)

    # Lock constraints (Table 8.3)
    for f in F:
        lf = inst.locked_to_floor(f)
        if lf is not None:
            m += p[f, lf] == 1, f"lockfloor_{f}"
        for e in inst.forbidden_floors(f):
            m += p[f, e] == 0, f"notin_{f}_{e}"
        if inst.window_required(f):
            fw = {inst.floor_of[loc] for loc in inst.window_locations}
            for e in E:
                if e not in fw:
                    m += p[f, e] == 0, f"window_{f}_{e}"
        lc = inst.center_locked_to(f)
        if lc is not None:
            m += p[f, inst.floor_of[lc]] == 1, f"centerin_{f}"
        for loc in inst.covers_required(f):
            m += p[f, inst.floor_of[loc]] == 1, f"covers_{f}_{loc}"

    for (f, g) in inst.same_floor_pairs():
        for e in E:
            m += p[f, e] == p[g, e], f"sameflr_{f}_{g}_{e}"

    solver = pulp.PULP_CBC_CMD(msg=int(verbose), timeLimit=time_limit)
    t0 = time.time()
    m.solve(solver)
    runtime = time.time() - t0

    status = pulp.LpStatus[m.status]
    assignment, extraction_errors = _extract_binary_assignment(
        lambda function, floor: p[function, floor].value(), F, E
    )
    incumbent_errors = _validate_pulp_incumbent(m, extraction_errors)
    if status in {"Infeasible", "Unbounded", "Undefined"}:
        incumbent_errors.insert(0, f"solver status {status} has no usable incumbent")
    has_incumbent = not incumbent_errors and len(assignment) == len(F)
    if not has_incumbent:
        assignment = {}

    return Stage1Solution(
        assignment=assignment,
        objective=(
            float(pulp.value(m.objective))
            if has_incumbent and m.objective is not None and pulp.value(m.objective) is not None
            else float("nan")
        ),
        status=status,
        runtime_s=runtime,
        raw=m,
        has_incumbent=has_incumbent,
        incumbent_validation_errors=incumbent_errors,
    )


def _solve_stage1_paper_pulp(
    inst: Instance,
    *,
    time_limit: int,
    verbose: bool,
    max_floor_utilization: float,
    forbidden_floor_groups,
) -> Stage1Solution:
    """Paper-faithful relaxed Stage 1 model (6.1)-(6.15)."""
    import pulp, time

    F, N, E = inst.functions, inst.locations, inst.floors
    DE = inst.floor_distance
    P = inst.proximity_matrix

    m = pulp.LpProblem("stage1_paper_relaxed", pulp.LpMinimize)
    x = {
        (f, i): pulp.LpVariable(f"x_{f}_{i}", lowBound=0, upBound=1)
        for f in F
        for i in N
    }
    w = {
        (f, i): pulp.LpVariable(f"w_{f}_{i}", lowBound=0, upBound=1)
        for f in F
        for i in N
    }
    t = {
        (f, i): pulp.LpVariable(f"t_{f}_{i}", lowBound=0, upBound=1)
        for f in F
        for i in N
    }
    p = {(f, e): pulp.LpVariable(f"p_{f}_{e}", cat="Binary") for f in F for e in E}

    pairs = [(f, g) for f in F for g in F if f < g and P[f - 1, g - 1] > 0]
    v = {
        (f, e, g, d): pulp.LpVariable(f"v_{f}_{e}_{g}_{d}", lowBound=0, upBound=1)
        for (f, g) in pairs
        for e in E
        for d in E
    }

    # (6.1)
    m += pulp.lpSum(
        P[f - 1, g - 1] * DE[e - 1, d - 1] * v[f, e, g, d]
        for (f, g) in pairs
        for e in E
        for d in E
    )

    for f in F:
        # (6.2)
        m += pulp.lpSum(x[f, i] for i in N) == 1, f"one_center_relaxed_{f}"
        for i in N:
            # (6.3)
            m += x[f, i] - w[f, i] <= 0, f"xw_{f}_{i}"
            nb = [j for j in inst.neighbors.get(i, []) if j in N]
            # (6.4)
            m += w[f, i] <= x[f, i] + pulp.lpSum(x[f, j] for j in nb), f"nb_{f}_{i}"

    for i in N:
        # (6.5)
        m += pulp.lpSum(t[f, i] for f in F) <= 1, f"node_frac_cap_{i}"

    for e in E:
        locs = inst.locations_on_floor(e)
        # (6.6)
        m += (
            pulp.lpSum(inst.area_function[f] * x[f, i] for f in F for i in locs)
            <= max_floor_utilization * pulp.lpSum(inst.area_location[i] for i in locs)
        ), f"floor_area_{e}"

    for (f, g) in pairs:
        for e in E:
            for d in E:
                # (6.7)
                m += p[f, e] + p[g, d] - v[f, e, g, d] <= 1, f"lin_{f}_{e}_{g}_{d}"
        # (6.10)
        m += pulp.lpSum(v[f, e, g, d] for e in E for d in E) == 1, f"sumv_{f}_{g}"

    for f in F:
        # (6.8)
        m += pulp.lpSum(p[f, e] for e in E) == 1, f"one_floor_{f}"
        for e in E:
            locs = inst.locations_on_floor(e)
            # (6.9)
            m += p[f, e] <= pulp.lpSum(x[f, i] for i in locs), f"px_{f}_{e}"

    _add_stage1_pulp_locks(m, pulp, inst, F, E, p)
    _add_stage1_pulp_no_good_cuts(m, pulp, p, forbidden_floor_groups)

    solver = pulp.PULP_CBC_CMD(msg=int(verbose), timeLimit=time_limit)
    t0 = time.time()
    m.solve(solver)
    runtime = time.time() - t0

    status = pulp.LpStatus[m.status]
    assignment, extraction_errors = _extract_binary_assignment(
        lambda function, floor: p[function, floor].value(), F, E
    )
    incumbent_errors = _validate_pulp_incumbent(m, extraction_errors)
    if status in {"Infeasible", "Unbounded", "Undefined"}:
        incumbent_errors.insert(0, f"solver status {status} has no usable incumbent")
    has_incumbent = not incumbent_errors and len(assignment) == len(F)
    if not has_incumbent:
        assignment = {}

    return Stage1Solution(
        assignment=assignment,
        objective=(
            float(pulp.value(m.objective))
            if has_incumbent and m.objective is not None and pulp.value(m.objective) is not None
            else float("nan")
        ),
        status=status,
        runtime_s=runtime,
        raw=m,
        has_incumbent=has_incumbent,
        incumbent_validation_errors=incumbent_errors,
    )


def _add_stage1_pulp_locks(m, pulp, inst: Instance, F: list[int], E: list[int], p) -> None:
    for f in F:
        lf = inst.locked_to_floor(f)
        if lf is not None:
            m += p[f, lf] == 1, f"lockfloor_{f}"
        for e in inst.forbidden_floors(f):
            m += p[f, e] == 0, f"notin_{f}_{e}"
        if inst.window_required(f):
            fw = {inst.floor_of[loc] for loc in inst.window_locations}
            for e in E:
                if e not in fw:
                    m += p[f, e] == 0, f"window_{f}_{e}"
        lc = inst.center_locked_to(f)
        if lc is not None:
            m += p[f, inst.floor_of[lc]] == 1, f"centerin_{f}"
        for loc in inst.covers_required(f):
            m += p[f, inst.floor_of[loc]] == 1, f"covers_{f}_{loc}"

    for (f, g) in inst.same_floor_pairs():
        for e in E:
            m += p[f, e] == p[g, e], f"sameflr_{f}_{g}_{e}"


def _solve_stage1_gurobi(
    inst: Instance,
    *,
    time_limit: int,
    verbose: bool,
    max_floor_utilization: float,
    forbidden_floor_groups,
) -> Stage1Solution:
    import gurobipy as gp
    from gurobipy import GRB
    import time
    F, E = inst.functions, inst.floors
    P, DE = inst.proximity_matrix, inst.floor_distance

    m = gp.Model("stage1")
    m.Params.OutputFlag = int(verbose)
    m.Params.TimeLimit = time_limit

    p = m.addVars([(f, e) for f in F for e in E], vtype=GRB.BINARY, name="p")
    pairs = [(f, g) for f in F for g in F if f < g and P[f - 1, g - 1] > 0]
    v = m.addVars([(f, e, g, d) for (f, g) in pairs for e in E for d in E],
                  lb=0, ub=1, vtype=GRB.CONTINUOUS, name="v")

    m.setObjective(gp.quicksum(P[f - 1, g - 1] * DE[e - 1, d - 1] * v[f, e, g, d]
                                for (f, g) in pairs for e in E for d in E),
                    GRB.MINIMIZE)
    m.addConstrs((p.sum(f, "*") == 1 for f in F))
    for (f, g) in pairs:
        m.addConstrs((p[f, e] + p[g, d] - v[f, e, g, d] <= 1
                      for e in E for d in E))
        m.addConstr(gp.quicksum(v[f, e, g, d] for e in E for d in E) == 1)

    tot = {e: sum(inst.area_location[i] for i in inst.locations_on_floor(e)) for e in E}
    for e in E:
        m.addConstr(
            gp.quicksum(inst.area_function[f] * p[f, e] for f in F)
            <= max_floor_utilization * tot[e]
        )

    for floor, functions in forbidden_floor_groups:
        m.addConstr(gp.quicksum(p[function, floor] for function in functions) <= len(functions) - 1)

    for f in F:
        lf = inst.locked_to_floor(f)
        if lf is not None: m.addConstr(p[f, lf] == 1)
        for e in inst.forbidden_floors(f): m.addConstr(p[f, e] == 0)
        if inst.window_required(f):
            fw = {inst.floor_of[loc] for loc in inst.window_locations}
            for e in E:
                if e not in fw: m.addConstr(p[f, e] == 0)
        lc = inst.center_locked_to(f)
        if lc is not None: m.addConstr(p[f, inst.floor_of[lc]] == 1)
        for loc in inst.covers_required(f):
            m.addConstr(p[f, inst.floor_of[loc]] == 1)

    for (f, g) in inst.same_floor_pairs():
        for e in E:
            m.addConstr(p[f, e] == p[g, e])

    t0 = time.time(); m.optimize(); rt = time.time() - t0
    status = {GRB.OPTIMAL: "Optimal", GRB.TIME_LIMIT: "TimeLimit",
              GRB.SUBOPTIMAL: "Suboptimal",
              GRB.INFEASIBLE: "Infeasible"}.get(m.Status, f"Status_{m.Status}")
    assignment = {}
    if m.SolCount > 0:
        assignment = {f: e for f in F for e in E if p[f, e].X > 0.5}
    has_incumbent = m.SolCount > 0 and len(assignment) == len(F)
    incumbent_errors = [] if has_incumbent else ["Gurobi returned no complete integer incumbent"]
    return Stage1Solution(
        assignment=assignment,
        objective=m.ObjVal if has_incumbent else float("nan"),
        status=status, runtime_s=rt, raw=m,
        has_incumbent=has_incumbent,
        incumbent_validation_errors=incumbent_errors,
    )


def _solve_stage1_paper_gurobi(
    inst: Instance,
    *,
    time_limit: int,
    verbose: bool,
    max_floor_utilization: float,
    forbidden_floor_groups,
) -> Stage1Solution:
    """Gurobi backend for the paper-faithful relaxed Stage 1 model."""
    import time

    import gurobipy as gp
    from gurobipy import GRB

    F, N, E = inst.functions, inst.locations, inst.floors
    P, DE = inst.proximity_matrix, inst.floor_distance

    m = gp.Model("stage1_paper_relaxed")
    m.Params.OutputFlag = int(verbose)
    m.Params.TimeLimit = time_limit

    x = m.addVars([(f, i) for f in F for i in N], lb=0, ub=1, name="x")
    w = m.addVars([(f, i) for f in F for i in N], lb=0, ub=1, name="w")
    t = m.addVars([(f, i) for f in F for i in N], lb=0, ub=1, name="t")
    p = m.addVars([(f, e) for f in F for e in E], vtype=GRB.BINARY, name="p")
    pairs = [(f, g) for f in F for g in F if f < g and P[f - 1, g - 1] > 0]
    v = m.addVars(
        [(f, e, g, d) for (f, g) in pairs for e in E for d in E],
        lb=0,
        ub=1,
        name="v",
    )

    m.setObjective(
        gp.quicksum(
            P[f - 1, g - 1] * DE[e - 1, d - 1] * v[f, e, g, d]
            for (f, g) in pairs
            for e in E
            for d in E
        ),
        GRB.MINIMIZE,
    )

    m.addConstrs((gp.quicksum(x[f, i] for i in N) == 1 for f in F), name="one_center_relaxed")
    m.addConstrs((x[f, i] - w[f, i] <= 0 for f in F for i in N), name="xw")
    for f in F:
        for i in N:
            nb = [j for j in inst.neighbors.get(i, []) if j in N]
            m.addConstr(w[f, i] <= x[f, i] + gp.quicksum(x[f, j] for j in nb), name=f"nb_{f}_{i}")

    m.addConstrs((gp.quicksum(t[f, i] for f in F) <= 1 for i in N), name="node_frac_cap")
    for e in E:
        locs = inst.locations_on_floor(e)
        m.addConstr(
            gp.quicksum(inst.area_function[f] * x[f, i] for f in F for i in locs)
            <= max_floor_utilization * gp.quicksum(inst.area_location[i] for i in locs),
            name=f"floor_area_{e}",
        )

    for (f, g) in pairs:
        m.addConstrs(
            (p[f, e] + p[g, d] - v[f, e, g, d] <= 1 for e in E for d in E),
            name=f"lin_{f}_{g}",
        )
        m.addConstr(gp.quicksum(v[f, e, g, d] for e in E for d in E) == 1, name=f"sumv_{f}_{g}")

    m.addConstrs((gp.quicksum(p[f, e] for e in E) == 1 for f in F), name="one_floor")
    for f in F:
        for e in E:
            locs = inst.locations_on_floor(e)
            m.addConstr(p[f, e] <= gp.quicksum(x[f, i] for i in locs), name=f"px_{f}_{e}")

    _add_stage1_gurobi_locks(m, inst, F, E, p)
    for floor, functions in forbidden_floor_groups:
        m.addConstr(gp.quicksum(p[function, floor] for function in functions) <= len(functions) - 1)

    t0 = time.time()
    m.optimize()
    rt = time.time() - t0

    status = {
        GRB.OPTIMAL: "Optimal",
        GRB.TIME_LIMIT: "TimeLimit",
        GRB.SUBOPTIMAL: "Suboptimal",
        GRB.INFEASIBLE: "Infeasible",
    }.get(m.Status, f"Status_{m.Status}")
    assignment = {}
    if m.SolCount > 0:
        assignment = {f: e for f in F for e in E if p[f, e].X > 0.5}
    has_incumbent = m.SolCount > 0 and len(assignment) == len(F)
    incumbent_errors = [] if has_incumbent else ["Gurobi returned no complete integer incumbent"]

    return Stage1Solution(
        assignment=assignment,
        objective=m.ObjVal if has_incumbent else float("nan"),
        status=status,
        runtime_s=rt,
        raw=m,
        has_incumbent=has_incumbent,
        incumbent_validation_errors=incumbent_errors,
    )


def _add_stage1_gurobi_locks(m, inst: Instance, F: list[int], E: list[int], p) -> None:
    for f in F:
        lf = inst.locked_to_floor(f)
        if lf is not None:
            m.addConstr(p[f, lf] == 1)
        for e in inst.forbidden_floors(f):
            m.addConstr(p[f, e] == 0)
        if inst.window_required(f):
            fw = {inst.floor_of[loc] for loc in inst.window_locations}
            for e in E:
                if e not in fw:
                    m.addConstr(p[f, e] == 0)
        lc = inst.center_locked_to(f)
        if lc is not None:
            m.addConstr(p[f, inst.floor_of[lc]] == 1)
        for loc in inst.covers_required(f):
            m.addConstr(p[f, inst.floor_of[loc]] == 1)

    for (f, g) in inst.same_floor_pairs():
        for e in E:
            m.addConstr(p[f, e] == p[g, e])
