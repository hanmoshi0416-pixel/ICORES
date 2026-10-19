"""
Footprint rendering for thesis Figures 7.1 / 8.1.

This renderer is data-driven from data/layout.json rather than the previous
hand-drawn bow-tie approximation. It uses the explicit corridor graph,
location polygons, elevators, and node coordinates so the resulting floor
plans track the thesis figures much more closely.
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import matplotlib.patches as mpatches
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
import numpy as np

try:
    from shapely.geometry import LineString, MultiPolygon, Polygon
    from shapely.ops import unary_union
except ImportError:  # pragma: no cover - safe fallback for bare environments.
    LineString = MultiPolygon = Polygon = None
    unary_union = None


DATA_DIR = Path(__file__).resolve().parent.parent / "data"
MANUAL_FLOOR_DIR = Path(__file__).resolve().parent.parent / "paper_floor_manual"
DEFAULT_LAYOUT = DATA_DIR / "layout.json"
DEFAULT_BUNDLE = DATA_DIR / "hammerfest_case_bundle.json"

FLOOR_LABELS = {
    1: "(a) Floor 1",
    2: "(b) Floor 2",
    3: "(c) Floor 3",
    4: "(d) Footprint of floor 4",
    5: "(e) Floor 5",
}

FIGURE8_TITLE = "Figure 8.1: Footprints of each floor of the case instance"
FIGURE7_TITLE = "Figure 7.1: Footprint with locations and distances"

LOCATION_FILL = "#d8ecef"
LOCATION_EDGE = "#163cff"
WINDOW_EDGE = "#39d12a"
OUTLINE_EDGE = "#a13ab2"
CORRIDOR_COLOR = "#ff3b30"
LOCATION_NODE_FACE = "#ff3b30"
LOCATION_NODE_EDGE = "#ff3b30"
CORRIDOR_NODE_FACE = "white"
CORRIDOR_NODE_EDGE = "#ff3b30"
ELEVATOR_FACE = "#c9c8ff"
ELEVATOR_EDGE = "#4f55ff"
OUTDOOR_EDGE = "#b5b5b5"
OUTDOOR_LABEL_POS = {
    3: (0.73, 0.88, "right"),
    4: (0.18, 0.88, "left"),
}

# Matplotlib ``markersize`` is a linear dimension.  These values are exactly
# half of the former 8 pt location and 7 pt corridor markers so the route
# graph remains legible without crowding the room frontage.
LOCATION_NODE_MARKERSIZE = 4.0
CORRIDOR_NODE_MARKERSIZE = 3.5
ELEVATOR_INNER_MARKERSIZE = 1.75
ROUTE_ZORDER = 30
CORRIDOR_NODE_ZORDER = 31
LOCATION_NODE_ZORDER = 32


def _load_layout(layout_path: str | Path = DEFAULT_LAYOUT) -> dict:
    with open(layout_path, encoding="utf-8") as f:
        return json.load(f)


def _load_window_locations(bundle_path: str | Path = DEFAULT_BUNDLE) -> set[str]:
    with open(bundle_path, encoding="utf-8") as f:
        bundle = json.load(f)
    return {f"L{loc}" for loc in bundle.get("locks", {}).get("window_locations", [])}


WINDOW_LOCATIONS = _load_window_locations()

_MANUAL_FLOOR_CACHE: dict[int, object | None] = {}


def _load_manual_floor_module(floor_id: int):
    if floor_id in _MANUAL_FLOOR_CACHE:
        return _MANUAL_FLOOR_CACHE[floor_id]
    path = MANUAL_FLOOR_DIR / f"floor{floor_id}.py"
    if not path.exists():
        _MANUAL_FLOOR_CACHE[floor_id] = None
        return None
    spec = importlib.util.spec_from_file_location(f"paper_floor_manual.floor{floor_id}", path)
    if spec is None or spec.loader is None:
        _MANUAL_FLOOR_CACHE[floor_id] = None
        return None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    _MANUAL_FLOOR_CACHE[floor_id] = module
    return module


def _draw_floor_manual(
    ax,
    floor_id: int,
    *,
    show_labels: bool = True,
    show_locations: bool = True,
    show_corridors: bool = True,
):
    module = _load_manual_floor_module(floor_id)
    if module is None:
        return False
    geometry = module.canonical_geometry_definition()
    mask = module.floor_specific_masking(geometry)
    if not show_locations:
        mask["region_ids"] = []
        mask["location_ids"] = []
    if not show_corridors:
        mask["corridor_ids"] = []
        mask["elevator_ids"] = []
    if not show_labels:
        mask["label_ids"] = []
        mask["annotation_ids"] = []

    module.draw_boundary(ax, geometry, mask)

    # The hand-authored modules are authoritative for the floor silhouette,
    # not for the operational route graph.  Draw every operational edge from
    # data/layout.json so the figure cannot omit, merge, or invent a route.
    floor_data = _load_layout()["floors"][str(floor_id)]
    if show_corridors:
        elevators = _draw_corridor_graph(
            ax,
            floor_data,
            show_weights=False,
            show_labels=False,
            show_location_links=show_locations,
        )
    else:
        elevators = {k: _t(v["center"]) for k, v in floor_data.get("elevators", {}).items()}
    _draw_elevators(ax, elevators, show_labels=show_labels)
    if show_locations:
        _draw_location_nodes(ax, floor_data, show_labels=False)
    if show_labels:
        module.draw_labels(ax, geometry, mask)

    ax.set_xlim(-4, 104)
    ax.set_ylim(-4, 104)
    ax.set_aspect("equal")
    ax.axis("off")
    return True


def draw_manual_floor_template(
    ax,
    floor_id: int,
    *,
    show_labels: bool = False,
    show_locations: bool = True,
    show_corridors: bool = True,
) -> bool:
    """
    Draw the user-curated thesis-like floor template if a manual floor script exists.

    This is used both by Figure 8.1 and by the Stage-2 layout renderer so the
    optimization-result visualizations sit on top of the same manually adjusted
    topology template.
    """
    return _draw_floor_manual(
        ax,
        floor_id,
        show_labels=show_labels,
        show_locations=show_locations,
        show_corridors=show_corridors,
    )


def _t(point):
    x, y = point
    return float(x), float(y)


def _poly_t(points):
    return [_t(p) for p in points]


def _poly_centroid(points):
    arr = np.asarray(points, dtype=float)
    return float(arr[:, 0].mean()), float(arr[:, 1].mean())


def _polygon_geometry(points):
    if Polygon is None:
        return None
    return Polygon(points)


def _union_polygons(polygons):
    if unary_union is None:
        return None
    shapes = [_polygon_geometry(poly) for poly in polygons]
    shapes = [s for s in shapes if s is not None and not s.is_empty]
    if not shapes:
        return None
    return unary_union(shapes)


def _draw_union_outline(ax, union_geom):
    if union_geom is None:
        return
    geoms = union_geom.geoms if isinstance(union_geom, MultiPolygon) else [union_geom]
    for geom in geoms:
        coords = [_t(pt) for pt in list(geom.exterior.coords)]
        xs = [p[0] for p in coords]
        ys = [p[1] for p in coords]
        ax.plot(xs, ys, color=OUTLINE_EDGE, linewidth=1.0, zorder=1.8)


def _draw_outdoor_hull(ax, union_geom, *, label=None, floor_id=None):
    if union_geom is None:
        return
    hull = union_geom.convex_hull
    if hull.is_empty:
        return
    cx, cy = hull.centroid.x, hull.centroid.y
    scale = 1.22
    coords = []
    for x, y in list(hull.exterior.coords):
        coords.append((cx + (x - cx) * scale, cy + (y - cy) * scale))
    tcoords = [_t(pt) for pt in coords]
    xs = [p[0] for p in tcoords]
    ys = [p[1] for p in tcoords]
    ax.plot(xs, ys, color=OUTDOOR_EDGE, linewidth=1.0, linestyle=(0, (6, 5)), zorder=0.5)
    if label:
        if floor_id in OUTDOOR_LABEL_POS:
            lx, ly, ha = OUTDOOR_LABEL_POS[floor_id]
            ax.text(
                lx,
                ly,
                label,
                fontsize=11,
                ha=ha,
                va="center",
                color="black",
                zorder=0.6,
                transform=ax.transAxes,
            )
            return
        else:
            lx = min(x for x, _ in tcoords) + 0.22 * (max(x for x, _ in tcoords) - min(x for x, _ in tcoords))
            ly = max(y for _, y in tcoords) - 0.15 * (max(y for _, y in tcoords) - min(y for _, y in tcoords))
        ax.text(lx, ly, label, fontsize=11, ha="left", va="center", color="black", zorder=0.6)


def _shared_exterior_length(union_geom, p0, p1):
    if union_geom is None or LineString is None:
        return 0.0
    seg = LineString([p0, p1])
    inter = seg.intersection(union_geom.boundary)
    return getattr(inter, "length", 0.0)


def _draw_location_polygons(ax, floor_data):
    polygons = [obj["polygon"] for obj in floor_data["locations"].values()]
    union_geom = _union_polygons(polygons)
    for loc_id, obj in floor_data["locations"].items():
        poly = obj["polygon"]
        tpoly = _poly_t(poly)
        ax.add_patch(
            mpatches.Polygon(
                tpoly,
                closed=True,
                facecolor=LOCATION_FILL,
                edgecolor=LOCATION_EDGE,
                linewidth=1.0,
                zorder=1.0,
            )
        )
        if loc_id in WINDOW_LOCATIONS:
            ring = poly + [poly[0]]
            for p0, p1 in zip(ring[:-1], ring[1:]):
                plen = float(np.linalg.norm(np.asarray(p0) - np.asarray(p1)))
                if plen <= 0:
                    continue
                ext_len = _shared_exterior_length(union_geom, p0, p1)
                if ext_len >= 0.9 * plen:
                    x0, y0 = _t(p0)
                    x1, y1 = _t(p1)
                    ax.plot([x0, x1], [y0, y1], color=WINDOW_EDGE, linewidth=1.3, zorder=1.4)
    _draw_union_outline(ax, union_geom)
    return union_geom


def _draw_location_nodes(ax, floor_data, *, show_labels=True):
    for loc_id, obj in floor_data["locations"].items():
        x, y = _t(obj["center"])
        ax.plot(
            x,
            y,
            "o",
            markersize=LOCATION_NODE_MARKERSIZE,
            markerfacecolor=LOCATION_NODE_FACE,
            markeredgecolor=LOCATION_NODE_EDGE,
            markeredgewidth=0.5,
            zorder=LOCATION_NODE_ZORDER,
            gid=f"node:location:{loc_id}",
        )
        if show_labels:
            tx, ty = _poly_centroid(obj["polygon"])
            dx = tx - x
            dy = ty - y
            dist = float(np.hypot(dx, dy))
            if dist < 0.8:
                dx = 0.0
                dy = 1.0 if ty <= y else -1.0
                dist = 1.0
            tx = tx + 0.55 * dx / dist
            ty = ty + 0.55 * dy / dist
            ax.text(tx, ty, loc_id, fontsize=8, ha="center", va="center", color="black", zorder=4.2)


def _draw_corridor_graph(
    ax,
    floor_data,
    *,
    show_weights=False,
    show_labels=False,
    show_location_links=True,
):
    corridors = {k: _t(v["center"]) for k, v in floor_data["corridors"].items()}
    corridor_edges = floor_data.get("corridor_connections", [])

    for a, b in corridor_edges:
        if a not in corridors or b not in corridors:
            continue
        (x0, y0), (x1, y1) = corridors[a], corridors[b]
        ax.plot(
            [x0, x1],
            [y0, y1],
            color=CORRIDOR_COLOR,
            linewidth=1.0,
            zorder=ROUTE_ZORDER,
            gid=f"route:corridor:{a}:{b}",
        )
        if show_weights:
            w = int(round(np.hypot(x1 - x0, y1 - y0)))
            if w > 0:
                ax.text((x0 + x1) / 2, (y0 + y1) / 2 + 0.18, str(w), fontsize=6, color=CORRIDOR_COLOR, ha="center", zorder=5)

    for loc_id, corr_id in (
        floor_data.get("location_corridor_links", []) if show_location_links else []
    ):
        loc = floor_data["locations"].get(loc_id)
        corr = corridors.get(corr_id)
        if loc is None or corr is None:
            continue
        x0, y0 = _t(loc["center"])
        x1, y1 = corr
        ax.plot(
            [x0, x1],
            [y0, y1],
            color=CORRIDOR_COLOR,
            linewidth=0.9,
            zorder=ROUTE_ZORDER,
            gid=f"route:location:{loc_id}:{corr_id}",
        )
        if show_weights:
            w = int(round(np.hypot(x1 - x0, y1 - y0)))
            if w > 0:
                ax.text((x0 + x1) / 2, (y0 + y1) / 2 + 0.14, str(w), fontsize=5.5, color=CORRIDOR_COLOR, ha="center", zorder=5)

    elevators = {k: _t(v["center"]) for k, v in floor_data["elevators"].items()}
    for elev_id, corr_id in floor_data.get("elevator_corridor_links", []):
        elev = elevators.get(elev_id)
        corr = corridors.get(corr_id)
        if elev is None or corr is None:
            continue
        x0, y0 = elev
        x1, y1 = corr
        ax.plot(
            [x0, x1],
            [y0, y1],
            color=CORRIDOR_COLOR,
            linewidth=0.9,
            zorder=ROUTE_ZORDER,
            gid=f"route:elevator:{elev_id}:{corr_id}",
        )

    for corr_id, (x, y) in corridors.items():
        ax.plot(
            x,
            y,
            "o",
            markersize=CORRIDOR_NODE_MARKERSIZE,
            markerfacecolor=CORRIDOR_NODE_FACE,
            markeredgecolor=CORRIDOR_NODE_EDGE,
            markeredgewidth=0.7,
            zorder=CORRIDOR_NODE_ZORDER,
            gid=f"node:corridor:{corr_id}",
        )
        if show_labels:
            ax.text(x + 0.14, y + 0.14, corr_id, fontsize=7, color=CORRIDOR_COLOR, ha="left", va="bottom", zorder=5)

    return elevators


def _draw_elevators(ax, elevators, *, show_labels=False):
    for elev_id, (x, y) in elevators.items():
        ax.plot(
            x,
            y,
            "o",
            markersize=CORRIDOR_NODE_MARKERSIZE,
            markerfacecolor="white",
            markeredgecolor=ELEVATOR_EDGE,
            markeredgewidth=0.8,
            zorder=LOCATION_NODE_ZORDER + 1,
            gid=f"node:elevator:{elev_id}:outer",
        )
        ax.plot(
            x,
            y,
            "o",
            markersize=ELEVATOR_INNER_MARKERSIZE,
            markerfacecolor="white",
            markeredgecolor=ELEVATOR_EDGE,
            markeredgewidth=0.65,
            zorder=LOCATION_NODE_ZORDER + 2,
            gid=f"node:elevator:{elev_id}:inner",
        )
        if show_labels:
            ax.text(
                x,
                y + 0.55,
                elev_id,
                fontsize=7,
                ha="center",
                va="bottom",
                color=ELEVATOR_EDGE,
                zorder=LOCATION_NODE_ZORDER + 3,
            )


def _floor_limits(floor_data, union_geom):
    xs = []
    ys = []
    for obj in floor_data["locations"].values():
        tpoly = _poly_t(obj["polygon"])
        xs.extend([p[0] for p in tpoly])
        ys.extend([p[1] for p in tpoly])
    for obj in floor_data["corridors"].values():
        x, y = _t(obj["center"])
        xs.append(x)
        ys.append(y)
    for obj in floor_data["elevators"].values():
        x, y = _t(obj["center"])
        xs.append(x)
        ys.append(y)
    if union_geom is not None:
        ux, uy = zip(*[_t(pt) for pt in list(union_geom.convex_hull.exterior.coords)])
        xs.extend(ux)
        ys.extend(uy)
    pad_x = max(1.4, 0.08 * (max(xs) - min(xs)))
    pad_y = max(1.8, 0.12 * (max(ys) - min(ys)))
    return (min(xs) - pad_x, max(xs) + pad_x), (min(ys) - pad_y, max(ys) + pad_y)


def draw_floor(
    ax,
    floor_id,
    *,
    layout_path: str | Path = DEFAULT_LAYOUT,
    show_weights: bool = False,
    show_labels: bool = True,
    show_locations: bool = True,
    show_corridors: bool = True,
    show_legend: bool = False,
):
    if not show_weights:
        used_manual = _draw_floor_manual(
            ax,
            floor_id,
            show_labels=show_labels,
            show_locations=show_locations,
            show_corridors=show_corridors,
        )
        if used_manual:
            ax.text(
                0.5,
                -0.08,
                FLOOR_LABELS.get(floor_id, f"Floor {floor_id}"),
                transform=ax.transAxes,
                ha="center",
                va="top",
                fontsize=16,
                fontfamily="serif",
            )
            if show_legend:
                legend_items = [
                    Line2D([0], [0], color=CORRIDOR_COLOR, linewidth=1.1, label="Corridor"),
                    Line2D([0], [0], marker="o", color="w", markerfacecolor=LOCATION_NODE_FACE, markeredgecolor=LOCATION_NODE_EDGE, markersize=8, label="Location node"),
                    Line2D([0], [0], marker="o", color="w", markerfacecolor=CORRIDOR_NODE_FACE, markeredgecolor=CORRIDOR_NODE_EDGE, markersize=8, label="Corridor node"),
                    Line2D([0], [0], marker="o", color="w", markerfacecolor=ELEVATOR_FACE, markeredgecolor=ELEVATOR_EDGE, markersize=10, label="Elevator"),
                ]
                ax.legend(handles=legend_items, loc="center left", bbox_to_anchor=(1.02, 0.5), frameon=False, fontsize=10)
            return

    layout = _load_layout(layout_path)
    floor_data = layout["floors"][str(floor_id)]

    union_geom = _draw_location_polygons(ax, floor_data) if show_locations else _union_polygons(
        [obj["polygon"] for obj in floor_data["locations"].values()]
    )
    if floor_id >= 3:
        _draw_outdoor_hull(ax, union_geom, label="Outdoor Area" if floor_id in (3, 4) else None, floor_id=floor_id)

    elevators = {}
    if show_corridors:
        elevators = _draw_corridor_graph(ax, floor_data, show_weights=show_weights, show_labels=show_labels)
    else:
        elevators = {k: _t(v["center"]) for k, v in floor_data["elevators"].items()}
    _draw_elevators(ax, elevators, show_labels=show_labels)
    if show_locations:
        _draw_location_nodes(ax, floor_data, show_labels=show_labels)

    (xmin, xmax), (ymin, ymax) = _floor_limits(floor_data, union_geom)
    ax.set_xlim(xmin, xmax)
    ax.set_ylim(ymin, ymax)
    ax.set_aspect("equal")
    ax.axis("off")
    ax.text(
        0.5,
        -0.08,
        FLOOR_LABELS.get(floor_id, f"Floor {floor_id}"),
        transform=ax.transAxes,
        ha="center",
        va="top",
        fontsize=16,
        fontfamily="serif",
    )

    if show_legend:
        legend_items = [
            Line2D([0], [0], color=CORRIDOR_COLOR, linewidth=1.1, label="Corridor"),
            Line2D([0], [0], marker="o", color="w", markerfacecolor=LOCATION_NODE_FACE, markeredgecolor=LOCATION_NODE_EDGE, markersize=8, label="Location node"),
            Line2D([0], [0], marker="o", color="w", markerfacecolor=CORRIDOR_NODE_FACE, markeredgecolor=CORRIDOR_NODE_EDGE, markersize=8, label="Corridor node"),
            Line2D([0], [0], marker="o", color="w", markerfacecolor=ELEVATOR_FACE, markeredgecolor=ELEVATOR_EDGE, markersize=10, label="Elevator"),
        ]
        ax.legend(handles=legend_items, loc="center left", bbox_to_anchor=(1.02, 0.5), frameon=False, fontsize=10)


def draw_all_floors(outpath, figsize=(14, 16), *, layout_path: str | Path = DEFAULT_LAYOUT):
    fig = plt.figure(figsize=figsize)
    axes = [fig.add_subplot(3, 2, i) for i in range(1, 5)]
    axes.append(fig.add_subplot(3, 2, (5, 6)))

    for idx, fid in enumerate([1, 2, 3, 4, 5]):
        draw_floor(
            axes[idx],
            fid,
            layout_path=layout_path,
            show_weights=False,
            show_labels=True,
            show_locations=True,
            show_corridors=True,
            show_legend=False,
        )

    fig.suptitle(FIGURE8_TITLE, fontsize=15, fontfamily="serif", y=0.985)
    fig.tight_layout(rect=[0.02, 0.02, 0.98, 0.97])
    fig.savefig(outpath, dpi=200, bbox_inches="tight")
    plt.close(fig)
    return outpath


def draw_figure_7_1(outpath, figsize=(10, 8), *, layout_path: str | Path = DEFAULT_LAYOUT):
    fig, ax = plt.subplots(figsize=figsize)
    draw_floor(
        ax,
        1,
        layout_path=layout_path,
        show_weights=True,
        show_labels=True,
        show_locations=True,
        show_corridors=True,
    )
    ax.text(
        0.5,
        1.02,
        FIGURE7_TITLE,
        transform=ax.transAxes,
        ha="center",
        va="bottom",
        fontsize=14,
        fontfamily="serif",
    )
    fig.tight_layout()
    fig.savefig(outpath, dpi=200, bbox_inches="tight")
    plt.close(fig)
    return outpath
