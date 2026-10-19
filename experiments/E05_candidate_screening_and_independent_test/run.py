#!/usr/bin/env python3
"""E05 - Candidate screening and independent test (候选筛选与独立测试)

Paper:  Table 4 (tab:indep); Section 6.1; Suppl. Table A.1 (rows 5 and 6)
Thesis: 表7-1 空间布局更新后的运行验证安排 (候选筛选 250/1000, 原独立测试 800); 表7-2 正式候选相对M0的独立测试结果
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
