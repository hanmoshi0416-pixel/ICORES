# -*- coding: utf-8 -*-
"""Rebuild docs/code_change_patch.diff against the English repository.

The patch records what the delivery changed relative to the original code
that shipped in the delivery archive.  The original side is the baseline
bundle 附件四：提出的新方法MF-HFLP; the research side is the file as it
stands in this repository today.  Files that did not exist in the baseline
are shown as additions, exactly as the previous patch did.

Because the repository was rewritten in English, the old patch no longer
described the tree: its research side still carried the Chinese wording.
Regenerating it keeps the record honest and keeps the repository free of
Chinese text.

Run from anywhere:

    python scripts/refresh_code_change_patch.py
"""
from __future__ import annotations

import difflib
import io
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = ROOT.parent.parent / "医院实验代码_数据_结果与操作指南_20261019.zip"
DIFF = ROOT / "docs" / "code_change_patch.diff"

BASELINE = "医院实验代码与说明_20261019/附件四：提出的新方法MF-HFLP/"

# The files the patch covers, in the order the previous patch used.
PATCHED = [
    "src/hammerfest/model_onestage.py",
    "src/hammerfest/portable_solver.py",
    "src/mf_hflp/allocation_polisher.py",
    "src/mf_hflp/io.py",
    "src/mf_hflp/multinetwork.py",
    "src/mf_hflp/research_protocol.py",
    "src/mf_hflp/sim/event_simulation.py",
    "src/mf_hflp/sim/network.py",
    "src/mf_hflp/sim/simulation.py",
    "src/mf_hflp/solver.py",
    "scripts/analyze.py",
    "scripts/area_sensitivity.py",
    "scripts/check_environment.py",
    "scripts/check_hashes.py",
    "scripts/efficiency.py",
    "scripts/guard.py",
    "scripts/local_search.py",
    "scripts/new_batch.py",
    "scripts/package.py",
    "scripts/report.py",
    "scripts/research.py",
    "scripts/verify.py",
    "tests/test_f1_route_graph.py",
    "tests/test_research_protocol.py",
    "tests/test_simulation_timing.py",
]


def main() -> int:
    if not ARCHIVE.is_file():
        print("archive not found: %s" % ARCHIVE, file=sys.stderr)
        return 1

    out = io.StringIO()
    added = 0
    modified = 0
    with zipfile.ZipFile(ARCHIVE) as zf:
        names = set(zf.namelist())
        for rel in PATCHED:
            new_path = ROOT / rel
            if not new_path.is_file():
                print("SKIP  %s (missing in the repository)" % rel)
                continue
            new = new_path.read_text(encoding="utf-8")
            baseline = BASELINE + rel
            old = zf.read(baseline).decode("utf-8") if baseline in names else ""
            if baseline not in names:
                added += 1
            else:
                modified += 1
            diff = list(difflib.unified_diff(
                old.splitlines(keepends=True),
                new.splitlines(keepends=True),
                fromfile="original/" + rel,
                tofile="research/" + rel,
                n=3))
            if not diff:
                continue
            out.writelines(diff)
            if not diff[-1].endswith("\n"):
                out.write("\n")

    text = out.getvalue()
    DIFF.write_text(text, encoding="utf-8", newline="\n")
    cjk = sum(1 for c in text if "\u4e00" <= c <= "\u9fff")
    print("wrote %s" % DIFF)
    print("  %d files (%d added, %d modified), %d lines, %d CJK characters"
          % (added + modified, added, modified, text.count("\n"), cjk))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
