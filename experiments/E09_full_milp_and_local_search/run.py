#!/usr/bin/env python3
"""E09 - Complete-model MILP, local search and fixed-centre polishing

Paper:  Section 4; Suppl. Table A.1 (row: search configurations, full/local); Section 5.2
Evidence: tables/solver_results.csv, tables/polishing.csv, tables/local_A_trace.csv .. tables/local_D_trace.csv, tables/technical_sensitivity.csv
Engine: scripts/research.py full|polish, scripts/local_search.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import _common as C

def main():
    import sys
    argv = [a for a in sys.argv[1:] if not (a == "--python" or a.startswith("--python="))]
    budget = "120"
    for i, a in enumerate(argv):
        if a == "--budget" and i + 1 < len(argv):
            budget = argv[i + 1]
    rc = C.batch("research.py", "full", "--budget", budget)
    if rc:
        return rc
    rc = C.batch("local_search.py")
    if rc:
        return rc
    return C.batch("research.py", "polish")

if __name__ == "__main__":
    raise SystemExit(main())
