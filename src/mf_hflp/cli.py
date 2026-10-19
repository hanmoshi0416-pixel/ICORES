from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from typing import Any

from .config import load_config
from .evaluator import compare_evaluations, evaluate_layout, solution_from_centers
from .experiments import (
    ablation_grid,
    e8_simulation_tasks,
    experiment_catalogue,
    lambda_grid,
    rho_calibrated_grid,
    rho_grid,
    simplex_weight_grid,
)
from .flow_data import FlowMatrices, flow_statistics_rows, generate_flow_matrices
from .io import (
    allocation_to_centers,
    load_hammerfest_instance,
    load_simulation_data,
    load_solution,
    write_json,
    write_solution,
)
from .multinetwork import NetworkArtifacts, build_multinetwork, validate_distance_pairs
from .paths import output_dir, project_root
from .r_instance import (
    RInstance,
    apply_r_instance_overrides,
    build_compact_r_instance,
    build_r_instance,
    r_instance_flow_coverage,
)
from .simulation_adapter import export_simulation_report, flow_trace_index, run_layout_simulation, run_solution_simulation
from .solver import MultiFlowOptions, SolverOptions, solve_m0, solve_m1, solve_m2
from .stage1 import stage1_feasibility_precheck
from .visuals import (
    save_clean_dirty_edge_map,
    save_distance_difference_heatmap,
    save_flow_summary_figure,
    save_solution_floor_map,
)


def _path(value: str | Path) -> Path:
    path = Path(value)
    return path if path.is_absolute() else project_root() / path


def _parse_csv(value: str, cast: type = str) -> list[Any]:
    return [cast(item.strip()) for item in value.split(",") if item.strip()]


def _write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    keys = sorted({key for row in rows for key in row}) if rows else []
    with path.open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=keys)
        writer.writeheader()
        writer.writerows(rows)


def _solver_options(args: argparse.Namespace, config: dict[str, Any], warm_start: dict[int, int] | None = None) -> SolverOptions:
    return SolverOptions(
        backend=args.backend,
        time_limit_s=int(args.time_limit or config["time_limit_s"]),
        threads=int(args.threads or config["threads"]),
        mip_gap=None if getattr(args, "mip_gap", None) is None else float(args.mip_gap),
        mip_focus=None if getattr(args, "mip_focus", None) is None else int(args.mip_focus),
        method=None if getattr(args, "method", None) is None else int(args.method),
        node_method=None if getattr(args, "node_method", None) is None else int(args.node_method),
        soft_mem_limit_gb=(
            None
            if getattr(args, "soft_mem_limit", None) is None
            else float(args.soft_mem_limit)
        ),
        verbose=bool(args.verbose),
        apply_locks=bool(args.apply_locks),
        warm_start_centers=warm_start or {},
    )


def _multiflow_options(args: argparse.Namespace, config: dict[str, Any]) -> MultiFlowOptions:
    flow_weights = dict(config["flow_weights"])
    if getattr(args, "weights", None):
        flow_weights.update(json.loads(args.weights))
    return MultiFlowOptions(
        flow_weights={key: float(value) for key, value in flow_weights.items()},
        clean_load_weights={key: float(value) for key, value in config["clean_load_weights"].items()},
        dirty_load_weight=float(config["dirty_load_weight"]),
        rho=float(args.rho if getattr(args, "rho", None) is not None else config["rho"]),
        beta=float(args.beta if getattr(args, "beta", None) is not None else config["beta"]),
        exposure_window_min=float(config["exposure_window_min"]),
        hard_zoning=bool(args.hard_zoning or config["hard_zoning"]),
        protected_edge_categories=tuple(config["protected_edge_categories"]),
        separation_pairs=list(config["separation_pairs"]),
    )


def command_prepare(args: argparse.Namespace) -> int:
    config = load_config(args.config)
    data = load_simulation_data()
    seeds = list(range(args.seed_start, args.seed_start + args.seed_count))
    out = _path(args.output_dir or "outputs/inputs")
    out.mkdir(parents=True, exist_ok=True)
    scenario_ids = _parse_csv(args.scenarios)
    created: dict[str, Any] = {"flows": {}, "network": None, "r_instance": None, "r_instances": {}}
    for scenario_id in scenario_ids:
        matrices = generate_flow_matrices(data["scenarios"], scenario_id=scenario_id, seeds=seeds, demand_scale=args.demand_scale)
        flow_path = matrices.save(out / f"flows_{scenario_id}.npz")
        stats = {"audit": matrices.audit, "statistics": flow_statistics_rows(matrices)}
        write_json(out / f"flows_{scenario_id}_audit.json", stats)
        _write_csv(out / f"flows_{scenario_id}_statistics.csv", stats["statistics"])
        save_flow_summary_figure(matrices, out / f"flows_{scenario_id}_summary.png")
        created["flows"][scenario_id] = str(flow_path)

    if not args.skip_network:
        artifacts = build_multinetwork(args.allocation_id, exposure_window_min=float(config["exposure_window_min"]))
        network_dir = out / f"network_{args.allocation_id}"
        artifacts.save(network_dir)
        checks = validate_distance_pairs(artifacts)
        write_json(network_dir / "five_pair_validation.json", {"rows": checks})
        _write_csv(network_dir / "five_pair_validation.csv", checks)
        save_distance_difference_heatmap(artifacts, network_dir / "D_P_minus_D_W_heatmap.png")
        created["network"] = str(network_dir)

    if args.make_r:
        baseline_path = out / "flows_baseline.npz"
        if not baseline_path.exists():
            raise FileNotFoundError("R-instance needs baseline flow matrices; include baseline in --scenarios")
        matrices = FlowMatrices.load(baseline_path)
        instance = load_hammerfest_instance(
            area_increase_pct=float(config["r_instance"]["area_increase_pct"]),
            apply_locks=bool(config["r_instance"]["apply_hammerfest_locks"]),
        )
        r = build_r_instance(
            matrices,
            floor_of=instance.floor_of,
            floors=config["r_instance"]["floors"],
            target_functions=int(config["r_instance"]["target_functions"]),
            min_functions=int(config["r_instance"]["min_functions"]),
            max_functions=int(config["r_instance"]["max_functions"]),
            max_locations=int(config["r_instance"]["max_locations"]),
            location_area=instance.area_location,
            function_area=instance.area_function,
        )
        r.metadata["flow_coverage"] = r_instance_flow_coverage(r, matrices)
        r_path = r.save(out / "R1.json")
        created["r_instance"] = str(r_path)
        created["r_instances"]["R1"] = str(r_path)
        compact_zone_count = int(config["r_instance"].get("compact_zone_count", 0))
        if compact_zone_count > 0:
            compact = build_compact_r_instance(
                r,
                inst=instance,
                target_locations=compact_zone_count,
                instance_id="R2",
            )
            compact.metadata["flow_coverage"] = r_instance_flow_coverage(compact, matrices)
            compact_path = compact.save(out / "R2.json")
            created["r_instances"]["R2"] = str(compact_path)
    write_json(out / "prepare_manifest.json", created)
    print(json.dumps(created, ensure_ascii=False, indent=2))
    return 0


def _load_run_inputs(
    args: argparse.Namespace,
    config: dict[str, Any],
    *,
    apply_top_q: bool = True,
) -> tuple[RInstance | None, FlowMatrices, Any, NetworkArtifacts | None]:
    r = None if getattr(args, "full_instance", False) else RInstance.load(_path(args.r_instance))
    matrices = FlowMatrices.load(_path(args.flow_matrices))
    if apply_top_q and args.top_q is not None:
        matrices = matrices.filtered_top_q(float(args.top_q))
    instance = load_hammerfest_instance(
        area_increase_pct=float(config["r_instance"]["area_increase_pct"]),
        apply_locks=bool(args.apply_locks),
        neighbor_mode=getattr(args, "neighbor_mode", None) or config.get("neighbor_mode", "paper_manual" if r is None else "layout_neighbors"),
        layout_neighbor_hops=int(getattr(args, "layout_neighbor_hops", 2)),
    )
    if r is not None:
        apply_r_instance_overrides(r, instance)
    artifacts = NetworkArtifacts.load(_path(args.network)) if getattr(args, "network", None) else None
    return r, matrices, instance, artifacts


def command_solve(args: argparse.Namespace) -> int:
    config = load_config(args.config)
    r, matrices, instance, artifacts = _load_run_inputs(args, config)
    functions = instance.functions if r is None else r.functions
    locations = instance.locations if r is None else r.locations
    warm_start_solution = load_solution(_path(args.warm_start)) if args.warm_start else None
    warm_start = warm_start_solution.centers if warm_start_solution else {}
    options = _solver_options(args, config, warm_start)
    if warm_start_solution is not None:
        options.warm_start_placements = warm_start_solution.placements
        options.warm_start_fractions = warm_start_solution.fractions
    multiflow = _multiflow_options(args, config)
    model = args.model.upper()
    if r is None and model != "M0" and args.top_q is None:
        raise ValueError("Full M1/M2 confirmation runs must set --top-q to control y variables as required by the brief")
    if model == "M0":
        solution = solve_m0(instance, functions=functions, locations=locations, options=options)
    elif model == "M1":
        solution = solve_m1(instance, functions=functions, locations=locations, flow_matrices=matrices, options=options, multiflow=multiflow)
    elif model in {"M2", "M2-D", "M2-E"}:
        if artifacts is None:
            raise ValueError("M2 variants require --network")
        solution = solve_m2(
            instance,
            functions=functions,
            locations=locations,
            flow_matrices=matrices,
            artifacts=artifacts,
            options=options,
            multiflow=multiflow,
            model_name=model,
            use_flow_specific_distances=model != "M2-E",
            use_exposure=model != "M2-D",
        )
    else:
        raise ValueError("model must be M0, M1, M2, M2-D or M2-E")
    solution.metadata["instance_id"] = "F" if r is None else r.instance_id
    solution.metadata["r_instance_path"] = None if r is None else str(_path(args.r_instance))
    target = _path(args.output or f"outputs/solutions/{model}_{args.run_id}.json")
    write_solution(target, solution)
    print(json.dumps({"solution": str(target), "status": solution.status, "objective": solution.objective}, ensure_ascii=False))
    return 0


def command_evaluate(args: argparse.Namespace) -> int:
    config = load_config(args.config)
    r = RInstance.load(_path(args.r_instance))
    matrices = FlowMatrices.load(_path(args.flow_matrices))
    artifacts = NetworkArtifacts.load(_path(args.network))
    instance = load_hammerfest_instance(area_increase_pct=float(config["r_instance"]["area_increase_pct"]), apply_locks=False)
    apply_r_instance_overrides(r, instance)
    baseline_centers = allocation_to_centers(load_simulation_data()[args.allocation_id])
    solutions = []
    if args.include_as_built:
        solutions.append(solution_from_centers({key: baseline_centers[key] for key in r.functions if key in baseline_centers}, inst=instance))
    solutions.extend(load_solution(_path(item)) for item in _parse_csv(args.solutions))
    multiflow = _multiflow_options(args, config)
    reports = [
        evaluate_layout(
            solution,
            flow_matrices=matrices,
            artifacts=artifacts,
            inst=instance,
            flow_weights=multiflow.flow_weights,
            clean_load_weights=multiflow.clean_load_weights,
            dirty_load_weight=multiflow.dirty_load_weight,
            exposure_window_min=multiflow.exposure_window_min,
            baseline_centers=baseline_centers,
        )
        for solution in solutions
    ]
    rows = compare_evaluations(reports)
    target = _path(args.output or f"outputs/evaluation/{args.run_id}")
    target.mkdir(parents=True, exist_ok=True)
    write_json(target / "evaluation.json", {"reports": reports, "comparison": rows})
    _write_csv(target / "comparison.csv", rows)
    print(json.dumps({"evaluation": str(target / 'evaluation.json'), "layouts": len(reports)}, ensure_ascii=False))
    return 0


def command_simulate(args: argparse.Namespace) -> int:
    scenario_ids = _parse_csv(args.scenarios)
    seeds = list(range(args.seed_start, args.seed_start + args.seed_count))
    if args.as_built:
        report = run_layout_simulation(
            load_simulation_data()[args.allocation_id],
            scenario_ids=scenario_ids,
            seeds=seeds,
            demand_scale=args.demand_scale,
            include_flow_traces=args.include_flow_traces,
        )
        report["model_name"] = "as_built"
    else:
        solution = load_solution(_path(args.solution))
        report = run_solution_simulation(
            solution,
            scenario_ids=scenario_ids,
            seeds=seeds,
            demand_scale=args.demand_scale,
            include_flow_traces=args.include_flow_traces,
        )
    target = _path(args.output or f"outputs/simulation/{report['model_name']}_{args.run_id}.json")
    export_simulation_report(target, report)
    _write_csv(target.with_suffix(".metrics.csv"), report["runs"])
    if args.include_flow_traces:
        _write_csv(target.with_suffix(".flow_index.csv"), flow_trace_index(report))
    print(json.dumps({"simulation": str(target), "runs": len(report["runs"])}, ensure_ascii=False))
    return 0


def command_grid(args: argparse.Namespace) -> int:
    experiment = args.experiment.upper()
    grids = {
        "E2": simplex_weight_grid(),
        "E3": lambda_grid(),
        "E4": rho_grid(),
        "E4B": rho_calibrated_grid(),
        "E5": ablation_grid(),
        "E8": e8_simulation_tasks(),
    }
    payload: Any = experiment_catalogue() if experiment == "ALL" else grids[experiment]
    if args.output:
        write_json(_path(args.output), {"experiment": experiment, "items": payload})
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 0


def command_precheck(args: argparse.Namespace) -> int:
    config = load_config(args.config)
    solution = load_solution(_path(args.solution))
    instance = load_hammerfest_instance(
        area_increase_pct=float(config["r_instance"]["area_increase_pct"]),
        apply_locks=bool(args.apply_locks),
    )
    assignment = solution.assignment or {f: instance.floor_of[i] for f, i in solution.centers.items()}
    report = stage1_feasibility_precheck(instance, assignment)
    target = _path(args.output or f"outputs/prechecks/{solution.model_name}_{args.run_id}.json")
    write_json(target, report)
    print(json.dumps({"precheck": str(target), "valid": report["valid"]}, ensure_ascii=False))
    return 0


def command_visualize(args: argparse.Namespace) -> int:
    config = load_config(args.config)
    solution = load_solution(_path(args.solution))
    matrices = FlowMatrices.load(_path(args.flow_matrices))
    artifacts = NetworkArtifacts.load(_path(args.network))
    instance = load_hammerfest_instance(area_increase_pct=float(config["r_instance"]["area_increase_pct"]), apply_locks=False)
    mf = _multiflow_options(args, config)
    evaluation = evaluate_layout(
        solution,
        flow_matrices=matrices,
        artifacts=artifacts,
        inst=instance,
        flow_weights=mf.flow_weights,
        clean_load_weights=mf.clean_load_weights,
        dirty_load_weight=mf.dirty_load_weight,
        exposure_window_min=mf.exposure_window_min,
    )
    target = _path(args.output_dir or f"outputs/visuals/{solution.model_name}_{args.run_id}")
    target.mkdir(parents=True, exist_ok=True)
    save_solution_floor_map(solution, artifacts, target / "floor_centres.png")
    save_clean_dirty_edge_map(evaluation, artifacts, target / "clean_dirty_edge_overlap.png")
    write_json(target / "evaluation_used_for_map.json", evaluation)
    print(json.dumps({"visuals": str(target)}, ensure_ascii=False))
    return 0


def command_run_point(args: argparse.Namespace) -> int:
    config = load_config(args.config)
    experiment = args.experiment.upper()
    r, matrices, instance, artifacts = _load_run_inputs(
        args,
        config,
        apply_top_q=experiment != "E3",
    )
    if r is None:
        raise ValueError("run-point is an R-instance workflow; remove --full-instance")
    if artifacts is None and args.experiment.upper() not in {"E0", "E2"}:
        raise ValueError(f"{args.experiment} requires --network")
    warm_start = load_solution(_path(args.warm_start)).centers if args.warm_start else {}
    solver_options = _solver_options(args, config, warm_start)
    mf = _multiflow_options(args, config)
    index = int(args.index)
    label = ""
    point: dict[str, Any] = {}
    if experiment == "E0":
        solution = solve_m0(instance, functions=r.functions, locations=r.locations, options=solver_options)
        label = "M0"
    elif experiment == "E2":
        point = simplex_weight_grid()[index]
        mf.flow_weights = point["weights"]
        solution = solve_m1(instance, functions=r.functions, locations=r.locations, flow_matrices=matrices, options=solver_options, multiflow=mf)
        label = point["label"]
    elif experiment == "E3":
        if not args.alternative_flow_matrices:
            raise ValueError("E3 needs --alternative-flow-matrices (normally infection_control)")
        point = lambda_grid()[index]
        matrices = matrices.composition_blend(
            FlowMatrices.load(_path(args.alternative_flow_matrices)),
            point["lambda"],
            top_q_percent=args.top_q,
        )
        solution = solve_m2(instance, functions=r.functions, locations=r.locations, flow_matrices=matrices, artifacts=artifacts, options=solver_options, multiflow=mf)
        label = point["label"]
    elif experiment in {"E4", "E4B"}:
        point = (rho_grid() if experiment == "E4" else rho_calibrated_grid())[index]
        mf.rho = point["rho"]
        if experiment == "E4B" and float(point["rho"]) == 0.0 and abs(float(mf.beta)) <= 1e-12:
            solution = solve_m2(
                instance,
                functions=r.functions,
                locations=r.locations,
                flow_matrices=matrices,
                artifacts=artifacts,
                options=solver_options,
                multiflow=mf,
                model_name="M2-D",
                use_flow_specific_distances=True,
                use_exposure=False,
            )
            solution.metadata["rho_zero_equivalence"] = (
                "At rho=0 and beta=0, full M2 reduces exactly to M2-D: "
                "flow-specific travel distances remain active while zero-coefficient "
                "exposure variables are omitted."
            )
        else:
            solution = solve_m2(instance, functions=r.functions, locations=r.locations, flow_matrices=matrices, artifacts=artifacts, options=solver_options, multiflow=mf)
        label = point["label"]
    elif experiment == "E5":
        point = ablation_grid()[index]
        solution = solve_m2(
            instance,
            functions=r.functions,
            locations=r.locations,
            flow_matrices=matrices,
            artifacts=artifacts,
            options=solver_options,
            multiflow=mf,
            model_name=point["model_name"],
            use_flow_specific_distances=point["flow_specific_distances"],
            use_exposure=point["exposure"],
        )
        label = point["model_name"]
    else:
        raise ValueError("run-point currently supports E0, E2, E3, E4, E4B and E5")
    solution.metadata.update(
        {
            "instance_id": r.instance_id,
            "r_instance_path": str(_path(args.r_instance)),
            "experiment": experiment,
            "experiment_index": index,
            "experiment_label": label,
            "experiment_point": point,
        }
    )
    target = _path(args.output or f"outputs/experiments/{experiment}/{index:03d}_{label}.json")
    write_solution(target, solution)
    print(json.dumps({"experiment": experiment, "index": index, "label": label, "output": str(target), "status": solution.status}, ensure_ascii=False))
    return 0


def _common_run_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--config", default=None)
    parser.add_argument("--r-instance", default="outputs/inputs/R1.json")
    parser.add_argument("--full-instance", action="store_true", help="use all 57 functions and 88 locations; reserve for fixed confirmation runs")
    parser.add_argument("--neighbor-mode", choices=["paper_manual", "layout_neighbors", "bundle", "distance_threshold"], default=None,
                        help="F defaults to direct manual neighbors; R keeps its existing configuration")
    parser.add_argument("--layout-neighbor-hops", type=int, default=2, help="only used with layout_neighbors; paper_manual never expands")
    parser.add_argument("--flow-matrices", default="outputs/inputs/flows_baseline.npz")
    parser.add_argument("--network", default="outputs/inputs/network_alloc_1")
    parser.add_argument("--top-q", type=float, default=None)
    parser.add_argument("--backend", choices=["auto", "pulp", "gurobi"], default="auto")
    parser.add_argument("--time-limit", type=int, default=None)
    parser.add_argument("--threads", type=int, default=None)
    parser.add_argument("--mip-gap", type=float, default=None)
    parser.add_argument("--mip-focus", type=int, choices=(0, 1, 2, 3), default=None)
    parser.add_argument("--method", type=int, choices=(-1, 0, 1, 2, 3, 4, 5), default=None)
    parser.add_argument("--node-method", type=int, choices=(-1, 0, 1, 2), default=None)
    parser.add_argument("--soft-mem-limit", type=float, default=None, help="Gurobi SoftMemLimit in GB")
    parser.add_argument("--warm-start", default=None)
    parser.add_argument("--apply-locks", action="store_true")
    parser.add_argument("--verbose", action="store_true")
    parser.add_argument("--rho", type=float, default=None)
    parser.add_argument("--beta", type=float, default=None)
    parser.add_argument("--weights", default=None, help='JSON, e.g. {"P":1,"S":1,"M":1,"W":2}')
    parser.add_argument("--hard-zoning", action="store_true")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="mf-hflp", description="MF-HFLP research workflow")
    sub = parser.add_subparsers(dest="command", required=True)

    prepare = sub.add_parser("prepare", help="build F^k, D^k/a^k and an auditable R-instance")
    prepare.add_argument("--config", default=None)
    prepare.add_argument("--scenarios", default="baseline,infection_control")
    prepare.add_argument("--seed-start", type=int, default=1)
    prepare.add_argument("--seed-count", type=int, default=10)
    prepare.add_argument("--demand-scale", type=float, default=1.0)
    prepare.add_argument("--allocation-id", default="alloc_1", choices=["alloc_1", "alloc_2"])
    prepare.add_argument("--output-dir", default=None)
    prepare.add_argument("--skip-network", action="store_true")
    prepare.add_argument("--make-r", action="store_true", default=True)
    prepare.set_defaults(handler=command_prepare)

    solve = sub.add_parser("solve", help="solve one M0/M1/M2 layout")
    _common_run_arguments(solve)
    solve.add_argument("--model", required=True, choices=["M0", "M1", "M2", "M2-D", "M2-E"])
    solve.add_argument("--run-id", default="manual")
    solve.add_argument("--output", default=None)
    solve.set_defaults(handler=command_solve)

    evaluate = sub.add_parser("evaluate", help="cross-evaluate layouts on P/S/M/W networks")
    evaluate.add_argument("--config", default=None)
    evaluate.add_argument("--r-instance", default="outputs/inputs/R1.json")
    evaluate.add_argument("--flow-matrices", default="outputs/inputs/flows_baseline.npz")
    evaluate.add_argument("--network", default="outputs/inputs/network_alloc_1")
    evaluate.add_argument("--solutions", required=True, help="comma-separated solution JSON paths")
    evaluate.add_argument("--include-as-built", action="store_true")
    evaluate.add_argument("--allocation-id", default="alloc_1", choices=["alloc_1", "alloc_2"])
    evaluate.add_argument("--run-id", default="manual")
    evaluate.add_argument("--rho", type=float, default=None)
    evaluate.add_argument("--beta", type=float, default=None)
    evaluate.add_argument("--weights", default=None)
    evaluate.add_argument("--hard-zoning", action="store_true")
    evaluate.add_argument("--output", default=None)
    evaluate.set_defaults(handler=command_evaluate)

    simulate = sub.add_parser("simulate", help="run 24-hour multi-agent validation")
    simulate.add_argument("--solution", default=None)
    simulate.add_argument("--as-built", action="store_true")
    simulate.add_argument("--allocation-id", default="alloc_1", choices=["alloc_1", "alloc_2"])
    simulate.add_argument("--scenarios", default="baseline")
    simulate.add_argument("--seed-start", type=int, default=1)
    simulate.add_argument("--seed-count", type=int, default=10)
    simulate.add_argument("--demand-scale", type=float, default=1.0)
    simulate.add_argument("--include-flow-traces", action="store_true")
    simulate.add_argument("--run-id", default="manual")
    simulate.add_argument("--output", default=None)
    simulate.set_defaults(handler=command_simulate)

    grid = sub.add_parser("grid", help="print/write experiment-array indices")
    grid.add_argument("--experiment", choices=["ALL", "E2", "E3", "E4", "E4B", "E5", "E8"], default="ALL")
    grid.add_argument("--output", default=None)
    grid.set_defaults(handler=command_grid)

    precheck = sub.add_parser("precheck", help="optional Stage-1 feasibility screen for an incumbent")
    precheck.add_argument("--config", default=None)
    precheck.add_argument("--solution", required=True)
    precheck.add_argument("--apply-locks", action="store_true")
    precheck.add_argument("--run-id", default="manual")
    precheck.add_argument("--output", default=None)
    precheck.set_defaults(handler=command_precheck)

    visual = sub.add_parser("visualize", help="create E9 centre and clean/dirty edge maps")
    visual.add_argument("--config", default=None)
    visual.add_argument("--solution", required=True)
    visual.add_argument("--flow-matrices", default="outputs/inputs/flows_baseline.npz")
    visual.add_argument("--network", default="outputs/inputs/network_alloc_1")
    visual.add_argument("--rho", type=float, default=None)
    visual.add_argument("--beta", type=float, default=None)
    visual.add_argument("--weights", default=None)
    visual.add_argument("--hard-zoning", action="store_true")
    visual.add_argument("--run-id", default="manual")
    visual.add_argument("--output-dir", default=None)
    visual.set_defaults(handler=command_visualize)

    point = sub.add_parser("run-point", help="solve one indexed E0/E2/E3/E4/E4B/E5 experiment point")
    _common_run_arguments(point)
    point.add_argument("--experiment", choices=["E0", "E2", "E3", "E4", "E4B", "E5"], required=True)
    point.add_argument("--index", type=int, default=0)
    point.add_argument("--alternative-flow-matrices", default=None)
    point.add_argument("--output", default=None)
    point.set_defaults(handler=command_run_point)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == "simulate" and not args.as_built and not args.solution:
        parser.error("simulate needs --solution or --as-built")
    return int(args.handler(args))


if __name__ == "__main__":
    raise SystemExit(main())
