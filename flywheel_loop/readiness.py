"""
Readiness test — the 5-question gate for whether ``flywheel`` can
transform an artifact ``X``.

Run ``flywheel readiness`` for an interactive walkthrough, or call
``score_readiness(answers)`` programmatically with a dict of bools.

Question | What we ask | Why it matters
-------- | ----------- | --------------
golden_oracle | Is there an automated function that returns PASS/FAIL on a candidate state? | Without goldens, the loop optimizes a proxy; Goodhart's Law eats you.
bounded_surface | Can you enumerate the files/data the system may change in a one-pager? | Unbounded mutation = unbounded blast radius.
cheap_sandbox | Can you run a copy of X without touching production, in seconds-to-minutes? | Slow sandboxes mean slow loops.
reversible_ops | Are mutations expressible as small structured ops, each with an inverse? | Without inverses, every promoted patch is a one-way door.
cheap_observations | Can you run the full golden set in seconds, not hours? | Expensive observations starve the loop of feedback.

Verdicts:

* ``READY`` — 5/5. Ship a Domain.
* ``INVEST_TO_BE_READY`` — 3-4 yes. Name the gap; the answer points to
  the right next step.
* ``WRONG_TOOL`` — 0-2 yes. Use a human-in-the-loop tool instead.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List


QUESTIONS: List[Dict[str, str]] = [
    {
        "key": "golden_oracle",
        "label": "Automated golden oracle?",
        "prompt": (
            "Is there a function that, given a candidate state, returns "
            "PASS or FAIL without human judgment?"
        ),
        "if_no": (
            "Build a golden set first. Even 5 hand-labeled cases beat "
            "no oracle. Subjective outputs (UI, copy, design) need a "
            "human-in-the-loop tool, not flywheel."
        ),
    },
    {
        "key": "bounded_surface",
        "label": "Bounded mutation surface?",
        "prompt": (
            "Can you list the files or data the system is allowed to "
            "change in a one-pager?"
        ),
        "if_no": (
            "Carve out a small mutable surface — usually a JSON or YAML "
            "config that already steers the system. If the only path to "
            "improvement is editing source code, the safety story is much "
            "more expensive."
        ),
    },
    {
        "key": "cheap_sandbox",
        "label": "Cheap sandbox?",
        "prompt": (
            "Can you run a copy of the system without touching production, "
            "in seconds-to-minutes?"
        ),
        "if_no": (
            "If the sandbox takes hours, the loop is slower than a human "
            "reviewer. Either find a faster smoke test or wait until "
            "infrastructure improves."
        ),
    },
    {
        "key": "reversible_ops",
        "label": "Reversible structured ops?",
        "prompt": (
            "Are mutations expressible as small structured ops, each with "
            "an obvious inverse (append/remove, set/unset)?"
        ),
        "if_no": (
            "Refactor the mutation surface so changes are diffs of "
            "structured data, not free-form code edits. JSON/YAML "
            "lists and dicts are the easiest case."
        ),
    },
    {
        "key": "cheap_observations",
        "label": "Cheap observations?",
        "prompt": (
            "Can you run the full golden set in seconds, not hours?"
        ),
        "if_no": (
            "Cut the golden set down or parallelize. A loop that observes "
            "less than once per hour will not compound — humans are faster "
            "than that."
        ),
    },
]


@dataclass
class ReadinessResult:
    score: int
    answers: Dict[str, bool]
    missing: List[str]
    advice: List[str]
    verdict: str  # READY | INVEST_TO_BE_READY | WRONG_TOOL

    def to_dict(self) -> Dict[str, object]:
        return {
            "score": self.score,
            "verdict": self.verdict,
            "answers": self.answers,
            "missing": self.missing,
            "advice": self.advice,
        }


def score_readiness(answers: Dict[str, bool]) -> ReadinessResult:
    """Score a dict of ``{question_key: bool}``."""
    score = 0
    missing: List[str] = []
    advice: List[str] = []
    for q in QUESTIONS:
        if answers.get(q["key"]) is True:
            score += 1
        else:
            missing.append(q["key"])
            advice.append(f"{q['label']} — {q['if_no']}")
    if score == 5:
        verdict = "READY"
    elif score >= 3:
        verdict = "INVEST_TO_BE_READY"
    else:
        verdict = "WRONG_TOOL"
    return ReadinessResult(
        score=score,
        answers={q["key"]: answers.get(q["key"], False) for q in QUESTIONS},
        missing=missing,
        advice=advice,
        verdict=verdict,
    )


__all__ = ["QUESTIONS", "ReadinessResult", "score_readiness"]
