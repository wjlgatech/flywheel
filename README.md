# flywheel-loop

> A closed-loop self-improvement substrate. **`flywheel(X) = X_self_improved`** — for any X that meets five readiness conditions.

`flywheel` runs an OEC loop (Observe → Evaluate → Control → Validate) over any artifact, with allowlisted patches and sandboxed validation. Tools that adopt it gain a self-improvement loop that compounds: every successful patch raises the baseline that the next loop runs against.

It is the substrate that powers [neuro-os](https://github.com/wjlgatech/neuro-os) and is designed to power any tool whose behavior is steered by data files.

---

## Quickstart

```bash
pip install flywheel-loop
flywheel readiness                    # 5-question gate
flywheel readiness --yes --json       # machine-readable
```

```python
from flywheel_loop import (
    Domain, Patch, register_domain, run_self_modification,
)

# Define a domain. The substrate doesn't care what X is — it just needs
# the five things below.
register_domain(Domain(
    name="my_thing_v1",
    ontology={...},                       # whatever your extractor reads
    golden_cases=[                        # invariants
        {"input": "...", "expected_output": "..."},
    ],
    extractor=lambda x: {                 # input → result
        "knowledge": {"mechanism": "..."},
        "true_validation": {"scores": {"TRUE": 1.0}},
        "decision": "ACCEPT",
    },
    validators=[my_subprocess_validator], # gates promotion
    mutable_paths=["my_config.json"],     # allowlist of files
))

def my_proposer(report):                  # ControlProposal[]
    ...

run_self_modification(get_domain("my_thing_v1"), my_proposer)
```

---

## Is your X ready for flywheel?

Before adopting, run `flywheel readiness`. The 5 questions:

| # | Question | If no, why flywheel breaks |
|---|---|---|
| 1 | Automated golden oracle? | No oracle = optimizing a proxy. Goodhart's Law eats you. |
| 2 | Bounded mutation surface? | Unbounded = unbounded blast radius. |
| 3 | Cheap sandbox? | Slow sandbox = humans are faster than the loop. |
| 4 | Reversible structured ops? | No inverse = one-way doors with no safety net. |
| 5 | Cheap observations? | Slow observations = no compounding. |

* **5/5 yes:** READY. Ship a Domain.
* **3-4 yes:** INVEST_TO_BE_READY. The CLI names the missing piece.
* **0-2 yes:** WRONG_TOOL. Use a human-in-the-loop tool instead.

---

## Concepts

### Domain
A `Domain` bundles the five things flywheel needs to operate on an artifact:
- `ontology` — reference state your extractor reads
- `golden_cases` — invariants the loop must preserve
- `extractor` — `input -> result` (callable)
- `validators` — `sandbox_path -> {success, ...}` (list)
- `mutable_paths` — allowlist of files patches may touch

Domains are registered globally via `register_domain(...)`. Anything not in `mutable_paths` is refused at patch time.

### Patch
A `Patch` is a small structured op (`op` + `payload` + `target_path`). Two ops ship in the box:
- `json_append_to_list` — append `[key, value]` to a JSON list file
- `json_remove_from_list` — remove a specific `[key, value]` pair

Add your own via `register_op`. Every op returns its inverse for one-step rollback.

### Sandbox
`create_sandbox(source_dir)` makes an isolated `tempfile.mkdtemp` copy. Patches are applied there first, validators run there, and only beneficial mutations are re-applied to the live tree.

### Registry
Every loop tick writes a row to `versions/version_registry.jsonl` with the patch payload, the validators that passed, and (for promoted patches) a `rollback_patch` so any change is reversible from the log alone.

---

## What's in the box

| File | Purpose |
|---|---|
| `flywheel_loop/domains.py` | `Domain` dataclass + registry |
| `flywheel_loop/patches.py` | `Patch`, `ALLOWED_OPS`, `register_op`, `apply_patch` |
| `flywheel_loop/sandbox_runner.py` | `create_sandbox`, `run_validation`, `promote_files` |
| `flywheel_loop/oec.py` | `observe`, `evaluate`, `validate_change`, primitives |
| `flywheel_loop/self_modification.py` | `run_self_modification` — the closed loop |
| `flywheel_loop/registry.py` | append-only version log with rollback patches |
| `flywheel_loop/readiness.py` | 5-question scorer |
| `flywheel_loop/cli.py` | `flywheel readiness` / `list` / `run` |

19 tests, all green: `pytest`.

---

## Case studies

| Tool | What flywheel does for it |
|---|---|
| [**neuro-os**](https://github.com/wjlgatech/neuro-os) | Reference implementation. Two domains: `neuroscience_v1` (knowledge layer, no self-modification) and `neuro_os_self_v1` (self-tunes its priority routing data). |
| (your tool here?) | Open a PR. |

---

## Safety properties

- **Op allowlist** — unknown ops are refused without filesystem touch.
- **Path allowlist** — targets outside `mutable_paths` are refused.
- **Sandbox-first** — no live mutation until validators pass in a sandbox copy.
- **One mutation per tick** — `max_patches=1` default.
- **Reversible** — every promoted mutation logs a `rollback_patch`.
- **Provenance** — every loop tick lands in the registry with patch + validators + outcome.

Verified by `tests/test_patches.py` and `tests/test_self_modification.py`.

---

## Roadmap

In scope today:
- Generic JSON-list ops + custom op registration
- Subprocess sandbox + arbitrary validators
- Readiness CLI
- Registry with rollback patches

Next:
- More built-in ops (set/unset on JSON keys, append-to-list-with-position)
- Multi-domain proposer composition (run several domains in one tick)
- Telemetry: replay misclassified inputs from production into the loop

Not in scope by design:
- Source-code-level patches (data-file mutations are 80% of the value at 5% of the risk)

---

## Contributing

Smallest unit of value-add:
- A new patch op (~30 LOC: handler + `register_op` + paired inverse + a test)
- A new validator (a callable returning `{success, ...}`)
- A new readiness question (with calibration data)

Run tests with `pytest`. Mutations must keep them green.

---

## License

MIT.
