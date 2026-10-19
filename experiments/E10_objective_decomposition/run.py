#!/usr/bin/env python3
"""E10 - Department-pair decomposition of the objective (空间目标分项分解)

Paper:  Suppl. Table A.5 (tab:app-pairs)
Thesis: 表5-3 正式候选空间目标的分项变化; 已有空间目标分解.csv
Engine: scripts/analyze.py (reproducible batch) over the archived solutions
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import _common as C

def main():
    return C.batch("analyze.py")

if __name__ == "__main__":
    raise SystemExit(main())
