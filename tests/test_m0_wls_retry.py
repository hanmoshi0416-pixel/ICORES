from __future__ import annotations

import inspect
import tempfile
import unittest
from pathlib import Path

from hammerfest.gurobi_runtime import (
    is_retryable_wls_tls_error,
    new_gurobi_model_with_wls_retry,
)
from hammerfest.model_onestage import _solve_onestage_gurobi


class _FakeGurobiError(Exception):
    pass


class _SequenceGP:
    GurobiError = _FakeGurobiError

    def __init__(self, outcomes: list[object]) -> None:
        self.outcomes = list(outcomes)
        self.calls = 0
        self.disposals = 0

    def Model(self, _name: str) -> object:
        self.calls += 1
        outcome = self.outcomes.pop(0)
        if isinstance(outcome, BaseException):
            raise outcome
        return outcome

    def disposeDefaultEnv(self) -> None:
        self.disposals += 1


TLS_ERROR = _FakeGurobiError(
    "TLS connect error: error:0A000126:SSL routines::unexpected eof while "
    "reading (code 35, command POST https://token.gurobi.com/api/v1/tokens)"
)


class M0WLSRetryTests(unittest.TestCase):
    def test_exact_observed_tls_fault_is_retryable(self) -> None:
        self.assertTrue(is_retryable_wls_tls_error(TLS_ERROR))
        self.assertFalse(
            is_retryable_wls_tls_error(
                "TLS connect error posting to https://example.com/api/v1/tokens"
            )
        )
        self.assertFalse(
            is_retryable_wls_tls_error("licence denied by token.gurobi.com")
        )

    def test_two_tls_failures_then_success_reuses_the_real_model(self) -> None:
        expected_model = object()
        gp = _SequenceGP([TLS_ERROR, TLS_ERROR, expected_model])
        with tempfile.TemporaryDirectory() as directory:
            model = new_gurobi_model_with_wls_retry(
                gp,
                "onestage_chapter5",
                retry_delays_s=(0.0, 0.0, 0.0),
                attempt_log_dir=directory,
            )
            logs = sorted(Path(directory).glob("*.log"))
            contents = [path.read_text(encoding="utf-8") for path in logs]

        self.assertIs(model, expected_model)
        self.assertEqual(gp.calls, 3)
        self.assertEqual(gp.disposals, 2)
        self.assertEqual(len(logs), 3)
        self.assertIn("status=RETRYABLE_FAILURE", contents[0])
        self.assertIn("status=RETRYABLE_FAILURE", contents[1])
        self.assertIn("status=SUCCESS", contents[2])

    def test_four_tls_failures_exhaust_the_bounded_retry(self) -> None:
        gp = _SequenceGP([TLS_ERROR, TLS_ERROR, TLS_ERROR, TLS_ERROR])
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(_FakeGurobiError, "token.gurobi.com"):
                new_gurobi_model_with_wls_retry(
                    gp,
                    "onestage_chapter5",
                    retry_delays_s=(0.0, 0.0, 0.0),
                    attempt_log_dir=directory,
                )
            logs = sorted(Path(directory).glob("*.log"))

        self.assertEqual(gp.calls, 4)
        self.assertEqual(gp.disposals, 4)
        self.assertEqual(len(logs), 4)

    def test_non_tls_gurobi_failure_is_never_retried(self) -> None:
        permanent = _FakeGurobiError("invalid model data")
        gp = _SequenceGP([permanent])
        with self.assertRaisesRegex(_FakeGurobiError, "invalid model data"):
            new_gurobi_model_with_wls_retry(
                gp,
                "onestage_chapter5",
                retry_delays_s=(0.0, 0.0, 0.0),
            )

        self.assertEqual(gp.calls, 1)
        self.assertEqual(gp.disposals, 0)

    def test_m0_uses_retrying_real_model_creation(self) -> None:
        source = inspect.getsource(_solve_onestage_gurobi)
        self.assertIn(
            'new_gurobi_model_with_wls_retry(gp, "onestage_chapter5")',
            source,
        )
        self.assertNotIn('gp.Model("onestage_chapter5")', source)

    def test_wls_retry_slurm_contract_is_independent_and_memory_safe(self) -> None:
        project_root = Path(__file__).resolve().parents[1]
        job = (
            project_root / "hpc" / "jobs" / "10c_f_m0_memory_safe_wls_retry.slurm"
        ).read_text(encoding="utf-8")
        submitter = (
            project_root / "hpc" / "submit_f_m0_memory_safe_wls_retry.sh"
        ).read_text(encoding="utf-8")

        required_job_fragments = (
            "#SBATCH --cpus-per-task=16",
            "#SBATCH --mem=480G",
            "#SBATCH --output=logs/slurm/mffm0wls_%j.out",
            "#SBATCH --error=logs/slurm/mffm0wls_%j.err",
            'MF_HFLP_WLS_ATTEMPT_LOG_DIR="${WLS_ATTEMPT_DIR}"',
            "--time-limit 216000 --threads 16",
            "--mip-gap 0.01 --mip-focus 3",
            "--method 1 --node-method 1 --soft-mem-limit 430",
            'WARM_START="outputs/solutions/F_M2_q10_rho10.json"',
            'OUTPUT="outputs/solutions/F_M0_memory_safe_wls_retry_from_M2.json"',
        )
        for fragment in required_job_fragments:
            self.assertIn(fragment, job)

        self.assertIn("10c_f_m0_memory_safe_wls_retry.slurm", submitter)
        self.assertIn("f_m0_memory_safe_wls_retry_job_id.txt", submitter)
        self.assertIn("F_M0_WLS_RETRY", submitter)
        self.assertNotIn("10b_f_m0_memory_safe_refine.slurm", submitter)


if __name__ == "__main__":
    unittest.main()
