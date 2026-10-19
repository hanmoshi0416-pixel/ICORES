from __future__ import annotations

import unittest

import numpy as np

from mf_hflp.flow_data import FlowMatrices
from scripts.analyze_e3 import (
    classify_transition,
    layout_transition,
    primary_objective_from_report,
    select_principal_transition,
)


class _Instance:
    floor_of = {1: 1, 2: 1, 3: 2, 4: 2}

    @staticmethod
    def dist(left: int, right: int) -> float:
        return float(abs(left - right))


class E3AnalysisTests(unittest.TestCase):
    def test_composition_blend_filters_both_endpoints_before_interpolation(self) -> None:
        left = {key: np.zeros((57, 57), dtype=float) for key in ("P", "S", "M", "W")}
        right = {key: np.zeros((57, 57), dtype=float) for key in ("P", "S", "M", "W")}
        for matrix, first, second in ((left, 10.0, 1.0), (right, 20.0, 2.0)):
            for flow_class in matrix:
                matrix[flow_class][0, 1] = matrix[flow_class][1, 0] = first
                matrix[flow_class][2, 3] = matrix[flow_class][3, 2] = second
        blended = FlowMatrices(left).composition_blend(
            FlowMatrices(right),
            0.5,
            top_q_percent=50.0,
        )
        self.assertEqual(blended.audit["composition_preprocessing"]["mode"], "filter_each_endpoint_then_blend")
        for flow_class in ("P", "S", "M", "W"):
            self.assertAlmostEqual(blended.unordered_total(flow_class), 15.0)
            self.assertEqual(blended.matrices[flow_class][2, 3], 0.0)

    def test_transition_metrics_and_forced_classification(self) -> None:
        transition = layout_transition({1: 1, 2: 2}, {1: 3, 2: 2}, _Instance())
        self.assertEqual(transition["center_change_count"], 1)
        self.assertAlmostEqual(transition["center_change_share"], 0.5)
        self.assertEqual(transition["floor_change_count"], 1)
        self.assertEqual(
            classify_transition(
                transition,
                current_status="Optimal",
                previous_layout_regret=5.0,
                tolerance=0.01,
            ),
            "FORCED_TRANSITION",
        )
        self.assertEqual(
            classify_transition(
                transition,
                current_status="Optimal",
                previous_layout_regret=0.0,
                tolerance=0.01,
            ),
            "OPTIMAL_FACE_SWITCH",
        )

    def test_primary_objective_and_principal_threshold_are_deterministic(self) -> None:
        report = {
            "weighted_efficiency": 100.0,
            "exposure_hinge": 10.0,
            "edge_loads": {
                "e1": {"P": 7.0, "S": 1.0, "M": 0.0, "W": 4.0, "threshold": 10.0, "hazard": 2.0}
            },
        }
        objective, congestion = primary_objective_from_report(report, rho=3.0, beta=0.5)
        self.assertAlmostEqual(congestion, 4.0)
        self.assertAlmostEqual(objective, 132.0)
        rows = [
            {
                "classification": "FORCED_TRANSITION",
                "lambda": 0.25,
                "center_change_share": 0.4,
                "floor_change_share": 0.1,
                "average_relocation_distance": 2.0,
            },
            {
                "classification": "FORCED_TRANSITION",
                "lambda": 0.50,
                "center_change_share": 0.6,
                "floor_change_share": 0.0,
                "average_relocation_distance": 1.0,
            },
        ]
        self.assertEqual(select_principal_transition(rows)["lambda"], 0.50)


if __name__ == "__main__":
    unittest.main()
