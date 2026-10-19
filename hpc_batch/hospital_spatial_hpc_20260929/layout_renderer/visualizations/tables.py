"""
Table generators for the Hammerfest reproduction scripts.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
import csv
import json
import math
from pathlib import Path
from typing import Any

from hammerfest.data import Instance


def table_8_2(inst: Instance, outpath: str | Path) -> str:
    rows = [["Function ID", "Name", "Area (m^2)", "Max spread"]]
    function_list = getattr(inst, "_function_list", None)
    if function_list is None:
        bundle_path = Path(__file__).resolve().parent.parent / "data" / "hammerfest_case_bundle.json"
        with open(bundle_path, encoding="utf-8") as f:
            function_list = json.load(f)["functions"]
    for f in function_list:
        rows.append([f["id"], f["name"], f["area_m2"], f["max_spread"]])
    _write_csv(outpath, rows)
    return str(outpath)


def table_8_3(inst: Instance, outpath: str | Path) -> str:
    rows = [["Lock type", "Where", "Functions"]]
    locks = inst.locks
    rows.append(["Windows", "window locations", _fmt(locks.get("locked_to_windows", []))])
    for e, fns in locks.get("locked_to_floor", {}).items():
        rows.append(["Locked to floor", f"Floor {e}", _fmt(fns)])
    for key, fns in locks.get("not_in_floors", {}).items():
        rows.append(["Not in floors", f"Floors {key}", _fmt(fns)])
    for loc, fns in locks.get("center_in_location", {}).items():
        rows.append(["Center in location", f"L{loc}", _fmt(fns)])
    for loc, fns in locks.get("covers_location", {}).items():
        rows.append(["Covers location", f"L{loc}", _fmt(fns)])
    for (f, g) in inst.same_floor_pairs():
        rows.append(["Same-floor pair", f"{f} & {g}", ""])
    _write_csv(outpath, rows)
    return str(outpath)


def table_8_4_or_B(
    inst: Instance,
    assignment: dict[int, int],
    outpath: str | Path,
    label: str = "8.4",
) -> str:
    rows = [["Floor", "Function ID", "Function name"]]
    function_list = getattr(inst, "_function_list", None)
    if function_list is None:
        bundle_path = Path(__file__).resolve().parent.parent / "data" / "hammerfest_case_bundle.json"
        with open(bundle_path, encoding="utf-8") as f:
            function_list = json.load(f)["functions"]
    names = {f["id"]: f["name"] for f in function_list}
    for e in sorted(inst.floors):
        for f in sorted(fn for fn, ee in assignment.items() if ee == e):
            rows.append([e, f, names.get(f, f"Fn {f}")])
    _write_csv(outpath, rows)
    return str(outpath)


def table_8_5(
    approach_results: Any,
    outpath: str | Path,
) -> str:
    """Write either the legacy four-column table or the rich paper view.

    Backwards compatibility is retained for ``{approach_id: (description,
    objective, runtime)}``.  New callers may pass the comparison result returned
    by ``hammerfest.table85.run_table_8_5_comparison`` or its ``paper_view``
    record list.
    """

    if isinstance(approach_results, Mapping) and "paper_view" in approach_results:
        return table_8_5_paper_view(approach_results["paper_view"], outpath)

    if _is_record_sequence(approach_results):
        return table_8_5_paper_view(approach_results, outpath)

    if not isinstance(approach_results, Mapping):
        raise TypeError(
            "table_8_5 expects a legacy approach mapping, paper-view records, "
            "or a comparison result containing 'paper_view'"
        )

    rows = [["#", "Approach", "Objective value", "Total runtime (s)"]]
    for aid in sorted(approach_results):
        value = approach_results[aid]
        if not isinstance(value, (tuple, list)) or len(value) != 3:
            raise TypeError(
                "legacy table_8_5 values must be "
                "(description, objective, total_runtime) triples"
            )
        desc, obj, rt = value
        rows.append([aid, desc, _fmt_number(obj, digits=0), _fmt_number(rt, digits=1)])
    _write_csv(outpath, rows, encoding="utf-8-sig")
    return str(outpath)


TABLE_8_5_RUN_FIELDS = [
    "approach",
    "section",
    "description",
    "status",
    "complete",
    "incumbent",
    "has_incumbent",
    "execution_success",
    "feasible_complete",
    "success",
    "objective_kind",
    "objective_value",
    "best_bound",
    "mip_gap",
    "gap_pct",
    "stage1_runtime_s",
    "solver_runtime_sum_s",
    "wall_runtime_s",
    "driver_wall_runtime_s",
    "paper_stage2_runtime_s",
    "paper_total_runtime_s",
    "backend",
    "time_limit_s",
    "final_assignment",
    "final_assignment_diff_count",
    "final_assignment_diff_functions",
    "final_assignment_diff_detail",
    "published_raw_objective_kind",
    "published_raw_objective_value",
    "published_raw_total_runtime_s",
    "published_raw_gap_pct",
    "error",
    "not_equivalent_note",
]


TABLE_8_5_STEP_FIELDS = [
    "approach",
    "step_index",
    "phase",
    "label",
    "floors",
    "runtime_s",
    "wall_runtime_s",
    "cumulative_solver_runtime_s",
    "cumulative_wall_runtime_s",
    "cumulative_paper_total_runtime_s",
    "status",
    "incumbent",
    "has_incumbent",
    "centers_count",
    "objective_after_step",
    "best_bound",
    "mip_gap",
    "gap_pct",
    "log_path",
    "incumbent_validation_errors",
    "backend",
    "time_limit_s",
]


TABLE_8_5_PAPER_VIEW_FIELDS = [
    "row_order",
    "approach",
    "section",
    "description",
    "row_kind",
    "checkpoint",
    "rerun_floor",
    "is_final",
    "status",
    "complete",
    "incumbent",
    "has_incumbent",
    "objective_kind",
    "objective_value",
    "best_bound",
    "mip_gap",
    "gap_pct",
    "floor_1_runtime_s",
    "floor_1_status",
    "floor_1_gap_pct",
    "floor_2_runtime_s",
    "floor_2_status",
    "floor_2_gap_pct",
    "floor_3_runtime_s",
    "floor_3_status",
    "floor_3_gap_pct",
    "floor_4_runtime_s",
    "floor_4_status",
    "floor_4_gap_pct",
    "floor_5_runtime_s",
    "floor_5_status",
    "floor_5_gap_pct",
    "joint_floors",
    "joint_runtime_s",
    "joint_status",
    "joint_gap_pct",
    "stage1_runtime_s",
    "paper_stage2_runtime_s",
    "paper_total_runtime_s",
    "wall_runtime_s",
    "runtime_policy",
    "published_raw_objective_kind",
    "published_raw_objective_value",
    "published_raw_total_runtime_s",
    "published_raw_gap_pct",
    "error",
    "not_equivalent_note",
]


def table_8_5_runs(records: Sequence[Mapping[str, Any]], outpath: str | Path) -> str:
    """Write one normalized final row per approach using an Excel-friendly BOM."""

    _write_record_csv(outpath, records, TABLE_8_5_RUN_FIELDS)
    return str(outpath)


def table_8_5_steps(records: Sequence[Mapping[str, Any]], outpath: str | Path) -> str:
    """Write one row per solver call, including joint and rerun calls."""

    _write_record_csv(outpath, records, TABLE_8_5_STEP_FIELDS)
    return str(outpath)


def table_8_5_paper_view(
    records: Sequence[Mapping[str, Any]],
    outpath: str | Path,
) -> str:
    """Write the paper-shaped view, including all Approach 3 checkpoints."""

    _write_record_csv(outpath, records, TABLE_8_5_PAPER_VIEW_FIELDS)
    return str(outpath)


def table_8_7(instance_results: dict[str, tuple[float | None, float | None]], outpath: str | Path) -> str:
    rows = [["Case Instance", "Stage 1 objective", "Stage 2 objective"]]
    for label, (s1, s2) in instance_results.items():
        rows.append([label, _fmt_number(s1, digits=0), _fmt_number(s2, digits=0)])
    _write_csv(outpath, rows)
    return str(outpath)


def table_8_8(cross_eval: dict[str, dict[int, float]], outpath: str | Path) -> str:
    prox_ids = sorted({p for d in cross_eval.values() for p in d})
    rows = [["Case Instance"] + [f"Proximity set {p}" for p in prox_ids]]
    for label, scores in cross_eval.items():
        rows.append([label] + [_fmt_number(scores.get(p), digits=0) for p in prox_ids])
    _write_csv(outpath, rows)
    return str(outpath)


def table_8_9(instance_avg_dist: dict[str, dict[int, tuple[float, int]]], outpath: str | Path) -> str:
    all_p = sorted({p for d in instance_avg_dist.values() for p in d})
    rows = [["Instance"] + [f"P={p} (n)" for p in all_p]]

    count_profiles = {
        label: tuple(data.get(p, (0, 0))[1] for p in all_p)
        for label, data in instance_avg_dist.items()
    }
    shared_counts = len(set(count_profiles.values())) <= 1
    if shared_counts and count_profiles:
        first_counts = next(iter(count_profiles.values()))
        rows.append(["# of relations"] + [str(count) for count in first_counts])

    for label, data in instance_avg_dist.items():
        if not shared_counts:
            rows.append(
                [f"# of relations ({label})"]
                + [str(data.get(p, (0, 0))[1]) for p in all_p]
            )
        row = [label]
        for p in all_p:
            if p in data and data[p][1] > 0:
                row.append(_fmt_number(data[p][0], digits=1))
            else:
                row.append("NA")
        rows.append(row)
    _write_csv(outpath, rows)
    return str(outpath)


def table_C_centers(centers: dict[int, int], inst: Instance, outpath: str | Path, label: str = "C.1") -> str:
    rows = [["Floor", "Function", "Center location"]]
    by_floor = {e: [] for e in inst.floors}
    for f, loc in centers.items():
        e = inst.floor_of.get(loc)
        if e is not None:
            by_floor[e].append((f, loc))
    for e in sorted(by_floor):
        for f, loc in sorted(by_floor[e]):
            rows.append([e, f, f"L{loc}"])
    _write_csv(outpath, rows)
    return str(outpath)


def _fmt(values) -> str:
    return ",".join(str(x) for x in values)


def _fmt_number(value, *, digits: int) -> str:
    if value is None:
        return "NA"
    if isinstance(value, float) and (math.isnan(value) or math.isinf(value)):
        return "NA"
    return f"{value:.{digits}f}"


def _is_record_sequence(value: Any) -> bool:
    return (
        isinstance(value, Sequence)
        and not isinstance(value, (str, bytes, bytearray))
        and all(isinstance(record, Mapping) for record in value)
    )


def _csv_cell(value: Any) -> Any:
    if value is None:
        return ""
    if isinstance(value, float) and (math.isnan(value) or math.isinf(value)):
        return ""
    if isinstance(value, (Mapping, list, tuple, set)):
        serializable = sorted(value) if isinstance(value, set) else value
        return json.dumps(serializable, ensure_ascii=False, separators=(",", ":"))
    if isinstance(value, Path):
        return str(value)
    return value


def _write_record_csv(
    outpath: str | Path,
    records: Sequence[Mapping[str, Any]],
    preferred_fields: Sequence[str],
) -> None:
    normalized = list(records)
    if any(not isinstance(record, Mapping) for record in normalized):
        raise TypeError("Table 8.5 records must be mappings")

    fieldnames = list(preferred_fields)
    for record in normalized:
        for key in record:
            key_text = str(key)
            if key_text not in fieldnames:
                fieldnames.append(key_text)

    with open(outpath, "w", newline="", encoding="utf-8-sig") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        for record in normalized:
            writer.writerow({str(key): _csv_cell(value) for key, value in record.items()})


def _write_csv(outpath, rows, *, encoding: str = "utf-8") -> None:
    with open(outpath, "w", newline="", encoding=encoding) as fh:
        writer = csv.writer(fh)
        for row in rows:
            writer.writerow(row)
