"""Atomic JSON checkpoints for long-running Hammerfest experiments."""
from __future__ import annotations

import json
import hashlib
import math
import os
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any

from .model_stage2 import Stage2Solution


CHECKPOINT_SCHEMA_VERSION = 1


def repository_experiment_fingerprint(repo: str | Path) -> str:
    """Hash source and input files that can change an experiment result."""
    root = Path(repo).resolve()
    patterns = (
        "hammerfest/*.py",
        "scripts/reproduce_all.py",
        "scripts/run_table87_sensitivity.py",
        "scripts/sync_layout_from_manual_floors.py",
        "data/*.json",
        "data/*.csv",
        "paper_floor_manual/*.py",
        "visualizations/*.py",
        "experiments/table87_sensitivity/cases/*.json",
        "requirements.txt",
    )
    files = sorted({path for pattern in patterns for path in root.glob(pattern) if path.is_file()})
    if not files:
        raise ValueError(f"no experiment source/input files found under {root}")
    digest = hashlib.sha256()
    for path in files:
        relative = path.relative_to(root).as_posix().encode("utf-8")
        digest.update(len(relative).to_bytes(8, "big"))
        digest.update(relative)
        content = path.read_bytes()
        digest.update(len(content).to_bytes(8, "big"))
        digest.update(content)
    return digest.hexdigest()


def timestamp() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def _finite_or_none(value: float | None) -> float | None:
    if value is None:
        return None
    number = float(value)
    return number if math.isfinite(number) else None


def _json_safe(value: Any) -> Any:
    """Recursively replace non-standard NaN/inf values with JSON null."""
    if isinstance(value, float):
        return value if math.isfinite(value) else None
    if isinstance(value, dict):
        return {key: _json_safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_safe(item) for item in value]
    return value


def atomic_write_json(path: str | Path, payload: dict[str, Any]) -> Path:
    """Durably replace a JSON file without exposing a partially written file."""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_name(f".{target.name}.{os.getpid()}.{uuid.uuid4().hex}.tmp")
    with temporary.open("w", encoding="utf-8", newline="\n") as handle:
        json.dump(_json_safe(payload), handle, ensure_ascii=False, indent=2, allow_nan=False)
        handle.write("\n")
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(temporary, target)
    return target


def read_checkpoint(path: str | Path) -> dict[str, Any]:
    with Path(path).open("r", encoding="utf-8") as handle:
        payload = json.load(handle)
    if not isinstance(payload, dict):
        raise ValueError(f"checkpoint must contain a JSON object: {path}")
    if payload.get("schema_version") != CHECKPOINT_SCHEMA_VERSION:
        raise ValueError(
            f"unsupported checkpoint schema {payload.get('schema_version')!r}; "
            f"expected {CHECKPOINT_SCHEMA_VERSION}"
        )
    return payload


def stage2_solution_to_dict(solution: Stage2Solution) -> dict[str, Any]:
    return {
        "centers": {str(function): location for function, location in solution.centers.items()},
        "placements": {
            str(function): list(locations)
            for function, locations in solution.placements.items()
        },
        "fractions": [
            {"function": function, "location": location, "value": value}
            for (function, location), value in sorted(solution.fractions.items())
        ],
        "objective": _finite_or_none(solution.objective),
        "status": solution.status,
        "runtime_s": solution.runtime_s,
        "has_incumbent": solution.has_incumbent,
        "best_bound": _finite_or_none(solution.best_bound),
        "mip_gap": _finite_or_none(solution.mip_gap),
        "log_path": solution.log_path,
        "incumbent_validation_errors": list(solution.incumbent_validation_errors),
    }


def stage2_solution_from_dict(payload: dict[str, Any]) -> Stage2Solution:
    objective = payload.get("objective")
    return Stage2Solution(
        centers={int(function): int(location) for function, location in payload["centers"].items()},
        placements={
            int(function): [int(location) for location in locations]
            for function, locations in payload["placements"].items()
        },
        fractions={
            (int(item["function"]), int(item["location"])): float(item["value"])
            for item in payload["fractions"]
        },
        objective=float(objective) if objective is not None else float("nan"),
        status=str(payload["status"]),
        runtime_s=float(payload["runtime_s"]),
        raw=None,
        has_incumbent=bool(payload.get("has_incumbent", False)),
        best_bound=(
            float(payload["best_bound"])
            if payload.get("best_bound") is not None
            else None
        ),
        mip_gap=(float(payload["mip_gap"]) if payload.get("mip_gap") is not None else None),
        log_path=payload.get("log_path"),
        incumbent_validation_errors=list(payload.get("incumbent_validation_errors", [])),
    )
