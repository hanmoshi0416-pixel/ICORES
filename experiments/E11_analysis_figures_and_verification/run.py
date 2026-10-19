#!/usr/bin/env python3
"""E11 - Analysis, figures and independent verification (汇总绘图与独立验收)

Paper:  All figures (fig:*); Suppl. A.1 coverage note; the reproducibility claim itself
Thesis: 表3-3 数据/模型/程序模块来源; 表7-10 一致性核查
Engine: scripts/analyze.py, scripts/report.py, scripts/verify.py, scripts/check_environment.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import _common as C

def main():
    rc = C.batch("check_environment.py")
    if rc:
        return rc
    rc = C.batch("analyze.py")
    if rc:
        return rc
    rc = C.batch("report.py")
    if rc:
        return rc
    return C.batch("verify.py")

if __name__ == "__main__":
    raise SystemExit(main())
