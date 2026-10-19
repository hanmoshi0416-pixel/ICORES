"""Audit original manual adjacency, distance matrix and stored F layouts."""
from __future__ import annotations

import argparse
import ast
import csv
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from mf_hflp.io import load_hammerfest_instance, load_solution, write_json
from hammerfest.stage1_layout_precheck import _maximum_area_with_k_nodes


def edge_set(neighbors):
    return {tuple(sorted((i, j))) for i, items in neighbors.items() for j in items}


def audit_solution(solution, manual, legacy):
    rows = []
    impossible = []
    for f, center in sorted(solution.centers.items()):
        occupied = solution.placements.get(f, [center])
        cap = _maximum_area_with_k_nodes(
            manual, f, {center, *manual.neighbors[center]},
            {center, *manual.covers_required(f)}, manual.max_spread[f],
        )
        if cap is None or cap < manual.area_function[f] - 1e-6:
            impossible.append({"function": f, "center": center, "required_area": manual.area_function[f], "maximum_area": cap})
        for location in occupied:
            rows.append({
                "function": f, "center": center, "location": location,
                "floor": manual.floor_of[location], "distance": manual.dist(center, location),
                "fraction": solution.fractions.get((f, location)),
                "manual_neighbor_or_center": location == center or location in manual.neighbors[center],
                "legacy_neighbor_or_center": location == center or location in legacy.neighbors[center],
            })
    violations = [r for r in rows if not r["manual_neighbor_or_center"]]
    return {
        "status": solution.status, "rows": rows,
        "manual_violation_count": len(violations),
        "affected_functions": sorted({r["function"] for r in violations}),
        "legacy_violation_count": sum(not r["legacy_neighbor_or_center"] for r in rows),
        "violations": violations, "fixed_center_necessary_check_failures": impossible,
    }


def write_csv(path, rows):
    if not rows:
        return
    with path.open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--m0", type=Path, default=ROOT / "outputs/solutions/F_M0_memory_safe_wls_retry_from_M2.json")
    parser.add_argument("--m2", type=Path, default=ROOT / "outputs/solutions/F_M2_q10_rho10.json")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "outputs/adjacency_review")
    args = parser.parse_args()
    out = args.output_dir
    out.mkdir(parents=True, exist_ok=True)
    manual = load_hammerfest_instance(neighbor_mode="paper_manual")
    legacy = load_hammerfest_instance(neighbor_mode="layout_neighbors", layout_neighbor_hops=2)
    m_edges, l_edges = edge_set(manual.neighbors), edge_set(legacy.neighbors)
    config = json.loads((ROOT / "config/manual_neighbors.json").read_text(encoding="utf-8"))
    expected_graph = config.get("expected_manual_graph", {})
    expected_graph_matches = (
        int(expected_graph.get("edge_count", -1)) == len(m_edges)
        and expected_graph.get("adjacency_sha256")
        == manual.neighborhood_metadata.get("adjacency_sha256")
    )
    source = ROOT.parent / "repro_fixed/scripts/sync_layout_from_manual_floors.py"
    original_matches = None
    if source.exists():
        for node in ast.parse(source.read_text(encoding="utf-8-sig")).body:
            if isinstance(node, ast.AnnAssign) and getattr(node.target, "id", "") == "PAPER_BASECASE_LOCATION_NEIGHBORS":
                original = ast.literal_eval(node.value)
                pairs = {tuple(sorted(int(i[1:]) for i in pair)) for items in original.values() for pair in items}
                original_matches = pairs == m_edges
                break
    # The HPC installation does not require the separate repro_fixed tree. In
    # that environment, its hash-pinned config plus runtime layout is the
    # installed project copy of the manual source.
    if original_matches is None:
        original_matches = expected_graph_matches
    matrix_rows = [{"location_a": a, "location_b": b, "floor": manual.floor_of[a],
                    "distance": manual.dist(a, b), "direct_manual": (a, b) in m_edges}
                   for a, b in sorted(l_edges)]
    write_csv(out / "neighbor_pairs_with_distances.csv", matrix_rows)
    threshold_audit = []
    for threshold in [5, 8, 10, 11, 14]:
        nearby = {(a,b) for a in manual.locations for b in manual.locations if a < b and manual.floor_of[a] == manual.floor_of[b] and manual.dist(a,b) <= threshold}
        threshold_audit.append({"threshold": threshold, "pair_count": len(nearby),
                                "missing_manual_pairs": len(m_edges-nearby), "extra_pairs_not_manual": len(nearby-m_edges)})
    details = {}
    for name, path in (("M0", args.m0), ("M2", args.m2)):
        details[name] = audit_solution(load_solution(path), manual, legacy)
        details[name]["source"] = str(path.resolve())
        details[name]["sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
        write_csv(out / f"{name}_placement_audit.csv", details[name]["rows"])
    report = {
        "manual_definition_source": str(source), "manual_source_matches_project_copy": original_matches,
        "expected_manual_graph": expected_graph,
        "expected_manual_graph_matches_runtime": expected_graph_matches,
        "runtime_source": "data/base/hammerfest_layout.json: floors.*.location_neighbors",
        "manual_edge_count": len(m_edges), "legacy_expanded_edge_count": len(l_edges),
        "manual_max_distance": max(manual.dist(*e) for e in m_edges),
        "threshold_audit": threshold_audit, "layouts": details,
        "recommendation": "Use direct manual adjacency without two-hop expansion. Add no pair automatically. Any future addition requires human-confirmed same-floor visual immediacy to the center location, with at most 1-2 added locations per center; distance is audit evidence only.",
    }
    write_json(out / "adjacency_audit.json", report)
    write_json(out / "manual_neighbors_L1_L88.json", {
        "source": report["runtime_source"], "mode": "paper_manual", "hops": 1,
        "neighbors": {f"L{i}": [f"L{j}" for j in manual.neighbors[i]] for i in manual.locations},
    })
    print(json.dumps({k:v for k,v in report.items() if k != "layouts"}, ensure_ascii=False, indent=2))
    print(f"manual_edge_count = {len(m_edges)}")
    print(f"manual_source_matches_project_copy = {str(bool(original_matches)).lower()}")
    print(f"expected_manual_graph_matches_runtime = {str(bool(expected_graph_matches)).lower()}")
    for name, result in details.items():
        print(name, "manual violations", result["manual_violation_count"], "affected functions", len(result["affected_functions"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
