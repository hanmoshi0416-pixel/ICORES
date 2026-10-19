from __future__ import annotations

import unittest

from mf_hflp.experiments import rho_calibrated_grid
from scripts.analyze_e4 import pareto_indices, primary_objective, select_knee


class E4AnalysisTests(unittest.TestCase):
    def test_e4b_grid_brackets_the_empirical_objective_scale(self) -> None:
        points = rho_calibrated_grid()
        self.assertEqual([point["index"] for point in points], list(range(9)))
        self.assertEqual(
            [point["rho"] for point in points],
            [0.0, 1.0, 3.0, 10.0, 30.0, 100.0, 300.0, 1000.0, 3000.0],
        )
        self.assertLess(points[4]["rho"], 105.7)
        self.assertGreater(points[6]["rho"], 105.7)

    def test_pareto_filter_and_knee_exclude_dominated_point(self) -> None:
        rows = [
            {"index": 0, "rho": 0.0, "model_weighted_efficiency": 100.0, "model_exposure_hinge": 100.0},
            {"index": 1, "rho": 1.0, "model_weighted_efficiency": 108.0, "model_exposure_hinge": 45.0},
            {"index": 2, "rho": 10.0, "model_weighted_efficiency": 140.0, "model_exposure_hinge": 20.0},
            {"index": 3, "rho": 2.0, "model_weighted_efficiency": 120.0, "model_exposure_hinge": 80.0},
        ]
        frontier = pareto_indices(rows)
        self.assertEqual(frontier, [0, 1, 2])
        knee = select_knee(rows, frontier)
        self.assertIsNotNone(knee)
        self.assertEqual(knee["index"], 1)
        self.assertGreater(knee["normalized_chord_distance"], 0.0)

    def test_primary_objective_matches_solver_definition(self) -> None:
        report = {
            "weighted_efficiency": 100.0,
            "exposure_hinge": 12.0,
            "edge_loads": {
                "e": {"P": 8.0, "S": 2.0, "M": 1.0, "W": 4.0, "threshold": 12.0, "hazard": 2.0}
            },
        }
        objective, congestion = primary_objective(report, rho=3.0, beta=0.5)
        self.assertAlmostEqual(congestion, 6.0)
        self.assertAlmostEqual(objective, 139.0)


if __name__ == "__main__":
    unittest.main()
