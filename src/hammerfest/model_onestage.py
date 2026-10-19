"""
Global one-stage MILP from Chapter 5.

Implements equations (5.1)-(5.19) of Kvillum & Vigerust (2018) over all
selected functions and locations at once. Hammerfest-specific Table 8.3 locks
can be applied as additional preprocessing constraints.
"""
from __future__ import annotations
from hammerfest.portable_solver import make_solver

from dataclasses import dataclass
from typing import Any, Sequence

from .data import Instance
from .gurobi_runtime import new_gurobi_model_with_wls_retry


MatrixLike = Sequence[Sequence[float]]


@dataclass
class OneStageSolution:
    centers: dict[int, int]
    placements: dict[int, list[int]]
    fractions: dict[tuple[int, int], float]
    assignment: dict[int, int]
    objective: float
    status: str
    runtime_s: float
    raw: Any = None

    def is_complete(self, functions: Sequence[int]) -> bool:
        return set(self.centers) == set(functions)


def solve_onestage(
    inst: Instance,
    *,
    functions: Sequence[int] | None = None,
    locations: Sequence[int] | None = None,
    proximity_matrices: Sequence[MatrixLike] | None = None,
    alpha: Sequence[float] | None = None,
    apply_locks: bool = True,
    time_limit: int = 3600,
    threads: int = 4,
    mip_gap: float | None = None,
    mip_focus: int | None = None,
    method: int | None = None,
    node_method: int | None = None,
    soft_mem_limit_gb: float | None = None,
    backend: str = "pulp",
    verbose: bool = False,
    warm_start_centers: dict[int, int] | None = None,
    warm_start_placements: dict[int, list[int]] | None = None,
    warm_start_fractions: dict[tuple[int, int], float] | None = None,
) -> OneStageSolution:
    """
    Solve the Chapter 5 model.

    The optional function/location subsets are for Chapter 7 technical-study
    instances and smoke tests. With all 57 functions and 88 locations the model
    is intentionally very large, as discussed in the thesis.
    """
    F = list(functions) if functions is not None else list(inst.functions)
    N = list(locations) if locations is not None else list(inst.locations)
    pairs = _weighted_relation_pairs(inst, F, proximity_matrices, alpha)

    if backend == "pulp":
        return _solve_onestage_pulp(
            inst,
            F,
            N,
            pairs,
            apply_locks=apply_locks,
            time_limit=time_limit,
            threads=threads,
            mip_gap=mip_gap,
            verbose=verbose,
        )
    if backend == "gurobi":
        return _solve_onestage_gurobi(
            inst,
            F,
            N,
            pairs,
            apply_locks=apply_locks,
            time_limit=time_limit,
            threads=threads,
            mip_gap=mip_gap,
            mip_focus=mip_focus,
            method=method,
            node_method=node_method,
            soft_mem_limit_gb=soft_mem_limit_gb,
            verbose=verbose,
            warm_start_centers=warm_start_centers or {},
            warm_start_placements=warm_start_placements or {},
            warm_start_fractions=warm_start_fractions or {},
        )
    raise ValueError(f"Unknown backend: {backend}")


def _weighted_relation_pairs(
    inst: Instance,
    functions: Sequence[int],
    proximity_matrices: Sequence[MatrixLike] | None,
    alpha: Sequence[float] | None,
) -> list[tuple[int, int, float]]:
    matrices = list(proximity_matrices) if proximity_matrices is not None else [inst.proximity_matrix]
    if alpha is None:
        weights = list(inst.alpha_r) if len(inst.alpha_r) == len(matrices) else [1.0] * len(matrices)
    else:
        weights = list(alpha)
    if len(weights) != len(matrices):
        raise ValueError(f"alpha has length {len(weights)} but {len(matrices)} proximity matrices were provided")

    pairs: list[tuple[int, int, float]] = []
    F = list(functions)
    for pos, f in enumerate(F):
        for g in F[pos + 1 :]:
            coeff = 0.0
            for weight, matrix in zip(weights, matrices):
                coeff += float(weight) * float(matrix[f - 1][g - 1])
            if abs(coeff) > 1e-12:
                pairs.append((f, g, coeff))
    return pairs


def _solve_onestage_pulp(
    inst: Instance,
    F: list[int],
    N: list[int],
    pairs: list[tuple[int, int, float]],
    *,
    apply_locks: bool,
    time_limit: int,
    threads: int,
    mip_gap: float | None,
    verbose: bool,
) -> OneStageSolution:
    import time

    import pulp

    m = pulp.LpProblem("onestage_chapter5", pulp.LpMinimize)

    x = {(f, i): pulp.LpVariable(f"x_{f}_{i}", cat="Binary") for f in F for i in N}
    w = {(f, i): pulp.LpVariable(f"w_{f}_{i}", cat="Binary") for f in F for i in N}
    t = {
        (f, i): pulp.LpVariable(f"t_{f}_{i}", lowBound=0, upBound=1)
        for f in F
        for i in N
    }
    y = {
        (f, i, g, j): pulp.LpVariable(f"y_{f}_{i}_{g}_{j}", lowBound=0, upBound=1)
        for (f, g, _coeff) in pairs
        for i in N
        for j in N
    }

    # (5.1)
    m += pulp.lpSum(
        coeff * inst.dist(i, j) * y[f, i, g, j]
        for (f, g, coeff) in pairs
        for i in N
        for j in N
    )

    _add_pulp_chapter5_constraints(m, pulp, inst, F, N, pairs, x, w, t, y)
    if apply_locks:
        _add_pulp_lock_constraints(m, pulp, inst, F, N, x, w, t)

    solver = make_solver(
        msg=int(verbose),
        timeLimit=time_limit,
        threads=max(1, int(threads)),
        gapRel=mip_gap,
    )
    t0 = time.time()
    m.solve(solver)
    runtime = time.time() - t0

    status = pulp.LpStatus[m.status]
    centers, placements, fractions = _extract_pulp_solution(inst, F, N, x, w, t)
    objective = float("nan")
    obj_value = pulp.value(m.objective) if m.objective is not None else None
    if obj_value is not None and centers:
        objective = float(obj_value)
    assignment = {f: inst.floor_of[i] for f, i in centers.items()}

    return OneStageSolution(
        centers=centers,
        placements=placements,
        fractions=fractions,
        assignment=assignment,
        objective=objective,
        status=status,
        runtime_s=runtime,
        raw=m,
    )


def _add_pulp_chapter5_constraints(m, pulp, inst, F, N, pairs, x, w, t, y) -> None:
    for f in F:
        # (5.2)
        m += pulp.lpSum(x[f, i] for i in N) == 1, f"one_center_{f}"
        for i in N:
            # (5.3)
            m += x[f, i] - w[f, i] <= 0, f"xw_{f}_{i}"

    for (f, g, _coeff) in pairs:
        for i in N:
            for j in N:
                # (5.4)
                m += x[f, i] + x[g, j] - y[f, i, g, j] <= 1, f"lin_{f}_{i}_{g}_{j}"
        # (5.14)
        m += pulp.lpSum(y[f, i, g, j] for i in N for j in N) == 1, f"sumy_{f}_{g}"
        for i in N:
            # (5.15)
            m += x[f, i] - pulp.lpSum(y[f, i, g, j] for j in N) == 0, f"xytie_{f}_{i}_{g}"
        # Computational strengthening: the right marginal is redundant for
        # integer x but tightens the LP relaxation without changing any
        # feasible layout or objective value of the Chapter 5 model.
        for j in N:
            m += x[g, j] - pulp.lpSum(y[f, i, g, j] for i in N) == 0, f"yxtie_{f}_{g}_{j}"

    for f in F:
        for i in N:
            nb = [j for j in inst.neighbors.get(i, []) if j in N]
            # (5.5)
            m += w[f, i] <= x[f, i] + pulp.lpSum(x[f, j] for j in nb), f"nb_{f}_{i}"

    for i in N:
        # (5.6)
        m += pulp.lpSum(t[f, i] for f in F) <= 1, f"cap_frac_{i}"
    for f in F:
        for i in N:
            # (5.7)
            m += t[f, i] - w[f, i] <= 0, f"tw_{f}_{i}"
        # (5.8)
        m += pulp.lpSum(inst.area_location[i] * t[f, i] for i in N) >= inst.area_function[f], f"area_{f}"
        for i in N:
            gamma_ratio = min(1.0, inst.gamma * inst.area_function[f] / inst.area_location[i])
            # (5.9)
            m += t[f, i] - gamma_ratio * x[f, i] >= 0, f"gamma_{f}_{i}"
            # (5.10)
            m += t[f, i] >= inst.delta * w[f, i], f"delta_{f}_{i}"

    for i in N:
        # (5.11), (5.12)
        m += pulp.lpSum(x[f, i] for f in F) <= inst.max_centers[i], f"Ci_{i}"
        m += pulp.lpSum(w[f, i] for f in F) <= inst.max_funcs_per_node[i], f"Ri_{i}"
    for f in F:
        # (5.13)
        m += pulp.lpSum(w[f, i] for i in N) <= inst.max_spread[f], f"Mf_{f}"


def _add_pulp_lock_constraints(m, pulp, inst, F, N, x, w, t) -> None:
    Nset = set(N)
    for f in F:
        locked_floor = inst.locked_to_floor(f)
        if locked_floor is not None:
            for i in N:
                if inst.floor_of[i] != locked_floor:
                    m += x[f, i] == 0, f"lockfloor_{f}_{i}"

        for floor in inst.forbidden_floors(f):
            for i in N:
                if inst.floor_of[i] == floor:
                    m += x[f, i] == 0, f"notin_{f}_{i}"

        if inst.window_required(f):
            win_locs = [i for i in N if inst.is_window_location(i)]
            m += pulp.lpSum(w[f, i] for i in win_locs) >= 1, f"win_access_{f}"

        center_location = inst.center_locked_to(f)
        if center_location is not None:
            if center_location in Nset:
                m += x[f, center_location] == 1, f"center_lock_{f}"
            else:
                m += pulp.lpSum([]) == 1, f"center_lock_missing_{f}"

        for req_loc in inst.covers_required(f):
            if req_loc in Nset:
                m += w[f, req_loc] == 1, f"cover_{f}_{req_loc}"
                m += t[f, req_loc] >= inst.delta, f"coverfrac_{f}_{req_loc}"
            else:
                m += pulp.lpSum([]) >= 1, f"cover_missing_{f}_{req_loc}"

    for f, g in inst.same_floor_pairs():
        if f not in F or g not in F:
            continue
        for floor in inst.floors:
            locs = [i for i in N if inst.floor_of[i] == floor]
            m += (
                pulp.lpSum(x[f, i] for i in locs)
                == pulp.lpSum(x[g, i] for i in locs)
            ), f"samefloor_{f}_{g}_{floor}"


def _extract_pulp_solution(inst, F, N, x, w, t):
    centers: dict[int, int] = {}
    placements: dict[int, list[int]] = {f: [] for f in F}
    fractions: dict[tuple[int, int], float] = {}
    for f in F:
        for i in N:
            x_value = x[f, i].value()
            w_value = w[f, i].value()
            t_value = t[f, i].value()
            if x_value is not None and x_value > 0.5:
                centers[f] = i
            if w_value is not None and w_value > 0.5:
                placements[f].append(i)
            if t_value is not None and t_value > 1e-6:
                fractions[f, i] = float(t_value)
    return centers, placements, fractions


def _configure_gurobi_model(
    model: Any,
    *,
    verbose: bool,
    time_limit: int,
    threads: int,
    mip_gap: float | None,
    mip_focus: int | None,
    method: int | None,
    node_method: int | None,
    soft_mem_limit_gb: float | None,
) -> None:
    """Apply auditable Gurobi controls used by the Chapter 5 model."""

    model.Params.OutputFlag = int(verbose)
    model.Params.TimeLimit = int(time_limit)
    model.Params.Threads = max(1, int(threads))
    if mip_gap is not None:
        model.Params.MIPGap = float(mip_gap)
    if mip_focus is not None:
        model.Params.MIPFocus = int(mip_focus)
    if method is not None:
        model.Params.Method = int(method)
    if node_method is not None:
        model.Params.NodeMethod = int(node_method)
    if soft_mem_limit_gb is not None:
        model.Params.SoftMemLimit = float(soft_mem_limit_gb)


def _gurobi_status_label(GRB: Any, status: int) -> str:
    """Map Gurobi termination codes, including graceful soft-memory stops."""

    labels = {
        GRB.OPTIMAL: "Optimal",
        GRB.TIME_LIMIT: "TimeLimit",
        GRB.SUBOPTIMAL: "Suboptimal",
        GRB.INFEASIBLE: "Infeasible",
        GRB.INTERRUPTED: "Interrupted",
    }
    mem_limit = getattr(GRB, "MEM_LIMIT", None)
    if mem_limit is not None:
        labels[mem_limit] = "MemLimit"
    return labels.get(status, f"Status_{status}")


def _solve_onestage_gurobi(
    inst: Instance,
    F: list[int],
    N: list[int],
    pairs: list[tuple[int, int, float]],
    *,
    apply_locks: bool,
    time_limit: int,
    threads: int,
    mip_gap: float | None,
    mip_focus: int | None,
    method: int | None,
    node_method: int | None,
    soft_mem_limit_gb: float | None,
    verbose: bool,
    warm_start_centers: dict[int, int],
    warm_start_placements: dict[int, list[int]],
    warm_start_fractions: dict[tuple[int, int], float],
) -> OneStageSolution:
    import time

    import gurobipy as gp
    from gurobipy import GRB

    m = new_gurobi_model_with_wls_retry(gp, "onestage_chapter5")
    _configure_gurobi_model(
        m,
        verbose=verbose,
        time_limit=time_limit,
        threads=threads,
        mip_gap=mip_gap,
        mip_focus=mip_focus,
        method=method,
        node_method=node_method,
        soft_mem_limit_gb=soft_mem_limit_gb,
    )

    x = m.addVars([(f, i) for f in F for i in N], vtype=GRB.BINARY, name="x")
    w = m.addVars([(f, i) for f in F for i in N], vtype=GRB.BINARY, name="w")
    t = m.addVars([(f, i) for f in F for i in N], lb=0, ub=1, name="t")
    y = m.addVars(
        [(f, i, g, j) for (f, g, _coeff) in pairs for i in N for j in N],
        lb=0,
        ub=1,
        name="y",
    )

    m.setObjective(
        gp.quicksum(
            coeff * inst.dist(i, j) * y[f, i, g, j]
            for (f, g, coeff) in pairs
            for i in N
            for j in N
        ),
        GRB.MINIMIZE,
    )

    _add_gurobi_chapter5_constraints(m, gp, inst, F, N, pairs, x, w, t, y)
    if apply_locks:
        _add_gurobi_lock_constraints(m, gp, inst, F, N, x, w, t)
    _apply_gurobi_warm_start(
        x,
        w,
        t,
        y,
        F,
        N,
        pairs,
        warm_start_centers,
        warm_start_placements,
        warm_start_fractions,
    )

    t0 = time.time()
    m.optimize()
    runtime = time.time() - t0

    status = _gurobi_status_label(GRB, m.Status)

    centers, placements, fractions = {}, {f: [] for f in F}, {}
    if m.SolCount > 0:
        for f in F:
            for i in N:
                if x[f, i].X > 0.5:
                    centers[f] = i
                if w[f, i].X > 0.5:
                    placements[f].append(i)
                if t[f, i].X > 1e-6:
                    fractions[f, i] = t[f, i].X
    assignment = {f: inst.floor_of[i] for f, i in centers.items()}
    objective = m.ObjVal if m.SolCount > 0 else float("nan")

    return OneStageSolution(
        centers=centers,
        placements=placements,
        fractions=fractions,
        assignment=assignment,
        objective=objective,
        status=status,
        runtime_s=runtime,
        raw=m,
    )


def _add_gurobi_chapter5_constraints(m, gp, inst, F, N, pairs, x, w, t, y) -> None:
    m.addConstrs((gp.quicksum(x[f, i] for i in N) == 1 for f in F), name="one_center")
    m.addConstrs((x[f, i] - w[f, i] <= 0 for f in F for i in N), name="xw")

    for (f, g, _coeff) in pairs:
        m.addConstrs(
            (x[f, i] + x[g, j] - y[f, i, g, j] <= 1 for i in N for j in N),
            name=f"lin_{f}_{g}",
        )
        m.addConstr(gp.quicksum(y[f, i, g, j] for i in N for j in N) == 1, name=f"sumy_{f}_{g}")
        m.addConstrs(
            (x[f, i] - gp.quicksum(y[f, i, g, j] for j in N) == 0 for i in N),
            name=f"xytie_{f}_{g}",
        )
        # Integer-equivalent transportation marginal used only to strengthen
        # the continuous relaxation of the original Chapter 5 formulation.
        m.addConstrs(
            (x[g, j] - gp.quicksum(y[f, i, g, j] for i in N) == 0 for j in N),
            name=f"yxtie_{f}_{g}",
        )

    for f in F:
        for i in N:
            nb = [j for j in inst.neighbors.get(i, []) if j in N]
            m.addConstr(w[f, i] <= x[f, i] + gp.quicksum(x[f, j] for j in nb), name=f"nb_{f}_{i}")

    m.addConstrs((gp.quicksum(t[f, i] for f in F) <= 1 for i in N), name="cap_frac")
    m.addConstrs((t[f, i] - w[f, i] <= 0 for f in F for i in N), name="tw")
    for f in F:
        m.addConstr(gp.quicksum(inst.area_location[i] * t[f, i] for i in N) >= inst.area_function[f], name=f"area_{f}")
        for i in N:
            gamma_ratio = min(1.0, inst.gamma * inst.area_function[f] / inst.area_location[i])
            m.addConstr(t[f, i] - gamma_ratio * x[f, i] >= 0, name=f"gamma_{f}_{i}")
            m.addConstr(t[f, i] >= inst.delta * w[f, i], name=f"delta_{f}_{i}")

    m.addConstrs((gp.quicksum(x[f, i] for f in F) <= inst.max_centers[i] for i in N), name="Ci")
    m.addConstrs((gp.quicksum(w[f, i] for f in F) <= inst.max_funcs_per_node[i] for i in N), name="Ri")
    m.addConstrs((gp.quicksum(w[f, i] for i in N) <= inst.max_spread[f] for f in F), name="Mf")


def _apply_gurobi_warm_start(
    x,
    w,
    t,
    y,
    F,
    N,
    pairs,
    centers: dict[int, int],
    placements: dict[int, list[int]] | None = None,
    fractions: dict[tuple[int, int], float] | None = None,
) -> None:
    """Apply a centre-only or complete Chapter 5 MIP start."""

    if not centers:
        return
    for f in F:
        if centers.get(f) not in N:
            continue
        for i in N:
            x[f, i].Start = int(centers[f] == i)
    for f, g, _ in pairs:
        if centers.get(f) not in N or centers.get(g) not in N:
            continue
        for i in N:
            for j in N:
                y[f, i, g, j].Start = int(centers[f] == i and centers[g] == j)
    if placements:
        covered = {f: set(values) for f, values in placements.items()}
        for f in F:
            for i in N:
                w[f, i].Start = int(i in covered.get(f, set()))
    if fractions:
        for f in F:
            for i in N:
                t[f, i].Start = float(fractions.get((f, i), 0.0))


def _add_gurobi_lock_constraints(m, gp, inst, F, N, x, w, t) -> None:
    Nset = set(N)
    for f in F:
        locked_floor = inst.locked_to_floor(f)
        if locked_floor is not None:
            for i in N:
                if inst.floor_of[i] != locked_floor:
                    m.addConstr(x[f, i] == 0, name=f"lockfloor_{f}_{i}")

        for floor in inst.forbidden_floors(f):
            for i in N:
                if inst.floor_of[i] == floor:
                    m.addConstr(x[f, i] == 0, name=f"notin_{f}_{i}")

        if inst.window_required(f):
            win_locs = [i for i in N if inst.is_window_location(i)]
            m.addConstr(gp.quicksum(w[f, i] for i in win_locs) >= 1, name=f"win_access_{f}")

        center_location = inst.center_locked_to(f)
        if center_location is not None:
            if center_location in Nset:
                m.addConstr(x[f, center_location] == 1, name=f"center_lock_{f}")
            else:
                m.addConstr(gp.quicksum([]) == 1, name=f"center_lock_missing_{f}")

        for req_loc in inst.covers_required(f):
            if req_loc in Nset:
                m.addConstr(w[f, req_loc] == 1, name=f"cover_{f}_{req_loc}")
                m.addConstr(t[f, req_loc] >= inst.delta, name=f"coverfrac_{f}_{req_loc}")
            else:
                m.addConstr(gp.quicksum([]) >= 1, name=f"cover_missing_{f}_{req_loc}")

    for f, g in inst.same_floor_pairs():
        if f not in F or g not in F:
            continue
        for floor in inst.floors:
            locs = [i for i in N if inst.floor_of[i] == floor]
            m.addConstr(
                gp.quicksum(x[f, i] for i in locs)
                == gp.quicksum(x[g, i] for i in locs),
                name=f"samefloor_{f}_{g}_{floor}",
            )
