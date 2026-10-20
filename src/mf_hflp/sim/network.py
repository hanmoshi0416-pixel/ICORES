from __future__ import annotations

import heapq
import math
from collections import defaultdict
from dataclasses import dataclass
from typing import Any

from .models import Edge, Node, RoutePlan


ALL_POLICIES = frozenset({"public", "clinical", "emergency", "staff", "clean", "dirty", "restricted"})

ELEVATOR_POLICIES = {
    "E1": frozenset({"public", "staff", "emergency"}),
    "E2": frozenset({"clinical", "staff", "emergency"}),
    "E3": frozenset({"clean", "staff"}),
    "E4": frozenset({"dirty", "restricted", "staff"}),
}

PORT_DEFINITIONS = {
    "MAIN_ENTRANCE": {"anchor": "D6", "label": "Hospital main entrance", "policies": ["public", "staff", "emergency"]},
    "EMERGENCY_ENTRANCE": {"anchor": "D16", "label": "Emergency/ambulance entrance", "policies": ["clinical", "emergency", "staff"]},
    "STAFF_ENTRANCE": {"anchor": "D10", "label": "Staff entrance", "policies": ["staff"]},
    "SERVICE_ENTRANCE": {"anchor": "D12", "label": "Logistics goods-receipt entrance", "policies": ["clean", "dirty", "restricted", "staff"]},
    "WASTE_EXIT": {"anchor": "D13", "label": "Waste removal exit", "policies": ["dirty", "restricted", "staff"]},
    "PHARMACY": {"anchor": "D12", "label": "Central pharmacy (virtual service point)", "policies": ["public", "clean", "clinical", "emergency", "staff"]},
    "BLOOD_BANK": {"anchor": "D11", "label": "Blood bank (virtual service point)", "policies": ["clean", "clinical", "emergency", "staff"]},
    "MORGUE": {"anchor": "D13", "label": "Morgue (virtual service point)", "policies": ["dirty", "restricted", "staff"]},
}

# These five names are physical interfaces between the hospital and the
# outside world.  Their coordinates must describe the as-built building, not
# whichever department happens to occupy their reference location in an
# optimized layout.  PHARMACY/BLOOD_BANK/MORGUE remain department-relative
# virtual service points.
EXTERNAL_PORT_NAMES = frozenset(
    {
        "MAIN_ENTRANCE",
        "EMERGENCY_ENTRANCE",
        "STAFF_ENTRANCE",
        "SERVICE_ENTRANCE",
        "WASTE_EXIT",
    }
)


def node_id(floor: int | str, kind: str, name: str) -> str:
    return f"{int(floor)}:{kind}:{name}"


def parse_node_id(value: str) -> tuple[int, str, str]:
    floor, kind, name = value.split(":", 2)
    return int(floor), kind, name


@dataclass(slots=True)
class NetworkStats:
    node_count: int
    edge_count: int
    floors: int
    departments: int


class HospitalNetwork:
    """Build a hospital navigation network with access policies from existing floor data."""

    def __init__(
        self,
        layout: dict[str, Any],
        distance_data: dict[str, Any],
        allocation: dict[str, Any],
        function_info: dict[str, Any],
        elevator_wait: float = 2.0,
        elevator_per_floor: float = 1.0,
        external_port_reference_allocation: dict[str, Any] | None = None,
        location_distance_matrix: Any | None = None,
    ) -> None:
        self.layout = layout
        self.distance_data = distance_data
        self.allocation = allocation
        self.function_info = function_info
        self.elevator_wait = elevator_wait
        self.elevator_per_floor = elevator_per_floor
        self.location_distance_matrix = location_distance_matrix
        self.nodes: dict[str, Node] = {}
        self.adjacency: dict[str, list[tuple[str, Edge]]] = defaultdict(list)
        self.edges: dict[tuple[str, str], Edge] = {}
        self.department_nodes = self._build_department_map(self.allocation)
        self.external_port_reference_mode = (
            "fixed_reference_allocation"
            if external_port_reference_allocation is not None
            else "current_layout_fallback"
        )
        self.external_port_reference_nodes = self._build_department_map(
            external_port_reference_allocation
            if external_port_reference_allocation is not None
            else self.allocation
        )
        self.port_nodes: dict[str, str] = {}
        self.port_anchor_nodes: dict[str, str] = {}
        self._build()

    @staticmethod
    def _build_department_map(allocation: dict[str, Any]) -> dict[str, str]:
        candidates: dict[str, list[tuple[float, int, str]]] = defaultdict(list)
        for floor_text, floor_data in allocation.get("floors", {}).items():
            for location, departments in floor_data.get("locations", {}).items():
                for department, share in departments.items():
                    candidates[str(department).strip()].append((float(share), int(floor_text), str(location).strip()))
        result = {}
        for department, options in candidates.items():
            share, floor, location = max(options, key=lambda item: (item[0], -item[1], item[2]))
            if share > 0:
                result[department] = node_id(floor, "LOC", location)
        for department, location in allocation.get("centers", {}).items():
            options = candidates.get(department, [])
            match = [(share, floor, loc) for share, floor, loc in options if loc == location and share > 0]
            if not match:
                raise ValueError(f"Explicit center {department}:{location} has no positive occupancy")
            _, floor, location = match[0]
            result[department] = node_id(floor, "LOC", location)
        return result

    def _distance_lookup(self) -> dict[tuple[str, frozenset[str]], float]:
        result = {}
        for floor, floor_data in self.distance_data.get("floors", {}).items():
            for edge in floor_data.get("edges", []):
                a = str(edge.get("from", "")).strip()
                b = str(edge.get("to", "")).strip()
                if a and b:
                    result[(str(floor), frozenset((a, b)))] = float(edge.get("distance", 1.0))
        return result

    @staticmethod
    def _euclidean(a: Node, b: Node) -> float:
        return max(0.25, math.hypot(a.x - b.x, a.y - b.y))

    def _add_node(self, node: Node) -> None:
        self.nodes[node.id] = node
        self.adjacency.setdefault(node.id, [])

    def _add_edge(
        self,
        a: str,
        b: str,
        distance: float,
        capacity: float,
        category: str,
        policies: frozenset[str] = ALL_POLICIES,
        elevator: str | None = None,
    ) -> None:
        edge = Edge(a, b, max(float(distance), 0.1), float(capacity), category, policies, elevator)
        existing = self.edges.get(edge.key)
        if existing is not None and existing.distance <= edge.distance:
            return
        if existing is not None:
            self.adjacency[existing.a] = [(n, e) for n, e in self.adjacency[existing.a] if e.key != existing.key]
            self.adjacency[existing.b] = [(n, e) for n, e in self.adjacency[existing.b] if e.key != existing.key]
        self.edges[edge.key] = edge
        self.adjacency[a].append((b, edge))
        self.adjacency[b].append((a, edge))

    def _build(self) -> None:
        distances = self._distance_lookup()
        elevator_nodes: dict[str, list[str]] = defaultdict(list)

        for floor_text, floor_data in self.layout.get("floors", {}).items():
            floor = int(floor_text)
            for name, info in floor_data.get("locations", {}).items():
                center = info.get("center")
                if center:
                    label = self._location_label(floor, name)
                    self._add_node(Node(node_id(floor, "LOC", name), floor, "LOC", name, float(center[0]), float(center[1]), label))
            for name, info in floor_data.get("corridors", {}).items():
                center = info.get("center")
                if center:
                    self._add_node(Node(node_id(floor, "COR", name), floor, "COR", name, float(center[0]), float(center[1]), name))
            for name, info in floor_data.get("elevators", {}).items():
                center = info.get("center")
                if center:
                    identifier = node_id(floor, "ELEVATOR", name)
                    self._add_node(Node(identifier, floor, "ELEVATOR", name, float(center[0]), float(center[1]), f"{name} elevator"))
                    elevator_nodes[name].append(identifier)

            def add_geometric(a: str, b: str, category: str, capacity: float) -> None:
                if a not in self.nodes or b not in self.nodes:
                    return
                a_name = self.nodes[a].name
                b_name = self.nodes[b].name
                distance = distances.get((floor_text, frozenset((a_name, b_name))))
                self._add_edge(a, b, distance or self._euclidean(self.nodes[a], self.nodes[b]), capacity, category)

            for a, b in floor_data.get("corridor_connections", []):
                add_geometric(node_id(floor, "COR", a), node_id(floor, "COR", b), "corridor", 18.0)
            # Some corridor branches in the original Hammerfest data express
            # connectivity only through location_neighbors.  We treat them as
            # room vestibules/short connector segments; otherwise a floor would
            # be split artificially into many isolated components.
            for a, b in floor_data.get("location_neighbors", []):
                add_geometric(node_id(floor, "LOC", a), node_id(floor, "LOC", b), "internal_connector", 10.0)
            for location, corridor in floor_data.get("location_corridor_links", []):
                add_geometric(node_id(floor, "LOC", location), node_id(floor, "COR", corridor), "door", 8.0)
            for elevator, corridor in floor_data.get("elevator_corridor_links", []):
                elevator_node = node_id(floor, "ELEVATOR", elevator)
                corridor_node = node_id(floor, "COR", corridor)
                if elevator_node in self.nodes and corridor_node in self.nodes:
                    self._add_edge(elevator_node, corridor_node, 1.0, 5.0, "elevator_lobby", ALL_POLICIES, elevator)

            corridor_ids = [node_id(floor, "COR", name) for name in floor_data.get("corridors", {}) if node_id(floor, "COR", name) in self.nodes]
            for elevator in floor_data.get("elevators", {}):
                elevator_node = node_id(floor, "ELEVATOR", elevator)
                if not self.adjacency.get(elevator_node) and corridor_ids:
                    nearest = min(corridor_ids, key=lambda item: self._euclidean(self.nodes[elevator_node], self.nodes[item]))
                    self._add_edge(elevator_node, nearest, self._euclidean(self.nodes[elevator_node], self.nodes[nearest]), 5.0, "elevator_lobby", ALL_POLICIES, elevator)

        # The reconstructed thesis data preserves spatial centroids, but a few
        # corridor connections were not explicitly published.  Connect to the
        # nearest component on the same floor so that simulation does not
        # produce "false unreachability" because of data gaps.
        self._connect_floor_components()

        for elevator, identifiers in elevator_nodes.items():
            policies = ELEVATOR_POLICIES.get(elevator, ALL_POLICIES)
            ordered = sorted(identifiers, key=lambda item: self.nodes[item].floor)
            for index, source in enumerate(ordered):
                for target in ordered[index + 1 :]:
                    floor_gap = abs(self.nodes[source].floor - self.nodes[target].floor)
                    self._add_edge(source, target, self.elevator_wait + floor_gap * self.elevator_per_floor, 4.0, "elevator", policies, elevator)

        self._add_ports()

    def _connect_floor_components(self) -> None:
        floors = sorted({node.floor for node in self.nodes.values()})
        for floor in floors:
            floor_nodes = {identifier for identifier, node in self.nodes.items() if node.floor == floor}
            while True:
                unseen = set(floor_nodes)
                components: list[set[str]] = []
                while unseen:
                    start = min(unseen)
                    unseen.remove(start)
                    component = {start}
                    stack = [start]
                    while stack:
                        current = stack.pop()
                        for neighbor, _edge in self.adjacency.get(current, []):
                            if neighbor in unseen and self.nodes[neighbor].floor == floor:
                                unseen.remove(neighbor)
                                component.add(neighbor)
                                stack.append(neighbor)
                    components.append(component)
                if len(components) <= 1:
                    break

                best: tuple[float, str, str] | None = None
                base = components[0]
                base_candidates = self._connector_candidates(base)
                for other in components[1:]:
                    for a in base_candidates:
                        for b in self._connector_candidates(other):
                            distance = self._euclidean(self.nodes[a], self.nodes[b])
                            candidate = (distance, a, b)
                            if best is None or candidate < best:
                                best = candidate
                if best is None:
                    break
                distance, a, b = best
                self._add_edge(a, b, distance, 14.0, "inferred_connector")

    def _connector_candidates(self, component: set[str]) -> list[str]:
        preferred = [identifier for identifier in component if self.nodes[identifier].kind in {"COR", "ELEVATOR"}]
        return sorted(preferred or component)

    def _location_label(self, floor: int, location: str) -> str:
        departments = []
        allocation = self.allocation.get("floors", {}).get(str(floor), {}).get("locations", {}).get(location, {})
        for department in allocation:
            name = self.function_info.get(department, {}).get("name", department)
            departments.append(f"{department} {name}")
        return " / ".join(departments) or location

    def _add_ports(self) -> None:
        for index, (name, definition) in enumerate(PORT_DEFINITIONS.items()):
            anchor_nodes = (
                self.external_port_reference_nodes
                if name in EXTERNAL_PORT_NAMES
                else self.department_nodes
            )
            anchor = anchor_nodes.get(definition["anchor"])
            if not anchor or anchor not in self.nodes:
                continue
            anchor_node = self.nodes[anchor]
            angle = (index / max(len(PORT_DEFINITIONS), 1)) * math.tau
            x = anchor_node.x + math.cos(angle) * 4.0
            y = anchor_node.y + math.sin(angle) * 4.0
            identifier = node_id(anchor_node.floor, "PORT", name)
            self._add_node(Node(identifier, anchor_node.floor, "PORT", name, x, y, definition["label"]))
            policies = frozenset(definition["policies"])
            self._add_edge(identifier, anchor, 2.0, 12.0, "port", policies)
            self.port_nodes[name] = identifier
            self.port_anchor_nodes[name] = anchor

    def external_port_signature(self) -> dict[str, Any]:
        """Return the physical external-port definition used by this network.

        This compact signature is persisted in E8 outputs and compared across
        layouts.  Any moving/missing entrance therefore fails the final E8
        audit instead of silently changing travel times.
        """

        ports: dict[str, Any] = {}
        for name in sorted(EXTERNAL_PORT_NAMES):
            identifier = self.port_nodes.get(name)
            anchor = self.port_anchor_nodes.get(name)
            if identifier is None or anchor is None:
                ports[name] = {"missing": True}
                continue
            node = self.nodes[identifier]
            ports[name] = {
                "port_node": identifier,
                "anchor_node": anchor,
                "floor": int(node.floor),
                "x": round(float(node.x), 6),
                "y": round(float(node.y), 6),
            }
        return {
            "reference_mode": self.external_port_reference_mode,
            "ports": ports,
        }

    def resolve_stop(self, stop: str) -> str | None:
        if stop in self.port_nodes:
            return self.port_nodes[stop]
        return self.department_nodes.get(stop)

    def stop_distance(self, origin: str, destination: str) -> int:
        """Return integer OD distance between two task stops.

        Departments map to their allocated L-location.  Physical entrances and
        virtual service points map to their L-location anchors.  This keeps the
        reported movement distance entirely on the published 88x88 matrix,
        while the detailed graph remains available for route animation and
        edge-capacity reservation.
        """

        if self.location_distance_matrix is None:
            raise RuntimeError("L1..L88 distance matrix is required for simulation")
        source = self._stop_location_id(origin)
        target = self._stop_location_id(destination)
        value = float(self.location_distance_matrix[source - 1][target - 1])
        rounded = round(value)
        if not math.isclose(value, rounded, rel_tol=0.0, abs_tol=1e-9):
            raise ValueError(
                f"distance matrix entry L{source}->L{target} is not an integer: {value}"
            )
        return int(rounded)

    def _stop_location_id(self, stop: str) -> int:
        identifier = self.port_anchor_nodes.get(stop)
        if identifier is None:
            identifier = self.department_nodes.get(stop)
        node = self.nodes.get(identifier or "")
        if node is None or node.kind != "LOC" or not node.name.startswith("L"):
            raise ValueError(f"stop does not resolve to an L1..L88 location: {stop}")
        try:
            location = int(node.name[1:])
        except ValueError as exc:
            raise ValueError(f"invalid location identifier for stop {stop}: {node.name}") from exc
        if not 1 <= location <= 88:
            raise ValueError(f"location is outside L1..L88 for stop {stop}: {node.name}")
        return location

    def shortest_path(self, source: str, target: str, policy: str) -> RoutePlan | None:
        if source not in self.nodes or target not in self.nodes:
            return None
        queue: list[tuple[float, str]] = [(0.0, source)]
        distances = {source: 0.0}
        previous: dict[str, str] = {}
        while queue:
            distance, current = heapq.heappop(queue)
            if current == target:
                break
            if distance > distances.get(current, float("inf")):
                continue
            for neighbor, edge in self.adjacency.get(current, []):
                if not edge.permits(policy):
                    continue
                penalty = self._policy_penalty(edge, policy)
                candidate = distance + edge.distance * penalty
                if candidate < distances.get(neighbor, float("inf")):
                    distances[neighbor] = candidate
                    previous[neighbor] = current
                    heapq.heappush(queue, (candidate, neighbor))
        if target not in distances:
            return None
        nodes = [target]
        while nodes[-1] != source:
            nodes.append(previous[nodes[-1]])
        nodes.reverse()
        physical_distance = sum(self.edges[tuple(sorted((a, b)))].distance for a, b in zip(nodes, nodes[1:]))
        return RoutePlan(nodes, physical_distance)

    @staticmethod
    def _policy_penalty(edge: Edge, policy: str) -> float:
        if edge.category == "corridor" and policy in {"dirty", "restricted"}:
            return 1.12
        if edge.category == "elevator_lobby" and policy in {"clean", "dirty", "restricted"}:
            return 1.05
        return 1.0

    def edge_between(self, a: str, b: str) -> Edge:
        return self.edges[tuple(sorted((a, b)))]

    def stats(self) -> NetworkStats:
        return NetworkStats(len(self.nodes), len(self.edges), len(self.layout.get("floors", {})), len(self.department_nodes))

    def simplified_layout(self) -> dict[str, Any]:
        floors = {}
        for floor, data in self.layout.get("floors", {}).items():
            floors[floor] = {
                "locations": [
                    {
                        "id": name,
                        "polygon": info.get("polygon", []),
                        "center": info.get("center", []),
                        "label": self.nodes.get(node_id(floor, "LOC", name), Node("", int(floor), "", "", 0, 0)).label,
                    }
                    for name, info in data.get("locations", {}).items()
                ],
                "elevators": [
                    {"id": name, "center": info.get("center", []), "policies": sorted(ELEVATOR_POLICIES.get(name, ALL_POLICIES))}
                    for name, info in data.get("elevators", {}).items()
                ],
            }
        return {"floors": floors}
