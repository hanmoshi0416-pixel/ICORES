"""Experiment metadata and reporting for the Table 8.7 sensitivity matrix.

The matrix deliberately separates the *paper references* from the reconstructed
solve-floor/Stage-2 runs.  It is therefore safe to compare objectives without
accidentally presenting a reconstructed result as a published one.
"""
from __future__ import annotations

import csv
import hashlib
import json
import math
import os
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Iterable, Sequence

from .checkpointing import atomic_write_json, repository_experiment_fingerprint, timestamp
from .published_results import PUBLISHED_TABLE_8_7, published_stage1_assignment


REPO = Path(__file__).resolve().parent.parent
DEFAULT_CASE_CONFIG_DIR = REPO / "experiments" / "table87_sensitivity" / "cases"
AREA_LEVELS: tuple[float, ...] = (5.0, 6.0, 7.0, 8.6)
EXPECTED_APPROACH3_LABELS: tuple[str, ...] = (
    "pass1_floor1",
    "pass1_floor2",
    "pass1_floor3",
    "pass1_floor4",
    "pass1_floor5",
    "rerun1_floor1",
    "rerun2_floor2",
)


@dataclass(frozen=True)
class CaseConfig:
    schema_version: int
    case_instance: int
    proximity_set: int
    additional_department_locks: bool
    short_name: str
    label_cn: str
    paper_stage1_objective: int
    paper_stage2_objective: int
    source_path: str = ""

    @classmethod
    def from_path(cls, path: Path) -> "CaseConfig":
        payload = json.loads(path.read_text(encoding="utf-8"))
        config = cls(**payload, source_path=str(path.resolve()))
        config.validate()
        return config

    def validate(self) -> None:
        if self.schema_version != 1:
            raise ValueError(f"unsupported case config schema in {self.source_path}")
        if self.case_instance not in range(1, 7):
            raise ValueError(f"case_instance must be 1-6: {self.source_path}")
        expected_proximity = (self.case_instance + 1) // 2
        expected_locks = self.case_instance % 2 == 1
        if self.proximity_set != expected_proximity:
            raise ValueError(
                f"Case {self.case_instance} must use proximity set {expected_proximity}"
            )
        if self.additional_department_locks != expected_locks:
            raise ValueError(
                f"Case {self.case_instance} additional-lock flag must be {expected_locks}"
            )
        expected_objectives = PUBLISHED_TABLE_8_7[self.case_instance]
        actual_objectives = (
            self.paper_stage1_objective,
            self.paper_stage2_objective,
        )
        if actual_objectives != expected_objectives:
            raise ValueError(
                f"Case {self.case_instance} paper objectives {actual_objectives} do not "
                f"match PUBLISHED_TABLE_8_7 {expected_objectives}"
            )


def load_case_configs(config_dir: str | Path = DEFAULT_CASE_CONFIG_DIR) -> list[CaseConfig]:
    directory = Path(config_dir)
    paths = sorted(directory.glob("case_*.json"))
    configs = [CaseConfig.from_path(path) for path in paths]
    if [config.case_instance for config in configs] != list(range(1, 7)):
        raise ValueError(f"expected exactly case_01.json through case_06.json in {directory}")
    return configs


def area_slug(area: float) -> str:
    whole, decimal = f"{float(area):.1f}".split(".")
    suffix = "_engineering_calibration" if math.isclose(float(area), 8.6) else ""
    return f"area_{int(whole):02d}_{decimal}pct{suffix}"


def case_slug(config: CaseConfig) -> str:
    return f"case_{config.case_instance:02d}_{config.short_name}"


def experiment_key(config: CaseConfig, area: float) -> str:
    area_token = f"{float(area):04.1f}".replace(".", "p")
    return f"case{config.case_instance:02d}_area{area_token}"


def area_role(area: float) -> str:
    value = float(area)
    if math.isclose(value, 5.0):
        return "paper_base_5pct"
    if math.isclose(value, 6.0) or math.isclose(value, 7.0):
        return "paper_statement_interpreted_1to2pp_sensitivity"
    if math.isclose(value, 8.6):
        return "engineering_calibration_not_paper_parameter"
    return "additional_sensitivity"


def protocol_fingerprint(protocol: dict[str, Any]) -> str:
    encoded = json.dumps(protocol, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode(
        "utf-8"
    )
    return hashlib.sha256(encoded).hexdigest()


def build_protocol(
    configs: Sequence[CaseConfig],
    areas: Sequence[float],
    *,
    backend: str,
    time_limit: int,
    neighbor_mode: str,
    neighbor_distance_threshold: int,
    layout_neighbor_hops: int,
    delta: float,
    gamma: float,
    stage1_max_utilization: float,
    stage1_layout_precheck: bool,
    stage1_large_function_fraction: float,
    stage1_feedback_retries: int,
) -> dict[str, Any]:
    return {
        "schema_version": 1,
        "experiment": "table_8_7_case1_to_case6_area_sensitivity",
        "areas_pct": [float(area) for area in areas],
        "area_roles": {f"{float(area):.1f}": area_role(area) for area in areas},
        "case_configs": [
            {key: value for key, value in asdict(config).items() if key != "source_path"}
            for config in configs
        ],
        "fixed_method": {
            "stage1_source": "solve",
            "stage1_formulation": "floor",
            "stage1_max_utilization": stage1_max_utilization,
            "stage1_layout_precheck": stage1_layout_precheck,
            "stage1_large_function_fraction": stage1_large_function_fraction,
            "stage1_feedback_retries": stage1_feedback_retries,
            "stage2_approach": 3,
            "stage2_order": list(EXPECTED_APPROACH3_LABELS),
            "reruns": 1,
            "neighbor_mode": neighbor_mode,
            "neighbor_distance_threshold": neighbor_distance_threshold,
            "layout_neighbor_hops": layout_neighbor_hops,
            "delta": delta,
            "gamma": gamma,
            "backend": backend,
            "time_limit_per_milp_s": time_limit,
        },
        "paper_reference": {
            "table": "Table 8.7",
            "physical_pdf_page": 112,
            "thesis_page": 94,
            "approach_3_technical_definition_pages": {
                "physical_pdf_pages": [104, 105, 106],
                "thesis_pages": [86, 87, 88],
            },
            "table_8_7_selected_protocol_pages": {
                "physical_pdf_pages": [109, 110, 111],
                "thesis_pages": [91, 92, 93],
            },
            "note": (
                "Published objectives are references only. Current runs solve Stage 1 "
                "with the reconstructed floor formulation instead of reusing Appendix B. "
                "Stage 2 follows only the published Approach 3 solve order; its distances, "
                "neighbor graph, geometry, and solver stack are reconstructed, so objective "
                "differences cannot be attributed to area increase alone."
            ),
        },
        "repository_experiment_fingerprint": repository_experiment_fingerprint(REPO),
    }


def _read_json(path: Path) -> dict[str, Any] | None:
    if not path.is_file():
        return None
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    return payload if isinstance(payload, dict) else None


def _finite(value: Any) -> float | None:
    if value is None:
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def _difference(value: float | None, reference: float) -> tuple[float | None, float | None]:
    if value is None:
        return None, None
    absolute = value - reference
    percentage = 100.0 * absolute / reference if reference else None
    return absolute, percentage


def _integer_mapping(value: Any) -> dict[int, int]:
    if not isinstance(value, dict):
        return {}
    converted: dict[int, int] = {}
    for key, item in value.items():
        try:
            converted[int(key)] = int(item)
        except (TypeError, ValueError):
            return {}
    return converted


def _sequence_state(solution: dict[str, Any] | None) -> tuple[str, str]:
    if not solution:
        return "not_run", ""
    step_rows = [
        step for step in (solution.get("strategy_steps") or []) if isinstance(step, dict)
    ]
    labels = [str(step.get("label")) for step in step_rows]
    successful_labels = [
        str(step.get("label")) for step in step_rows if bool(step.get("has_incumbent"))
    ]
    attempts = ">".join(
        f"{step.get('label')}[{'ok' if step.get('has_incumbent') else 'failed'}]"
        for step in step_rows
    )
    expected = list(EXPECTED_APPROACH3_LABELS)
    if successful_labels == expected:
        state = "exact_after_retry" if len(step_rows) > len(expected) else "exact"
    elif labels == expected:
        state = "exact_calls_with_failed_step"
    elif successful_labels == expected[: len(successful_labels)]:
        state = "valid_prefix_incomplete"
    else:
        state = "mismatch"
    return state, attempts


def _protocol_matches_solution(
    solution: dict[str, Any] | None,
    *,
    area: float,
) -> bool | None:
    if not solution:
        return None
    try:
        rerun_floors = solution.get("rerun_floors")
        sequence_state, _ = _sequence_state(solution)
        return bool(
            int(solution.get("case_instance")) in range(1, 7)
            and solution.get("stage1_source") == "solve"
            and solution.get("stage1_formulation") == "floor"
            and int(solution.get("approach", -1)) == 3
            and int(solution.get("reruns", -1)) == 1
            and rerun_floors in (None, [])
            and math.isclose(float(solution.get("area_increase_pct")), float(area))
            and solution.get("stage2_requested_sequence_complete") is True
            and sequence_state in {"exact", "exact_after_retry"}
        )
    except (TypeError, ValueError):
        return False


def collect_result_row(
    output_root: str | Path,
    config: CaseConfig,
    area: float,
) -> dict[str, Any]:
    root = Path(output_root)
    cell_dir = root / case_slug(config) / area_slug(area)
    stage1 = _read_json(cell_dir / "stage1_result.json")
    solution = _read_json(cell_dir / "solution.json")
    status = _read_json(cell_dir / "experiment_status.json") or {}

    stage1_obj_observed = _finite(
        (stage1 or {}).get("stage1_objective", (solution or {}).get("stage1_objective"))
    )
    stage2_obj_observed = _finite((solution or {}).get("stage2_objective"))
    validation = (stage1 or {}).get("validation", (solution or {}).get("stage1_validation", {}))
    stage1_feasible = bool(validation.get("valid")) if isinstance(validation, dict) else False
    stage2_feasible = bool((solution or {}).get("stage2_complete", False))
    requested_sequence_complete = bool(
        (solution or {}).get("stage2_requested_sequence_complete", False)
    )
    experiment_complete = bool(
        (solution or {}).get(
            "experiment_complete",
            stage2_feasible and requested_sequence_complete,
        )
    )
    stage1_obj = stage1_obj_observed if stage1_feasible else None
    stage2_obj = stage2_obj_observed if experiment_complete else None
    s1_delta, s1_delta_pct = _difference(stage1_obj, config.paper_stage1_objective)
    s2_delta, s2_delta_pct = _difference(stage2_obj, config.paper_stage2_objective)
    sequence_state, sequence = _sequence_state(solution)
    strategy_attempts = [
        step
        for step in ((solution or {}).get("strategy_steps") or [])
        if isinstance(step, dict)
    ]
    reconstructed_assignment = _integer_mapping(
        (stage1 or {}).get(
            "stage1_assignment", (solution or {}).get("stage1_assignment", {})
        )
    )
    paper_assignment = published_stage1_assignment(config.case_instance)
    assignment_comparison_complete = bool(
        stage1_feasible and set(reconstructed_assignment) == set(paper_assignment)
    )
    moved_functions = [
        f"F{function}:{paper_assignment[function]}->{reconstructed_assignment[function]}"
        for function in sorted(set(paper_assignment) & set(reconstructed_assignment))
        if paper_assignment[function] != reconstructed_assignment[function]
    ]

    row = {
        "case_instance": config.case_instance,
        "case_directory": case_slug(config),
        "proximity_set": config.proximity_set,
        "additional_department_locks": config.additional_department_locks,
        "table83_additional_floor_spec_constraints": config.additional_department_locks,
        "area_increase_pct": float(area),
        "area_role": area_role(area),
        "engineering_calibration": math.isclose(float(area), 8.6),
        "experiment_state": status.get("state", "not_started"),
        "result_class": status.get("result_class", "not_available"),
        "return_code": status.get("return_code"),
        "attempts": status.get("attempts", 0),
        "stage1_feasible": stage1_feasible,
        "stage1_status": (stage1 or {}).get(
            "stage1_status", (solution or {}).get("stage1_status", "not_run")
        ),
        "stage1_objective_observed_unvalidated": stage1_obj_observed,
        "stage1_objective": stage1_obj,
        "paper_stage1_objective": config.paper_stage1_objective,
        "stage1_delta_vs_paper": s1_delta,
        "stage1_delta_pct_vs_paper": s1_delta_pct,
        "stage1_runtime_s": _finite(
            (stage1 or {}).get("stage1_runtime", (solution or {}).get("stage1_runtime"))
        ),
        "stage1_assignment_functions_compared": len(
            set(paper_assignment) & set(reconstructed_assignment)
        ),
        "stage1_assignment_comparison_complete": assignment_comparison_complete,
        "stage1_assignment_same_floor_count": (
            sum(
                paper_assignment[function] == reconstructed_assignment[function]
                for function in set(paper_assignment) & set(reconstructed_assignment)
            )
            if assignment_comparison_complete
            else None
        ),
        "stage1_assignment_different_floor_count": (
            len(moved_functions) if assignment_comparison_complete else None
        ),
        "stage1_assignment_moves_vs_appendix_b": (
            ";".join(moved_functions) if assignment_comparison_complete else ""
        ),
        "stage2_layout_complete": stage2_feasible,
        "stage2_feasible_complete": stage2_feasible,
        "stage2_requested_sequence_complete": requested_sequence_complete,
        "experiment_complete": experiment_complete,
        "stage2_status": (solution or {}).get("stage2_status", "not_run"),
        "stage2_retained_layout_objective": stage2_obj_observed,
        "stage2_objective": stage2_obj,
        "paper_stage2_objective": config.paper_stage2_objective,
        "stage2_delta_vs_paper": s2_delta,
        "stage2_delta_pct_vs_paper": s2_delta_pct,
        "stage2_solver_runtime_sum_s": _finite(
            (solution or {}).get("stage2_solver_runtime_sum")
        ),
        "stage2_wall_clock_runtime_s": _finite(
            (solution or {}).get("stage2_wall_clock_runtime")
        ),
        "missing_functions": ",".join(
            str(function) for function in ((solution or {}).get("missing_functions") or [])
        ),
        "approach3_sequence_state": sequence_state,
        "approach3_steps": sequence,
        "approach3_attempt_count": len(strategy_attempts),
        "approach3_failed_attempt_count": sum(
            not bool(step.get("has_incumbent")) for step in strategy_attempts
        ),
        "fixed_protocol_matches_solution": _protocol_matches_solution(solution, area=area),
        "output_directory": str(cell_dir.resolve()),
    }
    return row


def collect_result_rows(
    output_root: str | Path,
    configs: Sequence[CaseConfig],
    areas: Sequence[float],
) -> list[dict[str, Any]]:
    return [
        collect_result_row(output_root, config, area)
        for config in configs
        for area in areas
    ]


def _atomic_write_csv(path: Path, rows: Iterable[dict[str, Any]], fieldnames: Sequence[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.tmp")
    with temporary.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(temporary, path)


def _display(value: Any, *, digits: int = 0) -> str:
    number = _finite(value)
    if number is None:
        return "NA"
    return f"{number:.{digits}f}"


def _write_markdown_summary(
    path: Path,
    rows: Sequence[dict[str, Any]],
    protocol: dict[str, Any],
) -> None:
    completed = sum(row["experiment_state"] == "completed" for row in rows)
    feasible = sum(bool(row["stage2_feasible_complete"]) for row in rows)
    lines = [
        "# Case 1-6 Area Feasibility and Objective Sensitivity - Auto Summary",
        "",
        f"Update time: {timestamp()}",
        "",
        f"Experiment progress: {completed}/{len(rows)} cells finished; of these, {feasible} obtained a complete Stage 2 layout.",
        "",
        "## Fixed Experimental Protocol",
        "",
        "- Stage 1: `source=solve`, `formulation=floor` (not a direct reuse of the paper's Appendix B).",
        "- Stage 2: only the Approach 3 solve order of the paper's Table 8.7 is followed, i.e. `F1->F2->F3->F4->F5->rerun F1->rerun F2`.",
        "- Area groups: 5%, 6%, 7%, 8.6%. 6% and 7% are sensitivity points set after interpreting the paper's statement as an increase of 1-2 percentage points; **8.6% is an engineering calibration, not a paper parameter**.",
        "- Paper baseline: Table 8.7, PDF physical page 112 / thesis page 94.",
        "- Because this experiment re-solves Stage 1, objective values and floor assignments need not match the paper; the differences in the table below are the experiment result minus the paper value.",
        "- The distances, adjacency, geometry, and solver of Stage 2 are all reconstructed; only the solve order is taken from the paper, so objective differences cannot be attributed to the area parameter alone.",
        "",
        "## Per-Experiment Comparison",
        "",
        "| Case | Area | Role | S1 feasible | S1 objective/paper/difference | S1 cross-floor count | S2 layout feasible | S2 objective/paper/difference | Approach 3 steps | status |",
        "|---:|---:|---|:---:|---:|---:|:---:|---:|---|---|",
    ]
    for row in rows:
        role = "engineering calibration" if row["engineering_calibration"] else (
            "paper base" if math.isclose(row["area_increase_pct"], 5.0) else "sensitivity"
        )
        s1_triplet = "/".join(
            [
                _display(row["stage1_objective"]),
                _display(row["paper_stage1_objective"]),
                _display(row["stage1_delta_vs_paper"]),
            ]
        )
        s2_triplet = "/".join(
            [
                _display(row["stage2_objective"]),
                _display(row["paper_stage2_objective"]),
                _display(row["stage2_delta_vs_paper"]),
            ]
        )
        lines.append(
            f"| {row['case_instance']} | {row['area_increase_pct']:.1f}% | {role} | "
            f"{'yes' if row['stage1_feasible'] else 'no'} | {s1_triplet} | "
            f"{_display(row['stage1_assignment_different_floor_count'])} | "
            f"{'yes' if row['stage2_feasible_complete'] else 'no'} | {s2_triplet} | "
            f"{row['approach3_sequence_state']} | {row['result_class']} |"
        )

    lines.extend(["", "## Summary by Area", ""])
    for area in protocol["areas_pct"]:
        subset = [row for row in rows if math.isclose(row["area_increase_pct"], area)]
        done = sum(row["experiment_state"] == "completed" for row in subset)
        s1_ok = sum(bool(row["stage1_feasible"]) for row in subset)
        s2_layout_ok = sum(bool(row["stage2_feasible_complete"]) for row in subset)
        s2_protocol_ok = sum(bool(row["experiment_complete"]) for row in subset)
        label = " (engineering calibration)" if math.isclose(area, 8.6) else ""
        lines.append(
            f"- {area:.1f}%{label}: completed {done}/6, Stage 1 feasible {s1_ok}/6, "
            f"Stage 2 layout feasible {s2_layout_ok}/6, 7-step protocol complete {s2_protocol_ok}/6."
        )

    lines.extend(["", "## Automatically Generated Difference Conclusions After Completion", ""])
    for case_instance in range(1, 7):
        subset = [row for row in rows if row["case_instance"] == case_instance]
        feasible_rows = [
            row
            for row in subset
            if row["experiment_complete"] and row["stage2_objective"] is not None
        ]
        if feasible_rows:
            best = min(feasible_rows, key=lambda row: row["stage2_objective"])
            lines.append(
                f"- Case {case_instance}: the current lowest complete Stage 2 objective is "
                f"{_display(best['stage2_objective'])} ({best['area_increase_pct']:.1f}%), "
                f"a difference of {_display(best['stage2_delta_vs_paper'])} relative to the paper; "
                f"in this group Stage 1 has {_display(best['stage1_assignment_different_floor_count'])} departments on a different floor from Appendix B."
            )
        elif subset and all(row["experiment_state"] == "completed" for row in subset):
            lines.append(
                f"- Case {case_instance}: all {len(subset)} area groups have finished, but no complete 7-step Approach 3 result was obtained."
            )
        else:
            lines.append(f"- Case {case_instance}: not all area groups have finished yet, so no numerical conclusion is drawn for now.")

    lines.extend(
        [
            "",
            "## Interpretation Boundaries",
            "",
            "- `NA` means not yet run, Stage 1 not passed, or Stage 2 without a complete feasible solution; it must not be interpreted as an objective value of 0.",
            "- 6% and 7% are sensitivity points set after interpreting the paper's stated adjustment of 1-2% as an increase of 1-2 percentage points on top of the 5% base; the paper does not publish the exact adjustment value for each of the six cases.",
            "- `valid_prefix_incomplete` means the Approach 3 order is correct but stopped midway because no complete incumbent was obtained.",
            "- `exact_calls_with_failed_step` means all 7 calls occurred, but at least one did not yield a usable incumbent, so it does not count as a complete reproduction.",
            "- The \"No locks\" of Case 2/4/6 disables only the additional floor and specification constraints of the paper's Table 8.3; the base entrance/atrium anchors are still retained per the data model.",
            "- This file is rewritten after each experiment finishes, so the completed portion is visible even if a job is interrupted.",
            "",
        ]
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.tmp")
    temporary.write_text("\n".join(lines), encoding="utf-8")
    os.replace(temporary, path)


def write_reports(
    output_root: str | Path,
    configs: Sequence[CaseConfig],
    areas: Sequence[float],
    protocol: dict[str, Any],
) -> list[dict[str, Any]]:
    root = Path(output_root)
    rows = collect_result_rows(root, configs, areas)
    tables = root / "tables"
    case_index_rows = [
        {
            "case_instance": config.case_instance,
            "proximity_set": config.proximity_set,
            "additional_department_locks": config.additional_department_locks,
            "table83_additional_floor_spec_constraints": config.additional_department_locks,
            "case_directory": case_slug(config),
            "paper_stage1_objective": config.paper_stage1_objective,
            "paper_stage2_objective": config.paper_stage2_objective,
            "label_cn": config.label_cn,
        }
        for config in configs
    ]
    _atomic_write_csv(
        tables / "case_index.csv",
        case_index_rows,
        list(case_index_rows[0].keys()),
    )
    area_index_rows = [
        {
            "area_increase_pct": float(area),
            "area_directory": area_slug(area),
            "area_role": area_role(area),
            "engineering_calibration": math.isclose(float(area), 8.6),
        }
        for area in areas
    ]
    _atomic_write_csv(
        tables / "area_index.csv",
        area_index_rows,
        list(area_index_rows[0].keys()),
    )
    fieldnames = list(rows[0].keys()) if rows else []
    if rows:
        _atomic_write_csv(tables / "feasibility_objective_sensitivity.csv", rows, fieldnames)
        _atomic_write_csv(tables / "paper_table_8_7_comparison.csv", rows, fieldnames)

        wide_rows: list[dict[str, Any]] = []
        for config in configs:
            wide: dict[str, Any] = {
                "case_instance": config.case_instance,
                "proximity_set": config.proximity_set,
                "additional_department_locks": config.additional_department_locks,
                "table83_additional_floor_spec_constraints": config.additional_department_locks,
                "paper_stage1_objective": config.paper_stage1_objective,
                "paper_stage2_objective": config.paper_stage2_objective,
            }
            for row in [item for item in rows if item["case_instance"] == config.case_instance]:
                prefix = f"area_{str(row['area_increase_pct']).replace('.', '_')}pct"
                wide[f"{prefix}_role"] = row["area_role"]
                wide[f"{prefix}_stage1_feasible"] = row["stage1_feasible"]
                wide[f"{prefix}_stage1_objective"] = row["stage1_objective"]
                wide[f"{prefix}_stage2_complete"] = row["stage2_feasible_complete"]
                wide[f"{prefix}_approach3_sequence_complete"] = row[
                    "stage2_requested_sequence_complete"
                ]
                wide[f"{prefix}_stage2_objective"] = row["stage2_objective"]
            wide_rows.append(wide)
        wide_fields: list[str] = []
        for row in wide_rows:
            for key in row:
                if key not in wide_fields:
                    wide_fields.append(key)
        _atomic_write_csv(tables / "objective_sensitivity_wide.csv", wide_rows, wide_fields)

    atomic_write_json(
        tables / "feasibility_objective_sensitivity.json",
        {"generated_at": timestamp(), "protocol": protocol, "rows": rows},
    )
    _write_markdown_summary(root / "comparison_to_paper.md", rows, protocol)
    return rows
