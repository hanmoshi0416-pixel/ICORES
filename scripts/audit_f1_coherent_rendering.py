"""Audit the continuity decisions requested for the final F1 occupancy figure."""
from __future__ import annotations
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REFERENCE = ROOT.parent / "repro_fixed"
sys.path.insert(0, str(REFERENCE))
from hammerfest.data import load_instance
from shapely.ops import unary_union
from visualizations.layouts import (
    _continuity_anchor_point, _location_polygon, _polygon_to_geom,
    _split_location_polygon,
)


def main():
    source = ROOT / "outputs/solutions/F_M2_q10_rho10.json"
    output = ROOT / "outputs/figures/F1_M0_vs_M2_final_coherent/F1_coherence_audit.json"
    payload = json.loads(source.read_text(encoding="utf-8"))
    centers = {int(k): int(v) for k, v in payload["centers"].items()}
    placements = {int(k): list(map(int, v)) for k, v in payload["placements"].items()}
    fractions = {tuple(map(int, k.split(":"))): float(v) for k, v in payload["fractions"].items()}
    inst = load_instance(neighbor_mode="paper_manual")
    report = {
        "source": str(source),
        "mode": "coherent occupancy schematic",
        "principle": "single occupant fills its assigned location; shared occupants split the full cell by normalized solver t ratios and continuity anchors",
        "scope": "rendering geometry only; direct-neighbor placement compliance is audited separately and old M2 is known to contain violations",
        "source_allocations_modified": False,
        "locations": {},
    }
    for floor, loc in [(4, 83), (4, 84), (5, 87), (3, 60), (3, 63), (3, 68)]:
        functions = [f for f, items in placements.items() if loc in items]
        assignments = []
        for f in functions:
            floor_locs = [i for i in placements[f] if inst.floor_of[i] == floor]
            assignments.append((f, fractions[(f, loc)], _continuity_anchor_point(
                inst, floor, f, loc, floor_locs, centers)))
        polygon = _location_polygon(floor, loc)
        base = _polygon_to_geom(polygon)
        split = _split_location_polygon(polygon, assignments, floor_id=floor, loc=loc, cell_layout="coherent")
        geometries = {f: unary_union(parts) for f, parts in split.items()}
        union = unary_union(list(geometries.values()))
        overlaps = sum(geometries[a].intersection(geometries[b]).area
                       for n, a in enumerate(geometries) for b in list(geometries)[n+1:])
        report["locations"][f"L{loc}"] = {
            "floor": floor,
            "coverage_ratio": union.area / base.area,
            "overlap_area": overlaps,
            "occupants": {
                f"F{f}": {
                    "center": f"L{centers[f]}",
                    "solver_fraction": fractions[(f, loc)],
                    "drawn_fraction": geometries[f].area / base.area,
                    "centroid": [geometries[f].centroid.x, geometries[f].centroid.y],
                    "direct_manual_neighbor_or_center": loc == centers[f] or loc in inst.neighbors[centers[f]],
                } for f in functions
            },
        }
    locations = report["locations"]
    checks = {
        "F41_center_cell_L84_filled": abs(locations["L84"]["occupants"]["F41"]["drawn_fraction"] - 1) < 1e-8,
        "F20_above_F53_in_L87": locations["L87"]["occupants"]["F20"]["centroid"][1] > locations["L87"]["occupants"]["F53"]["centroid"][1],
        "F49_left_cell_L60_filled": abs(locations["L60"]["occupants"]["F49"]["drawn_fraction"] - 1) < 1e-8,
        "F55_edge_cell_L68_filled": abs(locations["L68"]["occupants"]["F55"]["drawn_fraction"] - 1) < 1e-8,
        "selected_cells_fully_partitioned": all(abs(item["coverage_ratio"] - 1) < 1e-8 for item in locations.values()),
        "selected_cells_do_not_overlap": all(item["overlap_area"] < 1e-8 for item in locations.values()),
    }
    report["rendering_checks"] = checks
    report["rendering_valid"] = all(checks.values())
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"output": str(output), "rendering_checks": checks, "rendering_valid": report["rendering_valid"]}, ensure_ascii=False, indent=2))
    if not report["rendering_valid"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
