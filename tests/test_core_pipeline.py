from __future__ import annotations

import unittest

import numpy as np

from mf_hflp.constants import FLOW_CLASSES
from mf_hflp.evaluator import evaluate_layout, solution_from_centers
from mf_hflp.flow_data import FlowMatrices, generate_flow_matrices
from mf_hflp.io import load_hammerfest_instance, load_simulation_data
from mf_hflp.multinetwork import build_multinetwork
from mf_hflp.r_instance import apply_r_instance_overrides, build_compact_r_instance, build_r_instance
from mf_hflp.solver import MultiFlowOptions, SolverOptions, solve_m0, solve_m1


class CorePipelineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        data = load_simulation_data()
        cls.flow_matrices = generate_flow_matrices(data["scenarios"], scenario_id="baseline", seeds=[1, 2])
        cls.instance = load_hammerfest_instance(apply_locks=False)

    def test_flow_extractor_audit_is_below_one_percent(self) -> None:
        self.assertEqual(self.flow_matrices.audit["acceptance"], "PASS")
        self.assertLess(self.flow_matrices.audit["max_relative_error"], 0.01)
        self.assertTrue(all(value > 0 for value in self.flow_matrices.totals().values()))

    def test_multinetwork_is_non_degenerate(self) -> None:
        artifacts = build_multinetwork()
        self.assertEqual(set(artifacts.distances), set(FLOW_CLASSES))
        self.assertEqual(artifacts.distances["P"].shape, (88, 88))
        self.assertGreater(np.count_nonzero(np.abs(artifacts.distances["P"] - artifacts.distances["W"]) > 1e-9), 0)
        self.assertTrue(artifacts.path_edges("P", 1, 2))

    def test_compact_r_instance_is_auditable_and_area_preserving(self) -> None:
        source = build_r_instance(
            self.flow_matrices,
            floor_of=self.instance.floor_of,
            floors=(1, 2),
            target_functions=20,
            min_functions=20,
            max_functions=25,
            max_locations=36,
            location_area=self.instance.area_location,
            function_area=self.instance.area_function,
        )
        compact = build_compact_r_instance(source, inst=self.instance, target_locations=24)
        aggregation = compact.metadata["zone_aggregation"]
        members = sorted(
            member
            for zone_members in aggregation["zone_members"].values()
            for member in zone_members
        )
        self.assertEqual(compact.functions, source.functions)
        self.assertEqual(len(compact.locations), 24)
        self.assertEqual(members, source.locations)
        self.assertAlmostEqual(
            sum(float(value) for value in aggregation["area_location"].values()),
            sum(float(self.instance.area_location[location]) for location in source.locations),
            places=6,
        )
        overridden = apply_r_instance_overrides(compact, load_hammerfest_instance(apply_locks=False))
        for representative in compact.locations:
            self.assertAlmostEqual(
                overridden.area_location[representative],
                float(aggregation["area_location"][str(representative)]),
            )
            self.assertTrue(
                all(
                    overridden.floor_of[neighbor] == overridden.floor_of[representative]
                    for neighbor in overridden.neighbors[representative]
                )
            )

    def test_m1_matches_m0_when_given_the_same_single_proximity_matrix(self) -> None:
        # This is the required M1 regression condition: if P is populated with
        # the original proximity matrix and the remaining weights are zero, the
        # M1 objective is precisely the M0 objective.
        instance = load_hammerfest_instance(apply_locks=False)
        locations = [1, 2, 3, 4, 5, 6, 7]
        for location in locations:
            instance.max_centers[location] = 1
        matrices = {key: np.zeros((57, 57), dtype=float) for key in FLOW_CLASSES}
        matrices["P"] = np.asarray(instance.proximity_matrix, dtype=float)
        flow = FlowMatrices(matrices)
        options = SolverOptions(backend="pulp", time_limit_s=10, threads=1)
        m0 = solve_m0(instance, functions=[1, 2], locations=locations, options=options)
        m1 = solve_m1(
            instance,
            functions=[1, 2],
            locations=locations,
            flow_matrices=flow,
            options=options,
            multiflow=MultiFlowOptions(flow_weights={"P": 1.0, "S": 0.0, "M": 0.0, "W": 0.0}),
        )
        self.assertEqual(m0.status, "Optimal")
        self.assertEqual(m1.status, "Optimal")
        self.assertAlmostEqual(float(m0.objective), float(m1.objective), places=6)

    def test_three_manual_edge_load_checks(self) -> None:
        artifacts = build_multinetwork()
        checks = 0
        for flow_class in FLOW_CLASSES:
            matrix = self.flow_matrices.matrices[flow_class]
            for f in range(1, 58):
                for g in range(f + 1, 58):
                    volume = float(matrix[f - 1, g - 1])
                    if volume <= 0:
                        continue
                    single = {key: np.zeros((57, 57), dtype=float) for key in FLOW_CLASSES}
                    single[flow_class][f - 1, g - 1] = volume
                    single[flow_class][g - 1, f - 1] = volume
                    solution = solution_from_centers({f: 1, g: 2}, inst=self.instance)
                    solution.metadata.update(
                        {
                            "instance_id": "R2",
                            "experiment": "E2",
                            "experiment_index": 0,
                            "experiment_label": "test_point",
                            "experiment_point": {"weights": {"P": 1.0, "S": 0.0, "M": 0.0, "W": 0.0}},
                        }
                    )
                    report = evaluate_layout(
                        solution,
                        flow_matrices=FlowMatrices(single),
                        artifacts=artifacts,
                        inst=self.instance,
                    )
                    for edge_id in artifacts.path_edges(flow_class, 1, 2):
                        self.assertAlmostEqual(report["edge_loads"][edge_id][flow_class], volume)
                    self.assertEqual(report["solution_metadata"]["instance_id"], "R2")
                    self.assertEqual(report["solution_metadata"]["experiment"], "E2")
                    self.assertEqual(report["centers"], {str(f): 1, str(g): 2})
                    checks += 1
                    break
                if checks >= 3:
                    break
            if checks >= 3:
                break
        self.assertEqual(checks, 3)


if __name__ == "__main__":
    unittest.main()
