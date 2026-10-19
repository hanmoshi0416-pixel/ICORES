from __future__ import annotations

from copy import deepcopy
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.patches import Polygon


CANONICAL_GEOMETRY = {
    "regions": {
        "outer_top_left_cap": {
            "points": [[3.5710, 81.8178], [44.6436, 81.8178], [44.6436, 77.2743], [4.4635, 77.2743], [3.5710, 79.0917]],
            "edgecolor": "blue",
            "linewidth": 1.2,
            "facecolor": "lightcyan",
            "alpha": 0.25,
        },
        "outer_upper_left_wing": {
            "points": [[-0.0009, 74.9999], [3.5710, 77.2743], [19.6418, 42.0458], [15.1794, 42.0458]],
            "edgecolor": "purple",
            "linewidth": 1.0,
            "facecolor": "lightcyan",
            "alpha": 0.25,
        },
        "struct_upper_left_band": {
            "points": [[38.0352, 74.9999], [44.6436, 74.9999], [44.6436, 70.4537], [41.9641, 70.4537], [29.4632, 42.0458], [25.0008, 42.0458], [23.7493, 43.1817]],
            "edgecolor": "gray",
            "linewidth": 1.0,
            "facecolor": "lightcyan",
            "alpha": 0.25,
        },
        "location_region_L30": {
            "points": [[6.2505, 74.9999], [18.7494, 74.9999], [12.4999, 61.3639]],
            "edgecolor": "#ff8c00",
            "linewidth": 1.0,
            "facecolor": "lightcyan",
            "alpha": 0.25,
        },
        "location_region_L31": {
            "points": [[12.4999, 61.3639], [14.4634, 65.9101], [20.5364, 53.4100], [25.8933, 53.4100], [21.4289, 43.1817]],
            "edgecolor": "blue",
            "linewidth": 1.0,
            "facecolor": "lightcyan",
            "alpha": 0.25,
        },
        "location_region_L32": {
            "points": [[18.7494, 74.9999], [35.7147, 74.9999], [31.2503, 64.7742], [28.5708, 70.4537], [16.7859, 70.4537]],
            "edgecolor": "#00dd00",
            "linewidth": 1.0,
            "facecolor": "lightcyan",
            "alpha": 0.25,
        },
        "outer_top_right_cap": {
            "points": [[44.6436, 81.8178], [85.7142, 81.8178], [85.7142, 79.0917], [84.8217, 77.2743], [44.6436, 77.2743]],
            "edgecolor": "blue",
            "linewidth": 1.2,
            "facecolor": "lightcyan",
            "alpha": 0.25,
        },
        "outer_upper_right_wing": {
            "points": [[89.2861, 74.9999], [85.7142, 77.2743], [69.6433, 42.0458], [74.1057, 42.0458]],
            "edgecolor": "purple",
            "linewidth": 1.0,
            "facecolor": "lightcyan",
            "alpha": 0.25,
        },
        "struct_upper_right_band": {
            "points": [[44.6436, 74.9999], [51.2500, 74.9999], [65.5359, 43.1817], [64.2844, 42.0458], [59.8219, 42.0458], [47.3211, 70.4537], [44.6436, 70.4537]],
            "edgecolor": "gray",
            "linewidth": 1.0,
            "facecolor": "lightcyan",
            "alpha": 0.25,
        },
        "location_region_L36": {
            "points": [[70.5358, 74.9999], [83.0347, 74.9999], [76.7852, 61.3639]],
            "edgecolor": "#ff8c00",
            "linewidth": 1.0,
            "facecolor": "lightcyan",
            "alpha": 0.25,
        },
        "location_region_L37": {
            "points": [[76.7852, 61.3639], [67.8563, 43.1817], [63.3919, 53.4100], [68.7488, 53.4100], [74.8218, 65.9101]],
            "edgecolor": "blue",
            "linewidth": 1.0,
            "facecolor": "lightcyan",
            "alpha": 0.25,
        },
        "location_region_L38": {
            "points": [[53.5705, 74.9999], [70.5358, 74.9999], [72.4993, 70.4537], [60.7144, 70.4537], [58.0349, 64.7742]],
            "edgecolor": "#00dd00",
            "linewidth": 1.0,
            "facecolor": "lightcyan",
            "alpha": 0.25,
        },
        "outer_bottom_left_cap": {
            "points": [[3.5710, -0.0005], [44.6436, -0.0005], [44.6436, 4.5456], [4.4635, 4.5456], [3.5710, 2.7282]],
            "edgecolor": "blue",
            "linewidth": 1.2,
            "facecolor": "lightcyan",
            "alpha": 0.25,
        },
        "outer_lower_left_wing": {
            "points": [[-0.0009, 6.8174], [3.5710, 4.5456], [19.6418, 39.7741], [15.1794, 39.7741]],
            "edgecolor": "purple",
            "linewidth": 1.0,
            "facecolor": "lightcyan",
            "alpha": 0.25,
        },
        "struct_lower_left_band": {
            "points": [[38.0352, 6.8174], [44.6436, 6.8174], [44.6436, 11.3636], [41.9641, 11.3636], [29.4632, 39.7741], [25.0008, 39.7741], [23.7493, 38.6356]],
            "edgecolor": "gray",
            "linewidth": 1.0,
            "facecolor": "lightcyan",
            "alpha": 0.25,
        },
        "location_region_L42": {
            "points": [[6.2505, 6.8174], [18.7494, 6.8174], [12.4999, 20.4534]],
            "edgecolor": "#ff8c00",
            "linewidth": 1.0,
            "facecolor": "lightcyan",
            "alpha": 0.25,
        },
        "location_region_L43": {
            "points": [[12.4999, 20.4534], [14.4634, 15.9098], [20.5364, 28.4099], [25.8933, 28.4099], [21.4289, 38.6356]],
            "edgecolor": "blue",
            "linewidth": 1.0,
            "facecolor": "lightcyan",
            "alpha": 0.25,
        },
        "location_region_L44": {
            "points": [[18.7494, 6.8174], [35.7147, 6.8174], [31.2503, 17.0457], [28.5708, 11.3636], [16.7859, 11.3636]],
            "edgecolor": "#00dd00",
            "linewidth": 1.0,
            "facecolor": "lightcyan",
            "alpha": 0.25,
        },
        "outer_bottom_right_cap": {
            "points": [[44.6436, -0.0005], [85.7142, -0.0005], [85.7142, 2.7282], [84.8217, 4.5456], [44.6436, 4.5456]],
            "edgecolor": "blue",
            "linewidth": 1.2,
            "facecolor": "lightcyan",
            "alpha": 0.25,
        },
        "outer_lower_right_wing": {
            "points": [[89.2861, 6.8174], [85.7142, 4.5456], [69.6433, 39.7741], [74.1057, 39.7741]],
            "edgecolor": "purple",
            "linewidth": 1.0,
            "facecolor": "lightcyan",
            "alpha": 0.25,
        },
        "struct_lower_right_band": {
            "points": [[44.6436, 6.8174], [51.2500, 6.8174], [65.5359, 38.6356], [64.2844, 39.7741], [59.8219, 39.7741], [47.3211, 11.3636], [44.6436, 11.3636]],
            "edgecolor": "gray",
            "linewidth": 1.0,
            "facecolor": "lightcyan",
            "alpha": 0.25,
        },
        "location_region_L48": {
            "points": [[70.5358, 6.8174], [83.0347, 6.8174], [76.7852, 20.4534]],
            "edgecolor": "#ff8c00",
            "linewidth": 1.0,
            "facecolor": "lightcyan",
            "alpha": 0.25,
        },
        "location_region_L49": {
            "points": [[76.7852, 20.4534], [67.8563, 38.6356], [63.3919, 28.4099], [68.7488, 28.4099], [74.8218, 15.9098]],
            "edgecolor": "blue",
            "linewidth": 1.0,
            "facecolor": "lightcyan",
            "alpha": 0.25,
        },
        "location_region_L50": {
            "points": [[53.5705, 6.8174], [70.5358, 6.8174], [72.4993, 11.3636], [60.7144, 11.3636], [58.0349, 17.0457]],
            "edgecolor": "#00dd00",
            "linewidth": 1.0,
            "facecolor": "lightcyan",
            "alpha": 0.25,
        },
        "roof_box_right": {
            "points": [[85.7142, 90.9102], [85.7142, 100.0000], [100.0000, 100.0000], [100.0000, 90.9102]],
            "edgecolor": "red",
            "linewidth": 0.8,
            "facecolor": "lightcyan",
            "alpha": 0.25,
        },
    },
    "corridor_segments": {
        "elevator_link_left": [[26.7858, 44.3176], [26.7858, 40.90865], [26.7858, 37.4997]],
        "elevator_link_right": [[62.4994, 44.3176], [62.4994, 40.90865], [62.4994, 37.4997]],
        "corridor_bottom_outer": [[4.8205, 5.6815], [84.4647, 5.6815], [67.8563, 40.9100], [21.4289, 40.9100], [4.8205, 5.6815]],
        "corridor_bottom_inner": [[37.1427, 5.6815], [21.4289, 40.9100], [67.8563, 40.9100], [51.9640, 5.6815]],
        "corridor_center_hex": [[30.3578, 40.9100], [42.8566, 12.4995], [46.4286, 12.4995], [58.9274, 40.9100], [46.4286, 69.3178], [42.8566, 69.3178], [30.3578, 40.9100]],
        "corridor_top_outer": [[4.8205, 76.1358], [84.4647, 76.1358], [67.8563, 40.9100], [21.4289, 40.9100], [4.8205, 76.1358]],
        "corridor_top_inner": [[37.1427, 76.1358], [21.4289, 40.9100], [67.8563, 40.9100], [51.9640, 76.1358]],
        "link_L27": [[25.0008, 76.1358], [25.0008, 79.5461]],
        "link_L28": [[13.0354, 58.4106], [10.7150, 56.8177]],
        "link_L29": [[29.1062, 58.4106], [32.6782, 56.47825],[36.2502, 54.5459]],
        "link_L30": [[4.8205, 76.1358], [11.6075, 70.4537]],
        "link_L31": [[21.4289, 40.9100], [19.6418, 52.2741]],
        "link_L32": [[36.9642, 76.1358], [28.5708, 72.7281]],
        "link_L33": [[64.2844, 76.1358], [64.2844, 79.5461]],
        "link_L34": [[76.2498, 58.4106], [78.5702, 56.8177]],
        "link_L35": [[60.1785, 58.4106],[56.6075, 56.47825], [53.0365, 54.5459]],
        "link_L36": [[84.8217, 76.1358], [77.6777, 70.4537]],
        "link_L37": [[67.8563, 40.9100], [69.6433, 52.2741]],
        "link_L38": [[52.3210, 76.1358], [60.7144, 72.7281]],
        "link_L39": [[25.0008, 5.6815], [25.0008, 2.2739]],
        "link_L40": [[13.0354, 23.4093], [10.7150, 24.9996]],
        "link_L41": [[29.1075, 23.4093],[32.6785, 25.34165],[36.2495, 27.274]],
        "link_L42": [[4.8205, 5.6815], [11.6075, 11.3636]],
        "link_L43": [[21.4289, 40.9100], [19.6418, 29.5458]],
        "link_L44": [[36.9642, 5.6815], [28.5708, 9.0918]],
        "link_L45": [[66.0714, 5.6815], [66.0714, 2.2739]],
        "link_L46": [[76.2498, 23.4093], [78.5702, 24.9996]],
        "link_L47": [[60.1785, 23.4093],[56.6075, 25.34165], [53.0365, 27.274]],
        "link_L48": [[84.2862, 5.6815], [77.6777, 11.3636]],
        "link_L49": [[67.8563, 40.9100], [69.6433, 29.5458]],
        "link_L50": [[52.3210, 5.6815], [60.7144, 9.0918]],
        "link_L51": [[84.2862, 76.1358], [92.8560, 81.8178], [92.8560, 95.4538]],
    },
    "location_nodes": {
        "L27": [25.0008, 79.5461],
        "L28": [10.7150, 56.8177],
        "L29": [32.6782, 56.47825],
        "L30": [11.6075, 70.4537],
        "L31": [19.6418, 52.2741],
        "L32": [28.5708, 72.7281],
        "L33": [64.2844, 79.5461],
        "L34": [78.5702, 56.8177],
        "L35": [56.6075, 56.47825],
        "L36": [77.6777, 70.4537],
        "L37": [69.6433, 52.2741],
        "L38": [60.7144, 72.7281],
        "L39": [25.0008, 2.2739],
        "L40": [10.7150, 24.9996],
        "L41": [32.6785, 25.34165],
        "L42": [11.6075, 11.3636],
        "L43": [19.6418, 29.5458],
        "L44": [28.5708, 9.0918],
        "L45": [66.0714, 2.2739],
        "L46": [78.5702, 24.9996],
        "L47": [56.6075, 25.34165],
        "L48": [77.6777, 11.3636],
        "L49": [69.6433, 29.5458],
        "L50": [60.7144, 9.0918],
        "L51": [92.8560, 95.4538],
    },
    "elevators": {
        "E1": [26.7858, 44.3176],
        "E2": [26.7858, 37.4997],
        "E3": [62.4994, 44.3176],
        "E4": [62.4994, 37.4997],
    },
    "labels": {
        "L27": [21.3286, 79.2875],
        "L28": [8.0226, 61.0157],
        "L29": [34.6345, 61.0157],
        "L30": [14.3254, 72.1571],
        "L31": [21.3286, 50.7657],
        "L32": [23.0793, 72.1571],
        "L33": [69.6502, 79.2875],
        "L34": [80.5051, 61.0157],
        "L35": [53.8932, 61.0157],
        "L36": [74.9026, 72.1571],
        "L37": [67.8994, 50.7657],
        "L38": [64.3979, 72.1571],
        "L39": [21.3286, 1.7438],
        "L40": [8.0226, 20.0156],
        "L41": [34.6345, 20.0156],
        "L42": [14.3254, 8.4286],
        "L43": [21.3286, 30.2656],
        "L44": [23.0793, 8.4286],
        "L45": [69.6502, 1.7438],
        "L46": [80.5051, 20.0156],
        "L47": [53.8932, 20.0156],
        "L48": [74.9026, 8.8742],
        "L49": [67.8994, 30.2656],
        "L50": [64.3979, 8.8742],
        "L51": [92.7606, 97.5593],
        "E1": [28.5068, 46.3091],
        "E2": [28.5068, 34.7221],
        "E3": [60.7212, 46.3091],
        "E4": [60.7212, 34.7221],
    },
    "annotations": {},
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


def save_figure(fig, stem: str = "floor2") -> None:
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

    save_figure(fig, "floor2")
    plt.close(fig)


if __name__ == "__main__":
    main()
