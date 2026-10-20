#!/usr/bin/env python3
"""E02 - Search configurations under equal budgets

Paper:  Table 2 (tab:search) and Figure 3 (fig:search)
Evidence: method_summary.csv, stratified_by_start.csv, paired_method_comparison.csv, hpc_batch/hospital_spatial_hpc_20260929/analyze_formal.py
Engine: hpc_batch/hospital_spatial_hpc_20260929/analyze_formal.py (analysis) + job_array.slurm (execution)
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import _common as C

def main():
    # analyze_formal.py hashes solver.log, which is shipped gzip-compressed.
    n = C.gunzip_tree(C.HPC / "results" / "formal_v2")
    if n:
        print("[gunzip] restored %d solver.log files" % n)
    return C.hpc_analysis("analyze_formal.py", "E02_formal_analysis",
                          "--phase", "formal_v2")

if __name__ == "__main__":
    raise SystemExit(main())
