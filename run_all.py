#!/usr/bin/env python3
"""Run the whole reproducible batch in the documented order.

E01 -> (small) -> E09 -> E03 -> E05/E06/E07/E08 -> E10 -> E11

The archived cluster batches E02 / E04 are analysed rather than re-solved; use
their own ``run.py`` entry points.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "experiments"))
import _common as C

STEPS = [
    ("E01 frozen inputs and network", lambda: C.batch("research.py", "prepare")),
    ("small-instance enumeration and ablation", lambda: C.batch("research.py", "small")),
    ("E09 complete MILP", lambda: C.batch("research.py", "full", "--budget", "120")),
    ("E09 local search", lambda: C.batch("local_search.py")),
    ("E03 area sensitivity", lambda: C.batch("area_sensitivity.py")),
    ("E09 fixed-centre polish", lambda: C.batch("research.py", "polish")),
    ("E05-E08 operation simulation", lambda: C.batch("research.py", "simulate")),
    ("serial efficiency repeats", lambda: C.batch("efficiency.py")),
    ("E10 analysis and E11 figures", lambda: C.batch("analyze.py")),
    ("report generation", lambda: C.batch("report.py")),
    ("E11 verification", lambda: C.batch("verify.py")),
]


def main():
    for label, fn in STEPS:
        print("\n=== %s ===" % label, flush=True)
        rc = fn()
        if rc:
            print("FAILED (%d): %s" % (rc, label))
            return rc
    print("\nAll steps finished. Check results/verification.json -> passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
