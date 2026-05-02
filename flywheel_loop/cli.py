"""
flywheel command-line interface.

Subcommands:

* ``readiness`` — interactive 5-question gate. Prints a verdict and
  per-question advice. ``--yes`` answers all yes (sanity), ``--from-file``
  reads a YAML/JSON of answers.
* ``run`` — drive a registered domain through one OEC tick. Requires
  the caller to have already imported and registered the domain.
* ``list`` — list registered domains in the current process. Mostly
  useful from inside another script that has registered domains.
"""
from __future__ import annotations

import argparse
import json
import sys
from typing import Optional, Sequence

from flywheel_loop.readiness import QUESTIONS, score_readiness


def _cmd_readiness(args: argparse.Namespace) -> int:
    if args.yes:
        answers = {q["key"]: True for q in QUESTIONS}
    elif args.from_file:
        from pathlib import Path

        text = Path(args.from_file).read_text(encoding="utf-8")
        # Accept either JSON or a trivial YAML-shaped dict (key: yes/no).
        try:
            parsed = json.loads(text)
        except json.JSONDecodeError:
            parsed = {}
            for line in text.splitlines():
                if not line.strip() or line.strip().startswith("#"):
                    continue
                if ":" not in line:
                    continue
                k, v = line.split(":", 1)
                parsed[k.strip()] = v.strip().lower() in (
                    "true",
                    "yes",
                    "y",
                    "1",
                )
        answers = {q["key"]: bool(parsed.get(q["key"], False)) for q in QUESTIONS}
    else:
        # Interactive walkthrough.
        print("flywheel readiness — 5 questions, answer y/n")
        print()
        answers = {}
        for q in QUESTIONS:
            print(f"  {q['label']}")
            print(f"    {q['prompt']}")
            while True:
                resp = input("  [y/n] ").strip().lower()
                if resp in ("y", "yes"):
                    answers[q["key"]] = True
                    break
                if resp in ("n", "no"):
                    answers[q["key"]] = False
                    break
                print("  please answer y or n")
            print()
    result = score_readiness(answers)
    if args.json:
        print(json.dumps(result.to_dict(), indent=2))
        return 0 if result.verdict == "READY" else 1
    print(f"verdict: {result.verdict}  (score {result.score}/5)")
    if result.advice:
        print()
        print("missing:")
        for line in result.advice:
            print(f"  - {line}")
    if result.verdict == "READY":
        print()
        print("ship a Domain. see https://github.com/wjlgatech/flywheel#quickstart")
    elif result.verdict == "WRONG_TOOL":
        print()
        print(
            "flywheel needs more structure than your artifact has. "
            "consider a human-in-the-loop tool (e.g. /design-review for "
            "visual quality, /code-review for subjective code judgment)."
        )
    return 0 if result.verdict == "READY" else 1


def _cmd_list(args: argparse.Namespace) -> int:
    from flywheel_loop.domains import list_domains

    print(json.dumps({"domains": list_domains()}, indent=2))
    return 0


def _cmd_run(args: argparse.Namespace) -> int:
    from flywheel_loop.domains import get_domain

    try:
        domain = get_domain(args.domain)
    except KeyError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if not args.proposer:
        print(
            "error: --proposer is required (module:function), e.g. "
            "agent.self_evolution_controller:propose_controls",
            file=sys.stderr,
        )
        return 2
    mod_name, fn_name = args.proposer.split(":", 1)
    import importlib

    mod = importlib.import_module(mod_name)
    proposer = getattr(mod, fn_name)
    from flywheel_loop.self_modification import run_self_modification

    report = run_self_modification(
        domain,
        proposer,
        max_patches=args.max_patches,
    )
    print(json.dumps(report, indent=2, default=str))
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="flywheel", description="flywheel-loop CLI")
    sub = p.add_subparsers(dest="command", required=True)

    readiness = sub.add_parser(
        "readiness", help="score whether your artifact is ready for flywheel"
    )
    readiness.add_argument("--yes", action="store_true", help="answer all yes (sanity)")
    readiness.add_argument(
        "--from-file", help="read answers from a JSON or simple key:value file"
    )
    readiness.add_argument(
        "--json", action="store_true", help="emit machine-readable JSON"
    )
    readiness.set_defaults(func=_cmd_readiness)

    listcmd = sub.add_parser("list", help="list registered domains")
    listcmd.set_defaults(func=_cmd_list)

    runcmd = sub.add_parser(
        "run", help="run one OEC tick over a registered domain"
    )
    runcmd.add_argument("--domain", required=True)
    runcmd.add_argument(
        "--proposer",
        required=True,
        help="module:function callable that returns control proposals",
    )
    runcmd.add_argument("--max-patches", type=int, default=1)
    runcmd.set_defaults(func=_cmd_run)

    return p


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
