from __future__ import annotations

import math
from collections import defaultdict
from statistics import mean
from typing import Any

from .models import FLOW_NAMES_ZH, Flow, FlowResult
from .network import HospitalNetwork


DELIVERY_TYPES = {"clean_supply", "medicine", "blood_product", "meal", "clean_linen", "equipment"}
WASTE_TYPES = {"dirty_linen", "infectious_waste", "general_waste", "body_transport"}
CLEAN_POLICIES = {"clean", "clinical"}
DIRTY_POLICIES = {"dirty", "restricted"}


class SimulationEngine:
    def __init__(self, network: HospitalNetwork, max_time: int = 1800) -> None:
        self.network = network
        self.max_time = max_time
        self.edge_usage: dict[tuple[str, str], dict[int, float]] = defaultdict(lambda: defaultdict(float))
        self.edge_policies: dict[tuple[str, str], dict[int, set[str]]] = defaultdict(lambda: defaultdict(set))
        self.edge_flow_count: dict[tuple[str, str], int] = defaultdict(int)
        self.edge_wait: dict[tuple[str, str], float] = defaultdict(float)
        self.elevator_trips: dict[str, int] = defaultdict(int)

    def run(self, flows: list[Flow]) -> dict[str, Any]:
        results = [self._simulate_flow(flow) for flow in sorted(flows, key=lambda item: (item.start_time, -item.priority_rank, item.id))]
        return self._summarize(flows, results)

    def _simulate_flow(self, flow: Flow) -> FlowResult:
        current = float(flow.start_time)
        first_move = None
        waiting = 0.0
        distance = 0
        service_time = 0.0
        all_nodes: list[str] = []
        segments: list[dict[str, Any]] = []

        for leg_index, (origin, destination) in enumerate(zip(flow.stops, flow.stops[1:])):
            source = self.network.resolve_stop(origin)
            target = self.network.resolve_stop(destination)
            if source is None or target is None:
                return self._failed(flow, current, all_nodes, segments, f"cannot resolve stop: {origin if source is None else destination}")
            route = self.network.shortest_path(source, target, flow.route_policy)
            if route is None or len(route.nodes) < 1:
                return self._failed(flow, current, all_nodes, segments, f"no feasible route under policy {flow.route_policy}: {origin}->{destination}")
            if all_nodes:
                all_nodes.extend(route.nodes[1:])
            else:
                all_nodes.extend(route.nodes)
            distance += route.distance

            for a, b in zip(route.nodes, route.nodes[1:]):
                edge = self.network.edge_between(a, b)
                travel_duration = self._travel_duration(edge.category, edge.distance, flow.speed_units_per_min)
                edge_start = self._reserve(edge.key, current, travel_duration, flow.load_units, flow.route_policy, edge.capacity_per_min)
                if edge_start is None:
                    return self._failed(flow, current, all_nodes, segments, "capacity queueing exceeds the simulation time horizon")
                edge_wait = edge_start - current
                waiting += edge_wait
                self.edge_wait[edge.key] += edge_wait
                if first_move is None:
                    first_move = edge_start
                edge_end = edge_start + travel_duration
                node_a = self.network.nodes[a]
                node_b = self.network.nodes[b]
                segments.append(
                    {
                        "a": a,
                        "b": b,
                        "floor_a": node_a.floor,
                        "floor_b": node_b.floor,
                        "x1": round(node_a.x, 3),
                        "y1": round(node_a.y, 3),
                        "x2": round(node_b.x, 3),
                        "y2": round(node_b.y, 3),
                        "t0": round(edge_start, 2),
                        "t1": round(edge_end, 2),
                        "category": edge.category,
                        "elevator": edge.elevator,
                    }
                )
                if edge.category == "elevator" and edge.elevator:
                    self.elevator_trips[edge.elevator] += 1
                current = edge_end

            destination_stop_index = leg_index + 1
            dwell = flow.dwell_after_stop[destination_stop_index]
            current += dwell
            service_time += dwell

        on_time = current <= flow.deadline_min if flow.deadline_min is not None else None
        return FlowResult(
            id=flow.id,
            flow_type=flow.flow_type,
            subtype=flow.subtype,
            route_policy=flow.route_policy,
            priority=flow.priority,
            requested_start=flow.start_time,
            actual_start=float(first_move if first_move is not None else flow.start_time),
            completion_time=round(current, 2),
            distance=round(distance, 6),
            waiting_time=round(waiting, 2),
            service_time=round(service_time, 2),
            on_time=on_time,
            status="completed",
            nodes=all_nodes,
            segments=segments,
            stops=flow.stops,
        )

    def _failed(self, flow: Flow, current: float, nodes: list[str], segments: list[dict[str, Any]], reason: str) -> FlowResult:
        return FlowResult(
            id=flow.id,
            flow_type=flow.flow_type,
            subtype=flow.subtype,
            route_policy=flow.route_policy,
            priority=flow.priority,
            requested_start=flow.start_time,
            actual_start=float(flow.start_time),
            completion_time=round(current, 2),
            distance=0,
            waiting_time=0.0,
            service_time=0.0,
            on_time=False if flow.deadline_min is not None else None,
            status="unroutable",
            nodes=nodes,
            segments=segments,
            stops=flow.stops,
            failure_reason=reason,
        )

    @staticmethod
    def _travel_duration(category: str, distance: float, speed: float) -> int:
        if category == "elevator":
            return max(1, math.ceil(distance))
        if category == "elevator_lobby":
            return max(1, math.ceil(distance / max(speed * 0.75, 0.1)))
        return max(1, math.ceil(distance / speed))

    def _reserve(
        self,
        edge_key: tuple[str, str],
        earliest: float,
        duration: int,
        load: float,
        policy: str,
        capacity: float,
    ) -> float | None:
        candidate = max(0, math.ceil(earliest))
        while candidate + duration <= self.max_time:
            minutes = range(candidate, candidate + duration)
            if all(self.edge_usage[edge_key][minute] + load <= capacity + 1e-9 for minute in minutes):
                for minute in minutes:
                    self.edge_usage[edge_key][minute] += load
                    self.edge_policies[edge_key][minute].add(policy)
                self.edge_flow_count[edge_key] += 1
                return float(candidate)
            candidate += 1
        return None

    def _summarize(self, flows: list[Flow], results: list[FlowResult]) -> dict[str, Any]:
        completed = [item for item in results if item.status == "completed"]
        failed = [item for item in results if item.status != "completed"]
        waits = [item.waiting_time for item in completed]
        # Keep the timing components mutually exclusive.  The previous
        # ``completion - actual_start - service`` expression included every
        # capacity wait after the first movement, so it was not a pure travel
        # duration.  Segment timestamps describe occupied edge time only.
        travel_times = [
            sum(max(0.0, float(segment["t1"]) - float(segment["t0"])) for segment in item.segments)
            for item in completed
        ]
        operational_times = [
            item.completion_time - item.requested_start - item.service_time
            for item in completed
        ]
        total_times = [item.completion_time - item.requested_start for item in completed]
        delivery = [item for item in completed if item.flow_type in DELIVERY_TYPES and item.on_time is not None]
        emergency = [item for item in completed if item.flow_type == "emergency_patient"]
        waste = [item for item in completed if item.flow_type in WASTE_TYPES]
        conflicts = self._conflicts()
        type_summary = self._type_summary(results)
        hourly = self._hourly(flows)
        edge_stats = self._edge_stats()

        metrics = {
            "generated_flows": len(flows),
            "completed_flows": len(completed),
            "unroutable_flows": len(failed),
            "completion_rate_pct": self._pct(len(completed), len(flows)),
            "average_distance": self._avg([item.distance for item in completed]),
            "average_travel_time_min": self._avg(travel_times),
            "average_wait_min": self._avg(waits),
            "p95_wait_min": self._percentile(waits, 0.95),
            "average_operational_time_min": self._avg(operational_times),
            "average_total_time_min": self._avg(total_times),
            "delivery_on_time_pct": self._pct(sum(item.on_time is True for item in delivery), len(delivery)),
            "emergency_average_total_min": self._avg([item.completion_time - item.requested_start for item in emergency]),
            "waste_average_total_min": self._avg([item.completion_time - item.requested_start for item in waste]),
            "clean_dirty_edge_minute_conflicts": conflicts["clean_dirty"],
            "public_dirty_edge_minute_conflicts": conflicts["public_dirty"],
            "elevator_trips": dict(sorted(self.elevator_trips.items())),
            "route_rule_violations": sum(
                not self.network.edge_between(seg["a"], seg["b"]).permits(item.route_policy)
                for item in results for seg in item.segments
            ),
            "delivery_on_time_all_generated_pct": self._pct(
                sum(item.on_time is True for item in delivery),
                sum(flow.flow_type in DELIVERY_TYPES and flow.deadline_min is not None for flow in flows)
            ),
        }
        return {
            "metrics": metrics,
            "flow_type_summary": type_summary,
            "hourly_arrivals": hourly,
            "edge_stats": edge_stats,
            "flows": [item.to_dict() for item in results],
            "failures": [{"id": item.id, "type": item.flow_type, "reason": item.failure_reason} for item in failed],
        }

    def _conflicts(self) -> dict[str, int]:
        clean_dirty = 0
        public_dirty = 0
        for minutes in self.edge_policies.values():
            for policies in minutes.values():
                if policies & CLEAN_POLICIES and policies & DIRTY_POLICIES:
                    clean_dirty += 1
                if "public" in policies and policies & DIRTY_POLICIES:
                    public_dirty += 1
        return {"clean_dirty": clean_dirty, "public_dirty": public_dirty}

    def _type_summary(self, results: list[FlowResult]) -> list[dict[str, Any]]:
        groups: dict[str, list[FlowResult]] = defaultdict(list)
        for item in results:
            groups[item.flow_type].append(item)
        summary = []
        for flow_type, items in sorted(groups.items()):
            completed = [item for item in items if item.status == "completed"]
            summary.append(
                {
                    "flow_type": flow_type,
                    "name": FLOW_NAMES_ZH.get(flow_type, flow_type),
                    "count": len(items),
                    "completed": len(completed),
                    "avg_distance": self._avg([item.distance for item in completed]),
                    "avg_wait": self._avg([item.waiting_time for item in completed]),
                    "avg_total_time": self._avg([item.completion_time - item.requested_start for item in completed]),
                }
            )
        return summary

    @staticmethod
    def _hourly(flows: list[Flow]) -> list[dict[str, Any]]:
        counts: dict[tuple[int, str], int] = defaultdict(int)
        for flow in flows:
            counts[(flow.start_time // 60, flow.flow_type)] += 1
        return [
            {"hour": hour, "flow_type": flow_type, "count": count}
            for (hour, flow_type), count in sorted(counts.items())
        ]

    def _edge_stats(self) -> list[dict[str, Any]]:
        result = []
        for key, edge in self.network.edges.items():
            usage = self.edge_usage.get(key, {})
            if not usage:
                continue
            a = self.network.nodes[edge.a]
            b = self.network.nodes[edge.b]
            max_load = max(usage.values(), default=0.0)
            policies = sorted(set().union(*(self.edge_policies[key].values()))) if self.edge_policies.get(key) else []
            result.append(
                {
                    "a": edge.a,
                    "b": edge.b,
                    "floor_a": a.floor,
                    "floor_b": b.floor,
                    "x1": round(a.x, 3),
                    "y1": round(a.y, 3),
                    "x2": round(b.x, 3),
                    "y2": round(b.y, 3),
                    "category": edge.category,
                    "elevator": edge.elevator,
                    "flow_count": self.edge_flow_count[key],
                    "max_load": round(max_load, 2),
                    "capacity": edge.capacity_per_min,
                    "max_utilization_pct": round(100.0 * max_load / edge.capacity_per_min, 1),
                    "total_wait": round(self.edge_wait[key], 2),
                    "policies": policies,
                }
            )
        result.sort(key=lambda item: (item["max_utilization_pct"], item["flow_count"]), reverse=True)
        return result

    @staticmethod
    def _avg(values: list[float]) -> float:
        return round(mean(values), 2) if values else 0.0

    @staticmethod
    def _pct(numerator: int, denominator: int) -> float:
        return round(100.0 * numerator / denominator, 1) if denominator else 0.0

    @staticmethod
    def _percentile(values: list[float], fraction: float) -> float:
        if not values:
            return 0.0
        ordered = sorted(values)
        index = min(len(ordered) - 1, max(0, math.ceil(fraction * len(ordered)) - 1))
        return round(ordered[index], 2)
