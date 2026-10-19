#!/usr/bin/env python3
"""E02 - Search configurations under equal budgets (相同计算时限下的四种搜索配置)

Paper:  Table 2 (tab:search) and Figure 3 (fig:search)
Thesis: 表5-1 空间布局正式比较结果; 图5-1 相同计算时限下四种方法的空间目标分布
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
