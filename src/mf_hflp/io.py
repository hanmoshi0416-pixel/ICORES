from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import numpy as np

from hammerfest.data import Instance, load_instance

from .paths import data_dir, ensure_parent
from .types import LayoutSolution


def load_json(path: str | Path) -> dict[str, Any]:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def write_json(path: str | Path, payload: Any) -> Path:
    target = ensure_parent(Path(path))
    target.write_text(json.dumps(payload, ensure_ascii=False, indent=2, allow_nan=False), encoding="utf-8")
    return target


def load_hammerfest_instance(
    *,
    area_increase_pct: float = 8.0,
    apply_locks: bool = True,
    neighbor_mode: str = "layout_neighbors",
    layout_neighbor_hops: int = 2,
    delta: float = 0.15,
    gamma: float = 0.10,
) -> Instance:
    base = data_dir() / "base"
    instance = load_instance(
        bundle_path=base / "hammerfest_case_bundle.json",
        dmatrix_path=base / "distance_matrix_88x88.csv",
        layout_path=base / "hammerfest_layout.json",
        area_increase_pct=area_increase_pct,
        apply_locks=apply_locks,
        neighbor_mode=neighbor_mode,
        layout_neighbor_hops=layout_neighbor_hops,
        delta=delta,
        gamma=gamma,
    )
    adjacency = {str(i): sorted(instance.neighbors[i]) for i in instance.locations}
    instance.neighborhood_metadata = {
        "mode": neighbor_mode,
        "hops": 1 if neighbor_mode == "paper_manual" else layout_neighbor_hops if neighbor_mode == "layout_neighbors" else None,
        "source": "data/base/hammerfest_layout.json: floors.*.location_neighbors",
        "edge_count": sum(len(v) for v in adjacency.values()) // 2,
        "adjacency_sha256": hashlib.sha256(json.dumps(adjacency, sort_keys=True).encode()).hexdigest(),
        "area_increase_pct": area_increase_pct,
    }
    if neighbor_mode == "paper_manual":
        instance.neighborhood_metadata["addition_policy"] = {
            "automatic_additions": False,
            "manual_visual_confirmation_required": True,
            "definition": "same-floor locations visually immediately adjacent to the selected center location",
            "maximum_added_locations_per_center": 2,
            "distance_matrix_role": "audit only; never sufficient by itself",
        }
    return instance


def load_simulation_data() -> dict[str, Any]:
    root = data_dir() / "simulation"
    return {
        "layout": load_json(root / "layout.json"),
        "distance": load_json(root / "distance.json"),
        "dataset_info": load_json(root / "dataset_info.json"),
        "scenarios": load_json(root / "scenarios.json"),
        "alloc_1": load_json(root / "alloc_1.json"),
        "alloc_2": load_json(root / "alloc_2.json"),
    }


def load_location_distance_matrix(path: str | Path | None = None) -> np.ndarray:
    """Load and validate the integer L1..L88 OD distance matrix.

    Dynamic routes still use the detailed corridor graph for animation and
    capacity reservations.  Reported movement distance, however, must use the
    same location-to-location matrix as the facility-layout models.
    """

    target = Path(path) if path is not None else data_dir() / "base" / "distance_matrix_88x88.csv"
    matrix = np.loadtxt(target, delimiter=",", skiprows=1, dtype=float)
    if matrix.shape != (88, 88):
        raise ValueError(f"distance matrix must be 88x88; got {matrix.shape} from {target}")
    if not np.all(np.isfinite(matrix)):
        raise ValueError(f"distance matrix contains non-finite values: {target}")
    rounded = np.rint(matrix)
    if not np.allclose(matrix, rounded, rtol=0.0, atol=1e-9):
        raise ValueError(f"distance matrix must contain integers only: {target}")
    if np.any(rounded < 0):
        raise ValueError(f"distance matrix contains negative values: {target}")
    if not np.array_equal(rounded, rounded.T):
        raise ValueError(f"distance matrix must be symmetric: {target}")
    if np.any(np.diag(rounded) != 0):
        raise ValueError(f"distance matrix diagonal must be zero: {target}")
    return rounded.astype(int)


def write_solution(path: str | Path, solution: LayoutSolution) -> Path:
    return write_json(path, solution.to_dict())


def load_solution(path: str | Path) -> LayoutSolution:
    return LayoutSolution.from_dict(load_json(path))


def allocation_to_centers(allocation: dict[str, Any]) -> dict[int, int]:
    """Extract the largest-share location for each Df function from alloc JSON."""
    from .sim.network import HospitalNetwork
    mapping = HospitalNetwork._build_department_map(allocation)
    return {int(f[1:]): int(node.rsplit("L", 1)[-1]) for f, node in mapping.items()}



def centers_to_allocation(
    solution: LayoutSolution,
    *,
    base_allocation: dict[str, Any] | None = None,
    replace_functions: set[int] | None = None,
    location_to_floor: dict[int, int],
) -> dict[str, Any]:
    """Export centers/fractions as the visualisation-compatible alloc JSON format.

    When a base allocation is supplied, only the selected R-instance functions are
    replaced; all remaining F-instance functions retain their baseline placement.
    """
    floors: dict[str, dict[str, dict[str, dict[str, float]]]] = {
        str(floor): {"locations": {}} for floor in sorted(set(location_to_floor.values()))
    }
    if base_allocation:
        for floor, floor_data in base_allocation.get("floors", {}).items():
            floors.setdefault(str(floor), {"locations": {}})
            for location, shares in floor_data.get("locations", {}).items():
                copied = {str(name): float(value) for name, value in shares.items()}
                if copied:
                    floors[str(floor)]["locations"][str(location)] = copied

    chosen = replace_functions if replace_functions is not None else set(solution.placements or solution.centers)
    for floor_data in floors.values():
        for location, shares in list(floor_data["locations"].items()):
            for function in chosen:
                shares.pop(f"D{function}", None)
            if not shares:
                del floor_data["locations"][location]

    for function in chosen:
        placements = solution.placements.get(function) or ([solution.centers[function]] if function in solution.centers else [])
        for location in placements:
            fraction = float(solution.fractions.get((function, location), 0.0))
            if fraction <= 1e-8 and solution.centers.get(function) == location:
                fraction = 1.0
            if fraction <= 1e-8:
                continue
            floor = str(location_to_floor[location])
            location_name = f"L{location}"
            shares = floors[floor]["locations"].setdefault(location_name, {})
            shares[f"D{function}"] = round(fraction, 8)

    explicit = {f"D{f}": f"L{i}" for f, i in allocation_to_centers(base_allocation or {}).items()}
    explicit.update({f"D{f}": f"L{solution.centers[f]}" for f in chosen if f in solution.centers})
    return {"floors": floors, "centers": explicit, "center_rule": "explicit_optimization_center"}
