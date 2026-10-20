#!/usr/bin/env python3
"""E03 - Area-relaxation feasibility sweep

Paper:  Suppl. Table A.6 (tab:app-feas); Section 4.4 (sec:feas)
Evidence: E07_area_feasibility.csv, hpc_batch/spatial_experiment_redesign_20260929/hpc_run/floor_total_area_necessary_condition.csv
Engine: scripts/area_sensitivity.py (reproducible batch) and completion_suite/protocol.json job group E07 (cluster batch)
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import _common as C

def main():
    return C.batch("area_sensitivity.py")

if __name__ == "__main__":
    raise SystemExit(main())
