"""
Instance loader for the Hammerfest case study bundle.
"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np


DATA_DIR = Path(__file__).resolve().parent.parent / "data"
DEFAULT_BUNDLE = DATA_DIR / "hammerfest_case_bundle.json"
DEFAULT_DMATRIX = DATA_DIR / "distance_matrix_88x88.csv"
DEFAULT_LAYOUT = DATA_DIR / "layout.json"
MANUAL_LAYOUT_NEIGHBOR_PATCHES = [
    # Floor 2: connect the two inner upper clusters across the central opening.
    (32, 35),
    # Floor 3: avoids isolating the top-right large location from the nearby ward strip.
    (57, 58),
    # Floor 5: one extra bridge is enough for a center to span the full four-location floor.
    (85, 88),
]
# For paper_manual, the user-curated L-L relations are the final semantic
# neighbor graph. Do not add patches and do not expand by hop count.
PAPER_MANUAL_BASE_PATCHES: list[tuple[int, int]] = []
PAPER_MANUAL_HOPS_BY_FLOOR: dict[int, int] = {}


@dataclass
class Instance:
    """The Hammerfest case-study MILP instance."""

    functions: list[int]
    locations: list[int]
    floors: list[int]
    area_function: dict[int, int]
    area_location: dict[int, float]
    distance: np.ndarray
    floor_distance: np.ndarray
    proximity: dict[tuple[int, int], float]
    proximity_matrix: np.ndarray
    alpha_r: list[float] = field(default_factory=lambda: [1.0])
    floor_of: dict[int, int] = field(default_factory=dict)
    neighbors: dict[int, list[int]] = field(default_factory=dict)
    manual_neighbor_patches: list[tuple[int, int]] = field(default_factory=list)
    neighbor_hops_by_floor: dict[int, int] = field(default_factory=dict)
    max_centers: dict[int, int] = field(default_factory=dict)
    max_funcs_per_node: dict[int, int] = field(default_factory=dict)
    window_locations: list[int] = field(default_factory=list)
    max_spread: dict[int, int] = field(default_factory=dict)
    locks: dict = field(default_factory=dict)
    delta: float = 0.15
    gamma: float = 0.10
    area_increase_pct: float = 5.0
    n_functions: int = 57
    n_locations: int = 88
    n_floors: int = 5

    def dist(self, i: int, j: int) -> int:
        return int(self.distance[i - 1, j - 1])

    def prox(self, f: int, g: int) -> float:
        if f == g:
            return 0
        value = float(self.proximity_matrix[f - 1, g - 1])
        return int(value) if value.is_integer() else value

    def locations_on_floor(self, e: int) -> list[int]:
        return [i for i in self.locations if self.floor_of[i] == e]

    def is_window_location(self, i: int) -> bool:
        return i in self.window_locations

    def locked_to_floor(self, f: int) -> int | None:
        for e, funs in self.locks.get("locked_to_floor", {}).items():
            if f in funs:
                return int(e)
        return None

    def forbidden_floors(self, f: int) -> list[int]:
        bad = set()
        for key, funs in self.locks.get("not_in_floors", {}).items():
            if f in funs:
                lo, hi = key.split("-")
                for e in range(int(lo), int(hi) + 1):
                    bad.add(e)
        return sorted(bad)

    def center_locked_to(self, f: int) -> int | None:
        for loc_str, funs in self.locks.get("center_in_location", {}).items():
            if f in funs:
                return int(loc_str)
        return None

    def covers_required(self, f: int) -> list[int]:
        out = []
        for loc_str, funs in self.locks.get("covers_location", {}).items():
            if f in funs:
                out.append(int(loc_str))
        return out

    def window_required(self, f: int) -> bool:
        return f in self.locks.get("locked_to_windows", [])

    def same_floor_pairs(self) -> list[tuple[int, int]]:
        return [tuple(p) for p in self.locks.get("same_floor_pairs", [])]


def load_instance(
    bundle_path: str | os.PathLike = DEFAULT_BUNDLE,
    dmatrix_path: str | os.PathLike = DEFAULT_DMATRIX,
    layout_path: str | os.PathLike = DEFAULT_LAYOUT,
    area_increase_pct: float = 5.0,
    apply_locks: bool = True,
    proximity_set: int = 1,
    proximity_weights: dict[int, float] | None = None,
    neighbor_mode: str = "layout_neighbors",
    neighbor_distance_threshold: int = 14,
    layout_neighbor_hops: int = 2,
    delta: float = 0.15,
    gamma: float = 0.10,
) -> Instance:
    """Build an Instance from the bundled JSON and CSV data."""
    with open(bundle_path, encoding="utf-8") as f:
        bundle = json.load(f)

    functions = [fdata["id"] for fdata in bundle["functions"]]
    locations = list(range(1, 89))
    floors = [1, 2, 3, 4, 5]

    area_function = {fdata["id"]: fdata["area_m2"] for fdata in bundle["functions"]}
    max_spread = {fdata["id"]: fdata["max_spread"] for fdata in bundle["functions"]}

    # Per-location areas reconstructed to match the thesis floor totals in Table 8.1.
    base_location_areas = {
        1: 250,
        2: 200,
        3: 250,
        4: 110,
        5: 167.5,
        6: 167.5,
        7: 250,
        8: 200,
        9: 250,
        10: 110,
        11: 110,
        12: 110,
        13: 250,
        14: 200,
        15: 250,
        16: 110,
        17: 110,
        18: 110,
        19: 250,
        20: 200,
        21: 250,
        22: 110,
        23: 110,
        24: 110,
        25: 250,
        26: 335,
        27: 250,
        28: 200,
        29: 250,
        30: 110,
        31: 110,
        32: 110,
        33: 250,
        34: 200,
        35: 250,
        36: 110,
        37: 110,
        38: 110,
        39: 250,
        40: 200,
        41: 250,
        42: 110,
        43: 110,
        44: 110,
        45: 250,
        46: 200,
        47: 250,
        48: 110,
        49: 110,
        50: 110,
        51: 250,
        52: 280,
        53: 200,
        54: 250,
        55: 110,
        56: 110,
        57: 110,
        58: 250,
        59: 200,
        60: 250,
        61: 250,
        62: 110,
        63: 110,
        64: 110,
        65: 250,
        66: 200,
        67: 250,
        68: 110,
        69: 110,
        70: 110,
        71: 330,
        72: 330,
        73: 250,
        74: 200,
        75: 250,
        76: 110,
        77: 110,
        78: 110,
        79: 250,
        80: 200,
        81: 250,
        82: 110,
        83: 110,
        84: 110,
        85: 250,
        86: 250,
        87: 250,
        88: 250,
    }

    floor_of = {int(k): v for k, v in bundle["location_to_floor"].items()}
    area_location = {
        i: base_location_areas[i] * (1 + area_increase_pct / 100.0) for i in locations
    }

    distance = np.loadtxt(dmatrix_path, delimiter=",", skiprows=1, dtype=int)
    floor_distance = np.zeros((5, 5), int)
    for e in range(5):
        for d in range(5):
            if e != d:
                # Table 8.1: elevator waiting time 2 plus 1 per floor travelled.
                floor_distance[e, d] = 2 + abs(e - d)

    if proximity_weights is not None:
        proximity_matrix = _weighted_proximity_matrix(bundle, proximity_weights)
        alpha_r = [float(proximity_weights[set_id]) for set_id in sorted(proximity_weights)]
    elif proximity_set == 1:
        proximity_matrix = np.array(bundle["proximity_matrix_set1"], int)
        alpha_r = [1.0]
    elif proximity_set == 2:
        if "proximity_matrix_set2" not in bundle:
            raise KeyError("proximity_matrix_set2 missing from bundle")
        proximity_matrix = np.array(bundle["proximity_matrix_set2"], int)
        alpha_r = [1.0]
    elif proximity_set == 3:
        if "proximity_matrix_set3" not in bundle:
            raise KeyError("proximity_matrix_set3 missing from bundle")
        proximity_matrix = np.array(bundle["proximity_matrix_set3"], int)
        alpha_r = [1.0]
    else:
        raise ValueError(f"proximity_set must be 1, 2, or 3; got {proximity_set}")

    proximity: dict[tuple[int, int], float] = {}
    for i in range(57):
        for j in range(i + 1, 57):
            if proximity_matrix[i, j] > 0:
                value = float(proximity_matrix[i, j])
                proximity[(i + 1, j + 1)] = int(value) if value.is_integer() else value
                proximity[(j + 1, i + 1)] = int(value) if value.is_integer() else value

    if neighbor_mode == "bundle":
        neighbors = {int(k): sorted(int(v) for v in vals) for k, vals in bundle["neighbors"].items()}
    elif neighbor_mode == "distance_threshold":
        neighbors = _derive_neighbors_from_distance(
            locations=locations,
            floor_of=floor_of,
            distance=distance,
            threshold=neighbor_distance_threshold,
        )
    elif neighbor_mode == "layout_neighbors":
        base_neighbors = _load_layout_neighbor_base_graph(
            layout_path=layout_path,
            locations=locations,
        )
        _apply_manual_neighbor_patches(base_neighbors, MANUAL_LAYOUT_NEIGHBOR_PATCHES)
        neighbors = _expand_layout_neighbors(
            base_neighbors=base_neighbors,
            locations=locations,
            hops=layout_neighbor_hops,
        )
    elif neighbor_mode == "paper_manual":
        base_neighbors = _load_layout_neighbor_base_graph(
            layout_path=layout_path,
            locations=locations,
        )
        neighbors = {i: sorted(base_neighbors[i]) for i in locations}
    else:
        raise ValueError(
            "neighbor_mode must be 'paper_manual', 'layout_neighbors', 'bundle', or "
            f"'distance_threshold'; got {neighbor_mode!r}"
        )

    max_centers = {}
    max_funcs_per_node = {}
    for i in locations:
        q_base = base_location_areas[i]
        max_centers[i] = 2 if q_base >= 200 else 1
        max_funcs_per_node[i] = 2

    # Appendix C places three centers at L26 for instance 1.
    max_centers[26] = max(max_centers[26], 3)
    max_funcs_per_node[26] = max(max_funcs_per_node[26], 3)

    # In the thesis, "no locks" instances still keep the location-cover requirements
    # used to force emergency/main entrance presence.
    locks = (
        bundle["locks"]
        if apply_locks
        else {"covers_location": bundle["locks"].get("covers_location", {})}
    )
    window_locations = list(bundle["locks"].get("window_locations", []))

    inst = Instance(
        functions=functions,
        locations=locations,
        floors=floors,
        area_function=area_function,
        area_location=area_location,
        distance=distance,
        floor_distance=floor_distance,
        proximity=proximity,
        proximity_matrix=proximity_matrix,
        alpha_r=alpha_r,
        floor_of=floor_of,
        neighbors=neighbors,
        manual_neighbor_patches=(
            PAPER_MANUAL_BASE_PATCHES.copy()
            if neighbor_mode == "paper_manual"
            else MANUAL_LAYOUT_NEIGHBOR_PATCHES.copy() if neighbor_mode == "layout_neighbors" else []
        ),
        neighbor_hops_by_floor=PAPER_MANUAL_HOPS_BY_FLOOR.copy() if neighbor_mode == "paper_manual" else {},
        max_centers=max_centers,
        max_funcs_per_node=max_funcs_per_node,
        window_locations=window_locations,
        max_spread=max_spread,
        locks=locks,
        delta=delta,
        gamma=gamma,
        area_increase_pct=area_increase_pct,
    )
    setattr(inst, "_function_list", bundle["functions"])
    return inst


def _derive_neighbors_from_distance(
    *,
    locations: list[int],
    floor_of: dict[int, int],
    distance: np.ndarray,
    threshold: int,
) -> dict[int, list[int]]:
    """Build same-floor neighborhood sets from the distance matrix."""
    neighbors: dict[int, list[int]] = {}
    for i in locations:
        candidates = []
        for j in locations:
            if i == j or floor_of[i] != floor_of[j]:
                continue
            if int(distance[i - 1, j - 1]) <= threshold:
                candidates.append(j)
        neighbors[i] = sorted(candidates)
    return neighbors


def _weighted_proximity_matrix(bundle: dict, weights: dict[int, float]) -> np.ndarray:
    if not weights:
        raise ValueError("proximity_weights must not be empty")

    out = np.zeros((57, 57), dtype=float)
    for set_id, weight in sorted(weights.items()):
        if set_id not in (1, 2, 3):
            raise ValueError(f"proximity_weights keys must be 1, 2, or 3; got {set_id}")
        key = f"proximity_matrix_set{set_id}"
        if key not in bundle:
            raise KeyError(f"{key} missing from bundle")
        out += float(weight) * np.array(bundle[key], dtype=float)
    return out


def _load_layout_neighbor_base_graph(
    *,
    layout_path: str | os.PathLike,
    locations: list[int],
 ) -> dict[int, set[int]]:
    """
    Load same-floor neighbor relations from data/layout.json.

    The thesis discusses neighbor definitions as a modeling choice that strongly
    affects scattering. Using the explicit layout neighbor graph is closer to the
    paper's intention than rebuilding a denser graph from a distance threshold.
    """
    layout = json.loads(Path(layout_path).read_text(encoding="utf-8"))
    base_neighbors: dict[int, set[int]] = {i: set() for i in locations}
    for floor_data in layout.get("floors", {}).values():
        for pair in floor_data.get("location_neighbors", []):
            if len(pair) != 2:
                continue
            a_name, b_name = pair
            if not (isinstance(a_name, str) and isinstance(b_name, str)):
                continue
            if not (a_name.startswith("L") and b_name.startswith("L")):
                continue
            try:
                a = int(a_name[1:])
                b = int(b_name[1:])
            except ValueError:
                continue
            if a in base_neighbors and b in base_neighbors and a != b:
                base_neighbors[a].add(b)
                base_neighbors[b].add(a)

    return base_neighbors


def _apply_manual_neighbor_patches(
    base_neighbors: dict[int, set[int]],
    patches: list[tuple[int, int]],
) -> None:
    for a, b in patches:
        if a in base_neighbors and b in base_neighbors and a != b:
            base_neighbors[a].add(b)
            base_neighbors[b].add(a)


def _expand_layout_neighbors(
    *,
    base_neighbors: dict[int, set[int]],
    locations: list[int],
    hops: int | None = None,
    hops_by_floor: dict[int, int] | None = None,
    floor_of: dict[int, int] | None = None,
) -> dict[int, list[int]]:
    if hops_by_floor is not None and floor_of is None:
        raise ValueError("floor_of is required when hops_by_floor is provided")

    expanded: dict[int, list[int]] = {}
    for src in locations:
        max_hops = hops if hops is not None else int(hops_by_floor.get(floor_of[src], 1))
        if max_hops <= 1:
            expanded[src] = sorted(base_neighbors[src])
            continue

        seen = {src}
        frontier = {src}
        reach: set[int] = set()
        for _ in range(max_hops):
            nxt: set[int] = set()
            for node in frontier:
                for nbr in base_neighbors[node]:
                    if nbr not in seen:
                        seen.add(nbr)
                        nxt.add(nbr)
                        reach.add(nbr)
            frontier = nxt
            if not frontier:
                break
        expanded[src] = sorted(reach)
    return expanded
