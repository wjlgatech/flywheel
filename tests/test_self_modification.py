"""End-to-end self-modification: degrade a config, watch the loop repair it."""
from __future__ import annotations

import json
import shutil
import tempfile
import unittest
from pathlib import Path

from flywheel_loop import (
    Domain,
    Patch,
    register_domain,
    run_self_modification,
)
from flywheel_loop.domains import unregister_domain
from flywheel_loop.oec import ControlProposal, EvaluationReport
from flywheel_loop.registry import set_registry_path


CASES = [
    {"input": "alpha keyword in text", "expected_output": "alpha"},
    {"input": "beta keyword in text", "expected_output": "beta"},
    {"input": "gamma keyword in text", "expected_output": "gamma"},
]


class TestSelfModificationLoop(unittest.TestCase):
    """Set up a tiny domain whose 'pipeline' reads a JSON keyword table.

    We deliberately remove the 'gamma' rule, run the loop, and assert
    the loop adds it back via an allowlisted patch.
    """

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="fw_e2e_"))
        # Live tree the loop will mutate.
        self.repo_root = self.tmp / "repo"
        self.repo_root.mkdir()
        self.rules_rel = "rules.json"
        rules_path = self.repo_root / self.rules_rel
        # Start with all 3 keywords mapped correctly.
        rules_path.write_text(
            json.dumps([["alpha", "alpha"], ["beta", "beta"], ["gamma", "gamma"]])
            + "\n"
        )
        # Snapshot for restore (in case the test's promotion succeeds).
        self.original_rules = rules_path.read_text()

        # Degrade: drop the 'gamma' rule.
        rules_path.write_text(
            json.dumps([["alpha", "alpha"], ["beta", "beta"]]) + "\n"
        )

        set_registry_path(self.tmp / "registry.jsonl")

        domain_name = f"keyword_v1_{id(self)}"
        self.domain_name = domain_name
        register_domain(
            Domain(
                name=domain_name,
                ontology={},
                golden_cases=CASES,
                extractor=self._extractor,
                validators=[self._validator],
                mutable_paths=[self.rules_rel],
            )
        )
        self.addCleanup(lambda: unregister_domain(domain_name))

    def _read_rules(self) -> list:
        path = self.repo_root / self.rules_rel
        if not path.exists():
            return []
        return json.loads(path.read_text())

    def _extractor(self, text: str) -> dict:
        # Read live rules and route by keyword presence.
        rules = self._read_rules()
        mech = "unknown"
        for cue, target in rules:
            if cue in text:
                mech = target
                break
        decision = "ACCEPT" if mech != "unknown" else "REJECT"
        return {
            "knowledge": {"mechanism": mech},
            "true_validation": {"scores": {"TRUE": 1.0 if mech != "unknown" else 0.0}},
            "decision": decision,
        }

    def _validator(self, sandbox_path: str) -> dict:
        # Run the same goldens by reading the sandboxed copy of rules.json.
        sandbox_rules_path = Path(sandbox_path) / self.rules_rel
        if not sandbox_rules_path.exists():
            return {"name": "golden_accuracy", "success": False, "accuracy": 0.0}
        rules = json.loads(sandbox_rules_path.read_text())
        correct = 0
        for case in CASES:
            mech = "unknown"
            for cue, target in rules:
                if cue in case["input"]:
                    mech = target
                    break
            if mech == case["expected_output"]:
                correct += 1
        accuracy = correct / len(CASES)
        return {
            "name": "golden_accuracy",
            "success": accuracy >= 1.0,
            "accuracy": accuracy,
        }

    def _proposer(self, report: EvaluationReport):
        # Recipe: for each error where actual=='unknown', emit a patch
        # that appends a rule restoring the expected keyword routing.
        proposals = []
        for err in report.errors:
            if err["actual"] == "unknown":
                proposals.append(
                    ControlProposal(
                        change_id=f"restore_{err['expected']}",
                        reason=f"input contains '{err['expected']}' but no rule maps it",
                        target_layer="rules.json",
                        action="append matching keyword rule",
                        risk="adds a routing rule; reversible by remove_priority_rule",
                        patch=Patch(
                            op="json_append_to_list",
                            payload={
                                "key": err["expected"],
                                "value": err["expected"],
                            },
                            target_path=self.rules_rel,
                        ),
                    )
                )
        return proposals

    def test_loop_repairs_missing_rule_in_sandbox_then_promotes(self):
        # Precondition: gamma case fails.
        baseline = self._extractor("gamma keyword in text")
        self.assertEqual(baseline["knowledge"]["mechanism"], "unknown")

        report = run_self_modification(
            self.domain_name and __import__(
                "flywheel_loop.domains", fromlist=["get_domain"]
            ).get_domain(self.domain_name),
            self._proposer,
            source_dir=str(self.repo_root),
            repo_root=str(self.repo_root),
        )
        self.assertEqual(report["status"], "MUTATION_PROMOTED", msg=report)
        outcome = report["results"][0]
        self.assertTrue(outcome["beneficial"])
        self.assertEqual(outcome["change_id"], "restore_gamma")
        self.assertEqual(outcome.get("promote", {}).get("live_apply_success"), True)

        # Live rules now include the restored entry.
        live_rules = self._read_rules()
        self.assertIn(["gamma", "gamma"], live_rules)

        # Re-extract on live state: gamma now classifies correctly.
        after = self._extractor("gamma keyword in text")
        self.assertEqual(after["knowledge"]["mechanism"], "gamma")

    def test_stable_domain_short_circuits(self):
        # Restore the rule to canonical state — no proposals should fire.
        (self.repo_root / self.rules_rel).write_text(self.original_rules)
        domain = __import__(
            "flywheel_loop.domains", fromlist=["get_domain"]
        ).get_domain(self.domain_name)
        report = run_self_modification(
            domain,
            self._proposer,
            source_dir=str(self.repo_root),
            repo_root=str(self.repo_root),
        )
        self.assertEqual(report["status"], "STABLE")
        self.assertEqual(report["patched_proposals"], 0)


if __name__ == "__main__":
    unittest.main()
