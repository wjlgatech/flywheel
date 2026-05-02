"""Tests for the OEC primitives (observe + evaluate + validate_change)."""
from __future__ import annotations

import unittest

from flywheel_loop.oec import (
    EvaluationReport,
    Observation,
    evaluate,
    observe,
    validate_change,
)


def make_extractor(routing):
    """Build an extractor that classifies via a tiny dict routing table."""
    def extractor(text):
        mech = routing.get(text, "unknown")
        return {
            "knowledge": {"mechanism": mech},
            "true_validation": {"scores": {"TRUE": 1.0 if mech != "unknown" else 0.0}},
            "decision": "ACCEPT" if mech != "unknown" else "REJECT",
        }
    return extractor


CASES = [
    {"input": "a", "expected_output": "alpha"},
    {"input": "b", "expected_output": "beta"},
    {"input": "c", "expected_output": "gamma"},
]


class TestObserveAndEvaluate(unittest.TestCase):
    def test_perfect_pipeline_scores_1(self):
        extractor = make_extractor({"a": "alpha", "b": "beta", "c": "gamma"})
        report = evaluate(observe(CASES, extractor))
        self.assertEqual(report.total, 3)
        self.assertEqual(report.correct, 3)
        self.assertEqual(report.accuracy, 1.0)
        self.assertEqual(report.errors, [])

    def test_partial_pipeline_collects_errors(self):
        extractor = make_extractor({"a": "alpha", "b": "beta"})  # 'c' missing
        report = evaluate(observe(CASES, extractor))
        self.assertEqual(report.accuracy, round(2 / 3, 3))
        self.assertEqual(len(report.errors), 1)
        self.assertEqual(report.errors[0]["expected"], "gamma")
        self.assertEqual(report.errors[0]["actual"], "unknown")

    def test_legacy_text_expected_mechanism_keys_supported(self):
        cases = [
            {"text": "a", "expected_mechanism": "alpha"},
            {"text": "b", "expected_mechanism": "beta"},
        ]
        extractor = make_extractor({"a": "alpha", "b": "beta"})
        report = evaluate(observe(cases, extractor))
        self.assertEqual(report.accuracy, 1.0)


class TestValidateChange(unittest.TestCase):
    def _report(self, accuracy, score, errors):
        return EvaluationReport(
            total=3,
            correct=int(accuracy * 3),
            accuracy=accuracy,
            accept_rate=accuracy,
            avg_score=score,
            errors=[{"e": i} for i in range(errors)],
            failed_dimension_counts={},
        )

    def test_improvement_is_beneficial(self):
        v = validate_change(
            self._report(0.66, 0.66, 1),
            self._report(1.0, 1.0, 0),
        )
        self.assertTrue(v.beneficial)

    def test_unchanged_is_beneficial(self):
        v = validate_change(
            self._report(1.0, 1.0, 0),
            self._report(1.0, 1.0, 0),
        )
        self.assertTrue(v.beneficial)

    def test_accuracy_regression_rejected(self):
        v = validate_change(
            self._report(1.0, 1.0, 0),
            self._report(0.66, 1.0, 1),
        )
        self.assertFalse(v.beneficial)
        self.assertIn("accuracy", v.reason)

    def test_score_regression_rejected(self):
        v = validate_change(
            self._report(1.0, 1.0, 0),
            self._report(1.0, 0.5, 0),
        )
        self.assertFalse(v.beneficial)
        self.assertIn("avg_score", v.reason)


if __name__ == "__main__":
    unittest.main()
