"""Create a focused, area-audited L24 before/after research figure."""
import json
import sys
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import Polygon as Patch
from shapely.geometry import Polygon
from shapely.ops import unary_union

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT.parent / "repro_fixed"))
from visualizations import layouts


def main():
    out = ROOT / "outputs/adjacency_review"
    out.mkdir(parents=True, exist_ok=True)
    solution = json.loads((ROOT / "outputs/solutions/F_M2_q10_rho10.json").read_text())
    poly = layouts._location_polygon(1, 24)
    centers = {int(f): c for f, c in solution["centers"].items()}
    assignments = [(f, solution["fractions"][f"{f}:24"], np.asarray(layouts._location_center(1, centers[f]))) for f in (3,37)]
    palette = {3:"#623fc0",37:"#2fb3b1"}
    fig, axes = plt.subplots(1,2,figsize=(12,4.2))
    audit = {}
    for ax, mode, title in zip(axes, ["legacy","compact"], ["Before: stacked strips + middle vacancy", "After: adjacent rooms + end vacancy"]):
        pieces = layouts._split_location_polygon(poly, assignments, floor_id=1,loc=24,cell_layout=mode)
        ax.add_patch(Patch(poly, facecolor="#f1f3f5",edgecolor="#333",lw=1.2))
        for f, geoms in pieces.items():
            for geom in geoms:
                for part in layouts._iter_polygon_geometries(geom):
                    ax.add_patch(Patch(np.asarray(part.exterior.coords),facecolor=palette[f],edgecolor="white",lw=1.5))
                pt=geom.representative_point()
                ax.text(pt.x, pt.y,f"F{f}",ha="center",va="center",fontsize=12,color="#111")
        base = Polygon(poly)
        merged = {f:unary_union(v) for f,v in pieces.items()}
        vacant = base.difference(unary_union(list(merged.values())))
        pt=vacant.representative_point()
        ax.text(pt.x,pt.y,"Unused",fontsize=9,ha="center",va="center",color="#555")
        ax.set_title(title,fontsize=13)
        ax.set_aspect("equal"); ax.autoscale_view(); ax.axis("off")
        audit[mode]={"fractions":{str(f):g.area/base.area for f,g in merged.items()},
                     "unused_fraction":vacant.area/base.area,
                     "department_shared_boundary":merged[3].boundary.intersection(merged[37].boundary).length,
                     "centroids":{str(f):[g.centroid.x,g.centroid.y] for f,g in merged.items()}}
    fig.suptitle("M2 / Floor 1 / L24: F37 + F3 (same solver allocation)", fontsize=15)
    fig.text(.5,.02,"F37 = 51.85%     F3 = 15.00%     Unallocated = 33.15%",ha="center",fontsize=11)
    fig.savefig(out/"L24_F37_F3_before_after.png",dpi=180,bbox_inches="tight")
    plt.close(fig)
    (out/"L24_geometry_audit.json").write_text(json.dumps(audit,indent=2),encoding="utf-8")
    print(json.dumps(audit,indent=2))


if __name__=="__main__":
    main()
