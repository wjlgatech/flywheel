"""Tests for the readiness scorer."""
from __future__ import annotations

import unittest

from flywheel_loop.readiness import score_readiness


class TestReadiness(unittest.TestCase):
    def test_all_yes_is_ready(self):
        result = score_readiness({
            "golden_oracle": True,
            "bounded_surface": True,
            "cheap_sandbox": True,
            "reversible_ops": True,
            "cheap_observations": True,
        })
        self.assertEqual(result.score, 5)
        self.assertEqual(result.verdict, "READY")
        self.assertEqual(result.missing, [])

    def test_three_yes_is_invest(self):
        result = score_readiness({
            "golden_oracle": True,
            "bounded_surface": True,
            "cheap_sandbox": True,
            "reversible_ops": False,
            "cheap_observations": False,
        })
        self.assertEqual(result.score, 3)
        self.assertEqual(result.verdict, "INVEST_TO_BE_READY")
        self.assertEqual(
            sorted(result.missing),
            ["cheap_observations", "reversible_ops"],
        )

    def test_zero_yes_is_wrong_tool(self):
        result = score_readiness({k: False for k in [
            "golden_oracle", "bounded_surface", "cheap_sandbox",
            "reversible_ops", "cheap_observations",
        ]})
        self.assertEqual(result.score, 0)
        self.assertEqual(result.verdict, "WRONG_TOOL")
        self.assertEqual(len(result.advice), 5)

    def test_unknown_keys_treated_as_false(self):
        result = score_readiness({"golden_oracle": True})
        self.assertEqual(result.score, 1)
        self.assertEqual(result.verdict, "WRONG_TOOL")


if __name__ == "__main__":
    unittest.main()
