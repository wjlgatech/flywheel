"""
OEC (Observe → Evaluate → Control → Validate) primitives.

The substrate's job is to drive a domain through the OEC cycle once.
Each step is a small dataclass + a small function:

* ``observe(domain)`` — run every golden case through the domain's
  extractor and return ``Observation`` rows.
* ``evaluate(observations)`` — score correctness, accept rate,
  per-dimension failures.
* ``propose_controls(report)`` — produce ``ControlProposal`` rows. Each
  proposal MAY carry a ``Patch`` payload; only patched proposals are
  actuated by the self-modification loop.
* ``validate_change(before, after)`` — decide whether a post-patch
  evaluation is beneficial vs the pre-patch baseline.

Control proposals are a generic shape; domains extend them by writing
their own ``proposer`` callables and passing them to
``run_self_modification``.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Callable, Dict, Iterable, List, Optional

from flywheel_loop.patches import Patch


@dataclass
class Observation:
    case_input: Any
    expected_output: Any
    actual_output: Any
    decision: str
    score: float
    failed_dimensions: List[str]
    raw: Dict[str, Any]


@dataclass
class EvaluationReport:
    total: int
    correct: int
    accuracy: float
    accept_rate: float
    avg_score: float
    errors: List[Dict[str, Any]]
    failed_dimension_counts: Dict[str, int]


@dataclass
class ControlProposal:
    change_id: str
    reason: str
    target_layer: str
    action: str
    risk: str
    patch: Optional[Patch] = None


@dataclass
class ValidationReport:
    before: EvaluationReport
    after: EvaluationReport
    beneficial: bool
    reason: str


Proposer = Callable[[EvaluationReport], List[ControlProposal]]


def observe(
    cases: Iterable[Dict[str, Any]],
    extractor: Callable[[Any], Dict[str, Any]],
    expected_key: str = "expected_output",
    input_key: str = "input",
    actual_path: str = "knowledge.mechanism",
    score_path: str = "true_validation.scores.TRUE",
) -> List[Observation]:
    """Run every case through ``extractor`` and capture observations.

    The default ``actual_path`` and ``score_path`` match neuro-os's
    pipeline result shape; pass alternatives for other domains.
    """

    def _dig(d: Dict[str, Any], path: str) -> Any:
        cur: Any = d
        for part in path.split("."):
            if isinstance(cur, dict) and part in cur:
                cur = cur[part]
            else:
                return None
        return cur

    observations: List[Observation] = []
    for case in cases:
        # Tolerate the legacy neuro-os shape: {text, expected_mechanism}.
        case_input = case.get(input_key, case.get("text"))
        expected = case.get(expected_key, case.get("expected_mechanism"))
        result = extractor(case_input)
        validation = result.get("true_validation", {}) or {}
        observations.append(
            Observation(
                case_input=case_input,
                expected_output=expected,
                actual_output=_dig(result, actual_path) or "unknown",
                decision=result.get("decision", "UNKNOWN"),
                score=float(_dig(result, score_path) or 0.0),
                failed_dimensions=list(validation.get("failed_dimensions", [])),
                raw=result,
            )
        )
    return observations


def evaluate(observations: Iterable[Observation]) -> EvaluationReport:
    obs = list(observations)
    total = len(obs)
    correct = sum(o.actual_output == o.expected_output for o in obs)
    accepted = sum(o.decision == "ACCEPT" for o in obs)
    avg = sum(o.score for o in obs) / total if total else 0.0

    errors = [
        {
            "input": o.case_input,
            # Legacy alias used by neuro-os and earlier callers.
            "text": o.case_input,
            "expected": o.expected_output,
            "actual": o.actual_output,
            "decision": o.decision,
        }
        for o in obs
        if o.actual_output != o.expected_output
    ]

    failed_counts: Dict[str, int] = {}
    for o in obs:
        for dim in o.failed_dimensions:
            failed_counts[dim] = failed_counts.get(dim, 0) + 1

    return EvaluationReport(
        total=total,
        correct=correct,
        accuracy=round(correct / total, 3) if total else 0.0,
        accept_rate=round(accepted / total, 3) if total else 0.0,
        avg_score=round(avg, 3),
        errors=errors,
        failed_dimension_counts=failed_counts,
    )


def validate_change(
    before: EvaluationReport,
    after: EvaluationReport,
) -> ValidationReport:
    """Conservative gate: a change is beneficial iff accuracy and TRUE
    don't regress AND error count doesn't increase."""
    accuracy_ok = after.accuracy >= before.accuracy
    score_ok = after.avg_score >= before.avg_score
    errors_ok = len(after.errors) <= len(before.errors)
    beneficial = accuracy_ok and score_ok and errors_ok
    if beneficial:
        reason = (
            "accepted: accuracy + score did not regress and no new errors"
        )
    else:
        deltas = []
        if not accuracy_ok:
            deltas.append(f"accuracy {before.accuracy} → {after.accuracy}")
        if not score_ok:
            deltas.append(f"avg_score {before.avg_score} → {after.avg_score}")
        if not errors_ok:
            deltas.append(
                f"errors {len(before.errors)} → {len(after.errors)}"
            )
        reason = "rejected: " + ", ".join(deltas)
    return ValidationReport(
        before=before, after=after, beneficial=beneficial, reason=reason
    )


__all__ = [
    "Observation",
    "EvaluationReport",
    "ControlProposal",
    "ValidationReport",
    "Proposer",
    "observe",
    "evaluate",
    "validate_change",
]
