#!/usr/bin/env python3
"""E08 - Archived control-layout and archived routing comparison

Paper:  Suppl. Table A.2 (tab:app-control), A.3 (tab:app-type), A.4 (tab:app-main); Table 5 (tab:did)
Evidence: existing_layout_comparison.csv, existing_layout_performance_by_scenario.csv, existing_layout_performance_equal_scenarios.csv
Engine: scripts/research.py simulate then scripts/analyze.py (paired bootstrap)
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import _common as C

def main():
    return C.batch("research.py", "simulate")

if __name__ == "__main__":
    raise SystemExit(main())
