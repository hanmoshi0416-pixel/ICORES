#!/usr/bin/env python3
"""E08 - Archived control-layout and archived routing comparisons (归档控制布局与选路对照)

Paper:  Suppl. Table A.2 (tab:app-control), A.3 (tab:app-type), A.4 (tab:app-main); Table 5 (tab:did)
Thesis: 表7-3 三种布局在不同路径规则下的运行均值; 表7-4 选定布局相对初始布局的配对差值; 表7-5 空间布局与路径规则的交互作用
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
