from __future__ import annotations

import unittest

from mf_hflp.sim.models import Flow, FlowResult
from mf_hflp.sim.simulation import SimulationEngine


class _EmptyNetwork:
    edges: dict = {}
    def edge_between(self,a,b):
        from types import SimpleNamespace
        return SimpleNamespace(permits=lambda policy: True)


class SimulationTimingTests(unittest.TestCase):
    def test_travel_wait_and_service_are_mutually_exclusive(self) -> None:
        flow = Flow(
            id="F000001",
            flow_type="staff",
            subtype="test",
            route_policy="staff",
            priority="normal",
            start_time=0,
            stops=["A", "B"],
            dwell_after_stop=[0, 7],
            speed_units_per_min=1.0,
            load_units=1.0,
        )
        result = FlowResult(
            id=flow.id,
            flow_type=flow.flow_type,
            subtype=flow.subtype,
            route_policy=flow.route_policy,
            priority=flow.priority,
            requested_start=0,
            actual_start=2.0,
            completion_time=16.0,
            distance=5.0,
            waiting_time=4.0,
            service_time=7.0,
            on_time=None,
            status="completed",
            nodes=["A", "X", "B"],
            segments=[
                {"a":"A","b":"X","t0": 2.0, "t1": 4.0},
                {"a":"X","b":"B","t0": 6.0, "t1": 9.0},
            ],
            stops=flow.stops,
        )

        metrics = SimulationEngine(_EmptyNetwork())._summarize([flow], [result])["metrics"]

        self.assertEqual(metrics["average_travel_time_min"], 5.0)
        self.assertEqual(metrics["average_wait_min"], 4.0)
        self.assertEqual(metrics["average_operational_time_min"], 9.0)
        self.assertEqual(metrics["average_total_time_min"], 16.0)


if __name__ == "__main__":
    unittest.main()
