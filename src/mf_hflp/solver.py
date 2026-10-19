from __future__ import annotations

import importlib.util
import math
import sys
import time
from dataclasses import dataclass, field
from typing import Any, Literal, Sequence

from hammerfest.data import Instance
from hammerfest.model_onestage import (
    _add_gurobi_chapter5_constraints,
    _add_gurobi_lock_constraints,
    _add_pulp_chapter5_constraints,
    _add_pulp_lock_constraints,
    _extract_pulp_solution,
    _gurobi_status_label,
    solve_onestage,
)

from .constants import FLOW_CLASSES
from .evaluator import evaluate_layout
from .flow_data import FlowMatrices
from .multinetwork import NetworkArtifacts
from .types import LayoutSolution


@dataclass(slots=True)
class SolverOptions:
    backend: Literal["auto", "pulp", "highs", "gurobi"] = "auto"
    time_limit_s: int = 7200
    threads: int = 4
    mip_gap: float | None = None
    mip_focus: int | None = None
    method: int | None = None
    node_method: int | None = None
    soft_mem_limit_gb: float | None = None
    verbose: bool = False
    log_path: str | None = None
    seed: int = 0
    strengthen: bool = True
    apply_locks: bool = False
    warm_start_centers: dict[int, int] = field(default_factory=dict)
    warm_start_placements: dict[int, list[int]] = field(default_factory=dict)
    warm_start_fractions: dict[tuple[int, int], float] = field(default_factory=dict)


@dataclass(slots=True)
class MultiFlowOptions:
    flow_weights: dict[str, float] = field(default_factory=lambda: {key: 1.0 for key in FLOW_CLASSES})
    clean_load_weights: dict[str, float] = field(default_factory=lambda: {key: 1.0 for key in ("P", "S", "M")})
    dirty_load_weight: float = 1.0
    rho: float = 1.0
    beta: float = 0.0
    exposure_window_min: float = 60.0
    hard_zoning: bool = False
    protected_edge_categories: tuple[str, ...] = ("elevator",)
    separation_pairs: list[dict[str, Any]] = field(default_factory=list)


def resolve_backend(backend: str) -> str:
    if backend == "auto":
        return "gurobi" if importlib.util.find_spec("gurobipy") is not None else "pulp"
    if backend not in {"pulp", "highs", "gurobi"}:
        raise ValueError(f"Unsupported backend: {backend}")
    return backend


def solve_m0(
    inst: Instance,
    *,
    functions: Sequence[int],
    locations: Sequence[int],
    options: SolverOptions | None = None,
) -> LayoutSolution:
    """Run the unmodified Chapter 5 baseline (M0)."""

    opts = options or SolverOptions()
    backend = resolve_backend(opts.backend)
    result = solve_onestage(
        inst,
        functions=list(functions),
        locations=list(locations),
        apply_locks=opts.apply_locks,
        time_limit=opts.time_limit_s,
        threads=opts.threads,
        mip_gap=opts.mip_gap,
        mip_focus=opts.mip_focus,
        method=opts.method,
        node_method=opts.node_method,
        soft_mem_limit_gb=opts.soft_mem_limit_gb,
        backend=backend,
        verbose=opts.verbose,
        warm_start_centers=opts.warm_start_centers,
        warm_start_placements=opts.warm_start_placements,
        warm_start_fractions=opts.warm_start_fractions,
    )
    objective = _finite_or_none(result.objective)
    backend_details: dict[str, Any] = {}
    if backend == "gurobi" and result.raw is not None:
        backend_details = {
            "variables": int(result.raw.NumVars),
            "constraints": int(result.raw.NumConstrs),
            "best_bound": float(result.raw.ObjBound),
            "node_count": float(result.raw.NodeCount),
            "solution_count": int(result.raw.SolCount),
            "requested_mip_gap": opts.mip_gap,
            "mip_focus": opts.mip_focus,
            "method": opts.method,
            "node_method": opts.node_method,
            "soft_mem_limit_gb": opts.soft_mem_limit_gb,
        }
    return LayoutSolution(
        model_name="M0",
        status=result.status,
        objective=objective,
        runtime_s=float(result.runtime_s),
        mip_gap=_model_mip_gap(result.raw),
        centers=dict(result.centers),
        placements={key: list(value) for key, value in result.placements.items()},
        fractions={key: float(value) for key, value in result.fractions.items()},
        assignment=dict(result.assignment),
        metadata={
            "definition": "Chapter 5 original single-network formulation; no MF-HFLP term",
            "backend": backend,
            "functions": list(functions),
            "locations": list(locations),
            "apply_locks": opts.apply_locks,
            "neighborhood": getattr(inst, "neighborhood_metadata", {}),
            "warm_start_centers": dict(opts.warm_start_centers),
            "warm_start_detail": {
                "centers": len(opts.warm_start_centers),
                "placements": sum(len(values) for values in opts.warm_start_placements.values()),
                "fractions": len(opts.warm_start_fractions),
            },
            "formulation_strengthening": "right y-marginal equalities; integer-equivalent to Chapter 5",
            "backend_details": backend_details,
        },
    )


def solve_m1(
    inst: Instance,
    *,
    functions: Sequence[int],
    locations: Sequence[int],
    flow_matrices: FlowMatrices,
    options: SolverOptions | None = None,
    multiflow: MultiFlowOptions | None = None,
) -> LayoutSolution:
    """Solve the deliberately limited weighted single-network model (M1).

    M1 is included as the paper's falsifiable straw man: it aggregates the
    four OD matrices, but uses the same location distance for every flow.
    """

    opts = options or SolverOptions()
    mf = multiflow or MultiFlowOptions()
    return _solve_multiflow(
        model_name="M1",
        inst=inst,
        functions=list(functions),
        locations=list(locations),
        flow_matrices=flow_matrices,
        artifacts=None,
        solver_options=opts,
        multiflow=mf,
        use_flow_specific_distances=False,
        use_exposure=False,
    )


def solve_m2(
    inst: Instance,
    *,
    functions: Sequence[int],
    locations: Sequence[int],
    flow_matrices: FlowMatrices,
    artifacts: NetworkArtifacts,
    options: SolverOptions | None = None,
    multiflow: MultiFlowOptions | None = None,
    model_name: str = "M2",
    use_flow_specific_distances: bool = True,
    use_exposure: bool = True,
) -> LayoutSolution:
    """Solve M2 or an explicit ablation variant.

    ``M2-D`` has flow-specific networks but no clean/dirty penalty; ``M2-E``
    keeps the common distance while adding the exposure term.  These are the
    two ablations requested for E5.
    """

    opts = options or SolverOptions()
    mf = multiflow or MultiFlowOptions()
    return _solve_multiflow(
        model_name=model_name,
        inst=inst,
        functions=list(functions),
        locations=list(locations),
        flow_matrices=flow_matrices,
        artifacts=artifacts,
        solver_options=opts,
        multiflow=mf,
        use_flow_specific_distances=use_flow_specific_distances,
        use_exposure=use_exposure,
    )


def _solve_multiflow(
    *,
    model_name: str,
    inst: Instance,
    functions: list[int],
    locations: list[int],
    flow_matrices: FlowMatrices,
    artifacts: NetworkArtifacts | None,
    solver_options: SolverOptions,
    multiflow: MultiFlowOptions,
    use_flow_specific_distances: bool,
    use_exposure: bool,
) -> LayoutSolution:
    if use_flow_specific_distances and artifacts is None:
        raise ValueError("M2 requires NetworkArtifacts with D^k and a^k")
    functions = sorted(set(functions))
    locations = sorted(set(locations))
    _validate_multiflow_options(multiflow)
    pairs = _active_pairs(flow_matrices, functions)
    if not pairs:
        raise ValueError("No positive OD pair remains after filtering; cannot construct M1/M2")
    backend = resolve_backend(solver_options.backend)
    if backend in {"pulp", "highs"}:
        solution = _solve_multiflow_pulp(
            model_name,
            inst,
            functions,
            locations,
            pairs,
            flow_matrices,
            artifacts,
            solver_options,
            multiflow,
            use_flow_specific_distances,
            use_exposure,
        )
    else:
        solution = _solve_multiflow_gurobi(
            model_name,
            inst,
            functions,
            locations,
            pairs,
            flow_matrices,
            artifacts,
            solver_options,
            multiflow,
            use_flow_specific_distances,
            use_exposure,
        )
    solution.metadata.update(
        {
            "backend": backend,
            "functions": functions,
            "neighborhood": getattr(inst, "neighborhood_metadata", {}),
            "locations": locations,
            "positive_OD_pairs": len(pairs),
            "flow_specific_distances": use_flow_specific_distances,
            "exposure_enabled": use_exposure,
            "rho": multiflow.rho,
            "beta": multiflow.beta,
            "flow_weights": dict(multiflow.flow_weights),
            "clean_load_weights": dict(multiflow.clean_load_weights),
            "dirty_load_weight": multiflow.dirty_load_weight,
            "exposure_window_min": multiflow.exposure_window_min,
            "hard_zoning": multiflow.hard_zoning,
            "protected_edge_categories": list(multiflow.protected_edge_categories),
            "flow_totals": flow_matrices.totals(),
            "flow_matrix_metadata": dict(flow_matrices.metadata),
            "top_q_filter": flow_matrices.audit.get("top_q_filter"),
            "baseline_centers": dict(solver_options.warm_start_centers),
        }
    )
    if artifacts is not None and solution.has_solution:
        _attach_evaluation(solution, inst, flow_matrices, artifacts, multiflow)
    return solution


def _active_pairs(flow_matrices: FlowMatrices, functions: Sequence[int]) -> list[tuple[int, int, float]]:
    pairs: list[tuple[int, int, float]] = []
    selected = list(functions)
    for offset, f in enumerate(selected):
        for g in selected[offset + 1 :]:
            coefficient = sum(
                float(flow_matrices.matrices[key][f - 1, g - 1]) for key in FLOW_CLASSES
            )
            if coefficient > 1e-12:
                pairs.append((f, g, coefficient))
    return pairs


def _validate_multiflow_options(options: MultiFlowOptions) -> None:
    if options.rho < 0 or options.beta < 0:
        raise ValueError("rho and beta must be non-negative")
    if options.exposure_window_min <= 0:
        raise ValueError("exposure_window_min must be positive")
    missing = set(FLOW_CLASSES) - set(options.flow_weights)
    if missing:
        raise ValueError(f"Missing flow weights: {sorted(missing)}")
    if set(("P", "S", "M")) - set(options.clean_load_weights):
        raise ValueError("clean_load_weights must contain P, S and M")


def _pulp_edge_terms(
    *,
    pairs: list[tuple[int, int, float]],
    locations: list[int],
    flow_matrices: FlowMatrices,
    artifacts: NetworkArtifacts,
) -> dict[tuple[str, str], list[tuple[float, tuple[int, int, int, int]]]]:
    terms: dict[tuple[str, str], list[tuple[float, tuple[int, int, int, int]]]] = {}
    for f, g, _ in pairs:
        for key in FLOW_CLASSES:
            volume = float(flow_matrices.matrices[key][f - 1, g - 1])
            if volume <= 1e-12:
                continue
            for i in locations:
                for j in locations:
                    variable_key = (f, i, g, j)
                    for edge_id in artifacts.path_edges(key, i, j):
                        terms.setdefault((key, edge_id), []).append((volume, variable_key))
    return terms


def _pulp_objective(
    pulp: Any,
    *,
    pairs: list[tuple[int, int, float]],
    locations: list[int],
    y: Any,
    flow_matrices: FlowMatrices,
    inst: Instance,
    artifacts: NetworkArtifacts | None,
    flow_weights: dict[str, float],
    use_flow_specific_distances: bool,
) -> Any:
    terms = []
    for f, g, _ in pairs:
        for i in locations:
            for j in locations:
                if use_flow_specific_distances:
                    assert artifacts is not None
                    coefficient = sum(
                        float(flow_weights[key])
                        * float(flow_matrices.matrices[key][f - 1, g - 1])
                        * artifacts.distance(key, i, j)
                        for key in FLOW_CLASSES
                    )
                else:
                    coefficient = float(inst.dist(i, j)) * sum(
                        float(flow_weights[key]) * float(flow_matrices.matrices[key][f - 1, g - 1])
                        for key in FLOW_CLASSES
                    )
                if abs(coefficient) > 1e-12:
                    terms.append(coefficient * y[f, i, g, j])
    return pulp.lpSum(terms)


def _solve_multiflow_pulp(
    model_name: str,
    inst: Instance,
    functions: list[int],
    locations: list[int],
    pairs: list[tuple[int, int, float]],
    flow_matrices: FlowMatrices,
    artifacts: NetworkArtifacts | None,
    solver_options: SolverOptions,
    multiflow: MultiFlowOptions,
    use_flow_specific_distances: bool,
    use_exposure: bool,
) -> LayoutSolution:
    import pulp

    model = pulp.LpProblem(model_name, pulp.LpMinimize)
    x = {(f, i): pulp.LpVariable(f"x_{f}_{i}", cat="Binary") for f in functions for i in locations}
    w = {(f, i): pulp.LpVariable(f"w_{f}_{i}", cat="Binary") for f in functions for i in locations}
    t = {(f, i): pulp.LpVariable(f"t_{f}_{i}", lowBound=0, upBound=1) for f in functions for i in locations}
    y = {
        (f, i, g, j): pulp.LpVariable(f"y_{f}_{i}_{g}_{j}", lowBound=0, upBound=1)
        for f, g, _ in pairs
        for i in locations
        for j in locations
    }
    _add_pulp_chapter5_constraints(model, pulp, inst, functions, locations, pairs, x, w, t, y)
    if not solver_options.strengthen:
        for name in list(model.constraints):
            if name.startswith("yxtie_"):
                del model.constraints[name]
    if solver_options.apply_locks:
        _add_pulp_lock_constraints(model, pulp, inst, functions, locations, x, w, t)
    restriction_counts = _add_pulp_mf_restrictions(
        model,
        pulp,
        pairs,
        locations,
        y,
        flow_matrices,
        artifacts,
        multiflow,
        inst,
    )

    efficiency = _pulp_objective(
        pulp,
        pairs=pairs,
        locations=locations,
        y=y,
        flow_matrices=flow_matrices,
        inst=inst,
        artifacts=artifacts,
        flow_weights=multiflow.flow_weights,
        use_flow_specific_distances=use_flow_specific_distances,
    )
    theta: dict[str, Any] = {}
    congestion: dict[str, Any] = {}
    if use_exposure:
        assert artifacts is not None
        loads, theta, congestion = _add_pulp_exposure_terms(
            model,
            pulp,
            pairs,
            locations,
            y,
            flow_matrices,
            artifacts,
            multiflow,
        )
        exposure = pulp.lpSum(float(artifacts.edges[e]["hazard"]) * variable for e, variable in theta.items())
        congestion_term = pulp.lpSum(float(artifacts.edges[e]["hazard"]) * variable for e, variable in congestion.items())
        objective = efficiency + multiflow.rho * exposure + multiflow.beta * congestion_term
    else:
        loads = {}
        objective = efficiency
    model += objective
    for (f,i),v in w.items():
        if solver_options.warm_start_placements:
            v.setInitialValue(int(i in solver_options.warm_start_placements.get(f,[])))
    for (f,i),v in t.items():
        if solver_options.warm_start_fractions:
            v.setInitialValue(solver_options.warm_start_fractions.get((f,i),0.))
    _pulp_apply_warm_start(x, y, functions, locations, pairs, solver_options.warm_start_centers)

    if solver_options.backend == "highs":
        trace_rows = []
        class WarmHiGHS(pulp.HiGHS):
            def callSolver(self, lp):
                import numpy as np
                initial=[v for v in lp.variables() if v.varValue is not None]
                if initial:
                    lp.solverModel.setSolution(len(initial),np.array([v.index for v in initial],dtype=np.int32),np.array([v.varValue for v in initial],dtype=float))
                def observe(event):
                    out=event.data_out
                    row={"seconds":float(out.running_time),"incumbent":_finite_or_none(out.mip_primal_bound),"bound":_finite_or_none(out.mip_dual_bound),"gap":_finite_or_none(out.mip_gap),"nodes":int(out.mip_node_count)}
                    if not trace_rows or row["seconds"]-trace_rows[-1]["seconds"]>=.1 or row["incumbent"]!=trace_rows[-1]["incumbent"]:
                        trace_rows.append(row)
                lp.solverModel.cbMipLogging.subscribe(observe)
                lp.solverModel.cbMipImprovingSolution.subscribe(observe)
                lp.solverModel.run()
        solver = WarmHiGHS(msg=True, log_to_console=solver_options.verbose, timeLimit=solver_options.time_limit_s,
                            threads=solver_options.threads, gapRel=solver_options.mip_gap,
                            random_seed=solver_options.seed, log_file=solver_options.log_path or "")
    else:
        from hammerfest.portable_solver import make_solver
        solver = make_solver(msg=solver_options.verbose, timeLimit=solver_options.time_limit_s,
                                  threads=solver_options.threads, gapRel=solver_options.mip_gap,
                                  logPath=solver_options.log_path,
                                  warmStart=bool(solver_options.warm_start_centers))
    started = time.time()
    model.solve(solver)
    runtime = time.time() - started
    if solver_options.backend == "highs":
        h = model.solverModel
        info = h.getInfo()
        native_status = h.modelStatusToString(h.getModelStatus())
        feasible = info.primal_solution_status == 2 and info.max_integrality_violation < 1e-5
        bound = _finite_or_none(info.mip_dual_bound)
        gap = _finite_or_none(info.mip_gap) if feasible else None
        nodes = int(info.mip_node_count)
        trace_rows.append({"seconds":float(h.getRunTime()),"incumbent":_finite_or_none(h.getObjectiveValue()) if feasible else None,"bound":bound,"gap":gap,"nodes":nodes})
        if solver_options.log_path:
            from pathlib import Path
            import json
            Path(solver_options.log_path+".trace.json").write_text(json.dumps(trace_rows,allow_nan=False,indent=2))
    else:
        feasible = model.sol_status in (pulp.LpSolutionOptimal, pulp.LpSolutionIntegerFeasible)
        native_status = "Optimal" if model.sol_status == pulp.LpSolutionOptimal else pulp.LpSolution[model.sol_status]
        bound = gap = nodes = None
    # Never extract a fractional LP relaxation as an integer incumbent.
    if feasible:
        bad = [v.name for v in model.variables() if v.isInteger() and abs(v.value()-round(v.value())) > 1e-5]
        bad += [name for name, c in model.constraints.items() if not c.valid(1e-5)]
        if bad:
            raise RuntimeError(f"Incumbent validation failed: {bad[:10]}")
        centers, placements, fractions = _extract_pulp_solution(inst, functions, locations, x, w, t)
    else:
        centers, placements, fractions = {}, {}, {}
    objective_value = pulp.value(model.objective) if feasible else None

    solution = LayoutSolution(
        model_name=model_name,
        status=native_status,
        objective=_finite_or_none(objective_value),
        runtime_s=runtime,
        mip_gap=gap,
        centers=centers,
        placements=placements,
        fractions=fractions,
        assignment={f: inst.floor_of[i] for f, i in centers.items()},
        metadata={
            "backend_details": {"variables": len(model.variables()), "constraints": len(model.constraints), "restrictions": restriction_counts, "best_bound": bound, "node_count": nodes, "validated_incumbent": feasible, "log_path": solver_options.log_path},
            "pulp_edge_load_variables": len(loads),
            "pulp_theta_variables": len(theta),
            "pulp_congestion_variables": len(congestion),
        },
    )
    return solution


def _add_pulp_exposure_terms(
    model: Any,
    pulp: Any,
    pairs: list[tuple[int, int, float]],
    locations: list[int],
    y: Any,
    flow_matrices: FlowMatrices,
    artifacts: NetworkArtifacts,
    options: MultiFlowOptions,
) -> tuple[dict[tuple[str, str], Any], dict[str, Any], dict[str, Any]]:
    terms = _pulp_edge_terms(pairs=pairs, locations=locations, flow_matrices=flow_matrices, artifacts=artifacts)
    loads = {key: pulp.LpVariable(f"L_{key[0]}_{key[1]}", lowBound=0) for key in terms}
    for (flow_class, edge_id), pieces in terms.items():
        model += loads[flow_class, edge_id] == pulp.lpSum(
            coefficient * y[variable_key] for coefficient, variable_key in pieces
        ), f"load_{flow_class}_{edge_id}"

    active_edges = sorted({edge_id for _flow, edge_id in terms})
    theta = {edge_id: pulp.LpVariable(f"theta_{edge_id}", lowBound=0) for edge_id in active_edges}
    congestion = {edge_id: pulp.LpVariable(f"congestion_{edge_id}", lowBound=0) for edge_id in active_edges}
    for edge_id in active_edges:
        clean = pulp.lpSum(
            float(options.clean_load_weights[key]) * loads[key, edge_id]
            for key in ("P", "S", "M")
            if (key, edge_id) in loads
        )
        dirty = float(options.dirty_load_weight) * loads["W", edge_id] if ("W", edge_id) in loads else 0.0
        total = pulp.lpSum(loads[key, edge_id] for key in FLOW_CLASSES if (key, edge_id) in loads)
        threshold = float(artifacts.edges[edge_id]["capacity"]) * options.exposure_window_min
        model += theta[edge_id] >= clean + dirty - threshold, f"hinge_clean_dirty_{edge_id}"
        # A separate total-load hinge is the optional linear congestion proxy.
        model += congestion[edge_id] >= total - threshold, f"hinge_total_load_{edge_id}"
    return loads, theta, congestion


def _add_pulp_mf_restrictions(
    model: Any,
    pulp: Any,
    pairs: list[tuple[int, int, float]],
    locations: list[int],
    y: Any,
    flow_matrices: FlowMatrices,
    artifacts: NetworkArtifacts | None,
    options: MultiFlowOptions,
    inst: Instance,
) -> dict[str, int]:
    counts = {"hard_zoning_forbidden_y": 0, "separation_constraints": 0}
    if options.hard_zoning:
        if artifacts is None:
            raise ValueError("hard_zoning needs network artifacts")
        protected = set(options.protected_edge_categories)
        for f, g, _ in pairs:
            if float(flow_matrices.matrices["W"][f - 1, g - 1]) <= 1e-12:
                continue
            for i in locations:
                for j in locations:
                    forbidden = any(
                        artifacts.edges[edge_id]["category"] in protected
                        for edge_id in artifacts.path_edges("W", i, j)
                    )
                    if forbidden:
                        model += y[f, i, g, j] == 0, f"dirty_zoning_{f}_{i}_{g}_{j}"
                        counts["hard_zoning_forbidden_y"] += 1
    for index, item in enumerate(options.separation_pairs):
        f = int(item["f"])
        g = int(item["g"])
        minimum = float(item.get("min_distance", 0.0))
        if f == g or f not in {p[0] for p in pairs} | {p[1] for p in pairs} or g not in {p[0] for p in pairs} | {p[1] for p in pairs}:
            continue
        for i in locations:
            for j in locations:
                if i == j or inst.dist(i, j) < minimum:
                    key = _ordered_pair_key(f, i, g, j)
                    if key in y:
                        model += y[key] == 0, f"separation_{index}_{i}_{j}"
                        counts["separation_constraints"] += 1
    return counts


def _ordered_pair_key(f: int, i: int, g: int, j: int) -> tuple[int, int, int, int]:
    return (f, i, g, j) if f < g else (g, j, f, i)


def _pulp_apply_warm_start(
    x: Any,
    y: Any,
    functions: list[int],
    locations: list[int],
    pairs: list[tuple[int, int, float]],
    centers: dict[int, int],
) -> None:
    if not centers:
        return
    for f in functions:
        if centers.get(f) not in locations:
            continue
        for i in locations:
            x[f, i].setInitialValue(int(centers[f] == i))
    for f, g, _ in pairs:
        if centers.get(f) not in locations or centers.get(g) not in locations:
            continue
        for i in locations:
            for j in locations:
                y[f, i, g, j].setInitialValue(int(centers[f] == i and centers[g] == j))


def _new_gurobi_model_with_wls_retry(
    gp: Any,
    model_name: str,
    *,
    retry_delays_s: Sequence[float] = (15.0, 30.0, 60.0),
) -> Any:
    """Create a Gurobi model while tolerating transient WLS transport faults.

    The retry boundary is deliberately limited to environment/model creation.
    A failure after optimization starts is never retried here, so deterministic
    model, data, numerical, or resource failures remain visible to Slurm.
    """

    transient_markers = (
        "tls connect error",
        "unexpected eof",
        "token.gurobi.com",
        "too many sessions",
        "connection reset",
        "connection timed out",
        "unable to connect",
    )
    delays = tuple(float(value) for value in retry_delays_s)
    for attempt in range(len(delays) + 1):
        try:
            return gp.Model(model_name)
        except gp.GurobiError as exc:
            message = str(exc).lower()
            transient = any(marker in message for marker in transient_markers)
            if not transient or attempt >= len(delays):
                raise
            print(
                f"Transient Gurobi WLS connection failure; retry "
                f"{attempt + 1}/{len(delays)} after {delays[attempt]:g}s: {exc}",
                file=sys.stderr,
                flush=True,
            )
            try:
                gp.disposeDefaultEnv()
            except Exception:
                pass
            time.sleep(delays[attempt])

    raise RuntimeError("unreachable Gurobi WLS retry state")


def _solve_multiflow_gurobi(
    model_name: str,
    inst: Instance,
    functions: list[int],
    locations: list[int],
    pairs: list[tuple[int, int, float]],
    flow_matrices: FlowMatrices,
    artifacts: NetworkArtifacts | None,
    solver_options: SolverOptions,
    multiflow: MultiFlowOptions,
    use_flow_specific_distances: bool,
    use_exposure: bool,
) -> LayoutSolution:
    import gurobipy as gp
    from gurobipy import GRB

    model = _new_gurobi_model_with_wls_retry(gp, model_name)
    model.Params.OutputFlag = int(solver_options.verbose)
    model.Params.TimeLimit = int(solver_options.time_limit_s)
    model.Params.Threads = max(1, int(solver_options.threads))
    if solver_options.mip_gap is not None:
        model.Params.MIPGap = float(solver_options.mip_gap)
    if solver_options.mip_focus is not None:
        model.Params.MIPFocus = int(solver_options.mip_focus)
    if solver_options.method is not None:
        model.Params.Method = int(solver_options.method)
    if solver_options.node_method is not None:
        model.Params.NodeMethod = int(solver_options.node_method)
    if solver_options.soft_mem_limit_gb is not None:
        model.Params.SoftMemLimit = float(solver_options.soft_mem_limit_gb)
    x = model.addVars([(f, i) for f in functions for i in locations], vtype=GRB.BINARY, name="x")
    w = model.addVars([(f, i) for f in functions for i in locations], vtype=GRB.BINARY, name="w")
    t = model.addVars([(f, i) for f in functions for i in locations], lb=0, ub=1, name="t")
    y_keys = [(f, i, g, j) for f, g, _ in pairs for i in locations for j in locations]
    y = model.addVars(y_keys, lb=0, ub=1, name="y")
    _add_gurobi_chapter5_constraints(model, gp, inst, functions, locations, pairs, x, w, t, y)
    if solver_options.apply_locks:
        _add_gurobi_lock_constraints(model, gp, inst, functions, locations, x, w, t)
    restriction_counts = _add_gurobi_mf_restrictions(
        model, pairs, locations, y, flow_matrices, artifacts, multiflow, inst
    )

    efficiency = _gurobi_objective(
        gp,
        pairs=pairs,
        locations=locations,
        y=y,
        flow_matrices=flow_matrices,
        inst=inst,
        artifacts=artifacts,
        flow_weights=multiflow.flow_weights,
        use_flow_specific_distances=use_flow_specific_distances,
    )
    theta: dict[str, Any] = {}
    congestion: dict[str, Any] = {}
    loads: dict[tuple[str, str], Any] = {}
    if use_exposure:
        assert artifacts is not None
        loads, theta, congestion = _add_gurobi_exposure_terms(
            model, gp, pairs, locations, y, flow_matrices, artifacts, multiflow
        )
        exposure = gp.quicksum(float(artifacts.edges[e]["hazard"]) * variable for e, variable in theta.items())
        congestion_term = gp.quicksum(float(artifacts.edges[e]["hazard"]) * variable for e, variable in congestion.items())
        model.setObjective(efficiency + multiflow.rho * exposure + multiflow.beta * congestion_term, GRB.MINIMIZE)
    else:
        model.setObjective(efficiency, GRB.MINIMIZE)
    _gurobi_apply_warm_start(x, y, functions, locations, pairs, solver_options.warm_start_centers)

    started = time.time()
    model.optimize()
    runtime = time.time() - started
    status = _gurobi_status_label(GRB, model.Status)
    centers: dict[int, int] = {}
    placements: dict[int, list[int]] = {f: [] for f in functions}
    fractions: dict[tuple[int, int], float] = {}
    if model.SolCount > 0:
        for f in functions:
            for i in locations:
                if x[f, i].X > 0.5:
                    centers[f] = i
                if w[f, i].X > 0.5:
                    placements[f].append(i)
                if t[f, i].X > 1e-6:
                    fractions[f, i] = float(t[f, i].X)
    return LayoutSolution(
        model_name=model_name,
        status=status,
        objective=float(model.ObjVal) if model.SolCount > 0 else None,
        runtime_s=runtime,
        mip_gap=float(model.MIPGap) if model.SolCount > 0 else None,
        centers=centers,
        placements=placements,
        fractions=fractions,
        assignment={f: inst.floor_of[i] for f, i in centers.items()},
        metadata={
            "backend_details": {
                "variables": int(model.NumVars),
                "constraints": int(model.NumConstrs),
                "restrictions": restriction_counts,
                "best_bound": float(model.ObjBound),
                "node_count": float(model.NodeCount),
                "solution_count": int(model.SolCount),
                "requested_mip_gap": solver_options.mip_gap,
                "mip_focus": solver_options.mip_focus,
                "method": solver_options.method,
                "node_method": solver_options.node_method,
                "soft_mem_limit_gb": solver_options.soft_mem_limit_gb,
            },
            "gurobi_edge_load_variables": len(loads),
            "gurobi_theta_variables": len(theta),
            "gurobi_congestion_variables": len(congestion),
        },
    )


def _gurobi_objective(
    gp: Any,
    *,
    pairs: list[tuple[int, int, float]],
    locations: list[int],
    y: Any,
    flow_matrices: FlowMatrices,
    inst: Instance,
    artifacts: NetworkArtifacts | None,
    flow_weights: dict[str, float],
    use_flow_specific_distances: bool,
) -> Any:
    terms = []
    for f, g, _ in pairs:
        for i in locations:
            for j in locations:
                if use_flow_specific_distances:
                    assert artifacts is not None
                    coefficient = sum(
                        float(flow_weights[key]) * float(flow_matrices.matrices[key][f - 1, g - 1]) * artifacts.distance(key, i, j)
                        for key in FLOW_CLASSES
                    )
                else:
                    coefficient = float(inst.dist(i, j)) * sum(
                        float(flow_weights[key]) * float(flow_matrices.matrices[key][f - 1, g - 1])
                        for key in FLOW_CLASSES
                    )
                if abs(coefficient) > 1e-12:
                    terms.append(coefficient * y[f, i, g, j])
    return gp.quicksum(terms)


def _add_gurobi_exposure_terms(
    model: Any,
    gp: Any,
    pairs: list[tuple[int, int, float]],
    locations: list[int],
    y: Any,
    flow_matrices: FlowMatrices,
    artifacts: NetworkArtifacts,
    options: MultiFlowOptions,
) -> tuple[dict[tuple[str, str], Any], dict[str, Any], dict[str, Any]]:
    terms = _pulp_edge_terms(pairs=pairs, locations=locations, flow_matrices=flow_matrices, artifacts=artifacts)
    loads = {key: model.addVar(lb=0, name=f"L_{key[0]}_{key[1]}") for key in terms}
    for (flow_class, edge_id), pieces in terms.items():
        model.addConstr(
            loads[flow_class, edge_id] == gp.quicksum(coefficient * y[variable_key] for coefficient, variable_key in pieces),
            name=f"load_{flow_class}_{edge_id}",
        )
    active_edges = sorted({edge_id for _flow, edge_id in terms})
    theta = {edge_id: model.addVar(lb=0, name=f"theta_{edge_id}") for edge_id in active_edges}
    congestion = {edge_id: model.addVar(lb=0, name=f"congestion_{edge_id}") for edge_id in active_edges}
    for edge_id in active_edges:
        clean = gp.quicksum(
            float(options.clean_load_weights[key]) * loads[key, edge_id]
            for key in ("P", "S", "M")
            if (key, edge_id) in loads
        )
        dirty = float(options.dirty_load_weight) * loads["W", edge_id] if ("W", edge_id) in loads else 0.0
        total = gp.quicksum(loads[key, edge_id] for key in FLOW_CLASSES if (key, edge_id) in loads)
        threshold = float(artifacts.edges[edge_id]["capacity"]) * options.exposure_window_min
        model.addConstr(theta[edge_id] >= clean + dirty - threshold, name=f"hinge_clean_dirty_{edge_id}")
        model.addConstr(congestion[edge_id] >= total - threshold, name=f"hinge_total_load_{edge_id}")
    return loads, theta, congestion


def _add_gurobi_mf_restrictions(
    model: Any,
    pairs: list[tuple[int, int, float]],
    locations: list[int],
    y: Any,
    flow_matrices: FlowMatrices,
    artifacts: NetworkArtifacts | None,
    options: MultiFlowOptions,
    inst: Instance,
) -> dict[str, int]:
    counts = {"hard_zoning_forbidden_y": 0, "separation_constraints": 0}
    if options.hard_zoning:
        if artifacts is None:
            raise ValueError("hard_zoning needs network artifacts")
        protected = set(options.protected_edge_categories)
        for f, g, _ in pairs:
            if float(flow_matrices.matrices["W"][f - 1, g - 1]) <= 1e-12:
                continue
            for i in locations:
                for j in locations:
                    if any(artifacts.edges[e]["category"] in protected for e in artifacts.path_edges("W", i, j)):
                        model.addConstr(y[f, i, g, j] == 0, name=f"dirty_zoning_{f}_{i}_{g}_{j}")
                        counts["hard_zoning_forbidden_y"] += 1
    function_set = {p[0] for p in pairs} | {p[1] for p in pairs}
    for index, item in enumerate(options.separation_pairs):
        f, g = int(item["f"]), int(item["g"])
        if f == g or f not in function_set or g not in function_set:
            continue
        minimum = float(item.get("min_distance", 0.0))
        for i in locations:
            for j in locations:
                if i == j or inst.dist(i, j) < minimum:
                    key = _ordered_pair_key(f, i, g, j)
                    if key in y:
                        model.addConstr(y[key] == 0, name=f"separation_{index}_{i}_{j}")
                        counts["separation_constraints"] += 1
    return counts


def _gurobi_apply_warm_start(
    x: Any,
    y: Any,
    functions: list[int],
    locations: list[int],
    pairs: list[tuple[int, int, float]],
    centers: dict[int, int],
) -> None:
    if not centers:
        return
    for f in functions:
        if centers.get(f) not in locations:
            continue
        for i in locations:
            x[f, i].Start = int(centers[f] == i)
    for f, g, _ in pairs:
        if centers.get(f) not in locations or centers.get(g) not in locations:
            continue
        for i in locations:
            for j in locations:
                y[f, i, g, j].Start = int(centers[f] == i and centers[g] == j)


def _attach_evaluation(
    solution: LayoutSolution,
    inst: Instance,
    flow_matrices: FlowMatrices,
    artifacts: NetworkArtifacts,
    options: MultiFlowOptions,
) -> None:
    evaluation = evaluate_layout(
        solution,
        flow_matrices=flow_matrices,
        artifacts=artifacts,
        inst=inst,
        flow_weights=options.flow_weights,
        clean_load_weights=options.clean_load_weights,
        dirty_load_weight=options.dirty_load_weight,
        exposure_window_min=options.exposure_window_min,
        baseline_centers=solution.metadata.get("baseline_centers", {}),
    )
    solution.edge_loads = {
        edge_id: {key: float(value) for key, value in values.items() if key in FLOW_CLASSES}
        for edge_id, values in evaluation["edge_loads"].items()
    }
    solution.theta = {edge_id: float(value) for edge_id, value in evaluation["theta"].items()}
    solution.objective_components = {
        "efficiency": float(evaluation["weighted_efficiency"]),
        "exposure": float(evaluation["exposure_hinge"]),
        "congestion_index": float(evaluation["congestion_index"]),
        "CDX": float(evaluation["CDX"]),
    }
    solution.metadata["evaluation"] = evaluation


def _finite_or_none(value: Any) -> float | None:
    if value is None:
        return None
    number = float(value)
    return number if math.isfinite(number) else None


def _model_mip_gap(model: Any) -> float | None:
    try:
        return _finite_or_none(model.MIPGap)
    except Exception:
        return None
