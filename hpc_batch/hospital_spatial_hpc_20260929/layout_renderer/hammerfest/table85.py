"""Execute and normalize the Chapter 8 Table 8.5 strategy comparison.

The generated records deliberately separate measurements from the raw values
printed in the thesis.  Different solvers, hardware, reconstructed inputs, and
the sparse joint-floor formulation mean that a run from this repository is not
computationally equivalent to the 2018 Xpress/Mosel experiment.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
import math
from pathlib import Path
import time
from typing import TYPE_CHECKING, Any

from .strategies import MultiFloorResult, StrategyStep, run_approach

if TYPE_CHECKING:
    from .data import Instance


INEQUIVALENCE_NOTE = (
    "Not paper-computationally-equivalent: solver/backend, hardware, sparse "
    "formulation, and reconstructed repository inputs differ; published values "
    "are retained only as raw reference data."
)


# Raw transcription of Table 8.5 (paper page 86 / physical PDF page 104).
# The paper's total-time arithmetic is not normalized or silently corrected.
PUBLISHED_TABLE_8_5: dict[int, dict[str, Any]] = {
    1: {
        "objective_kind": "best_bound",
        "objective_value": 8872,
        "total_runtime_s": 112368,
        "gap_pct": None,
    },
    2: {
        "objective_kind": "incumbent",
        "objective_value": 14329,
        "total_runtime_s": 3104,
        "gap_pct": None,
    },
    3: {
        "objective_kind": "incumbent",
        "objective_value": 13862,
        "total_runtime_s": 7558,
        "gap_pct": None,
    },
    4: {
        "objective_kind": "incumbent",
        "objective_value": 13815,
        "total_runtime_s": 3060,
        "gap_pct": None,
    },
    5: {
        "objective_kind": "incumbent",
        "objective_value": 13880,
        "total_runtime_s": 2790,
        "gap_pct": None,
    },
    6: {
        "objective_kind": "incumbent",
        "objective_value": 13600,
        "total_runtime_s": 10257,
        "gap_pct": 2.0,
    },
    7: {
        "objective_kind": "incumbent",
        "objective_value": 14088,
        "total_runtime_s": 15383,
        "gap_pct": None,
    },
    8: {
        "objective_kind": "incumbent",
        "objective_value": 13448,
        "total_runtime_s": 28523,
        "gap_pct": 1.0,
    },
}


PUBLISHED_APPROACH_3_CHECKPOINTS: tuple[dict[str, Any], ...] = (
    {
        "row_kind": "base",
        "rerun_floor": None,
        "objective_value": 14088,
        "total_runtime_s": 6107,
    },
    {
        "row_kind": "rerun",
        "rerun_floor": 1,
        "objective_value": 13880,
        "total_runtime_s": 6330,
    },
    {
        "row_kind": "rerun",
        "rerun_floor": 2,
        "objective_value": 13862,
        "total_runtime_s": 7257,
    },
    {
        "row_kind": "rerun",
        "rerun_floor": 3,
        "objective_value": 13862,
        "total_runtime_s": 7557,
    },
    {
        "row_kind": "rerun",
        "rerun_floor": 4,
        "objective_value": 13862,
        "total_runtime_s": 7557,
    },
    {
        "row_kind": "rerun",
        "rerun_floor": 5,
        "objective_value": 13862,
        "total_runtime_s": 7558,
    },
)


_APPROACH_DESCRIPTIONS = {
    1: "All floors jointly, locked to Stage 1 floors",
    2: "Each floor separately",
    3: "F1 -> F5; then rerun F1, F2, F3, F4, F5",
    4: "F5 -> F1",
    5: "By descending number of free functions",
    6: "F3 -> F2 -> F1 -> F4 -> F5",
    7: "F1 -> F2 -> joint F3+F4+F5, locked to Stage 1 floors",
    8: "F1 -> F2 -> joint F3+F4+F5, Stage 1 floor locks released",
}


def run_table_8_5_comparison(
    inst: Instance,
    stage1_assignment: Mapping[int, int],
    stage1_runtime_s: float,
    *,
    time_limit: int | float,
    backend: str,
    verbose: bool,
    log_dir: str | Path | None,
) -> dict[str, list[dict[str, Any]]]:
    """Run approaches 1-8 and return normalized run, step, and paper-view rows.

    A failure in one approach is captured in that approach's run row and does
    not prevent the remaining approaches from executing.  KeyboardInterrupt
    and other BaseException subclasses are intentionally not swallowed.
    """

    if backend not in {"pulp", "gurobi"}:
        raise ValueError(f"backend must be 'pulp' or 'gurobi', got {backend!r}")
    if not _is_finite_number(time_limit) or float(time_limit) <= 0:
        raise ValueError("time_limit must be a positive finite number")
    if not _is_finite_number(stage1_runtime_s) or float(stage1_runtime_s) < 0:
        raise ValueError("stage1_runtime_s must be a non-negative finite number")

    assignment = {int(function): int(floor) for function, floor in stage1_assignment.items()}
    expected_functions = {int(function) for function in inst.functions}
    assigned_functions = set(assignment)
    if assigned_functions != expected_functions:
        missing = sorted(expected_functions - assigned_functions)
        extra = sorted(assigned_functions - expected_functions)
        raise ValueError(
            "stage1_assignment must cover every instance function exactly once; "
            f"missing={missing}, extra={extra}"
        )
    valid_floors = {int(floor) for floor in inst.floors}
    invalid_floor_assignments = {
        function: floor
        for function, floor in assignment.items()
        if floor not in valid_floors
    }
    if invalid_floor_assignments:
        raise ValueError(
            "stage1_assignment contains invalid floors: "
            f"{invalid_floor_assignments}"
        )
    stage1_runtime = float(stage1_runtime_s)
    runs: list[dict[str, Any]] = []
    steps: list[dict[str, Any]] = []
    paper_view: list[dict[str, Any]] = []

    for approach in range(1, 9):
        if verbose:
            print(f"Table 8.5: starting approach {approach}", flush=True)
        driver_start = time.perf_counter()
        result: MultiFloorResult | None = None
        error: str | None = None
        try:
            kwargs: dict[str, Any] = {
                "time_limit": time_limit,
                "backend": backend,
                "verbose": verbose,
                "log_dir": log_dir,
                "log_tag_prefix": f"table85_approach{approach}",
            }
            if approach == 3:
                result = run_approach(
                    approach,
                    inst,
                    assignment,
                    reruns=0,
                    rerun_floors=[1, 2, 3, 4, 5],
                    **kwargs,
                )
            else:
                result = run_approach(approach, inst, assignment, **kwargs)
        except Exception as exc:
            error = f"{type(exc).__name__}: {exc}"
            if verbose:
                print(f"Table 8.5: approach {approach} failed: {error}", flush=True)
        driver_wall = time.perf_counter() - driver_start

        local_steps: list[dict[str, Any]] = []
        local_paper_rows: list[dict[str, Any]] = []
        try:
            run_record = _make_run_record(
                approach=approach,
                result=result,
                error=error,
                inst=inst,
                stage1_assignment=assignment,
                stage1_runtime_s=stage1_runtime,
                driver_wall_runtime_s=driver_wall,
                backend=backend,
                time_limit=float(time_limit),
            )

            if result is not None:
                cumulative_solver = 0.0
                cumulative_wall = 0.0
                for step in result.steps:
                    cumulative_solver += _number_or_zero(step.runtime_s)
                    cumulative_wall += _number_or_zero(step.wall_runtime_s)
                    local_steps.append(
                        _make_step_record(
                            approach=approach,
                            step=step,
                            cumulative_solver_runtime_s=cumulative_solver,
                            cumulative_wall_runtime_s=cumulative_wall,
                            stage1_runtime_s=stage1_runtime,
                            backend=backend,
                            time_limit=float(time_limit),
                        )
                    )

            if approach == 3:
                local_paper_rows = _approach_3_paper_rows(
                    run_record,
                    result,
                    stage1_runtime_s=stage1_runtime,
                )
            else:
                local_paper_rows = [
                    _final_paper_row(
                        run_record,
                        result,
                        stage1_runtime_s=stage1_runtime,
                    )
                ]
        except Exception as exc:
            processing_error = f"post-processing {type(exc).__name__}: {exc}"
            error = f"{error}; {processing_error}" if error else processing_error
            result = None
            local_steps = []
            run_record = _make_run_record(
                approach=approach,
                result=None,
                error=error,
                inst=inst,
                stage1_assignment=assignment,
                stage1_runtime_s=stage1_runtime,
                driver_wall_runtime_s=time.perf_counter() - driver_start,
                backend=backend,
                time_limit=float(time_limit),
            )
            local_paper_rows = (
                _approach_3_paper_rows(
                    run_record,
                    None,
                    stage1_runtime_s=stage1_runtime,
                )
                if approach == 3
                else [
                    _final_paper_row(
                        run_record,
                        None,
                        stage1_runtime_s=stage1_runtime,
                    )
                ]
            )
            if verbose:
                print(f"Table 8.5: approach {approach} {processing_error}", flush=True)

        runs.append(run_record)
        steps.extend(local_steps)
        paper_view.extend(local_paper_rows)

    for row_order, row in enumerate(paper_view, 1):
        row["row_order"] = row_order

    return {"runs": runs, "steps": steps, "paper_view": paper_view}


def _make_run_record(
    *,
    approach: int,
    result: MultiFloorResult | None,
    error: str | None,
    inst: Instance,
    stage1_assignment: Mapping[int, int],
    stage1_runtime_s: float,
    driver_wall_runtime_s: float,
    backend: str,
    time_limit: float,
) -> dict[str, Any]:
    published = PUBLISHED_TABLE_8_5[approach]
    if result is None:
        final_assignment = None
        complete = False
        has_incumbent = False
        status = "DriverError"
        objective = None
        best_bound = None
        gap = None
        solver_sum = 0.0
        strategy_wall = driver_wall_runtime_s
        paper_stage2 = 0.0
        description = _APPROACH_DESCRIPTIONS[approach]
        requested_sequence_complete = False
        experiment_complete = False
    else:
        complete = bool(result.is_complete(inst))
        has_incumbent = bool(result.has_incumbent and complete)
        requested_sequence_complete = bool(result.requested_sequence_complete)
        experiment_complete = bool(
            error is None
            and complete
            and has_incumbent
            and requested_sequence_complete
        )
        final_assignment = (
            {int(f): int(e) for f, e in result.final_assignment.items()}
            if has_incumbent
            else None
        )
        status = str(result.status)
        objective = _finite_or_none(result.total_objective) if complete else None
        best_bound = _finite_or_none(result.best_bound)
        raw_gap = _finite_or_none(result.mip_gap)
        gap = _gap_pct(result.mip_gap)
        solver_sum = _number_or_zero(result.sum_solver_runtime_s)
        strategy_wall = _number_or_zero(result.wall_clock_runtime_s)
        paper_stage2 = _number_or_zero(result.paper_stage2_runtime_s)
        description = str(result.description)

    diff_count, diff_functions, diff_detail = _assignment_difference(
        final_assignment, stage1_assignment
    )
    objective_kind = "incumbent" if objective is not None else (
        "best_bound" if best_bound is not None else "none"
    )
    paper_total = stage1_runtime_s + paper_stage2
    return {
        "approach": approach,
        "section": "8.3.7" if approach in (7, 8) else f"8.3.{approach}",
        "description": description,
        "status": status,
        "complete": complete,
        "incumbent": has_incumbent,
        "has_incumbent": has_incumbent,
        # Driver completion and model feasibility are different experiment
        # outcomes.  In particular, paper Approach 1 legitimately completed
        # without an incumbent and reported only a best bound.
        "execution_success": bool(error is None and result is not None),
        "feasible_complete": bool(complete and has_incumbent),
        "requested_sequence_complete": requested_sequence_complete,
        "experiment_complete": experiment_complete,
        "success": experiment_complete,
        "objective_kind": objective_kind,
        "objective_value": objective,
        "best_bound": best_bound,
        "mip_gap": raw_gap if result is not None else None,
        "gap_pct": gap,
        "stage1_runtime_s": stage1_runtime_s,
        "solver_runtime_sum_s": solver_sum,
        "wall_runtime_s": strategy_wall,
        "driver_wall_runtime_s": driver_wall_runtime_s,
        "paper_stage2_runtime_s": paper_stage2,
        "paper_total_runtime_s": paper_total,
        "backend": backend,
        "time_limit_s": time_limit,
        "final_assignment": final_assignment,
        "final_assignment_diff_count": diff_count,
        "final_assignment_diff_functions": diff_functions,
        "final_assignment_diff_detail": diff_detail,
        "published_raw_objective_kind": published["objective_kind"],
        "published_raw_objective_value": published["objective_value"],
        "published_raw_total_runtime_s": published["total_runtime_s"],
        "published_raw_gap_pct": published["gap_pct"],
        "error": error,
        "not_equivalent_note": _inequivalence_note(approach),
    }


def _make_step_record(
    *,
    approach: int,
    step: StrategyStep,
    cumulative_solver_runtime_s: float,
    cumulative_wall_runtime_s: float,
    stage1_runtime_s: float,
    backend: str,
    time_limit: float,
) -> dict[str, Any]:
    return {
        "approach": approach,
        "step_index": int(step.step_index),
        "phase": str(step.phase),
        "label": str(step.label),
        "floors": list(step.floors),
        "runtime_s": _finite_or_none(step.runtime_s),
        "wall_runtime_s": _finite_or_none(step.wall_runtime_s),
        "cumulative_solver_runtime_s": cumulative_solver_runtime_s,
        "cumulative_wall_runtime_s": cumulative_wall_runtime_s,
        "cumulative_paper_total_runtime_s": stage1_runtime_s + cumulative_solver_runtime_s,
        "status": str(step.status),
        "incumbent": bool(step.has_incumbent),
        "has_incumbent": bool(step.has_incumbent),
        "centers_count": int(step.centers_count),
        "objective_after_step": _finite_or_none(step.objective_after_step),
        "best_bound": _finite_or_none(step.best_bound),
        "mip_gap": _finite_or_none(step.mip_gap),
        "gap_pct": _gap_pct(step.mip_gap),
        "log_path": step.log_path,
        "incumbent_validation_errors": list(step.incumbent_validation_errors),
        "backend": backend,
        "time_limit_s": time_limit,
    }


def _final_paper_row(
    run: Mapping[str, Any],
    result: MultiFloorResult | None,
    *,
    stage1_runtime_s: float,
) -> dict[str, Any]:
    approach = int(run["approach"])
    row = _paper_row_base(run, row_kind="final", checkpoint="final", is_final=True)
    if result is not None:
        for step in result.steps:
            _put_step_runtime(row, step)
    row["paper_stage2_runtime_s"] = run["paper_stage2_runtime_s"]
    row["paper_total_runtime_s"] = stage1_runtime_s + _number_or_zero(
        run["paper_stage2_runtime_s"]
    )
    if approach == 2:
        row["runtime_policy"] = "stage1 + max independent floor solver runtime"
    elif approach in (1, 7, 8):
        row["runtime_policy"] = "stage1 + sequential prefix + one joint solver runtime"
    else:
        row["runtime_policy"] = "stage1 + sum sequential solver runtimes"
    return row


def _approach_3_paper_rows(
    run: Mapping[str, Any],
    result: MultiFloorResult | None,
    *,
    stage1_runtime_s: float,
) -> list[dict[str, Any]]:
    if result is None or not result.steps:
        return [
            _paper_row_base(
                run,
                row_kind="final",
                checkpoint="failed_before_checkpoint",
                is_final=True,
            )
        ]

    rows: list[dict[str, Any]] = []
    initial_steps = [step for step in result.steps if step.phase == "initial"]
    rerun_steps = [step for step in result.steps if step.phase == "rerun"]
    cumulative_solver = sum(_number_or_zero(step.runtime_s) for step in initial_steps)
    cumulative_wall = sum(_number_or_zero(step.wall_runtime_s) for step in initial_steps)

    base_row = _paper_row_base(
        run,
        row_kind="base",
        checkpoint="F1_to_F5",
        is_final=not rerun_steps,
    )
    for step in initial_steps:
        _put_step_runtime(base_row, step)
    base_row["objective_value"] = (
        _finite_or_none(initial_steps[-1].objective_after_step) if initial_steps else None
    )
    base_row["complete"] = bool(base_row["objective_value"] is not None)
    base_row["has_incumbent"] = bool(base_row["objective_value"] is not None)
    base_row["incumbent"] = base_row["has_incumbent"]
    base_row["objective_kind"] = "incumbent" if base_row["complete"] else "none"
    base_row["status"] = _checkpoint_status(initial_steps, bool(base_row["complete"]))
    base_row["paper_stage2_runtime_s"] = cumulative_solver
    base_row["paper_total_runtime_s"] = stage1_runtime_s + cumulative_solver
    base_row["wall_runtime_s"] = cumulative_wall
    base_row["runtime_policy"] = "stage1 + cumulative sequential solver runtimes"
    _attach_published_checkpoint(base_row, 0)
    rows.append(base_row)

    for checkpoint_index, step in enumerate(rerun_steps, 1):
        cumulative_solver += _number_or_zero(step.runtime_s)
        cumulative_wall += _number_or_zero(step.wall_runtime_s)
        floor = int(step.floors[0]) if len(step.floors) == 1 else None
        row = _paper_row_base(
            run,
            row_kind="rerun",
            checkpoint=f"rerun_F{floor}" if floor is not None else str(step.label),
            is_final=checkpoint_index == len(rerun_steps),
        )
        row["rerun_floor"] = floor
        _put_step_runtime(row, step)
        row["objective_value"] = _finite_or_none(step.objective_after_step)
        row["complete"] = bool(step.objective_after_step is not None)
        row["has_incumbent"] = bool(step.has_incumbent and row["complete"])
        row["incumbent"] = row["has_incumbent"]
        row["objective_kind"] = "incumbent" if row["complete"] else (
            "best_bound" if step.best_bound is not None else "none"
        )
        row["status"] = str(step.status)
        row["best_bound"] = _finite_or_none(step.best_bound)
        row["mip_gap"] = _finite_or_none(step.mip_gap)
        row["gap_pct"] = _gap_pct(step.mip_gap)
        row["paper_stage2_runtime_s"] = cumulative_solver
        row["paper_total_runtime_s"] = stage1_runtime_s + cumulative_solver
        row["wall_runtime_s"] = cumulative_wall
        row["runtime_policy"] = "stage1 + cumulative sequential solver runtimes"
        _attach_published_checkpoint(row, checkpoint_index)
        rows.append(row)

    rows[-1]["is_final"] = True
    return rows


def _paper_row_base(
    run: Mapping[str, Any],
    *,
    row_kind: str,
    checkpoint: str,
    is_final: bool,
) -> dict[str, Any]:
    return {
        "row_order": None,
        "approach": run["approach"],
        "section": run["section"],
        "description": run["description"],
        "row_kind": row_kind,
        "checkpoint": checkpoint,
        "rerun_floor": None,
        "is_final": is_final,
        "status": run["status"],
        "complete": run["complete"],
        "incumbent": run["has_incumbent"],
        "has_incumbent": run["has_incumbent"],
        "requested_sequence_complete": run["requested_sequence_complete"],
        "experiment_complete": run["experiment_complete"],
        "objective_kind": run["objective_kind"],
        "objective_value": run["objective_value"],
        "best_bound": run["best_bound"],
        "mip_gap": run.get("mip_gap"),
        "gap_pct": run["gap_pct"],
        "floor_1_runtime_s": None,
        "floor_1_status": None,
        "floor_1_gap_pct": None,
        "floor_2_runtime_s": None,
        "floor_2_status": None,
        "floor_2_gap_pct": None,
        "floor_3_runtime_s": None,
        "floor_3_status": None,
        "floor_3_gap_pct": None,
        "floor_4_runtime_s": None,
        "floor_4_status": None,
        "floor_4_gap_pct": None,
        "floor_5_runtime_s": None,
        "floor_5_status": None,
        "floor_5_gap_pct": None,
        "joint_floors": None,
        "joint_runtime_s": None,
        "joint_status": None,
        "joint_gap_pct": None,
        "stage1_runtime_s": run["stage1_runtime_s"],
        "paper_stage2_runtime_s": run["paper_stage2_runtime_s"],
        "paper_total_runtime_s": run["paper_total_runtime_s"],
        "wall_runtime_s": run["wall_runtime_s"],
        "runtime_policy": None,
        "published_raw_objective_kind": run["published_raw_objective_kind"],
        "published_raw_objective_value": run["published_raw_objective_value"],
        "published_raw_total_runtime_s": run["published_raw_total_runtime_s"],
        "published_raw_gap_pct": run["published_raw_gap_pct"],
        "error": run["error"],
        "not_equivalent_note": run["not_equivalent_note"],
    }


def _put_step_runtime(row: dict[str, Any], step: StrategyStep) -> None:
    runtime = _finite_or_none(step.runtime_s)
    if len(step.floors) == 1:
        floor = int(step.floors[0])
        if 1 <= floor <= 5:
            row[f"floor_{floor}_runtime_s"] = runtime
            row[f"floor_{floor}_status"] = str(step.status)
            row[f"floor_{floor}_gap_pct"] = _gap_pct(step.mip_gap)
    else:
        row["joint_floors"] = list(step.floors)
        row["joint_runtime_s"] = runtime
        row["joint_status"] = str(step.status)
        row["joint_gap_pct"] = _gap_pct(step.mip_gap)


def _attach_published_checkpoint(row: dict[str, Any], checkpoint_index: int) -> None:
    if not 0 <= checkpoint_index < len(PUBLISHED_APPROACH_3_CHECKPOINTS):
        return
    published = PUBLISHED_APPROACH_3_CHECKPOINTS[checkpoint_index]
    row["published_raw_objective_kind"] = "incumbent"
    row["published_raw_objective_value"] = published["objective_value"]
    row["published_raw_total_runtime_s"] = published["total_runtime_s"]
    row["published_raw_gap_pct"] = None


def _assignment_difference(
    actual: Mapping[int, int] | None,
    stage1: Mapping[int, int],
) -> tuple[int | None, list[int] | None, dict[str, dict[str, int | None]] | None]:
    if actual is None:
        return None, None, None
    ids = sorted(set(actual) | set(stage1))
    changed = [function for function in ids if actual.get(function) != stage1.get(function)]
    detail = {
        str(function): {
            "stage1_floor": stage1.get(function),
            "final_floor": actual.get(function),
        }
        for function in changed
    }
    return len(changed), changed, detail


def _inequivalence_note(approach: int) -> str:
    if approach == 8:
        return (
            INEQUIVALENCE_NOTE
            + " Approach 8 additionally assumes original hard locks remain active "
            "when Stage 1 floor locks for F3-F5 are released."
        )
    return INEQUIVALENCE_NOTE


def _checkpoint_status(steps: Sequence[StrategyStep], complete: bool) -> str:
    if not complete:
        return "Incomplete"
    return (
        "Optimal"
        if all(step.status in {"Optimal", "Empty", "PublishedReference"} for step in steps)
        else "FeasibleNonOptimal"
    )


def _is_finite_number(value: Any) -> bool:
    if value is None or isinstance(value, bool):
        return False
    try:
        return math.isfinite(float(value))
    except (TypeError, ValueError):
        return False


def _finite_or_none(value: Any) -> int | float | None:
    if not _is_finite_number(value):
        return None
    number = float(value)
    return int(number) if number.is_integer() else number


def _number_or_zero(value: Any) -> float:
    normalized = _finite_or_none(value)
    return float(normalized) if normalized is not None else 0.0


def _gap_pct(value: Any) -> int | float | None:
    """Convert the solver-native fractional MIP gap to percentage points."""

    normalized = _finite_or_none(value)
    if normalized is None:
        return None
    return _finite_or_none(float(normalized) * 100.0)
