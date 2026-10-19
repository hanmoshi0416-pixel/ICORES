"""Verify that every occupant of every shared location reaches its corridor wall."""
from __future__ import annotations
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REFERENCE = ROOT.parent / "repro_fixed"
sys.path.insert(0, str(REFERENCE))
from hammerfest.data import load_instance
from shapely.geometry import LineString
from shapely.ops import unary_union
from visualizations.layouts import (
    _continuity_anchor_point, _corridor_frontage, _location_polygon,
    _polygon_to_geom, _split_location_polygon,
)


def read_solution(path):
    payload=json.loads(path.read_text(encoding="utf-8"))
    return (
        {int(k):int(v) for k,v in payload["centers"].items()},
        {int(k):list(map(int,v)) for k,v in payload["placements"].items()},
        {tuple(map(int,k.split(":"))):float(v) for k,v in payload["fractions"].items()},
    )


def audit_layout(path, inst):
    centers, placements, fractions=read_solution(path)
    by_location={i:[] for i in inst.locations}
    for function, locations in placements.items():
        for location in locations:
            by_location[location].append(function)
    records=[]
    for location, functions in sorted(by_location.items()):
        if len(functions)<2:
            continue
        floor=inst.floor_of[location]
        polygon=_location_polygon(floor,location)
        base=_polygon_to_geom(polygon)
        assignments=[]
        for function in functions:
            floor_locs=[i for i in placements[function] if inst.floor_of[i]==floor]
            assignments.append((function,fractions[(function,location)],_continuity_anchor_point(
                inst,floor,function,location,floor_locs,centers)))
        solver_total=sum(float(share) for _function,share,_anchor in assignments)
        split=_split_location_polygon(
            polygon,assignments,floor_id=floor,loc=location,cell_layout="corridor_frontage")
        geoms={function:unary_union(parts) for function,parts in split.items()}
        frontage=_corridor_frontage(floor,location,polygon)
        if frontage is None:
            records.append({"location":f"L{location}","floor":floor,"error":"no corridor frontage"})
            continue
        # L26 is the floor-1 central hub. It is surrounded by circulation on
        # its sloping sides, so horizontal room bands are audited against the
        # complete perimeter rather than only the modeled center cross-line.
        multi_sided_perimeter = floor == 1 and location == 26
        wall=base.boundary if multi_sided_perimeter else LineString(frontage["edge"])
        effective_frontage_length=float(base.length if multi_sided_perimeter else frontage["length"])
        occupied=unary_union(list(geoms.values()))
        overlaps=sum(geoms[a].intersection(geoms[b]).area
                     for index,a in enumerate(functions) for b in functions[index+1:])
        occupant_records={}
        probe_width=max(effective_frontage_length*1e-6,1e-7)
        frontage_probe=wall.buffer(probe_width,cap_style=2)
        for function in functions:
            geom=geoms[function]
            normalized_solver_fraction=fractions[(function,location)]/solver_total
            # Direct line intersections are numerically unstable when a cut
            # endpoint is interpolated on a sloping wall. The one-sided room
            # area inside a very thin wall buffer converges to frontage length.
            divisor=(
                2*probe_width
                if frontage.get("kind")=="interior_corridor_centerline" and not multi_sided_perimeter
                else probe_width
            )
            front=float(geom.intersection(frontage_probe).area/divisor)
            drawn_fraction=float(geom.area/base.area)
            frontage_share=front/effective_frontage_length
            minimum_frontage_share=max(0.02,min(0.10,0.25*normalized_solver_fraction))
            occupant_records[f"F{function}"]={
                "solver_fraction":fractions[(function,location)],
                "normalized_solver_fraction":normalized_solver_fraction,
                "drawn_fraction":drawn_fraction,
                "area_fraction_error":abs(drawn_fraction-normalized_solver_fraction),
                "frontage_length":front,
                "frontage_share":frontage_share,
                "minimum_frontage_share":minimum_frontage_share,
                "fragment_count":len(getattr(geom,"geoms",[geom])),
                "center":f"L{centers[function]}",
                "direct_manual_neighbor_or_center":location==centers[function] or location in inst.neighbors[centers[function]],
            }
        records.append({
            "location":f"L{location}","floor":floor,
            "corridor_ids":frontage["corridor_ids"],
            "frontage_kind":frontage.get("kind","boundary_wall"),
            "frontage_measurement":"full_perimeter" if multi_sided_perimeter else "linked_corridor_edge",
            "frontage_edge":frontage["edge"].tolist(),
            "frontage_length":effective_frontage_length,
            "coverage_ratio":float(occupied.area/base.area),
            "overlap_area":float(overlaps),
            "occupants":occupant_records,
        })
    failures=[]
    for row in records:
        if "error" in row:
            failures.append({"location":row["location"],"reason":row["error"]})
            continue
        if abs(row["coverage_ratio"]-1)>1e-7 or row["overlap_area"]>1e-7:
            failures.append({"location":row["location"],"reason":"coverage or overlap"})
        for function,item in row["occupants"].items():
            if item["area_fraction_error"]>1e-7:
                failures.append({"location":row["location"],"function":function,
                                 "reason":"drawn area does not preserve normalized solver fraction",
                                 "error":item["area_fraction_error"]})
            if item["frontage_share"]+1e-7<item["minimum_frontage_share"]:
                failures.append({"location":row["location"],"function":function,
                                 "reason":"corridor frontage is an impractically thin sliver",
                                 "frontage_share":item["frontage_share"],
                                 "required":item["minimum_frontage_share"]})
            if item["fragment_count"]!=1:
                failures.append({"location":row["location"],"function":function,"reason":"fragmented geometry"})
    return {"source":str(path),"shared_location_count":len(records),"records":records,"failures":failures,"valid":not failures}


def main():
    from render_f1_chapter8_comparison import _discover_solution_pair

    parser=argparse.ArgumentParser()
    parser.add_argument("--m0",type=Path)
    parser.add_argument("--m2",type=Path)
    parser.add_argument("--solution-dir",type=Path)
    parser.add_argument("--output",type=Path,default=ROOT/"outputs/figures/F1_M0_vs_M2_manual_v5_154edges/F1_corridor_frontage_audit.json")
    args=parser.parse_args()
    if args.solution_dir is not None and (args.m0 is not None or args.m2 is not None):
        raise ValueError("--solution-dir cannot be combined with --m0 or --m2")
    if args.m0 is not None or args.m2 is not None:
        selected={}
        if args.m0 is not None:
            selected["M0"]=args.m0.resolve()
        if args.m2 is not None:
            selected["M2"]=args.m2.resolve()
    else:
        selected=_discover_solution_pair(ROOT,args.solution_dir)
    inst=load_instance(neighbor_mode="paper_manual")
    report={
        "definition":"Every shared-location room must be a single connected polygon, preserve its normalized solver area fraction, and own practical frontage on the wall edge nearest its linked corridor node.",
        "frontage_quality_rule":"frontage_share >= max(2%, min(10%, 25% of normalized area share))",
        "frontage_source":"data/layout.json location_corridor_links",
        "source_centers_modified_by_audit":False,
        "layouts":{label:audit_layout(path,inst) for label,path in selected.items()},
    }
    report["valid"]=all(item["valid"] for item in report["layouts"].values())
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    summary={"output":str(args.output),"valid":report["valid"],
             "failures":{k:v["failures"] for k,v in report["layouts"].items()}}
    summary.update({f"{label}_shared":item["shared_location_count"]
                    for label,item in report["layouts"].items()})
    print(json.dumps(summary,ensure_ascii=False,indent=2))
    if not report["valid"]:
        raise SystemExit(1)


if __name__=="__main__":
    main()
