#!/usr/bin/env python3
"""
Synchronize data/layout.json from the user-curated paper_floor_manual/*.py scripts.

This keeps the repo's canonical geometry in one place:
- the manually adjusted floor topology scripts define the trusted floor geometry
- layout.json is regenerated from them for renderers and neighbor loading

The semantic location-neighbor relations come from the user-curated
``PAPER_BASECASE_LOCATION_NEIGHBORS`` table below.  Geometry and semantic
adjacency are therefore regenerated together from explicit manual sources.
"""
from __future__ import annotations

import importlib.util
import json
import os
from pathlib import Path
import uuid


REPO = Path(__file__).resolve().parent.parent
LAYOUT_PATH = REPO / "data" / "layout.json"
MANUAL_DIR = REPO / "paper_floor_manual"
PAPER_BASECASE_LOCATION_NEIGHBORS: dict[int, list[list[str]]] = {
    1: [
        ["L1", "L2"], ["L1", "L4"], ["L1", "L6"],["L1","L7"],
        ["L2", "L4"], ["L2", "L5"], ["L2", "L14"],
        ["L3", "L5"], ["L3", "L6"], ["L3", "L15"],["L3", "L9"],["L3", "L26"],
        ["L4", "L5"], ["L4", "L6"],["L5","L6"],
        ["L7", "L8"], ["L7", "L10"], ["L7", "L12"],
        ["L8", "L10"], ["L8", "L11"], ["L8", "L20"],
        ["L9", "L11"], ["L9", "L12"], ["L9", "L21"],["L9", "L26"],
        ["L10", "L11"], ["L10", "L12"],
        ["L13", "L14"], ["L13", "L16"], ["L13", "L18"], ["L13", "L15"],["L13", "L19"],
        ["L14", "L16"], ["L14", "L17"],
        ["L15", "L17"], ["L15", "L18"], ["L15", "L21"],
        ["L16", "L17"], ["L16", "L18"],
        ["L19", "L20"], ["L19", "L21"],["L19", "L22"], ["L19", "L24"],
        ["L20", "L22"], ["L20", "L23"],
        ["L21", "L23"], ["L21", "L24"],
        ["L22", "L23"], ["L22", "L24"],
    ],
    2: [
        ["L27", "L28"], ["L27", "L30"], ["L27", "L32"], ["L27", "L33"],
        ["L28", "L30"], ["L28", "L31"], ["L28", "L40"],
        ["L29", "L31"], ["L29", "L32"], ["L29", "L35"], ["L29", "L41"],
        ["L30", "L31"], ["L30", "L32"],
        ["L33", "L34"],["L33", "L36"], ["L33", "L38"],
        ["L34", "L36"], ["L34", "L37"], ["L34", "L46"],
        ["L35", "L37"], ["L35", "L38"], ["L35", "L47"],
        ["L36", "L37"], ["L36", "L38"],
        ["L39", "L40"], ["L39", "L42"], ["L39", "L44"], ["L39", "L45"],
        ["L40", "L42"], ["L40", "L43"],
        ["L41", "L43"], ["L41", "L44"], ["L41", "L47"],
        ["L42", "L43"], ["L42", "L44"],
        ["L45", "L46"], ["L45", "L48"],["L45", "L50"],
        ["L46", "L48"], ["L46", "L49"],
        ["L47", "L49"], ["L47", "L50"],
        ["L48", "L49"], ["L48", "L50"],
    ],
    3: [
        ["L52", "L53"],["L52", "L55"], ["L52", "L57"],
        ["L53", "L55"], ["L53", "L56"],["L53", "L60"],
        ["L54", "L56"], ["L54", "L57"], ["L54", "L58"],["L54", "L61"],
        ["L55", "L56"], ["L55", "L57"],
        ["L58", "L67"],
        ["L59", "L60"],["L59", "L62"], ["L59", "L64"], ["L59", "L65"],
        ["L60", "L62"], ["L60", "L63"],
        ["L61", "L63"], ["L61", "L64"],["L61", "L67"],
        ["L62", "L63"], ["L62", "L64"],
        ["L65", "L66"],["L65", "L68"], ["L65", "L70"],
        ["L66", "L68"], ["L66", "L69"],
        ["L67", "L69"], ["L67", "L70"],
        ["L68", "L69"], ["L68", "L70"],
    ],
    4: [
        ["L71", "L72"],["L71", "L75"], 
        ["L72", "L81"],["L72", "L83"],
        ["L73", "L74"],["L73", "L76"], ["L73", "L78"], ["L73", "L79"],
        ["L74", "L76"], ["L74", "L77"],
        ["L75", "L77"], ["L75", "L78"], ["L75", "L81"],
        ["L76", "L77"], ["L76", "L78"],
        ["L79", "L80"],["L79", "L82"], ["L79", "L84"],
        ["L80", "L82"], ["L80", "L83"],
        ["L81", "L83"], ["L81", "L84"],
        ["L82", "L83"], ["L82", "L84"],
    ],
    5: [
        ["L85", "L86"], ["L85", "L87"], ["L86", "L88"], ["L87", "L88"],
    ],
}


FLOOR_REGION_TO_LOCATION: dict[int, dict[str, str]] = {
    1: {
        "L1": "outer_top_left_cap",
        "L2": "outer_upper_left_wing",
        "L3": "struct_upper_left_band",
        "L4": "location_region_L4",
        "L5": "location_region_L5",
        "L6": "location_region_L6",
        "L7": "outer_top_right_cap",
        "L8": "outer_upper_right_wing",
        "L9": "struct_upper_right_band",
        "L10": "location_region_L10",
        "L11": "location_region_L11",
        "L12": "location_region_L12",
        "L13": "outer_bottom_left_cap",
        "L14": "outer_lower_left_wing",
        "L15": "struct_lower_left_band",
        "L16": "location_region_L16",
        "L17": "location_region_L17",
        "L18": "location_region_L18",
        "L19": "outer_bottom_right_cap",
        "L20": "outer_lower_right_wing",
        "L21": "struct_lower_right_band",
        "L22": "location_region_L22",
        "L23": "location_region_L23",
        "L24": "location_region_L24",
        "L25": "roof_box_right",
        "L26": "center_atrium_floor1",
    },
    2: {
        "L27": "outer_top_left_cap",
        "L28": "outer_upper_left_wing",
        "L29": "struct_upper_left_band",
        "L30": "location_region_L30",
        "L31": "location_region_L31",
        "L32": "location_region_L32",
        "L33": "outer_top_right_cap",
        "L34": "outer_upper_right_wing",
        "L35": "struct_upper_right_band",
        "L36": "location_region_L36",
        "L37": "location_region_L37",
        "L38": "location_region_L38",
        "L39": "outer_bottom_left_cap",
        "L40": "outer_lower_left_wing",
        "L41": "struct_lower_left_band",
        "L42": "location_region_L42",
        "L43": "location_region_L43",
        "L44": "location_region_L44",
        "L45": "outer_bottom_right_cap",
        "L46": "outer_lower_right_wing",
        "L47": "struct_lower_right_band",
        "L48": "location_region_L48",
        "L49": "location_region_L49",
        "L50": "location_region_L50",
        "L51": "roof_box_right",
    },
    3: {
        "L52": "outer_top_left_cap",
        "L53": "outer_upper_left_wing",
        "L54": "struct_upper_left_band",
        "L55": "location_region_L55",
        "L56": "location_region_L56",
        "L57": "location_region_L57",
        "L58": "struct_upper_right_band",
        "L59": "outer_bottom_left_cap",
        "L60": "outer_lower_left_wing",
        "L61": "struct_lower_left_band",
        "L62": "location_region_L62",
        "L63": "location_region_L63",
        "L64": "location_region_L64",
        "L65": "outer_bottom_right_cap",
        "L66": "outer_lower_right_wing",
        "L67": "struct_lower_right_band",
        "L68": "location_region_L68",
        "L69": "location_region_L69",
        "L70": "location_region_L70",
    },
    4: {
        "L71": "struct_upper_left_band",
        "L72": "struct_upper_right_band",
        "L73": "outer_bottom_left_cap",
        "L74": "outer_lower_left_wing",
        "L75": "struct_lower_left_band",
        "L76": "location_region_L76",
        "L77": "location_region_L77",
        "L78": "location_region_L78",
        "L79": "outer_bottom_right_cap",
        "L80": "outer_lower_right_wing",
        "L81": "struct_lower_right_band",
        "L82": "location_region_L82",
        "L83": "location_region_L83",
        "L84": "location_region_L84",
    },
    5: {
        "L85": "struct_upper_left_band",
        "L86": "struct_upper_right_band",
        "L87": "struct_lower_left_band",
        "L88": "struct_lower_right_band",
    },
}


def _round_xy(xy):
    return [round(float(xy[0]), 4), round(float(xy[1]), 4)]


def _round_poly(points):
    return [[round(float(x), 4), round(float(y), 4)] for x, y in points]


def _xy_key(xy) -> tuple[float, float]:
    return (round(float(xy[0]), 4), round(float(xy[1]), 4))


def _load_manual_module(floor_id: int):
    path = MANUAL_DIR / f"floor{floor_id}.py"
    spec = importlib.util.spec_from_file_location(f"paper_floor_manual.floor{floor_id}", path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Could not load manual floor module: {path}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _sorted_unique_points(points):
    seen = {}
    for x, y in points:
        key = (round(float(x), 4), round(float(y), 4))
        seen[key] = [float(x), float(y)]
    return [seen[k] for k in sorted(seen, key=lambda p: (-p[1], p[0]))]


def _derive_corridor_nodes(geometry: dict) -> dict[str, list[float]]:
    if "corridor_nodes" in geometry:
        location_keys = {tuple(_round_xy(v)) for v in geometry.get("location_nodes", {}).values()}
        elevator_keys = {tuple(_round_xy(v)) for v in geometry.get("elevators", {}).values()}
        out: dict[str, list[float]] = {}
        name_by_xy: dict[tuple[float, float], str] = {}
        for key, xy in geometry["corridor_nodes"].items():
            rxy = tuple(_round_xy(xy))
            if rxy in location_keys or rxy in elevator_keys:
                continue
            if rxy in name_by_xy:
                raise ValueError(
                    f"Duplicate corridor-node coordinate {rxy}: "
                    f"{name_by_xy[rxy]!r} and {key!r}"
                )
            out[key] = list(rxy)
            name_by_xy[rxy] = key

        # Explicit names are useful for review, but an unnamed polyline vertex
        # must still exist in the operational route graph.
        route_points = []
        for segment in geometry.get("corridor_segments", {}).values():
            route_points.extend(segment)
        missing = []
        for xy in _sorted_unique_points(route_points):
            rxy = tuple(_round_xy(xy))
            if rxy in location_keys or rxy in elevator_keys or rxy in name_by_xy:
                continue
            missing.append(rxy)
        next_index = 1
        for rxy in missing:
            key = f"CN_auto_{next_index:02d}"
            while key in out:
                next_index += 1
                key = f"CN_auto_{next_index:02d}"
            out[key] = list(rxy)
            name_by_xy[rxy] = key
            next_index += 1
        return out

    location_keys = {tuple(_round_xy(v)) for v in geometry.get("location_nodes", {}).values()}
    elevator_keys = {tuple(_round_xy(v)) for v in geometry.get("elevators", {}).values()}
    pts = []
    for seg in geometry.get("corridor_segments", {}).values():
        pts.extend(seg)
    derived = []
    for xy in _sorted_unique_points(pts):
        key = tuple(_round_xy(xy))
        if key in location_keys or key in elevator_keys:
            continue
        derived.append(xy)
    return {f"C{i+1}": _round_xy(xy) for i, xy in enumerate(derived)}


def _build_graph_links(geometry: dict, corridor_nodes: dict[str, list[float]]):
    corridor_lookup: dict[tuple[float, float], str] = {}
    for name, xy in corridor_nodes.items():
        key = _xy_key(xy)
        if key in corridor_lookup:
            raise ValueError(
                f"Duplicate runtime corridor-node coordinate {key}: "
                f"{corridor_lookup[key]!r} and {name!r}"
            )
        corridor_lookup[key] = name
    location_lookup = {_xy_key(v): k for k, v in geometry.get("location_nodes", {}).items()}
    elevator_lookup = {_xy_key(v): k for k, v in geometry.get("elevators", {}).items()}

    corridor_connections: set[tuple[str, str]] = set()
    location_corridor_links: set[tuple[str, str]] = set()
    elevator_corridor_links: set[tuple[str, str]] = set()

    def _corridors_on_segment(a_xy, b_xy):
        ax, ay = map(float, a_xy)
        bx, by = map(float, b_xy)
        dx, dy = bx - ax, by - ay
        length_sq = dx * dx + dy * dy
        if length_sq <= 1e-16:
            return []
        length = length_sq ** 0.5
        points = []
        for key in corridor_lookup:
            px, py = key
            cross_distance = abs(dx * (py - ay) - dy * (px - ax)) / length
            if cross_distance > 1e-4:
                continue
            t = ((px - ax) * dx + (py - ay) * dy) / length_sq
            if -1e-8 <= t <= 1.0 + 1e-8:
                points.append((max(0.0, min(1.0, t)), key))
        return [key for _t, key in sorted(points)]

    def _node_kind(key):
        if key in corridor_lookup:
            return "corridor", corridor_lookup[key]
        if key in location_lookup:
            return "location", location_lookup[key]
        if key in elevator_lookup:
            return "elevator", elevator_lookup[key]
        return None, None

    def _add_link(a, b):
        a_kind, a_name = _node_kind(a)
        b_kind, b_name = _node_kind(b)
        if a_kind == "corridor" and b_kind == "corridor" and a_name != b_name:
            corridor_connections.add(tuple(sorted((a_name, b_name))))
        elif a_kind == "location" and b_kind == "corridor":
            location_corridor_links.add((a_name, b_name))
        elif b_kind == "location" and a_kind == "corridor":
            location_corridor_links.add((b_name, a_name))
        elif a_kind == "elevator" and b_kind == "corridor":
            elevator_corridor_links.add((a_name, b_name))
        elif b_kind == "elevator" and a_kind == "corridor":
            elevator_corridor_links.add((b_name, a_name))

    for seg in geometry.get("corridor_segments", {}).values():
        rounded = [_round_xy(xy) for xy in seg]
        for a_xy, b_xy in zip(rounded, rounded[1:]):
            a = _xy_key(a_xy)
            b = _xy_key(b_xy)

            # A manual polyline may use one long stroke while explicitly
            # defining intermediate junctions. Split that stroke at every
            # corridor node on it so no outer-chain or hexagon edge is lost.
            ordered = [a, *_corridors_on_segment(a_xy, b_xy), b]
            deduplicated = []
            for key in ordered:
                if not deduplicated or key != deduplicated[-1]:
                    deduplicated.append(key)
            for left, right in zip(deduplicated, deduplicated[1:]):
                _add_link(left, right)

    return (
        [[a, b] for a, b in sorted(corridor_connections)],
        [[a, b] for a, b in sorted(location_corridor_links)],
        [[a, b] for a, b in sorted(elevator_corridor_links)],
    )


def sync_layout_from_manual_floors(*, verbose: bool = True) -> Path:
    new_layout = {"floors": {}}

    for floor_id in range(1, 6):
        mod = _load_manual_module(floor_id)
        geometry = mod.canonical_geometry_definition()
        region_map = FLOOR_REGION_TO_LOCATION[floor_id]

        locations = {}
        for loc_name, region_id in region_map.items():
            region = geometry["regions"][region_id]
            locations[loc_name] = {
                "polygon": _round_poly(region["points"]),
                "center": _round_xy(geometry["location_nodes"][loc_name]),
            }

        corridor_nodes = _derive_corridor_nodes(geometry)
        corridor_connections, location_corridor_links, elevator_corridor_links = _build_graph_links(
            geometry, corridor_nodes
        )
        location_neighbors = PAPER_BASECASE_LOCATION_NEIGHBORS[floor_id]
        new_layout["floors"][str(floor_id)] = {
            "locations": locations,
            "corridors": {name: {"center": xy} for name, xy in corridor_nodes.items()},
            "corridor_connections": corridor_connections,
            "location_corridor_links": location_corridor_links,
            "elevators": {name: {"center": _round_xy(xy)} for name, xy in geometry.get("elevators", {}).items()},
            "elevator_corridor_links": elevator_corridor_links,
            "location_neighbors": location_neighbors,
        }

    rendered = json.dumps(new_layout, indent=1, ensure_ascii=False) + "\n"
    existing = LAYOUT_PATH.read_text(encoding="utf-8") if LAYOUT_PATH.is_file() else None
    if existing != rendered:
        temporary = LAYOUT_PATH.with_name(
            f".{LAYOUT_PATH.name}.{os.getpid()}.{uuid.uuid4().hex}.tmp"
        )
        temporary.write_text(rendered, encoding="utf-8")
        os.replace(temporary, LAYOUT_PATH)
    if verbose:
        print(LAYOUT_PATH)
    return LAYOUT_PATH


def main() -> None:
    sync_layout_from_manual_floors(verbose=True)


if __name__ == "__main__":
    main()
