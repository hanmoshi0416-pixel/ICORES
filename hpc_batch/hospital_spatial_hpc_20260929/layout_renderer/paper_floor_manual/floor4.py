from __future__ import annotations

from copy import deepcopy
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.patches import Polygon


CANONICAL_GEOMETRY = {
    "regions": {
        "struct_upper_left_band": {
            "points": [[40.7131, 81.8187], [44.6421, 81.8187], [44.6421, 70.4545], [41.9646, 70.4545], [29.4637, 42.0467], [24.9993, 42.0467], [23.7498, 43.1826]],
            "edgecolor": "gray",
            "linewidth": 1.0,
            "facecolor": "lightcyan",
            "alpha": 0.25,
        },
        "struct_upper_right_band": {
            "points": [[44.6421, 81.8187], [48.2140, 81.8187], [65.5364, 43.1826], [64.2849, 42.0467], [59.8204, 42.0467], [47.3216, 70.4545], [44.6421, 70.4545]],
            "edgecolor": "gray",
            "linewidth": 1.0,
            "facecolor": "lightcyan",
            "alpha": 0.25,
        },
        "outer_bottom_left_cap": {
            "points": [[3.5715, 0.0003], [44.6421, 0.0003], [44.6421, 4.5465], [4.4640, 4.5465], [3.5715, 2.7264]],
            "edgecolor": "blue",
            "linewidth": 1.2,
            "facecolor": "lightcyan",
            "alpha": 0.25,
        },
        "outer_lower_left_wing": {
            "points": [[-0.0004, 6.8183], [3.5715, 4.5465], [20.1778, 40.9082], [15.7134, 40.9082]],
            "edgecolor": "purple",
            "linewidth": 1.0,
            "facecolor": "lightcyan",
            "alpha": 0.25,
        },
        "struct_lower_left_band": {
            "points": [[38.0357, 6.8183], [44.6421, 6.8183], [44.6421, 11.3645], [41.9646, 11.3645], [29.4637, 39.7723], [24.9993, 39.7723], [23.7498, 38.6364]],
            "edgecolor": "gray",
            "linewidth": 1.0,
            "facecolor": "lightcyan",
            "alpha": 0.25,
        },
        "location_region_L76": {
            "points": [[6.2490, 6.8183], [18.7499, 6.8183], [12.5004, 20.4542]],
            "edgecolor": "#ff8c00",
            "linewidth": 1.0,
            "facecolor": "lightcyan",
            "alpha": 0.25,
        },
        "location_region_L77": {
            "points": [[12.5004, 20.4542], [14.4639, 15.9080], [20.5348, 28.4081], [25.8918, 28.4081], [21.4294, 38.6364]],
            "edgecolor": "blue",
            "linewidth": 1.0,
            "facecolor": "lightcyan",
            "alpha": 0.25,
        },
        "location_region_L78": {
            "points": [[18.7499, 6.8183], [35.7132, 6.8183], [31.2507, 17.0466], [28.5713, 11.3645], [16.7864, 11.3645]],
            "edgecolor": "#00dd00",
            "linewidth": 1.0,
            "facecolor": "lightcyan",
            "alpha": 0.25,
        },
        "outer_bottom_right_cap": {
            "points": [[44.6421, 0.0003], [85.7146, 0.0003], [85.7146, 2.7264], [84.8201, 4.5465], [44.6421, 4.5465]],
            "edgecolor": "blue",
            "linewidth": 1.2,
            "facecolor": "lightcyan",
            "alpha": 0.25,
        },
        "outer_lower_right_wing": {
            "points": [[89.2846, 6.8183], [85.7146, 4.5465], [69.6418, 40.9082], [74.1062, 40.9082]],
            "edgecolor": "purple",
            "linewidth": 1.0,
            "facecolor": "lightcyan",
            "alpha": 0.25,
        },
        "struct_lower_right_band": {
            "points": [[44.6421, 6.8183], [51.2505, 6.8183], [65.5364, 38.6364], [64.2849, 39.7723], [59.8204, 39.7723], [47.3216, 11.3645], [44.6421, 11.3645]],
            "edgecolor": "gray",
            "linewidth": 1.0,
            "facecolor": "lightcyan",
            "alpha": 0.25,
        },
        "location_region_L82": {
            "points": [[70.5363, 6.8183], [83.0352, 6.8183], [76.7857, 20.4542]],
            "edgecolor": "#ff8c00",
            "linewidth": 1.0,
            "facecolor": "lightcyan",
            "alpha": 0.25,
        },
        "location_region_L83": {
            "points": [[76.7857, 20.4542], [67.8568, 38.6364], [63.3924, 28.4081], [68.7493, 28.4081], [74.8202, 15.9080]],
            "edgecolor": "blue",
            "linewidth": 1.0,
            "facecolor": "lightcyan",
            "alpha": 0.25,
        },
        "location_region_L84": {
            "points": [[53.5710, 6.8183], [70.5363, 6.8183], [72.4998, 11.3645], [60.7149, 11.3645], [58.0354, 17.0466]],
            "edgecolor": "#00dd00",
            "linewidth": 1.0,
            "facecolor": "lightcyan",
            "alpha": 0.25,
        },
        "outdoor_boundary_left": {
            "points": [[3.5715, 81.8187], [40.7131, 81.8187], [23.0358, 40.9082], [15.7134, 40.9082], [-0.0004, 75.0007]],
            "edgecolor": "gray",
            "linewidth": 0.8,
            "linestyle": "--",
            "facecolor": "none",
            "alpha": 1.0,
        },
        "outdoor_boundary_right": {
            "points": [[48.2140, 81.8187], [85.7146, 81.8187], [89.2846, 75.0007], [74.1062, 40.9082], [66.7858, 40.9082]],
            "edgecolor": "gray",
            "linewidth": 0.8,
            "linestyle": "--",
            "facecolor": "none",
            "alpha": 1.0,
        },
    },
    "corridor_segments": {
        "elevator_link_left": [[26.7863, 44.3185], [26.7863, 40.9095], [26.7863, 37.5005]],
        "elevator_link_right": [[62.4999, 44.3185], [62.4999, 40.9095], [62.4999, 37.5005]],
        "corridor_bottom_outer": [[36.9647, 5.6824], [4.8210, 5.6824], [84.2846, 5.6824], [67.8568, 40.9082], [52.3215, 5.6824]],
        "corridor_bottom_left_edge": [[67.8568, 40.9082], [21.4294, 40.9082], [4.8210, 5.6824]],
        "corridor_bottom_left_inner": [[21.4294, 40.9082], [36.9647, 5.6824]],
        "corridor_center_hex": [[30.3562, 40.9082], [42.8571, 12.5004], [46.4291, 12.5004], [58.9279, 40.9082], [46.4291, 69.3186], [42.8571, 69.3186], [30.3562, 40.9082]],
        "link_L71": [[32.6785, 56.47825],[36.2495, 54.5459]],
        "link_L72": [[56.6075, 56.47825], [53.0365, 54.5459]],
        "link_L73": [[24.9993, 5.6824], [24.9993, 2.2721]],
        "link_L74": [[13.0359, 23.4102], [10.7134, 25.0004]],
        "link_L75": [[29.1075, 23.4093],[32.6785, 25.34165],[36.2495, 27.274]],
        "link_L76": [[4.8210, 5.6824], [11.6080, 11.3645]],
        "link_L77": [[21.4294, 40.9082], [19.6423, 29.5466]],
        "link_L78": [[36.9647, 5.6824], [28.5713, 9.0901]],
        "link_L79": [[66.0719, 5.6824], [66.0719, 2.2721]],
        "link_L80": [[76.2502, 23.4102], [78.5707, 25.0004]],
        "link_L81": [[60.1785, 23.4093],[56.6075, 25.34165], [53.0365, 27.274]],
        "link_L82": [[84.2846, 5.6824], [77.6782, 11.3645]],
        "link_L83": [[67.8568, 40.9082], [69.6418, 29.5466]],
        "link_L84": [[52.3215, 5.6824], [60.7149, 9.0901]],
    },
    "location_nodes": {
        "L71": [32.6785, 56.47825],
        "L72": [56.6075, 56.47825],
        "L73": [24.9993, 2.2721],
        "L74": [10.7134, 25.0004],
        "L75": [32.6785, 25.34165],
        "L76": [11.6080, 11.3645],
        "L77": [19.6423, 29.5466],
        "L78": [28.5713, 9.0901],
        "L79": [66.0719, 2.2721],
        "L80": [78.5707, 25.0004],
        "L81": [56.6075, 25.34165],
        "L82": [77.6782, 11.3645],
        "L83": [69.6418, 29.5466],
        "L84": [60.7149, 9.0901],
    },
    "elevators": {
        "E1": [26.7863, 44.3185],
        "E2": [26.7863, 37.5005],
        "E3": [62.4999, 44.3185],
        "E4": [62.4999, 37.5005],
    },
    "labels": {
        "L71": [34.9038, 61.0853],
        "L72": [53.8123, 61.0853],
        "L73": [21.2477, 1.8134],
        "L74": [7.9417, 20.0852],
        "L75": [34.9038, 20.0852],
        "L76": [14.2445, 8.4982],
        "L77": [21.2477, 30.3352],
        "L78": [23.3486, 8.4982],
        "L79": [69.5693, 1.8134],
        "L80": [80.4242, 20.0852],
        "L81": [53.8123, 20.0852],
        "L82": [74.8217, 8.4982],
        "L83": [67.8186, 30.3352],
        "L84": [64.3170, 8.4982],
        "E1": [28.4259, 45.9331],
        "E2": [28.4259, 34.7918],
        "E3": [60.6403, 45.9331],
        "E4": [60.6403, 34.7918],
    },
    "annotations": {
        "outdoor_area_text": {
            "xy": [21.4227, 72.2267],
            "text": "Outdoor Area",
            "fontsize": 10,
            "rotation": 0,
            "ha": "center",
            "va": "center",
        }
    },
}


def canonical_geometry_definition() -> dict:
    return deepcopy(CANONICAL_GEOMETRY)


def floor_specific_masking(geometry: dict) -> dict:
    return {
        "region_ids": list(geometry["regions"].keys()),
        "corridor_ids": list(geometry["corridor_segments"].keys()),
        "location_ids": list(geometry["location_nodes"].keys()),
        "elevator_ids": list(geometry["elevators"].keys()),
        "label_ids": list(geometry["labels"].keys()),
        "annotation_ids": list(geometry["annotations"].keys()),
    }


def _collect_corridor_nodes(geometry: dict, mask: dict) -> list[list[float]]:
    excluded = {
        tuple(round(v, 4) for v in xy)
        for group in ("location_nodes", "elevators")
        for key, xy in geometry[group].items()
        if key in mask["location_ids"] or key in mask["elevator_ids"]
    }

    points = set()
    for segment_id in mask["corridor_ids"]:
        for x, y in geometry["corridor_segments"][segment_id]:
            pt = (round(x, 4), round(y, 4))
            if pt not in excluded:
                points.add(pt)

    return [[x, y] for x, y in sorted(points, key=lambda item: (-item[1], item[0]))]


def draw_boundary(ax, geometry: dict, mask: dict) -> None:
    for region_id in mask["region_ids"]:
        region = geometry["regions"][region_id]
        patch = Polygon(
            region["points"],
            closed=True,
            facecolor=region.get("facecolor", "none"),
            edgecolor=region["edgecolor"],
            linewidth=region["linewidth"],
            alpha=region.get("alpha", 1.0),
            linestyle=region.get("linestyle", "solid"),
            joinstyle="miter",
            zorder=1,
        )
        ax.add_patch(patch)


def draw_corridors(ax, geometry: dict, mask: dict) -> None:
    for segment_id in mask["corridor_ids"]:
        pts = geometry["corridor_segments"][segment_id]
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        ax.plot(xs, ys, color="#ff0000", linewidth=1.0, zorder=3)


def draw_nodes(ax, geometry: dict, mask: dict) -> None:
    corridor_xy = _collect_corridor_nodes(geometry, mask)
    cx = [p[0] for p in corridor_xy]
    cy = [p[1] for p in corridor_xy]
    ax.scatter(cx, cy, s=30, facecolors="white", edgecolors="#ff0000", linewidths=1.0, zorder=4)

    location_xy = [geometry["location_nodes"][node_id] for node_id in mask["location_ids"]]
    lx = [p[0] for p in location_xy]
    ly = [p[1] for p in location_xy]
    ax.scatter(lx, ly, s=45, facecolors="#ff0000", edgecolors="#ff0000", linewidths=1.0, zorder=5)

    elevator_xy = [geometry["elevators"][node_id] for node_id in mask["elevator_ids"]]
    ex = [p[0] for p in elevator_xy]
    ey = [p[1] for p in elevator_xy]
    ax.scatter(ex, ey, s=80, facecolors="none", edgecolors="blue", linewidths=1.2, zorder=6)


def draw_labels(ax, geometry: dict, mask: dict) -> None:
    for label_id in mask["label_ids"]:
        x, y = geometry["labels"][label_id]
        ax.text(x, y, label_id, fontsize=9, family="serif", color="black", ha="center", va="center", zorder=7)

    for annotation_id in mask["annotation_ids"]:
        anno = geometry["annotations"][annotation_id]
        ax.text(
            anno["xy"][0],
            anno["xy"][1],
            anno["text"],
            fontsize=anno["fontsize"],
            family="serif",
            color="black",
            ha=anno["ha"],
            va=anno["va"],
            rotation=anno.get("rotation", 0),
            zorder=7,
        )


def save_figure(fig, stem: str = "floor4") -> None:
    out_dir = Path(__file__).resolve().parent
    fig.savefig(out_dir / f"{stem}.png", dpi=300, bbox_inches="tight", pad_inches=0.05)
    fig.savefig(out_dir / f"{stem}.pdf", dpi=300, bbox_inches="tight", pad_inches=0.05)


def main() -> None:
    plt.rcParams["font.family"] = "serif"
    geometry = canonical_geometry_definition()
    mask = floor_specific_masking(geometry)

    fig, ax = plt.subplots(figsize=(8, 8), dpi=300)
    draw_boundary(ax, geometry, mask)
    draw_corridors(ax, geometry, mask)
    draw_nodes(ax, geometry, mask)
    draw_labels(ax, geometry, mask)

    ax.set_xlim(-4, 104)
    ax.set_ylim(-4, 104)
    ax.set_aspect("equal")
    ax.axis("off")

    save_figure(fig, "floor4")
    plt.close(fig)


if __name__ == "__main__":
    main()
