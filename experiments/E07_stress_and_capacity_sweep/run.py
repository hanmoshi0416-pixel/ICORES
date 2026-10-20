#!/usr/bin/env python3
"""E07 - Stress suite and capacity sweep

Paper:  Section 6.6; Suppl. Table A.1 (rows 8 and 11)
Evidence: E10_stress_summary.csv, E10_all_400_simulations.csv, E10_failure_reason_classes.csv, E10_failed_task_diagnostics.csv
Engine: scripts/research.py simulate (stress conditions) and completion_suite group E10
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import _common as C

def main():
    return C.batch("research.py", "simulate")

if __name__ == "__main__":
    raise SystemExit(main())
