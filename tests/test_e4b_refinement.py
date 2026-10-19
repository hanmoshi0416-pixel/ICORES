from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from mf_hflp.cli import build_parser
from scripts.select_e4b_warm_start import select_best_incumbent


class E4BRefinementTests(unittest.TestCase):
    def test_cross_point_incumbent_selection_changes_with_rho(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            layouts = [
                (0, 100.0, 40.0),
                (1, 110.0, 5.0),
                (2, 125.0, 0.0),
            ]
            for index, efficiency, exposure in layouts:
                payload = {
                    "status": "TimeLimit",
                    "centers": {str(function): function for function in range(20)},
                    "objective_components": {"efficiency": efficiency, "exposure": exposure},
                    "metadata": {
                        "experiment": "E4B",
                        "experiment_index": index,
                        "instance_id": "R2",
                        "top_q_filter": {"q_percent": 100.0},
                    },
                }
                (directory / f"{index:03d}.json").write_text(json.dumps(payload), encoding="utf-8")

            self.assertEqual(select_best_incumbent(directory, 0.0)["source_index"], 0)
            self.assertEqual(select_best_incumbent(directory, 1.0)["source_index"], 1)
            self.assertEqual(select_best_incumbent(directory, 10.0)["source_index"], 2)

    def test_cli_accepts_refinement_controls(self) -> None:
        args = build_parser().parse_args(
            [
                "run-point",
                "--experiment",
                "E4B",
                "--mip-gap",
                "0.01",
                "--mip-focus",
                "3",
            ]
        )
        self.assertAlmostEqual(args.mip_gap, 0.01)
        self.assertEqual(args.mip_focus, 3)


if __name__ == "__main__":
    unittest.main()
