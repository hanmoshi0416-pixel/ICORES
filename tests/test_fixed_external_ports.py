from __future__ import annotations

import copy
import unittest

from mf_hflp.io import load_hammerfest_instance, load_simulation_data
from mf_hflp.sim.network import HospitalNetwork
from mf_hflp.types import LayoutSolution
from mf_hflp.validation import audit_fixed_external_ports, audit_locked_solution


def _move_department(
    allocation: dict, department: str, *, floor: int, location: str
) -> None:
    for floor_data in allocation.get("floors", {}).values():
        for shares in floor_data.get("locations", {}).values():
            shares.pop(department, None)
    allocation["floors"][str(floor)]["locations"].setdefault(location, {})[
        department
    ] = 1.0


class FixedExternalPortTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.data = load_simulation_data()

    def _network(self, allocation: dict) -> HospitalNetwork:
        footprint = self.data["dataset_info"].get("footprint", {})
        return HospitalNetwork(
            self.data["layout"],
            self.data["distance"],
            allocation,
            self.data["dataset_info"].get("functions", {}),
            float(footprint.get("elevator_wait_units", 2.0)),
            float(footprint.get("elevator_per_floor_units", 1.0)),
            external_port_reference_allocation=self.data["alloc_1"],
        )

    def test_external_ports_stay_at_as_built_nodes_when_departments_move(self) -> None:
        changed = copy.deepcopy(self.data["alloc_1"])
        _move_department(changed, "D6", floor=2, location="L27")
        _move_department(changed, "D16", floor=2, location="L28")
        _move_department(changed, "D10", floor=2, location="L29")
        _move_department(changed, "D12", floor=2, location="L30")
        _move_department(changed, "D13", floor=2, location="L31")

        baseline = self._network(self.data["alloc_1"])
        optimized = self._network(changed)
        self.assertEqual(
            baseline.external_port_signature(), optimized.external_port_signature()
        )
        signature = optimized.external_port_signature()["ports"]
        self.assertEqual(signature["MAIN_ENTRANCE"]["anchor_node"], "1:LOC:L26")
        self.assertEqual(signature["EMERGENCY_ENTRANCE"]["anchor_node"], "1:LOC:L25")
        self.assertEqual(signature["STAFF_ENTRANCE"]["anchor_node"], "1:LOC:L3")
        self.assertEqual(signature["SERVICE_ENTRANCE"]["anchor_node"], "1:LOC:L5")
        self.assertEqual(signature["WASTE_EXIT"]["anchor_node"], "1:LOC:L6")

        # Internal virtual services remain attached to their departments.
        self.assertEqual(optimized.port_anchor_nodes["PHARMACY"], "2:LOC:L30")

    def test_cross_layout_external_port_audit_passes(self) -> None:
        changed = copy.deepcopy(self.data["alloc_1"])
        _move_department(changed, "D6", floor=2, location="L27")
        report = audit_fixed_external_ports(
            {"as_built": self.data["alloc_1"], "M0": changed}, self.data
        )
        self.assertTrue(report["valid"])
        self.assertEqual(report["violation_count"], 0)

    def test_lock_audit_uses_integer_function_ids(self) -> None:
        instance = load_hammerfest_instance(apply_locks=True)
        solution = LayoutSolution(
            model_name="fixture",
            status="Feasible",
            objective=0.0,
            runtime_s=0.0,
            mip_gap=None,
            centers={1: 8, 2: 10, 16: 25},
            placements={1: [8], 2: [10], 16: [25]},
            fractions={(1, 8): 1.0, (2, 10): 1.0, (16, 25): 1.0},
            assignment={1: 1, 2: 1, 16: 1},
        )
        report = audit_locked_solution(solution, instance, require_complete=False)
        self.assertTrue(report["valid"])
        self.assertEqual(
            report["critical_centers"], {"D1": 8, "D2": 10, "D16": 25}
        )


if __name__ == "__main__":
    unittest.main()
