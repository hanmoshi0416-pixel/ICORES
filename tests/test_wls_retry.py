from __future__ import annotations

import unittest

from mf_hflp.solver import _new_gurobi_model_with_wls_retry


class _FakeGurobiError(Exception):
    pass


class _TransientGP:
    GurobiError = _FakeGurobiError

    def __init__(self) -> None:
        self.calls = 0
        self.disposals = 0

    def Model(self, name: str) -> dict[str, str]:
        self.calls += 1
        if self.calls < 3:
            raise self.GurobiError("TLS connect error: unexpected eof from token.gurobi.com")
        return {"name": name}

    def disposeDefaultEnv(self) -> None:
        self.disposals += 1


class _PermanentGP:
    GurobiError = _FakeGurobiError

    @staticmethod
    def Model(_name: str) -> None:
        raise _FakeGurobiError("invalid model data")


class WLSRetryTests(unittest.TestCase):
    def test_transient_wls_failure_is_retried_only_during_model_creation(self) -> None:
        gp = _TransientGP()
        model = _new_gurobi_model_with_wls_retry(gp, "M2", retry_delays_s=(0.0, 0.0))
        self.assertEqual(model, {"name": "M2"})
        self.assertEqual(gp.calls, 3)
        self.assertEqual(gp.disposals, 2)

    def test_nontransient_gurobi_error_is_not_retried(self) -> None:
        with self.assertRaisesRegex(_FakeGurobiError, "invalid model data"):
            _new_gurobi_model_with_wls_retry(_PermanentGP(), "M2", retry_delays_s=(0.0, 0.0))


if __name__ == "__main__":
    unittest.main()
