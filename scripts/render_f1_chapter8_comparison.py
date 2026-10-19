#!/usr/bin/env python3
"""Render publication-ready F1: full five-floor M0 versus M2 layouts.

The physical floor geometry and panel proportions are delegated to the
verified Chapter 8 renderer in the neighbouring ``repro_fixed`` project.
Long department names stay in per-floor legends, matching Figure 8.4, rather
than being overprinted on the floor polygons.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import shutil
from datetime import datetime
from pathlib import Path
from typing import Any

os.environ.setdefault("MPLBACKEND", "Agg")


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _discover_solution_pair(project_root: Path, solution_dir: Path | None) -> dict[str, Path]:
    if solution_dir is not None:
        directories = [solution_dir.resolve()]
    else:
        directories = sorted(
            (project_root / "outputs" / "solutions").glob("manual_neighbors_*/"),
            key=lambda path: path.name,
            reverse=True,
        )
    for directory in directories:
        pair = {
            "M0": directory / "M0_polished.json",
            "M2": directory / "M2_polished.json",
        }
        if all(path.is_file() for path in pair.values()):
            return pair
    if solution_dir is not None:
        raise FileNotFoundError(
            f"No complete M0_polished.json/M2_polished.json pair in {solution_dir}"
        )
    return {
        "M0": project_root / "outputs" / "solutions" / "F_M0_memory_safe_wls_retry_from_M2.json",
        "M2": project_root / "outputs" / "solutions" / "F_M2_q10_rho10.json",
    }


def _read_solution(path: Path) -> tuple[dict[str, Any], dict[int, int], dict[int, list[int]], dict[tuple[int, int], float]]:
    payload = json.loads(path.read_text(encoding="utf-8-sig"))
    centers = {int(key): int(value) for key, value in payload.get("centers", {}).items()}
    placements = {
        int(key): [int(location) for location in locations]
        for key, locations in payload.get("placements", {}).items()
    }
    fractions: dict[tuple[int, int], float] = {}
    for key, value in payload.get("fractions", {}).items():
        function, location = str(key).split(":", 1)
        fractions[(int(function), int(location))] = float(value)
    return payload, centers, placements, fractions


def _validate_full_solution(
    path: Path,
    centers: dict[int, int],
    placements: dict[int, list[int]],
    expected_functions: set[int],
    expected_locations: set[int],
) -> None:
    if set(centers) != expected_functions:
        raise ValueError(f"{path.name}: centers do not cover F1-F57 exactly")
    if set(placements) != expected_functions:
        raise ValueError(f"{path.name}: placements do not cover F1-F57 exactly")
    used = set(centers.values()) | {
        location for function_locations in placements.values() for location in function_locations
    }
    invalid = sorted(used - expected_locations)
    if invalid:
        raise ValueError(f"{path.name}: invalid physical locations: {invalid}")


def _render_one(
    output: Path,
    *,
    payload: dict[str, Any],
    centers: dict[int, int],
    placements: dict[int, list[int]],
    fractions: dict[tuple[int, int], float],
    instance: Any,
    draw_full_solution: Any,
    label: str,
    cell_layout: str = "corridor_frontage",
) -> None:
    status = str(payload.get("status", "Unknown"))
    gap = payload.get("mip_gap")
    if label == "M0":
        qualifier = f"best-known incumbent; {status}"
        if gap is not None:
            qualifier += f", gap {100.0 * float(gap):.2f}%"
    else:
        if status == "Optimal" and gap is not None and float(gap) > 1e-8:
            qualifier = (
                f"Optimal within 1% tolerance; gap {100.0 * float(gap):.2f}%; "
                "MF-HFLP q=10%, rho=10"
            )
        else:
            qualifier = f"{status}; MF-HFLP q=10%, rho=10"
    draw_full_solution(
        output,
        instance,
        centers,
        placements,
        fractions=fractions or None,
        title=f"Figure F1: Five-floor {label} layout ({qualifier})",
        figsize=(11.2, 15.6),
        show_labels=False,
        show_legends=True,
        style="paper",
        cell_layout=cell_layout,
    )


def _compose_comparison(m0_path: Path, m2_path: Path, output: Path) -> tuple[int, int]:
    from PIL import Image, ImageDraw, ImageFont

    with Image.open(m0_path) as left_source, Image.open(m2_path) as right_source:
        left = left_source.convert("RGB")
        right = right_source.convert("RGB")
        common_height = max(left.height, right.height)
        if left.height != common_height:
            left = left.resize((round(left.width * common_height / left.height), common_height))
        if right.height != common_height:
            right = right.resize((round(right.width * common_height / right.height), common_height))

        margin = 36
        header = 86
        canvas = Image.new(
            "RGB",
            (left.width + right.width + margin * 3, common_height + header + margin),
            "white",
        )
        canvas.paste(left, (margin, header))
        canvas.paste(right, (left.width + margin * 2, header))
        draw = ImageDraw.Draw(canvas)
        font_paths = [
            Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts" / "times.ttf",
            Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts" / "arial.ttf",
        ]
        font = None
        for font_path in font_paths:
            if font_path.is_file():
                font = ImageFont.truetype(str(font_path), 42)
                break
        if font is None:
            font = ImageFont.load_default()
        headings = [
            ("(a) M0 — best-known incumbent", margin + left.width / 2),
            ("(b) M2 — multi-flow optimized", left.width + margin * 2 + right.width / 2),
        ]
        for text, center_x in headings:
            box = draw.textbbox((0, 0), text, font=font)
            text_width = box[2] - box[0]
            draw.text((round(center_x - text_width / 2), 20), text, fill="#111111", font=font)
        divider_x = left.width + round(margin * 1.5)
        draw.line((divider_x, header, divider_x, common_height + header), fill="#d0d0d0", width=2)
        canvas.save(output, dpi=(220, 220), optimize=True)
        return canvas.size


def main() -> int:
    project_root = Path(__file__).resolve().parent.parent
    parser = argparse.ArgumentParser(description="Render Figure F1 in the Chapter 8 five-floor format")
    parser.add_argument(
        "--m0",
        type=Path,
    )
    parser.add_argument(
        "--m2",
        type=Path,
    )
    parser.add_argument(
        "--solution-dir",
        type=Path,
        help="Directory containing M0_polished.json and M2_polished.json",
    )
    parser.add_argument(
        "--reference-root",
        type=Path,
        default=project_root.parent / "repro_fixed",
        help="Verified Chapter 8 reproduction project",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=project_root / "outputs" / "figures" / "F1_M0_vs_M2_manual_v5_154edges",
    )
    args = parser.parse_args()

    reference_root = args.reference_root.resolve()
    if not (reference_root / "visualizations" / "layouts.py").is_file():
        raise FileNotFoundError(f"Chapter 8 renderer not found: {reference_root}")
    sys.path.insert(0, str(reference_root))
    from hammerfest.data import load_instance
    from visualizations.layouts import SHARED_BOUNDARY_COLOR, draw_full_solution

    # Use exactly the hand-authored one-hop graph for continuity hints. Geometry
    # is unchanged; this prevents the renderer itself from reintroducing the
    # former two-hop expansion while deciding shared-cell orientation.
    instance = load_instance(neighbor_mode="paper_manual")
    expected_functions = set(instance.functions)
    expected_locations = set(instance.locations)

    if args.solution_dir is not None and (args.m0 is not None or args.m2 is not None):
        raise ValueError("--solution-dir cannot be combined with --m0 or --m2")
    if args.m0 is not None or args.m2 is not None:
        selected = {}
        if args.m0 is not None:
            selected["M0"] = args.m0.resolve()
        if args.m2 is not None:
            selected["M2"] = args.m2.resolve()
    else:
        selected = _discover_solution_pair(project_root, args.solution_dir)

    solutions: dict[str, tuple[Path, dict[str, Any], dict[int, int], dict[int, list[int]], dict[tuple[int, int], float]]] = {}
    for label, path in selected.items():
        payload, centers, placements, fractions = _read_solution(path)
        _validate_full_solution(path, centers, placements, expected_functions, expected_locations)
        solutions[label] = (path, payload, centers, placements, fractions)

    output_dir = args.output_dir.resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    m0_output = output_dir / "F1a_M0_five_floor_chapter8.png"
    m2_output = output_dir / "F1b_M2_five_floor_chapter8.png"
    comparison_output = output_dir / "F1_M0_vs_M2_five_floor_comparison.png"
    requested_outputs = []
    if "M0" in solutions:
        requested_outputs.append(m0_output)
    if "M2" in solutions:
        requested_outputs.append(m2_output)
    if set(solutions) == {"M0", "M2"}:
        requested_outputs.append(comparison_output)
    existing = [p for p in (*requested_outputs, output_dir / "F1_manifest.json") if p.exists()]
    if existing:
        backup = output_dir / "history" / datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        backup.mkdir(parents=True)
        for path in existing:
            shutil.copy2(path, backup / path.name)

    outputs = {"M0": m0_output, "M2": m2_output}
    for label, (_, payload, centers, placements, fractions) in solutions.items():
        _render_one(
            outputs[label],
            payload=payload,
            centers=centers,
            placements=placements,
            fractions=fractions,
            instance=instance,
            draw_full_solution=draw_full_solution,
            label=label,
        )

    comparison_size = None
    if set(solutions) == {"M0", "M2"}:
        comparison_size = _compose_comparison(m0_output, m2_output, comparison_output)

    manifest = {
        "figure": "F1",
        "comparison": "M0_vs_M2" if set(solutions) == {"M0", "M2"} else next(iter(solutions)),
        "format_reference": "Chapter 8 Figure 8.4 (2x2 floors plus floor 5; per-floor legends)",
        "full_instance": {"functions": len(expected_functions), "locations": len(expected_locations), "floors": 5},
        "reference_renderer": str(reference_root / "visualizations" / "layouts.py"),
        "shared_cell_layout": "corridor-frontage occupancy schematic: shared cells are divided along their corridor-facing wall so every occupant has direct frontage",
        "shared_boundary_style": (
            f"internal boundary between departments sharing one location is light grey "
            f"({SHARED_BOUNDARY_COLOR}); all other edges retain the owning department color"
        ),
        "fraction_interpretation": "solver t fractions retained in source and manifest; residual capacity is not drawn as literal room geometry",
        "corridor_frontage_source": "data/layout.json: floors.*.location_corridor_links and location polygons",
        "special_multisided_location_rule": "floor 1 L26 uses horizontal room bands because its perimeter is corridor-accessible on all sides",
        "solution_centers_modified_by_renderer": False,
        "room_allocations_polished_before_rendering": all(
            path.name.endswith("_polished.json") for path in selected.values()
        ),
        "allocation_selection": (
            "fixed-center polished manual-neighbor solution"
            if all(path.name.endswith("_polished.json") for path in selected.values())
            else "legacy fallback pair"
        ),
    }
    for label, (path, payload, _, _, _) in solutions.items():
        manifest[label] = {
            "source": str(path),
            "sha256": _sha256(path),
            "status": payload.get("status"),
            "mip_gap": payload.get("mip_gap"),
            "figure": str(outputs[label]),
        }
    if comparison_size is not None:
        manifest["comparison_figure"] = str(comparison_output)
        manifest["comparison_pixels"] = list(comparison_size)
    manifest_path = output_dir / "F1_manifest.json"
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(manifest, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
