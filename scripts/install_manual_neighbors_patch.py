"""Install a staged, hash-verified patch into an existing MF-HFLP project."""
from __future__ import annotations
import argparse
import hashlib
import json
import shutil
import tempfile
from pathlib import Path


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def contained(root, relative):
    path = (root / relative).resolve()
    if not path.is_relative_to(root) or path == root:
        raise ValueError(f"Unsafe patch path: {relative}")
    return path


def install(stage, root, repro_root=None):
    manifest = json.loads((stage / "manifest.json").read_text(encoding="utf-8"))
    payload = (stage / "payload").resolve()
    for name, expected in manifest["required_inputs"].items():
        path = contained(root, name)
        if not path.is_file() or sha(path) != expected:
            raise RuntimeError(f"Input mismatch (nothing installed): {name}. Review before installing; do not replace research inputs blindly.")
    targets = []
    for name, expected in manifest["files"].items():
        source = contained(payload, name)
        target = contained(root, name)
        if not source.is_file() or sha(source) != expected:
            raise RuntimeError(f"Patch checksum failed: {name}")
        targets.append((name, source, target))
    external_targets = []
    external_manifest = manifest.get("external_files", {})
    if repro_root is None:
        candidate = (root.parent / "repro_fixed").resolve()
        repro_root = candidate if candidate.is_dir() else None
    elif repro_root is not None:
        repro_root = Path(repro_root).resolve()
    if repro_root is not None:
        external_payload = (stage / "external_payload" / "repro_fixed").resolve()
        for name, expected in external_manifest.items():
            source = contained(external_payload, name)
            target = contained(repro_root, name)
            if not source.is_file() or sha(source) != expected:
                raise RuntimeError(f"External patch checksum failed: repro_fixed/{name}")
            external_targets.append((name, source, target))
    backups = root / "backups"
    backups.mkdir(exist_ok=True)
    backup = Path(tempfile.mkdtemp(prefix="manual_neighbors_", dir=backups))
    record = {"replaced": [], "added": [], "external_replaced": [], "external_added": []}
    for name, source, target in targets:
        if target.exists():
            saved = backup / name
            saved.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(target, saved)
            record["replaced"].append(name)
        else:
            record["added"].append(name)
    for name, source, target in external_targets:
        if target.exists():
            saved = backup / "external_repro_fixed" / name
            saved.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(target, saved)
            record["external_replaced"].append(name)
        else:
            record["external_added"].append(name)
    (backup / "installation.json").write_text(json.dumps(record, indent=2), encoding="utf-8")
    for name, source, target in targets:
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
    for name, source, target in external_targets:
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
    print(f"PATCH_INSTALLED={root}")
    print(f"SOURCE_BACKUP={backup}")
    if external_manifest and repro_root is None:
        print("REPRO_FIXED_SYNC=SKIPPED_NOT_PRESENT")
    elif external_manifest:
        print(f"REPRO_FIXED_SYNC={repro_root}")
    print("Solutions, matrix, license and old logs were not modified. No jobs submitted.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--project-root", type=Path, required=True)
    parser.add_argument("--repro-root", type=Path)
    args = parser.parse_args()
    install(
        Path(__file__).resolve().parent,
        args.project_root.resolve(),
        args.repro_root.resolve() if args.repro_root else None,
    )
