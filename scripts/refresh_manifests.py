# -*- coding: utf-8 -*-
"""Refresh the delivery manifests after the English rewrite.

Four files carry SHA-256 digests of delivered material:

  manifests/delivery_sha256.json          every deliverable file
  manifests/delivery_code_sha256.json     the code half of the above
  hpc_run/delivery_file_sha256.json       the archive manifest of the
                                          cluster batch
  layout_renderer/source_sha256.json      the frozen drawing sources

The first two follow the selection rule of scripts/verify.py, so they are
rebuilt here with exactly that rule.  The archive manifest follows the
collection rule of completion_suite/package_all.py and is rebuilt over the
current tree, because the archive itself was reorganised: directories were
renamed, the vendored copy was dropped and the frozen run metadata was
removed.  The matching verification record is rewritten as well, so the two
stay consistent.

Run from the repository root:

    python scripts/refresh_manifests.py
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HPC = ROOT / "hpc_batch"
AN = HPC / "spatial_experiment_redesign_20260929"
BATCH = HPC / "hospital_spatial_hpc_20260929"
RENDERER = BATCH / "layout_renderer"

# The directory names that scripts/verify.py hashes, and the ones that
# completion_suite/package_all.py collects.
DELIVERY_DIRS = ["src", "data", "scripts", "tests", "docs", "results",
                 "tables", "figures"]
CODE_DIRS = ["src", "scripts", "data", "config", "tests"]
CODE_EXTRA = ["requirements-lock.txt", "requirements.txt", "pyproject.toml",
              "run.command"]
ARCHIVE_DIRS = [BATCH, AN / "formal_experiments", AN / "run_screening_analysis",
                AN / "all_supplementary_experiments", AN / "hpc_run"]
ARCHIVE_SKIP_NAMES = {"delivery_file_sha256.json",
                       "delivery_package_verification.json"}


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def key(path: Path, base: Path) -> str:
    return str(path.relative_to(base)).replace("\\", "/")


def collect(base: Path, dirs: list[str], skip_verification: bool) -> dict:
    out: dict[str, str] = {}
    for folder in dirs:
        root = base / folder
        if not root.is_dir():
            continue
        for p in sorted(root.rglob("*")):
            if not p.is_file():
                continue
            if "__pycache__" in p.parts or p.suffix == ".pyc":
                continue
            if skip_verification and p.name == "verification.json":
                continue
            out[key(p, base)] = sha256(p)
    return out


def write_json(path: Path, payload: dict) -> None:
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
                    encoding="utf-8", newline="\n")


def main() -> None:
    # 1. the two repository-root manifests
    delivery = collect(ROOT, DELIVERY_DIRS, skip_verification=True)
    write_json(ROOT / "manifests/delivery_sha256.json", delivery)

    code = collect(ROOT, CODE_DIRS, skip_verification=False)
    for name in CODE_EXTRA:
        p = ROOT / name
        if p.is_file():
            code[name] = sha256(p)
    write_json(ROOT / "manifests/delivery_code_sha256.json", code)

    # 2. the archive manifest of the cluster batch
    archive: dict[str, str] = {}
    for folder in ARCHIVE_DIRS:
        if not folder.is_dir():
            continue
        for p in sorted(folder.rglob("*")):
            if not p.is_file():
                continue
            if any(x in p.parts for x in (".venv", "__pycache__", "_pdf_check", ".git")):
                continue
            if p.name == ".DS_Store" or p.suffix == ".pyc":
                continue
            if p.name.endswith(".tar.gz") or p.name in ARCHIVE_SKIP_NAMES:
                continue
            archive[key(p, HPC)] = sha256(p)
    write_json(AN / "hpc_run/delivery_file_sha256.json", archive)

    # 3. the matching verification record
    names = list(archive)
    counts = {
        "spatial_runs": sum("/results/formal_v2/" in n and n.endswith("/result.json")
                            for n in names),
        "operation_runs": sum("/operation_results/allocations/" in n
                              and n.endswith(".json") for n in names),
        "operation_runs_faulty_batch": sum(
            "/operation_results_v1_metric_bug/allocations/" in n
            and n.endswith(".json") for n in names),
        "log_files": sum("/logs/" in n for n in names),
        "svg": sum(n.startswith("spatial_experiment_redesign_20260929/")
                   and n.endswith(".svg") for n in names),
        "pdf": sum(n.startswith("spatial_experiment_redesign_20260929/")
                   and n.endswith(".pdf") for n in names),
    }
    verification = AN / "hpc_run/delivery_package_verification.json"
    record = json.loads(verification.read_text(encoding="utf-8"))
    record["archive"] = "hospital_spatial_layout_complete_cluster_results_20260929.zip"
    record["files"] = len(archive) + 1
    record["counts"] = counts
    record["note"] = ("The manifest now describes the reorganised repository "
                      "tree: directories carry English names, the vendored "
                      "copy of the reference implementation is no longer "
                      "shipped and the frozen upload metadata files were "
                      "dropped.  The supplementary completion runs live in "
                      "the delivery archive, not in this tree, so they are "
                      "not counted here.  Re-running "
                      "completion_suite/package_all.py reproduces the archive "
                      "and rewrites both files.")
    record.pop("sha256", None)
    record.pop("size_bytes", None)
    write_json(verification, record)

    # 4. the frozen drawing sources
    sources: dict[str, str] = {}
    for p in sorted(RENDERER.rglob("*")):
        if not p.is_file() or "__pycache__" in p.parts or p.suffix == ".pyc":
            continue
        sources[key(p, RENDERER)] = sha256(p)
    write_json(RENDERER / "source_sha256.json", sources)

    print("manifests/delivery_sha256.json              %5d entries" % len(delivery))
    print("manifests/delivery_code_sha256.json         %5d entries" % len(code))
    print("hpc_run/delivery_file_sha256.json           %5d entries" % len(archive))
    print("layout_renderer/source_sha256.json          %5d entries" % len(sources))
    print("delivery_package_verification.json counts  %s" % counts)


if __name__ == "__main__":
    main()
