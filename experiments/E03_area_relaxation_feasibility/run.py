#!/usr/bin/env python3
"""E03 - Area-relaxation feasibility sweep (面积放宽可行性扫描)

Paper:  Suppl. Table A.6 (tab:app-feas); Section 4.4 (sec:feas)
Thesis: 表5-4 固定楼层归属下的面积可行性 (0/4/6/7/8/10/12%, 每档3次重复, 共42次)
Engine: scripts/area_sensitivity.py (reproducible batch) and completion_suite/protocol.json job group E07 (cluster batch)
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import _common as C

def main():
    return C.batch("area_sensitivity.py")

if __name__ == "__main__":
    raise SystemExit(main())
