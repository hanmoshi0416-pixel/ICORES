"""Shared launcher for the per-experiment entry points.

Every ``experiments/E*/run.py`` delegates to the original engine script.  This
module only

* resolves the repository root,
* puts the algorithm packages (``<root>/src``) and, for the reproducible
  batch, ``<root>/scripts`` on ``sys.path`` / ``PYTHONPATH``,
* restores ``solver.log`` files that are shipped gzip-compressed, and
* runs the target script with the batch directory as the working directory so
  that every relative output path (``results/``, ``tables/``, ``figures/``)
  keeps the meaning documented in the original guides.

No algorithm, model or solver logic is modified by this wrapper.
"""
from __future__ import annotations

import gzip
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]                       # repository root
BATCH = ROOT                                                     # reproducible batch at the root
HPC = ROOT / "hpc_batch" / "hospital_spatial_hpc_20260929"       # SJTU pi cluster batch
REDESIGN = ROOT / "hpc_batch" / "spatial_experiment_redesign_20260929"


def _python() -> str:
    """Interpreter to use: ``--python <path>`` or the current interpreter."""
    for i, a in enumerate(sys.argv):
        if a == "--python" and i + 1 < len(sys.argv):
            return sys.argv[i + 1]
        if a.startswith("--python="):
            return a.split("=", 1)[1]
    return sys.executable


def _clean_argv() -> list:
    out, skip = [], False
    for a in sys.argv[1:]:
        if skip:
            skip = False
            continue
        if a == "--python":
            skip = True
            continue
        if a.startswith("--python="):
            continue
        out.append(a)
    return out


def gunzip_tree(base: Path) -> int:
    """Decompress every ``*.gz`` under *base* (idempotent).

    ``analyze_formal.py`` hashes ``solver.log``, so that file must exist
    uncompressed before the analysis runs.  A single HiGHS log reaches 22 MB;
    the 96-run tree is about 480 MB decompressed, about 146 MB compressed.
    """
    n = 0
    if not base.exists():
        return 0
    for gz in base.rglob("*.gz"):
        target = gz.with_suffix("")
        if target.exists():
            continue
        with gzip.open(gz, "rb") as fi, open(target, "wb") as fo:
            shutil.copyfileobj(fi, fo)
        n += 1
    return n


def _launch(script, args, cwd, extra_paths) -> int:
    env = os.environ.copy()
    parts = [str(p) for p in extra_paths if p.exists()]
    existing = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = os.pathsep.join(parts + ([existing] if existing else []))
    cmd = [_python(), str(script)] + list(args)
    print("[cwd ] %s" % cwd)
    print("[exec] %s" % " ".join(cmd), flush=True)
    return subprocess.call(cmd, cwd=str(cwd), env=env)


def batch(script, *args) -> int:
    """Run ``scripts/<script>`` of the reproducible batch (repo root)."""
    return _launch(BATCH / "scripts" / script, list(args) or _clean_argv(),
                   BATCH, [BATCH / "src", BATCH / "scripts"])


def hpc(script, *args) -> int:
    """Run ``<script>`` of the SJTU pi cluster batch."""
    return _launch(HPC / script, list(args) or _clean_argv(),
                   HPC, [HPC / "benchmark", HPC / "completion_suite"])


def hpc_analysis(script, out_dir, *args) -> int:
    """Run a *local, solve-free* analysis script of the cluster batch.

    Output goes to ``results/<out_dir>`` so that the archived analysis shipped
    with the delivery is never overwritten.
    """
    out = ROOT / "results" / out_dir
    out.mkdir(parents=True, exist_ok=True)
    argv = list(args) or _clean_argv()
    if not any(a == "--output" or a.startswith("--output=") for a in argv):
        argv = ["--output", str(out)] + argv
    return _launch(HPC / script, argv, HPC, [HPC / "benchmark", HPC / "completion_suite"])
