#!/usr/bin/env python3
"""E06 - Layout x routing-rule factorial experiment F01 (布局与路径规则因子实验)

Paper:  Table 3 (tab:rules); Section 6.3; Suppl. Table A.2 (tab:app-control), A.3 (tab:app-type)
Thesis: 表6-6 路径规则编号与成本定义; 表7-3 三种布局在不同路径规则下的运行均值; 图7-4 各类任务等待变化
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
