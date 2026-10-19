#!/usr/bin/env python3
"""Print compact, schema-aware summaries for MF-HFLP solution JSON files."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any


def summarize(path: Path) -> dict[str, Any]:
    with path.open(encoding="utf-8") as handle:
        payload = json.load(handle)
    metadata = payload.get("metadata", {})
    backend = metadata.get("backend_details", {})
    return {
        "path": str(path),
        "model_name": payload.get("model_name"),
        "instance_id": metadata.get("instance_id"),
        "status": payload.get("status"),
        "objective": payload.get("objective"),
        "best_bound": backend.get("best_bound"),
        "runtime_s": payload.get("runtime_s"),
        "mip_gap": payload.get("mip_gap"),
        "node_count": backend.get("node_count"),
        "solution_count": backend.get("solution_count"),
        "variables": backend.get("variables"),
        "constraints": backend.get("constraints"),
        "requested_mip_gap": backend.get("requested_mip_gap"),
        "mip_focus": backend.get("mip_focus"),
        "method": backend.get("method"),
        "node_method": backend.get("node_method"),
        "soft_mem_limit_gb": backend.get("soft_mem_limit_gb"),
        "top_q_percent": metadata.get("flow_matrix_metadata", {}).get("top_q_percent"),
        "assigned_functions": len(payload.get("centers", {})),
        "objective_components": payload.get("objective_components", {}),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("solutions", nargs="+", type=Path)
    args = parser.parse_args()
    print(json.dumps([summarize(path) for path in args.solutions], ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
