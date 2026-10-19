"""
Layout rendering for Stage 2 results using the polygon geometry in data/layout.json.

Two rendering modes are supported:
- ``audit`` keeps the high-contrast, legend-heavy reviewer style
- ``paper`` renders on a fixed thesis-like template so new solution.json files can
  be visualized in a layout much closer to Figure 8.4 / Appendix D
"""
from __future__ import annotations

import json
import colorsys
from functools import lru_cache
from pathlib import Path

import matplotlib.colors as mcolors
import matplotlib.patches as mpatches
import matplotlib.patheffects as pe
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.gridspec import GridSpec
from matplotlib.path import Path as MplPath

import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from hammerfest.data import Instance
from scripts.sync_layout_from_manual_floors import FLOOR_REGION_TO_LOCATION
from visualizations.floor_plans import draw_manual_floor_template

try:
    from shapely.geometry import GeometryCollection, LineString, MultiPolygon, Point, Polygon
    from shapely.ops import unary_union
except Exception:  # pragma: no cover - optional fallback for environments without shapely
    GeometryCollection = None
    LineString = None
    MultiPolygon = None
    Point = None
    Polygon = None
    unary_union = None


LAYOUT_JSON = Path(__file__).resolve().parent.parent / "data" / "layout.json"
SHARED_BOUNDARY_COLOR = "#d3d3d3"
LOCATION_REGION_BY_FLOOR = {
    floor_id: {int(loc_name[1:]): region_id for loc_name, region_id in region_map.items()}
    for floor_id, region_map in FLOOR_REGION_TO_LOCATION.items()
}

DISTINCT_FLOOR_PALETTE = [
    "#D81B60",
    "#1E88E5",
    "#FFC107",
    "#004D40",
    "#8E24AA",
    "#43A047",
    "#FB8C00",
    "#3949AB",
    "#E53935",
    "#00897B",
    "#6D4C41",
    "#C0CA33",
    "#5E35B1",
    "#039BE5",
    "#F4511E",
    "#7CB342",
    "#00ACC1",
    "#AD1457",
    "#546E7A",
    "#EF6C00",
    "#2E7D32",
    "#1565C0",
    "#9E9D24",
    "#C2185B",
]

PAPER_SOFT_PALETTE = [
    "#f6a25d",
    "#7fc7d8",
    "#c9dd74",
    "#d9a6c7",
    "#c6d7a4",
    "#c9a6df",
    "#efd46c",
    "#8ac8a6",
    "#e8b98e",
    "#9bc6e8",
    "#d7c0a2",
    "#a9d4c0",
    "#f0b0a8",
    "#b7d77b",
    "#b8b8ea",
    "#f5c66b",
]

HATCH_PATTERNS = [
    "/",
    "\\",
    "|",
    "-",
    "+",
    "x",
    "o",
    ".",
    "//",
    "\\\\",
    "||",
    "--",
    "++",
    "xx",
    "oo",
    "..",
    "/.",
    "\\.",
    "x.",
    "+.",
    "o.",
    "*",
    "**",
    "O",
]

THESIS_LABELS = {
    1: "Emergency\nDepartment",
    2: "Observation",
    3: "Emergency (2)",
    4: "Imaging",
    5: "Imaging support",
    6: "Reception",
    7: "Centre of\nLearning",
    8: "Cafeteria",
    9: "Hospital\nministry",
    10: "Personnel Service",
    11: "Laboratories",
    12: "Storage, kitchen",
    13: "Waste",
    14: "Bed handling",
    15: "IT, medTek, MOMD",
    16: "Ambulance f1",
    17: "Ambulance f2",
    18: "Day Surgery",
    19: "Office\nworkspace (1)",
    20: "Office\nworkspace (2)",
    21: "Office\nworkspace (3)",
    22: "Meeting rooms\nEmployee Areas\nSupport Rooms",
    23: "Clinical Office\nPolyclinic",
    24: "Clinical Office ER",
    25: "Clinical Office\nImaging",
    26: "Clinical Office\nBed wards",
    27: "Clinical Off.\nIntensive",
    28: "Operation",
    29: "Pre op.",
    30: "Post op.",
    31: "Sterile central",
    32: "Intensive Care",
    33: "Intensive\nSupport",
    34: "Polyclinic - Endoscopy",
    35: "Polyclinic\nExpedition",
    36: "Polyclinic\nSomatics",
    37: "Polyclinic\nOphthalmology",
    38: "Polyclinic\nGynecology",
    39: "Polyclinic\nLung/Cardio",
    40: "Polyclinic\nMental Health",
    41: "Polyclinic\nInjury",
    42: "Polyclinic\nSupport",
    43: "Polyclinic\nOtorhinolaryngology",
    44: "Oncological day\nunit (1)",
    45: "Oncological day (2)",
    46: "Education",
    47: "Research",
    48: "Bed Ward Medical (1)",
    49: "Bed Ward Medical (2)",
    50: "Bed Wards - Orthopedics/Surgery",
    51: "Bed Wards\nGyn",
    52: "Patient Hotel",
    53: "Bed Wards\nChildren",
    54: "Child\nHabilitation",
    55: "Obstetrics",
    56: "Physio, Occ.\nTherapy, Nutr (1)",
    57: "Physio, Occ.\nTherapy, Nutr (2)",
}

CALLOUT_FUNCTIONS = {16, 17}
PAPER_PANEL_CAPTIONS = {
    1: "(a) Floor 1",
    2: "(b) Floor 2",
    3: "(c) Floor 3",
    4: "(d) Floor 4",
    5: "(e) Floor 5",
}
OUTDOOR_LABEL_POS = {
    3: (0.73, 0.88, "right"),
    4: (0.18, 0.88, "left"),
}


def _blend_with_white(color: str, weight: float = 0.0) -> tuple[float, float, float, float]:
    rgb = np.array(mcolors.to_rgb(color), dtype=float)
    mixed = rgb * (1.0 - weight) + np.ones(3) * weight
    return (float(mixed[0]), float(mixed[1]), float(mixed[2]), 1.0)


def _audit_palette_color(index: int, floor_id: int) -> tuple[float, float, float, float]:
    base = DISTINCT_FLOOR_PALETTE[(index + (floor_id - 1) * 3) % len(DISTINCT_FLOOR_PALETTE)]
    rgba = _blend_with_white(base, 0.0)
    h, l, s = colorsys.rgb_to_hls(rgba[0], rgba[1], rgba[2])
    # Keep colors saturated; only a tiny floor-dependent shift avoids exact reuse.
    l = min(0.62, max(0.29, l + (floor_id - 3) * 0.01))
    r, g, b = colorsys.hls_to_rgb(h, l, max(0.82, s))
    return (r, g, b, 1.0)


def _paper_palette_color(index: int, floor_id: int) -> tuple[float, float, float, float]:
    base = DISTINCT_FLOOR_PALETTE[(index + (floor_id - 1) * 2) % len(DISTINCT_FLOOR_PALETTE)]
    rgba = _blend_with_white(base, 0.14)
    h, l, s = colorsys.rgb_to_hls(rgba[0], rgba[1], rgba[2])
    l = min(0.78, max(0.44, l + (floor_id - 3) * 0.01))
    s = min(0.84, max(0.58, s))
    r, g, b = colorsys.hls_to_rgb(h, l, s)
    return (r, g, b, 1.0)


def _make_color_map(
    inst: Instance,
    placements: dict[int, list[int]],
    centers: dict[int, int],
    style: str = "paper",
) -> dict[int, tuple[float, float, float, float]]:
    color_map: dict[int, tuple[float, float, float, float]] = {}
    functions_by_floor: dict[int, list[int]] = {}
    for function_id in sorted(set(placements) | set(centers)):
        locs = placements.get(function_id, [])
        floor = None
        for loc in locs:
            floor = inst.floor_of.get(loc)
            if floor is not None:
                break
        if floor is None and function_id in centers:
            floor = inst.floor_of.get(centers[function_id])
        if floor is None:
            continue
        functions_by_floor.setdefault(floor, []).append(function_id)

    for floor_id, floor_functions in sorted(functions_by_floor.items()):
        ordered = sorted(floor_functions, key=lambda f: (-inst.area_function.get(f, 0), f))
        for idx, function_id in enumerate(ordered):
            if style == "audit":
                color_map[function_id] = _audit_palette_color(idx, floor_id)
            else:
                color_map[function_id] = _paper_palette_color(idx, floor_id)
    return color_map


def _make_hatch_map(
    inst: Instance,
    placements: dict[int, list[int]],
    centers: dict[int, int],
    style: str = "paper",
) -> dict[int, str]:
    hatch_map: dict[int, str] = {}
    functions_by_floor: dict[int, list[int]] = {}
    for function_id in sorted(set(placements) | set(centers)):
        locs = placements.get(function_id, [])
        floor = None
        for loc in locs:
            floor = inst.floor_of.get(loc)
            if floor is not None:
                break
        if floor is None and function_id in centers:
            floor = inst.floor_of.get(centers[function_id])
        if floor is None:
            continue
        functions_by_floor.setdefault(floor, []).append(function_id)

    for floor_id, floor_functions in sorted(functions_by_floor.items()):
        ordered = sorted(floor_functions, key=lambda f: (-inst.area_function.get(f, 0), f))
        for idx, function_id in enumerate(ordered):
            hatch_map[function_id] = HATCH_PATTERNS[idx % len(HATCH_PATTERNS)]
    return hatch_map


def _edge_color(rgba) -> tuple[float, float, float, float]:
    rgb = np.array(rgba[:3])
    darker = np.clip(rgb * 0.42, 0, 1)
    return (float(darker[0]), float(darker[1]), float(darker[2]), 1.0)


def _split_color(rgba) -> tuple[float, float, float, float]:
    rgb = np.array(rgba[:3])
    lighter = np.clip(rgb * 0.55 + 0.40, 0, 1)
    return (float(lighter[0]), float(lighter[1]), float(lighter[2]), 0.98)


def _hatch_color(rgba) -> tuple[float, float, float, float]:
    rgb = np.array(rgba[:3], dtype=float)
    luminance = float(np.dot(rgb, np.array([0.2126, 0.7152, 0.0722])))
    if luminance < 0.48:
        return (1.0, 1.0, 1.0, 0.82)
    return (0.12, 0.12, 0.12, 0.72)


@lru_cache(maxsize=1)
def _layout_data() -> dict:
    return json.loads(LAYOUT_JSON.read_text(encoding="utf-8"))


def _floor_data(floor_id: int) -> dict:
    return _layout_data()["floors"][str(floor_id)]


def _location_name(loc: int) -> str:
    return f"L{int(loc)}"


def _location_polygon(floor_id: int, loc: int) -> np.ndarray | None:
    loc_data = _floor_data(floor_id).get("locations", {}).get(_location_name(loc))
    if not loc_data:
        return None
    return np.asarray(loc_data["polygon"], dtype=float)


def _location_center(floor_id: int, loc: int) -> tuple[float, float] | None:
    loc_data = _floor_data(floor_id).get("locations", {}).get(_location_name(loc))
    if not loc_data:
        return None
    x, y = loc_data["center"]
    return float(x), float(y)


def _location_region_id(floor_id: int, loc: int) -> str | None:
    return LOCATION_REGION_BY_FLOOR.get(floor_id, {}).get(loc)


def _corridor_frontage(floor_id: int, loc: int, poly: np.ndarray):
    """Return the wall edge facing the corridor linked to a location.

    The layout data explicitly links every location node to a corridor node.
    The frontage is the nearest polygon edge to that corridor node; a longer
    edge wins numerical ties at bevelled corners. Its tangent is the axis used
    to place co-occupants side by side, so each receives corridor frontage.
    """
    floor = _floor_data(floor_id)
    name = _location_name(loc)
    corridor_ids = [c for l, c in floor.get("location_corridor_links", []) if l == name]
    points = [np.asarray(floor["corridors"][c]["center"], dtype=float)
              for c in corridor_ids if c in floor.get("corridors", {})]
    if len(poly) < 2:
        return None
    if not points and LineString is not None:
        # Central hub locations can be traversed by a modeled corridor instead
        # of having one boundary wall linked to it (L26 on floor 1). Use the
        # corridor segment inside the cell as a multi-sided frontage reference.
        base=_polygon_to_geom(poly)
        internal=[]
        for a,b in floor.get("corridor_connections",[]):
            if a not in floor.get("corridors",{}) or b not in floor.get("corridors",{}):
                continue
            line=LineString([floor["corridors"][a]["center"],floor["corridors"][b]["center"]])
            intersection=base.intersection(line)
            for part in getattr(intersection,"geoms",[intersection]):
                if getattr(part,"length",0)>1e-7 and hasattr(part,"coords"):
                    coords=np.asarray(part.coords,dtype=float)
                    internal.append((float(part.length),a,b,coords[0],coords[-1]))
        if internal:
            length,a,b,edge_a,edge_b=max(internal,key=lambda item:item[0])
            axis=(edge_b-edge_a)/float(np.linalg.norm(edge_b-edge_a))
            if axis[0]<-1e-9 or (abs(axis[0])<=1e-9 and axis[1]<0):
                axis=-axis
            return {"axis":axis,"edge":np.vstack([edge_a,edge_b]),
                    "corridor_ids":[a,b],"distance":0.0,"length":length,
                    "kind":"interior_corridor_centerline"}
        return None
    if not points:
        return None

    def point_segment_distance(point, a, b):
        vector = b - a
        denom = float(vector @ vector)
        if denom <= 1e-12:
            return float(np.linalg.norm(point-a))
        ratio = min(1.0, max(0.0, float((point-a) @ vector) / denom))
        return float(np.linalg.norm(point - (a + ratio*vector)))

    closed = np.vstack([poly, poly[0]])
    candidates = []
    for index, (a, b) in enumerate(zip(closed[:-1], closed[1:])):
        vector = np.asarray(b-a, dtype=float)
        length = float(np.linalg.norm(vector))
        if length <= 1e-9:
            continue
        distance = min(point_segment_distance(point, a, b) for point in points)
        candidates.append((distance, -length, index, np.asarray(a,float), np.asarray(b,float)))
    if not candidates:
        return None
    minimum = min(item[0] for item in candidates)
    # A corridor link can terminate at a bevelled vertex. Treat effectively
    # equal distances as a tie and choose the usable, longer wall face.
    tolerance = max(1e-6, 1e-4 * max(np.ptp(poly[:,0]), np.ptp(poly[:,1]), 1.0))
    distance, neg_length, index, a, b = min(
        (item for item in candidates if item[0] <= minimum+tolerance),
        key=lambda item: (item[1], item[0], item[2]),
    )
    axis = (b-a)/float(np.linalg.norm(b-a))
    if axis[0] < -1e-9 or (abs(axis[0]) <= 1e-9 and axis[1] < 0):
        axis = -axis
    return {
        "axis": axis,
        "edge": np.vstack([a,b]),
        "corridor_ids": corridor_ids,
        "distance": distance,
        "length": -neg_length,
        "kind": "boundary_wall",
    }


def _polygon_area(poly: np.ndarray) -> float:
    x = poly[:, 0]
    y = poly[:, 1]
    return float(abs(np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1))) / 2.0)


def _function_name(inst: Instance, function_id: int) -> str:
    for row in getattr(inst, "_function_list", []):
        if row.get("id") == function_id:
            return str(row.get("name", f"Fn {function_id}"))
    return f"Fn {function_id}"


def _function_label(inst: Instance, function_id: int) -> str:
    label = THESIS_LABELS.get(function_id)
    if label:
        return label
    raw = _function_name(inst, function_id)
    raw = raw.replace(" - ", "\n").replace("/", " / ")
    return raw


def _legend_label(inst: Instance, function_id: int) -> str:
    return f"F{function_id} {_function_label(inst, function_id).replace(chr(10), ' ')}"


def _floor_bounds(floor_id: int, pad: float = 1.25) -> tuple[float, float, float, float]:
    floor = _floor_data(floor_id)
    xs: list[float] = []
    ys: list[float] = []
    for loc_data in floor.get("locations", {}).values():
        for x, y in loc_data["polygon"]:
            xs.append(float(x))
            ys.append(float(y))
    for corridor in floor.get("corridors", {}).values():
        x, y = corridor["center"]
        xs.append(float(x))
        ys.append(float(y))
    for elevator in floor.get("elevators", {}).values():
        x, y = elevator["center"]
        xs.append(float(x))
        ys.append(float(y))
    return min(xs) - pad, max(xs) + pad, min(ys) - pad, max(ys) + pad


def _polygon_to_geom(poly: np.ndarray):
    if Polygon is None:
        return None
    geom = Polygon(poly)
    if not geom.is_valid:
        geom = geom.buffer(0)
    return geom if not geom.is_empty else None


def _axis_from_polygon(poly: np.ndarray) -> np.ndarray:
    if len(poly) < 2:
        return np.array([1.0, 0.0])

    best_vec = None
    best_len = -1.0
    closed = np.vstack([poly, poly[0]])
    for p1, p2 in zip(closed[:-1], closed[1:]):
        vec = np.asarray(p2 - p1, dtype=float)
        length = float(np.linalg.norm(vec))
        if length > best_len:
            best_len = length
            best_vec = vec

    if best_vec is None or best_len <= 1e-9:
        centered = poly - poly.mean(axis=0, keepdims=True)
        _, _, vh = np.linalg.svd(centered, full_matrices=False)
        axis = np.asarray(vh[0], dtype=float)
    else:
        axis = np.asarray(best_vec / best_len, dtype=float)

    if axis[0] < -1e-9 or (abs(axis[0]) <= 1e-9 and axis[1] < 0):
        axis = -axis
    return axis


def _oriented_normal_from_longest_edge(poly: np.ndarray) -> np.ndarray:
    """
    For triangular/trapezoidal room cells, prefer cuts parallel to the broad/base edge.

    The renderer works with an ``axis`` whose orthogonal direction becomes the visible
    split line. For small wedge-like cells we therefore want the axis to point from the
    broad base toward the apex/interior, so the resulting boundaries stay parallel to
    the dominant wall edge instead of producing awkward corner slivers.
    """
    if len(poly) < 2:
        return np.array([0.0, 1.0])

    closed = np.vstack([poly, poly[0]])
    best_idx = 0
    best_len = -1.0
    for idx, (p1, p2) in enumerate(zip(closed[:-1], closed[1:])):
        length = float(np.linalg.norm(np.asarray(p2 - p1, dtype=float)))
        if length > best_len:
            best_len = length
            best_idx = idx

    p1 = np.asarray(closed[best_idx], dtype=float)
    p2 = np.asarray(closed[best_idx + 1], dtype=float)
    edge = p2 - p1
    norm = float(np.linalg.norm(edge))
    if norm <= 1e-9:
        return np.array([0.0, 1.0])

    edge = edge / norm
    normal = np.array([-edge[1], edge[0]], dtype=float)
    midpoint = 0.5 * (p1 + p2)
    reference = np.mean(poly, axis=0)
    if float((reference - midpoint) @ normal) < 0:
        normal = -normal
    if normal[0] < -1e-9 or (abs(normal[0]) <= 1e-9 and normal[1] < 0):
        normal = -normal
    return normal


def _split_axis_for_location(floor_id: int, loc: int, poly: np.ndarray) -> np.ndarray:
    region_id = _location_region_id(floor_id, loc) or ""
    major_axis = _axis_from_polygon(poly)

    if region_id.startswith("location_region_"):
        return _oriented_normal_from_longest_edge(poly)
    if region_id.endswith("_cap") or region_id.startswith("roof_box"):
        return np.array([1.0, 0.0])
    if "_wing" in region_id or "_band" in region_id:
        return major_axis
    if region_id.startswith("center_atrium"):
        return np.array([0.0, 1.0])
    return major_axis


def _projection_bounds(poly: np.ndarray, axis: np.ndarray) -> tuple[float, float, float, float]:
    normal = np.array([-axis[1], axis[0]])
    s = poly @ axis
    t = poly @ normal
    return float(s.min()), float(s.max()), float(t.min()), float(t.max())


def _half_plane_geom(axis: np.ndarray, threshold: float, bounds: tuple[float, float, float, float], *, lower: bool):
    if Polygon is None:
        return None
    s_min, s_max, t_min, t_max = bounds
    span = max(s_max - s_min, t_max - t_min, 1.0)
    margin = span * 4.0 + 4.0
    normal = np.array([-axis[1], axis[0]])

    if lower:
        corners_st = [
            (s_min - margin, t_min - margin),
            (threshold, t_min - margin),
            (threshold, t_max + margin),
            (s_min - margin, t_max + margin),
        ]
    else:
        corners_st = [
            (threshold, t_min - margin),
            (s_max + margin, t_min - margin),
            (s_max + margin, t_max + margin),
            (threshold, t_max + margin),
        ]

    coords = [tuple(float(s) * axis + float(t) * normal) for s, t in corners_st]
    geom = Polygon(coords)
    if not geom.is_valid:
        geom = geom.buffer(0)
    return geom


def _prefix_clip(geom, axis: np.ndarray, threshold: float, bounds: tuple[float, float, float, float]):
    if geom is None or Polygon is None:
        return None
    clipped = geom.intersection(_half_plane_geom(axis, threshold, bounds, lower=True))
    if hasattr(clipped, "is_valid") and not clipped.is_valid:
        clipped = clipped.buffer(0)
    return clipped if not clipped.is_empty else None


def _threshold_for_area(geom, axis: np.ndarray, bounds: tuple[float, float, float, float], target_area: float) -> float:
    s_min, s_max, _, _ = bounds
    lo = s_min
    hi = s_max
    for _ in range(44):
        mid = 0.5 * (lo + hi)
        clipped = _prefix_clip(geom, axis, mid, bounds)
        area = float(getattr(clipped, "area", 0.0))
        if area < target_area:
            lo = mid
        else:
            hi = mid
    return hi


def _function_sort_point(
    floor_id: int,
    function_id: int,
    floor_locs: list[int],
    centers: dict[int, int],
) -> np.ndarray:
    center_loc = centers.get(function_id)
    if center_loc is not None and center_loc in floor_locs:
        center_xy = _location_center(floor_id, center_loc)
        if center_xy is not None:
            return np.asarray(center_xy, dtype=float)

    coords = []
    for loc in floor_locs:
        center_xy = _location_center(floor_id, loc)
        if center_xy is not None:
            coords.append(np.asarray(center_xy, dtype=float))
    if coords:
        return np.mean(coords, axis=0)
    return np.zeros(2, dtype=float)


def _continuity_anchor_point(
    inst: Instance,
    floor_id: int,
    function_id: int,
    loc: int,
    floor_locs: list[int],
    centers: dict[int, int],
) -> np.ndarray:
    """
    Pick an anchor that favors continuity with the function's neighboring locations.

    The thesis model constrains occupied nodes to be the center node or its neighbors,
    but does not define how shared polygons should be cut internally. This anchor is a
    visualization heuristic: if a function also occupies adjacent locations, bias the
    slice toward those neighbors so multi-location functions look less arbitrarily
    fragmented from panel to panel.
    """
    same_function_neighbors = [
        other
        for other in floor_locs
        if other != loc and other in inst.neighbors.get(loc, [])
    ]
    neighbor_points: list[np.ndarray] = []
    for other in same_function_neighbors:
        center_xy = _location_center(floor_id, other)
        if center_xy is not None:
            neighbor_points.append(np.asarray(center_xy, dtype=float))
    if neighbor_points:
        return np.mean(neighbor_points, axis=0)

    center_loc = centers.get(function_id)
    if center_loc is not None:
        center_xy = _location_center(floor_id, center_loc)
        if center_xy is not None:
            return np.asarray(center_xy, dtype=float)

    return _function_sort_point(floor_id, function_id, floor_locs, centers)


def _axis_from_anchor_points(poly: np.ndarray, anchor_points: list[np.ndarray]) -> np.ndarray:
    """
    Choose a split axis that follows where neighboring function pieces come from.

    If the occupying functions approach a shared location from clearly different
    directions, cutting along that directional spread produces much more coherent
    same-function regions than always using the polygon's own major axis.
    """
    if len(anchor_points) >= 2:
        points = np.asarray(anchor_points, dtype=float)
        centered = points - points.mean(axis=0, keepdims=True)
        try:
            _, singular_values, vh = np.linalg.svd(centered, full_matrices=False)
            if singular_values.size > 0 and float(singular_values[0]) > 1e-5:
                axis = np.asarray(vh[0], dtype=float)
                norm = float(np.linalg.norm(axis))
                if norm > 1e-9:
                    axis = axis / norm
                    if axis[0] < -1e-9 or (abs(axis[0]) <= 1e-9 and axis[1] < 0):
                        axis = -axis
                    return axis
        except Exception:
            pass
    return _axis_from_polygon(poly)


def _normalize_location_shares(items: list[tuple[int | None, float]]) -> list[tuple[int | None, float]]:
    cleaned = [(f, max(0.0, float(share))) for f, share in items if share > 1e-8]
    total = sum(share for _, share in cleaned)
    if total <= 1e-8:
        return []
    if total > 1.0 + 1e-6:
        cleaned = [(f, share / total) for f, share in cleaned]
    return cleaned


def _split_location_polygon(
    poly: np.ndarray,
    assignments: list[tuple[int, float, np.ndarray]],
    *,
    floor_id: int | None = None,
    loc: int | None = None,
    cell_layout: str = "legacy",
):
    """
    Split a location polygon into contiguous slices whose areas match solver shares.

    Parameters
    ----------
    assignments:
        list of (function_id, share, anchor_point), one row for each function that
        occupies this location. The sum of shares may be < 1.0, in which case
        the unallocated remainder stays white in the background.
    """
    if not assignments:
        return {}

    if cell_layout == "compact":
        return _split_compact_location(poly, assignments)
    if cell_layout == "coherent":
        total = sum(max(0.0, float(share)) for _, share, _ in assignments)
        if total <= 1e-9:
            return {}
        # The publication layout is an occupancy diagram, not a literal room
        # survey. A sole occupant therefore fills its assigned location; shared
        # locations retain the solver's relative t proportions but use the full
        # cell, avoiding unexplained slivers of blank floor area.
        normalized = [(f, float(share) / total, anchor) for f, share, anchor in assignments]
        return _split_compact_location(poly, normalized, continuity_weight=8.0)
    if cell_layout == "corridor_frontage":
        total = sum(max(0.0, float(share)) for _, share, _ in assignments)
        if total <= 1e-9:
            return {}
        normalized = [(f, float(share) / total, anchor) for f, share, anchor in assignments]
        frontage = _corridor_frontage(floor_id, loc, poly) if floor_id is not None and loc is not None else None
        if frontage is None:
            return _split_compact_location(poly, normalized, continuity_weight=8.0)
        if frontage.get("kind") == "interior_corridor_centerline":
            # Floor-1 L26 is the central hub and is corridor-accessible around
            # its perimeter.  Horizontal divider walls produce stacked rooms;
            # every room then opens to a sloping side corridor instead of being
            # rendered as the implausible vertical needles seen previously.
            split_axis = (
                np.array([0.0, 1.0])
                if floor_id == 1 and loc == 26
                else frontage["axis"]
            )
            return _split_compact_location(
                poly, normalized, continuity_weight=8.0,
                candidate_axes=[split_axis],
            )
        corridor_split = _split_by_corridor_frontage(poly, normalized, frontage)
        if corridor_split:
            return corridor_split
        return _split_compact_location(poly, normalized, continuity_weight=8.0)
    if cell_layout != "legacy":
        raise ValueError(f"Unknown cell layout: {cell_layout}")

    if Polygon is None:
        if len(assignments) == 1:
            return {assignments[0][0]: [_polygon_to_geom(poly)]}
        return {}

    base_geom = _polygon_to_geom(poly)
    if base_geom is None:
        return {}

    normalized = _normalize_location_shares([(f, share) for f, share, _ in assignments])
    if not normalized:
        return {}

    anchor_lookup = {f: np.asarray(anchor, dtype=float) for f, _, anchor in assignments}
    total_assigned_share = sum(share for _, share in normalized)

    # Treat unoccupied remainder as an explicit middle block instead of always
    # leaving it on one extreme. This produces much more thesis-like shared
    # cells: occupied pieces can stay near the neighboring rooms they connect to,
    # while the unused area naturally stays between them.
    ordered_shares: list[tuple[int | None, float]] = list(normalized)
    if total_assigned_share < 1.0 - 1e-6:
        occupied_anchors = [anchor_lookup[f] for f, _ in normalized if f in anchor_lookup]
        if occupied_anchors:
            empty_anchor = np.mean(np.asarray(occupied_anchors, dtype=float), axis=0)
        else:
            empty_anchor = np.mean(poly, axis=0)
        anchor_lookup[None] = np.asarray(empty_anchor, dtype=float)
        ordered_shares.append((None, 1.0 - total_assigned_share))

    region_id = _location_region_id(floor_id, loc) if floor_id is not None and loc is not None else ""
    # Thesis Appendix D style is dominated by the building module geometry:
    # boundaries inside a location are usually parallel to the module's own
    # wall/corridor directions, not arbitrary diagonals induced by neighboring
    # anchors. We therefore keep the cut axis fixed to the location polygon in
    # most cases and only use anchor points to decide the ordering.
    #
    # Exception: very small connection cells ("location_region_*") look much
    # more natural when two fully assigned functions split them according to
    # the directions those functions continue in neighboring locations.
    if (
        region_id.startswith("location_region_")
        and len(normalized) == 2
        and total_assigned_share >= 1.0 - 1e-6
    ):
        axis = _axis_from_anchor_points(poly, [anchor_lookup[f] for f, _ in normalized if f in anchor_lookup])
    elif floor_id is not None and loc is not None:
        axis = _split_axis_for_location(floor_id, loc, poly)
    else:
        axis = _axis_from_polygon(poly)
    ordered = sorted(
        ((f, share, float(anchor_lookup[f] @ axis)) for f, share in ordered_shares),
        key=lambda row: (row[2], -1 if row[0] is None else row[0]),
    )

    bounds = _projection_bounds(poly, axis)
    total_area = float(base_geom.area)
    pieces: dict[int, list] = {}
    previous_prefix = None
    cumulative_share = 0.0

    for idx, (function_id, share, _) in enumerate(ordered):
        cumulative_share += share
        if cumulative_share >= 1.0 - 1e-8:
            prefix = base_geom
        else:
            threshold = _threshold_for_area(base_geom, axis, bounds, total_area * cumulative_share)
            prefix = _prefix_clip(base_geom, axis, threshold, bounds)
            if prefix is None:
                continue

        piece = prefix if previous_prefix is None else prefix.difference(previous_prefix)
        if hasattr(piece, "is_valid") and not piece.is_valid:
            piece = piece.buffer(0)
        if function_id is not None and not piece.is_empty and float(getattr(piece, "area", 0.0)) > 1e-7:
            pieces.setdefault(function_id, []).append(piece)
        previous_prefix = prefix

    return pieces


def _split_compact_location(poly, assignments, *, continuity_weight=0.0, candidate_axes=None):
    """Area-preserving adjacent rooms; unused area is an end block.

    Select wall-aligned cuts by room compactness, then use the continuity
    anchors to order departments. Geometry is schematic, not an architectural
    room design. No solver allocation or floor boundary is changed.
    """
    if Polygon is None:
        raise RuntimeError("Compact shared-location rendering requires shapely")
    base = _polygon_to_geom(poly)
    if base is None or base.area <= 1e-9:
        raise ValueError("Cannot subdivide an empty location polygon")
    shares = [(f, float(s), np.asarray(a, dtype=float)) for f, s, a in assignments if s > 1e-8]
    total = sum(s for _, s, _ in shares)
    if total > 1 + 1e-6:
        raise ValueError(f"Location allocation exceeds capacity: {total}")
    if total > 1:
        shares = [(f, s / total, a) for f, s, a in shares]
        total = 1.0
    if not shares:
        return {}
    if candidate_axes is not None:
        axes = []
        for supplied in candidate_axes:
            axis = np.asarray(supplied,dtype=float)
            norm = float(np.linalg.norm(axis))
            if norm <= 1e-9:
                continue
            axis = axis/norm
            if axis[0] < -1e-9 or (abs(axis[0]) < 1e-9 and axis[1] < 0):
                axis = -axis
            if not any(abs(float(axis @ other)) > 1-1e-8 for other in axes):
                axes.append(axis)
        if not axes:
            raise ValueError("candidate_axes contains no usable direction")
    else:
        axes = [np.array([1.0, 0.0]), np.array([0.0, 1.0])]
        rect = np.asarray(base.minimum_rotated_rectangle.exterior.coords)[:-1]
        for vector in (rect[1] - rect[0], rect[2] - rect[1]):
            axis = vector / np.linalg.norm(vector)
            if axis[0] < -1e-9 or (abs(axis[0]) < 1e-9 and axis[1] < 0):
                axis = -axis
            if not any(abs(float(axis @ other)) > 1 - 1e-8 for other in axes):
                axes.append(axis)
    best = None
    for axis_index, axis in enumerate(axes):
        ordered = sorted(shares, key=lambda item: (float(item[2] @ axis), item[0]))
        for empty_first in (False, True) if total < 1 - 1e-8 else (False,):
            blocks = [(f, s) for f, s, _ in ordered]
            if total < 1 - 1e-8:
                blocks.insert(0 if empty_first else len(blocks), (None, 1 - total))
            bounds = _projection_bounds(poly, axis)
            previous = None
            cumulative = 0.0
            pieces = {}
            shape_cost = 0.0
            continuity_cost = 0.0
            fragments = 0
            anchor_lookup = {f: a for f, _, a in shares}
            minx, miny, maxx, maxy = base.bounds
            location_scale = max(float(np.hypot(maxx-minx, maxy-miny)), 1e-9)
            for f, share in blocks:
                cumulative += share
                prefix = base if cumulative >= 1 - 1e-8 else _prefix_clip(
                    base, axis, _threshold_for_area(base, axis, bounds, base.area * cumulative), bounds
                )
                piece = prefix if previous is None else prefix.difference(previous)
                previous = prefix
                if f is not None:
                    pieces[f] = [piece]
                    fragments += max(0, len(list(_iter_polygon_geometries(piece))) - 1)
                    shape_cost += share * piece.length ** 2 / (4 * np.pi * max(piece.area, 1e-12))
                    if Point is not None:
                        anchor = np.asarray(anchor_lookup[f], dtype=float)
                        continuity_cost += float(piece.distance(Point(float(anchor[0]), float(anchor[1])))) / location_scale
            # Prefer simple horizontal ordering when compactness is tied.
            score = shape_cost + continuity_weight * continuity_cost + 100 * fragments + axis_index * 1e-8 + int(empty_first) * 1e-9
            if best is None or score < best[0]:
                best = (score, pieces)
    return best[1]


def _split_by_corridor_frontage(poly, assignments, frontage):
    """Partition a shared cell side by side from its front wall to back wall.

    A cut advances along the corridor-facing edge and the complementary outer
    wall chain at the same normalized rate.  Unlike pairing the frontage with
    one guessed "rear" edge, this construction starts with zero enclosed area
    at one frontage endpoint and finishes with the entire cell at the other.
    It therefore works for triangular, trapezoidal and bevelled cells without
    forcing a department into a rear room or a numerically thin frontage strip.

    Area targets are found by bisection.  Solver proportions are retained after
    normalization and every occupant owns a consecutive interval of the actual
    corridor wall.
    """
    if Polygon is None:
        return {}
    base = _polygon_to_geom(poly)
    if base is None or base.area <= 1e-9:
        return {}
    axis = np.asarray(frontage["axis"], dtype=float)
    front_a, front_b = (np.asarray(point,dtype=float) for point in frontage["edge"])
    if float((front_b-front_a) @ axis) < 0:
        front_a, front_b = front_b, front_a

    ordered = sorted(assignments,key=lambda item:(float(np.asarray(item[2]) @ axis),item[0]))
    # Preferred architectural rule: slice *along* the corridor wall, hence the
    # dividing walls are transverse to it and all departments appear side by
    # side at the corridor.  Projection clipping is especially robust for bent
    # strip locations such as floor-4 L81: it cannot send a straight divider
    # outside the footprint and re-enter it unnoticed.
    transverse = _split_compact_location(
        poly, ordered, continuity_weight=8.0, candidate_axes=[axis]
    )
    if transverse and LineString is not None and unary_union is not None:
        wall = LineString([front_a, front_b])
        probe_width = max(float(frontage["length"]) * 1e-7, 1e-8)
        wall_probe = wall.buffer(probe_width, cap_style=2)
        transverse_is_valid = True
        for function, _share, _anchor in ordered:
            geom = unary_union(transverse.get(function, []))
            polygon_parts = list(_iter_polygon_geometries(geom))
            frontage_area = float(geom.intersection(wall_probe).area) if not geom.is_empty else 0.0
            if len(polygon_parts) != 1 or frontage_area <= probe_width * probe_width:
                transverse_is_valid = False
                break
        if transverse_is_valid:
            return transverse

    vertices = np.asarray(poly, dtype=float)
    vertex_count = len(vertices)
    # Locate the two frontage vertices and walk around the *other* side of the
    # polygon.  That complementary chain is the room's side/rear envelope.  Its
    # endpoints are identical to those of the frontage, which is what guarantees
    # a true 0-to-100 percent sweep even for wedges and bevelled polygons.
    ia = min(range(vertex_count), key=lambda index: float(np.linalg.norm(vertices[index] - front_a)))
    ib = min(range(vertex_count), key=lambda index: float(np.linalg.norm(vertices[index] - front_b)))
    vertex_tolerance = max(float(frontage["length"]) * 1e-7, 1e-8)
    if (
        float(np.linalg.norm(vertices[ia] - front_a)) > vertex_tolerance
        or float(np.linalg.norm(vertices[ib] - front_b)) > vertex_tolerance
    ):
        return {}
    if (ia + 1) % vertex_count == ib:
        chain_step = -1
    elif (ia - 1) % vertex_count == ib:
        chain_step = 1
    else:
        # _corridor_frontage must return one actual polygon edge.  Refuse an
        # ambiguous topology here so the caller can use its safe fallback.
        return {}

    chain_points = [front_a]
    chain_index = ia
    while chain_index != ib:
        chain_index = (chain_index + chain_step) % vertex_count
        chain_points.append(vertices[chain_index])
        if len(chain_points) > vertex_count + 1:
            return {}
    chain_points[-1] = front_b
    chain = np.asarray(chain_points, dtype=float)
    chain_lengths = np.linalg.norm(np.diff(chain, axis=0), axis=1)
    chain_total = float(chain_lengths.sum())
    if chain_total <= 1e-9:
        return {}
    chain_cumulative = np.concatenate(([0.0], np.cumsum(chain_lengths)))

    def point_on_complementary_chain(u):
        target = min(1.0, max(0.0, float(u))) * chain_total
        segment_index = int(np.searchsorted(chain_cumulative, target, side="right") - 1)
        segment_index = min(max(segment_index, 0), len(chain_lengths) - 1)
        segment_length = float(chain_lengths[segment_index])
        if segment_length <= 1e-12:
            return np.asarray(chain[segment_index], dtype=float)
        local = (target - float(chain_cumulative[segment_index])) / segment_length
        return chain[segment_index] + local * (chain[segment_index + 1] - chain[segment_index])

    def complementary_chain_prefix(u):
        target = min(1.0, max(0.0, float(u))) * chain_total
        segment_index = int(np.searchsorted(chain_cumulative, target, side="right") - 1)
        segment_index = min(max(segment_index, 0), len(chain_lengths) - 1)
        back = point_on_complementary_chain(u)
        points = [np.asarray(point, dtype=float) for point in chain[:segment_index + 1]]
        if not points or float(np.linalg.norm(points[-1] - back)) > 1e-9:
            points.append(back)
        return points

    def internal_cut_path(start, end):
        """Return a shortest visibility path that stays inside a concave cell."""
        if LineString is None:
            return [start, end]
        tolerance = max(float(frontage["length"]) * 1e-8, 1e-9)
        direct = LineString([start, end])
        if base.buffer(tolerance).covers(direct):
            return [start, end]

        # A straight front-to-rear cut may leave an L-shaped or bent location
        # and re-enter it, creating two pieces for one department.  Polygon
        # vertices form a small visibility graph; its shortest path is the
        # corresponding geodesic cut within the location boundary.
        nodes = [np.asarray(start, dtype=float), np.asarray(end, dtype=float)]
        for vertex in vertices:
            if all(float(np.linalg.norm(vertex - node)) > tolerance for node in nodes):
                nodes.append(np.asarray(vertex, dtype=float))
        adjacency = [[] for _ in nodes]
        for left in range(len(nodes)):
            for right in range(left + 1, len(nodes)):
                segment = LineString([nodes[left], nodes[right]])
                if base.buffer(tolerance).covers(segment):
                    distance = float(np.linalg.norm(nodes[right] - nodes[left]))
                    adjacency[left].append((right, distance))
                    adjacency[right].append((left, distance))

        import heapq
        distances = [float("inf")] * len(nodes)
        previous_node = [None] * len(nodes)
        distances[0] = 0.0
        queue = [(0.0, 0)]
        while queue:
            distance, node = heapq.heappop(queue)
            if distance > distances[node] + 1e-12:
                continue
            if node == 1:
                break
            for neighbor, edge_length in adjacency[node]:
                candidate = distance + edge_length
                if candidate + 1e-12 < distances[neighbor]:
                    distances[neighbor] = candidate
                    previous_node[neighbor] = node
                    heapq.heappush(queue, (candidate, neighbor))
        if not np.isfinite(distances[1]):
            return [start, end]
        indices = []
        node = 1
        while node is not None:
            indices.append(node)
            node = previous_node[node]
        return [nodes[index] for index in reversed(indices)]

    def prefix_at(u):
        u=min(1.0,max(0.0,float(u)))
        if u <= 1e-10:
            return None
        if u >= 1.0 - 1e-10:
            return base
        front=front_a+u*(front_b-front_a)
        back=point_on_complementary_chain(u)
        direction=back-front
        if float(np.linalg.norm(direction))<=1e-9:
            return None
        cut_path=internal_cut_path(front,back)
        rear_prefix=complementary_chain_prefix(u)
        ring = [front_a, front] + cut_path[1:] + list(reversed(rear_prefix[:-1]))
        cleaned=[]
        for point in ring:
            point=np.asarray(point,dtype=float)
            if not cleaned or float(np.linalg.norm(point-cleaned[-1]))>1e-9:
                cleaned.append(point)
        if len(cleaned)<3:
            return None
        candidate=Polygon(cleaned)
        if not candidate.is_valid:
            candidate=candidate.buffer(0)
        candidate=candidate.intersection(base)
        if hasattr(candidate,"is_valid") and not candidate.is_valid:
            candidate=candidate.buffer(0)
        return candidate if not candidate.is_empty and candidate.area>1e-10 else None

    prefixes=[]
    previous=None
    cumulative=0.0
    pieces={}
    for index,(function,share,_anchor) in enumerate(ordered):
        cumulative+=float(share)
        if index==len(ordered)-1 or cumulative>=1-1e-9:
            prefix=base
        else:
            lo,hi=0.0,1.0
            for _ in range(70):
                mid=.5*(lo+hi)
                candidate=prefix_at(mid)
                ratio=0.0 if candidate is None else float(candidate.area/base.area)
                if ratio<cumulative:
                    lo=mid
                else:
                    hi=mid
            prefix=prefix_at(.5*(lo+hi))
            if prefix is None:
                return {}
        piece=prefix if previous is None else prefix.difference(previous)
        if not piece.is_valid:
            piece=piece.buffer(0)
        if piece.is_empty or piece.area<=1e-8:
            return {}
        pieces[function]=[piece]
        previous=prefix
        prefixes.append(prefix)
    return pieces


def _build_function_geometries(
    inst: Instance,
    floor_id: int,
    centers: dict[int, int],
    placements: dict[int, list[int]],
    fractions: dict[tuple[int, int], float] | None,
    cell_layout: str = "legacy",
) -> tuple[dict[int, list], dict[int, list[int]], set[int], list[dict]]:
    location_to_functions: dict[int, list[int]] = {}
    function_locs: dict[int, list[int]] = {}

    for function_id, locs in placements.items():
        floor_locs = sorted({loc for loc in locs if inst.floor_of.get(loc) == floor_id})
        if not floor_locs:
            continue
        function_locs[function_id] = floor_locs
        for loc in floor_locs:
            location_to_functions.setdefault(loc, []).append(function_id)

    function_geoms: dict[int, list] = {f: [] for f in function_locs}
    assigned_locations = set(location_to_functions)
    shared_location_boundaries: list[dict] = []

    for loc, funcs_here in location_to_functions.items():
        poly = _location_polygon(floor_id, loc)
        if poly is None:
            continue

        if len(funcs_here) == 1 and cell_layout == "legacy":
            geom = _polygon_to_geom(poly)
            if geom is not None:
                function_geoms.setdefault(funcs_here[0], []).append(geom)
            continue

        assignments = []
        for function_id in funcs_here:
            if fractions is not None and (function_id, loc) in fractions:
                share = float(fractions[function_id, loc])
            else:
                share = 1.0 / len(funcs_here)
            anchor_point = _continuity_anchor_point(
                inst,
                floor_id,
                function_id,
                loc,
                function_locs[function_id],
                centers,
            )
            assignments.append((function_id, share, anchor_point))

        split_map = _split_location_polygon(poly, assignments, floor_id=floor_id, loc=loc, cell_layout=cell_layout)
        if split_map:
            split_merged = {}
            for function_id, geoms in split_map.items():
                valid = [
                    geom
                    for geom in geoms
                    if geom is not None and not getattr(geom, "is_empty", True)
                ]
                if valid and unary_union is not None:
                    split_merged[function_id] = unary_union(valid)
            base_geom = _polygon_to_geom(poly)
            base_boundary = base_geom.boundary if base_geom is not None else None
            split_functions = sorted(split_merged)
            for index, left in enumerate(split_functions):
                for right in split_functions[index + 1 :]:
                    # Bisection-based area cuts can leave the two computed
                    # boundaries a few floating-point ulps apart even when
                    # their pieces exactly partition the location. Recover
                    # contact from one boundary against a microscopic buffer
                    # around the other; this affects drawing only, never the
                    # allocation geometry or its area.
                    shared = split_merged[left].boundary.intersection(
                        split_merged[right].boundary.buffer(1e-5)
                    )
                    if base_boundary is not None:
                        shared = shared.difference(base_boundary.buffer(1e-7))
                    if not shared.is_empty and float(shared.length) > 1e-7:
                        shared_location_boundaries.append(
                            {
                                "location": loc,
                                "left": left,
                                "right": right,
                                "geometry": shared,
                            }
                        )
            for function_id, geoms in split_map.items():
                function_geoms.setdefault(function_id, []).extend(geoms)
        else:
            # Fallback: if splitting failed, keep the old behavior rather than dropping geometry.
            geom = _polygon_to_geom(poly)
            if geom is not None:
                for function_id in funcs_here:
                    function_geoms.setdefault(function_id, []).append(geom)

    return function_geoms, function_locs, assigned_locations, shared_location_boundaries


def _geometry_from_polygons(polygons: list[np.ndarray]):
    if not polygons or Polygon is None or unary_union is None:
        return None
    parts = []
    for poly in polygons:
        try:
            geom = Polygon(poly)
            if not geom.is_valid:
                geom = geom.buffer(0)
            if not geom.is_empty:
                parts.append(geom)
        except Exception:
            continue
    if not parts:
        return None
    merged = unary_union(parts)
    if hasattr(merged, "is_valid") and not merged.is_valid:
        merged = merged.buffer(0)
    return merged


def _iter_polygon_geometries(geom):
    if geom is None:
        return
    if Polygon is not None and isinstance(geom, Polygon):
        yield geom
        return
    if MultiPolygon is not None and isinstance(geom, MultiPolygon):
        for part in geom.geoms:
            yield part
        return
    if GeometryCollection is not None and isinstance(geom, GeometryCollection):
        for part in geom.geoms:
            yield from _iter_polygon_geometries(part)


def _path_from_polygon(geom) -> MplPath:
    vertices: list[tuple[float, float]] = []
    codes: list[int] = []

    def _append_ring(ring) -> None:
        coords = [(float(x), float(y)) for x, y in ring.coords]
        if len(coords) < 3:
            return
        vertices.extend(coords)
        codes.extend([MplPath.MOVETO] + [MplPath.LINETO] * (len(coords) - 2) + [MplPath.CLOSEPOLY])

    _append_ring(geom.exterior)
    for ring in geom.interiors:
        _append_ring(ring)
    return MplPath(np.asarray(vertices, dtype=float), codes)


def _draw_geometry(ax, geom, **patch_kwargs) -> None:
    for poly in _iter_polygon_geometries(geom):
        ax.add_patch(mpatches.PathPatch(_path_from_polygon(poly), **patch_kwargs))


def _iter_line_coordinates(geom):
    """Yield coordinate arrays from line parts of a Shapely geometry."""
    if geom is None or getattr(geom, "is_empty", True):
        return
    geom_type = getattr(geom, "geom_type", "")
    if geom_type in {"LineString", "LinearRing"}:
        coords = np.asarray(geom.coords, dtype=float)
        if len(coords) >= 2:
            yield coords
        return
    for part in getattr(geom, "geoms", []):
        yield from _iter_line_coordinates(part)


def _draw_shared_function_boundaries(
    ax,
    shared_location_boundaries: list[dict],
) -> None:
    """Draw every inter-department boundary with one light-grey stroke.

    Only the boundary shared by two departments is neutral. All remaining
    exterior edges retain the owning department's outline color. The slightly
    wider overlay fully masks order-dependent color bleed from either region.
    """
    for item in shared_location_boundaries:
        location = int(item["location"])
        left = int(item["left"])
        right = int(item["right"])
        for coords in _iter_line_coordinates(item["geometry"]):
            length = float(np.linalg.norm(np.diff(coords, axis=0), axis=1).sum())
            if length <= 1e-7:
                continue
            ax.plot(
                coords[:, 0],
                coords[:, 1],
                color=SHARED_BOUNDARY_COLOR,
                linewidth=1.32,
                solid_capstyle="butt",
                zorder=14.0,
                gid=f"boundary:shared:L{location}:F{left}:F{right}",
            )


def _label_anchor(floor_id: int, locs: list[int], center_loc: int | None, geom) -> tuple[float, float]:
    if geom is not None and hasattr(geom, "representative_point"):
        pt = geom.representative_point()
        return float(pt.x), float(pt.y)
    if center_loc is not None:
        center_xy = _location_center(floor_id, center_loc)
        if center_xy is not None:
            return center_xy

    weighted_x = 0.0
    weighted_y = 0.0
    total = 0.0
    for loc in locs:
        poly = _location_polygon(floor_id, loc)
        center = _location_center(floor_id, loc)
        if poly is None or center is None:
            continue
        area = max(_polygon_area(poly), 1e-6)
        weighted_x += center[0] * area
        weighted_y += center[1] * area
        total += area
    if total == 0:
        return 0.0, 0.0
    return weighted_x / total, weighted_y / total


def _label_fontsize(inst: Instance, function_id: int, geom) -> float:
    area = inst.area_function.get(function_id, 0)
    if area >= 800:
        base = 11.2
    elif area >= 550:
        base = 10.5
    elif area >= 350:
        base = 9.6
    elif area >= 220:
        base = 8.9
    elif area >= 140:
        base = 8.0
    else:
        base = 7.2

    if geom is not None and hasattr(geom, "bounds"):
        xmin, ymin, xmax, ymax = geom.bounds
        width = xmax - xmin
        height = ymax - ymin
        narrowness = min(width, height)
        if narrowness < 0.85:
            base -= 2.0
        elif narrowness < 1.15:
            base -= 1.4
        elif narrowness < 1.5:
            base -= 0.9
        elif narrowness < 2.0:
            base -= 0.5
        if height < 1.0:
            base -= 0.6

    return max(5.8, min(11.2, base))


def _draw_outdoor_areas(ax, floor_id: int, assigned_locations: set[int], style: str = "paper") -> None:
    if floor_id not in {3, 4} or Polygon is None or unary_union is None:
        return

    polys: list[np.ndarray] = []
    for loc_name, loc_data in _floor_data(floor_id).get("locations", {}).items():
        loc_id = int(loc_name[1:])
        if loc_id in assigned_locations:
            continue
        polys.append(np.asarray(loc_data["polygon"], dtype=float))

    geom = _geometry_from_polygons(polys)
    if geom is None:
        return

    labeled = False
    for part in _iter_polygon_geometries(geom):
        if getattr(part, "area", 0.0) < 10.0:
            continue
        facecolor = "#f0f0ee" if style == "paper" else "#f0f0ee"
        edgecolor = "#8b8b8b" if style == "paper" else "#8b8b8b"
        linewidth = 0.7 if style == "paper" else 0.55
        _draw_geometry(
            ax,
            part,
            facecolor=facecolor,
            edgecolor=edgecolor,
            linewidth=linewidth,
            zorder=1.25,
        )
        if style == "paper" and floor_id in OUTDOOR_LABEL_POS and not labeled:
            lx, ly, ha = OUTDOOR_LABEL_POS[floor_id]
            ax.text(
                lx,
                ly,
                "Outdoor Area",
                ha=ha,
                va="center",
                fontsize=11,
                color="#111111",
                fontfamily="DejaVu Serif",
                zorder=1.4,
                transform=ax.transAxes,
            )
            labeled = True
        else:
            pt = part.representative_point()
            ax.text(
                float(pt.x),
                float(pt.y),
                "Outdoor Area",
                ha="center",
                va="center",
                fontsize=8.3,
                color="#2f2f2f",
                fontfamily="DejaVu Serif",
                zorder=1.4,
            )
            labeled = True


def _draw_floor5_outdoor_hull(ax) -> None:
    if Polygon is None or unary_union is None:
        return
    polys = []
    for loc_data in _floor_data(5).get("locations", {}).values():
        poly = np.asarray(loc_data["polygon"], dtype=float)
        geom = _polygon_to_geom(poly)
        if geom is not None:
            polys.append(geom)
    if not polys:
        return
    union = unary_union(polys)
    hull = union.convex_hull
    cx, cy = hull.centroid.x, hull.centroid.y
    scale = 1.24
    coords = []
    for x, y in list(hull.exterior.coords):
        coords.append((cx + (x - cx) * scale, cy + (y - cy) * scale))
    ax.add_patch(
        mpatches.Polygon(
            coords,
            closed=True,
            facecolor="none",
            edgecolor="#8d8d8d",
            linewidth=0.8,
            linestyle=(0, (6, 5)),
            zorder=0.45,
        )
    )


def _draw_floor_background(ax, floor_id: int, assigned_locations: set[int], style: str = "paper") -> None:
    if style == "paper":
        manual_drawn = draw_manual_floor_template(
            ax,
            floor_id,
            show_labels=False,
            show_locations=True,
            show_corridors=True,
        )
        if manual_drawn:
            xmin, xmax, ymin, ymax = _floor_bounds(floor_id)
            ax.set_xlim(xmin, xmax)
            ax.set_ylim(ymin, ymax)
            ax.set_aspect("equal")
            ax.axis("off")
            return

    floor = _floor_data(floor_id)

    for loc_name, loc_data in floor.get("locations", {}).items():
        loc_id = int(loc_name[1:])
        poly = np.asarray(loc_data["polygon"], dtype=float)
        is_assigned = loc_id in assigned_locations
        if style == "paper":
            edgecolor = "#d1d1d1" if is_assigned else "#8f8f8f"
            linewidth = 0.42 if is_assigned else 0.75
            linestyle = "solid" if floor_id <= 4 else (0, (6, 6))
            facecolor = "#ffffff" if is_assigned else "#ededed"
        else:
            edgecolor = "#d7d7d7" if is_assigned else "#909090"
            linewidth = 0.25 if is_assigned else 0.55
            linestyle = "solid"
            facecolor = "#ffffff" if is_assigned else "#f6f6f4"
            if floor_id == 5:
                edgecolor = "#909090"
                linewidth = 0.7
                linestyle = (0, (6, 6))
        ax.add_patch(
            mpatches.Polygon(
                poly,
                closed=True,
                facecolor=facecolor,
                edgecolor=edgecolor,
                linewidth=linewidth,
                linestyle=linestyle,
                zorder=0.8 if is_assigned else 0.9,
            )
        )

    _draw_outdoor_areas(ax, floor_id, assigned_locations, style=style)
    if style == "paper" and floor_id == 5:
        _draw_floor5_outdoor_hull(ax)

    if style == "paper":
        corridor_color = "#bfbfbf" if floor_id <= 2 else "#9c9c9c"
        corridor_style = "solid" if floor_id <= 2 else (0, (6, 5))
        corridor_width = 0.7
        link_color = "#dadada"
    else:
        corridor_color = "#b4b4b4" if floor_id <= 2 else "#9f9f9f"
        corridor_style = "solid" if floor_id <= 2 else (0, (7, 6))
        corridor_width = 0.6
        link_color = "#d7d7d7"
    for c1, c2 in floor.get("corridor_connections", []):
        if c1 not in floor.get("corridors", {}) or c2 not in floor.get("corridors", {}):
            continue
        x1, y1 = floor["corridors"][c1]["center"]
        x2, y2 = floor["corridors"][c2]["center"]
        ax.plot(
            [x1, x2],
            [y1, y2],
            color=corridor_color,
            linewidth=corridor_width,
            linestyle=corridor_style,
            zorder=2,
        )

    for loc_name, corridor_name in floor.get("location_corridor_links", []):
        if loc_name not in floor.get("locations", {}) or corridor_name not in floor.get("corridors", {}):
            continue
        x1, y1 = floor["locations"][loc_name]["center"]
        x2, y2 = floor["corridors"][corridor_name]["center"]
        ax.plot([x1, x2], [y1, y2], color=link_color, linewidth=0.45 if style == "audit" else 0.5, zorder=2)

    highlight_corridors = {
        corridor_name
        for _, corridor_name in floor.get("elevator_corridor_links", [])
        if corridor_name in floor.get("corridors", {})
    }
    for corridor_name in sorted(highlight_corridors):
        x, y = floor["corridors"][corridor_name]["center"]
        ax.add_patch(
            mpatches.Circle(
                (float(x), float(y)),
                0.30 if floor_id != 5 else 0.26,
                facecolor="#b9c8ff",
                edgecolor="#1d37ff",
                linewidth=0.8,
                zorder=4,
            )
        )

    xmin, xmax, ymin, ymax = _floor_bounds(floor_id)
    ax.set_xlim(xmin, xmax)
    ax.set_ylim(ymin, ymax)
    ax.set_aspect("equal")
    ax.axis("off")


def _draw_function_region(
    ax,
    inst: Instance,
    floor_id: int,
    function_id: int,
    locs: list[int],
    piece_geoms: list,
    centers: dict[int, int],
    color,
    hatch: str | None,
    *,
    show_label: bool = True,
    style: str = "paper",
) -> None:
    floor_locs = sorted({loc for loc in locs if inst.floor_of.get(loc) == floor_id})
    if not floor_locs:
        return

    geoms = [geom for geom in piece_geoms if geom is not None and not getattr(geom, "is_empty", True)]
    if not geoms:
        return

    merged = unary_union(geoms) if unary_union is not None else None
    if hasattr(merged, "is_valid") and not merged.is_valid:
        merged = merged.buffer(0)
    if style == "paper":
        base_rgb = np.array(color[:3], dtype=float)
        outer_edge = tuple(np.clip(base_rgb * 0.82, 0, 1).tolist() + [1.0])
        split_edge = tuple(np.clip(base_rgb * 0.90, 0, 1).tolist() + [1.0])
        hatch_edge = _hatch_color(color)
        face = color
    else:
        outer_edge = _edge_color(color)
        split_edge = _split_color(color)
        hatch_edge = _hatch_color(color)
        if function_id in CALLOUT_FUNCTIONS:
            face = (1.0, 0.985, 0.995, 1.0)
            split_edge = outer_edge
        else:
            face = color

    if merged is not None:
        _draw_geometry(
            ax,
            merged,
            facecolor=face,
            edgecolor="none",
            linewidth=0,
            alpha=0.97,
            zorder=10,
        )
    else:
        for geom in geoms:
            _draw_geometry(
                ax,
                geom,
                facecolor=face,
                edgecolor="none",
                linewidth=0,
                alpha=0.97,
                zorder=10,
            )

    if hatch:
        hatch_target = merged
        if hatch_target is not None:
            _draw_geometry(
                ax,
                hatch_target,
                facecolor="none",
                edgecolor=hatch_edge,
                hatch=hatch,
                linewidth=0.14 if style == "paper" else 0.18,
                zorder=10.6,
            )

    for geom in geoms:
        _draw_geometry(
            ax,
            geom,
            facecolor="none",
            edgecolor=split_edge,
            linewidth=0.72 if style == "paper" else 0.75,
            zorder=11,
        )

    if merged is not None:
        _draw_geometry(
            ax,
            merged,
            facecolor="none",
            edgecolor=outer_edge,
            linewidth=1.18 if style == "paper" else (1.25 if function_id not in CALLOUT_FUNCTIONS else 1.0),
            zorder=12,
        )
    else:
        for geom in geoms:
            _draw_geometry(
                ax,
                geom,
                facecolor="none",
                edgecolor=outer_edge,
                linewidth=0.9 if style == "paper" else 1.15,
                zorder=12,
            )

    if show_label:
        label_x, label_y = _label_anchor(floor_id, floor_locs, centers.get(function_id), merged)
        label = _function_label(inst, function_id)
        fontsize = _label_fontsize(inst, function_id, merged)
        if style == "paper":
            fontsize = max(5.6, min(10.8, fontsize + 0.4))
        bbox = None
        if function_id in CALLOUT_FUNCTIONS:
            bbox = dict(boxstyle="square,pad=0.2", facecolor="white", edgecolor=outer_edge, linewidth=0.75)

        ax.text(
            label_x,
            label_y,
            f"F{function_id}\n{label}",
            ha="center",
            va="center",
            fontsize=fontsize,
            color="#111111",
            fontfamily="DejaVu Serif",
            fontstyle="italic" if style == "paper" else "normal",
            linespacing=0.95,
            zorder=20,
            bbox=bbox,
            path_effects=[] if style == "paper" else [pe.withStroke(linewidth=1.0, foreground=(1, 1, 1, 0.9))],
        )


def _draw_caption(ax, floor_id: int, title: str | None = None) -> None:
    caption = title or f"Figure D.{floor_id}: Final Layout Floor {floor_id}"
    caption = caption.replace(" - ", ": ")
    ax.text(
        0.5,
        -0.08,
        caption,
        transform=ax.transAxes,
        ha="center",
        va="top",
        fontsize=14,
        color="#111111",
        fontfamily="DejaVu Serif",
        zorder=30,
    )


def _legend_entries(
    inst: Instance,
    floor_functions: list[int],
    color_map: dict[int, tuple[float, float, float, float]],
    hatch_map: dict[int, str],
):
    handles = []
    labels = []
    for function_id in floor_functions:
        rgba = color_map[function_id]
        hatch = hatch_map.get(function_id)
        handles.append(
            mpatches.Patch(
                facecolor=rgba,
                edgecolor=_edge_color(rgba),
                hatch=hatch,
                linewidth=1.0,
            )
        )
        labels.append(_legend_label(inst, function_id))
    return handles, labels


def _draw_floor_legend(ax, inst: Instance, floor_functions: list[int], color_map, hatch_map) -> None:
    ax.axis("off")
    if not floor_functions:
        return

    handles, labels = _legend_entries(inst, floor_functions, color_map, hatch_map)
    legend = ax.legend(
        handles,
        labels,
        loc="upper left",
        frameon=False,
        fontsize=7.6,
        labelspacing=0.80,
        handlelength=2.4,
        handleheight=1.35,
        borderpad=0.15,
    )
    for text in legend.get_texts():
        text.set_fontfamily("DejaVu Serif")


def draw_floor_with_layout(
    ax,
    floor_id: int,
    inst: Instance,
    centers: dict[int, int],
    placements: dict[int, list[int]],
    fractions: dict[tuple[int, int], float] | None,
    color_map: dict[int, tuple[float, float, float, float]],
    hatch_map: dict[int, str],
    *,
    caption: str | None = None,
    show_labels: bool = False,
    style: str = "paper",
    cell_layout: str = "legacy",
) -> list[int]:
    """Draw one floor using the polygon footprint from layout.json."""
    (
        function_geoms,
        function_locs,
        assigned_locations,
        shared_location_boundaries,
    ) = _build_function_geometries(
        inst,
        floor_id,
        centers,
        placements,
        fractions,
        cell_layout=cell_layout,
    )
    _draw_floor_background(ax, floor_id, assigned_locations, style=style)

    functions_on_floor = sorted(function_locs, key=lambda f: (-inst.area_function.get(f, 0), f))
    for function_id in functions_on_floor:
        _draw_function_region(
            ax,
            inst,
            floor_id,
            function_id,
            function_locs[function_id],
            function_geoms.get(function_id, []),
            centers,
            color_map[function_id],
            hatch_map.get(function_id),
            show_label=show_labels,
            style=style,
        )

    _draw_shared_function_boundaries(ax, shared_location_boundaries)

    _draw_caption(ax, floor_id, caption)
    return functions_on_floor


def draw_full_solution(
    outpath: str | Path,
    inst: Instance,
    centers: dict[int, int],
    placements: dict[int, list[int]],
    fractions: dict[tuple[int, int], float] | None = None,
    title: str = "Figure 8.4: Result Layouts of each floor for proximity set 1",
    figsize=(11.2, 15.6),
    show_labels: bool | None = None,
    show_legends: bool | None = None,
    style: str = "paper",
    cell_layout: str = "legacy",
) -> str:
    if show_labels is None:
        show_labels = False if style == "paper" else False
    if show_legends is None:
        show_legends = True

    color_map = _make_color_map(inst, placements, centers, style=style)
    hatch_map = _make_hatch_map(inst, placements, centers, style=style)

    fig = plt.figure(figsize=figsize, facecolor="white")
    if style == "paper":
        gs = GridSpec(
            3,
            4,
            figure=fig,
            width_ratios=[3.6, 1.45, 3.6, 1.45],
            height_ratios=[1.0, 1.0, 1.0],
            wspace=0.12,
            hspace=0.22,
        )
        floor_axes = [
            fig.add_subplot(gs[0, 0]),
            fig.add_subplot(gs[0, 2]),
            fig.add_subplot(gs[1, 0]),
            fig.add_subplot(gs[1, 2]),
            fig.add_subplot(gs[2, 0:2]),
        ]
        legend_axes = [
            fig.add_subplot(gs[0, 1]),
            fig.add_subplot(gs[0, 3]),
            fig.add_subplot(gs[1, 1]),
            fig.add_subplot(gs[1, 3]),
            fig.add_subplot(gs[2, 2:4]),
        ]
    else:
        gs = GridSpec(
            3,
            4,
            figure=fig,
            width_ratios=[3.6, 1.5, 3.6, 1.5],
            height_ratios=[1.0, 1.0, 1.0],
            wspace=0.18,
            hspace=0.30,
        )
        floor_axes = [
            fig.add_subplot(gs[0, 0]),
            fig.add_subplot(gs[0, 2]),
            fig.add_subplot(gs[1, 0]),
            fig.add_subplot(gs[1, 2]),
            fig.add_subplot(gs[2, 0:2]),
        ]
        legend_axes = [
            fig.add_subplot(gs[0, 1]),
            fig.add_subplot(gs[0, 3]),
            fig.add_subplot(gs[1, 1]),
            fig.add_subplot(gs[1, 3]),
            fig.add_subplot(gs[2, 2:4]),
        ]

    for idx, floor_id in enumerate([1, 2, 3, 4, 5]):
        panel_caption = PAPER_PANEL_CAPTIONS[floor_id] if style == "paper" else None
        floor_functions = draw_floor_with_layout(
            floor_axes[idx],
            floor_id,
            inst,
            centers,
            placements,
            fractions,
            color_map,
            hatch_map,
            caption=panel_caption,
            show_labels=show_labels,
            style=style,
            cell_layout=cell_layout,
        )
        if style == "audit":
            if show_legends:
                _draw_floor_legend(legend_axes[idx], inst, floor_functions, color_map, hatch_map)
            else:
                legend_axes[idx].axis("off")
        else:
            if show_legends:
                _draw_floor_legend(legend_axes[idx], inst, floor_functions, color_map, hatch_map)
            else:
                legend_axes[idx].axis("off")

    if style == "paper":
        fig.text(
            0.5,
            0.042,
            title,
            ha="center",
            va="center",
            fontsize=18,
            fontfamily="DejaVu Serif",
            fontweight="normal",
        )
        fig.text(
            0.5,
            0.018,
            "(grey locations indicate no placement of functions)",
            ha="center",
            va="center",
            fontsize=11,
            fontfamily="DejaVu Serif",
            fontstyle="italic",
        )
        fig.subplots_adjust(left=0.035, right=0.985, bottom=0.09, top=0.985, wspace=0.12, hspace=0.22)
    else:
        fig.suptitle(title, fontsize=16, fontfamily="DejaVu Serif", fontweight="normal", y=0.985)
        fig.subplots_adjust(left=0.03, right=0.98, bottom=0.03, top=0.95, wspace=0.22, hspace=0.32)
    fig.savefig(outpath, dpi=220, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    return str(outpath)


def draw_single_floor_solution(
    outpath,
    floor_id,
    inst,
    centers,
    placements,
    fractions=None,
    title=None,
    figsize=(10.8, 7.6),
    show_labels: bool | None = None,
    show_legend: bool | None = None,
    style: str = "paper",
) -> str:
    if show_labels is None:
        show_labels = False if style == "paper" else False
    if show_legend is None:
        show_legend = True

    color_map = _make_color_map(inst, placements, centers, style=style)
    hatch_map = _make_hatch_map(inst, placements, centers, style=style)
    if show_legend:
        fig = plt.figure(figsize=figsize, facecolor="white")
        gs = GridSpec(1, 2, figure=fig, width_ratios=[3.8, 1.7], wspace=0.06)
        ax = fig.add_subplot(gs[0, 0])
        legend_ax = fig.add_subplot(gs[0, 1])
    else:
        fig, ax = plt.subplots(figsize=figsize, facecolor="white")
        legend_ax = None

    floor_functions = draw_floor_with_layout(
        ax,
        floor_id,
        inst,
        centers,
        placements,
        fractions,
        color_map,
        hatch_map,
        caption=title or f"Figure D.{floor_id}: Final Layout Floor {floor_id}",
        show_labels=show_labels,
        style=style,
    )
    if legend_ax is not None:
        _draw_floor_legend(legend_ax, inst, floor_functions, color_map, hatch_map)

    fig.subplots_adjust(left=0.04, right=0.98, bottom=0.08, top=0.98, wspace=0.06)
    fig.savefig(outpath, dpi=220, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    return str(outpath)
