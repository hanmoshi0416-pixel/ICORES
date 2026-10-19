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
    "outpatient": "普通门诊患者",
    "emergency_patient": "急诊患者",
    "inpatient_transfer": "住院患者转运",
    "visitor": "访客/陪护",
    "staff": "医护及工作人员",
    "clean_supply": "清洁医用物资",
    "medicine": "药品",
    "blood_product": "血液制品",
    "meal": "餐饮配送",
    "clean_linen": "清洁被服",
    "dirty_linen": "污染被服",
    "infectious_waste": "感染性医疗废物",
    "general_waste": "普通垃圾",
    "equipment": "医疗设备",
    "body_transport": "遗体转运",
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
            raise ValueError(f"不支持的优先级: {self.priority}")
        if len(self.stops) < 2:
            raise ValueError("流动对象至少需要两个停靠点")
        if len(self.dwell_after_stop) != len(self.stops):
            raise ValueError("dwell_after_stop 必须与 stops 等长")
        if not 0 <= self.start_time < 1440:
            raise ValueError("start_time 必须位于 0..1439")
        if self.speed_units_per_min <= 0 or self.load_units <= 0:
            raise ValueError("速度和占用单位必须为正数")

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
