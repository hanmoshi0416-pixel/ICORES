#!/usr/bin/env python3
"""E05 - Candidate screening and independent test

Paper:  Table 4 (tab:indep); Section 6.1; Suppl. Table A.1 (rows 5 and 6)
Evidence: candidate_list_spatial_screening.csv, holdout_test_paired_differences.csv, holdout_test_by_scenario.csv
Engine: scripts/research.py simulate (independent test) and scripts/analyze.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import _common as C

def main():
    return C.batch("research.py", "simulate")

if __name__ == "__main__":
    raise SystemExit(main())
