from __future__ import annotations

from copy import deepcopy
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.patches import Polygon


CANONICAL_GEOMETRY = {
    "regions": {
        "outer_top_left_cap": {
            "points": [[3.5721, 81.8178], [37.5011, 81.8178], [38.0365, 77.2743], [4.4645, 77.2743], [3.5721, 79.0917]],
            "edgecolor": "blue",
            "linewidth": 1.2,
            "facecolor": "lightcyan",
            "alpha": 0.25,
        },
        "outer_upper_left_wing": {
            "points": [[0.0, 74.9999], [3.5721, 77.2743], [19.643, 42.0458], [15.1785, 42.0458]],
            "edgecolor": "purple",
            "linewidth": 1.0,
            "facecolor": "lightcyan",
            "alpha": 0.25,
        },
        "struct_upper_left_band": {
            "points": [[38.0365, 74.9999], [41.9635, 70.4537], [29.4645, 42.0458], [25.0, 42.0458], [23.7505, 43.1817]],
            "edgecolor": "gray",
            "linewidth": 1.0,
            "facecolor": "lightcyan",
            "alpha": 0.25,
        },
        "elevator_recess_upper_left": {
            "points": [[12.5011, 61.3639], [15.6258, 68.1819], [28.572, 59.0921], [21.428, 43.1817]],
            "edgecolor": "blue",
            "linewidth": 1.0,
            "facecolor": "lightcyan",
            "alpha": 0.25,
        },
        "location_region_L4": {
            "points": [[6.2495, 74.9999], [18.7506, 74.9999], [12.5011, 61.3639]],
            "edgecolor": "#ff8c00",
            "linewidth": 1.0,
            "facecolor": "lightcyan",
            "alpha": 0.25,
        },
        "location_region_L5": {
            "points": [[12.5011, 61.3639], [15.6258, 68.1819], [28.572, 59.0921], [21.428, 43.1817]],
            "edgecolor": "blue",
            "linewidth": 1.0,
            "facecolor": "lightcyan",
            "alpha": 0.25,
        },
        "location_region_L6": {
            "points": [[18.7506, 74.9999], [35.714, 74.9999], [28.572, 59.0921], [15.6258, 68.1819]],
            "edgecolor": "#00dd00",
            "linewidth": 1.0,
            "facecolor": "lightcyan",
            "alpha": 0.25,
        },
        "outer_top_right_cap": {
            "points": [[51.2495, 81.8178], [85.714, 81.8178], [85.714, 79.0917], [84.8215, 77.2743], [50.714, 77.2743]],
            "edgecolor": "blue",
            "linewidth": 1.2,
            "facecolor": "lightcyan",
            "alpha": 0.25,
        },
        "outer_upper_right_wing": {
            "points": [[89.286, 74.9999], [85.714, 77.2743], [69.643, 42.0458], [74.1075, 42.0458]],
            "edgecolor": "purple",
            "linewidth": 1.0,
            "facecolor": "lightcyan",
            "alpha": 0.25,
        },
        "struct_upper_right_band": {
            "points": [[51.2495, 74.9999], [65.5355, 43.1817], [64.286, 42.0458], [59.8215, 42.0458], [47.3226, 70.4537]],
            "edgecolor": "gray",
            "linewidth": 1.0,
            "facecolor": "lightcyan",
            "alpha": 0.25,
        },
        "elevator_recess_upper_right": {
            "points": [[76.787, 61.3639], [67.858, 43.1817], [63.3935, 53.41], [68.7505, 53.41], [74.8215, 65.9101]],
            "edgecolor": "blue",
            "linewidth": 1.0,
            "facecolor": "lightcyan",
            "alpha": 0.25,
        },
        "location_region_L10": {
            "points": [[70.5355, 74.9999], [83.0365, 74.9999], [76.787, 61.3639]],
            "edgecolor": "#ff8c00",
            "linewidth": 1.0,
            "facecolor": "lightcyan",
            "alpha": 0.25,
        },
        "location_region_L11": {
            "points": [[76.787, 61.3639], [67.858, 43.1817], [63.3935, 53.41], [68.7505, 53.41], [74.8215, 65.9101]],
            "edgecolor": "blue",
            "linewidth": 1.0,
            "facecolor": "lightcyan",
            "alpha": 0.25,
        },
        "location_region_L12": {
            "points": [[53.572, 74.9999], [70.5355, 74.9999], [72.501, 70.4537], [60.714, 70.4537], [58.0365, 64.7742]],
            "edgecolor": "#00dd00",
            "linewidth": 1.0,
            "facecolor": "lightcyan",
            "alpha": 0.25,
        },
        "outer_bottom_left_cap": {
            "points": [[3.5721, -0.0005], [44.643, -0.0005], [44.643, 4.5456], [4.4645, 4.5456], [3.5721, 2.7282]],
            "edgecolor": "blue",
            "linewidth": 1.2,
            "facecolor": "lightcyan",
            "alpha": 0.25,
        },
        "outer_lower_left_wing": {
            "points": [[0.0, 6.8174], [3.5721, 4.5456], [19.643, 39.7741], [15.1785, 39.7741]],
            "edgecolor": "purple",
            "linewidth": 1.0,
            "facecolor": "lightcyan",
            "alpha": 0.25,
        },
        "struct_lower_left_band": {
            "points": [[38.0365, 6.8174], [44.643, 6.8174], [44.643, 11.3636], [41.9635, 11.3636], [29.4645, 39.7741], [25.0, 39.7741], [23.7505, 38.6356]],
            "edgecolor": "gray",
            "linewidth": 1.0,
            "facecolor": "lightcyan",
            "alpha": 0.25,
        },
        "elevator_recess_lower_left": {
            "points": [[12.5011, 20.4534], [14.4645, 15.9098], [20.5355, 28.4099], [25.8925, 28.4099], [21.428, 38.6356]],
            "edgecolor": "blue",
            "linewidth": 1.0,
            "facecolor": "lightcyan",
            "alpha": 0.25,
        },
        "location_region_L16": {
            "points": [[6.2495, 6.8174], [18.7506, 6.8174], [12.5011, 20.4534]],
            "edgecolor": "#ff8c00",
            "linewidth": 1.0,
            "facecolor": "lightcyan",
            "alpha": 0.25,
        },
        "location_region_L17": {
            "points": [[12.5011, 20.4534], [14.4645, 15.9098], [20.5355, 28.4099], [25.8925, 28.4099], [21.428, 38.6356]],
            "edgecolor": "blue",
            "linewidth": 1.0,
            "facecolor": "lightcyan",
            "alpha": 0.25,
        },
        "location_region_L18": {
            "points": [[18.7506, 6.8174], [35.714, 6.8174], [31.2495, 17.0457], [28.572, 11.3636], [16.785, 11.3636]],
            "edgecolor": "#00dd00",
            "linewidth": 1.0,
            "facecolor": "lightcyan",
            "alpha": 0.25,
        },
        "outer_bottom_right_cap": {
            "points": [[44.643, -0.0005], [85.714, -0.0005], [85.714, 2.7282], [84.8215, 4.5456], [44.643, 4.5456]],
            "edgecolor": "blue",
            "linewidth": 1.2,
            "facecolor": "lightcyan",
            "alpha": 0.25,
        },
        "outer_lower_right_wing": {
            "points": [[89.286, 6.8174], [85.714, 4.5456], [69.643, 39.7741], [74.1075, 39.7741]],
            "edgecolor": "purple",
            "linewidth": 1.0,
            "facecolor": "lightcyan",
            "alpha": 0.25,
        },
        "struct_lower_right_band": {
            "points": [[44.643, 6.8174], [51.2495, 6.8174], [65.5355, 38.6356], [64.286, 39.7741], [59.8215, 39.7741], [47.3226, 11.3636], [44.643, 11.3636]],
            "edgecolor": "gray",
            "linewidth": 1.0,
            "facecolor": "lightcyan",
            "alpha": 0.25,
        },
        "elevator_recess_lower_right": {
            "points": [[76.787, 20.4534], [67.858, 38.6356], [63.3935, 28.4099], [68.7505, 28.4099], [74.8215, 15.9098]],
            "edgecolor": "blue",
            "linewidth": 1.0,
            "facecolor": "lightcyan",
            "alpha": 0.25,
        },
        "location_region_L22": {
            "points": [[70.5355, 6.8174], [83.0365, 6.8174], [76.787, 20.4534]],
            "edgecolor": "#ff8c00",
            "linewidth": 1.0,
            "facecolor": "lightcyan",
            "alpha": 0.25,
        },
        "location_region_L23": {
            "points": [[76.787, 20.4534], [67.858, 38.6356], [63.3935, 28.4099], [68.7505, 28.4099], [74.8215, 15.9098]],
            "edgecolor": "blue",
            "linewidth": 1.0,
            "facecolor": "lightcyan",
            "alpha": 0.25,
        },
        "location_region_L24": {
            "points": [[53.572, 6.8174], [70.5355, 6.8174], [72.501, 11.3636], [60.714, 11.3636], [58.0365, 17.0457]],
            "edgecolor": "#00dd00",
            "linewidth": 1.0,
            "facecolor": "lightcyan",
            "alpha": 0.25,
        },
        "roof_box_right": {
            "points": [[85.714, 90.9102], [85.714, 100.0], [100.0, 100.0], [100.0, 90.9102]],
            "edgecolor": "red",
            "linewidth": 0.8,
            "facecolor": "lightcyan",
            "alpha": 0.25,
        },
        "center_atrium_floor1": {
            "points": [[33.929, 40.91], [43.7505, 17.0457], [45.5355, 17.0457], [55.357, 40.91], [45.5355, 64.7742], [43.7505, 64.7742]],
            "edgecolor": "gray",
            "linewidth": 1.0,
            "facecolor": "lightcyan",
            "alpha": 0.25,
        },
        "main_entrance_arrow": {
            "points": [[44.643, 77.2743], [48.215, 81.8178], [41.071, 81.8178]],
            "edgecolor": "gray",
            "linewidth": 1.0,
            "facecolor": "white",
            "alpha": 1.0,
        },
        "emergency_entrance_arrow": {
            "points": [[83.929, 52.2741], [82.144, 59.0921], [87.501, 61.3639]],
            "edgecolor": "gray",
            "linewidth": 1.0,
            "facecolor": "white",
            "alpha": 1.0,
        },
    },
    "corridor_segments": {
        "elevator_link_left": [[26.785, 44.3176], [26.785, 40.90865], [26.785, 37.4997]],
        "elevator_link_right": [[62.501, 44.3176], [62.501, 40.90865], [62.501, 37.4997]],
        "corridor_bottom_right_trapezoid": [[36.9635, 5.6815], [84.4645, 5.6815], [67.858, 40.91], [21.428, 40.91], [36.9635, 5.6815]],
        "corridor_bottom_left_triangle": [[4.8215, 5.6815], [21.428, 40.91], [67.858, 40.91], [51.9656, 5.6815]],
        "corridor_center_hex": [[30.357, 40.91], [42.858, 12.4995], [46.428, 12.4995], [58.929, 40.91], [46.428, 69.3178], [42.858, 69.3178], [30.357, 40.91]],
        "corridor_top_outer": [[4.8215, 76.1358], [84.4645, 76.1358], [67.858, 40.91], [21.428, 40.91], [4.8215, 76.1358]],
        "corridor_top_inner": [[37.1441, 76.1358], [21.428, 40.91], [67.858, 40.91], [51.9656, 76.1358]],
        "corridor_bottom_left_inner": [[21.428, 40.91], [4.8215, 5.6815], [36.9635, 5.6815]],
        "link_L1": [[25.0, 76.1358], [25.0, 79.5461]],
        "link_L2": [[13.0366, 58.4106], [10.714, 56.8177]],
        "link_L3": [[29.1075, 58.4106], [32.6785, 56.47825],[36.2495, 54.5459]],
        "link_L4": [[4.8215, 76.1358], [11.6065, 70.4537]],
        "link_L5": [[21.428, 40.91], [19.643, 52.2741]],
        "link_L6": [[36.9635, 76.1358], [28.572, 72.7281]],
        "link_L7": [[64.286, 76.1358], [64.286, 79.5461]],
        "link_L8": [[76.2495, 58.4106], [78.572, 56.8177]],
        "link_L9": [[60.1785, 58.4106],[56.6075, 56.47825], [53.0365, 54.5459]],
        "link_L10": [[84.8215, 76.1358], [77.6795, 70.4537]],
        "link_L11": [[67.858, 40.91], [69.643, 52.2741]],
        "link_L12": [[52.3225, 76.1358], [60.714, 72.7281]],
        "link_L13": [[36.9635, 5.6815], [36.9635, 2.2739]],
        "link_L14": [[13.0366, 23.4093], [10.714, 24.9996]],
        "link_L15": [[29.1075, 23.4093],[32.6785, 25.34165],[36.2495, 27.274]],
        "link_L16": [[4.8215, 5.6815], [11.6065, 11.3636]],
        "link_L17": [[21.428, 40.91], [19.643, 29.5458]],
        "link_L18": [[36.9635, 5.6815], [28.572, 9.0918]],
        "link_L19": [[66.071, 5.6815], [66.071, 2.2739]],
        "link_L20": [[76.2495, 23.4093], [78.572, 24.9996]],
        "link_L21": [[60.1785, 23.4093],[56.6075, 25.34165], [53.0365, 27.274]],
        "link_L22": [[84.286, 5.6815], [77.6795, 11.3636]],
        "link_L23": [[67.858, 40.91], [69.643, 29.5458]],
        "link_L24": [[52.3225, 5.6815], [60.714, 9.0918]],
        "link_L25": [[84.286, 76.1358], [92.858, 81.8178], [92.858, 95.4538]],
    },
    "location_nodes": {
        "L1": [25.0, 79.5461],
        "L2": [10.714, 56.8177],
        "L3": [32.6785, 56.47825],
        "L4": [11.6065, 70.4537],
        "L5": [19.643, 52.2741],
        "L6": [28.572, 72.7281],
        "L7": [64.286, 79.5461],
        "L8": [78.572, 56.8177],
        "L9": [56.6075, 56.47825],
        "L10": [77.6795, 70.4537],
        "L11": [69.643, 52.2741],
        "L12": [60.714, 72.7281],
        "L13": [36.9635, 2.2739],
        "L14": [10.714, 24.9996],
        "L15": [32.6785, 25.34165],
        "L16": [11.6065, 11.3636],
        "L17": [19.643, 29.5458],
        "L18": [28.572, 9.0918],
        "L19": [66.071, 2.2739],
        "L20": [78.572, 24.9996],
        "L21": [56.6075, 25.34165],
        "L22": [77.6795, 11.3636],
        "L23": [69.643, 29.5458],
        "L24": [60.714, 9.0918],
        "L25": [92.858, 95.4538],
        "L26": [44.643, 40.91],
    },
    "corridor_nodes": {
        "CN_top_outer_left": [4.8215, 76.1358],
        "CN_top_bar_left": [25.0, 76.1358],
        "CN_top_inner_left": [36.9635, 76.1358],
        "CN_upper_left_outer": [13.0366, 58.4106],
        "CN_upper_left_inner": [29.1075, 58.4106],
        "CN_hub_left": [21.428, 40.91],
        "CN_hex_left": [30.357, 40.91],
        "CN_hex_middle_left": [36.2495, 54.5459],
        "CN_hex_upper_left": [42.858, 69.3178],
        "CN_top_inner_right": [52.3225, 76.1358],
        "CN_top_bar_right": [64.286, 76.1358],
        "CN_top_outer_right": [84.8215, 76.1358],
        "CN_upper_right_inner": [60.1785, 58.4106],
        "CN_upper_right_outer": [76.2495, 58.4106],
        "CN_hub_right": [67.858, 40.91],
        "CN_hex_right": [58.929, 40.91],
        "CN_hex_middle_right": [53.0365, 54.5459],
        "CN_hex_upper_right": [46.428, 69.3178],
        "CN_bottom_outer_left": [4.8215, 5.6815],
        "CN_bottom_inner_left_floor1": [36.9635, 5.6815],
        "CN_lower_left_outer": [13.0366, 23.4093],
        "CN_lower_left_inner": [29.1075, 23.4093],
        "CN_hex_lower_left": [42.858, 12.4995],
        "CN_hex_middle_lower_left": [36.2495, 27.274],
        "CN_bottom_inner_right": [52.3225, 5.6815],
        "CN_bottom_bar_right": [66.071, 5.6815],
        "CN_bottom_outer_right": [84.286, 5.6815],
        "CN_hex_lower_right": [46.428, 12.4995],
        "CN_lower_right_inner": [60.1785, 23.4093],
        "CN_middle_lower_right_inner":  [53.0365, 27.274],
        "CN_lower_right_outer": [76.2495, 23.4093],
        "CN_elevator_left_mid": [26.785, 40.90865],
        "CN_elevator_right_mid": [62.501, 40.90865],
    },
    "elevators": {
        "E1": [26.785, 44.3176],
        "E2": [26.785, 37.4997],
        "E3": [62.501, 44.3176],
        "E4": [62.501, 37.4997],
    },
    "labels": {
        "L1": [21.4561, 79.2875],
        "L2": [7.7999, 61.0157],
        "L3": [34.762, 61.0157],
        "L4": [14.1028, 72.1571],
        "L5": [21.4561, 50.7657],
        "L6": [23.2068, 72.1571],
        "L7": [69.7777, 79.2875],
        "L8": [80.2824, 61.0157],
        "L9": [54.0207, 61.0157],
        "L10": [75.0301, 72.1571],
        "L11": [67.6768, 50.7657],
        "L12": [64.1752, 72.1571],
        "L13": [41.0649, 1.7438],
        "L14": [7.7999, 20.0156],
        "L15": [34.762, 20.0156],
        "L16": [14.1028, 8.8742],
        "L17": [21.4561, 30.2656],
        "L18": [23.2068, 8.8742],
        "L19": [69.4276, 1.7438],
        "L20": [80.2824, 20.0156],
        "L21": [54.0207, 20.0156],
        "L22": [75.0301, 8.4286],
        "L23": [67.6768, 30.2656],
        "L24": [64.1752, 8.4286],
        "L25": [92.8881, 97.5593],
        "L26": [44.5664, 49.4287],
        "E1": [28.6343, 46.3091],
        "E2": [28.6343, 34.7221],
        "E3": [60.8487, 46.3091],
        "E4": [60.8487, 34.7221],
    },
    "annotations": {
        "main_entrance_text": {
            "xy": [44.5664, 85.5267],
            "text": "Main\nEntrance",
            "fontsize": 10,
            "rotation": 0,
            "ha": "center",
            "va": "center",
        },
        "emergency_entrance_text": {
            "xy": [88.75, 49.7],
            "text": "Emergency\nEntrance",
            "fontsize": 10,
            "rotation": 63,
            "ha": "center",
            "va": "center",
        },
    },
}


def canonical_geometry_definition() -> dict:
    return deepcopy(CANONICAL_GEOMETRY)


def floor_specific_masking(geometry: dict) -> dict:
    return {
        "region_ids": list(geometry["regions"].keys()),
        "corridor_ids": list(geometry["corridor_segments"].keys()),
        "location_ids": list(geometry["location_nodes"].keys()),
        "corridor_node_ids": list(geometry["corridor_nodes"].keys()),
        "elevator_ids": list(geometry["elevators"].keys()),
        "label_ids": list(geometry["labels"].keys()),
        "annotation_ids": list(geometry["annotations"].keys()),
    }


def draw_boundary(ax, geometry: dict, mask: dict) -> None:
    for region_id in mask["region_ids"]:
        region = geometry["regions"][region_id]
        patch = Polygon(
            region["points"],
            closed=True,
            facecolor=region["facecolor"],
            edgecolor=region["edgecolor"],
            linewidth=region["linewidth"],
            alpha=region["alpha"],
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
    corridor_xy = [geometry["corridor_nodes"][node_id] for node_id in mask["corridor_node_ids"]]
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
            rotation=anno["rotation"],
            zorder=7,
        )


def save_figure(fig, stem: str = "floor1") -> None:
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

    save_figure(fig, "floor1")
    plt.close(fig)


if __name__ == "__main__":
    main()
