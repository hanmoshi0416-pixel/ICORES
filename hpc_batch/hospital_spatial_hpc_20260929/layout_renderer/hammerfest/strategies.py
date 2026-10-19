"""Stage 2 orchestration strategies used in Chapter 8.

The paper compares both sequential floor solves and true multi-floor MILPs.  In
addition to the final layout, this module keeps a step history and three distinct
runtime measures so the Table 8.5 comparison does not mix solver-time sums with
wall-clock time or the paper's parallel estimate for Approach 2.
"""
from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
import math
from pathlib import Path
import time

from .analysis import evaluate_objective
from .checkpointing import (
    CHECKPOINT_SCHEMA_VERSION,
    atomic_write_json,
    read_checkpoint,
    stage2_solution_from_dict,
    stage2_solution_to_dict,
    timestamp,
)
from .data import Instance
from .model_stage2 import Stage2Solution, solve_stage2_floor
from .model_stage2_block import BlockStage2Solution, solve_stage2_block


def _checkpoint_number(value: float | None) -> float | None:
    """Keep checkpoint JSON standards-compliant when a solver reports NaN/inf."""
    if value is None:
        return None
    number = float(value)
    return number if math.isfinite(number) else None


@dataclass
class StrategyStep:
    """One solver call within a Stage 2 strategy."""

    step_index: int
    phase: str
    label: str
    floors: tuple[int, ...]
    runtime_s: float
    wall_runtime_s: float
    status: str
    has_incumbent: bool
    centers_count: int
    objective_after_step: float | None = None
    best_bound: float | None = None
    mip_gap: float | None = None
    log_path: str | None = None
    incumbent_validation_errors: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, object]:
        return {
            "step_index": self.step_index,
            "phase": self.phase,
            "label": self.label,
            "floors": list(self.floors),
            "runtime_s": self.runtime_s,
            "wall_runtime_s": self.wall_runtime_s,
            "status": self.status,
            "has_incumbent": self.has_incumbent,
            "centers_count": self.centers_count,
            "objective_after_step": _checkpoint_number(self.objective_after_step),
            "best_bound": _checkpoint_number(self.best_bound),
            "mip_gap": _checkpoint_number(self.mip_gap),
            "log_path": self.log_path,
            "incumbent_validation_errors": list(self.incumbent_validation_errors),
        }

    @classmethod
    def from_dict(cls, payload: dict[str, object]) -> "StrategyStep":
        return cls(
            step_index=int(payload["step_index"]),
            phase=str(payload["phase"]),
            label=str(payload["label"]),
            floors=tuple(int(floor) for floor in payload["floors"]),
            runtime_s=float(payload["runtime_s"]),
            wall_runtime_s=float(payload["wall_runtime_s"]),
            status=str(payload["status"]),
            has_incumbent=bool(payload["has_incumbent"]),
            centers_count=int(payload["centers_count"]),
            objective_after_step=(
                float(payload["objective_after_step"])
                if payload.get("objective_after_step") is not None
                else None
            ),
            best_bound=(
                float(payload["best_bound"])
                if payload.get("best_bound") is not None
                else None
            ),
            mip_gap=(
                float(payload["mip_gap"])
                if payload.get("mip_gap") is not None
                else None
            ),
            log_path=(str(payload["log_path"]) if payload.get("log_path") else None),
            incumbent_validation_errors=[
                str(error) for error in payload.get("incumbent_validation_errors", [])
            ],
        )


@dataclass
class MultiFloorResult:
    per_floor: dict[int, Stage2Solution]
    total_objective: float
    # Backwards-compatible name: this is the sum of solver runtimes, not wall time.
    total_runtime: float
    approach_id: int
    description: str
    steps: list[StrategyStep] = field(default_factory=list)
    wall_clock_runtime_s: float = 0.0
    sum_solver_runtime_s: float = 0.0
    paper_stage2_runtime_s: float = 0.0
    final_assignment: dict[int, int] = field(default_factory=dict)
    status: str = "Unknown"
    has_incumbent: bool = False
    best_bound: float | None = None
    mip_gap: float | None = None
    # A complete layout may still exist when an optional re-run fails.  Keep
    # protocol execution separate from layout feasibility so callers do not
    # silently report an incomplete requested sequence as a full reproduction.
    requested_sequence_complete: bool = True

    def all_centers(self) -> dict[int, int]:
        centers: dict[int, int] = {}
        for sol in self.per_floor.values():
            centers.update(sol.centers)
        return centers

    def all_placements(self) -> dict[int, list[int]]:
        placements: dict[int, list[int]] = {}
        for sol in self.per_floor.values():
            placements.update(sol.placements)
        return placements

    def all_fractions(self) -> dict[tuple[int, int], float]:
        fractions: dict[tuple[int, int], float] = {}
        for sol in self.per_floor.values():
            fractions.update(sol.fractions)
        return fractions

    def is_complete(self, inst: Instance) -> bool:
        return (
            set(self.all_centers()) == set(inst.functions)
            and all(solution.has_incumbent for solution in self.per_floor.values())
        )


def _fmt_progress_number(value: float | None) -> str:
    if value is None:
        return "NA"
    if isinstance(value, float) and (math.isnan(value) or math.isinf(value)):
        return "NA"
    return f"{value:.0f}"


def _log_progress(verbose: bool, message: str) -> None:
    if verbose:
        print(message, flush=True)


def _prepare_kwargs(kwargs: dict) -> tuple[dict, bool, str | None]:
    base_kwargs = dict(kwargs)
    verbose = bool(base_kwargs.get("verbose", False))
    log_tag_prefix = base_kwargs.pop("log_tag_prefix", None)
    return base_kwargs, verbose, log_tag_prefix


def _solver_kwargs(base_kwargs: dict, log_tag_prefix: str | None, tag: str) -> dict:
    call_kwargs = dict(base_kwargs)
    call_kwargs["log_tag"] = f"{log_tag_prefix}_{tag}" if log_tag_prefix else tag
    return call_kwargs


def _objective_if_complete(inst: Instance, centers: dict[int, int]) -> float | None:
    if set(centers) != set(inst.functions):
        return None
    return evaluate_objective(inst, centers)


def _status_for_complete_steps(steps: Sequence[StrategyStep], complete: bool) -> str:
    if not complete:
        return "Incomplete"
    nonoptimal = [
        step.status
        for step in steps
        if step.status not in ("Optimal", "Empty", "PublishedReference")
    ]
    return "FeasibleNonOptimal" if nonoptimal else "Optimal"


def _finalize_result(
    inst: Instance,
    per_floor: dict[int, Stage2Solution],
    approach_id: int,
    description: str,
    *,
    steps: list[StrategyStep],
    wall_clock_runtime_s: float,
    paper_stage2_runtime_s: float | None = None,
    best_bound: float | None = None,
    mip_gap: float | None = None,
    requested_sequence_complete: bool | None = None,
) -> MultiFloorResult:
    centers: dict[int, int] = {}
    for sol in per_floor.values():
        centers.update(sol.centers)
    complete = (
        set(centers) == set(inst.functions)
        and all(solution.has_incumbent for solution in per_floor.values())
    )
    total_objective = evaluate_objective(inst, centers) if complete else float("nan")
    solver_sum = sum(step.runtime_s for step in steps)
    if paper_stage2_runtime_s is None:
        paper_stage2_runtime_s = solver_sum
    if requested_sequence_complete is None:
        requested_sequence_complete = all(step.has_incumbent for step in steps)
    return MultiFloorResult(
        per_floor=per_floor,
        total_objective=total_objective,
        total_runtime=solver_sum,
        approach_id=approach_id,
        description=description,
        steps=steps,
        wall_clock_runtime_s=wall_clock_runtime_s,
        sum_solver_runtime_s=solver_sum,
        paper_stage2_runtime_s=paper_stage2_runtime_s,
        final_assignment={f: inst.floor_of[i] for f, i in centers.items()},
        status=_status_for_complete_steps(steps, complete),
        has_incumbent=complete,
        best_bound=best_bound,
        mip_gap=mip_gap,
        requested_sequence_complete=requested_sequence_complete,
    )


def _floor_step(
    inst: Instance,
    stage1_assign: dict[int, int],
    floor: int,
    locked_centers: dict[int, int] | None,
    *,
    phase: str,
    label: str,
    step_index: int,
    base_kwargs: dict,
    log_tag_prefix: str | None,
) -> tuple[Stage2Solution, StrategyStep, bool]:
    expected = {f for f, assigned_floor in stage1_assign.items() if assigned_floor == floor}
    wall_start = time.perf_counter()
    sol = solve_stage2_floor(
        inst,
        stage1_assign,
        floor,
        locked_placements=locked_centers,
        **_solver_kwargs(base_kwargs, log_tag_prefix, label),
    )
    wall_runtime = time.perf_counter() - wall_start
    complete = bool(sol.has_incumbent and set(sol.centers) == expected)
    step = StrategyStep(
        step_index=step_index,
        phase=phase,
        label=label,
        floors=(floor,),
        runtime_s=sol.runtime_s,
        wall_runtime_s=wall_runtime,
        status=sol.status,
        has_incumbent=complete,
        centers_count=len(sol.centers),
        best_bound=sol.best_bound,
        mip_gap=sol.mip_gap,
        log_path=sol.log_path,
        incumbent_validation_errors=list(sol.incumbent_validation_errors),
    )
    return sol, step, complete


def approach_2_each_separate(
    inst: Instance,
    stage1_assign: dict[int, int],
    **kwargs,
) -> MultiFloorResult:
    """Solve floors independently.

    The implementation runs sequentially, so ``wall_clock_runtime_s`` is an
    observed local wall time.  ``paper_stage2_runtime_s`` is the paper's
    parallel estimate: the longest individual floor solver time.
    """

    base_kwargs, verbose, log_tag_prefix = _prepare_kwargs(kwargs)
    results: dict[int, Stage2Solution] = {}
    steps: list[StrategyStep] = []
    wall_start = time.perf_counter()
    for floor in inst.floors:
        _log_progress(verbose, f"    Stage 2: solving floor {floor} independently...")
        sol, step, _complete = _floor_step(
            inst,
            stage1_assign,
            floor,
            None,
            phase="initial",
            label=f"floor{floor}",
            step_index=len(steps) + 1,
            base_kwargs=base_kwargs,
            log_tag_prefix=log_tag_prefix,
        )
        results[floor] = sol
        steps.append(step)
        _log_progress(
            verbose,
            f"    Stage 2: floor {floor} done status={sol.status} "
            f"obj={_fmt_progress_number(sol.objective)} rt={sol.runtime_s:.0f}s",
        )
    wall_runtime = time.perf_counter() - wall_start
    parallel_estimate = max((step.runtime_s for step in steps), default=0.0)
    return _finalize_result(
        inst,
        results,
        2,
        "Each floor separately (2)",
        steps=steps,
        wall_clock_runtime_s=wall_runtime,
        paper_stage2_runtime_s=parallel_estimate,
    )


def _save_approach3_checkpoint(
    path: str | Path | None,
    *,
    fingerprint: str | None,
    stage1_assign: dict[int, int],
    rerun_sequence: Sequence[int],
    results: dict[int, Stage2Solution],
    steps: Sequence[StrategyStep],
    locked: dict[int, int],
    state: str,
) -> None:
    if path is None:
        return
    atomic_write_json(
        path,
        {
            "schema_version": CHECKPOINT_SCHEMA_VERSION,
            "kind": "approach_3_bottom_up",
            "saved_at": timestamp(),
            "state": state,
            "fingerprint": fingerprint,
            "stage1_assignment": {
                str(function): floor for function, floor in sorted(stage1_assign.items())
            },
            "rerun_sequence": list(rerun_sequence),
            "completed_labels": [step.label for step in steps if step.has_incumbent],
            "locked_centers": {
                str(function): location for function, location in sorted(locked.items())
            },
            "per_floor": {
                str(floor): stage2_solution_to_dict(solution)
                for floor, solution in sorted(results.items())
            },
            "steps": [step.to_dict() for step in steps],
        },
    )


def _load_approach3_checkpoint(
    path: str | Path,
    *,
    fingerprint: str | None,
    stage1_assign: dict[int, int],
    rerun_sequence: Sequence[int],
) -> tuple[dict[int, Stage2Solution], list[StrategyStep], dict[int, int]]:
    payload = read_checkpoint(path)
    if payload.get("kind") != "approach_3_bottom_up":
        raise ValueError(f"not an Approach 3 checkpoint: {path}")
    if payload.get("fingerprint") != fingerprint:
        raise ValueError(
            "Stage 2 checkpoint parameters do not match the current run; "
            "use a new output directory or omit --resume"
        )
    saved_assignment = {
        int(function): int(floor)
        for function, floor in payload.get("stage1_assignment", {}).items()
    }
    if saved_assignment != stage1_assign:
        raise ValueError("Stage 2 checkpoint Stage 1 assignment does not match")
    if [int(floor) for floor in payload.get("rerun_sequence", [])] != list(rerun_sequence):
        raise ValueError("Stage 2 checkpoint rerun sequence does not match")
    results = {
        int(floor): stage2_solution_from_dict(solution)
        for floor, solution in payload.get("per_floor", {}).items()
    }
    steps = [StrategyStep.from_dict(step) for step in payload.get("steps", [])]
    locked = {
        int(function): int(location)
        for function, location in payload.get("locked_centers", {}).items()
    }
    return results, steps, locked


def approach_3_bottom_up(
    inst: Instance,
    stage1_assign: dict[int, int],
    reruns: int = 1,
    *,
    rerun_floors: Sequence[int] | None = None,
    checkpoint_path: str | Path | None = None,
    checkpoint_fingerprint: str | None = None,
    resume: bool = False,
    **kwargs,
) -> MultiFloorResult:
    """Solve F1->F5 and then perform explicit floor re-runs.

    The case-study default is one pass over floors 1 and 2 (``reruns=1``).
    ``rerun_floors`` overrides that legacy pass count and is used to reproduce
    the Table 8.5 checkpoints ``[1, 2, 3, 4, 5]`` exactly once each.
    """

    if reruns < 0:
        raise ValueError("reruns cannot be negative")
    if rerun_floors is None:
        rerun_sequence = [floor for _ in range(reruns) for floor in (1, 2)]
    else:
        rerun_sequence = [int(floor) for floor in rerun_floors]
        invalid = [floor for floor in rerun_sequence if floor not in inst.floors]
        if invalid:
            raise ValueError(f"invalid rerun floor(s): {invalid}")

    base_kwargs, verbose, log_tag_prefix = _prepare_kwargs(kwargs)
    results: dict[int, Stage2Solution] = {}
    steps: list[StrategyStep] = []
    locked: dict[int, int] = {}
    checkpoint = Path(checkpoint_path) if checkpoint_path is not None else None
    if resume and checkpoint is not None and checkpoint.is_file():
        results, steps, locked = _load_approach3_checkpoint(
            checkpoint,
            fingerprint=checkpoint_fingerprint,
            stage1_assign=stage1_assign,
            rerun_sequence=rerun_sequence,
        )
        restored_attempts = len(steps)
        restored_failures = sum(not step.has_incumbent for step in steps)
        # Keep failed calls in the attempt history.  They do not count as
        # completed protocol labels below, but their solver/wall time and
        # validation diagnostics must remain part of the resumed experiment.
        # A successful retry therefore has the same logical label and a new,
        # monotonically increasing step_index.
        print(
            f"    Stage 2 resume: restored {restored_attempts} solver attempt(s) "
            f"from {checkpoint} ({restored_failures} failed attempt(s) will be retried)",
            flush=True,
        )
    completed_labels = {step.label for step in steps if step.has_incumbent}
    restored_wall_runtime = sum(step.wall_runtime_s for step in steps)
    wall_start = time.perf_counter()

    for floor in [1, 2, 3, 4, 5]:
        label = f"pass1_floor{floor}"
        if label in completed_labels:
            print(f"    Stage 2 resume: skipping completed {label}", flush=True)
            continue
        _log_progress(verbose, f"    Stage 2: solving floor {floor} (locked centers={len(locked)})...")
        sol, step, complete = _floor_step(
            inst,
            stage1_assign,
            floor,
            dict(locked),
            phase="initial",
            label=label,
            step_index=len(steps) + 1,
            base_kwargs=base_kwargs,
            log_tag_prefix=log_tag_prefix,
        )
        results[floor] = sol
        steps.append(step)
        if complete:
            locked.update(sol.centers)
            completed_labels.add(label)
            step.objective_after_step = _objective_if_complete(inst, locked)
        _save_approach3_checkpoint(
            checkpoint,
            fingerprint=checkpoint_fingerprint,
            stage1_assign=stage1_assign,
            rerun_sequence=rerun_sequence,
            results=results,
            steps=steps,
            locked=locked,
            state="initial" if complete else "incomplete",
        )
        if checkpoint is not None:
            print(f"    Stage 2 checkpoint saved after {label}: {checkpoint}", flush=True)
        if not complete:
            break

    if set(locked) == set(inst.functions):
        for rerun_index, floor in enumerate(rerun_sequence, 1):
            label = f"rerun{rerun_index}_floor{floor}"
            if label in completed_labels:
                print(f"    Stage 2 resume: skipping completed {label}", flush=True)
                continue
            fixed = {f: i for f, i in locked.items() if inst.floor_of[i] != floor}
            pass_index = (rerun_index - 1) // 2 + 1 if rerun_floors is None else None
            pass_label = f", pass {pass_index}" if pass_index is not None else ""
            _log_progress(
                verbose,
                f"    Stage 2: rerun call {rerun_index}/{len(rerun_sequence)}"
                f"{pass_label}, floor {floor} (fixed centers={len(fixed)})...",
            )
            sol, step, complete = _floor_step(
                inst,
                stage1_assign,
                floor,
                fixed,
                phase="rerun",
                label=label,
                step_index=len(steps) + 1,
                base_kwargs=base_kwargs,
                log_tag_prefix=log_tag_prefix,
            )
            steps.append(step)
            if complete:
                results[floor] = sol
                locked.update(sol.centers)
                completed_labels.add(label)
                step.objective_after_step = _objective_if_complete(inst, locked)
            _save_approach3_checkpoint(
                checkpoint,
                fingerprint=checkpoint_fingerprint,
                stage1_assign=stage1_assign,
                rerun_sequence=rerun_sequence,
                results=results,
                steps=steps,
                locked=locked,
                state="rerun" if complete else "incomplete",
            )
            if checkpoint is not None:
                print(f"    Stage 2 checkpoint saved after {label}: {checkpoint}", flush=True)
            if not complete:
                break

    wall_runtime = restored_wall_runtime + (time.perf_counter() - wall_start)
    description = f"Iterative F1->F5; rerun floors={rerun_sequence} (3)"
    result = _finalize_result(
        inst,
        results,
        3,
        description,
        steps=steps,
        wall_clock_runtime_s=wall_runtime,
        requested_sequence_complete=(
            {f"pass1_floor{floor}" for floor in (1, 2, 3, 4, 5)}
            | {
                f"rerun{index}_floor{floor}"
                for index, floor in enumerate(rerun_sequence, 1)
            }
        ).issubset(completed_labels),
    )
    _save_approach3_checkpoint(
        checkpoint,
        fingerprint=checkpoint_fingerprint,
        stage1_assign=stage1_assign,
        rerun_sequence=rerun_sequence,
        results=results,
        steps=steps,
        locked=locked,
        state=(
            "complete"
            if result.is_complete(inst) and result.requested_sequence_complete
            else "incomplete"
        ),
    )
    return result


def _run_iterative_order(
    inst: Instance,
    stage1_assign: dict[int, int],
    order: Sequence[int],
    *,
    approach_id: int,
    description: str,
    kwargs: dict,
) -> MultiFloorResult:
    base_kwargs, verbose, log_tag_prefix = _prepare_kwargs(kwargs)
    results: dict[int, Stage2Solution] = {}
    steps: list[StrategyStep] = []
    locked: dict[int, int] = {}
    wall_start = time.perf_counter()
    for floor in order:
        _log_progress(verbose, f"    Stage 2: solving floor {floor} (locked centers={len(locked)})...")
        sol, step, complete = _floor_step(
            inst,
            stage1_assign,
            floor,
            dict(locked),
            phase="initial",
            label=f"floor{floor}",
            step_index=len(steps) + 1,
            base_kwargs=base_kwargs,
            log_tag_prefix=log_tag_prefix,
        )
        results[floor] = sol
        steps.append(step)
        if not complete:
            break
        locked.update(sol.centers)
        step.objective_after_step = _objective_if_complete(inst, locked)
    return _finalize_result(
        inst,
        results,
        approach_id,
        description,
        steps=steps,
        wall_clock_runtime_s=time.perf_counter() - wall_start,
    )


def approach_4_top_down(inst: Instance, stage1_assign: dict[int, int], **kwargs) -> MultiFloorResult:
    return _run_iterative_order(
        inst,
        stage1_assign,
        [5, 4, 3, 2, 1],
        approach_id=4,
        description="Iterative F5->F1 (4)",
        kwargs=kwargs,
    )


def approach_5_by_num_functions(
    inst: Instance,
    stage1_assign: dict[int, int],
    **kwargs,
) -> MultiFloorResult:
    """Solve floors by descending count of functions not pre-placed to a node."""

    count = {floor: 0 for floor in inst.floors}
    for function, floor in stage1_assign.items():
        is_preplaced = (
            inst.center_locked_to(function) is not None
            or bool(inst.covers_required(function))
        )
        if not is_preplaced:
            count[floor] += 1
    order = sorted(inst.floors, key=lambda floor: (-count[floor], floor))
    return _run_iterative_order(
        inst,
        stage1_assign,
        order,
        approach_id=5,
        description=f"Iterative by free-function count {order} (5)",
        kwargs=kwargs,
    )


def approach_6_floor_3_first(
    inst: Instance,
    stage1_assign: dict[int, int],
    **kwargs,
) -> MultiFloorResult:
    return _run_iterative_order(
        inst,
        stage1_assign,
        [3, 2, 1, 4, 5],
        approach_id=6,
        description="Floor 3 first: F3->F2->F1->F4->F5 (6)",
        kwargs=kwargs,
    )


def _block_step(
    block: BlockStage2Solution,
    *,
    step_index: int,
    phase: str,
    label: str,
    floors: Sequence[int],
) -> StrategyStep:
    return StrategyStep(
        step_index=step_index,
        phase=phase,
        label=label,
        floors=tuple(floors),
        runtime_s=block.runtime_s,
        wall_runtime_s=block.wall_runtime_s,
        status=block.status,
        has_incumbent=block.has_incumbent,
        centers_count=len(block.centers),
        best_bound=block.best_bound,
        mip_gap=block.mip_gap,
        log_path=block.log_path,
        incumbent_validation_errors=list(
            block.model_stats.get("incumbent_validation_errors", [])
        ),
    )


def _split_block_by_actual_floor(
    inst: Instance,
    block: BlockStage2Solution,
    floors: Sequence[int],
) -> dict[int, Stage2Solution]:
    """Create floor views without duplicating a joint solver runtime."""

    per_floor: dict[int, Stage2Solution] = {}
    for floor in floors:
        functions = {f for f, location in block.centers.items() if inst.floor_of[location] == floor}
        centers = {f: i for f, i in block.centers.items() if f in functions}
        placements = {f: list(block.placements.get(f, [])) for f in functions}
        fractions = {
            (f, i): value
            for (f, i), value in block.fractions.items()
            if f in functions
        }
        per_floor[floor] = Stage2Solution(
            centers=centers,
            placements=placements,
            fractions=fractions,
            objective=float("nan"),
            status=f"Joint:{block.status}",
            runtime_s=0.0,
            raw=block.raw,
            has_incumbent=block.has_incumbent,
            best_bound=block.best_bound,
            mip_gap=block.mip_gap,
            log_path=block.log_path,
            incumbent_validation_errors=list(
                block.model_stats.get("incumbent_validation_errors", [])
            ),
        )
    return per_floor


def approach_1_all_floors_joint(
    inst: Instance,
    stage1_assign: dict[int, int],
    **kwargs,
) -> MultiFloorResult:
    """Solve all five floors in one MILP while preserving Stage 1 floors."""

    base_kwargs, verbose, log_tag_prefix = _prepare_kwargs(kwargs)
    wall_start = time.perf_counter()
    allowed = {f: {stage1_assign[f]} for f in inst.functions}
    block = solve_stage2_block(
        inst,
        inst.functions,
        inst.locations,
        allowed_floors_by_function=allowed,
        fixed_external_centers=None,
        apply_hard_locks=True,
        **_solver_kwargs(base_kwargs, log_tag_prefix, "all_floors_joint"),
    )
    step = _block_step(
        block,
        step_index=1,
        phase="joint",
        label="all_floors_joint_locked",
        floors=inst.floors,
    )
    step.objective_after_step = _objective_if_complete(inst, block.centers)
    _log_progress(verbose, f"    Stage 2 joint solve status={block.status} rt={block.runtime_s:.0f}s")
    return _finalize_result(
        inst,
        _split_block_by_actual_floor(inst, block, inst.floors),
        1,
        "All floors jointly, locked to Stage 1 floors (1)",
        steps=[step],
        wall_clock_runtime_s=time.perf_counter() - wall_start,
        best_bound=block.best_bound,
        mip_gap=block.mip_gap,
    )


def _approach_7_or_8(
    inst: Instance,
    stage1_assign: dict[int, int],
    *,
    allow_reassignment_345: bool,
    approach_id: int,
    kwargs: dict,
) -> MultiFloorResult:
    base_kwargs, verbose, log_tag_prefix = _prepare_kwargs(kwargs)
    results: dict[int, Stage2Solution] = {}
    steps: list[StrategyStep] = []
    locked: dict[int, int] = {}
    wall_start = time.perf_counter()

    for floor in (1, 2):
        sol, step, complete = _floor_step(
            inst,
            stage1_assign,
            floor,
            dict(locked),
            phase="initial",
            label=f"floor{floor}",
            step_index=len(steps) + 1,
            base_kwargs=base_kwargs,
            log_tag_prefix=log_tag_prefix,
        )
        results[floor] = sol
        steps.append(step)
        if not complete:
            description = f"F1->F2->joint F3-F5 ({approach_id})"
            return _finalize_result(
                inst,
                results,
                approach_id,
                description,
                steps=steps,
                wall_clock_runtime_s=time.perf_counter() - wall_start,
            )
        locked.update(sol.centers)

    joint_floors = (3, 4, 5)
    functions = [f for f in inst.functions if stage1_assign[f] in joint_floors]
    locations = [i for i in inst.locations if inst.floor_of[i] in joint_floors]
    if allow_reassignment_345:
        allowed = {f: set(joint_floors) for f in functions}
    else:
        allowed = {f: {stage1_assign[f]} for f in functions}

    block = solve_stage2_block(
        inst,
        functions,
        locations,
        allowed_floors_by_function=allowed,
        fixed_external_centers=locked,
        apply_hard_locks=True,
        **_solver_kwargs(base_kwargs, log_tag_prefix, "joint_floors3_4_5"),
    )
    block_step = _block_step(
        block,
        step_index=len(steps) + 1,
        phase="joint",
        label="joint_floors3_4_5",
        floors=joint_floors,
    )
    steps.append(block_step)
    results.update(_split_block_by_actual_floor(inst, block, joint_floors))
    combined = dict(locked)
    combined.update(block.centers)
    block_step.objective_after_step = _objective_if_complete(inst, combined)
    mode = "not locked to Stage 1 floors" if allow_reassignment_345 else "locked to Stage 1 floors"
    return _finalize_result(
        inst,
        results,
        approach_id,
        f"F1->F2->joint F3-F5, {mode} ({approach_id})",
        steps=steps,
        wall_clock_runtime_s=time.perf_counter() - wall_start,
        best_bound=block.best_bound,
        mip_gap=block.mip_gap,
    )


def approach_7_joint_345_locked(
    inst: Instance,
    stage1_assign: dict[int, int],
    **kwargs,
) -> MultiFloorResult:
    return _approach_7_or_8(
        inst,
        stage1_assign,
        allow_reassignment_345=False,
        approach_id=7,
        kwargs=kwargs,
    )


def approach_8_joint_345_reassign(
    inst: Instance,
    stage1_assign: dict[int, int],
    **kwargs,
) -> MultiFloorResult:
    return _approach_7_or_8(
        inst,
        stage1_assign,
        allow_reassignment_345=True,
        approach_id=8,
        kwargs=kwargs,
    )


APPROACH_FUNCTIONS = {
    1: approach_1_all_floors_joint,
    2: approach_2_each_separate,
    3: approach_3_bottom_up,
    4: approach_4_top_down,
    5: approach_5_by_num_functions,
    6: approach_6_floor_3_first,
    7: approach_7_joint_345_locked,
    8: approach_8_joint_345_reassign,
}


def run_approach(
    approach_id: int,
    inst: Instance,
    stage1_assign: dict[int, int],
    *,
    reruns: int = 1,
    rerun_floors: Sequence[int] | None = None,
    **kwargs,
) -> MultiFloorResult:
    """Dispatch a paper Stage 2 approach with consistent validation."""

    if approach_id not in APPROACH_FUNCTIONS:
        raise ValueError(f"unknown Stage 2 approach: {approach_id}")
    if approach_id == 3:
        return approach_3_bottom_up(
            inst,
            stage1_assign,
            reruns=reruns,
            rerun_floors=rerun_floors,
            **kwargs,
        )
    return APPROACH_FUNCTIONS[approach_id](inst, stage1_assign, **kwargs)
