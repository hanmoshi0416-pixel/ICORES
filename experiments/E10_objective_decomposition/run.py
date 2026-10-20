#!/usr/bin/env python3
"""E10 - Department-pair decomposition of the objective

Paper:  Suppl. Table A.5 (tab:app-pairs)
Evidence: existing_objective_decomposition.csv, best_observed_all_department_pairs.csv, best_observed_centre_changes.csv
Engine: scripts/analyze.py (reproducible batch) over the archived solutions
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import _common as C

def main():
    return C.batch("analyze.py")

if __name__ == "__main__":
    raise SystemExit(main())
