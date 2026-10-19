from __future__ import annotations

import json
import math
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable

import numpy as np

from .constants import FLOW_CLASSES, FLOW_CLASS_NAMES, FLOW_TYPE_TO_CLASS, VIRTUAL_STOP_ANCHORS
from .sim.scenarios import ScenarioGenerator


def _function_id(stop: str) -> int | None:
    value = VIRTUAL_STOP_ANCHORS.get(str(stop), str(stop))
    if value.startswith("D") and value[1:].isdigit():
        identifier = int(value[1:])
        return identifier if 1 <= identifier <= 57 else None
    return None


@dataclass(slots=True)
class FlowMatrices:
    """Four symmetric 57×57 daily OD matrices and their reproducibility audit."""

    matrices: dict[str, np.ndarray]
    audit: dict[str, Any] = field(default_factory=dict)
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if set(self.matrices) != set(FLOW_CLASSES):
            raise ValueError(f"Expected flow classes {FLOW_CLASSES}, got {tuple(self.matrices)}")
        for key, matrix in self.matrices.items():
            if matrix.shape != (57, 57):
                raise ValueError(f"{key} must be a 57×57 matrix, got {matrix.shape}")
            if not np.allclose(matrix, matrix.T):
                raise ValueError(f"{key} must be symmetric for unordered layout pairs")
            if not np.allclose(np.diag(matrix), 0):
                raise ValueError(f"{key} diagonal must be zero")

    def copy(self) -> "FlowMatrices":
        return FlowMatrices({key: value.copy() for key, value in self.matrices.items()}, dict(self.audit), dict(self.metadata))

    def unordered_total(self, flow_class: str) -> float:
        return float(np.triu(self.matrices[flow_class], k=1).sum())

    def totals(self) -> dict[str, float]:
        return {key: self.unordered_total(key) for key in FLOW_CLASSES}

    def active_pairs(self) -> list[tuple[int, int]]:
        aggregate = sum(self.matrices.values())
        return [(f, g) for f in range(1, 58) for g in range(f + 1, 58) if aggregate[f - 1, g - 1] > 1e-12]

    def filtered_top_q(self, q_percent: float) -> "FlowMatrices":
        if not 0 < q_percent <= 100:
            raise ValueError("q_percent must be in (0, 100]")
        filtered: dict[str, np.ndarray] = {}
        retained = {}
        for key, matrix in self.matrices.items():
            candidates = [(float(matrix[f, g]), f, g) for f in range(57) for g in range(f + 1, 57) if matrix[f, g] > 0]
            keep_count = len(candidates) if q_percent >= 100 else max(1, math.ceil(len(candidates) * q_percent / 100.0))
            candidates.sort(reverse=True)
            chosen = candidates[:keep_count]
            output = np.zeros_like(matrix)
            for value, f, g in chosen:
                output[f, g] = output[g, f] = value
            filtered[key] = output
            retained[key] = {"candidate_pairs": len(candidates), "retained_pairs": len(chosen), "retained_share": float(sum(v for v, _, _ in chosen) / sum(v for v, _, _ in candidates)) if candidates else 1.0}
        audit = dict(self.audit)
        audit["top_q_filter"] = {"q_percent": q_percent, "by_flow": retained}
        metadata = dict(self.metadata)
        metadata["top_q_percent"] = q_percent
        return FlowMatrices(filtered, audit, metadata)

    def blend(self, other: "FlowMatrices", lam: float, *, label: str = "composition_blend") -> "FlowMatrices":
        if not 0 <= lam <= 1:
            raise ValueError("lambda must be in [0, 1]")
        matrices = {key: (1.0 - lam) * self.matrices[key] + lam * other.matrices[key] for key in FLOW_CLASSES}
        metadata = {"blend": {"lambda": lam, "label": label, "left": self.metadata, "right": other.metadata}}
        return FlowMatrices(matrices, {"blend": metadata["blend"]}, metadata)

    def composition_blend(
        self,
        other: "FlowMatrices",
        lam: float,
        *,
        top_q_percent: float | None = None,
        label: str = "composition_blend",
    ) -> "FlowMatrices":
        """Build an E3 composition point with symmetric endpoint preprocessing.

        Applying ``top-q`` to only the baseline endpoint makes every positive
        lambda re-introduce all alternative-scenario OD pairs.  Besides being
        asymmetric, that creates an artificial discontinuity at lambda zero.
        This helper filters both endpoints first and then blends them, keeping
        the approximation protocol identical across the complete scan.
        """

        left = self
        right = other
        if top_q_percent is not None:
            left = left.filtered_top_q(float(top_q_percent))
            right = right.filtered_top_q(float(top_q_percent))
        blended = left.blend(right, lam, label=label)
        preprocessing = {
            "mode": "filter_each_endpoint_then_blend",
            "top_q_percent": None if top_q_percent is None else float(top_q_percent),
            "left_top_q_filter": left.audit.get("top_q_filter"),
            "right_top_q_filter": right.audit.get("top_q_filter"),
        }
        blended.audit["composition_preprocessing"] = preprocessing
        blended.metadata["composition_preprocessing"] = preprocessing
        return blended

    def save(self, path: str | Path) -> Path:
        target = Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        np.savez_compressed(target, **self.matrices, audit=json.dumps(self.audit, ensure_ascii=False), metadata=json.dumps(self.metadata, ensure_ascii=False))
        return target

    @classmethod
    def load(cls, path: str | Path) -> "FlowMatrices":
        with np.load(Path(path), allow_pickle=False) as data:
            matrices = {key: np.array(data[key], dtype=float) for key in FLOW_CLASSES}
            audit = json.loads(str(data["audit"].item())) if "audit" in data else {}
            metadata = json.loads(str(data["metadata"].item())) if "metadata" in data else {}
        return cls(matrices, audit, metadata)


def extract_from_flows(flows: Iterable[Any]) -> tuple[dict[str, np.ndarray], dict[str, Any]]:
    matrices = {key: np.zeros((57, 57), dtype=float) for key in FLOW_CLASSES}
    observed = {key: 0 for key in FLOW_CLASSES}
    excluded = {key: 0 for key in FLOW_CLASSES}
    flow_count = {key: 0 for key in FLOW_CLASSES}

    for flow in flows:
        flow_class = FLOW_TYPE_TO_CLASS.get(flow.flow_type)
        if flow_class is None:
            continue
        flow_count[flow_class] += 1
        stops = [_function_id(stop) for stop in flow.stops]
        compact = [item for item in stops if item is not None]
        for origin, destination in zip(compact, compact[1:]):
            if origin == destination:
                continue
            matrices[flow_class][origin - 1, destination - 1] += 1.0
            matrices[flow_class][destination - 1, origin - 1] += 1.0
            observed[flow_class] += 1
        if len(compact) < 2:
            excluded[flow_class] += 1

    audit = {
        "raw_flow_records": flow_count,
        "functional_legs_from_task_chains": observed,
        "excluded_without_two_functional_stops": excluded,
        "matrix_unordered_totals": {key: float(np.triu(matrix, k=1).sum()) for key, matrix in matrices.items()},
    }
    audit["relative_error"] = {
        key: 0.0 if observed[key] == 0 else abs(audit["matrix_unordered_totals"][key] - observed[key]) / observed[key]
        for key in FLOW_CLASSES
    }
    return matrices, audit


def generate_flow_matrices(
    scenarios_config: dict[str, Any],
    *,
    scenario_id: str,
    seeds: Iterable[int],
    demand_scale: float = 1.0,
) -> FlowMatrices:
    generator = ScenarioGenerator(scenarios_config)
    seed_list = [int(seed) for seed in seeds]
    if not seed_list:
        raise ValueError("At least one seed is required")
    aggregate = {key: np.zeros((57, 57), dtype=float) for key in FLOW_CLASSES}
    audits = []
    for seed in seed_list:
        flows = generator.generate(scenario_id, seed, demand_scale)
        matrices, audit = extract_from_flows(flows)
        for key in FLOW_CLASSES:
            aggregate[key] += matrices[key]
        audits.append({"seed": seed, **audit})
    averaged = {key: value / len(seed_list) for key, value in aggregate.items()}
    totals = {key: float(np.triu(averaged[key], k=1).sum()) for key in FLOW_CLASSES}
    audit = {
        "scenario_id": scenario_id,
        "seeds": seed_list,
        "demand_scale": demand_scale,
        "per_seed": audits,
        "average_daily_unordered_legs": totals,
        "max_relative_error": max((max(item["relative_error"].values()) for item in audits), default=0.0),
        "acceptance": "PASS" if max((max(item["relative_error"].values()) for item in audits), default=0.0) < 0.01 else "FAIL",
    }
    return FlowMatrices(averaged, audit, {"scenario_id": scenario_id, "seeds": seed_list, "demand_scale": demand_scale})


def flow_statistics_rows(flow_matrices: FlowMatrices) -> list[dict[str, Any]]:
    rows = []
    for key in FLOW_CLASSES:
        matrix = flow_matrices.matrices[key]
        pairs = int(np.count_nonzero(np.triu(matrix, k=1)))
        rows.append({"flow_class": key, "flow_name": FLOW_CLASS_NAMES[key], "daily_unordered_legs": flow_matrices.unordered_total(key), "nonzero_od_pairs": pairs})
    return rows
