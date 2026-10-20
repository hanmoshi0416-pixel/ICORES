from __future__ import annotations

import json
import importlib.util
import sys
import unittest
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.colors as mcolors
import matplotlib.pyplot as plt


PROJECT_ROOT = Path(__file__).resolve().parents[1]
# Folder name of the reference implementation inside the delivery archive.
# The archive keeps its original Chinese folder names, so this literal cannot
# be translated.
REFERENCE_ROOT = PROJECT_ROOT.parent / "附件三：repro_fixed-参考论文的复线代码"
sys.path.insert(0, str(REFERENCE_ROOT))

from visualizations.floor_plans import (  # noqa: E402
    CORRIDOR_NODE_MARKERSIZE,
    ELEVATOR_EDGE,
    ELEVATOR_INNER_MARKERSIZE,
    LOCATION_NODE_MARKERSIZE,
    draw_manual_floor_template,
)
from visualizations.layouts import SHARED_BOUNDARY_COLOR, _draw_shared_function_boundaries  # noqa: E402


class F1RouteGraphTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.layout = json.loads(
            (REFERENCE_ROOT / "data" / "layout.json").read_text(encoding="utf-8")
        )

    def test_every_runtime_route_and_node_is_drawn_exactly_once(self) -> None:
        for floor_id in range(1, 6):
            with self.subTest(floor=floor_id):
                floor = self.layout["floors"][str(floor_id)]
                fig, ax = plt.subplots()
                try:
                    self.assertTrue(
                        draw_manual_floor_template(
                            ax,
                            floor_id,
                            show_labels=False,
                            show_locations=True,
                            show_corridors=True,
                        )
                    )
                    route_gids = {
                        line.get_gid()
                        for line in ax.lines
                        if str(line.get_gid()).startswith("route:")
                    }
                    expected_routes = {
                        *(f"route:corridor:{a}:{b}" for a, b in floor.get("corridor_connections", [])),
                        *(f"route:location:{a}:{b}" for a, b in floor.get("location_corridor_links", [])),
                        *(f"route:elevator:{a}:{b}" for a, b in floor.get("elevator_corridor_links", [])),
                    }
                    self.assertEqual(route_gids, expected_routes)
                    self.assertEqual(
                        len(route_gids),
                        len(floor.get("corridor_connections", []))
                        + len(floor.get("location_corridor_links", []))
                        + len(floor.get("elevator_corridor_links", [])),
                    )

                    node_lines = {
                        line.get_gid(): line
                        for line in ax.lines
                        if str(line.get_gid()).startswith("node:")
                    }
                    self.assertEqual(
                        {gid for gid in node_lines if gid.startswith("node:corridor:")},
                        {f"node:corridor:{node}" for node in floor["corridors"]},
                    )
                    self.assertEqual(
                        {gid for gid in node_lines if gid.startswith("node:location:")},
                        {f"node:location:{node}" for node in floor["locations"]},
                    )
                    self.assertEqual(
                        {gid for gid in node_lines if gid.endswith(":outer")},
                        {f"node:elevator:{node}:outer" for node in floor["elevators"]},
                    )
                    self.assertEqual(
                        {gid for gid in node_lines if gid.endswith(":inner")},
                        {f"node:elevator:{node}:inner" for node in floor["elevators"]},
                    )

                    red = mcolors.to_rgba("#ff3b30")
                    white = mcolors.to_rgba("white")
                    for gid, line in node_lines.items():
                        if gid.startswith("node:corridor:"):
                            self.assertEqual(mcolors.to_rgba(line.get_markerfacecolor()), white)
                            self.assertEqual(mcolors.to_rgba(line.get_markeredgecolor()), red)
                            self.assertEqual(line.get_markersize(), CORRIDOR_NODE_MARKERSIZE)
                        elif gid.startswith("node:location:"):
                            self.assertEqual(mcolors.to_rgba(line.get_markerfacecolor()), red)
                            self.assertEqual(mcolors.to_rgba(line.get_markeredgecolor()), red)
                            self.assertEqual(line.get_markersize(), LOCATION_NODE_MARKERSIZE)
                        elif gid.startswith("node:elevator:"):
                            self.assertEqual(mcolors.to_rgba(line.get_markerfacecolor()), white)
                            self.assertEqual(
                                mcolors.to_rgba(line.get_markeredgecolor()),
                                mcolors.to_rgba(ELEVATOR_EDGE),
                            )
                            if gid.endswith(":outer"):
                                self.assertEqual(line.get_markersize(), CORRIDOR_NODE_MARKERSIZE)
                            else:
                                self.assertEqual(line.get_markersize(), ELEVATOR_INNER_MARKERSIZE)
                finally:
                    plt.close(fig)

    def test_red_node_diameters_are_half_of_previous_values(self) -> None:
        self.assertEqual(CORRIDOR_NODE_MARKERSIZE, 3.5)
        self.assertEqual(LOCATION_NODE_MARKERSIZE, 4.0)

    def test_requested_location_centers_are_solid_location_nodes(self) -> None:
        requested_by_floor = {
            1: ("L3", "L9", "L15", "L21"),
            2: ("L29", "L35", "L41", "L47"),
            3: ("L54", "L58", "L61", "L67"),
            4: ("L71", "L72", "L75", "L81"),
            5: ("L85", "L86", "L87", "L88"),
        }
        for floor_id, requested in requested_by_floor.items():
            floor = self.layout["floors"][str(floor_id)]
            fig, ax = plt.subplots()
            try:
                draw_manual_floor_template(
                    ax,
                    floor_id,
                    show_labels=False,
                    show_locations=True,
                    show_corridors=True,
                )
                lines = {line.get_gid(): line for line in ax.lines if line.get_gid()}
                for location in requested:
                    line = lines[f"node:location:{location}"]
                    self.assertEqual(
                        (float(line.get_xdata()[0]), float(line.get_ydata()[0])),
                        tuple(map(float, floor["locations"][location]["center"])),
                    )
                    self.assertEqual(
                        mcolors.to_rgba(line.get_markerfacecolor()),
                        mcolors.to_rgba("#ff3b30"),
                    )
            finally:
                plt.close(fig)

    def test_floor1_center_hexagon_and_elevator_midpoints_are_complete(self) -> None:
        floor = self.layout["floors"]["1"]
        corridor_at = {
            tuple(map(float, obj["center"])): name
            for name, obj in floor["corridors"].items()
        }
        hex_points = [
            (30.357, 40.91),
            (42.858, 12.4995),
            (46.428, 12.4995),
            (58.929, 40.91),
            (46.428, 69.3178),
            (42.858, 69.3178),
        ]
        hex_nodes = [corridor_at[point] for point in hex_points]
        edges = {frozenset(edge) for edge in floor["corridor_connections"]}
        for index, node in enumerate(hex_nodes):
            self.assertIn(frozenset((node, hex_nodes[(index + 1) % 6])), edges)

        expected_midpoints = {
            "CN_elevator_left_mid": {"E1", "E2"},
            "CN_elevator_right_mid": {"E3", "E4"},
        }
        elevator_links = {}
        for elevator, corridor in floor["elevator_corridor_links"]:
            elevator_links.setdefault(corridor, set()).add(elevator)
        self.assertEqual(elevator_links, expected_midpoints)

    def test_location_and_corridor_node_types_never_overlap(self) -> None:
        for floor_id in range(1, 6):
            floor = self.layout["floors"][str(floor_id)]
            location_xy = {tuple(obj["center"]) for obj in floor["locations"].values()}
            corridor_xy = {tuple(obj["center"]) for obj in floor["corridors"].values()}
            self.assertFalse(location_xy & corridor_xy)

    def test_runtime_routes_cover_every_manual_polyline_without_invented_edges(self) -> None:
        from shapely.geometry import LineString
        from shapely.ops import unary_union

        for floor_id in range(1, 6):
            manual_path = REFERENCE_ROOT / "paper_floor_manual" / f"floor{floor_id}.py"
            spec = importlib.util.spec_from_file_location(f"route_audit_floor{floor_id}", manual_path)
            self.assertIsNotNone(spec)
            self.assertIsNotNone(spec.loader)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            geometry = module.canonical_geometry_definition()
            floor = self.layout["floors"][str(floor_id)]

            corridor_xy = {
                name: tuple(map(float, obj["center"]))
                for name, obj in floor["corridors"].items()
            }
            location_xy = {
                name: tuple(map(float, obj["center"]))
                for name, obj in floor["locations"].items()
            }
            elevator_xy = {
                name: tuple(map(float, obj["center"]))
                for name, obj in floor["elevators"].items()
            }
            runtime_lines = [
                *(LineString([corridor_xy[a], corridor_xy[b]]) for a, b in floor["corridor_connections"]),
                *(LineString([location_xy[a], corridor_xy[b]]) for a, b in floor["location_corridor_links"]),
                *(LineString([elevator_xy[a], corridor_xy[b]]) for a, b in floor["elevator_corridor_links"]),
            ]
            manual_lines = [
                LineString([a, b])
                for segment in geometry["corridor_segments"].values()
                for a, b in zip(segment, segment[1:])
            ]
            runtime_coverage = unary_union(runtime_lines).buffer(2e-4)
            manual_coverage = unary_union(manual_lines).buffer(2e-4)
            for line in manual_lines:
                self.assertLessEqual(line.difference(runtime_coverage).length, 1e-3)
            for line in runtime_lines:
                self.assertLessEqual(line.difference(manual_coverage).length, 1e-3)

    def test_shared_department_wall_uses_one_light_grey_stroke(self) -> None:
        from shapely.geometry import LineString

        fig, ax = plt.subplots()
        try:
            _draw_shared_function_boundaries(
                ax,
                [
                    {
                        "location": 41,
                        "left": 4,
                        "right": 34,
                        "geometry": LineString([(1, 0), (1, 1)]),
                    }
                ],
            )
            walls = [
                line
                for line in ax.lines
                if line.get_gid() == "boundary:shared:L41:F4:F34"
            ]
            self.assertEqual(len(walls), 1)
            self.assertEqual(
                mcolors.to_rgba(walls[0].get_color()),
                mcolors.to_rgba(SHARED_BOUNDARY_COLOR),
            )
            self.assertGreaterEqual(float(walls[0].get_linewidth()), 1.18)

            ax.clear()
            _draw_shared_function_boundaries(ax, [])
            self.assertFalse(
                [
                    line
                    for line in ax.lines
                    if str(line.get_gid()).startswith("boundary:shared:")
                ]
            )
        finally:
            plt.close(fig)


if __name__ == "__main__":
    unittest.main()
