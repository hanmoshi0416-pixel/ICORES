from __future__ import annotations

import gzip
import heapq
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np

from .constants import FLOW_CLASSES, FLOW_POLICY
from .io import load_simulation_data
from .sim.network import HospitalNetwork


def _edge_hazard(category: str) -> float:
    return {
        "elevator": 1.6,
        "elevator_lobby": 1.35,
        "corridor": 1.0,
        "internal_connector": 1.1,
        "inferred_connector": 1.2,
        "door": 0.65,
        "port": 0.5,
    }.get(category, 1.0)


@dataclass(slots=True)
class NetworkArtifacts:
    allocation_id: str
    distances: dict[str, np.ndarray]
    paths: dict[str, list[str]]
    edges: dict[str, dict[str, Any]]
    subnet_edges: dict[str, list[str]]
    location_nodes: dict[int, str]
    metadata: dict[str, Any]

    def path_edges(self, flow_class: str, origin: int, destination: int) -> list[str]:
        return self.paths.get(f"{flow_class}:{origin}:{destination}", [])

    def distance(self, flow_class: str, origin: int, destination: int) -> float:
        return float(self.distances[flow_class][origin - 1, destination - 1])

    def save(self, directory: str | Path) -> Path:
        root = Path(directory)
        root.mkdir(parents=True, exist_ok=True)
        np.savez_compressed(root / "distances.npz", **self.distances)
        (root / "network_meta.json").write_text(
            json.dumps(
                {
                    "allocation_id": self.allocation_id,
                    "edges": self.edges,
                    "subnet_edges": self.subnet_edges,
                    "location_nodes": {str(key): value for key, value in self.location_nodes.items()},
                    "metadata": self.metadata,
                },
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )
        with gzip.open(root / "path_edges.json.gz", "wt", encoding="utf-8") as handle:
            json.dump(self.paths, handle, ensure_ascii=False)
        return root

    @classmethod
    def load(cls, directory: str | Path) -> "NetworkArtifacts":
        root = Path(directory)
        meta = json.loads((root / "network_meta.json").read_text(encoding="utf-8"))
        with np.load(root / "distances.npz", allow_pickle=False) as payload:
            distances = {key: np.array(payload[key], dtype=float) for key in FLOW_CLASSES}
        with gzip.open(root / "path_edges.json.gz", "rt", encoding="utf-8") as handle:
            paths = json.load(handle)
        return cls(
            allocation_id=meta["allocation_id"],
            distances=distances,
            paths=paths,
            edges=meta["edges"],
            subnet_edges=meta["subnet_edges"],
            location_nodes={int(key): value for key, value in meta["location_nodes"].items()},
            metadata=meta.get("metadata", {}),
        )


def build_multinetwork(
    allocation_id: str = "alloc_1",
    *,
    exposure_window_min: float = 60.0,
) -> NetworkArtifacts:
    data = load_simulation_data()
    allocation = data[allocation_id]
    network = HospitalNetwork(
        data["layout"],
        data["distance"],
        allocation,
        data["dataset_info"].get("functions", {}),
        float(data["dataset_info"].get("footprint", {}).get("elevator_wait_units", 2.0)),
        float(data["dataset_info"].get("footprint", {}).get("elevator_per_floor_units", 1.0)),
        external_port_reference_allocation=data["alloc_1"],
    )
    location_nodes = {
        int(node.name[1:]): identifier
        for identifier, node in network.nodes.items()
        if node.kind == "LOC" and node.name.startswith("L") and node.name[1:].isdigit()
    }
    if set(location_nodes) != set(range(1, 89)):
        raise ValueError("The layout must expose locations L1..L88")

    ordered_edges = sorted(network.edges.items())
    edge_ids = {key: f"e{index:04d}" for index, (key, _edge) in enumerate(ordered_edges, start=1)}
    edges = {}
    for key, edge in ordered_edges:
        a = network.nodes[edge.a]
        b = network.nodes[edge.b]
        edge_id = edge_ids[key]
        edges[edge_id] = {
            "id": edge_id,
            "a": edge.a,
            "b": edge.b,
            "floor_a": a.floor,
            "floor_b": b.floor,
            "x_a": a.x,
            "y_a": a.y,
            "x_b": b.x,
            "y_b": b.y,
            "category": edge.category,
            "elevator": edge.elevator,
            "capacity": edge.capacity_per_min,
            "distance": edge.distance,
            "allowed_policies": sorted(edge.allowed_policies),
            # Optimisation uses a daily OD matrix.  Lambda therefore represents
            # a configurable critical overlap window, not raw per-minute flow.
            "exposure_threshold": edge.capacity_per_min * exposure_window_min,
            "hazard": _edge_hazard(edge.category),
        }

    distances = {key: np.zeros((88, 88), dtype=float) for key in FLOW_CLASSES}
    paths: dict[str, list[str]] = {}
    for flow_class in FLOW_CLASSES:
        policy = FLOW_POLICY[flow_class]
        for origin in range(1, 89):
            source = location_nodes[origin]
            for destination in range(1, 89):
                if origin == destination:
                    paths[f"{flow_class}:{origin}:{destination}"] = []
                    continue
                plan = network.shortest_path(source, location_nodes[destination], policy)
                if plan is None:
                    raise ValueError(f"{flow_class}: no feasible path from L{origin} to L{destination}")
                distances[flow_class][origin - 1, destination - 1] = plan.distance
                paths[f"{flow_class}:{origin}:{destination}"] = [edge_ids[network.edge_between(a, b).key] for a, b in zip(plan.nodes, plan.nodes[1:])]

    subnet_edges = {
        flow_class: [edge_id for key, edge_id in edge_ids.items() if network.edges[key].permits(FLOW_POLICY[flow_class])]
        for flow_class in FLOW_CLASSES
    }
    return NetworkArtifacts(
        allocation_id=allocation_id,
        distances=distances,
        paths=paths,
        edges=edges,
        subnet_edges=subnet_edges,
        location_nodes=location_nodes,
        metadata={
            "flow_policy": FLOW_POLICY,
            "network_nodes": len(network.nodes),
            "network_edges": len(network.edges),
            "exposure_window_min": exposure_window_min,
            "inferred_edges": [edge_id for edge_id, item in edges.items() if item["category"] == "inferred_connector"],
        },
    )


def validate_distance_pairs(artifacts: NetworkArtifacts, pairs: list[tuple[int, int]] | None = None) -> list[dict[str, Any]]:
    chosen = pairs or [(1, 2), (8, 48), (16, 72), (25, 85), (44, 57)]
    rows = []
    for origin, destination in chosen:
        row = {"origin": origin, "destination": destination}
        for flow_class in FLOW_CLASSES:
            row[f"D_{flow_class}"] = artifacts.distance(flow_class, origin, destination)
            row[f"edges_{flow_class}"] = len(artifacts.path_edges(flow_class, origin, destination))
        row["P_minus_W"] = row["D_P"] - row["D_W"]
        rows.append(row)
    return rows
