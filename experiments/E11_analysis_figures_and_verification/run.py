#!/usr/bin/env python3
"""E11 - Analysis, figures and independent verification

Paper:  All figures (fig:*); Suppl. A.1 coverage note; the reproducibility claim itself
Evidence: figures/, tables/figure_index.csv, results/verification.json, manifests/delivery_sha256.json
Engine: scripts/analyze.py, scripts/report.py, scripts/verify.py, scripts/check_environment.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import _common as C

def main():
    rc = C.batch("check_environment.py")
    if rc:
        return rc
    rc = C.batch("analyze.py")
    if rc:
        return rc
    rc = C.batch("report.py")
    if rc:
        return rc
    return C.batch("verify.py")

if __name__ == "__main__":
    raise SystemExit(main())
