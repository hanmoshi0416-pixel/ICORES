#!/usr/bin/env python3
"""E01 - Frozen inputs, transport network and flow classes (冻结输入、交通网络与流类)

Paper:  Table 1 (tab:case); Suppl. Table A.7 (tab:app-network), A.8 (tab:app-flows), A.9 (tab:app-scen)
Thesis: 表3-1 重建案例的基本规模与原始面积; 表6-1 四流类; 表6-2 交通网络构成与容量参数; 表6-4 任务情景的实际倍率
Engine: scripts/research.py prepare
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import _common as C

def main():
    return C.batch("research.py", "prepare")

if __name__ == "__main__":
    raise SystemExit(main())
