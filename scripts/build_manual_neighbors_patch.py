"""Package the current solver runtime and isolated manual-neighbor HPC jobs."""
from __future__ import annotations
import hashlib
import json
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def digest(content):
    return hashlib.sha256(content).hexdigest()


def main():
    output = ROOT / "packages/mf_hflp_manual_neighbors_v5_154edges_20260908.zip"
    if output.exists():
        raise FileExistsError(f"Package already exists; choose a new version: {output}")
    names = [p.relative_to(ROOT).as_posix() for p in (ROOT / "src").rglob("*.py")]
    names += [
        "config/manual_neighbors.json", "scripts/audit_layout_neighbors.py",
        "scripts/prepare_manual_neighbor_seed.py", "scripts/polish_fixed_center_allocation.py",
        "scripts/render_f1_chapter8_comparison.py", "scripts/audit_f1_corridor_frontage.py",
        "tests/test_manual_neighbors.py", "tests/test_allocation_polisher.py",
        "tests/test_visualization_service.py",
        "hpc/common.sh", "hpc/submit_manual_neighbors.sh",
        "hpc/jobs/12a_manual_neighbor_seed.slurm", "hpc/jobs/12b_manual_neighbor_solve.slurm",
        "hpc/jobs/12c_manual_neighbor_polish.slurm",
        "data/base/hammerfest_layout.json", "data/simulation/layout.json",
        "visualization/app.py", "visualization/web/index.html",
        "visualization/web/app.js", "visualization/web/styles.css",
        "run_visualization.ps1", "run_visualization.cmd",
        "docs/MANUAL_NEIGHBORS_V5_RUNBOOK.md",
    ]
    required = ["data/base/distance_matrix_88x88.csv",
                "data/base/hammerfest_case_bundle.json", "config/defaults.json",
                "outputs/solutions/F_M2_q10_rho10.json"]
    contents = {name: (ROOT/name).read_bytes().replace(b"\r\n", b"\n") for name in sorted(names)}
    external = ROOT.parent / "repro_fixed" / "data" / "layout.json"
    external_content = external.read_bytes().replace(b"\r\n", b"\n")
    manifest = {"version":"manual_neighbors_v5_154edges_20260908", "purpose":"154-pair user-curated direct adjacency, strict M0/M2 re-solve, area-tolerant fixed-center allocation polishing, and synchronized static/dynamic visualization; no old solution or evaluation replacement",
                "files":{name:digest(content) for name, content in contents.items()},
                "external_files":{"data/layout.json":digest(external_content)},
                "required_inputs":{name:digest((ROOT/name).read_bytes()) for name in required}}
    output.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(output, "x", zipfile.ZIP_DEFLATED) as archive:
        for name, content in contents.items():
            archive.writestr("manual_neighbors_patch/payload/"+name, content)
        archive.writestr("manual_neighbors_patch/manifest.json", json.dumps(manifest, indent=2))
        archive.writestr("manual_neighbors_patch/install.py", (ROOT/"scripts/install_manual_neighbors_patch.py").read_bytes().replace(b"\r\n",b"\n"))
        archive.writestr(
            "manual_neighbors_patch/external_payload/repro_fixed/data/layout.json",
            external_content,
        )
    output.with_suffix(output.suffix+".sha256").write_text(f"{digest(output.read_bytes())}  {output.name}\n", encoding="ascii")
    print(f"PACKAGE={output}; bytes={output.stat().st_size}; files={len(names)}")


if __name__ == "__main__":
    main()
