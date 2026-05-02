---
name: flywheel
description: closed-loop self-improvement for any tool steered by data files — observe goldens, propose allowlisted patches, sandbox-validate, promote with rollback
trigger: /flywheel
---

# /flywheel

Auto-builds a `Domain` config for the current repo, runs one OEC tick (Observe → Evaluate → Control → Validate), shows you the proposed patch, validators that ran, and the rollback recipe — then prompts before applying anything to the live tree.

## Usage

```
/flywheel                                  # auto-detect domain in current repo, dry-run
/flywheel run                              # run one OEC tick (with confirmation gate)
/flywheel readiness                        # 5-question gate: is your repo ready?
/flywheel run --domain <name>              # use a specific registered domain
/flywheel run --max-patches N              # cap mutations per tick (default 1)
```

## What flywheel does that the bare package doesn't

The bare `flywheel-loop` package requires you to write a `Domain(...)`. That's a barrier. The skill removes it.

This skill:
1. **Scans** the repo: detects language, test framework, recent regressions in CI logs (if available), mutable JSON/YAML data files vs source code.
2. **Proposes a Domain** automatically: goldens = passing test snapshots, validators = `pytest` + import smoke, `mutable_paths` = a tight allowlist of detected data files.
3. **Asks before applying** — every novel patch goes through `AskUserQuestion` with the patch payload, the validator results, and the rollback recipe shown in plain language.
4. **Runs the substrate**: shells out to `flywheel run` for the actual OEC loop.

## What You Must Do When Invoked

### Step 1 — Ensure flywheel-loop is installed

```bash
python3 -c "import flywheel_loop" 2>/dev/null || pip install flywheel-loop -q
python3 -c "import flywheel_loop; print('flywheel_loop', flywheel_loop.__version__)"
```

### Step 2 — Run the readiness check

```bash
flywheel readiness --json
```

If verdict is `WRONG_TOOL`, stop and tell the user this artifact isn't a fit for flywheel — point them at `/design-review` or human-in-loop tools.

If verdict is `INVEST_TO_BE_READY`, summarize the missing piece(s) and stop. Don't try to fix readiness gaps automatically — they're structural.

If `READY`, continue.

### Step 3 — Auto-detect or accept a Domain

If the user passed `--domain X`, use that domain.

Otherwise, auto-detect:
- Look for `flywheel.toml` or `.flywheel/domain.py` in the repo
- If neither exists, scan for: a `tests/` dir with `pytest`, a `data/` or `config/` dir with JSON/YAML files. Build a candidate `Domain` config.
- Show the candidate config to the user via `AskUserQuestion`. Options:
  - A) Approve and proceed
  - B) Edit (open in `$EDITOR`)
  - C) Cancel

### Step 4 — Run one OEC tick

```bash
flywheel run --domain <name> --proposer <module:function>
```

The substrate handles: observe → evaluate → propose → for each patched proposal → sandbox apply → validators → promote-or-revert. It writes a row to `versions/version_registry.jsonl` for every tick.

### Step 5 — Show the outcome

Parse the JSON report and show the user:
- The patch that was proposed (in plain language, e.g. "add a routing rule mapping `dopamine` → `reinforcement_learning`")
- The validators that ran and their results
- Whether it was promoted or reverted
- The rollback patch (so the user knows how to undo it)

If the patch was reverted, summarize WHY (which validator failed, by how much).

If a patch was promoted, the live tree has been mutated. Tell the user the file path that changed.

### Step 6 — Append a learning

Log what happened to `~/.gstack/analytics/flywheel-runs.jsonl`:
```json
{"timestamp": "...", "domain": "...", "status": "...", "patch": {...}, "promoted": true/false}
```

This lets future runs of `/flywheel` propose better defaults based on what's worked in this repo.

## Confirmation gate

Always confirm before applying a patch the user hasn't approved before:
```
About to apply this patch:
  op: append_priority_rule
  target: agent/data/priority_rules.json
  payload: {"cue": "dopamine", "mechanism": "reinforcement_learning"}

Validators that passed: import_smoke, golden_accuracy (1.0)
Rollback recipe: remove_priority_rule with the same payload

A) Promote
B) Skip (log as user-rejected)
```

## What flywheel is for (and what it's not)

**For:**
- Self-tuning lint configs, format rules, CI configs as test outcomes drift
- Self-improving classification systems (text, content moderation, lead scoring)
- Self-tuning RAG pipelines (chunk size, retrieval params)
- Self-tuning prompt files (with care; route through `/flywheel-prompt` if added)

**Not for:**
- UI / visual design (subjective oracle) → use `/design-review`
- Database schemas / migrations (irreversible, coupled state)
- Business strategy / org changes (long feedback cycles, no sandbox)
- Free-form code edits (out of scope by design — data-file mutations only)

## Output Format

Brief. Show the patch in plain language, the verdict, and the rollback recipe. Don't dump the full JSON unless `--json` is passed.
