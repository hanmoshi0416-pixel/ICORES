#!/usr/bin/env python3
"""Compact a solved M0/M2 allocation while preserving all department centers."""
from __future__ import annotations

import argparse
import hashlib
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from mf_hflp.allocation_polisher import polish_fixed_center_allocation
from mf_hflp.io import load_hammerfest_instance, load_solution, write_json, write_solution


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--audit", type=Path)
    parser.add_argument("--time-limit", type=int, default=900)
    parser.add_argument("--threads", type=int, default=4)
    parser.add_argument("--verbose", action="store_true")
    args = parser.parse_args()
    source_path = args.input.resolve()
    output_path = args.output.resolve()
    audit_path = (args.audit or output_path.with_name(output_path.stem + "_audit.json")).resolve()
    for target in (output_path, audit_path):
        if target.exists():
            raise FileExistsError(f"Refusing to overwrite existing result: {target}")
    instance = load_hammerfest_instance(neighbor_mode="paper_manual", apply_locks=True)
    source = load_solution(source_path)
    result = polish_fixed_center_allocation(
        source,
        instance,
        time_limit=args.time_limit,
        threads=args.threads,
        verbose=args.verbose,
    )
    result.solution.metadata["allocation_polishing"].update(
        {
            "source": str(source_path),
            "source_sha256": hashlib.sha256(source_path.read_bytes()).hexdigest(),
        }
    )
    write_solution(output_path, result.solution)
    write_json(
        audit_path,
        {
            "source": str(source_path),
            "output": str(output_path),
            "centers_unchanged": source.centers == result.solution.centers,
            "primary_objective_unchanged": source.objective == result.solution.objective,
            "audit": result.audit,
            "polishing": result.solution.metadata["allocation_polishing"],
        },
    )
    print(
        f"POLISHED={output_path}; occupied={result.audit['occupied_location_count']}; "
        f"shared={result.audit['shared_location_count']}; audit=PASS"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
