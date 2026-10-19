from __future__ import annotations

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from scripts.analyze_e2 import analyze, save_reachable_region


class E2AnalysisTests(unittest.TestCase):
    def test_m2_optimal_face_membership_uses_primary_objective_regret(self) -> None:
        reports = []
        for index in range(50):
            weights = {"P": 1.0, "S": 0.0, "M": 0.0, "W": 0.0} if index == 0 else {"P": 0.0, "S": 0.0, "M": 0.0, "W": 1.0}
            reports.append(
                {
                    "model_name": "M1",
                    "status": "Optimal",
                    "solution_objective": 10.0,
                    "solution_runtime_s": 1.0,
                    "solution_mip_gap": 0.0,
                    "functions_evaluated": 2,
                    "weighted_efficiency": 120.0 + index,
                    "exposure_hinge": 80.0 + index,
                    "CDX": 50.0,
                    "congestion_index": 2.0,
                    "centers": {"1": 2, "2": 1},
                    "solution_metadata": {
                        "experiment": "E2",
                        "experiment_index": index,
                        "experiment_label": f"point_{index}",
                        "experiment_point": {"weights": weights},
                    },
                }
            )
        reports.append(
            {
                "model_name": "M2",
                "status": "Optimal",
                "functions_evaluated": 2,
                "weighted_efficiency": 100.0,
                "exposure_hinge": 100.0,
                "CDX": 40.0,
                "congestion_index": 1.0,
                "centers": {"1": 1, "2": 2},
                "solution_metadata": {"instance_id": "R2"},
            }
        )

        def m2_objective(_centers: dict[str, int], weights: dict[str, float]) -> float:
            return 10.0 if weights["P"] == 1.0 else 20.0

        rows, summary = analyze(
            {"reports": reports},
            0.05,
            objective_tolerance=1e-6,
            m2_weight_objective=m2_objective,
        )
        self.assertEqual(len(rows), 50)
        self.assertTrue(summary["complete_grid"])
        self.assertEqual(summary["m2_is_m1_optimal_indices"], [0])
        self.assertEqual(summary["objective_consistency_violation_indices"], [])
        self.assertEqual(summary["conclusion"], "M2_LAYOUT_IS_OPTIMAL_FOR_AT_LEAST_ONE_M1_WEIGHT")
        with TemporaryDirectory() as directory:
            figure = Path(directory) / "reachable.png"
            save_reachable_region(rows, summary, figure)
            self.assertGreater(figure.stat().st_size, 0)


if __name__ == "__main__":
    unittest.main()
