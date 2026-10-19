from __future__ import annotations

from copy import deepcopy
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.patches import Polygon


CANONICAL_GEOMETRY = {
    "regions": {
        "struct_upper_left_band": {
            "points": [[39.6221, 78.1272], [46.5055, 78.1272], [46.5055, 73.3930], [43.7152, 73.3930], [30.6932, 43.7997], [26.0420, 43.7997], [24.7413, 44.9826]],
            "edgecolor": "gray",
            "linewidth": 1.0,
            "facecolor": "lightcyan",
            "alpha": 0.25,
        },
        "struct_upper_right_band": {
            "points": [[46.5055, 78.1272], [53.3868, 78.1272], [68.2697, 44.9826], [66.9669, 43.7997], [62.3157, 43.7997], [49.2958, 73.3930], [46.5055, 73.3930]],
            "edgecolor": "gray",
            "linewidth": 1.0,
            "facecolor": "lightcyan",
            "alpha": 0.25,
        },
        "struct_lower_left_band": {
            "points": [[39.6221, 7.1038], [46.5055, 7.1038], [46.5055, 11.8380], [43.7152, 11.8380], [30.6932, 41.4313], [26.0420, 41.4313], [24.7413, 40.2484]],
            "edgecolor": "gray",
            "linewidth": 1.0,
            "facecolor": "lightcyan",
            "alpha": 0.25,
        },
        "struct_lower_right_band": {
            "points": [[46.5055, 7.1038], [53.3868, 7.1038], [68.2697, 40.2484], [66.9669, 41.4313], [62.3157, 41.4313], [49.2958, 11.8380], [46.5055, 11.8380]],
            "edgecolor": "gray",
            "linewidth": 1.0,
            "facecolor": "lightcyan",
            "alpha": 0.25,
        },
        "outdoor_boundary": {
            "points": [[3.7197, 85.2298], [89.2892, 85.2298], [93.0089, 78.1272], [77.1986, 42.6168], [93.0089, 7.1038], [89.2892, 0.0012], [3.7197, 0.0012], [0.0000, 7.1038], [16.3704, 42.6168], [0.0000, 78.1272]],
            "edgecolor": "gray",
            "linewidth": 0.8,
            "linestyle": "--",
            "facecolor": "none",
            "alpha": 1.0,
        },
    },
    "corridor_segments": {
        "elevator_link_left": [[27.9029, 46.1681], [27.9029, 42.6168], [27.9029, 39.0655]],
        "elevator_link_right": [[65.1060, 46.1681], [65.1060, 42.6168], [65.1060, 39.0655]],
        "corridor_center_hex": [[31.6226, 42.6168], [44.6446, 13.0209], [48.3643, 13.0209], [61.3863, 42.6168], [48.3643, 72.2101], [44.6446, 72.2101], [31.6226, 42.6168]],
        "corridor_middle_horizontal": [[27.7162, 42.6168], [65.1060, 42.6168]],
        "link_L85": [[34.0415, 58.8327], [37.7612, 56.8194]],
        "link_L86": [[58.9674, 58.8327], [55.2477, 56.8194]],
        "link_L87": [[34.0415, 26.3983], [37.7612, 28.4116]],
        "link_L88": [[58.9674, 26.3983], [55.2477, 28.4116]],
    },
    "location_nodes": {
        "L85": [34.0415, 58.8327],
        "L86": [58.9674, 58.8327],
        "L87": [37.7612, 28.4116],
        "L88": [58.9674, 26.3983],
    },
    "elevators": {
        "E1": [27.9029, 46.1681],
        "E2": [27.9029, 39.0655],
        "E3": [65.1060, 46.1681],
        "E4": [65.1060, 39.0655],
    },
    "labels": {
        "L85": [36.1627, 63.4955],
        "L86": [56.1216, 63.4955],
        "L87": [34.0415, 26.3983],
        "L88": [56.1216, 20.7127],
        "E1": [29.6847, 47.8976],
        "E2": [29.6847, 36.3106],
        "E3": [63.2998, 47.8976],
        "E4": [63.2998, 36.3106],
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


def save_figure(fig, stem: str = "floor5") -> None:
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

    save_figure(fig, "floor5")
    plt.close(fig)


if __name__ == "__main__":
    main()
