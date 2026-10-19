"""
Stage 2 MILP: internal layout for one floor.

Implements the floorwise model used in Chapter 6 / Chapter 8.
"""
from __future__ import annotations

from dataclasses import dataclass, field
import math
from pathlib import Path
from typing import Any

from .data import Instance


@dataclass
class Stage2Solution:
    centers: dict[int, int]
    placements: dict[int, list[int]]
    fractions: dict[tuple[int, int], float]
    objective: float
    status: str
    runtime_s: float
    raw: Any = None
    has_incumbent: bool = False
    best_bound: float | None = None
    mip_gap: float | None = None
    log_path: str | None = None
    incumbent_validation_errors: list[str] = field(default_factory=list)


def _window_locs_on_floor(inst: Instance, locations: list[int]) -> list[int]:
    return [i for i in locations if inst.is_window_location(i)]


def _elevator_distances(inst: Instance, floor_e: int) -> dict[int, int]:
    """
    Distance from each location on floor e to the nearest elevator node,
    using the corridor graph in data/distance_graph.json.
    """
    import heapq
    import json
    from collections import defaultdict
    from pathlib import Path

    graph_path = Path(__file__).resolve().parent.parent / "data" / "distance_graph.json"
    with open(graph_path, encoding="utf-8") as f:
        gdata = json.load(f)

    edges = gdata["floors"][str(floor_e)]["edges"]
    graph = defaultdict(list)
    for edge in edges:
        a, b, d = edge["from"], edge["to"], edge["distance"]
        graph[a].append((b, d))
        graph[b].append((a, d))

    elevators = ["E1", "E2", "E3", "E4"]
    locs_on_floor = inst.locations_on_floor(floor_e)

    elevator_dists = {}
    for elevator in elevators:
        dist = {elevator: 0}
        pq = [(0, elevator)]
        while pq:
            d, node = heapq.heappop(pq)
            if d > dist.get(node, float("inf")):
                continue
            for nxt, weight in graph[node]:
                cand = d + weight
                if cand < dist.get(nxt, float("inf")):
                    dist[nxt] = cand
                    heapq.heappush(pq, (cand, nxt))
        elevator_dists[elevator] = dist

    result = {}
    for loc in locs_on_floor:
        node = f"L{loc}"
        best = min(elevator_dists[e].get(node, float("inf")) for e in elevators)
        result[loc] = int(best) if best < float("inf") else 0
    return result


def compute_B_aggregated(
    inst: Instance,
    stage1_assignment: dict[int, int],
    floor_e: int,
    locked_placements: dict[int, int] | None = None,
) -> dict[tuple[int, int], float]:
    """
    Aggregated proximity term B_{f,i,r} for not-yet-placed inter-floor functions.

    For already placed functions on other floors, use the realized distance to
    the known center. For not-yet-placed functions, use distance to the nearest
    elevator on floor e plus the inter-floor elevator distance.
    """
    locked = locked_placements or {}
    locs_on_floor = inst.locations_on_floor(floor_e)
    floor_distance = inst.floor_distance
    elevator_dist = _elevator_distances(inst, floor_e)

    B = {}
    for i in locs_on_floor:
        for f in inst.functions:
            if stage1_assignment.get(f) != floor_e:
                continue
            value = 0.0
            for g in inst.functions:
                g_floor = stage1_assignment.get(g)
                if g_floor is None or g_floor == floor_e or g == f:
                    continue
                prox = inst.prox(f, g)
                if prox == 0:
                    continue
                if g in locked:
                    dist_ig = inst.dist(i, locked[g])
                else:
                    dist_ig = elevator_dist[i] + floor_distance[floor_e - 1, g_floor - 1]
                value += prox * dist_ig
            B[f, i] = value
    return B


def _solver_log_path(log_dir: str | Path | None, backend: str, floor_e: int, log_tag: str | None) -> Path | None:
    if log_dir is None:
        return None
    safe_tag = "".join(ch if ch.isalnum() or ch in ("-", "_", ".") else "_" for ch in (log_tag or f"floor{floor_e}"))
    path = Path(log_dir) / f"{backend}_{safe_tag}.log"
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def _validate_pulp_incumbent(model, binary_variables, bounded_variables, *, tolerance: float = 1e-5) -> list[str]:
    """Reject CBC's exposed LP-relaxation values when no integer incumbent exists.

    PuLP can leave variable values populated after a CBC time limit even when
    CBC never found a feasible integer solution.  Counting x values above 0.5
    is therefore insufficient.  Validate integrality, bounds, and every model
    constraint before treating those values as an incumbent.
    """

    errors: list[str] = []

    def add(message: str) -> None:
        if len(errors) < 50:
            errors.append(message)

    for variable in binary_variables:
        value = variable.value()
        if value is None or not math.isfinite(float(value)):
            add(f"binary variable {variable.name} has no finite value")
            continue
        numeric = float(value)
        if abs(numeric - round(numeric)) > tolerance:
            add(f"binary variable {variable.name} is fractional ({numeric:.8g})")
        if variable.lowBound is not None and numeric < float(variable.lowBound) - tolerance:
            add(f"binary variable {variable.name} violates lower bound")
        if variable.upBound is not None and numeric > float(variable.upBound) + tolerance:
            add(f"binary variable {variable.name} violates upper bound")

    for variable in bounded_variables:
        value = variable.value()
        if value is None or not math.isfinite(float(value)):
            add(f"continuous variable {variable.name} has no finite value")
            continue
        numeric = float(value)
        if variable.lowBound is not None and numeric < float(variable.lowBound) - tolerance:
            add(f"variable {variable.name} violates lower bound")
        if variable.upBound is not None and numeric > float(variable.upBound) + tolerance:
            add(f"variable {variable.name} violates upper bound")

    constraints = model.constraints
    items = constraints.items() if hasattr(constraints, "items") else (
        (getattr(constraint, "name", "unnamed"), constraint) for constraint in constraints
    )
    for name, constraint in items:
        value = constraint.value()
        if value is None or not math.isfinite(float(value)):
            add(f"constraint {name} has no finite activity")
            continue
        residual = float(value)
        # PuLP senses: -1 means <= 0, 0 means == 0, +1 means >= 0.
        if constraint.sense == 0 and abs(residual) > tolerance:
            add(f"constraint {name} equality residual is {residual:.8g}")
        elif constraint.sense == -1 and residual > tolerance:
            add(f"constraint {name} <= residual is {residual:.8g}")
        elif constraint.sense == 1 and residual < -tolerance:
            add(f"constraint {name} >= residual is {residual:.8g}")

    return errors


def solve_stage2_floor(
    inst: Instance,
    stage1_assignment: dict[int, int],
    floor_e: int,
    locked_placements: dict[int, int] | None = None,
    *,
    time_limit: int = 1800,
    backend: str = "pulp",
    verbose: bool = False,
    log_dir: str | Path | None = None,
    log_tag: str | None = None,
) -> Stage2Solution:
    """Solve Stage 2 for a single floor."""
    if backend == "pulp":
        return _solve_stage2_pulp(
            inst,
            stage1_assignment,
            floor_e,
            locked_placements,
            time_limit=time_limit,
            verbose=verbose,
            log_dir=log_dir,
            log_tag=log_tag,
        )
    if backend == "gurobi":
        return _solve_stage2_gurobi(
            inst,
            stage1_assignment,
            floor_e,
            locked_placements,
            time_limit=time_limit,
            verbose=verbose,
            log_dir=log_dir,
            log_tag=log_tag,
        )
    raise ValueError(f"Unknown backend: {backend}")


def _solve_stage2_pulp(inst, stage1, floor_e, locked_placements, *, time_limit, verbose, log_dir=None, log_tag=None):
    import time

    import pulp

    locked = locked_placements or {}
    Fe = [f for f in inst.functions if stage1.get(f) == floor_e]
    if not Fe:
        return Stage2Solution(
            {}, {}, {}, 0.0, "Empty", 0.0, None,
            has_incumbent=True,
        )

    Ne = inst.locations_on_floor(floor_e)
    pairs = [(f, g) for f in Fe for g in Fe if f < g and inst.prox(f, g) > 0]
    B = compute_B_aggregated(inst, stage1, floor_e, locked)

    m = pulp.LpProblem(f"stage2_floor{floor_e}", pulp.LpMinimize)

    x = {(f, i): pulp.LpVariable(f"x_{f}_{i}", cat="Binary") for f in Fe for i in Ne}
    w = {(f, i): pulp.LpVariable(f"w_{f}_{i}", cat="Binary") for f in Fe for i in Ne}
    t = {
        (f, i): pulp.LpVariable(f"t_{f}_{i}", lowBound=0, upBound=1)
        for f in Fe
        for i in Ne
    }
    y = {
        (f, i, g, j): pulp.LpVariable(f"y_{f}_{i}_{g}_{j}", lowBound=0, upBound=1)
        for (f, g) in pairs
        for i in Ne
        for j in Ne
    }

    obj_pair = pulp.lpSum(
        inst.prox(f, g) * inst.dist(i, j) * y[f, i, g, j]
        for (f, g) in pairs
        for i in Ne
        for j in Ne
    )
    obj_agg = pulp.lpSum(B.get((f, i), 0.0) * x[f, i] for f in Fe for i in Ne)
    m += obj_pair + obj_agg

    for f in Fe:
        m += pulp.lpSum(x[f, i] for i in Ne) == 1, f"one_center_{f}"
    for f in Fe:
        for i in Ne:
            m += x[f, i] - w[f, i] <= 0, f"xw_{f}_{i}"
    for (f, g) in pairs:
        for i in Ne:
            for j in Ne:
                m += x[f, i] + x[g, j] - y[f, i, g, j] <= 1, f"lin_{f}_{i}_{g}_{j}"
    for (f, g) in pairs:
        m += pulp.lpSum(y[f, i, g, j] for i in Ne for j in Ne) == 1, f"sumy_{f}_{g}"
    for (f, g) in pairs:
        for i in Ne:
            m += (
                x[f, i] - pulp.lpSum(y[f, i, g, j] for j in Ne) == 0
            ), f"xytie_{f}_{i}_{g}"

    for f in Fe:
        for i in Ne:
            nb_on_floor = [j for j in inst.neighbors.get(i, []) if j in Ne]
            m += (
                w[f, i] <= x[f, i] + pulp.lpSum(x[f, j] for j in nb_on_floor)
            ), f"nb_{f}_{i}"
    for i in Ne:
        m += pulp.lpSum(t[f, i] for f in Fe) <= 1, f"cap_{i}"
    for f in Fe:
        for i in Ne:
            m += t[f, i] - w[f, i] <= 0, f"tw_{f}_{i}"
    for f in Fe:
        m += (
            pulp.lpSum(inst.area_location[i] * t[f, i] for i in Ne) >= inst.area_function[f]
        ), f"area_{f}"
    for f in Fe:
        for i in Ne:
            gamma_ratio = min(1.0, inst.gamma * inst.area_function[f] / inst.area_location[i])
            m += t[f, i] - gamma_ratio * x[f, i] >= 0, f"gamma_{f}_{i}"
    for f in Fe:
        for i in Ne:
            m += t[f, i] >= inst.delta * w[f, i], f"delta_{f}_{i}"
    for i in Ne:
        m += pulp.lpSum(x[f, i] for f in Fe) <= inst.max_centers[i], f"Ci_{i}"
    for i in Ne:
        m += pulp.lpSum(w[f, i] for f in Fe) <= inst.max_funcs_per_node[i], f"Ri_{i}"
    for f in Fe:
        m += pulp.lpSum(w[f, i] for i in Ne) <= inst.max_spread[f], f"Mf_{f}"

    for f in Fe:
        if inst.window_required(f):
            win_locs = _window_locs_on_floor(inst, Ne)
            if win_locs:
                m += pulp.lpSum(w[f, i] for i in win_locs) >= 1, f"win_access_{f}"
        lc = inst.center_locked_to(f)
        if lc is not None and lc in Ne:
            m += x[f, lc] == 1, f"cen_{f}"
        for req_loc in inst.covers_required(f):
            if req_loc in Ne:
                m += w[f, req_loc] == 1, f"cov_{f}_{req_loc}"
                m += t[f, req_loc] >= inst.delta, f"covfrac_{f}_{req_loc}"

    for f, center_i in locked.items():
        if f in Fe and center_i in Ne:
            m += x[f, center_i] == 1, f"prelocked_{f}"

    solver_log = _solver_log_path(log_dir, "pulp", floor_e, log_tag)
    solver_options = {"msg": int(verbose), "timeLimit": time_limit}
    if solver_log is not None:
        solver_options["logPath"] = str(solver_log)
    solver = pulp.PULP_CBC_CMD(**solver_options)
    t0 = time.time()
    m.solve(solver)
    rt = time.time() - t0

    status = pulp.LpStatus[m.status]
    validation_errors: list[str] = []
    candidate_status = status in ("Optimal", "Not Solved", "TimeLimit")
    if not candidate_status:
        validation_errors.append(f"solver status {status!r} has no candidate incumbent")
    elif m.objective is None:
        validation_errors.append("solver returned no objective expression/value")
    else:
        validation_errors = _validate_pulp_incumbent(
            m,
            [*x.values(), *w.values()],
            [*t.values(), *y.values()],
        )

    centers = {}
    placements = {f: [] for f in Fe}
    fractions = {}
    if not validation_errors:
        for f in Fe:
            for i in Ne:
                if x[f, i].value() is not None and x[f, i].value() > 0.5:
                    centers[f] = i
                if w[f, i].value() is not None and w[f, i].value() > 0.5:
                    placements[f].append(i)
                if t[f, i].value() is not None and t[f, i].value() > 1e-6:
                    fractions[f, i] = t[f, i].value()

    objective = float("nan")
    if set(centers) == set(Fe) and m.objective is not None:
        obj_value = pulp.value(m.objective)
        if obj_value is not None:
            objective = float(obj_value)
    elif not validation_errors:
        validation_errors.append("candidate does not contain exactly one center for every floor function")

    has_incumbent = not validation_errors and set(centers) == set(Fe)
    if not has_incumbent:
        centers = {}
        placements = {f: [] for f in Fe}
        fractions = {}
        objective = float("nan")

    return Stage2Solution(
        centers=centers,
        placements=placements,
        fractions=fractions,
        objective=objective,
        status=status,
        runtime_s=rt,
        raw=m,
        has_incumbent=has_incumbent,
        best_bound=None,
        mip_gap=None,
        log_path=str(solver_log) if solver_log is not None else None,
        incumbent_validation_errors=validation_errors,
    )


def _solve_stage2_gurobi(inst, stage1, floor_e, locked_placements, *, time_limit, verbose, log_dir=None, log_tag=None):
    import time

    import gurobipy as gp
    from gurobipy import GRB

    locked = locked_placements or {}
    Fe = [f for f in inst.functions if stage1.get(f) == floor_e]
    if not Fe:
        return Stage2Solution(
            {}, {}, {}, 0.0, "Empty", 0.0, None,
            has_incumbent=True,
        )

    Ne = inst.locations_on_floor(floor_e)
    pairs = [(f, g) for f in Fe for g in Fe if f < g and inst.prox(f, g) > 0]
    B = compute_B_aggregated(inst, stage1, floor_e, locked)

    m = gp.Model(f"stage2_floor{floor_e}")
    solver_log = _solver_log_path(log_dir, "gurobi", floor_e, log_tag)
    if solver_log is not None:
        m.Params.OutputFlag = 1
        m.Params.LogToConsole = int(verbose)
        m.Params.LogFile = str(solver_log)
    else:
        m.Params.OutputFlag = int(verbose)
    m.Params.TimeLimit = time_limit

    x = m.addVars([(f, i) for f in Fe for i in Ne], vtype=GRB.BINARY, name="x")
    w = m.addVars([(f, i) for f in Fe for i in Ne], vtype=GRB.BINARY, name="w")
    t = m.addVars([(f, i) for f in Fe for i in Ne], lb=0, ub=1, name="t")
    y = m.addVars(
        [(f, i, g, j) for (f, g) in pairs for i in Ne for j in Ne],
        lb=0,
        ub=1,
        name="y",
    )

    m.setObjective(
        gp.quicksum(
            inst.prox(f, g) * inst.dist(i, j) * y[f, i, g, j]
            for (f, g) in pairs
            for i in Ne
            for j in Ne
        )
        + gp.quicksum(B.get((f, i), 0.0) * x[f, i] for f in Fe for i in Ne),
        GRB.MINIMIZE,
    )

    m.addConstrs((gp.quicksum(x[f, i] for i in Ne) == 1 for f in Fe))
    m.addConstrs((x[f, i] - w[f, i] <= 0 for f in Fe for i in Ne))
    for (f, g) in pairs:
        m.addConstrs(
            (x[f, i] + x[g, j] - y[f, i, g, j] <= 1 for i in Ne for j in Ne)
        )
        m.addConstr(gp.quicksum(y[f, i, g, j] for i in Ne for j in Ne) == 1)
        for i in Ne:
            m.addConstr(x[f, i] - gp.quicksum(y[f, i, g, j] for j in Ne) == 0)
    for f in Fe:
        for i in Ne:
            nb = [j for j in inst.neighbors.get(i, []) if j in Ne]
            m.addConstr(w[f, i] <= x[f, i] + gp.quicksum(x[f, j] for j in nb))
    m.addConstrs((gp.quicksum(t[f, i] for f in Fe) <= 1 for i in Ne))
    m.addConstrs((t[f, i] - w[f, i] <= 0 for f in Fe for i in Ne))
    for f in Fe:
        m.addConstr(
            gp.quicksum(inst.area_location[i] * t[f, i] for i in Ne) >= inst.area_function[f]
        )
    for f in Fe:
        for i in Ne:
            gr = min(1.0, inst.gamma * inst.area_function[f] / inst.area_location[i])
            m.addConstr(t[f, i] - gr * x[f, i] >= 0)
    m.addConstrs((t[f, i] >= inst.delta * w[f, i] for f in Fe for i in Ne))
    m.addConstrs((gp.quicksum(x[f, i] for f in Fe) <= inst.max_centers[i] for i in Ne))
    m.addConstrs(
        (gp.quicksum(w[f, i] for f in Fe) <= inst.max_funcs_per_node[i] for i in Ne)
    )
    m.addConstrs((gp.quicksum(w[f, i] for i in Ne) <= inst.max_spread[f] for f in Fe))

    for f in Fe:
        if inst.window_required(f):
            win_locs = _window_locs_on_floor(inst, Ne)
            if win_locs:
                m.addConstr(gp.quicksum(w[f, i] for i in win_locs) >= 1)
        lc = inst.center_locked_to(f)
        if lc is not None and lc in Ne:
            m.addConstr(x[f, lc] == 1)
        for req in inst.covers_required(f):
            if req in Ne:
                m.addConstr(w[f, req] == 1)
                m.addConstr(t[f, req] >= inst.delta)

    for f, ci in locked.items():
        if f in Fe and ci in Ne:
            m.addConstr(x[f, ci] == 1)

    t0 = time.time()
    m.optimize()
    rt = time.time() - t0

    status = {
        GRB.OPTIMAL: "Optimal",
        GRB.TIME_LIMIT: "TimeLimit",
        GRB.SUBOPTIMAL: "Suboptimal",
        GRB.INFEASIBLE: "Infeasible",
    }.get(m.Status, f"Status_{m.Status}")

    centers, placements, fractions = {}, {f: [] for f in Fe}, {}
    if m.SolCount > 0:
        for f in Fe:
            for i in Ne:
                if x[f, i].X > 0.5:
                    centers[f] = i
                if w[f, i].X > 0.5:
                    placements[f].append(i)
                if t[f, i].X > 1e-6:
                    fractions[f, i] = t[f, i].X

    objective = float("nan")
    if centers and len(centers) == len(Fe):
        objective = m.ObjVal

    return Stage2Solution(
        centers=centers,
        placements=placements,
        fractions=fractions,
        objective=objective,
        status=status,
        runtime_s=rt,
        raw=m,
        has_incumbent=set(centers) == set(Fe),
        best_bound=(float(m.ObjBound) if m.SolCount > 0 or m.Status == GRB.TIME_LIMIT else None),
        mip_gap=(float(m.MIPGap) if m.SolCount > 0 else None),
        log_path=str(solver_log) if solver_log is not None else None,
        incumbent_validation_errors=([] if m.SolCount > 0 else ["Gurobi returned no feasible incumbent"]),
    )
