from __future__ import annotations

import unittest
import tempfile
from pathlib import Path

from mf_hflp.visualization_service import MFHFLPVisualizationService, resolve_solution_pair
from mf_hflp.io import load_location_distance_matrix


PROJECT_ROOT = Path(__file__).resolve().parent.parent


class VisualizationServiceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.service = MFHFLPVisualizationService(PROJECT_ROOT)

    def test_final_full_instance_layouts_are_available(self) -> None:
        bootstrap = self.service.bootstrap()
        self.assertEqual({item["id"] for item in bootstrap["layouts"]}, {"as_built", "M0", "M2"})
        self.assertEqual(bootstrap["network"]["floors"], 5)
        self.assertEqual(bootstrap["network"]["departments"], 57)
        self.assertEqual(self.service.layout_meta["M0"]["status"], "TimeLimit")
        self.assertEqual(self.service.layout_meta["M2"]["status"], "Optimal")

    def test_external_ports_are_fixed_across_all_layouts(self) -> None:
        signatures = {
            layout_id: self.service._network(layout_id).external_port_signature()
            for layout_id in ("as_built", "M0", "M2")
        }
        reference_ports = signatures["as_built"]["ports"]
        self.assertTrue(reference_ports)
        for layout_id, signature in signatures.items():
            self.assertEqual(signature["reference_mode"], "fixed_reference_allocation", layout_id)
            self.assertEqual(signature["ports"], reference_ports, layout_id)

    def test_trace_response_has_exclusive_timing_and_route_details(self) -> None:
        result = self.service.simulate(
            {
                "layout_id": "M2",
                "scenario_id": "baseline",
                "seed": 1,
                "demand_scale": 0.05,
            }
        )
        self.assertTrue(result["external_port_audit"]["fixed"])
        completed = next(flow for flow in result["flows"] if flow["status"] == "completed")
        movement = sum(segment["t1"] - segment["t0"] for segment in completed["segments"])
        self.assertAlmostEqual(completed["movement_time_min"], movement)
        self.assertAlmostEqual(
            completed["operational_time_min"],
            completed["movement_time_min"] + completed["waiting_time_min"],
        )
        self.assertAlmostEqual(
            completed["total_time_min"],
            completed["completion_time"] - completed["requested_start"],
        )
        self.assertTrue(completed["stop_details"])
        self.assertTrue(all("name" in stop and "floor" in stop for stop in completed["stop_details"]))
        self.assertIn("traversed_locations", completed)

    def test_reported_flow_distance_uses_integer_location_matrix(self) -> None:
        matrix = load_location_distance_matrix()
        result = self.service.simulate(
            {
                "layout_id": "M2",
                "scenario_id": "baseline",
                "seed": 1,
                "demand_scale": 0.05,
            }
        )
        completed = [flow for flow in result["flows"] if flow["status"] == "completed"]
        self.assertTrue(completed)
        for flow in completed:
            locations = [int(stop["location"][1:]) for stop in flow["stop_details"]]
            expected = sum(
                int(matrix[origin - 1, destination - 1])
                for origin, destination in zip(locations, locations[1:])
            )
            self.assertIsInstance(flow["distance"], int)
            self.assertEqual(flow["distance"], expected)

    def test_known_multistop_distance_is_matrix_sum(self) -> None:
        network = self.service._network("M2")
        # Final manual-v5 M2 places D12 at L3 and D51 at L77; the fixed
        # service entrance remains anchored at L5.  These are direct lookups
        # in distance_matrix_88x88.csv, not geometric drawing distances.
        self.assertEqual(network.stop_distance("SERVICE_ENTRANCE", "D12"), 6)
        self.assertEqual(network.stop_distance("D12", "D51"), 15)

    def test_web_page_exposes_individual_flow_fields(self) -> None:
        html = (PROJECT_ROOT / "visualization" / "web" / "index.html").read_text(encoding="utf-8")
        for element_id in ("flowTypeSelect", "flowSelect", "durationGrid", "stopList", "traversedList"):
            self.assertIn(f'id="{element_id}"', html)
        # The page is written for an English-reading audience, so it must not
        # carry any Chinese wording at all.
        for character in html:
            self.assertFalse(
                "\u4e00" <= character <= "\u9fff",
                "the web page still contains a Chinese character: %r" % character,
            )

        javascript = (PROJECT_ROOT / "visualization" / "web" / "app.js").read_text(encoding="utf-8")
        self.assertNotIn('el("timingNote")', javascript)
        self.assertNotIn('el("researchBoundary")', javascript)

    def test_solution_discovery_requires_a_complete_polished_pair(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            solutions = root / "outputs" / "solutions"
            incomplete = solutions / "manual_neighbors_20260908_100000_A"
            complete = solutions / "manual_neighbors_20260908_090000_B"
            incomplete.mkdir(parents=True)
            complete.mkdir(parents=True)
            (incomplete / "M2_polished.json").write_text("{}")
            (complete / "M0_polished.json").write_text("{}")
            (complete / "M2_polished.json").write_text("{}")
            selected = resolve_solution_pair(root)
            self.assertEqual(selected["M0"].parent, complete)
            self.assertEqual(selected["M2"].parent, complete)


if __name__ == "__main__":
    unittest.main()
