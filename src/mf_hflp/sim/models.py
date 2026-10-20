from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


PRIORITY_RANK = {
    "routine": 0,
    "normal": 1,
    "high": 2,
    "urgent": 3,
    "emergency": 4,
}


FLOW_COLORS = {
    "outpatient": "#2563eb",
    "emergency_patient": "#dc2626",
    "inpatient_transfer": "#7c3aed",
    "visitor": "#38bdf8",
    "staff": "#16a34a",
    "clean_supply": "#f59e0b",
    "medicine": "#a855f7",
    "blood_product": "#be123c",
    "meal": "#eab308",
    "clean_linen": "#14b8a6",
    "dirty_linen": "#92400e",
    "infectious_waste": "#ef4444",
    "general_waste": "#64748b",
    "equipment": "#0f766e",
    "body_transport": "#111827",
}


FLOW_NAMES_ZH = {
    "outpatient": "Routine outpatient patient",
    "emergency_patient": "Emergency patient",
    "inpatient_transfer": "Inpatient transfer",
    "visitor": "Visitor/companion",
    "staff": "Clinical and non-clinical staff",
    "clean_supply": "Clean medical supply",
    "medicine": "Medicine",
    "blood_product": "Blood product",
    "meal": "Meal delivery",
    "clean_linen": "Clean linen",
    "dirty_linen": "Contaminated linen",
    "infectious_waste": "Infectious medical waste",
    "general_waste": "General waste",
    "equipment": "Medical equipment",
    "body_transport": "Body transport",
}


@dataclass(slots=True)
class Flow:
    id: str
    flow_type: str
    subtype: str
    route_policy: str
    priority: str
    start_time: int
    stops: list[str]
    dwell_after_stop: list[int]
    speed_units_per_min: float
    load_units: float
    deadline_min: int | None = None
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.priority not in PRIORITY_RANK:
            raise ValueError(f"unsupported priority: {self.priority}")
        if len(self.stops) < 2:
            raise ValueError("a flow requires at least two stops")
        if len(self.dwell_after_stop) != len(self.stops):
            raise ValueError("dwell_after_stop must have the same length as stops")
        if not 0 <= self.start_time < 1440:
            raise ValueError("start_time must be within 0..1439")
        if self.speed_units_per_min <= 0 or self.load_units <= 0:
            raise ValueError("speed and load units must be positive")

    @property
    def priority_rank(self) -> int:
        return PRIORITY_RANK[self.priority]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class Node:
    id: str
    floor: int
    kind: str
    name: str
    x: float
    y: float
    label: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class Edge:
    a: str
    b: str
    distance: float
    capacity_per_min: float
    category: str
    allowed_policies: frozenset[str]
    elevator: str | None = None

    @property
    def key(self) -> tuple[str, str]:
        return tuple(sorted((self.a, self.b)))

    def permits(self, policy: str) -> bool:
        return policy in self.allowed_policies


@dataclass(slots=True)
class RoutePlan:
    nodes: list[str]
    distance: float


@dataclass(slots=True)
class FlowResult:
    id: str
    flow_type: str
    subtype: str
    route_policy: str
    priority: str
    requested_start: int
    actual_start: float
    completion_time: float
    distance: float
    waiting_time: float
    service_time: float
    on_time: bool | None
    status: str
    nodes: list[str]
    segments: list[dict[str, Any]]
    stops: list[str]
    failure_reason: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
