"""
Minimal flywheel-loop demo.

A toy domain whose 'pipeline' reads a JSON keyword routing table.
We deliberately drop one rule, run the loop, and watch it propose,
sandbox-validate, and promote a patch that restores the rule.
"""
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from flywheel_loop import (  # noqa: E402
    Domain, Patch, register_domain, run_self_modification,
)
from flywheel_loop.domains import get_domain, unregister_domain  # noqa: E402
from flywheel_loop.oec import ControlProposal  # noqa: E402
from flywheel_loop.registry import set_registry_path  # noqa: E402


def main() -> None:
    tmp = Path(tempfile.mkdtemp(prefix="fw_minimal_"))
    repo = tmp / "repo"
    repo.mkdir()
    rules_rel = "rules.json"
    set_registry_path(tmp / "registry.jsonl")

    # Initial canonical state.
    canonical = [["alpha", "alpha"], ["beta", "beta"], ["gamma", "gamma"]]
    (repo / rules_rel).write_text(json.dumps(canonical) + "\n")

    # Degrade: drop 'gamma'.
    (repo / rules_rel).write_text(
        json.dumps([r for r in canonical if r[0] != "gamma"]) + "\n"
    )
    print("degraded rules.json — dropped 'gamma'")

    def extractor(text):
        rules = json.loads((repo / rules_rel).read_text())
        for cue, target in rules:
            if cue in text:
                return {
                    "knowledge": {"mechanism": target},
                    "true_validation": {"scores": {"TRUE": 1.0}},
                    "decision": "ACCEPT",
                }
        return {
            "knowledge": {"mechanism": "unknown"},
            "true_validation": {"scores": {"TRUE": 0.0}},
            "decision": "REJECT",
        }

    def validator(sandbox_path):
        sandbox_rules = json.loads(
            (Path(sandbox_path) / rules_rel).read_text()
        )
        cases = [
            ("alpha keyword in text", "alpha"),
            ("beta keyword in text", "beta"),
            ("gamma keyword in text", "gamma"),
        ]
        correct = 0
        for text, expected in cases:
            mech = "unknown"
            for cue, target in sandbox_rules:
                if cue in text:
                    mech = target
                    break
            if mech == expected:
                correct += 1
        accuracy = correct / len(cases)
        return {
            "name": "golden_accuracy",
            "success": accuracy >= 1.0,
            "accuracy": accuracy,
        }

    def proposer(report):
        out = []
        for err in report.errors:
            if err["actual"] == "unknown":
                out.append(ControlProposal(
                    change_id=f"restore_{err['expected']}",
                    reason=f"input contains '{err['expected']}' but no rule maps it",
                    target_layer=rules_rel,
                    action="append matching keyword rule",
                    risk="reversible by remove op",
                    patch=Patch(
                        op="json_append_to_list",
                        payload={"key": err["expected"], "value": err["expected"]},
                        target_path=rules_rel,
                    ),
                ))
        return out

    domain_name = "demo_v1"
    if domain_name in get_domain.__globals__["_REGISTRY"]:
        unregister_domain(domain_name)
    register_domain(Domain(
        name=domain_name,
        ontology={},
        golden_cases=[
            {"input": "alpha keyword in text", "expected_output": "alpha"},
            {"input": "beta keyword in text", "expected_output": "beta"},
            {"input": "gamma keyword in text", "expected_output": "gamma"},
        ],
        extractor=extractor,
        validators=[validator],
        mutable_paths=[rules_rel],
    ))

    report = run_self_modification(
        get_domain(domain_name),
        proposer,
        source_dir=str(repo),
        repo_root=str(repo),
    )
    print(f"status: {report['status']}")
    if report["results"]:
        outcome = report["results"][0]
        print(f"  patch: {outcome['patch']['op']} {outcome['patch']['payload']}")
        print(f"  beneficial: {outcome['beneficial']}")
        print(f"  promoted: {outcome.get('promote', {}).get('live_apply_success', False)}")
    print(f"\nrules.json after: {(repo / rules_rel).read_text().strip()}")


if __name__ == "__main__":
    main()
