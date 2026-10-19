#!/usr/bin/env python3
"""Select the best existing E4b incumbent for a target rho."""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
from typing import Any


def _components(payload: dict[str, Any]) -> tuple[float, float] | None:
    components = payload.get("objective_components", {})
    efficiency = components.get("efficiency")
    exposure = components.get("exposure")
    if efficiency is None or exposure is None:
        evaluation = payload.get("metadata", {}).get("evaluation", {})
        efficiency = evaluation.get("weighted_efficiency")
        exposure = evaluation.get("exposure_hinge")
    if efficiency is None or exposure is None:
        return None
    return float(efficiency), float(exposure)


def select_best_incumbent(directory: Path, rho: float) -> dict[str, Any]:
    candidates: list[dict[str, Any]] = []
    for path in sorted(directory.glob("*.json")):
        with path.open(encoding="utf-8") as handle:
            payload = json.load(handle)
        metadata = payload.get("metadata", {})
        top_q = float(metadata.get("top_q_filter", {}).get("q_percent", math.nan))
        components = _components(payload)
        if (
            metadata.get("experiment") != "E4B"
            or metadata.get("instance_id") != "R2"
            or not math.isclose(top_q, 100.0, rel_tol=0.0, abs_tol=1e-12)
            or len(payload.get("centers", {})) != 20
            or components is None
        ):
            continue
        efficiency, exposure = components
        candidates.append(
            {
                "path": str(path),
                "source_index": int(metadata.get("experiment_index", -1)),
                "status": str(payload.get("status", "Unknown")),
                "efficiency": efficiency,
                "exposure": exposure,
                "target_rho": float(rho),
                "target_objective": efficiency + float(rho) * exposure,
            }
        )
    if not candidates:
        raise ValueError(f"No valid q=100 E4b incumbent found in {directory}")
    return min(
        candidates,
        key=lambda row: (
            float(row["target_objective"]),
            float(row["exposure"]),
            float(row["efficiency"]),
            int(row["source_index"]),
        ),
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--solutions-dir", type=Path, required=True)
    parser.add_argument("--rho", type=float, required=True)
    parser.add_argument("--path-only", action="store_true")
    args = parser.parse_args()
    selected = select_best_incumbent(args.solutions_dir, args.rho)
    if args.path_only:
        print(selected["path"])
    else:
        print(json.dumps(selected, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
