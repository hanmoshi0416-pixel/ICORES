#!/usr/bin/env python3
"""E04 - From-scratch floor assignment and relocation-count limits

Paper:  Section 3.5; Section 7.2; Suppl. Table A.1 (tab:app-coverage, rows 1 and 4)
Evidence: E08_from_scratch_generation.csv, E08_per_candidate_failure_reasons.csv, E11_centre_change_limits.csv
Engine: completion_suite/{prepare.py,run_job.py,analyze.py} with protocol.json groups E08 and E11
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import _common as C

def main():
    """Local, solve-free analysis of the archived E08 / E11 completion runs.

    Re-submitting the solves requires a Slurm queue; see the README of this
    experiment and docs/ for the sbatch command.
    """
    return C.hpc_analysis("completion_suite/analyze.py",
                          "E04_from_scratch_and_relocation_limits")

if __name__ == "__main__":
    raise SystemExit(main())
