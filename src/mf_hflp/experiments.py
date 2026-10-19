from __future__ import annotations

from itertools import product
from typing import Any, Iterable


def simplex_weight_grid(level: int = 5) -> list[dict[str, Any]]:
    """Return C(level+3, 3) four-flow simplex points (56 when level=5)."""

    if level <= 0:
        raise ValueError("level must be positive")
    points: list[dict[str, Any]] = []
    index = 0
    for p in range(level + 1):
        for s in range(level - p + 1):
            for m in range(level - p - s + 1):
                w = level - p - s - m
                points.append(
                    {
                        "index": index,
                        "weights": {"P": p / level, "S": s / level, "M": m / level, "W": w / level},
                        "label": f"P{p}_S{s}_M{m}_W{w}",
                    }
                )
                index += 1
    return points


def lambda_grid(step: float = 0.05) -> list[dict[str, Any]]:
    count = round(1.0 / step)
    return [
        {"index": index, "lambda": round(index * step, 10), "label": f"lambda_{index:02d}"}
        for index in range(count + 1)
    ]


def rho_grid(values: Iterable[float] = (0.0, 0.05, 0.1, 0.25, 0.5, 1.0, 2.0, 5.0, 10.0)) -> list[dict[str, Any]]:
    return [
        {"index": index, "rho": float(value), "label": f"rho_{str(value).replace('.', 'p')}"}
        for index, value in enumerate(values)
    ]


def rho_calibrated_grid(
    values: Iterable[float] = (0.0, 1.0, 3.0, 10.0, 30.0, 100.0, 300.0, 1000.0, 3000.0),
) -> list[dict[str, Any]]:
    """Return the full-flow E4b grid after objective-scale calibration.

    On R2, the full-flow efficiency and exposure anchors are approximately
    5.5e4 and 5.2e2.  The resulting characteristic ratio is about 1e2, so a
    logarithmic grid around 100 is needed to observe the discrete trade-off.
    """

    return [
        {"index": index, "rho": float(value), "label": f"rho_cal_{str(value).replace('.', 'p')}"}
        for index, value in enumerate(values)
    ]


def ablation_grid() -> list[dict[str, Any]]:
    return [
        {"index": 0, "model_name": "M2-D", "flow_specific_distances": True, "exposure": False},
        {"index": 1, "model_name": "M2-E", "flow_specific_distances": False, "exposure": True},
        {"index": 2, "model_name": "M2", "flow_specific_distances": True, "exposure": True},
    ]


def e8_simulation_tasks(
    layout_ids: Iterable[str] = ("as_built", "M0", "M1", "M2"),
    scenario_ids: Iterable[str] = (
        "baseline",
        "outpatient_peak",
        "emergency_surge",
        "logistics_stress",
        "infection_control",
    ),
    seeds: Iterable[int] = range(1, 11),
) -> list[dict[str, Any]]:
    tasks = []
    for index, (layout_id, scenario_id, seed) in enumerate(product(layout_ids, scenario_ids, seeds)):
        tasks.append({"index": index, "layout_id": str(layout_id), "scenario_id": str(scenario_id), "seed": int(seed)})
    return tasks


def experiment_catalogue() -> dict[str, dict[str, Any]]:
    """Machine-readable checklist matching E0–E9 in the research brief."""

    return {
        "E0": {"name": "M0 reproduction", "scope": "R-instance first; 3–4 F-instance confirmations"},
        "E1": {"name": "cross evaluation", "scope": "evaluate as-built/M0/M1/M2 under all D^k"},
        "E2": {"name": "weight falsification", "scope": "56-point omega simplex grid, M1 against fixed M2"},
        "E3": {"name": "flow-composition threshold", "scope": "lambda=0..1 in 0.05 steps"},
        "E4": {"name": "rho Pareto", "scope": "efficiency/exposure trade-off"},
        "E4B": {
            "name": "calibrated full-flow rho Pareto",
            "scope": "E4 identification rerun at q=100 after q=30 erased the exposure signal",
        },
        "E5": {"name": "ablation", "scope": "M2-D, M2-E, full M2"},
        "E6": {"name": "sensitivity", "scope": "optional q, Lambda, zoning settings"},
        "E7": {"name": "performance", "scope": "optional model-size and gap study"},
        "E8": {"name": "simulation validation", "scope": "4 layouts x 5 scenarios x 10 seeds"},
        "E9": {"name": "visualisation", "scope": "floor assignment and key clean/dirty edge maps"},
    }
