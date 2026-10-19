from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass(slots=True)
class LayoutSolution:
    model_name: str
    status: str
    objective: float | None
    runtime_s: float
    mip_gap: float | None
    centers: dict[int, int]
    placements: dict[int, list[int]]
    fractions: dict[tuple[int, int], float]
    assignment: dict[int, int]
    objective_components: dict[str, float] = field(default_factory=dict)
    edge_loads: dict[str, dict[str, float]] = field(default_factory=dict)
    theta: dict[str, float] = field(default_factory=dict)
    metadata: dict[str, Any] = field(default_factory=dict)

    @property
    def has_solution(self) -> bool:
        return bool(self.centers)

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["centers"] = {str(key): value for key, value in self.centers.items()}
        payload["placements"] = {str(key): value for key, value in self.placements.items()}
        payload["fractions"] = {f"{f}:{i}": value for (f, i), value in self.fractions.items()}
        payload["assignment"] = {str(key): value for key, value in self.assignment.items()}
        return payload

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> "LayoutSolution":
        fractions = {}
        for key, value in payload.get("fractions", {}).items():
            f, i = key.split(":", 1)
            fractions[(int(f), int(i))] = float(value)
        return cls(
            model_name=str(payload["model_name"]),
            status=str(payload["status"]),
            objective=payload.get("objective"),
            runtime_s=float(payload.get("runtime_s", 0.0)),
            mip_gap=payload.get("mip_gap"),
            centers={int(key): int(value) for key, value in payload.get("centers", {}).items()},
            placements={int(key): [int(item) for item in value] for key, value in payload.get("placements", {}).items()},
            fractions=fractions,
            assignment={int(key): int(value) for key, value in payload.get("assignment", {}).items()},
            objective_components={str(key): float(value) for key, value in payload.get("objective_components", {}).items()},
            edge_loads={str(key): {str(k): float(v) for k, v in value.items()} for key, value in payload.get("edge_loads", {}).items()},
            theta={str(key): float(value) for key, value in payload.get("theta", {}).items()},
            metadata=payload.get("metadata", {}),
        )

