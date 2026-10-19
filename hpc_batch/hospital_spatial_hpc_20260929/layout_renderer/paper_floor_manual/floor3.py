from __future__ import annotations

from copy import deepcopy
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.patches import Polygon


CANONICAL_GEOMETRY = {
    "regions": {
        "outer_top_left_cap": {
            "points": [[3.5705, 81.8187], [48.2150, 81.8187], [50.0000, 77.2725], [4.4650, 77.2725], [3.5705, 79.0899]],
            "edgecolor": "blue",
            "linewidth": 1.2,
            "facecolor": "lightcyan",
            "alpha": 0.25,
        },
        "outer_upper_left_wing": {
            "points": [[0.0005, 75.0007], [3.5705, 77.2725], [19.6433, 42.0467], [15.1789, 42.0467]],
            "edgecolor": "purple",
            "linewidth": 1.0,
            "facecolor": "lightcyan",
            "alpha": 0.25,
        },
        "struct_upper_left_band": {
            "points": [[38.0346, 75.0007], [44.6431, 75.0007], [44.6431, 70.4545], [41.9636, 70.4545], [29.4647, 42.0467], [25.0003, 42.0467], [23.7508, 43.1826]],
            "edgecolor": "gray",
            "linewidth": 1.0,
            "facecolor": "lightcyan",
            "alpha": 0.25,
        },
        "location_region_L55": {
            "points": [[6.2500, 75.0007], [18.7508, 75.0007], [12.4994, 61.3647]],
            "edgecolor": "#ff8c00",
            "linewidth": 1.0,
            "facecolor": "lightcyan",
            "alpha": 0.25,
        },
        "location_region_L56": {
            "points": [[12.4994, 61.3647], [14.4649, 65.9083], [20.5358, 53.4083], [25.8927, 53.4083], [21.4283, 43.1826]],
            "edgecolor": "blue",
            "linewidth": 1.0,
            "facecolor": "lightcyan",
            "alpha": 0.25,
        },
        "location_region_L57": {
            "points": [[18.7508, 75.0007], [35.7141, 75.0007], [31.2497, 64.5452], [28.5722, 70.4545], [16.7853, 70.4545]],
            "edgecolor": "#00dd00",
            "linewidth": 1.0,
            "facecolor": "lightcyan",
            "alpha": 0.25,
        },
        "struct_upper_right_band": {
            "points": [[44.6431, 75.0007], [51.2495, 75.0007], [65.5353, 43.1826], [64.2858, 42.0467], [59.8214, 42.0467], [47.3205, 70.4545], [44.6431, 70.4545]],
            "edgecolor": "gray",
            "linewidth": 1.0,
            "facecolor": "lightcyan",
            "alpha": 0.25,
        },
        "outer_bottom_left_cap": {
            "points": [[3.5705, 0.0003], [44.6431, 0.0003], [44.6431, 4.5465], [4.4650, 4.5465], [3.5705, 2.7264]],
            "edgecolor": "blue",
            "linewidth": 1.2,
            "facecolor": "lightcyan",
            "alpha": 0.25,
        },
        "outer_lower_left_wing": {
            "points": [[0.0005, 6.8183], [3.5705, 4.5465], [19.6433, 39.7723], [15.1789, 39.7723]],
            "edgecolor": "purple",
            "linewidth": 1.0,
            "facecolor": "lightcyan",
            "alpha": 0.25,
        },
        "struct_lower_left_band": {
            "points": [[38.0346, 6.8183], [44.6431, 6.8183], [44.6431, 11.3645], [41.9636, 11.3645], [29.4647, 39.7723], [25.0003, 39.7723], [23.7508, 38.6364]],
            "edgecolor": "gray",
            "linewidth": 1.0,
            "facecolor": "lightcyan",
            "alpha": 0.25,
        },
        "location_region_L62": {
            "points": [[6.2500, 6.8183], [18.7508, 6.8183], [12.4994, 20.4542]],
            "edgecolor": "#ff8c00",
            "linewidth": 1.0,
            "facecolor": "lightcyan",
            "alpha": 0.25,
        },
        "location_region_L63": {
            "points": [[12.4994, 20.4542], [14.4649, 15.9080], [20.5358, 28.4081], [25.8927, 28.4081], [21.4283, 38.6364]],
            "edgecolor": "blue",
            "linewidth": 1.0,
            "facecolor": "lightcyan",
            "alpha": 0.25,
        },
        "location_region_L64": {
            "points": [[18.7508, 6.8183], [35.7141, 6.8183], [31.2497, 17.0466], [28.5722, 11.3645], [16.7853, 11.3645]],
            "edgecolor": "#00dd00",
            "linewidth": 1.0,
            "facecolor": "lightcyan",
            "alpha": 0.25,
        },
        "outer_bottom_right_cap": {
            "points": [[44.6431, 0.0003], [85.7136, 0.0003], [85.7136, 2.7264], [84.8211, 4.5465], [44.6431, 4.5465]],
            "edgecolor": "blue",
            "linewidth": 1.2,
            "facecolor": "lightcyan",
            "alpha": 0.25,
        },
        "outer_lower_right_wing": {
            "points": [[89.2856, 6.8183], [85.7136, 4.5465], [69.6428, 40.9082], [74.1072, 40.9082]],
            "edgecolor": "purple",
            "linewidth": 1.0,
            "facecolor": "lightcyan",
            "alpha": 0.25,
        },
        "struct_lower_right_band": {
            "points": [[44.6431, 6.8183], [51.2495, 6.8183], [65.5353, 38.6364], [64.2858, 39.7723], [59.8214, 39.7723], [47.3205, 11.3645], [44.6431, 11.3645]],
            "edgecolor": "gray",
            "linewidth": 1.0,
            "facecolor": "lightcyan",
            "alpha": 0.25,
        },
        "location_region_L68": {
            "points": [[70.5353, 6.8183], [83.0361, 6.8183], [76.7847, 20.4542]],
            "edgecolor": "#ff8c00",
            "linewidth": 1.0,
            "facecolor": "lightcyan",
            "alpha": 0.25,
        },
        "location_region_L69": {
            "points": [[76.7847, 20.4542], [67.8558, 38.6364], [63.3934, 28.4081], [68.7503, 28.4081], [74.8212, 15.9080]],
            "edgecolor": "blue",
            "linewidth": 1.0,
            "facecolor": "lightcyan",
            "alpha": 0.25,
        },
        "location_region_L70": {
            "points": [[53.5720, 6.8183], [70.5353, 6.8183], [72.4987, 11.3645], [60.7139, 11.3645], [58.0364, 17.0466]],
            "edgecolor": "#00dd00",
            "linewidth": 1.0,
            "facecolor": "lightcyan",
            "alpha": 0.25,
        },
        "outdoor_boundary": {
            "points": [[48.2150, 81.8187], [85.7136, 81.8187], [89.2856, 75.0007], [74.1072, 40.9082], [66.7848, 40.9082]],
            "edgecolor": "gray",
            "linewidth": 0.8,
            "linestyle": "--",
            "facecolor": "none",
            "alpha": 1.0,
        },
    },
    "corridor_segments": {
        "elevator_link_left": [[26.7852, 44.3185], [26.7852, 40.9095], [26.7852, 37.5005]],
        "elevator_link_right": [[62.4988, 44.3185], [62.4988, 40.9095], [62.4988, 37.5005]],
        "corridor_shell": [[50.8925, 76.1366], [4.8220, 76.1366], [21.4283, 40.9082], [4.8220, 5.6824], [84.4641, 5.6824], [67.8558, 40.9082], [21.4283, 40.9082]],
        "corridor_left_inner": [[36.9636, 76.1366], [21.4283, 40.9082], [36.9636, 5.6824]],
        "corridor_right_lower": [[67.8558, 40.9082], [52.3204, 5.6824]],
        "corridor_center_hex": [[30.3572, 40.9082], [42.8560, 12.5004], [46.4280, 12.5004], [58.9289, 40.9082], [46.4280, 69.3186], [42.8560, 69.3186], [30.3572, 40.9082]],
        "link_L52": [[25.0003, 76.1366], [25.0003, 79.5469]],
        "link_L53": [[13.0349, 58.4088], [10.7144, 56.8185]],
        "link_L54": [[29.1075, 58.4106], [32.6785, 56.47825],[36.2495, 54.5459]],
        "link_L55": [[4.8220, 76.1366], [11.6069, 70.4545]],
        "link_L56": [[21.4283, 40.9082], [19.6433, 52.2724]],
        "link_L57": [[36.9636, 76.1366], [28.5722, 72.7263]],
        "link_L58": [[56.6075, 56.47825], [53.0365, 54.5459]],
        "link_L59": [[25.0003, 5.6824], [25.0003, 2.2721]],
        "link_L60": [[13.0349, 23.4102], [10.7144, 25.0004]],
        "link_L61": [[29.1075, 23.4093],[32.6785, 25.34165],[36.2495, 27.274]],
        "link_L62": [[4.8220, 5.6824], [11.6069, 11.3645]],
        "link_L63": [[21.4283, 40.9082], [19.6433, 29.5466]],
        "link_L64": [[36.9636, 5.6824], [28.5722, 9.0901]],
        "link_L65": [[66.0708, 5.6824], [66.0708, 2.2721]],
        "link_L66": [[76.2492, 23.4102], [78.5717, 25.0004]],
        "link_L67": [[60.1785, 23.4093],[56.6075, 25.34165], [53.0365, 27.274]],
        "link_L68": [[84.2856, 5.6824], [77.6772, 11.3645]],
        "link_L69": [[67.8558, 40.9082], [69.6428, 29.5466]],
        "link_L70": [[52.3204, 5.6824], [60.7139, 9.0901]],
    },
    "location_nodes": {
        "L52": [25.0003, 79.5469],
        "L53": [10.7144, 56.8185],
        "L54": [32.6785, 56.47825],
        "L55": [11.6069, 70.4545],
        "L56": [19.6433, 52.2724],
        "L57": [28.5722, 72.7263],
        "L58": [56.6075, 56.47825],
        "L59": [25.0003, 2.2721],
        "L60": [10.7144, 25.0004],
        "L61": [32.6785, 25.34165],
        "L62": [11.6069, 11.3645],
        "L63": [19.6433, 29.5466],
        "L64": [28.5722, 9.0901],
        "L65": [66.0708, 2.2721],
        "L66": [78.5717, 25.0004],
        "L67": [56.6075, 25.34165],
        "L68": [77.6772, 11.3645],
        "L69": [69.6428, 29.5466],
        "L70": [60.7139, 9.0901],
    },
    "elevators": {
        "E1": [26.7852, 44.3185],
        "E2": [26.7852, 37.5005],
        "E3": [62.4988, 44.3185],
        "E4": [62.4988, 37.5005],
    },
    "labels": {
        "L52": [21.3752, 78.9115],
        "L53": [8.0692, 61.0853],
        "L54": [34.6811, 61.0853],
        "L55": [14.3720, 72.2267],
        "L56": [21.3752, 50.8353],
        "L57": [23.1260, 72.2267],
        "L58": [53.9398, 61.0853],
        "L59": [21.3752, 1.8134],
        "L60": [8.0692, 20.0852],
        "L61": [34.6811, 20.0852],
        "L62": [14.3720, 8.4982],
        "L63": [21.3752, 30.3352],
        "L64": [23.1260, 8.4982],
        "L65": [69.6969, 1.8134],
        "L66": [80.2016, 20.0852],
        "L67": [53.9398, 20.0852],
        "L68": [74.9492, 8.4982],
        "L69": [67.9461, 30.3352],
        "L70": [64.0943, 8.4982],
        "E1": [28.5534, 45.9331],
        "E2": [28.5534, 34.7918],
        "E3": [60.7678, 45.9331],
        "E4": [60.7678, 34.7918],
    },
    "annotations": {
        "outdoor_area_text": {
            "xy": [67.7710, 72.2267],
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


def save_figure(fig, stem: str = "floor3") -> None:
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

    save_figure(fig, "floor3")
    plt.close(fig)


if __name__ == "__main__":
    main()
