from __future__ import annotations

import unittest
from types import SimpleNamespace
from unittest.mock import patch

from hammerfest.model_onestage import _apply_gurobi_warm_start, solve_onestage
from mf_hflp.solver import SolverOptions, solve_m0


class M0SolverOptionTests(unittest.TestCase):
    def test_public_m0_solver_forwards_gap_and_focus(self) -> None:
        raw = SimpleNamespace(
            NumVars=12,
            NumConstrs=8,
            ObjBound=9.0,
            NodeCount=3.0,
            SolCount=2,
            MIPGap=0.05,
        )
        result = SimpleNamespace(
            objective=10.0,
            status="TimeLimit",
            runtime_s=1.0,
            centers={1: 1},
            placements={1: [1]},
            fractions={(1, 1): 1.0},
            assignment={1: 1},
            raw=raw,
        )
        options = SolverOptions(
            backend="gurobi",
            time_limit_s=60,
            threads=2,
            mip_gap=0.01,
            mip_focus=3,
            apply_locks=True,
            warm_start_centers={1: 1},
            warm_start_placements={1: [1]},
            warm_start_fractions={(1, 1): 1.0},
        )

        with patch("mf_hflp.solver.solve_onestage", return_value=result) as mocked:
            solution = solve_m0(
                SimpleNamespace(),
                functions=[1],
                locations=[1],
                options=options,
            )

        kwargs = mocked.call_args.kwargs
        self.assertEqual(kwargs["mip_gap"], 0.01)
        self.assertEqual(kwargs["mip_focus"], 3)
        self.assertEqual(kwargs["warm_start_centers"], {1: 1})
        self.assertEqual(kwargs["warm_start_placements"], {1: [1]})
        self.assertEqual(kwargs["warm_start_fractions"], {(1, 1): 1.0})
        self.assertEqual(solution.metadata["backend_details"]["requested_mip_gap"], 0.01)
        self.assertEqual(solution.metadata["backend_details"]["mip_focus"], 3)
        self.assertEqual(
            solution.metadata["warm_start_detail"],
            {"centers": 1, "placements": 1, "fractions": 1},
        )

    def test_chapter5_dispatch_forwards_gurobi_gap_and_focus(self) -> None:
        instance = SimpleNamespace(functions=[1], locations=[1])
        expected = object()
        with (
            patch("hammerfest.model_onestage._weighted_relation_pairs", return_value=[]),
            patch("hammerfest.model_onestage._solve_onestage_gurobi", return_value=expected) as mocked,
        ):
            actual = solve_onestage(
                instance,
                functions=[1],
                locations=[1],
                backend="gurobi",
                mip_gap=0.01,
                mip_focus=3,
                warm_start_centers={1: 1},
                warm_start_placements={1: [1]},
                warm_start_fractions={(1, 1): 1.0},
            )

        self.assertIs(actual, expected)
        self.assertEqual(mocked.call_args.kwargs["mip_gap"], 0.01)
        self.assertEqual(mocked.call_args.kwargs["mip_focus"], 3)
        self.assertEqual(mocked.call_args.kwargs["warm_start_placements"], {1: [1]})
        self.assertEqual(mocked.call_args.kwargs["warm_start_fractions"], {(1, 1): 1.0})

    def test_chapter5_dispatch_forwards_cbc_gap(self) -> None:
        instance = SimpleNamespace(functions=[1], locations=[1])
        expected = object()
        with (
            patch("hammerfest.model_onestage._weighted_relation_pairs", return_value=[]),
            patch("hammerfest.model_onestage._solve_onestage_pulp", return_value=expected) as mocked,
        ):
            actual = solve_onestage(
                instance,
                functions=[1],
                locations=[1],
                backend="pulp",
                mip_gap=0.02,
            )

        self.assertIs(actual, expected)
        self.assertEqual(mocked.call_args.kwargs["mip_gap"], 0.02)

    def test_complete_gurobi_warm_start_sets_x_w_t_and_y(self) -> None:
        class Variable:
            Start = None

        functions = [1, 2]
        locations = [10, 20]
        pairs = [(1, 2, 1.0)]
        x = {(f, i): Variable() for f in functions for i in locations}
        w = {(f, i): Variable() for f in functions for i in locations}
        t = {(f, i): Variable() for f in functions for i in locations}
        y = {
            (1, i, 2, j): Variable()
            for i in locations
            for j in locations
        }

        _apply_gurobi_warm_start(
            x,
            w,
            t,
            y,
            functions,
            locations,
            pairs,
            centers={1: 10, 2: 20},
            placements={1: [10, 20], 2: [20]},
            fractions={(1, 10): 0.6, (1, 20): 0.4, (2, 20): 1.0},
        )

        self.assertEqual(x[1, 10].Start, 1)
        self.assertEqual(x[1, 20].Start, 0)
        self.assertEqual(w[1, 20].Start, 1)
        self.assertEqual(w[2, 10].Start, 0)
        self.assertEqual(t[1, 10].Start, 0.6)
        self.assertEqual(t[2, 10].Start, 0.0)
        self.assertEqual(y[1, 10, 2, 20].Start, 1)
        self.assertEqual(y[1, 20, 2, 10].Start, 0)


if __name__ == "__main__":
    unittest.main()
