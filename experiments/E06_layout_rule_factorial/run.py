#!/usr/bin/env python3
"""E06 - Layout x routing-rule factorial experiment F01

Paper:  Table 3 (tab:rules); Section 6.3; Suppl. Table A.2 (tab:app-control), A.3 (tab:app-type)
Evidence: layout_performance_summary.csv, other_operational_metrics.csv, spatial_vs_operational_rank_correlation.csv
Engine: scripts/research.py simulate then scripts/analyze.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import _common as C

def main():
    return C.batch("research.py", "simulate")

if __name__ == "__main__":
    raise SystemExit(main())
