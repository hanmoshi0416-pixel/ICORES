from __future__ import annotations

import unittest
from types import SimpleNamespace

from mf_hflp.allocation_polisher import (
    AREA_TOLERANCE_M2,
    audit_polished_allocation,
    polish_fixed_center_allocation,
)
from mf_hflp.types import LayoutSolution


class TinyInstance(SimpleNamespace):
    def dist(self, first, second):
        return abs(first - second)

    def covers_required(self, _function):
        return []

    def window_required(self, _function):
        return False

    def is_window_location(self, _location):
        return False

    def locked_to_floor(self, _function):
        return None

    def forbidden_floors(self, _function):
        return []

    def center_locked_to(self, _function):
        return None

    def same_floor_pairs(self):
        return []


def instance(required_area=70):
    return TinyInstance(
        functions=[1, 2],
        locations=[1, 2, 3],
        floors=[1],
        floor_of={1: 1, 2: 1, 3: 1},
        neighbors={1: [2], 2: [1, 3], 3: [2]},
        area_function={1: required_area, 2: required_area},
        area_location={1: 100.0, 2: 100.0, 3: 100.0},
        max_spread={1: 2, 2: 2},
        max_funcs_per_node={1: 2, 2: 2, 3: 2},
        delta=0.15,
        gamma=0.10,
        neighborhood_metadata={"adjacency_sha256": "tiny"},
        locks={},
        window_locations=[],
    )


def source(required_area=70):
    return LayoutSolution(
        model_name="M2",
        status="Optimal",
        objective=123.0,
        runtime_s=1.0,
        mip_gap=0.0,
        centers={1: 1, 2: 3},
        placements={1: [1, 2], 2: [2, 3]},
        fractions={(1, 1): 0.55, (1, 2): 0.15, (2, 2): 0.15, (2, 3): 0.55},
        assignment={1: 1, 2: 1},
        metadata={"neighborhood": {"mode": "paper_manual"}},
    )


class AllocationPolisherTests(unittest.TestCase):
    def test_removes_redundant_fragments_without_changing_centers_or_objective(self):
        result = polish_fixed_center_allocation(source(), instance(), time_limit=30)
        self.assertEqual(result.solution.centers, {1: 1, 2: 3})
        self.assertEqual(result.solution.objective, 123.0)
        self.assertEqual(result.solution.placements, {1: [1], 2: [3]})
        self.assertTrue(result.audit["valid"])

    def test_area_audit_accepts_only_sub_millimetre_square_solver_noise(self):
        near = source()
        near.placements = {1: [1], 2: [3]}
        near.fractions = {
            (1, 1): (70.0 - AREA_TOLERANCE_M2 / 2.0) / 100.0,
            (2, 3): (70.0 - AREA_TOLERANCE_M2 / 2.0) / 100.0,
        }
        self.assertTrue(audit_polished_allocation(near, instance())["valid"])
        near.fractions[(1, 1)] = (70.0 - 2.0 * AREA_TOLERANCE_M2) / 100.0
        audit = audit_polished_allocation(near, instance())
        self.assertFalse(audit["valid"])
        self.assertTrue(any("D1 area" in item for item in audit["violations"]))

    def test_keeps_only_direct_neighbors_when_extra_capacity_is_required(self):
        result = polish_fixed_center_allocation(source(120), instance(120), time_limit=30)
        self.assertEqual(result.solution.placements[1], [1, 2])
        self.assertEqual(result.solution.placements[2], [2, 3])
        self.assertGreaterEqual(result.solution.fractions[1, 2], 0.20 - 1e-6)
        self.assertGreaterEqual(result.solution.fractions[2, 2], 0.20 - 1e-6)
        self.assertTrue(result.audit["valid"])


if __name__ == "__main__":
    unittest.main()
