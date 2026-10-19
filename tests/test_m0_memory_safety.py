from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from hammerfest.model_onestage import _configure_gurobi_model, _gurobi_status_label
from mf_hflp.cli import _solver_options, build_parser
from mf_hflp.io import write_solution
from mf_hflp.solver import SolverOptions, solve_m0
from mf_hflp.types import LayoutSolution


class M0MemorySafetyTests(unittest.TestCase):
    def test_memory_safe_slurm_contract_is_isolated_and_exact(self) -> None:
        project_root = Path(__file__).resolve().parents[1]
        job = (project_root / "hpc" / "jobs" / "10b_f_m0_memory_safe_refine.slurm").read_text(
            encoding="utf-8"
        )
        submitter = (project_root / "hpc" / "submit_f_m0_memory_safe.sh").read_text(
            encoding="utf-8"
        )
        required_job_fragments = (
            "#SBATCH --cpus-per-task=16",
            "#SBATCH --mem=480G",
            "#SBATCH --output=logs/slurm/mffm0mem_%j.out",
            "#SBATCH --error=logs/slurm/mffm0mem_%j.err",
            "--time-limit 216000 --threads 16",
            "--mip-gap 0.01 --mip-focus 3",
            "--method 1 --node-method 1 --soft-mem-limit 430",
            'WARM_START="outputs/solutions/F_M2_q10_rho10.json"',
            'OUTPUT="outputs/solutions/F_M0_memory_safe_from_M2.json"',
        )
        for fragment in required_job_fragments:
            self.assertIn(fragment, job)
        self.assertIn("10b_f_m0_memory_safe_refine.slurm", submitter)
        self.assertIn("f_m0_memory_safe_job_id.txt", submitter)
        self.assertNotIn("10a_f_m0_refine.slurm", submitter)

    def test_cli_accepts_memory_safe_controls(self) -> None:
        args = build_parser().parse_args(
            [
                "solve",
                "--model",
                "M0",
                "--backend",
                "gurobi",
                "--threads",
                "16",
                "--mip-gap",
                "0.01",
                "--mip-focus",
                "3",
                "--method",
                "1",
                "--node-method",
                "1",
                "--soft-mem-limit",
                "430",
            ]
        )
        options = _solver_options(args, {"time_limit_s": 60, "threads": 1})
        self.assertEqual(options.threads, 16)
        self.assertEqual(options.mip_gap, 0.01)
        self.assertEqual(options.mip_focus, 3)
        self.assertEqual(options.method, 1)
        self.assertEqual(options.node_method, 1)
        self.assertEqual(options.soft_mem_limit_gb, 430.0)

    def test_chapter5_gurobi_parameters_are_set_exactly(self) -> None:
        model = SimpleNamespace(Params=SimpleNamespace())
        _configure_gurobi_model(
            model,
            verbose=True,
            time_limit=216000,
            threads=16,
            mip_gap=0.01,
            mip_focus=3,
            method=1,
            node_method=1,
            soft_mem_limit_gb=430.0,
        )
        self.assertEqual(model.Params.OutputFlag, 1)
        self.assertEqual(model.Params.TimeLimit, 216000)
        self.assertEqual(model.Params.Threads, 16)
        self.assertEqual(model.Params.MIPGap, 0.01)
        self.assertEqual(model.Params.MIPFocus, 3)
        self.assertEqual(model.Params.Method, 1)
        self.assertEqual(model.Params.NodeMethod, 1)
        self.assertEqual(model.Params.SoftMemLimit, 430.0)

    def test_public_m0_solver_forwards_memory_controls(self) -> None:
        raw = SimpleNamespace(
            NumVars=100,
            NumConstrs=80,
            ObjBound=9000.0,
            NodeCount=1.0,
            SolCount=1,
            MIPGap=0.5,
        )
        result = SimpleNamespace(
            objective=21049.0,
            status="MemLimit",
            runtime_s=10.0,
            centers={1: 1},
            placements={1: [1]},
            fractions={(1, 1): 1.0},
            assignment={1: 1},
            raw=raw,
        )
        options = SolverOptions(
            backend="gurobi",
            threads=16,
            mip_gap=0.01,
            mip_focus=3,
            method=1,
            node_method=1,
            soft_mem_limit_gb=430.0,
        )
        with patch("mf_hflp.solver.solve_onestage", return_value=result) as mocked:
            solution = solve_m0(
                SimpleNamespace(),
                functions=[1],
                locations=[1],
                options=options,
            )

        kwargs = mocked.call_args.kwargs
        self.assertEqual(kwargs["threads"], 16)
        self.assertEqual(kwargs["method"], 1)
        self.assertEqual(kwargs["node_method"], 1)
        self.assertEqual(kwargs["soft_mem_limit_gb"], 430.0)
        details = solution.metadata["backend_details"]
        self.assertEqual(details["method"], 1)
        self.assertEqual(details["node_method"], 1)
        self.assertEqual(details["soft_mem_limit_gb"], 430.0)

    def test_mem_limit_status_is_mapped_and_serialized(self) -> None:
        class FakeGRB:
            OPTIMAL = 2
            INFEASIBLE = 3
            TIME_LIMIT = 9
            INTERRUPTED = 11
            SUBOPTIMAL = 13
            MEM_LIMIT = 17

        self.assertEqual(_gurobi_status_label(FakeGRB, FakeGRB.MEM_LIMIT), "MemLimit")
        solution = LayoutSolution(
            model_name="M0",
            status="MemLimit",
            objective=21049.0,
            runtime_s=123.0,
            mip_gap=0.5,
            centers={1: 8},
            placements={1: [8]},
            fractions={(1, 8): 1.0},
            assignment={1: 1},
        )
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "mem_limit_solution.json"
            write_solution(path, solution)
            payload = json.loads(path.read_text(encoding="utf-8"))

        self.assertEqual(payload["status"], "MemLimit")
        self.assertEqual(payload["objective"], 21049.0)
        self.assertEqual(payload["centers"], {"1": 8})


if __name__ == "__main__":
    unittest.main()
