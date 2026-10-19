"""Find an audited feasible direct-neighbor warm start (not M0/M2 optimality)."""
from __future__ import annotations
import argparse
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import pulp
from hammerfest.model_onestage import _add_pulp_chapter5_constraints, _add_pulp_lock_constraints, _extract_pulp_solution
from mf_hflp.io import load_hammerfest_instance, load_solution, write_solution
from mf_hflp.types import LayoutSolution
from mf_hflp.validation import audit_locked_solution


def solve_seed(model, args):
    if args.backend == "cbc":
        model.solve(pulp.PULP_CBC_CMD(msg=True, timeLimit=args.time_limit, threads=args.threads))
        return model.sol_status in (pulp.LpSolutionOptimal, pulp.LpSolutionIntegerFeasible)
    import gurobipy as gp
    from hammerfest.gurobi_runtime import new_gurobi_model_with_wls_retry

    gm = new_gurobi_model_with_wls_retry(gp, "manual_neighbor_feasible_seed")
    try:
        gm.Params.Threads = args.threads
        gm.Params.TimeLimit = args.time_limit
        gm.Params.Method = 1
        gm.Params.NodeMethod = 1
        gm.Params.MIPFocus = 1
        gm.Params.SoftMemLimit = 12
        gm.Params.IntFeasTol = 1e-6
        gm.Params.FeasibilityTol = 1e-7
        variables = model.variables()
        gv = {v: gm.addVar(lb=v.lowBound if v.lowBound is not None else -gp.GRB.INFINITY,
                          ub=v.upBound if v.upBound is not None else gp.GRB.INFINITY,
                          vtype=gp.GRB.INTEGER if v.cat == pulp.LpInteger else gp.GRB.CONTINUOUS,
                          name=v.name) for v in variables}

        def expression(expr):
            return gp.LinExpr([float(c) for v,c in expr.items()], [gv[v] for v,c in expr.items()]) + float(expr.constant)

        for name, constraint in model.constraints.items():
            expr = expression(constraint)
            gm.addConstr(expr == 0 if constraint.sense == 0 else expr <= 0 if constraint.sense < 0 else expr >= 0, name=name)
        gm.setObjective(expression(model.objective), gp.GRB.MINIMIZE)
        gm.optimize()
        if gm.SolCount == 0:
            return False
        for v in variables:
            v.varValue = gv[v].X
        return True
    finally:
        gm.dispose()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--reference", type=Path, default=ROOT / "outputs/solutions/F_M2_q10_rho10.json")
    parser.add_argument("--output", type=Path, default=ROOT / "outputs/adjacency_review/manual_neighbor_seed.json")
    parser.add_argument("--time-limit", type=int, default=1200)
    parser.add_argument("--threads", type=int, default=4)
    parser.add_argument("--backend", choices=["gurobi", "cbc"], default="gurobi")
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError(f"Choose a new output path: {args.output}")
    inst = load_hammerfest_instance(neighbor_mode="paper_manual", apply_locks=True)
    ref = load_solution(args.reference)
    fns, locs = inst.functions, inst.locations
    model = pulp.LpProblem("manual_neighbor_feasible_seed", pulp.LpMinimize)
    x = pulp.LpVariable.dicts("x", [(f,i) for f in fns for i in locs], cat="Binary")
    w = pulp.LpVariable.dicts("w", [(f,i) for f in fns for i in locs], cat="Binary")
    t = pulp.LpVariable.dicts("t", [(f,i) for f in fns for i in locs], lowBound=0, upBound=1)
    _add_pulp_chapter5_constraints(model, pulp, inst, fns, locs, [], x,w,t,{})
    _add_pulp_lock_constraints(model, pulp, inst, fns, locs, x,w,t)
    # First favor retaining centers, then short relocation, then fewer occupied
    # locations. This objective only creates a warm start for later M0/M2 solves.
    model += pulp.lpSum((10000 * (i != ref.centers[f]) + inst.dist(ref.centers[f], i)) * x[f,i] for f in fns for i in locs) + .001 * pulp.lpSum(w.values())
    started = time.monotonic()
    has_incumbent = solve_seed(model, args)
    if not has_incumbent or not model.valid(1e-5):
        raise RuntimeError("No verified integer incumbent; no solution file written")
    centers, placements, fractions = _extract_pulp_solution(inst, fns, locs, x,w,t)
    for f, occupied in placements.items():
        if any(i != centers[f] and i not in inst.neighbors[centers[f]] for i in occupied):
            raise RuntimeError(f"Direct-neighbor audit failed for F{f}")
    seed = LayoutSolution(
        model_name="ManualNeighborSeed", status="Feasible", objective=None,
        runtime_s=time.monotonic()-started, mip_gap=None,
        centers=centers, placements=placements, fractions=fractions,
        assignment={f:inst.floor_of[c] for f,c in centers.items()},
        metadata={"instance_id":"F", "neighborhood":inst.neighborhood_metadata,
                  "purpose":"feasible warm start only; neither M0 nor M2 objective optimized",
                  "seed_objective":pulp.value(model.objective),
                  "seed_backend":args.backend,
                  "reference":str(args.reference),
                  "changed_centers":sum(centers[f] != ref.centers[f] for f in fns),
                  "all_model_constraints_verified":True},
    )
    audit = audit_locked_solution(seed, inst)
    if not audit["valid"]:
        raise RuntimeError(audit)
    seed.metadata["lock_audit"] = audit
    write_solution(args.output, seed)
    print(f"VERIFIED_SEED={args.output}; changed_centers={seed.metadata['changed_centers']}")


if __name__ == "__main__":
    main()
