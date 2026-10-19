from __future__ import annotations

import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

from mf_hflp.simulation_adapter import edge_utilization_metrics


SCRIPT_PATH = Path(__file__).resolve().parents[1] / "scripts" / "analyze_e8.py"
SPEC = importlib.util.spec_from_file_location("analyze_e8", SCRIPT_PATH)
assert SPEC is not None and SPEC.loader is not None
ANALYZE_E8 = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(ANALYZE_E8)


class E8AnalysisTests(unittest.TestCase):
    def test_edge_utilization_metrics_are_compact_and_deterministic(self) -> None:
        result = {
            "metrics": {"elevator_trips": {"E1": 4, "E2": 3}},
            "edge_stats": [
                {"category": "corridor", "max_utilization_pct": 20.0, "total_wait": 1.5},
                {"category": "corridor", "max_utilization_pct": 60.0, "total_wait": 2.5},
                {"category": "elevator", "max_utilization_pct": 100.0, "total_wait": 4.0},
            ],
        }
        metrics = edge_utilization_metrics(result)
        self.assertEqual(metrics["active_edge_count"], 3)
        self.assertEqual(metrics["peak_edge_utilization_pct"], 100.0)
        self.assertEqual(metrics["peak_non_elevator_utilization_pct"], 60.0)
        self.assertEqual(metrics["total_edge_wait_min"], 8.0)
        self.assertEqual(metrics["total_elevator_trips"], 7)

    def test_grid_audit_and_improvement_direction(self) -> None:
        rows = [
            {"layout": "as_built", "scenario_id": "baseline", "seed": 1, "p95_wait_min": 10.0},
            {"layout": "M2", "scenario_id": "baseline", "seed": 1, "p95_wait_min": 8.0},
        ]
        audit = ANALYZE_E8.completeness_audit(
            rows, layouts=("as_built", "M2"), scenarios=("baseline",), seeds=(1,)
        )
        self.assertTrue(audit["complete_grid"])
        long_rows, _ = ANALYZE_E8.summarize_runs(rows, {"p95_wait_min": "lower"})
        m2 = next(row for row in long_rows if row["layout"] == "M2")
        self.assertAlmostEqual(m2["improvement_pct_vs_as_built"], 20.0)

    def test_report_level_external_port_audit_rejects_movement(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            signature = {
                "reference_mode": "fixed_reference_allocation",
                "ports": {"MAIN_ENTRANCE": {"anchor_node": "1:LOC:L26"}},
            }
            for name, current_signature in (
                ("as_built.json", signature),
                ("M0.json", signature),
            ):
                (root / name).write_text(
                    json.dumps(
                        {
                            "external_port_audit": {
                                "fixed": True,
                                "signature": current_signature,
                            }
                        }
                    ),
                    encoding="utf-8",
                )
            self.assertTrue(ANALYZE_E8.audit_external_port_reports(root)["valid"])

            moved = {
                "reference_mode": "fixed_reference_allocation",
                "ports": {"MAIN_ENTRANCE": {"anchor_node": "2:LOC:L27"}},
            }
            (root / "M2.json").write_text(
                json.dumps(
                    {"external_port_audit": {"fixed": True, "signature": moved}}
                ),
                encoding="utf-8",
            )
            report = ANALYZE_E8.audit_external_port_reports(root)
            self.assertFalse(report["valid"])
            self.assertEqual(report["signature_mismatches"], ["M2.json"])


if __name__ == "__main__":
    unittest.main()
